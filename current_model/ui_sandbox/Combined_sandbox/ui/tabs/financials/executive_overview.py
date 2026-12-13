"""
Subtab 6.3 Executive Summary, 15-Year Dynamics & Component Cost Matrix
(`ui_sandbox/Combined_sandbox/ui/tabs/financials/executive_overview.py`).
"""

import pandas as pd
import streamlit as st

try:
    from ui.common.cards import render_kpi_card
except ImportError:
    from current_model.ui.common.cards import render_kpi_card

from ....domain.formatting import fmt_num
from ....domain.models import CombinedFinancialConfig, CombinedSystemConfig
from ....simulation.finance import evaluate_combined_financials
from .pdf_and_charts import (
    _render_cashflow_table_expander_fragment,
    _render_financial_chart_gallery_fragment,
    _render_pdf_export_fragment,
)
from .pillar_helpers import _curr_prefix, _fmt_curr, _get_curr_code, _render_sub_ledger_html


def _render_subtab6_3_executive_overview(
    sim_res,
    cur_sys: CombinedSystemConfig,
    cur_fin: CombinedFinancialConfig,
    supply_mix_bridge_renderer=None,
) -> None:
    """Sub-Tab 6.3: Executive Summary, 15-Year Dynamics, Component Cost Matrix & Financial Charts."""
    fin_kpis_pre = sim_res.financial_kpis
    is_full_yr = bool(getattr(fin_kpis_pre, "is_full_year", True))
    rec_days = float(getattr(fin_kpis_pre, "recorded_days", 365.0) or 365.0)
    billed_mos = int(getattr(fin_kpis_pre, "billed_months_count", 12) or 12)

    if not is_full_yr:
        with st.container(border=True):
            c_gate_txt, c_gate_tog = st.columns([2.2, 1.4])
            with c_gate_txt:
                st.markdown(
                    f"**:material/calendar_month: Partial-Year Dataset ({rec_days:.0f} days / {billed_mos} mo):** "
                    f"At least **350 days** of recorded load data are required for an unextrapolated 15-year financial projection."
                )
            with c_gate_tog:
                allow_ovr = st.toggle(
                    "Allow 15-Year Extrapolation from Partial-Year Data (Manual Override)",
                    value=bool(getattr(cur_fin, "allow_partial_year_15y_extrapolation", False)),
                    key="comb_fin_allow_partial_15y_toggle",
                )
            if allow_ovr != bool(getattr(cur_fin, "allow_partial_year_15y_extrapolation", False)):
                cur_fin.allow_partial_year_15y_extrapolation = bool(allow_ovr)
                evaluate_combined_financials(sim_res, cur_fin)
                st.session_state.pop("comb_cached_excel_bytes", None)
                st.rerun(scope="fragment")

        fin_kpis_pre = sim_res.financial_kpis
        if not bool(getattr(fin_kpis_pre, "projection_15y_available", True)):
            st.info(
                f":material/lock: **15-Year Financial Overview Paused ({rec_days:.0f} / 350 days recorded):** "
                f"Sub-Tabs **6.1 Electricity Bill** and **6.2 Hardware & Running Costs** show exact billing for your {billed_mos}-month period. "
                f"Upload at least 350 days of data (or enable the manual override toggle above) to project 15 years forward."
            )
            return

    if bool(getattr(fin_kpis_pre, "is_extrapolated_15y", False)):
        ext_f = float(getattr(fin_kpis_pre, "extrapolation_factor", 1.0) or 1.0)
        st.warning(
            f":material/warning: **Manual Override Active — 15-Year Projection Extrapolated from {rec_days:.0f} Days ({ext_f:.2f}x):** "
            f"Annualized values for the 15-year trajectory are linearly scaled strictly from your recorded {rec_days:.0f}-day dataset and may contain seasonal bias."
        )

    # Long-Term Horizon, Inflation & Lifecycle Form
    use_split_inf = not bool(getattr(cur_fin, "unified_inflation_mode", True))
    split_inf_toggle = bool(st.session_state.get("comb_fin_split_inf_toggle", use_split_inf))

    with st.form("comb_fin_longterm_form"):
        st.markdown("##### :material/trending_up: Analysis Horizon, Inflation & Lifecycle")
        if split_inf_toggle:
            lt1, lt2, lt3, lt4, lt_btn = st.columns([0.9, 1.0, 1.0, 0.9, 1.1])
            with lt1:
                horizon_in = st.number_input(
                    "Horizon (Years)",
                    min_value=5, max_value=30, value=int(getattr(cur_fin, "analysis_horizon_years", 15) or 15), step=1,
                    key="comb_fin_horizon_yrs",
                    help="Project evaluation horizon (5–30 years; default 15).",
                )
            with lt2:
                tariff_esc = st.number_input(
                    "Tariff Escalation (% p.a.)",
                    min_value=0.0, max_value=15.0, value=float(cur_fin.tariff_escalation_pct_pa), step=0.5,
                    key="comb_fin_tariff_esc",
                    help="Annual electricity & grid tariff inflation.",
                )
            with lt3:
                om_inf = st.number_input(
                    "O&M Inflation (% p.a.)",
                    min_value=0.0, max_value=15.0, value=float(cur_fin.om_inflation_pct_pa), step=0.5,
                    key="comb_fin_om_inf",
                    help="Annual inflation for hardware maintenance and fuel.",
                )
            with lt4:
                disc_rate = st.number_input(
                    "Discount Rate (%)",
                    min_value=0.0, max_value=20.0, value=float(cur_fin.discount_rate_pct), step=0.5,
                    key="comb_fin_disc_rate",
                )
            with lt_btn:
                st.write("")
                st.write("")
                lt_submitted = st.form_submit_button(
                    "Update Projection",
                    icon=":material/refresh:",
                    type="primary",
                    use_container_width=True,
                )
            gen_inf_val = float(getattr(cur_fin, "general_inflation_pct_pa", 2.0))
        else:
            lt1, lt2, lt3, lt_btn = st.columns([1.0, 1.1, 1.0, 1.1])
            with lt1:
                horizon_in = st.number_input(
                    "Horizon (Years)",
                    min_value=5, max_value=30, value=int(getattr(cur_fin, "analysis_horizon_years", 15) or 15), step=1,
                    key="comb_fin_horizon_yrs",
                    help="Project evaluation horizon (5–30 years; default 15).",
                )
            with lt2:
                gen_inf_val = st.number_input(
                    "Inflation (% p.a.)",
                    min_value=0.0, max_value=15.0, value=float(getattr(cur_fin, "general_inflation_pct_pa", 2.0)), step=0.5,
                    key="comb_fin_gen_inf",
                    help="Uniform annual inflation applied to electricity tariffs, grid fees, O&M, and fuel.",
                )
            with lt3:
                disc_rate = st.number_input(
                    "Discount Rate (%)",
                    min_value=0.0, max_value=20.0, value=float(cur_fin.discount_rate_pct), step=0.5,
                    key="comb_fin_disc_rate",
                )
            with lt_btn:
                st.write("")
                st.write("")
                lt_submitted = st.form_submit_button(
                    "Update Projection",
                    icon=":material/refresh:",
                    type="primary",
                    use_container_width=True,
                )
            tariff_esc = gen_inf_val
            om_inf = gen_inf_val

        opt1, opt2, opt3 = st.columns([1.2, 1.2, 1.4])
        with opt1:
            inc_resid = st.checkbox(
                "Include Residual Value at End of Horizon",
                value=bool(getattr(cur_fin, "include_residual_value", False)),
                key="comb_fin_inc_resid_chk",
                help="Linear remaining-life credit in the final year (PV 25y, BESS 12y, Gen 15y) for fair short-horizon comparisons.",
            )
        with opt2:
            en_pv_inv_r = st.checkbox(
                "Plan PV Inverter Replacement",
                value=bool(getattr(cur_fin, "enable_pv_inverter_replacement", False)),
                disabled=not cur_sys.enable_solar,
                key="comb_fin_pv_inv_repl_chk",
                help="Optional mid-life PV inverter replacement (recommended for horizons > 15 years).",
            )
        with opt3:
            pv_inv_yr = st.number_input(
                "Inverter Replacement Year",
                min_value=5, max_value=25, value=int(getattr(cur_fin, "pv_inverter_replacement_year", 12) or 12), step=1,
                disabled=not (cur_sys.enable_solar and en_pv_inv_r),
                key="comb_fin_pv_inv_repl_yr",
            )

    if lt_submitted:
        cur_fin.analysis_horizon_years = int(horizon_in)
        cur_fin.unified_inflation_mode = not bool(split_inf_toggle)
        cur_fin.general_inflation_pct_pa = float(gen_inf_val)
        cur_fin.tariff_escalation_pct_pa = float(tariff_esc)
        cur_fin.om_inflation_pct_pa = float(om_inf)
        cur_fin.discount_rate_pct = float(disc_rate)
        cur_fin.include_residual_value = bool(inc_resid)
        cur_fin.enable_pv_inverter_replacement = bool(en_pv_inv_r)
        cur_fin.pv_inverter_replacement_year = int(pv_inv_yr)
        st.session_state["comb_fin_applied"] = True
        evaluate_combined_financials(sim_res, cur_fin)
        st.session_state.pop("comb_cached_excel_bytes", None)
        st.rerun(scope="fragment")

    split_inf_new = st.toggle(
        "Separate Electricity Tariff Escalation vs. O&M Inflation",
        value=use_split_inf,
        key="comb_fin_split_inf_toggle",
        help="Off (default) = single uniform Inflation (% p.a.) for tariffs, O&M, and fuel; On = separate rates.",
    )
    if split_inf_new != use_split_inf:
        cur_fin.unified_inflation_mode = not bool(split_inf_new)
        evaluate_combined_financials(sim_res, cur_fin)
        st.session_state.pop("comb_cached_excel_bytes", None)
        st.rerun(scope="fragment")

    # Single-Source-of-Truth Degradation Summary & Nominal/Real Plausibility Check
    sol_d_txt = f"Solar {float(getattr(cur_sys, 'solar_annual_deg_pct', 0.4)):.2f}%/yr" if cur_sys.enable_solar else "Solar Off"
    bat_d_txt = f"Battery {float(getattr(cur_sys, 'battery_annual_deg_pct', 1.5)):.2f}%/yr (resets on repowering)" if cur_sys.enable_battery else "Battery Off"
    gen_d_txt = f"Gen {float(getattr(cur_sys, 'generator_annual_deg_pct', 0.0)):.2f}%/yr" if cur_sys.enable_generator else "Gen Off"
    st.caption(f":material/verified: **Active Component Aging (from Tabs 2–4):** {sol_d_txt} | {bat_d_txt} | {gen_d_txt}")

    max_inf_active = (
        float(getattr(cur_fin, "general_inflation_pct_pa", 2.0))
        if getattr(cur_fin, "unified_inflation_mode", False)
        else max(float(cur_fin.tariff_escalation_pct_pa), float(cur_fin.om_inflation_pct_pa))
    )
    if float(cur_fin.discount_rate_pct) <= max_inf_active:
        st.caption(
            f":material/info: **Plausibility Note:** Discount rate ({cur_fin.discount_rate_pct:.1f}%) is at or below "
            f"inflation ({max_inf_active:.1f}%), implying a zero/negative real discount rate — verify NPV sensitivity for long horizons."
        )

    fin_kpis = sim_res.financial_kpis
    curr = _get_curr_code(sim_res)
    c_pref = _curr_prefix(curr)

    # Economic Bottleneck Alert (Automatic Diagnostic)
    if cur_sys.enable_battery and fin_kpis.battery_om_eur > 0:
        bat_om = fin_kpis.battery_om_eur
        gross_sav = fin_kpis.gross_bill_savings_y1_eur
        bat_capex = fin_kpis.battery_capex_eur
        if bat_om > 0.5 * max(1.0, gross_sav) or (gross_sav > 0 and fin_kpis.annual_savings_eur <= 0):
            st.warning(
                f"**:material/lightbulb: Economic Bottleneck Alert:** Annual battery OPEX ({_fmt_curr(bat_om, curr)}/yr from {_fmt_curr(bat_capex, curr)} CAPEX) "
                f"consumes {fmt_num(bat_om / max(1.0, gross_sav) * 100.0, 1)}% of the gross electricity bill savings ({_fmt_curr(gross_sav, curr)}/yr). "
                f"Tip: Selecting an 80% battery capacity target or pairing a smaller battery with a peaking generator "
                f"substantially reduces CAPEX and OPEX."
            )

    st.markdown("##### :material/account_balance: Financial Summary")

    # Single Clear 4-Card Headline Overview
    fk1, fk2, fk3, fk4 = st.columns(4)
    pb_str = f"{fmt_num(fin_kpis.payback_years, 1)} yrs" if fin_kpis.payback_years is not None else "N/A"
    disc_pb_str = f"{fmt_num(fin_kpis.discounted_payback_years, 1)} yrs" if fin_kpis.discounted_payback_years is not None else "N/A"
    irr_str = f"{fmt_num(fin_kpis.irr_15y_pct, 1)}%" if fin_kpis.irr_15y_pct is not None else "N/A"
    with fk1:
        capex_subtext = (
            f"Gross: {_fmt_curr(fin_kpis.gross_capex_eur, curr)} | Avoided: -{_fmt_curr(fin_kpis.avoided_grid_upgrade_capex_eur, curr)}"
            if fin_kpis.avoided_grid_upgrade_capex_eur > 0
            else f"Solar: {_fmt_curr(fin_kpis.solar_capex_eur, curr)} | Battery: {_fmt_curr(fin_kpis.battery_capex_eur, curr)} | Gen: {_fmt_curr(fin_kpis.generator_capex_eur, curr)}"
        )
        render_kpi_card(
            title="Total CAPEX",
            value=_fmt_curr(fin_kpis.total_capex_eur, curr),
            subtext=capex_subtext,
            status="default",
        )
    yr_lbl = f"{billed_mos} mo" if not is_full_yr else "yr"
    yr_title = f"({billed_mos} mo)" if not is_full_yr else "(Year 1)"
    with fk2:
        render_kpi_card(
            title=f"Period Savings {yr_title}" if not is_full_yr else "Annual Savings (Year 1)",
            value=f"{_fmt_curr(fin_kpis.annual_savings_eur, curr, signed=True)} / {yr_lbl}",
            subtext=f"New OPEX: {_fmt_curr(fin_kpis.total_annual_opex_eur, curr)} vs. {_fmt_curr(fin_kpis.baseline_total_opex_eur, curr)} current situation",
            status="ok" if fin_kpis.annual_savings_eur > 0 else "alert",
        )
    with fk3:
        render_kpi_card(
            title="Payback Period",
            value=pb_str,
            subtext="Years until CAPEX is paid back",
            status="ok" if fin_kpis.payback_years is not None else "alert",
        )
    horizon_yrs = int(getattr(fin_kpis, "analysis_horizon_years", 15) or 15)
    with fk4:
        render_kpi_card(
            title=f"{horizon_yrs}-Year Net Profit",
            value=_fmt_curr(fin_kpis.tco_15y_savings_eur, curr, signed=True),
            subtext=f"{horizon_yrs}Y total cost: {_fmt_curr(fin_kpis.tco_15y_combined_eur, curr)} vs. {_fmt_curr(fin_kpis.tco_15y_baseline_eur, curr)} current situation",
            status="ok" if fin_kpis.tco_15y_savings_eur > 0 else "alert",
        )

    if cur_fin.strict_grid_congestion_mode:
        if fin_kpis.grid_congestion_compliant:
            st.success(
                f":material/verified: **Strict Grid Congestion Lock Active — Compliant:** "
                f"System stays within the {fmt_num(cur_sys.grid_limit_kw, 0)} kW contracted limit all year without grid upgrades."
            )
        else:
            st.error(
                f":material/gpp_bad: **Strict Grid Congestion Lock Active — Violation:** "
                f"Grid peak reaches {fmt_num(sim_res.kpis.new_grid_peak_kw, 1)} kW (+{fmt_num(fin_kpis.grid_congestion_breach_kw, 1)} kW over limit). "
                f"Avoided grid upgrade CAPEX is locked at {_fmt_curr(0, curr)}; adjust Battery, Generator, or Load Mix in Tab 5."
            )

    # Complete Component & Cost Summary Matrix
    with st.container(border=True):
        st.markdown("##### :material/summarize: System Cost Summary")
        comp_rows = [
            {"cells": ["1. Electricity Supply (Retailer)", _fmt_curr(0, curr, html=True), _fmt_curr(fin_kpis.baseline_pillar1_supply_eur, curr, html=True), _fmt_curr(fin_kpis.combined_pillar1_supply_eur, curr, html=True), _fmt_curr(fin_kpis.baseline_pillar1_supply_eur - fin_kpis.combined_pillar1_supply_eur, curr, signed=True, html=True)], "highlight": "#22C55E" if fin_kpis.baseline_pillar1_supply_eur > fin_kpis.combined_pillar1_supply_eur else None},
            {"cells": ["2. Grid Network (DSO &amp; Peaks)", f"-{_fmt_curr(fin_kpis.avoided_grid_upgrade_capex_eur, curr, html=True)}" if fin_kpis.avoided_grid_upgrade_capex_eur > 0 else _fmt_curr(0, curr, html=True), _fmt_curr(fin_kpis.baseline_pillar2_dso_eur, curr, html=True), _fmt_curr(fin_kpis.combined_pillar2_dso_eur, curr, html=True), _fmt_curr(fin_kpis.baseline_pillar2_dso_eur - fin_kpis.combined_pillar2_dso_eur, curr, signed=True, html=True)], "highlight": "#22C55E" if fin_kpis.baseline_pillar2_dso_eur > fin_kpis.combined_pillar2_dso_eur else None},
            {"cells": ["3. Metering &amp; Statutory Taxes", _fmt_curr(0, curr, html=True), _fmt_curr(fin_kpis.baseline_pillar3_metering_eur + fin_kpis.baseline_pillar4_taxes_eur, curr, html=True), _fmt_curr(fin_kpis.combined_pillar3_metering_eur + fin_kpis.combined_pillar4_taxes_eur, curr, html=True), _fmt_curr((fin_kpis.baseline_pillar3_metering_eur + fin_kpis.baseline_pillar4_taxes_eur) - (fin_kpis.combined_pillar3_metering_eur + fin_kpis.combined_pillar4_taxes_eur), curr, signed=True, html=True)], "highlight": "#22C55E" if fin_kpis.baseline_pillar4_taxes_eur > fin_kpis.combined_pillar4_taxes_eur else None},
            {"cells": ["4. Solar PV System (OPEX)", _fmt_curr(fin_kpis.solar_capex_eur, curr, html=True), _fmt_curr(0, curr, html=True), _fmt_curr(fin_kpis.solar_om_eur, curr, html=True), f"-{_fmt_curr(fin_kpis.solar_om_eur, curr, html=True)}" if fin_kpis.solar_om_eur > 0 else _fmt_curr(0, curr, html=True)], "highlight": "#EF4444" if fin_kpis.solar_om_eur > 0 else None},
            {"cells": ["5. Battery Storage BESS (OPEX)", _fmt_curr(fin_kpis.battery_capex_eur, curr, html=True), _fmt_curr(0, curr, html=True), _fmt_curr(fin_kpis.battery_om_eur, curr, html=True), f"-{_fmt_curr(fin_kpis.battery_om_eur, curr, html=True)}" if fin_kpis.battery_om_eur > 0 else _fmt_curr(0, curr, html=True)], "highlight": "#EF4444" if fin_kpis.battery_om_eur > 0 else None},
            {"cells": ["6. Peaking Generator (Fuel &amp; Service OPEX)", _fmt_curr(fin_kpis.generator_capex_eur, curr, html=True), _fmt_curr(0, curr, html=True), _fmt_curr(fin_kpis.generator_total_opex_eur, curr, html=True), f"-{_fmt_curr(fin_kpis.generator_total_opex_eur, curr, html=True)}" if fin_kpis.generator_total_opex_eur > 0 else _fmt_curr(0, curr, html=True)], "highlight": "#EF4444" if fin_kpis.generator_total_opex_eur > 0 else None},
            {"cells": ["7. Solar Export Feed-in Revenue", _fmt_curr(0, curr, html=True), _fmt_curr(0, curr, html=True), f"-{_fmt_curr(fin_kpis.solar_export_revenue_eur, curr, html=True)}" if fin_kpis.solar_export_revenue_eur > 0 else _fmt_curr(0, curr, html=True), f"+{_fmt_curr(fin_kpis.solar_export_revenue_eur, curr, html=True)}" if fin_kpis.solar_export_revenue_eur > 0 else _fmt_curr(0, curr, html=True)], "highlight": "#22C55E" if fin_kpis.solar_export_revenue_eur > 0 else None},
        ]
        st.markdown(
            _render_sub_ledger_html(
                header_title="CAPEX &amp; Annual OPEX by Component",
                columns=["Cost Component", "CAPEX", "Current Situation (/yr)", "With System (/yr)", "Annual Impact (/yr)"],
                rows=comp_rows,
                footer_cells=[
                    "= TOTAL COMBINED SYSTEM (NET)",
                    _fmt_curr(fin_kpis.total_capex_eur, curr, html=True),
                    f"{_fmt_curr(fin_kpis.baseline_total_opex_eur, curr, html=True)}/yr",
                    f"{_fmt_curr(fin_kpis.total_annual_opex_eur, curr, html=True)}/yr",
                    f"{_fmt_curr(fin_kpis.annual_savings_eur, curr, signed=True, html=True)}/yr",
                ],
                accent_color="#10B981",
                is_enabled=True,
                currency_code=curr,
            ),
            unsafe_allow_html=True,
        )

    # Secondary Technical & Contract Indicators (collapsed by default for clean screen clarity)
    with st.expander(":material/analytics: Additional Financial & Contract Indicators (NPV, IRR, LCOE & Contract Split)", expanded=False):
        cong_val = (
            f"Compliant (0 breach mos, Peak {fmt_num(sim_res.kpis.new_grid_peak_kw, 1)} <= {fmt_num(cur_sys.grid_limit_kw, 0)} kW)"
            if fin_kpis.grid_congestion_compliant
            else f"Breach (+{fmt_num(fin_kpis.grid_congestion_breach_kw, 1)} kW across {fin_kpis.grid_congestion_breach_months} mos)"
        )
        ind_df = pd.DataFrame([
            {"Indicator": "Discounted Payback Period", "Value": disc_pb_str, "Notes": f"Break-even discounted at {fmt_num(cur_fin.discount_rate_pct, 1)}% p.a."},
            {"Indicator": f"{horizon_yrs}-Year NPV & IRR", "Value": f"{_fmt_curr(fin_kpis.npv_15y_eur, curr, signed=True)} | IRR: {irr_str}", "Notes": f"Discounted net present value at {fmt_num(cur_fin.discount_rate_pct, 1)}%"},
            {"Indicator": f"{horizon_yrs}-Year Benefit-Cost Ratio (BCR)", "Value": f"{fmt_num(fin_kpis.benefit_cost_ratio_15y, 2)}x", "Notes": "Discounted gross benefits divided by total lifecycle costs (CAPEX + O&M + Repowering)"},
            {"Indicator": "On-Site Energy Cost vs. Grid", "Value": f"{c_pref}{fmt_num(fin_kpis.system_lcoe_eur_kwh, 3)} / kWh", "Notes": f"Effective grid rate: {c_pref}{fmt_num(fin_kpis.effective_blended_grid_rate_eur_kwh, 3)} / kWh"},
            {"Indicator": "Peak Shaving Cost Efficiency", "Value": f"{_fmt_curr(fin_kpis.annualized_cost_per_shaved_kw_eur, curr)} / kW/yr", "Notes": f"Peak demand reduced by {fmt_num(sim_res.kpis.peak_reduction_kw, 1)} kW"},
            {"Indicator": "DSO Contract Savings (Isolated)", "Value": f"{_fmt_curr(fin_kpis.dso_savings_eur, curr, signed=True)} / yr ({fmt_num(fin_kpis.dso_savings_pct, 1, signed=True)}%)", "Notes": f"New DSO grid bill: {_fmt_curr(fin_kpis.combined_pillar2_dso_eur, curr)}/yr"},
            {"Indicator": "Supplier Commodity Savings (Isolated)", "Value": f"{_fmt_curr(fin_kpis.supplier_savings_eur, curr, signed=True)} / yr ({fmt_num(fin_kpis.supplier_savings_pct, 1, signed=True)}%)", "Notes": f"New energy bill: {_fmt_curr(fin_kpis.combined_pillar1_supply_eur, curr)}/yr"},
            {"Indicator": "Grid Congestion Compliance", "Value": cong_val, "Notes": "Checks whether all 12 monthly peaks stay within contracted grid limit"},
        ])
        st.dataframe(ind_df, use_container_width=True, hide_index=True)

    # Supply Mix, Asset Utilization & Financial Cost Share Bridge (collapsible fragment)
    if supply_mix_bridge_renderer is not None:
        supply_mix_bridge_renderer(sim_res)

    # Interactive Financial Chart Gallery (isolated fragment)
    _render_financial_chart_gallery_fragment(sim_res)

    # Expandable N-Year Cashflow Table (isolated fragment)
    _render_cashflow_table_expander_fragment(sim_res)

    # On-demand DRACBV Feasibility Study PDF Export (isolated fragment)
    _render_pdf_export_fragment(sim_res)
