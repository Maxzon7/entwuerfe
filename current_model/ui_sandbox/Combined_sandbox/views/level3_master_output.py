"""
Level 3 Permanent Master Output view (`Simulation Results`, synced dispatch chart fragment,
on-demand Excel export fragment, and System Comparison table).
"""

from typing import Optional
import numpy as np
import streamlit as st

from .level3_phase_overview import render_unified_phase_overview_fragment
from .state_and_helpers import (
    DEFAULT_POWERFLOW_COLORS,
    InteractionRulesConfig,
    RULE1_OPTIONS,
    RULE2_OPTIONS,
    RULE3_OPTIONS,
    fmt_num,
    fmt_curr,
    render_kpi_card,
    create_combined_dispatch_soc_figure,
    get_or_build_figure,
    build_combined_verification_excel_bytes,
)

# ======================================================================================
# LEVEL 3: Permanent Master Output (Always Visible Below Sub-Tabs)
# ======================================================================================

@st.fragment
def _render_excel_export_fragment(sim_res) -> None:
    """Renders the on-demand Excel export button without blocking normal simulation reruns."""
    saved_scenarios = st.session_state.get("comb_saved_scenarios")
    scen_sig = (
        tuple(
            (k, getattr(v, "name", ""), getattr(v, "created_at", ""), getattr(v, "physical_fingerprint", ()))
            for k, v in sorted(saved_scenarios.items())
            if v is not None
        )
        if isinstance(saved_scenarios, dict)
        else ()
    )
    if st.session_state.get("comb_cached_excel_scen_sig") != scen_sig:
        st.session_state.pop("comb_cached_excel_bytes", None)
        st.session_state["comb_cached_excel_scen_sig"] = scen_sig

    if "comb_cached_excel_bytes" not in st.session_state:
        if st.button(
            "Prepare Excel (.xlsx)",
            icon=":material/table_view:",
            use_container_width=True,
            key="comb_btn_prep_excel",
        ):
            try:
                st.session_state["comb_cached_excel_bytes"] = build_combined_verification_excel_bytes(
                    sim_res,
                    saved_scenarios=saved_scenarios if isinstance(saved_scenarios, dict) and saved_scenarios else None,
                )
            except (ImportError, OSError, RuntimeError) as exc:
                st.error(f"Excel export unavailable: {exc}")

    if "comb_cached_excel_bytes" in st.session_state:
        st.download_button(
            label="Download Excel (.xlsx)",
            data=st.session_state["comb_cached_excel_bytes"],
            file_name="Combined_System_Verification.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            icon=":material/download:",
            use_container_width=True,
            type="primary",
            key="comb_btn_dl_excel",
        )


@st.fragment
def _render_master_dispatch_chart_fragment(sim_res) -> None:
    """Renders the 15-minute dispatch chart matching the BESS Sandbox standard."""
    kpis = getattr(sim_res, "kpis", None)
    if kpis is not None:
        unmet_kwh = float(getattr(kpis, "remaining_overload_kwh", 0.0))
        unmet_hours = float(getattr(kpis, "remaining_overload_hours", 0.0))
    elif hasattr(sim_res, "unmet_overload_kw") and sim_res.unmet_overload_kw is not None:
        unmet_kwh = float(np.sum(sim_res.unmet_overload_kw) * 0.25)
        unmet_hours = float(np.sum(sim_res.unmet_overload_kw > 0.05) * 0.25)
    else:
        unmet_kwh = 0.0
        unmet_hours = 0.0

    has_unmet = (unmet_kwh > 0.05 or unmet_hours > 0.05)
    cfg = getattr(sim_res, "system_config", None)
    has_active_system = (
        cfg is not None
        and (cfg.enable_solar or cfg.enable_battery or cfg.enable_generator)
    )

    live_min_soc: Optional[float] = None
    if cfg is not None and cfg.enable_battery and getattr(sim_res, "bess_soc_pct", None) is not None:
        gaps = getattr(sim_res, "is_gap", None)
        soc_arr = np.asarray(sim_res.bess_soc_pct, dtype=float)
        valid_soc = (
            soc_arr[~np.asarray(gaps, dtype=bool)]
            if gaps is not None and len(gaps) == len(soc_arr)
            else soc_arr
        )
        if valid_soc.size > 0:
            live_min_soc = float(np.min(valid_soc))

    if has_active_system and not has_unmet:
        gen_hrs = float(getattr(kpis, "generator_runtime_hours", 0.0)) if kpis is not None else 0.0
        gen_fuel = float(getattr(kpis, "generator_fuel_total", 0.0)) if kpis is not None else 0.0
        gen_unit = str(getattr(kpis, "generator_fuel_unit", "L")) if kpis is not None else "L"
        if (
            cfg is not None
            and cfg.enable_battery
            and cfg.enable_generator
            and gen_hrs > 0.0
            and live_min_soc is not None
            and live_min_soc <= float(cfg.min_soc_pct) + 1.0
        ):
            success_body = (
                "Your combined system covers all demand peaks above the Grid Limit. "
                f"Battery reached SoC Min ({cfg.min_soc_pct:.0f}%) during multi-peak clusters and the "
                f"Generator stepped in as backup for **{gen_hrs:,.1f} hrs/yr** ({gen_fuel:,.0f} {gen_unit})."
            )
        else:
            success_body = "Your system covers all demand peaks above the Grid Limit."
        st.success(
            "**:material/check_circle: Grid Limit Met (Zero Overload)**\n\n"
            f"{success_body}"
        )
        if (
            cfg is not None
            and cfg.enable_battery
            and live_min_soc is not None
            and live_min_soc > max(50.0, float(cfg.min_soc_pct) + 35.0)
        ):
            cycles_yr = float(getattr(kpis, "battery_equivalent_cycles", 0.0)) if kpis is not None else 0.0
            st.info(
                f"**:material/compress: Battery Utilization Notice (Min SoC {live_min_soc:.1f}% | {cycles_yr:.1f} cyc/yr)**\n\n"
                "Your battery stays above 50% SoC all year. Visit **5. System Overview** to test a compact "
                "Battery + Generator mix for higher storage utilization."
            )
    elif has_active_system and has_unmet:
        reason_hint = "Some peaks still exceed the Grid Limit. Increase battery or generator size if needed."
        dual_bess_cached = st.session_state.get("comb_cached_dual_bess")
        if cfg is not None and cfg.enable_battery:
            req_kw_hint = (
                float(dual_bess_cached.coupled_100_kw)
                if dual_bess_cached is not None
                else float(getattr(kpis, "baseline_overload_kw", 0.0)) if kpis is not None else 0.0
            )
            if (
                req_kw_hint > float(cfg.battery_power_kw) + 0.5
                and live_min_soc is not None
                and live_min_soc > float(cfg.min_soc_pct) + 10.0
            ):
                reason_hint = (
                    f"**Inverter Power Bottleneck (`kW`):** Battery inverter is limited to "
                    f"**{cfg.battery_power_kw:,.1f} kW** while up to **{req_kw_hint:,.1f} kW** is needed "
                    f"(Min SoC remained {live_min_soc:.1f}%). Increase Inverter Power (`kW`) in **3. Battery**."
                )
            elif live_min_soc is not None and live_min_soc <= float(cfg.min_soc_pct) + 2.0:
                reason_hint = (
                    f"**Storage Capacity Depleted (`kWh`):** Battery emptied to SoC Min ({cfg.min_soc_pct:.0f}%) "
                    "during multi-hour / multi-day clusters. Increase Battery `kWh` or add a Generator in **5. System Overview**."
                )
        st.warning(
            f"**:material/warning: Remaining Overload ({unmet_kwh:,.0f} kWh across {unmet_hours:,.1f} hrs)**\n\n"
            f"{reason_hint}"
        )

    with st.container(border=True):
        hdr1, hdr2 = st.columns([3.5, 1.3])
        with hdr1:
            st.markdown("#### :material/monitoring: Power Flow & Battery Level")
            st.caption("Zoom, select a timeframe, or click dimmed legend entries (e.g. Grid Excess (kW)) to toggle optional layers.")
        with hdr2:
            st.write("")
            _render_excel_export_fragment(sim_res)

        color_overrides = dict(st.session_state.get("comb_powerflow_colors") or DEFAULT_POWERFLOW_COLORS)
        merge_pauses = bool(st.session_state.get("comb_po_merge_pauses", False))
        cur_fp = st.session_state.get("comb_dispatch_fp")
        focus_ev = st.session_state.get("comb_master_focus_event")
        if isinstance(focus_ev, dict) and focus_ev.get("fp") != cur_fp:
            st.session_state.pop("comb_master_focus_event", None)
            focus_ev = None

        if isinstance(focus_ev, dict):
            fc1, fc2 = st.columns([3.5, 1.1])
            with fc1:
                st.info(
                    f":material/zoom_in: **Focused on Phase `{focus_ev.get('phase_id', '')}` ({focus_ev.get('type', '')}):** "
                    f"{focus_ev.get('start', '')} to {focus_ev.get('end', '')} | "
                    f"**{fmt_num(float(focus_ev.get('energy_kwh', 0.0)), 1)} kWh** ({fmt_num(float(focus_ev.get('duration_h', 0.0)), 2)} h)"
                )
            with fc2:
                st.write("")
                if st.button("Reset Chart Zoom", icon=":material/zoom_out_map:", use_container_width=True, key="comb_master_reset_zoom_btn"):
                    st.session_state.pop("comb_master_focus_event", None)
                    st.rerun(scope="fragment")

        focus_sig = (
            (
                str(focus_ev.get("phase_id", "")),
                str(focus_ev.get("start", "")),
                str(focus_ev.get("end", "")),
                tuple(focus_ev.get("initial_range") or ()),
            )
            if isinstance(focus_ev, dict)
            else None
        )
        fig_cache = st.session_state.setdefault("comb_figure_cache", {})
        fig_master = get_or_build_figure(
            fig_cache,
            "master_dispatch_soc",
            (cur_fp, tuple(sorted(color_overrides.items())), bool(merge_pauses), focus_sig),
            lambda: create_combined_dispatch_soc_figure(
                sim_res=sim_res,
                initial_range=focus_ev.get("initial_range") if isinstance(focus_ev, dict) else None,
                color_overrides=color_overrides,
                merge_phase_gap_steps=2 if merge_pauses else 0,
                merge_excess_gap_steps=2 if merge_pauses else 0,
                focus_event=focus_ev if isinstance(focus_ev, dict) else None,
            ),
        )
        st.plotly_chart(
            fig_master,
            use_container_width=True,
            config={
                "scrollZoom": False,
                "displayModeBar": "hover",
                "responsive": True,
            },
            key="comb_master_dispatch_chart",
        )

        with st.expander("Customize Chart Colors", expanded=False, icon=":material/palette:"):
            st.caption("Adjust the line and fill colors of each component in the Power Flow chart.")
            cc1, cc2, cc3, cc4 = st.columns(4)
            updated_colors = dict(color_overrides)
            with cc1:
                st.markdown("**Load & Grid**")
                updated_colors["facility_load"] = st.color_picker("Consumption", color_overrides["facility_load"], key="comb_clr_facility_load")
                updated_colors["grid_import"] = st.color_picker("Grid Import", color_overrides["grid_import"], key="comb_clr_grid_import")
                updated_colors["grid_limit"] = st.color_picker("Grid Limit", color_overrides["grid_limit"], key="comb_clr_grid_limit")
                updated_colors["grid_excess"] = st.color_picker("Grid Excess", color_overrides["grid_excess"], key="comb_clr_grid_excess")
            with cc2:
                st.markdown("**Solar**")
                updated_colors["solar_direct"] = st.color_picker("Solar Direct", color_overrides["solar_direct"], key="comb_clr_solar_direct")
                updated_colors["solar_production"] = st.color_picker("Solar Production", color_overrides["solar_production"], key="comb_clr_solar_production")
                updated_colors["solar_potential"] = st.color_picker("Solar Potential", color_overrides["solar_potential"], key="comb_clr_solar_potential")
                updated_colors["inverter_limit"] = st.color_picker("Inverter Limit", color_overrides["inverter_limit"], key="comb_clr_inverter_limit")
            with cc3:
                st.markdown("**Battery**")
                updated_colors["bess_discharge"] = st.color_picker("BESS Discharge", color_overrides["bess_discharge"], key="comb_clr_bess_discharge")
                updated_colors["bess_charge"] = st.color_picker("BESS Charge", color_overrides["bess_charge"], key="comb_clr_bess_charge")
                updated_colors["bess_soc"] = st.color_picker("Battery SoC (%)", color_overrides["bess_soc"], key="comb_clr_bess_soc")
            with cc4:
                st.markdown("**Generator & Reset**")
                updated_colors["generator_output"] = st.color_picker("Generator Output", color_overrides["generator_output"], key="comb_clr_generator_output")
                st.write("")
                if st.button("Reset Default Colors", icon=":material/restart_alt:", use_container_width=True, key="comb_clr_reset_btn"):
                    st.session_state["comb_powerflow_colors"] = dict(DEFAULT_POWERFLOW_COLORS)
                    for ck, cv in DEFAULT_POWERFLOW_COLORS.items():
                        st.session_state[f"comb_clr_{ck}"] = cv
                    st.rerun(scope="fragment")
            prev_colors = st.session_state.setdefault("comb_powerflow_colors", dict(color_overrides))
            if updated_colors != prev_colors:
                st.session_state["comb_powerflow_colors"] = updated_colors
                st.rerun(scope="fragment")


def _render_interaction_rules_expander() -> None:
    """Renders Dispatch Interaction Rules (Rules 1-3) as a collapsible control bar above the dispatch chart."""
    cur_rules: InteractionRulesConfig = st.session_state["comb_rules_cfg"]
    r1_short = "Battery first" if cur_rules.rule1_peak_priority == "battery_first" else "Generator first"
    r2_short = (
        "Peak Shaving only"
        if cur_rules.rule2_battery_strategy == "peak_shaving_only"
        else f"Self-Consumption ({cur_rules.peak_reserve_soc_pct:.0f}% res.)"
    )
    r3_short = str(RULE3_OPTIONS.get(cur_rules.rule3_charging_sources, cur_rules.rule3_charging_sources))

    r1_keys = list(RULE1_OPTIONS.keys())
    r2_keys = list(RULE2_OPTIONS.keys())
    r3_keys = list(RULE3_OPTIONS.keys())

    with st.expander(
        f"Dispatch & Interaction Rules — {r1_short} | {r2_short} | {r3_short}",
        expanded=False,
        icon=":material/rule:",
    ):
        st.caption(
            ":material/solar_power: **Automatic Solar Priority:** Whenever Solar is active, PV feeds your "
            "Consumption directly first before the Battery or Generator ever step in."
        )
        with st.form("comb_rules_form"):
            with st.container(border=True):
                r_c1, r_c2, r_c3 = st.columns(3)

                with r_c1:
                    st.markdown("##### :material/priority_high: Rule 1 – Peak Priority")
                    st.caption("Who steps in first when remaining demand (after direct Solar) exceeds the Grid Limit?")
                    rule1_val = st.radio(
                        "Rule 1 Priority",
                        options=r1_keys,
                        index=r1_keys.index(cur_rules.rule1_peak_priority) if cur_rules.rule1_peak_priority in r1_keys else 0,
                        format_func=lambda k: RULE1_OPTIONS[k],
                        label_visibility="collapsed",
                        key="comb_rule1_select",
                    )
                    st.caption(
                        "Battery first: Battery absorbs peaks first; Generator starts as backup. / "
                        "Generator first: Generator covers sustained peaks; Battery covers small or excess peaks."
                    )

                with r_c2:
                    st.markdown("##### :material/battery_saver: Rule 2 – Daily Battery Use")
                    st.caption("May stored battery energy also be used when demand is below the Grid Limit?")
                    rule2_val = st.radio(
                        "Rule 2 Strategy",
                        options=r2_keys,
                        index=r2_keys.index(cur_rules.rule2_battery_strategy) if cur_rules.rule2_battery_strategy in r2_keys else 0,
                        format_func=lambda k: RULE2_OPTIONS[k],
                        label_visibility="collapsed",
                        key="comb_rule2_select",
                    )
                    reserve_val = st.slider(
                        "Peak Reserve SoC (%)",
                        min_value=10,
                        max_value=90,
                        value=int(np.clip(cur_rules.peak_reserve_soc_pct, 10, 90)),
                        step=5,
                        key="comb_rule2_reserve_slider",
                    )
                    st.caption(
                        "If Self-Consumption + Peak Reserve is active, extra solar energy shifts into evening load "
                        "while protecting this SoC % exclusively for peak shaving. "
                        "(When Solar is inactive, the battery operates in pure Peak Shaving mode)."
                    )

                with r_c3:
                    st.markdown("##### :material/bolt: Rule 3 – Charging Sources")
                    st.caption("Where and when does the Battery recharge?")
                    rule3_val = st.radio(
                        "Rule 3 Charging",
                        options=r3_keys,
                        index=r3_keys.index(cur_rules.rule3_charging_sources) if cur_rules.rule3_charging_sources in r3_keys else 0,
                        format_func=lambda k: RULE3_OPTIONS[k],
                        label_visibility="collapsed",
                        key="comb_rule3_select",
                    )
                    st.caption(
                        "Options range from Solar only to full multi-source coupling (Solar surplus + Grid headroom + Generator excess)."
                    )

            rules_submitted = st.form_submit_button(
                "Apply Interaction Rules",
                type="primary",
                use_container_width=True,
            )

        if rules_submitted:
            cur_rules.rule1_peak_priority = str(rule1_val)
            cur_rules.rule2_battery_strategy = str(rule2_val)
            cur_rules.peak_reserve_soc_pct = float(reserve_val)
            cur_rules.rule3_charging_sources = str(rule3_val)
            st.session_state.pop("comb_mix_preview_bundle", None)
            st.session_state.pop("comb_cached_excel_bytes", None)
            st.rerun()


def render_level3_permanent_master_output(sim_res) -> None:
    """
    Renders Level 3 permanently below the sub-tabs so it stays visible across all tab switches:
      - 4 Compact Master KPIs
      - Synchronized 15-Minute Power Flow & Battery Level Chart (with 7D/1M/3M/All, Range-Slider & Excel Export)
      - Compact System Comparison Table (Active Components vs. Current situation)
    """
    kpis = sim_res.kpis
    cfg = sim_res.system_config
    fin_kpis = sim_res.financial_kpis

    st.markdown("---")
    st.markdown("#### :material/monitoring: Simulation Results")

    # 1. 4 Compact Master KPIs
    mk1, mk2, mk3, mk4 = st.columns(4)
    with mk1:
        limit_status = (
            f"Grid Limit ({fmt_num(kpis.grid_limit_kw, 0)} kW) Met"
            if kpis.grid_limit_met
            else f"Exceeds Limit by {fmt_num(kpis.remaining_overload_kw, 1)} kW"
        )
        render_kpi_card(
            title="Grid Peak Demand",
            value=f"{fmt_num(kpis.original_peak_kw, 1)} → {fmt_num(kpis.new_grid_peak_kw, 1)} kW",
            subtext=f"{limit_status} (-{fmt_num(kpis.peak_reduction_kw, 1)} kW shaved)",
            status="ok" if kpis.grid_limit_met else "alert",
        )

    with mk2:
        is_zero_overload = (kpis.remaining_overload_hours == 0.0 and kpis.remaining_overload_kwh <= 0.05)
        render_kpi_card(
            title="Overload Eliminated",
            value=f"{fmt_num(100.0 if is_zero_overload else kpis.overload_eliminated_pct, 1)}% eliminated",
            subtext=(
                f"{fmt_num(kpis.remaining_overload_hours, 1)} hrs | "
                f"{fmt_num(kpis.remaining_overload_kwh, 0)} kWh left "
                f"(Before: {fmt_num(kpis.baseline_overload_hours, 1)} hrs)"
            ),
            status="ok" if is_zero_overload else "alert",
        )

    with mk3:
        render_kpi_card(
            title="Energy Supply Split",
            value=(
                f"Grid {fmt_num(kpis.grid_supply_share_pct, 0)}% | "
                f"Solar {fmt_num(kpis.solar_direct_share_pct, 0)}% | "
                f"Bat {fmt_num(kpis.battery_discharge_share_pct, 0)}% | "
                f"Gen {fmt_num(kpis.generator_supply_share_pct, 0)}%"
            ),
            subtext=f"Annual Consumption: {fmt_num(kpis.annual_consumption_kwh, 0)} kWh",
            status="default",
        )

    with mk4:
        if cfg.enable_financials and fin_kpis is not None:
            pb_txt = f"{fmt_num(fin_kpis.payback_years, 1)} yrs" if fin_kpis.payback_years is not None else "N/A"
            c_code = str(getattr(fin_kpis, "currency_code", "EUR") or "EUR")
            render_kpi_card(
                title="System Operation & Financials",
                value=f"{fmt_curr(fin_kpis.annual_savings_eur, c_code, signed=True)}/yr | {pb_txt}",
                subtext=(
                    f"BESS: {fmt_num(kpis.battery_equivalent_cycles, 1)} cyc | "
                    f"Gen: {fmt_num(kpis.generator_runtime_hours, 1)} hrs ({fmt_num(kpis.generator_fuel_total, 0)} {kpis.generator_fuel_unit})"
                ),
                status="ok" if fin_kpis.annual_savings_eur > 0 else "default",
            )
        else:
            render_kpi_card(
                title="System Operation",
                value=f"{fmt_num(kpis.battery_equivalent_cycles, 1)} cyc | {fmt_num(kpis.generator_runtime_hours, 1)} hrs",
                subtext=(
                    f"Gen Fuel: {fmt_num(kpis.generator_fuel_total, 0)} {kpis.generator_fuel_unit} "
                    f"({kpis.generator_starts_count} starts/yr)"
                ),
                status="default",
            )

    # 2. Collapsible Dispatch & Interaction Rules directly above Master Chart
    _render_interaction_rules_expander()

    # 3. Shared Synchronized 15-Minute Master Chart (isolated in fragment)
    _render_master_dispatch_chart_fragment(sim_res=sim_res)

    # 2b. Unified Phase Overview & Event Explorer (isolated in sibling fragment)
    render_unified_phase_overview_fragment(sim_res=sim_res)

    # 3. Compact System Comparison Table
    with st.container(border=True):
        st.markdown("##### :material/table_chart: System Comparison")
        if cfg.enable_financials and not sim_res.financial_table_df.empty:
            st.dataframe(
                sim_res.financial_table_df,
                use_container_width=True,
                hide_index=True,
            )
        else:
            st.dataframe(
                sim_res.summary_table_df,
                use_container_width=True,
                hide_index=True,
            )
