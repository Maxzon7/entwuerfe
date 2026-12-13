"""
Subtab 6: Financials top-level orchestrator and Supply Mix Bridge fragment
(`ui_sandbox/Combined_sandbox/ui/tabs/financials/view.py`).
"""

import pandas as pd
import streamlit as st

from ....domain.models import (
    CombinedFinancialConfig,
    CombinedSystemConfig,
    SystemUtilizationDiagnostics,
)
from ....simulation.analysis import compute_system_utilization_diagnostics
from ....simulation.finance import evaluate_combined_financials
from ....state import _activate_module_callback
from ..system_overview import render_supply_mix_and_utilization_overview
from .executive_overview import _render_subtab6_3_executive_overview
from .grid_tariffs import _render_subtab6_1_grid_tariffs
from .hardware_costs import _render_subtab6_2_hardware_costs
from .pillar_helpers import _get_curr_code, _render_master_cost_equation_bar


@st.fragment
def _render_subtab6_supply_mix_bridge_fragment(sim_res) -> None:
    """Collapsible Supply Mix, Asset Utilization & Physical vs. Financial Cost Share comparison table."""
    fk = sim_res.financial_kpis
    if fk is None:
        return
    curr = _get_curr_code(sim_res)

    with st.expander(":material/donut_large: Supply Mix, Asset Utilization & Financial Cost Share", expanded=False):
        render_supply_mix_and_utilization_overview(sim_res, key_prefix="subtab6")

        diag: SystemUtilizationDiagnostics = compute_system_utilization_diagnostics(sim_res)
        grid_opex = max(0.0, float(fk.combined_grid_total_eur))
        solar_opex = max(0.0, float(fk.solar_om_eur))
        bat_opex = max(0.0, float(fk.battery_om_eur))
        gen_opex = max(0.0, float(fk.generator_total_opex_eur))
        gross_opex_sum = max(1.0, grid_opex + solar_opex + bat_opex + gen_opex)

        bridge_df = pd.DataFrame([
            {
                "Source": "Grid Import",
                "Physical Energy (MWh/yr)": round(diag.grid_direct_kwh / 1000.0, 1),
                "Physical Share (%)": round(diag.grid_direct_pct, 1),
                f"Annual Operating Cost ({curr}/yr)": round(grid_opex, 0),
                "Annual Cost Share (%)": round((grid_opex / gross_opex_sum) * 100.0, 1),
                f"CAPEX ({curr})": round(0.0, 0),
            },
            {
                "Source": "Solar Direct",
                "Physical Energy (MWh/yr)": round(diag.solar_direct_kwh / 1000.0, 1),
                "Physical Share (%)": round(diag.solar_direct_pct, 1),
                f"Annual Operating Cost ({curr}/yr)": round(solar_opex - float(fk.solar_export_revenue_eur), 0),
                "Annual Cost Share (%)": round((solar_opex / gross_opex_sum) * 100.0, 1),
                f"CAPEX ({curr})": round(float(fk.solar_capex_eur), 0),
            },
            {
                "Source": "Battery Storage",
                "Physical Energy (MWh/yr)": round(diag.battery_discharge_kwh / 1000.0, 1),
                "Physical Share (%)": round(diag.battery_discharge_pct, 1),
                f"Annual Operating Cost ({curr}/yr)": round(bat_opex, 0),
                "Annual Cost Share (%)": round((bat_opex / gross_opex_sum) * 100.0, 1),
                f"CAPEX ({curr})": round(float(fk.battery_capex_eur), 0),
            },
            {
                "Source": "Generator Backup",
                "Physical Energy (MWh/yr)": round(diag.generator_direct_kwh / 1000.0, 1),
                "Physical Share (%)": round(diag.generator_direct_pct, 1),
                f"Annual Operating Cost ({curr}/yr)": round(gen_opex, 0),
                "Annual Cost Share (%)": round((gen_opex / gross_opex_sum) * 100.0, 1),
                f"CAPEX ({curr})": round(float(fk.generator_capex_eur), 0),
            },
        ])
        st.markdown("**Physical Energy Share (%) vs. Annual Operating Cost Share (%)**")
        st.caption(
            "Solar operating cost shows Solar O&M minus Export Feed-in Revenue; "
            "Cost Share (%) reflects each source's share of gross annual operating outflows."
        )
        st.dataframe(bridge_df, use_container_width=True, hide_index=True)


@st.fragment
def render_subtab6_financials(sim_res) -> None:
    """
    Renders Subtab 6: Financials (Lazy-loaded, @st.fragment isolated):
      - Live Master Cost & Savings Equation Bar
      - 3 Structured Inner Sub-Tabs modeled after Currentsituation_sandbox:
          * 6.1: Electricity Bill & Grid Tariffs (3-Zone: Inputs | Bill Sub-Ledger | Monthly Progression)
          * 6.2: System Hardware & Operating Costs (Solar, Battery, Generator & Avoided Grid Credit)
          * 6.3: Executive Summary & 15-Year Projection (8 KPIs, Component Matrix, Charts, 15Y Ledger)
    """
    cur_sys: CombinedSystemConfig = st.session_state["comb_system_cfg"]
    cur_fin: CombinedFinancialConfig = st.session_state["comb_fin_cfg"]
    # Upgrade in-memory CombinedFinancialConfig after hot reloads so new fields exist cleanly.
    for _k, _v in CombinedFinancialConfig().__dict__.items():
        if not hasattr(cur_fin, _k):
            setattr(cur_fin, _k, _v)
    is_fin_active = bool(cur_sys.enable_financials)

    if not is_fin_active:
        with st.container(border=True):
            f_col1, f_col2 = st.columns([2.5, 1.2])
            with f_col1:
                st.markdown(
                    "**Financials is currently paused for maximum simulation speed.** "
                    "Click **Activate Financials** to run the 4-Pillar Tariff billing, component investment breakdown, "
                    "monthly progression charts, and 15-year cashflow analysis."
                )
            with f_col2:
                st.button(
                    "Activate Financials",
                    icon=":material/power_settings_new:",
                    type="primary",
                    use_container_width=True,
                    key="comb_btn_activate_financials",
                    on_click=_activate_module_callback,
                    args=("comb_enable_financials_toggle",),
                )
        return

    _needs_fin_eval = (
        sim_res.financial_kpis is None
        or not hasattr(sim_res.financial_kpis, "dso_savings_eur")
        or not hasattr(sim_res.financial_kpis, "baseline_dso_vol_shoulder_eur")
        or not hasattr(sim_res.financial_kpis, "solar_pricing_mode")
        or getattr(sim_res.financial_kpis, "currency_code", None) != getattr(cur_fin, "currency_code", None)
        or getattr(sim_res, "dso_monthly_df", None) is None
        or sim_res.dso_monthly_df.empty
    )
    if _needs_fin_eval:
        evaluate_combined_financials(sim_res, cur_fin)

    # Top: Live Master Cost & Savings Equation Bar
    st.markdown(_render_master_cost_equation_bar(sim_res), unsafe_allow_html=True)

    # 3 Structured Financial Inner Views (lazy-switched so only the active view renders)
    fin_view_opts = [
        "1. Electricity Bill",
        "2. Hardware CAPEX & OPEX",
        "3. Lifecycle Overview",
    ]
    if hasattr(st, "segmented_control"):
        active_fin_view = st.segmented_control(
            "Financial Section",
            options=fin_view_opts,
            default=fin_view_opts[0],
            label_visibility="collapsed",
            key="comb_fin_active_section_ctrl",
        ) or fin_view_opts[0]
    else:
        active_fin_view = st.radio(
            "Financial Section",
            options=fin_view_opts,
            index=0,
            horizontal=True,
            label_visibility="collapsed",
            key="comb_fin_active_section_radio",
        )

    if active_fin_view == fin_view_opts[0]:
        _render_subtab6_1_grid_tariffs(sim_res, cur_sys, cur_fin)
    elif active_fin_view == fin_view_opts[1]:
        _render_subtab6_2_hardware_costs(sim_res, cur_sys, cur_fin)
    else:
        _render_subtab6_3_executive_overview(
            sim_res,
            cur_sys,
            cur_fin,
            supply_mix_bridge_renderer=_render_subtab6_supply_mix_bridge_fragment,
        )
