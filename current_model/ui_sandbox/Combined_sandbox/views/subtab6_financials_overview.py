"""
Subtab 6.2 dispatch, Subtab 6.3 (Executive 15-Year Overview & Charts),
and top-level `render_subtab6_financials` fragment orchestrator.
"""

import pandas as pd
import streamlit as st

from ..engine.cashflow_lifecycle import compute_15y_lifecycle_projection
from .state_and_helpers import (
    fmt_num,
    CombinedSystemConfig,
    CombinedFinancialConfig,
    SystemUtilizationDiagnostics,
    PdfReportOptions,
    build_combined_system_pdf_bytes,
    render_kpi_card,
    evaluate_combined_financials,
    compute_system_utilization_diagnostics,
    create_financial_cost_comparison_figure,
    create_financial_tco_trajectory_figure,
    create_financial_waterfall_bridge_figure,
    create_financial_monthly_cashflow_figure,
    get_or_build_figure,
    build_financial_chart_fp,
    _activate_module_callback,
)
from .subtab5_mix_and_rules import render_supply_mix_and_utilization_overview
from .subtab6_isolated_pillars import (
    _get_curr_code,
    _curr_prefix,
    _fmt_curr,
    _rename_df_currency_cols,
    _render_master_cost_equation_bar,
    _render_sub_ledger_html,
)
from .subtab6_financials_bill_and_hardware import (
    _apply_pending_fin_widget_sync,
    _render_subtab6_1_grid_tariffs,
)
from .subtab6_hardware_costs import _render_subtab6_2_hardware_costs


@st.fragment
def _render_financial_chart_gallery_fragment(sim_res) -> None:
    """Isolates financial chart perspective switching inside a lightweight fragment."""
    fk_gal = getattr(sim_res, "financial_kpis", None)
    h_gal = int(getattr(fk_gal, "analysis_horizon_years", 15) or 15)
    tco_lbl = f"{h_gal}-Year Cumulative TCO & Break-Even Trajectory"
    with st.container(border=True):
        st.markdown("##### :material/analytics: Financial Charts")
        gallery_choice = st.radio(
            "Visualization Perspective",
            options=[
                tco_lbl,
                "Annual Cost Bridge (Waterfall)",
                "4-Pillar Annual Cost Comparison",
                "12-Month Seasonal Cashflow",
            ],
            index=0,
            horizontal=True,
            key="comb_fin_chart_gallery_sel",
            label_visibility="collapsed",
        )

        fig_cache = st.session_state.setdefault("comb_figure_cache", {})
        fin_fp = (build_financial_chart_fp(sim_res), h_gal)
        if gallery_choice == tco_lbl:
            fig_fin = get_or_build_figure(fig_cache, "fin_tco_15y", fin_fp, lambda: create_financial_tco_trajectory_figure(sim_res))
        elif gallery_choice == "Annual Cost Bridge (Waterfall)":
            fig_fin = get_or_build_figure(fig_cache, "fin_waterfall", fin_fp, lambda: create_financial_waterfall_bridge_figure(sim_res))
        elif gallery_choice == "4-Pillar Annual Cost Comparison":
            fig_fin = get_or_build_figure(fig_cache, "fin_cost_comp", fin_fp, lambda: create_financial_cost_comparison_figure(sim_res))
        else:
            fig_fin = get_or_build_figure(fig_cache, "fin_monthly_cf", fin_fp, lambda: create_financial_monthly_cashflow_figure(sim_res))

        st.plotly_chart(
            fig_fin,
            use_container_width=True,
            config={
                "scrollZoom": False,
                "displayModeBar": "hover",
                "responsive": True,
            },
            key=f"comb_fin_gallery_{gallery_choice.replace(' ', '_').replace('(', '').replace(')', '').replace('-', '_').lower()}",
        )


@st.fragment
def _render_cashflow_table_expander_fragment(sim_res) -> None:
    """Isolates the N-year cashflow table behind a lazy expander + toggle to avoid unnecessary renders."""
    fk_cf = getattr(sim_res, "financial_kpis", None)
    h_cf = int(getattr(fk_cf, "analysis_horizon_years", 15) or 15)
    with st.expander(f":material/table_chart: {h_cf}-Year Cashflow Table", expanded=False):
        show_cf_tbl = st.checkbox(
            f"Show {h_cf}-Year Table",
            value=True,
            key="comb_fin_show_15y_ledger_chk",
        )
        if show_cf_tbl and sim_res.cashflow_15y_df is not None and not sim_res.cashflow_15y_df.empty:
            st.dataframe(
                _rename_df_currency_cols(sim_res.cashflow_15y_df, _get_curr_code(sim_res)),
                use_container_width=True,
                hide_index=True,
            )


@st.fragment
def _render_pdf_export_fragment(sim_res) -> None:
    """Renders an on-demand DRACBV Feasibility Study PDF export inside a lightweight fragment."""
    fk = getattr(sim_res, "financial_kpis", None)
    cfg = sim_res.system_config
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
    site_default = str(st.session_state.get("comb_active_load_label") or "Commercial Energy Facility")

    with st.container(border=True):
        st.markdown("##### :material/picture_as_pdf: Feasibility Study PDF Export (DRACBV)")
        st.caption(
            "Generates a DRACBV-branded A4 Feasibility Study PDF with executive KPIs, light-mode charts, "
            "cost breakdown, 15-year cashflow, and any saved Scenario A/B comparison."
        )
        c_site, c_opt, c_btn = st.columns([1.8, 1.4, 1.2])
        with c_site:
            site_name = st.text_input(
                "Project / Facility Name",
                value=st.session_state.get("comb_pdf_site_name", site_default),
                key="comb_pdf_site_name",
            )
        with c_opt:
            include_charts = st.checkbox(
                "Include Chart Snapshots",
                value=True,
                key="comb_pdf_include_charts",
            )
            include_ab = st.checkbox(
                "Include Saved A/B Appendix",
                value=bool(scen_sig),
                disabled=not bool(scen_sig),
                key="comb_pdf_include_ab",
            )

        pdf_sig = (
            round(float(sim_res.kpis.annual_consumption_kwh), 1),
            round(float(sim_res.kpis.new_grid_peak_kw), 2),
            round(float(cfg.grid_limit_kw), 2),
            bool(cfg.enable_solar),
            bool(cfg.enable_battery),
            bool(cfg.enable_generator),
            round(float(getattr(fk, "total_capex_eur", 0.0)), 2) if fk is not None else None,
            round(float(getattr(fk, "annual_savings_eur", 0.0)), 2) if fk is not None else None,
            round(float(getattr(fk, "tco_15y_savings_eur", 0.0)), 2) if fk is not None else None,
            getattr(fk, "currency_code", None) if fk is not None else None,
            scen_sig if include_ab else (),
            site_name.strip(),
            bool(include_charts),
        )
        if st.session_state.get("comb_cached_pdf_sig") != pdf_sig:
            st.session_state.pop("comb_cached_pdf_bytes", None)
            st.session_state["comb_cached_pdf_sig"] = pdf_sig

        with c_btn:
            st.write("")
            if "comb_cached_pdf_bytes" not in st.session_state:
                if st.button(
                    "Prepare Feasibility PDF",
                    icon=":material/picture_as_pdf:",
                    use_container_width=True,
                    key="comb_btn_prep_pdf",
                ):
                    try:
                        with st.spinner("Rendering DRACBV Feasibility PDF..."):
                            opts = PdfReportOptions(
                                site_name=(site_name or site_default).strip(),
                                include_charts=bool(include_charts),
                                include_15y_cashflow=True,
                                include_scenario_comparison=bool(include_ab),
                            )
                            st.session_state["comb_cached_pdf_bytes"] = build_combined_system_pdf_bytes(
                                sim_res=sim_res,
                                saved_scenarios=saved_scenarios if isinstance(saved_scenarios, dict) else None,
                                options=opts,
                            )
                    except (ImportError, OSError, RuntimeError) as exc:
                        st.error(f"PDF export unavailable: {exc}")
            if "comb_cached_pdf_bytes" in st.session_state:
                st.download_button(
                    label="Download Feasibility PDF",
                    data=st.session_state["comb_cached_pdf_bytes"],
                    file_name="DRACBV_Feasibility_Study.pdf",
                    mime="application/pdf",
                    icon=":material/download:",
                    use_container_width=True,
                    type="primary",
                    key="comb_btn_dl_pdf",
                )


@st.fragment
def _render_sensitivity_matrix_fragment(sim_res, cur_sys: CombinedSystemConfig, cur_fin: CombinedFinancialConfig) -> None:
    """On-demand 3x3 CAPEX vs. Electricity Price Sensitivity Matrix (NPV & Payback, <20 ms)."""
    fk = sim_res.financial_kpis
    if fk is None or not bool(getattr(fk, "projection_15y_available", True)):
        return
    curr = _get_curr_code(sim_res)
    h_yrs = int(getattr(fk, "analysis_horizon_years", 15) or 15)

    with st.expander(f":material/grid_on: 3x3 Sensitivity Matrix ({h_yrs}-Year NPV & Payback: CAPEX vs. Tariff)", expanded=False):
        if not st.checkbox("Compute 3x3 Sensitivity Matrix", value=False, key="comb_fin_sens_matrix_chk"):
            st.caption("Enable to evaluate CAPEX (-15% / 0% / +15%) vs. Electricity Tariff (-15% / 0% / +15%) without re-running dispatch.")
            return

        use_u = bool(getattr(cur_fin, "unified_inflation_mode", False))
        r_tar = float(getattr(cur_fin, "general_inflation_pct_pa", 2.0)) if use_u else float(cur_fin.tariff_escalation_pct_pa)
        r_om = float(getattr(cur_fin, "general_inflation_pct_pa", 2.0)) if use_u else float(cur_fin.om_inflation_pct_pa)
        ext_f = float(getattr(fk, "extrapolation_factor", 1.0) or 1.0)
        base_opex = float(fk.baseline_total_opex_eur) * ext_f
        comb_grid = float(fk.combined_grid_total_eur) * ext_f
        om_fuel = float(fk.system_om_and_fuel_y1_eur) * ext_f
        exp_rev = float(fk.solar_export_revenue_eur) * ext_f
        sol_deg = float(getattr(cur_sys, "solar_annual_deg_pct", cur_fin.system_degradation_pct_pa))
        bat_deg = float(getattr(cur_sys, "battery_annual_deg_pct", cur_fin.system_degradation_pct_pa))
        gen_deg = float(getattr(cur_sys, "generator_annual_deg_pct", 0.0))

        scales = [0.85, 1.00, 1.15]
        col_labels = ["Tariff -15%", "Base Tariff (0%)", "Tariff +15%"]
        row_labels = ["CAPEX -15%", "Base CAPEX (0%)", "CAPEX +15%"]
        rows = []
        for c_lbl, c_s in zip(row_labels, scales):
            row = {"Scenario": c_lbl}
            for t_lbl, t_s in zip(col_labels, scales):
                p = compute_15y_lifecycle_projection(
                    total_capex=float(fk.total_capex_eur) * c_s,
                    battery_aug_eur=float(fk.battery_augmentation_eur) * c_s,
                    aug_yr=int(cur_fin.battery_augmentation_year),
                    baseline_total_opex=base_opex * t_s,
                    combined_grid_total=comb_grid * t_s,
                    system_om_and_fuel_y1=om_fuel,
                    solar_export_rev_y1=exp_rev * t_s,
                    annual_savings=(base_opex * t_s) - (comb_grid * t_s + om_fuel - exp_rev * t_s),
                    sys_energy_y1=1.0,
                    solar_capex=float(fk.solar_capex_eur) * c_s,
                    solar_om_annual=float(fk.solar_om_eur),
                    solar_total_generation_kwh=0.0,
                    enable_solar=bool(cur_sys.enable_solar),
                    discount_rate_pct=float(cur_fin.discount_rate_pct),
                    tariff_escalation_pct_pa=r_tar,
                    om_inflation_pct_pa=r_om,
                    system_degradation_pct_pa=float(cur_fin.system_degradation_pct_pa),
                    horizon_years=h_yrs,
                    solar_degradation_pct_pa=sol_deg,
                    battery_degradation_pct_pa=bat_deg,
                    generator_degradation_pct_pa=gen_deg,
                    pv_inv_repl_eur=float(getattr(fk, "pv_inverter_replacement_eur", 0.0)) * c_s,
                    pv_inv_repl_yr=int(getattr(cur_fin, "pv_inverter_replacement_year", 12) or 12),
                    residual_value_eur=float(getattr(fk, "residual_value_eur", 0.0)) * c_s,
                )
                pb_s = f"{fmt_num(p['simple_payback_years'], 1)}y" if p["simple_payback_years"] is not None else "N/A"
                row[t_lbl] = f"NPV {_fmt_curr(p['npv_acc'], curr, signed=True)} | PB {pb_s}"
            rows.append(row)
        st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)


def _render_subtab6_3_executive_overview(sim_res, cur_sys: CombinedSystemConfig, cur_fin: CombinedFinancialConfig) -> None:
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

    max_inf_active = float(getattr(cur_fin, "general_inflation_pct_pa", 2.0)) if getattr(cur_fin, "unified_inflation_mode", False) else max(float(cur_fin.tariff_escalation_pct_pa), float(cur_fin.om_inflation_pct_pa))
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
    _render_subtab6_supply_mix_bridge_fragment(sim_res)

    # Interactive Financial Chart Gallery (isolated fragment)
    _render_financial_chart_gallery_fragment(sim_res)

    # On-demand 3x3 Sensitivity Matrix (isolated fragment)
    _render_sensitivity_matrix_fragment(sim_res, cur_sys, cur_fin)

    # Expandable N-Year Cashflow Table (isolated fragment)
    _render_cashflow_table_expander_fragment(sim_res)

    # On-demand DRACBV Feasibility Study PDF Export (isolated fragment)
    _render_pdf_export_fragment(sim_res)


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
        _render_subtab6_3_executive_overview(sim_res, cur_sys, cur_fin)
