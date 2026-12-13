"""
Subtab 3: Battery Storage (BESS) orchestrator (`ui_sandbox/Combined_sandbox/ui/tabs/battery/view.py`).
"""

import streamlit as st

try:
    from ui_sandbox.Currentsituation_sandbox.engine.config_and_models import LoadSeries2025
except ImportError:
    from current_model.ui_sandbox.Currentsituation_sandbox.engine.config_and_models import LoadSeries2025

from ....domain import (
    CUSTOM_TECH_KEY,
    ENGINE_VERSION,
    build_battery_technology_comparison_df,
    get_battery_technology_options,
    get_battery_technology_spec,
)
from ....domain.models import CombinedSystemConfig, InteractionRulesConfig
from ....simulation.battery import compute_dual_battery_sizing, determine_smart_modular_units
from ....state import (
    _activate_module_callback,
    _extract_active_simulation_arrays,
    _load_fingerprint,
    _rules_tuple,
)
from .diagnostics import render_battery_bottleneck_audit
from .recommended_size import _render_battery_reference_fragment


def _compute_dual_bess_pair_cached(act_ts, act_load, act_gap, cur_sys, cur_rules):
    """Computes both Without-Generator and With-Generator Dual Battery Sizing results."""
    dual_no_gen = compute_dual_battery_sizing(
        load_kw=act_load,
        system_cfg=cur_sys,
        rules_cfg=cur_rules,
        is_gap=act_gap,
        include_generator_in_coupled=False,
        timestamps=act_ts,
    )
    if cur_sys.enable_generator and cur_sys.generator_rated_kw > 0.0:
        dual_with_gen = compute_dual_battery_sizing(
            load_kw=act_load,
            system_cfg=cur_sys,
            rules_cfg=cur_rules,
            is_gap=act_gap,
            include_generator_in_coupled=True,
            timestamps=act_ts,
        )
    else:
        dual_with_gen = dual_no_gen
    return dual_no_gen, dual_with_gen


def render_subtab3_battery(load_series: LoadSeries2025) -> None:
    """
    Renders Subtab 3: Battery
      - 1-Click Activate button if inactive
      - Block 1: Minimum Required Battery Sizing (100% Zero-Overload Reference) with 4 metrics & quick apply
      - Block 2: 3-Column Battery Hardware & Operating Limits Form with single Battery Power (kW)
      - Block 3: Simultaneous Bottleneck Audit & Physical Constraints (status banner + 4 diagnostic cards)
    """
    cur_sys: CombinedSystemConfig = st.session_state["comb_system_cfg"]
    cur_rules: InteractionRulesConfig = st.session_state["comb_rules_cfg"]
    is_active = bool(cur_sys.enable_battery)

    if not is_active:
        with st.container(border=True):
            b_col1, b_col2 = st.columns([2.5, 1.2])
            with b_col1:
                st.markdown(
                    "**Battery is currently paused for maximum simulation speed.** Click **Activate Battery** "
                    "to compute 100% Zero-Overload sizing, Smart Coverage tradeoffs, and System Limit checks."
                )
            with b_col2:
                st.button(
                    "Activate Battery",
                    icon=":material/power_settings_new:",
                    type="primary",
                    use_container_width=True,
                    key="comb_btn_activate_battery",
                    on_click=_activate_module_callback,
                    args=("comb_enable_battery_toggle",),
                )
        return

    # Fingerprint-cached Dual Battery Sizing (runs 35,040-step loop only when upstream parameters change)
    bess_sizing_fp = (
        ENGINE_VERSION,
        _load_fingerprint(load_series),
        bool(cur_sys.enable_grid),
        round(float(cur_sys.grid_limit_kw), 2),
        bool(cur_sys.enable_solar),
        round(float(cur_sys.latitude), 4),
        round(float(cur_sys.longitude), 4),
        cur_sys.solar_sizing_method,
        round(float(cur_sys.solar_kwp), 2),
        int(getattr(cur_sys, "solar_panel_count", 333)),
        round(float(cur_sys.panel_wp), 1),
        str(getattr(cur_sys, "solar_technology", "TOPCon")),
        round(float(getattr(cur_sys, "solar_temp_coeff_pct_c", -0.29)), 3),
        round(float(cur_sys.target_consumption_share_pct), 2),
        round(float(cur_sys.inverter_ac_limit_kw), 2),
        bool(getattr(cur_sys, "disable_solar_inverter_limit", False)),
        round(float(cur_sys.inverter_efficiency_pct), 2),
        str(getattr(cur_sys, "solar_weather_mode", "single_year")),
        int(getattr(cur_sys, "solar_weather_year", 2025)),
        bool(cur_sys.enable_generator),
        round(float(cur_sys.generator_rated_kw), 2),
        round(float(cur_sys.generator_min_load_pct), 2),
        round(float(cur_sys.min_soc_pct), 2),
        round(float(cur_sys.max_soc_pct), 2),
        round(float(cur_sys.round_trip_efficiency_pct), 2),
        _rules_tuple(cur_rules),
    )
    act_ts, act_load, act_gap, rec_days_b, is_full_yr_b = _extract_active_simulation_arrays(load_series)
    if (
        st.session_state.get("comb_bess_sizing_fp") != bess_sizing_fp
        or "comb_cached_dual_bess_pair" not in st.session_state
    ):
        st.session_state["comb_cached_dual_bess_pair"] = _compute_dual_bess_pair_cached(
            act_ts, act_load, act_gap, cur_sys, cur_rules
        )
        st.session_state["comb_bess_sizing_fp"] = bess_sizing_fp

    include_gen = bool(st.session_state.get("comb_bess_include_gen", False))
    dual_no_gen, dual_with_gen = st.session_state["comb_cached_dual_bess_pair"]
    dual_bess = dual_with_gen if include_gen else dual_no_gen
    st.session_state["comb_cached_dual_bess"] = dual_bess

    # Block 1: Minimum Required Battery Sizing Reference Box
    with st.container(border=True):
        _render_battery_reference_fragment(
            dual_bess=dual_bess,
            is_active=is_active,
            load_series=load_series,
            bess_sizing_fp=bess_sizing_fp,
        )

    # Block 2: Battery Hardware & Operating Limits Form
    pending_bess_sync = st.session_state.pop("comb_pending_bess_widget_sync", None)
    if isinstance(pending_bess_sync, dict):
        for sk, sv in pending_bess_sync.items():
            st.session_state[sk] = sv

    with st.container(border=True):
        st.markdown("##### :material/tune: 2. Battery Size & Settings")
        bat_tech_options = get_battery_technology_options()
        cur_bat_tech = str(
            getattr(cur_sys, "battery_technology", "LFP (Lithium Iron Phosphate)")
            or "LFP (Lithium Iron Phosphate)"
        )
        cur_bat_tech_idx = bat_tech_options.index(cur_bat_tech) if cur_bat_tech in bat_tech_options else 0
        cur_bat_spec = get_battery_technology_spec(cur_bat_tech)

        with st.form("comb_battery_form"):
            bt_c1, bt_c2 = st.columns([1.15, 1.85])
            with bt_c1:
                bat_tech_val = st.selectbox(
                    "Battery Type",
                    options=bat_tech_options,
                    index=cur_bat_tech_idx,
                    disabled=not is_active,
                    key="comb_battery_tech_select",
                    help="Select a generic battery chemistry preset (auto-updates RTE % and SoC limits) or choose Custom.",
                )
            with bt_c2:
                st.write("")
                lock_05c = st.checkbox(
                    "Lock to Standard 0.5 C (2-Hour Storage: Capacity kWh = 2 × Battery Power kW)",
                    value=st.session_state.get("comb_bess_lock_05c", False),
                    disabled=not is_active,
                    key="comb_bess_lock_05c_box",
                    help="When checked, applying this form automatically sets Battery Power (kW) to half of total kWh. Turned off automatically when you click a Quick-Size button.",
                )
            st.caption(f"Selected chemistry profile: **{cur_bat_spec.display_name}** — {cur_bat_spec.description}")
            col_b1, col_b2, col_b3 = st.columns(3)
            with col_b1:
                st.markdown("**Modular Storage Units:**")
                def_cap = float(cur_sys.battery_capacity_kwh)
                def_units, def_unit_kwh = determine_smart_modular_units(def_cap) if def_cap > 0 else (2, 50.0)

                raw_units = int(st.session_state.get("comb_bess_unit_count", def_units))
                max_units = max(100000, raw_units * 2)
                safe_units = min(max_units, max(1, raw_units))
                unit_count = st.number_input(
                    "Modular Unit Count",
                    min_value=1,
                    max_value=max_units,
                    value=safe_units,
                    step=1,
                    disabled=not is_active,
                    key="comb_bess_unit_count_num",
                )
                raw_unit_kwh = float(st.session_state.get("comb_bess_unit_kwh", def_unit_kwh))
                max_unit_kwh = max(50000.0, raw_unit_kwh * 2)
                safe_unit_kwh = min(max_unit_kwh, max(1.0, raw_unit_kwh))
                cap_per_unit = st.number_input(
                    "Capacity per Unit (kWh)",
                    min_value=1.0,
                    max_value=max_unit_kwh,
                    value=safe_unit_kwh,
                    step=10.0,
                    disabled=not is_active,
                    key="comb_bess_unit_kwh_num",
                )
                total_kwh_disp = float(unit_count * cap_per_unit)
                st.caption(f"Configured Gross Nameplate: **{total_kwh_disp:,.1f} kWh**")

            with col_b2:
                st.markdown("**Inverter Power & Efficiency:**")
                def_kw = round(total_kwh_disp / 2.0, 1) if lock_05c else float(cur_sys.battery_power_kw)
                max_bat_kw = max(100000.0, float(def_kw) * 2)
                safe_bat_kw = min(max_bat_kw, max(1.0, float(def_kw)))
                bat_kw = st.number_input(
                    "Battery Power (kW)",
                    min_value=1.0,
                    max_value=max_bat_kw,
                    value=safe_bat_kw,
                    step=10.0,
                    disabled=not is_active,
                    key="comb_battery_power_kw_num",
                    help="Unified bidirectional power rating for charging and discharging.",
                )
                if st.session_state.get("comb_bess_lock_05c", False):
                    st.caption("Locked to **0.5 C**: Power updates to half of total kWh when you apply. Uncheck above to set power freely.")
                rte_val = st.slider(
                    "Round-Trip Efficiency (RTE %)",
                    min_value=70,
                    max_value=98,
                    value=int(round(cur_sys.round_trip_efficiency_pct)),
                    step=1,
                    disabled=not is_active,
                    key="comb_battery_rte_slider",
                )

            with col_b3:
                st.markdown("**State of Charge Boundaries:**")
                min_soc_val = st.slider(
                    "SoC Minimum Buffer (%)",
                    min_value=0,
                    max_value=40,
                    value=int(round(cur_sys.min_soc_pct)),
                    step=1,
                    disabled=not is_active,
                    key="comb_battery_min_soc_slider",
                )
                max_soc_val = st.slider(
                    "SoC Maximum Limit (%)",
                    min_value=60,
                    max_value=100,
                    value=int(round(cur_sys.max_soc_pct)),
                    step=1,
                    disabled=not is_active,
                    key="comb_battery_max_soc_slider",
                )
                usable_window = max(0, max_soc_val - min_soc_val)
                st.caption(f"Usable DoD Window: **{usable_window}%**")

            st.write("")
            bess_submitted = st.form_submit_button(
                "Update Battery Settings & Run Simulation",
                icon=":material/refresh:",
                type="primary",
                use_container_width=True,
                disabled=not is_active,
            )

        if bess_submitted:
            st.session_state["comb_bess_lock_05c"] = bool(lock_05c)
            st.session_state["comb_bess_unit_count"] = int(unit_count)
            st.session_state["comb_bess_unit_kwh"] = float(cap_per_unit)
            st.session_state["comb_bess_user_configured"] = True
            new_kwh = float(unit_count * cap_per_unit)
            new_kw = round(new_kwh / 2.0, 1) if lock_05c else float(bat_kw)

            # Resolve Battery Type preset vs. manual Custom override
            chosen_bat_tech = str(bat_tech_val or cur_bat_tech)
            sliders_unchanged = (
                abs(cur_sys.min_soc_pct - float(min_soc_val)) < 1e-4
                and abs(cur_sys.max_soc_pct - float(max_soc_val)) < 1e-4
                and abs(cur_sys.round_trip_efficiency_pct - float(rte_val)) < 1e-4
            )
            preset_applied = False
            if chosen_bat_tech != cur_bat_tech and chosen_bat_tech != CUSTOM_TECH_KEY and sliders_unchanged:
                b_spec = get_battery_technology_spec(chosen_bat_tech)
                final_bat_tech = chosen_bat_tech
                final_rte = float(b_spec.round_trip_efficiency_pct)
                final_min_soc = float(b_spec.min_soc_pct)
                final_max_soc = float(b_spec.max_soc_pct)
                final_deg = float(b_spec.annual_deg_pct)
                preset_applied = True
            elif chosen_bat_tech != CUSTOM_TECH_KEY:
                b_spec = get_battery_technology_spec(chosen_bat_tech)
                if (
                    abs(float(rte_val) - float(b_spec.round_trip_efficiency_pct)) > 0.5
                    or abs(float(min_soc_val) - float(b_spec.min_soc_pct)) > 0.5
                    or abs(float(max_soc_val) - float(b_spec.max_soc_pct)) > 0.5
                ):
                    final_bat_tech = CUSTOM_TECH_KEY
                    final_deg = float(getattr(cur_sys, "battery_annual_deg_pct", 1.5))
                else:
                    final_bat_tech = chosen_bat_tech
                    final_deg = float(b_spec.annual_deg_pct)
                final_rte = float(rte_val)
                final_min_soc = float(min_soc_val)
                final_max_soc = float(max_soc_val)
            else:
                final_bat_tech = CUSTOM_TECH_KEY
                final_rte = float(rte_val)
                final_min_soc = float(min_soc_val)
                final_max_soc = float(max_soc_val)
                final_deg = float(getattr(cur_sys, "battery_annual_deg_pct", 1.5))

            so_c_changed = (
                abs(cur_sys.min_soc_pct - final_min_soc) > 1e-4
                or abs(cur_sys.max_soc_pct - final_max_soc) > 1e-4
                or abs(cur_sys.round_trip_efficiency_pct - final_rte) > 1e-4
            )
            cur_sys.battery_technology = final_bat_tech
            cur_sys.battery_annual_deg_pct = final_deg
            cur_sys.battery_capacity_kwh = new_kwh
            cur_sys.battery_power_kw = new_kw
            cur_sys.min_soc_pct = final_min_soc
            cur_sys.max_soc_pct = final_max_soc
            cur_sys.round_trip_efficiency_pct = final_rte
            if so_c_changed:
                dual_no_gen, dual_with_gen = _compute_dual_bess_pair_cached(
                    act_ts, act_load, act_gap, cur_sys, cur_rules
                )
                st.session_state["comb_cached_dual_bess_pair"] = (dual_no_gen, dual_with_gen)
                dual_bess = dual_with_gen if include_gen else dual_no_gen
                st.session_state["comb_cached_dual_bess"] = dual_bess
            st.session_state.pop("comb_cached_excel_bytes", None)
            sync_payload = {}
            if preset_applied:
                sync_payload.update({
                    "comb_battery_rte_slider": int(round(final_rte)),
                    "comb_battery_min_soc_slider": int(round(final_min_soc)),
                    "comb_battery_max_soc_slider": int(round(final_max_soc)),
                })
            if final_bat_tech != chosen_bat_tech:
                sync_payload["comb_battery_tech_select"] = final_bat_tech
            if lock_05c and abs(float(bat_kw) - float(new_kw)) > 0.05:
                sync_payload["comb_battery_power_kw_num"] = float(new_kw)
            if sync_payload:
                st.session_state["comb_pending_bess_widget_sync"] = sync_payload
                st.rerun()

        with st.expander("How Battery Technology & Operating Limits Work", expanded=False, icon=":material/help_outline:"):
            eff_dod_pct = max(0.0, float(cur_sys.max_soc_pct) - float(cur_sys.min_soc_pct))
            eff_usable_kwh = float(cur_sys.battery_capacity_kwh) * (eff_dod_pct / 100.0)
            st.markdown(
                f"""
**1. How the Active Battery Type Shapes the Simulation (`{cur_sys.battery_technology}`)**  
- **Usable Energy Window (`SoC Min` to `SoC Max`):** Only the usable window (`{cur_sys.min_soc_pct:.0f}%–{cur_sys.max_soc_pct:.0f}%` = **{eff_dod_pct:.0f}% DoD**, or **{eff_usable_kwh:,.1f} kWh** usable out of `{cur_sys.battery_capacity_kwh:,.1f} kWh` nameplate) participates in peak shaving and solar shifting.  
- **Symmetric Charge & Discharge Losses (`RTE`):** Round-trip efficiency (`{cur_sys.round_trip_efficiency_pct:.0f}%`) is split equally across charging and discharging (`η_chg = η_dis = sqrt(RTE)`). Lower RTE requires slightly more gross nameplate capacity to cover the same AC peak.  
- **Power & C-Rate:** Inverter discharge/charge power (`{cur_sys.battery_power_kw:,.1f} kW`) caps every 15-minute interval; selecting **Custom** lets you model any chemistry or operating envelope freely.
                """.strip()
            )
            st.dataframe(build_battery_technology_comparison_df(), use_container_width=True, hide_index=True)

    # Block 3: Simultaneous Bottleneck Audit & Physical Constraints
    render_battery_bottleneck_audit(
        cur_sys=cur_sys,
        cur_rules=cur_rules,
        dual_bess=dual_bess,
        is_active=is_active,
        include_gen=include_gen,
        act_load=act_load,
        act_gap=act_gap,
    )
