"""
Level 3 permanent master output section and Dispatch Interaction Rules expander
(`ui_sandbox/Combined_sandbox/ui/layout/master_output.py`).
"""

import numpy as np
import streamlit as st

try:
    from ui.common.cards import render_kpi_card
except ImportError:
    from current_model.ui.common.cards import render_kpi_card

from ...domain.constants import RULE1_OPTIONS, RULE2_OPTIONS, RULE3_OPTIONS
from ...domain.formatting import fmt_curr, fmt_num
from ...domain.models import InteractionRulesConfig
from .master_dispatch_chart import _render_master_dispatch_chart_fragment
from .phase_overview import render_unified_phase_overview_fragment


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
