"""
Subtab 6.2 Hardware & Running Costs orchestrator: Generator expander, Subsidies expander,
pricing-mode switcher, form commit logic, and isolated economics dispatch
(`ui_sandbox/Combined_sandbox/ui/tabs/financials/hardware_costs.py`).
"""

import streamlit as st

from ....domain.formatting import fmt_num
from ....domain.models import CombinedFinancialConfig, CombinedSystemConfig
from ....simulation.finance import evaluate_combined_financials
from .component_economics import _render_isolated_component_economics_fragment
from .hardware_costs_sections import (
    _render_battery_capex_expander,
    _render_solar_capex_expander,
    _render_subtab6_2_currency_guard,
)
from .pillar_helpers import _curr_prefix, _fmt_curr, _get_curr_code, _render_sub_ledger_html


def _render_generator_capex_expander(
    cur_sys: CombinedSystemConfig,
    cur_fin: CombinedFinancialConfig,
    fk,
    kpis,
    curr: str,
    c_html: str,
    sel_gen_mode: str,
):
    """Renders Section 3 of the Hardware Costs form: Peaking Generator CAPEX & OPEX."""
    gen_badge = f"{fmt_num(cur_sys.generator_rated_kw, 0)} kW {cur_sys.fuel_type} Active" if cur_sys.enable_generator else f"INACTIVE — {_fmt_curr(0, curr)}"
    with st.expander(f":material/power: Generator CAPEX & OPEX ({gen_badge})", expanded=cur_sys.enable_generator):
        st.info(
            f":material/info: **Technical Profile:** Rated Power: **{fmt_num(cur_sys.generator_rated_kw, 0)} kW** "
            f"| Fuel: **{cur_sys.fuel_type}** "
            f"| Simulated Runtime: **{fmt_num(kpis.generator_runtime_hours, 1)} hrs/yr** ({kpis.generator_starts_count} starts/yr)",
        )
        gn_in, gn_led = st.columns([0.46, 0.54], gap="large")
        with gn_in:
            gen_model = "Monthly Rental (OPEX)" if sel_gen_mode == "rental" else "Purchase (CAPEX)"
            gen_capex = float(cur_fin.generator_capex_eur)
            gen_rent = float(cur_fin.generator_rental_eur_month)
            gen_rent_active_only = bool(getattr(cur_fin, "generator_rental_active_months_only", False))
            gen_maint = float(cur_fin.generator_maintenance_eur_per_hour)
            gen_lump_capex = float(cur_fin.generator_lump_sum_capex_eur)
            gen_lump_svc = float(cur_fin.generator_lump_sum_service_opex_eur_year)

            fuel_pr = st.number_input(
                f"Fuel Price ({curr}/{kpis.generator_fuel_unit})",
                min_value=0.0, max_value=1e8, value=float(cur_fin.fuel_price_eur_per_unit), step=0.05, format="%.2f",
                key="comb_fin_gen_fuel", disabled=not cur_sys.enable_generator,
            )
            if sel_gen_mode == "purchase":
                g_c1, g_c2 = st.columns(2)
                with g_c1:
                    gen_capex = st.number_input(
                        f"Generator CAPEX (Purchase Price, {curr})",
                        min_value=0.0, max_value=1e12, value=gen_capex, step=1000.0,
                        key="comb_fin_gen_capex", disabled=not cur_sys.enable_generator,
                    )
                with g_c2:
                    gen_maint = st.number_input(
                        f"Maintenance ({curr}/op hr)",
                        min_value=0.0, max_value=1e9, value=gen_maint, step=0.5,
                        key="comb_fin_gen_maint", disabled=not cur_sys.enable_generator,
                    )
            elif sel_gen_mode == "rental":
                g_c1, g_c2 = st.columns(2)
                with g_c1:
                    gen_rent = st.number_input(
                        f"Monthly Rental ({curr}/mo)",
                        min_value=0.0, max_value=1e11, value=gen_rent, step=100.0,
                        key="comb_fin_gen_rent", disabled=not cur_sys.enable_generator,
                    )
                with g_c2:
                    gen_maint = st.number_input(
                        f"Maintenance ({curr}/op hr)",
                        min_value=0.0, max_value=1e9, value=gen_maint, step=0.5,
                        key="comb_fin_gen_maint", disabled=not cur_sys.enable_generator,
                    )
                gen_rent_active_only = st.checkbox(
                    "Charge Rental Only in Active Months (Runtime > 0)",
                    value=gen_rent_active_only,
                    key="comb_fin_gen_rent_active_only",
                    disabled=not cur_sys.enable_generator,
                    help="Monthly rental is only charged in months where the generator actually runs (runtime > 0 hrs).",
                )
            else:
                go_1, go_2 = st.columns(2)
                with go_1:
                    gen_lump_capex = st.number_input(
                        f"Lump-Sum Generator CAPEX ({curr})",
                        min_value=0.0, max_value=1e12, value=gen_lump_capex, step=1000.0,
                        key="comb_fin_gen_lump_capex", disabled=not cur_sys.enable_generator,
                    )
                with go_2:
                    gen_lump_svc = st.number_input(
                        f"Lump-Sum Annual Service OPEX ({curr}/yr)",
                        min_value=0.0, max_value=1e12, value=gen_lump_svc, step=500.0,
                        key="comb_fin_gen_lump_svc", disabled=not cur_sys.enable_generator,
                        help="Replaces hourly service & rental fees with an annual lump sum while keeping simulated fuel cost dynamic.",
                    )

        with gn_led:
            capex_desc = (
                "Lump-Sum CAPEX Override"
                if cur_fin.generator_lump_sum_capex_eur > 0.0 and cur_fin.generator_cost_model == "Purchase (CAPEX)"
                else ("One-off CAPEX" if cur_fin.generator_cost_model == "Purchase (CAPEX)" else "Rental mode (CAPEX = 0)")
            )
            svc_desc = (
                "Lump-Sum Annual Service Override"
                if cur_fin.generator_lump_sum_service_opex_eur_year > 0.0
                else f"{fmt_num(kpis.generator_runtime_hours, 1)} hrs &times; {c_html}{fmt_num(cur_fin.generator_maintenance_eur_per_hour, 2)}/hr"
            )
            rent_months_label = (
                f"{int(round(fk.generator_rental_cost_eur / cur_fin.generator_rental_eur_month))} active mos"
                if (cur_fin.generator_rental_active_months_only and cur_fin.generator_rental_eur_month > 0.0 and cur_fin.generator_cost_model == "Monthly Rental (OPEX)")
                else "12 mos"
            )
            gen_rows = [
                {"group": f"Acquisition ({fk.generator_pricing_mode})"},
                {"cells": ["3.1 Generator Purchase (CAPEX)", capex_desc, "&mdash;", _fmt_curr(fk.generator_capex_eur, curr, html=True)]},
                {"cells": ["3.2 Rental / Leasing Fee (OPEX)", f"{rent_months_label} &times; {c_html}{fmt_num(cur_fin.generator_rental_eur_month, 0)}/mo (if rental &amp; no override)", _fmt_curr(fk.generator_rental_cost_eur / 12.0, curr, html=True), _fmt_curr(fk.generator_rental_cost_eur, curr, html=True)]},
                {"group": f"Annual Fuel &amp; Operating Service ({fk.generator_opex_pricing_mode})"},
                {"cells": [f"3.3 Fuel Consumption ({cur_sys.fuel_type})", f"{fmt_num(kpis.generator_fuel_total, 1)} {kpis.generator_fuel_unit} &times; {c_html}{fmt_num(cur_fin.fuel_price_eur_per_unit, 2)}", _fmt_curr(fk.generator_fuel_cost_eur / 12.0, curr, html=True), _fmt_curr(fk.generator_fuel_cost_eur, curr, html=True)]},
                {"cells": ["3.4 Service &amp; Maintenance (OPEX)", svc_desc, _fmt_curr(fk.generator_maintenance_cost_eur / 12.0, curr, html=True), _fmt_curr(fk.generator_maintenance_cost_eur, curr, html=True)]},
            ]
            st.markdown(
                _render_sub_ledger_html(
                    header_title=f"Generator Cost Summary (Generated: {fmt_num(kpis.generator_to_load_kwh, 0)} kWh/yr)",
                    columns=["Cost Line Item", "Calculation Basis", "Monthly", "CAPEX / Annual OPEX"],
                    rows=gen_rows,
                    footer_cells=[
                        "= TOTAL GENERATOR ANNUAL OPEX",
                        f"{_fmt_curr(fk.generator_total_opex_eur / 12.0, curr, html=True)}/mo",
                        f"{_fmt_curr(fk.generator_total_opex_eur, curr, html=True)}/yr",
                    ],
                    accent_color="#F97316",
                    is_enabled=cur_sys.enable_generator,
                    currency_code=curr,
                ),
                unsafe_allow_html=True,
            )
            if cur_sys.enable_generator and cur_fin.generator_cost_model == "Purchase (CAPEX)" and cur_sys.generator_rated_kw > 0.0:
                ov_tag = " (Lump-Sum Override Active)" if cur_fin.generator_lump_sum_capex_eur > 0.0 else ""
                st.caption(
                    f":material/fact_check: **Market Check{ov_tag}:** Implied Generator CAPEX = **{_fmt_curr(fk.generator_implied_eur_kw, curr)} / kW**"
                )

    return gen_model, gen_capex, gen_rent, gen_rent_active_only, gen_maint, gen_lump_capex, gen_lump_svc, fuel_pr


def _render_subsidy_and_upgrade_expander(cur_fin: CombinedFinancialConfig, fk, curr: str):
    """Renders Section 4 of the Hardware Costs form: Subsidies & Avoided Grid Upgrade Credit."""
    _sub_active = bool(
        cur_fin.avoided_grid_upgrade_capex_eur > 0.0
        or cur_fin.strict_grid_congestion_mode
        or str(getattr(cur_fin, "subsidy_mode", "none")) != "none"
    )
    with st.expander(":material/savings: Subsidies / Tax Incentives (EIA/KIA/ISDE) & Avoided Grid Upgrade Credit", expanded=_sub_active):
        av_in, av_led = st.columns([0.50, 0.50], gap="large")
        with av_in:
            _sub_opts = ["none", "pct_of_capex", "fixed_amount"]
            _sub_lbls = {
                "none": "None (0%)",
                "pct_of_capex": "% of Gross CAPEX (e.g. EIA / KIA)",
                "fixed_amount": f"Fixed Grant ({curr})",
            }
            cur_sub_mode = str(getattr(cur_fin, "subsidy_mode", "none") or "none")
            sub_mode_val = st.selectbox(
                "Subsidy / Tax Incentive",
                options=_sub_opts,
                index=_sub_opts.index(cur_sub_mode) if cur_sub_mode in _sub_opts else 0,
                format_func=lambda k: _sub_lbls[k],
                key="comb_fin_subsidy_mode_sel",
            )
            sub_c1, sub_c2 = st.columns(2)
            with sub_c1:
                sub_pct_val = st.number_input(
                    "Incentive Rate (% of CAPEX)",
                    min_value=0.0, max_value=100.0, value=float(getattr(cur_fin, "subsidy_pct", 0.0)), step=1.0,
                    key="comb_fin_subsidy_pct_num",
                    disabled=(sub_mode_val != "pct_of_capex"),
                )
            with sub_c2:
                sub_fix_val = st.number_input(
                    f"Fixed Grant Amount ({curr})",
                    min_value=0.0, max_value=1e12, value=float(getattr(cur_fin, "subsidy_fixed_eur", 0.0)), step=1000.0,
                    key="comb_fin_subsidy_fix_num",
                    disabled=(sub_mode_val != "fixed_amount"),
                )
            if cur_fin.strict_grid_congestion_mode:
                st.session_state["comb_fin_avoided_upgrade"] = 0.0
            avoided_upgrade = st.number_input(
                f"Avoided Grid Upgrade CAPEX ({curr})",
                min_value=0.0,
                max_value=1e12,
                value=0.0 if cur_fin.strict_grid_congestion_mode else float(cur_fin.avoided_grid_upgrade_capex_eur),
                step=5000.0,
                key="comb_fin_avoided_upgrade",
                disabled=bool(cur_fin.strict_grid_congestion_mode),
                help="Capital expenditure avoided by peak shaving instead of paying the DSO for a grid expansion.",
            )
            if cur_fin.strict_grid_congestion_mode:
                st.caption(
                    ":material/lock: Avoided grid upgrade disabled while **Strict Grid Congestion Lock** is active."
                )
        with av_led:
            sub_cr_val = float(getattr(fk, "subsidy_credit_eur", 0.0))
            st.info(
                f":material/info: **Net CAPEX Summary:**  \n"
                f"Gross Hardware CAPEX (**{_fmt_curr(fk.gross_capex_eur, curr)}**) "
                f"&minus; Subsidy (**{_fmt_curr(sub_cr_val, curr)}**) "
                f"&minus; Avoided Grid Upgrade (**{_fmt_curr(fk.avoided_grid_upgrade_capex_eur, curr)}**) "
                f"= **Net CAPEX: {_fmt_curr(fk.total_capex_eur, curr)}**."
            )

    return sub_mode_val, sub_pct_val, sub_fix_val, avoided_upgrade


def _render_subtab6_2_hardware_costs(
    sim_res,
    cur_sys: CombinedSystemConfig,
    cur_fin: CombinedFinancialConfig,
) -> None:
    """Sub-Tab 6.2: Technical Profiles, Unit Rates vs. >0 Lump-Sum Overrides & Pure-Cost Sub-Ledgers."""
    fk = sim_res.financial_kpis
    kpis = sim_res.kpis
    deriv = sim_res.solar_derivation
    curr = _get_curr_code(sim_res)
    c_html = _curr_prefix(curr, html=True)

    _render_subtab6_2_currency_guard(sim_res, cur_sys, cur_fin, curr)

    # Resolve current non-destructive pricing mode per component (outside form for instant UI switch)
    _def_sol_mode = cur_fin.solar_pricing_mode_ui or (
        "lump_sum"
        if cur_fin.solar_lump_sum_capex_eur > 0.0
        else ("detailed" if cur_fin.solar_use_detailed_breakdown else "turnkey")
    )
    _def_bat_mode = cur_fin.battery_pricing_mode_ui or (
        "lump_sum" if cur_fin.battery_lump_sum_capex_eur > 0.0 else "unit_rates"
    )
    _def_gen_mode = cur_fin.generator_pricing_mode_ui or (
        "lump_sum"
        if (cur_fin.generator_cost_model == "Purchase (CAPEX)" and cur_fin.generator_lump_sum_capex_eur > 0.0)
        else ("purchase" if cur_fin.generator_cost_model == "Purchase (CAPEX)" else "rental")
    )

    with st.container(border=True):
        st.caption(":material/tune: **Pricing Input Modes** (switch cleanly between Unit Rates and Lump-Sum Quotes without losing saved values):")
        pm1, pm2, pm3 = st.columns(3)
        _sol_modes = ["turnkey", "detailed", "lump_sum"]
        _sol_labels = {"turnkey": f"Turnkey ({curr}/kWp)", "detailed": f"Detailed ({curr}/Wp)", "lump_sum": "Lump-Sum Quote"}
        with pm1:
            sel_sol_mode = st.selectbox(
                "Solar Pricing Mode",
                options=_sol_modes,
                index=_sol_modes.index(_def_sol_mode) if _def_sol_mode in _sol_modes else 0,
                format_func=lambda k: _sol_labels[k],
                disabled=not cur_sys.enable_solar,
                key="comb_fin_sol_mode_sel",
            )
        _bat_modes = ["unit_rates", "lump_sum"]
        _bat_labels = {"unit_rates": f"Unit Rates ({curr}/kWh + {curr}/kW)", "lump_sum": "Lump-Sum Quote"}
        with pm2:
            sel_bat_mode = st.selectbox(
                "Battery Pricing Mode",
                options=_bat_modes,
                index=_bat_modes.index(_def_bat_mode) if _def_bat_mode in _bat_modes else 0,
                format_func=lambda k: _bat_labels[k],
                disabled=not cur_sys.enable_battery,
                key="comb_fin_bat_mode_sel",
            )
        _gen_modes = ["purchase", "rental", "lump_sum"]
        _gen_labels = {"purchase": "Purchase (CAPEX)", "rental": "Monthly Rental (OPEX)", "lump_sum": "Lump-Sum Override"}
        with pm3:
            sel_gen_mode = st.selectbox(
                "Generator Pricing Mode",
                options=_gen_modes,
                index=_gen_modes.index(_def_gen_mode) if _def_gen_mode in _gen_modes else 0,
                format_func=lambda k: _gen_labels[k],
                disabled=not cur_sys.enable_generator,
                key="comb_fin_gen_mode_sel",
            )

    with st.form("comb_hardware_costs_form"):
        sol_turnkey, sol_use_detail, sol_mod, sol_inv, sol_mnt, sol_om, sol_lump_capex, sol_lump_om = (
            _render_solar_capex_expander(cur_sys, cur_fin, fk, deriv, curr, c_html, sel_sol_mode)
        )
        bat_rack, bat_inv, bat_bop, bat_om, bat_lump_capex, bat_lump_om, en_aug, aug_yr, aug_pct, aug_lump = (
            _render_battery_capex_expander(cur_sys, cur_fin, fk, curr, c_html, sel_bat_mode)
        )
        gen_model, gen_capex, gen_rent, gen_rent_active_only, gen_maint, gen_lump_capex, gen_lump_svc, fuel_pr = (
            _render_generator_capex_expander(cur_sys, cur_fin, fk, kpis, curr, c_html, sel_gen_mode)
        )
        sub_mode_val, sub_pct_val, sub_fix_val, avoided_upgrade = (
            _render_subsidy_and_upgrade_expander(cur_fin, fk, curr)
        )

        hw_submitted = st.form_submit_button(
            "Apply Hardware CAPEX & OPEX",
            icon=":material/check_circle:",
            type="primary",
            use_container_width=True,
        )

    if hw_submitted:
        if cur_sys.enable_solar:
            cur_fin.solar_pricing_mode_ui = sel_sol_mode
            cur_fin.solar_turnkey_eur_kwp = float(sol_turnkey)
            cur_fin.solar_use_detailed_breakdown = bool(sol_use_detail)
            cur_fin.solar_modules_eur_wp = float(sol_mod)
            cur_fin.solar_inverter_eur_w = float(sol_inv)
            cur_fin.solar_mounting_eur_wp = float(sol_mnt)
            cur_fin.solar_capex_eur_kwp = None
            cur_fin.solar_lump_sum_capex_eur = float(sol_lump_capex)
            cur_fin.solar_om_pct_of_capex = float(sol_om)
            cur_fin.solar_lump_sum_om_eur_year = float(sol_lump_om)

        if cur_sys.enable_battery:
            cur_fin.battery_pricing_mode_ui = sel_bat_mode
            cur_fin.battery_capex_eur_kwh = float(bat_rack)
            cur_fin.battery_capex_eur_kw = float(bat_inv)
            cur_fin.battery_fixed_bop_eur = float(bat_bop)
            cur_fin.battery_lump_sum_capex_eur = float(bat_lump_capex)
            cur_fin.battery_om_pct_of_capex = float(bat_om)
            cur_fin.battery_lump_sum_om_eur_year = float(bat_lump_om)
            cur_fin.enable_battery_augmentation = bool(en_aug)
            cur_fin.battery_augmentation_year = int(aug_yr)
            cur_fin.battery_augmentation_pct_of_racks = float(aug_pct)
            cur_fin.battery_augmentation_lump_sum_eur = float(aug_lump)

        if cur_sys.enable_generator:
            cur_fin.generator_pricing_mode_ui = sel_gen_mode
            cur_fin.generator_cost_model = str(gen_model)
            cur_fin.generator_capex_eur = float(gen_capex)
            cur_fin.generator_lump_sum_capex_eur = float(gen_lump_capex)
            cur_fin.generator_rental_eur_month = float(gen_rent)
            cur_fin.generator_rental_active_months_only = bool(gen_rent_active_only)
            cur_fin.fuel_price_eur_per_unit = float(fuel_pr)
            cur_fin.generator_maintenance_eur_per_hour = float(gen_maint)
            cur_fin.generator_lump_sum_service_opex_eur_year = float(gen_lump_svc)

        cur_fin.subsidy_mode = str(sub_mode_val)
        cur_fin.subsidy_pct = float(sub_pct_val)
        cur_fin.subsidy_fixed_eur = float(sub_fix_val)
        cur_fin.avoided_grid_upgrade_capex_eur = 0.0 if cur_fin.strict_grid_congestion_mode else float(avoided_upgrade)
        st.session_state["comb_fin_applied"] = True
        evaluate_combined_financials(sim_res, cur_fin)
        st.session_state.pop("comb_cached_excel_bytes", None)
        st.rerun()

    _render_isolated_component_economics_fragment(sim_res, cur_sys)
