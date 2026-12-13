"""
Solar technical 3-column sizing, panel technology, and inverter form
(`ui_sandbox/Combined_sandbox/ui/tabs/solar/technical_form.py`).
"""

import streamlit as st

from ....domain.models import CombinedSystemConfig
from ....domain.presets import (
    CUSTOM_TECH_KEY,
    get_solar_technology_options,
    get_solar_technology_spec,
)
from ....simulation.solar.profile import (
    get_unit_solar_generation_profile,
    slice_unit_solar_to_timestamps,
)
from ....state import compute_synced_solar_triple


def _render_solar_technical_form(
    *,
    cur_sys: CombinedSystemConfig,
    is_active: bool,
    ann_kwh: float,
    act_sol_ts,
    is_full_yr_sol: bool,
    spec_yield: float,
    eff_lat: float,
    eff_lon: float,
    eff_w_mode: str,
    eff_w_year: int,
    eff_sol_tech: str,
    eff_sol_tc: float,
) -> None:
    """Renders `st.form('comb_solar_form')` and updates `cur_sys` on submit."""
    if cur_sys.solar_sizing_method == "target_share_pct":
        preview_kwp = round((ann_kwh * (float(cur_sys.target_consumption_share_pct) / 100.0)) / max(100.0, spec_yield), 1)
    elif cur_sys.solar_sizing_method == "panel_count":
        preview_kwp = round((max(1, int(getattr(cur_sys, "solar_panel_count", 333))) * float(cur_sys.panel_wp)) / 1000.0, 1)
    else:
        preview_kwp = round(float(cur_sys.solar_kwp), 1)
    auto_inv_kw = round(preview_kwp / max(1.0, cur_sys.dc_ac_ratio), 1)

    pending_sol_sync = st.session_state.pop("comb_pending_solar_widget_sync", None)
    if isinstance(pending_sol_sync, dict):
        for sk, sv in pending_sol_sync.items():
            st.session_state[sk] = sv

    sizing_mode_options = ["% of Annual Consumption", "Direct Size (kWp)", "Panel Count (#)"]
    mode_to_idx = {"target_share_pct": 0, "direct_kwp": 1, "panel_count": 2}
    tech_options = get_solar_technology_options()
    cur_tech_idx = tech_options.index(eff_sol_tech) if eff_sol_tech in tech_options else 0
    cur_tech_spec = get_solar_technology_spec(eff_sol_tech)

    with st.form("comb_solar_form"):
        sz_c1, sz_c2, sz_c3 = st.columns(3)
        with sz_c1:
            st.markdown("**1. Array Sizing**")
            sizing_mode_label = st.radio(
                "Sizing Mode",
                options=sizing_mode_options,
                index=mode_to_idx.get(cur_sys.solar_sizing_method, 0),
                disabled=not is_active,
                key="comb_solar_sizing_radio",
                help="Choose whether to size by % of annual electricity demand, direct kWp capacity, or exact number of solar panels.",
            )
            raw_share = float(cur_sys.target_consumption_share_pct)
            safe_share = min(1000.0, max(0.1, raw_share))
            target_share_val = st.number_input(
                "Share of Consumption (%)",
                min_value=0.1,
                max_value=1000.0,
                value=safe_share,
                step=5.0,
                disabled=not is_active,
                key="comb_solar_target_share_num",
                help="Used when Sizing Mode = '% of Annual Consumption'. Synced automatically when changing kWp or panel count.",
            )
            raw_solar_kwp = float(cur_sys.solar_kwp)
            max_solar_kwp = max(100000.0, raw_solar_kwp * 2)
            safe_solar_kwp = min(max_solar_kwp, max(0.1, raw_solar_kwp))
            direct_kwp_val = st.number_input(
                "Direct Size (kWp)",
                min_value=0.1,
                max_value=max_solar_kwp,
                value=safe_solar_kwp,
                step=10.0,
                disabled=not is_active,
                key="comb_solar_direct_kwp_num",
                help="Used when Sizing Mode = 'Direct Size (kWp)'. Synced automatically from % share or panel count.",
            )
            raw_p_cnt = int(getattr(cur_sys, "solar_panel_count", max(1, int(round(preview_kwp * 1000.0 / max(100.0, float(cur_sys.panel_wp)))))))
            max_p_cnt = max(500000, raw_p_cnt * 2)
            panel_count_val = st.number_input(
                "Number of Panels (#)",
                min_value=1,
                max_value=max_p_cnt,
                value=min(max_p_cnt, max(1, raw_p_cnt)),
                step=10,
                disabled=not is_active,
                key="comb_solar_panel_count_num",
                help="Used when Sizing Mode = 'Panel Count (#)': Installed kWp = Panels × Panel Power (Wp) / 1,000.",
            )

        with sz_c2:
            st.markdown("**2. Panel Technology**")
            panel_type_val = st.selectbox(
                "Panel Type",
                options=tech_options,
                index=cur_tech_idx,
                disabled=not is_active,
                key="comb_solar_tech_select",
                help="Select a generic cell technology preset (auto-updates Wp and temperature loss coefficient) or choose Custom.",
            )
            panel_wp_val = st.number_input(
                "Panel Power (Wp)",
                min_value=100.0,
                max_value=1000.0,
                value=min(1000.0, max(100.0, float(cur_sys.panel_wp))),
                step=5.0,
                disabled=not is_active,
                key="comb_solar_panel_wp_num",
                help="Rated DC wattage per module (Wp). Selecting a preset fills its standard Wp; editing switches to Custom.",
            )
            temp_coeff_val = st.number_input(
                "Temp. Coefficient (%/°C)",
                min_value=-0.80,
                max_value=0.0,
                value=min(0.0, max(-0.80, float(eff_sol_tc))),
                step=0.01,
                format="%.2f",
                disabled=not is_active,
                key="comb_solar_temp_coeff_num",
                help="Power loss per °C cell temperature above 25°C (e.g. -0.29%/°C for TOPCon, -0.25%/°C assignment baseline).",
            )
            st.caption(
                f"Active aging ref: **{float(getattr(cur_sys, 'solar_annual_deg_pct', cur_tech_spec.annual_deg_pct)):.2f}%/yr** | "
                f"{cur_tech_spec.description}"
            )

        with sz_c3:
            st.markdown("**3. Inverter & Apply**")
            disable_inv_val = st.checkbox(
                "Disable Inverter AC Limit (100% Unclipped Output)",
                value=bool(getattr(cur_sys, "disable_solar_inverter_limit", False)),
                disabled=not is_active,
                key="comb_solar_disable_inv_limit_chk",
                help="When enabled, no AC ceiling is applied so 100% of solar potential is usable without clipping.",
            )
            raw_inv_ac = max(0.0, float(cur_sys.inverter_ac_limit_kw))
            max_inv_ac = max(100000.0, raw_inv_ac * 2, auto_inv_kw * 2)
            safe_inv_ac = min(max_inv_ac, max(0.0, raw_inv_ac))
            inv_ac_limit_val = st.number_input(
                "Inverter AC Limit (kW, 0 = Auto)",
                min_value=0.0,
                max_value=max_inv_ac,
                value=safe_inv_ac,
                step=10.0,
                disabled=(not is_active) or disable_inv_val,
                key="comb_solar_inv_ac_limit_num",
                help="Maximum power the inverter can feed into your site (0 = auto-sized).",
            )
            if not disable_inv_val and raw_inv_ac <= 0.0:
                st.caption(f"Auto-sized when 0: **{auto_inv_kw:,.1f} kW AC** (DC/AC {cur_sys.dc_ac_ratio:.2f})")
            inv_eff_val = st.slider(
                "Inverter Efficiency (%)",
                min_value=85,
                max_value=100,
                value=int(round(cur_sys.inverter_efficiency_pct)),
                step=1,
                disabled=not is_active,
                key="comb_solar_inv_eff_num",
            )
            st.write("")
            sol_submitted = st.form_submit_button(
                "Update Solar Settings & Run Simulation",
                icon=":material/refresh:",
                type="primary",
                use_container_width=True,
                disabled=not is_active,
            )

    if sol_submitted:
        label_to_method = {
            "% of Annual Consumption": "target_share_pct",
            "Direct Size (kWp)": "direct_kwp",
            "Panel Count (#)": "panel_count",
        }
        sizing_method_key = label_to_method.get(sizing_mode_label, "target_share_pct")

        chosen_tech = str(panel_type_val or eff_sol_tech)
        wp_unchanged = abs(float(panel_wp_val) - float(cur_sys.panel_wp)) < 1e-3
        tc_unchanged = abs(float(temp_coeff_val) - eff_sol_tc) < 1e-4
        if chosen_tech != eff_sol_tech and chosen_tech != CUSTOM_TECH_KEY and wp_unchanged and tc_unchanged:
            t_spec = get_solar_technology_spec(chosen_tech)
            final_tech, final_wp, final_tc, final_deg = chosen_tech, float(t_spec.panel_wp), float(t_spec.temp_coeff_pct_c), float(t_spec.annual_deg_pct)
        elif chosen_tech != CUSTOM_TECH_KEY:
            t_spec = get_solar_technology_spec(chosen_tech)
            if abs(float(panel_wp_val) - float(t_spec.panel_wp)) > 0.1 or abs(float(temp_coeff_val) - float(t_spec.temp_coeff_pct_c)) > 0.005:
                final_tech, final_wp, final_tc = CUSTOM_TECH_KEY, float(panel_wp_val), float(temp_coeff_val)
                final_deg = float(getattr(cur_sys, "solar_annual_deg_pct", 0.40))
            else:
                final_tech, final_wp, final_tc, final_deg = chosen_tech, float(t_spec.panel_wp), float(t_spec.temp_coeff_pct_c), float(t_spec.annual_deg_pct)
        else:
            final_tech, final_wp, final_tc = CUSTOM_TECH_KEY, float(panel_wp_val), float(temp_coeff_val)
            final_deg = float(getattr(cur_sys, "solar_annual_deg_pct", 0.40))

        eff_spec_for_sync = spec_yield
        if final_tech != eff_sol_tech or abs(final_tc - eff_sol_tc) > 1e-4:
            new_u, new_ann_sy, _ = get_unit_solar_generation_profile(
                latitude=eff_lat,
                longitude=eff_lon,
                tilt_deg=float(cur_sys.tilt_deg),
                azimuth_deg=180.0 if eff_lat >= 0.0 else 0.0,
                dc_ac_ratio=cur_sys.dc_ac_ratio,
                weather_mode=eff_w_mode,
                selected_year=eff_w_year,
                technology_preset=final_tech,
                temp_coefficient_pct_c=final_tc,
            )
            new_sl = slice_unit_solar_to_timestamps(new_u, act_sol_ts, len(act_sol_ts))
            eff_spec_for_sync = max(1.0, float(sum(new_sl) * 0.25)) if (not is_full_yr_sol and len(act_sol_ts) > 0) else new_ann_sy

        synced_kwp, synced_share, synced_cnt = compute_synced_solar_triple(
            sizing_method=sizing_method_key,
            direct_kwp=float(direct_kwp_val),
            target_share_pct=float(target_share_val),
            panel_count=int(panel_count_val),
            panel_wp=final_wp,
            annual_consumption_kwh=ann_kwh,
            specific_yield_kwh_per_kwp=eff_spec_for_sync,
            inverter_efficiency_pct=float(inv_eff_val),
        )
        cur_sys.solar_sizing_method = sizing_method_key
        cur_sys.solar_kwp = float(synced_kwp)
        cur_sys.target_consumption_share_pct = float(synced_share)
        cur_sys.solar_panel_count = int(synced_cnt)
        cur_sys.solar_technology = final_tech
        cur_sys.panel_wp = float(final_wp)
        cur_sys.solar_temp_coeff_pct_c = float(final_tc)
        cur_sys.solar_annual_deg_pct = float(final_deg)
        cur_sys.disable_solar_inverter_limit = bool(disable_inv_val)
        cur_sys.inverter_ac_limit_kw = float(inv_ac_limit_val)
        cur_sys.inverter_efficiency_pct = float(inv_eff_val)
        st.session_state["comb_pending_solar_widget_sync"] = {
            "comb_solar_target_share_num": float(synced_share),
            "comb_solar_direct_kwp_num": float(synced_kwp),
            "comb_solar_panel_count_num": int(synced_cnt),
            "comb_solar_tech_select": final_tech,
            "comb_solar_panel_wp_num": float(final_wp),
            "comb_solar_temp_coeff_num": float(final_tc),
        }
        st.session_state.pop("comb_cached_excel_bytes", None)
        st.rerun()
