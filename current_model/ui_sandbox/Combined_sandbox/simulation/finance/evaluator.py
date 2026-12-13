"""
Main 4-pillar tariff, isolated component economics, and lifecycle financial evaluator.
"""

import pandas as pd

from ...domain.models import (
    CombinedFinancialConfig,
    CombinedFinancialKPIs,
    CombinedSimulationResult,
)
from ...domain.presets.tariff_helpers import build_financial_summary_table_df
from .grid_billing import compute_monthly_grid_billing
from .hardware_costs import compute_hardware_capex_and_opex
from .isolated_economics import compute_isolated_component_economics, compute_residual_value
from .lifecycle import compute_15y_lifecycle_projection
from .monthly_arrays import extract_tou_and_dispatch_monthly_arrays
from .tariff_rates import compute_subsidy_and_net_capex, resolve_tariff_rates


def evaluate_combined_financials(
    sim_res: CombinedSimulationResult,
    fin_cfg: CombinedFinancialConfig,
) -> CombinedSimulationResult:
    """
    Evaluates the 4-Pillar Tariff costs (Supplier, DSO, Metering, Taxes), itemized component
    CAPEX & OPEX, Annual Net Savings vs. Current situation, Simple Payback, 15-Year NPV, and
    the 15-Year Cashflow Table.
    """
    cfg = sim_res.system_config
    kpis = sim_res.kpis
    solar_deriv = sim_res.solar_derivation

    # 1. Hardware CAPEX, Subsidies & Effective Tariff Rates
    hw_res = compute_hardware_capex_and_opex(cfg=cfg, solar_deriv=solar_deriv, fin_cfg=fin_cfg)
    capex_res = compute_subsidy_and_net_capex(hw_res=hw_res, fin_cfg=fin_cfg)
    total_capex = capex_res["total_capex"]
    rates = resolve_tariff_rates(fin_cfg)

    # 2. Monthly 4-Pillar / Single-Utility Billing Loop
    arrs = extract_tou_and_dispatch_monthly_arrays(sim_res, cfg, kpis)
    billing = compute_monthly_grid_billing(
        sim_res=sim_res, fin_cfg=fin_cfg, rates=rates, hw_res=hw_res, arrs=arrs
    )
    sums = billing["sums"]
    is_full_year = billing["is_full_year"]
    recorded_days = billing["recorded_days"]
    billed_months_f = billing["billed_months_f"]

    baseline_total_opex = sums["base_p1"] + sums["base_p2"] + sums["base_p3"] + sums["base_p4"]
    combined_grid_total = sums["comb_p1"] + sums["comb_p2"] + sums["comb_p3"] + sums["comb_p4"]
    gen_total_opex = sums["gen_fuel_cost"] + sums["gen_maint_cost"] + sums["gen_rental_cost"]
    baseline_total_gross_eur = baseline_total_opex + sums["base_vat"]
    combined_grid_gross_eur = combined_grid_total + sums["comb_vat"]

    solar_export_kwh = float(getattr(kpis, "solar_export_kwh", 0.0)) if cfg.enable_solar else 0.0
    solar_export_rev_y1 = (
        solar_export_kwh * max(0.0, float(fin_cfg.solar_export_feed_in_eur_kwh))
        if cfg.enable_solar
        else 0.0
    )
    system_om_and_fuel_y1 = billing["solar_om_period"] + billing["battery_om_period"] + gen_total_opex
    gross_bill_savings_y1 = (baseline_total_opex - combined_grid_total) + solar_export_rev_y1
    total_annual_opex = combined_grid_total + system_om_and_fuel_y1 - solar_export_rev_y1
    annual_savings = baseline_total_opex - total_annual_opex

    base_vol_portion = (sums["base_supp_energy"] + sums["base_dso_vol"]) * (1.0 + rates["tax_pct"]) + sums["base_tax_kwh"]
    comb_vol_portion = (sums["comb_supp_energy"] + sums["comb_dso_vol"]) * (1.0 + rates["tax_pct"]) + sums["comb_tax_kwh"]
    grid_vol_savings = base_vol_portion - comb_vol_portion
    grid_peak_pen_savings = (baseline_total_opex - combined_grid_total) - grid_vol_savings

    # 3. N-Year Dynamic Lifecycle Cashflow, TCO & NPV Calculation
    horizon_years = max(5, min(30, int(getattr(fin_cfg, "analysis_horizon_years", 15) or 15)))
    r_disc = max(0.0, float(fin_cfg.discount_rate_pct)) / 100.0
    use_unified_inf = bool(getattr(fin_cfg, "unified_inflation_mode", False))
    eff_tariff_esc = float(getattr(fin_cfg, "general_inflation_pct_pa", 2.0)) if use_unified_inf else float(fin_cfg.tariff_escalation_pct_pa)
    eff_om_inf = float(getattr(fin_cfg, "general_inflation_pct_pa", 2.0)) if use_unified_inf else float(fin_cfg.om_inflation_pct_pa)

    sol_dir_y1 = float(getattr(kpis, "solar_direct_kwh", 0.0))
    bat_dis_y1 = float(getattr(kpis, "battery_total_discharged_kwh", 0.0))
    sys_energy_y1 = sol_dir_y1 + bat_dis_y1 + float(getattr(kpis, "generator_to_load_kwh", 0.0))
    vol_denom = (sol_dir_y1 if cfg.enable_solar else 0.0) + (bat_dis_y1 if cfg.enable_battery else 0.0)
    sol_vol_share = (sol_dir_y1 / vol_denom) if vol_denom > 1.0 else (1.0 if cfg.enable_solar else 0.0)

    solar_capex = hw_res["solar_capex"]
    pv_inv_repl_eur = (
        solar_capex * (max(0.0, float(getattr(fin_cfg, "pv_inverter_replacement_pct", 12.0))) / 100.0)
        if (cfg.enable_solar and bool(getattr(fin_cfg, "enable_pv_inverter_replacement", False)))
        else 0.0
    )
    pv_inv_repl_yr = int(getattr(fin_cfg, "pv_inverter_replacement_year", 12) or 12)
    residual_value_eur = compute_residual_value(cfg, fin_cfg, hw_res, horizon_years)
    allow_partial_15y = bool(getattr(fin_cfg, "allow_partial_year_15y_extrapolation", False))

    if is_full_year or allow_partial_15y:
        extrap_factor = 1.0 if is_full_year else (365.0 / max(1.0, recorded_days))
        is_extrapolated_15y = not is_full_year
        projection_15y_available = True
        proj_base_opex = baseline_total_opex * extrap_factor
        proj_comb_grid = combined_grid_total * extrap_factor
        proj_sys_om_fuel = (
            system_om_and_fuel_y1
            if is_full_year
            else (hw_res["solar_om_annual"] + hw_res["battery_om_annual"] + gen_total_opex * extrap_factor)
        )
        proj_sol_exp_rev = solar_export_rev_y1 * extrap_factor
        proj = compute_15y_lifecycle_projection(
            total_capex=total_capex,
            battery_aug_eur=hw_res["battery_aug_eur"],
            aug_yr=int(fin_cfg.battery_augmentation_year),
            baseline_total_opex=proj_base_opex,
            combined_grid_total=proj_comb_grid,
            system_om_and_fuel_y1=proj_sys_om_fuel,
            solar_export_rev_y1=proj_sol_exp_rev,
            annual_savings=proj_base_opex - (proj_comb_grid + proj_sys_om_fuel - proj_sol_exp_rev),
            sys_energy_y1=sys_energy_y1 * extrap_factor,
            solar_capex=solar_capex,
            solar_om_annual=hw_res["solar_om_annual"],
            solar_total_generation_kwh=float(getattr(kpis, "solar_total_generation_kwh", 0.0)) * extrap_factor,
            enable_solar=bool(cfg.enable_solar),
            discount_rate_pct=float(fin_cfg.discount_rate_pct),
            tariff_escalation_pct_pa=eff_tariff_esc,
            om_inflation_pct_pa=eff_om_inf,
            system_degradation_pct_pa=float(fin_cfg.system_degradation_pct_pa),
            bill_volume_avoided_y1=grid_vol_savings * extrap_factor,
            bill_peak_avoided_y1=grid_peak_pen_savings * extrap_factor,
            horizon_years=horizon_years,
            solar_degradation_pct_pa=float(getattr(cfg, "solar_annual_deg_pct", fin_cfg.system_degradation_pct_pa)),
            battery_degradation_pct_pa=float(getattr(cfg, "battery_annual_deg_pct", fin_cfg.system_degradation_pct_pa)),
            generator_degradation_pct_pa=float(getattr(cfg, "generator_annual_deg_pct", 0.0)),
            solar_vol_share=sol_vol_share,
            gen_fuel_y1=sums["gen_fuel_cost"] * extrap_factor,
            pv_inv_repl_eur=pv_inv_repl_eur,
            pv_inv_repl_yr=pv_inv_repl_yr,
            residual_value_eur=residual_value_eur,
        )
        cashflow_rows = proj["cashflow_rows"]
        simple_payback_years = proj["simple_payback_years"]
        discounted_payback_years = proj["discounted_payback_years"]
        npv_acc, irr_val = proj["npv_acc"], proj["irr_val"]
        tco_base_acc, tco_comb_acc = proj["tco_base_acc"], proj["tco_comb_acc"]
        sys_lcoe, solar_iso_lcoe, bcr_15y = proj["sys_lcoe"], proj["solar_iso_lcoe"], proj["bcr_15y"]
        pv_inv_repl_total = float(proj.get("pv_inv_repl_total_eur", 0.0))
    else:
        extrap_factor, is_extrapolated_15y, projection_15y_available = 1.0, False, False
        cashflow_rows, simple_payback_years, discounted_payback_years = [], None, None
        npv_acc, irr_val, tco_base_acc, tco_comb_acc = 0.0, None, 0.0, 0.0
        sys_lcoe = solar_iso_lcoe = bcr_15y = pv_inv_repl_total = 0.0

    # 4. Isolated Economics & KPI Assembly
    iso = compute_isolated_component_economics(
        cfg=cfg, kpis=kpis, hw_res=hw_res, billing=billing,
        total_capex=total_capex, baseline_total_opex=baseline_total_opex,
        system_om_and_fuel_y1=system_om_and_fuel_y1, solar_export_rev_y1=solar_export_rev_y1,
        gen_total_opex=gen_total_opex, r_disc=r_disc, horizon_years=horizon_years,
    )

    supp_fixed_mo, dso_fixed_mo, meter_fixed_mo = rates["supp_fixed_mo"], rates["dso_fixed_mo"], rates["meter_fixed_mo"]
    fin_kpis = CombinedFinancialKPIs(
        solar_capex_eur=round(solar_capex, 0), battery_capex_eur=round(hw_res["battery_capex"], 0),
        battery_augmentation_eur=round(hw_res["battery_aug_eur"], 0), generator_capex_eur=round(hw_res["generator_capex"], 0),
        gross_capex_eur=round(capex_res["gross_capex"], 0), subsidy_credit_eur=round(capex_res["subsidy_credit"], 0),
        avoided_grid_upgrade_capex_eur=round(capex_res["avoided_upgrade_capex"], 0), total_capex_eur=round(total_capex, 0),
        pv_inverter_replacement_eur=round(pv_inv_repl_total, 0), residual_value_eur=round(residual_value_eur, 0),
        analysis_horizon_years=horizon_years,
        baseline_pillar1_supply_eur=round(sums["base_p1"], 0), baseline_pillar2_dso_eur=round(sums["base_p2"], 0),
        baseline_pillar3_metering_eur=round(sums["base_p3"], 0), baseline_pillar4_taxes_eur=round(sums["base_p4"], 0),
        baseline_energy_cost_eur=round(sums["base_p1"] + sums["base_p4"] - billed_months_f * supp_fixed_mo, 0),
        baseline_capacity_cost_eur=round(sums["base_p2"] - sums["base_pen"] - billed_months_f * dso_fixed_mo, 0),
        baseline_fixed_cost_eur=round(billed_months_f * (supp_fixed_mo + dso_fixed_mo + meter_fixed_mo), 0),
        baseline_penalty_cost_eur=round(sums["base_pen"], 0), baseline_total_opex_eur=round(baseline_total_opex, 0),
        combined_pillar1_supply_eur=round(sums["comb_p1"], 0), combined_pillar2_dso_eur=round(sums["comb_p2"], 0),
        combined_pillar3_metering_eur=round(sums["comb_p3"], 0), combined_pillar4_taxes_eur=round(sums["comb_p4"], 0),
        combined_grid_energy_cost_eur=round(sums["comb_p1"] + sums["comb_p4"] - billed_months_f * supp_fixed_mo, 0),
        combined_grid_capacity_cost_eur=round(sums["comb_p2"] - sums["comb_pen"] - billed_months_f * dso_fixed_mo, 0),
        combined_grid_fixed_cost_eur=round(billed_months_f * (supp_fixed_mo + dso_fixed_mo + meter_fixed_mo), 0),
        combined_grid_penalty_cost_eur=round(sums["comb_pen"], 0), combined_grid_total_eur=round(combined_grid_total, 0),
        solar_om_eur=round(billing["solar_om_period"], 0), battery_om_eur=round(billing["battery_om_period"], 0),
        generator_fuel_cost_eur=round(sums["gen_fuel_cost"], 0), generator_maintenance_cost_eur=round(sums["gen_maint_cost"], 0),
        generator_rental_cost_eur=round(sums["gen_rental_cost"], 0), generator_total_opex_eur=round(gen_total_opex, 0),
        total_annual_opex_eur=round(total_annual_opex, 0), annual_savings_eur=round(annual_savings, 0),
        payback_years=simple_payback_years, npv_15y_eur=round(npv_acc, 0),
        solar_export_revenue_eur=round(solar_export_rev_y1, 0), gross_bill_savings_y1_eur=round(gross_bill_savings_y1, 0),
        system_om_and_fuel_y1_eur=round(system_om_and_fuel_y1, 0), discounted_payback_years=discounted_payback_years,
        irr_15y_pct=irr_val, tco_15y_baseline_eur=round(tco_base_acc, 0), tco_15y_combined_eur=round(tco_comb_acc, 0),
        tco_15y_savings_eur=round(tco_base_acc - tco_comb_acc, 0),
        effective_blended_grid_rate_eur_kwh=round(iso["eff_grid_rate"], 4), system_lcoe_eur_kwh=round(sys_lcoe, 4),
        annualized_cost_per_shaved_kw_eur=round(iso["ann_cost_shaved_kw"], 1),
        baseline_supply_energy_eur=round(sums["base_supp_energy"], 2), combined_supply_energy_eur=round(sums["comb_supp_energy"], 2),
        baseline_supply_fixed_eur=round(billed_months_f * supp_fixed_mo, 2), combined_supply_fixed_eur=round(billed_months_f * supp_fixed_mo, 2),
        baseline_dso_fixed_eur=round(billed_months_f * dso_fixed_mo, 2), combined_dso_fixed_eur=round(billed_months_f * dso_fixed_mo, 2),
        baseline_dso_capacity_eur=round(sums["base_dso_cap"], 2), combined_dso_capacity_eur=round(sums["comb_dso_cap"], 2),
        baseline_dso_peak_eur=round(sums["base_dso_peak"], 2), combined_dso_peak_eur=round(sums["comb_dso_peak"], 2),
        baseline_dso_transport_eur=round(sums["base_dso_vol"], 2), combined_dso_transport_eur=round(sums["comb_dso_vol"], 2),
        baseline_dso_transformer_rent_eur=round(billed_months_f * rates["trafo_rent_mo"], 2),
        combined_dso_transformer_rent_eur=round(sums["comb_trafo_rent"], 2),
        baseline_energy_tax_eur=round(sums["base_tax_kwh"], 2), combined_energy_tax_eur=round(sums["comb_tax_kwh"], 2),
        baseline_tax_surcharge_eur=round(sums["base_tax_surcharge"], 2), combined_tax_surcharge_eur=round(sums["comb_tax_surcharge"], 2),
        solar_modules_capex_eur=round(hw_res["solar_modules_capex"], 0), solar_inverter_capex_eur=round(hw_res["solar_inverter_capex"], 0),
        solar_mounting_capex_eur=round(hw_res["solar_mounting_capex"], 0), battery_rack_capex_eur=round(hw_res["battery_rack_capex"], 0),
        battery_inverter_capex_eur=round(hw_res["battery_inv_capex"], 0), battery_bop_capex_eur=round(hw_res["battery_bop_capex"], 0),
        variable_grid_rate_eur_kwh=round(billing["var_grid_rate"], 4), grid_volume_savings_y1_eur=round(grid_vol_savings, 0),
        grid_peak_and_penalty_savings_y1_eur=round(grid_peak_pen_savings, 0),
        solar_direct_value_y1_eur=round(iso["solar_direct_val"], 0), solar_stored_value_y1_eur=round(iso["solar_stored_val"], 0),
        baseline_supply_peak_ht_eur=round(sums["base_supp_ht"], 2), combined_supply_peak_ht_eur=round(sums["comb_supp_ht"], 2),
        baseline_supply_offpeak_nt_eur=round(sums["base_supp_nt"], 2), combined_supply_offpeak_nt_eur=round(sums["comb_supp_nt"], 2),
        baseline_supply_gvo_eur=round(sums["base_supp_gvo"], 2), combined_supply_gvo_eur=round(sums["comb_supp_gvo"], 2),
        baseline_dso_connection_eur=round(billed_months_f * rates["dso_conn_mo"], 2),
        combined_dso_connection_eur=round(billed_months_f * rates["dso_conn_mo"], 2),
        baseline_dso_transport_fixed_eur=round(billed_months_f * rates["dso_trans_fix_mo"], 2),
        combined_dso_transport_fixed_eur=round(billed_months_f * rates["dso_trans_fix_mo"], 2),
        baseline_dso_breach_months=int(billing["base_breach_months"]), combined_dso_breach_months=int(billing["comb_breach_months"]),
        baseline_energy_tax_gross_eur=round(sums["base_tax_kwh_gross"], 2), combined_energy_tax_gross_eur=round(sums["comb_tax_kwh_gross"], 2),
        baseline_tax_credit_eur=round(sums["base_tax_credit"], 2), combined_tax_credit_eur=round(sums["comb_tax_credit"], 2),
        baseline_vat_eur=round(sums["base_vat"], 0), combined_grid_vat_eur=round(sums["comb_vat"], 0),
        baseline_total_gross_eur=round(baseline_total_gross_eur, 0), combined_grid_gross_eur=round(combined_grid_gross_eur, 0),
        grid_congestion_compliant=iso["congestion_compliant"], grid_congestion_breach_kw=round(iso["congestion_breach_kw"], 1),
        grid_congestion_breach_months=int(billing["comb_breach_months"]),
        dso_savings_eur=round(iso["dso_savings_eur"], 0), dso_savings_pct=round(iso["dso_savings_pct"], 1),
        supplier_savings_eur=round(iso["supplier_savings_eur"], 0), supplier_savings_pct=round(iso["supplier_savings_pct"], 1),
        tax_and_metering_savings_eur=round(iso["tax_metering_savings_eur"], 0), benefit_cost_ratio_15y=round(bcr_15y, 2),
        solar_gross_value_y1_eur=round(iso["solar_gross_val_y1"], 0), solar_net_value_y1_eur=round(iso["solar_net_val_y1"], 0),
        solar_isolated_payback_years=iso["solar_iso_payback"], solar_isolated_lcoe_eur_kwh=round(solar_iso_lcoe, 4),
        battery_peak_savings_y1_eur=round(sums["bat_peak_sav"], 0), battery_grid_charge_cost_y1_eur=round(sums["bat_grid_chg_cost"], 0),
        battery_gross_value_y1_eur=round(iso["bat_gross_val_y1"], 0), battery_net_value_y1_eur=round(iso["bat_net_val_y1"], 0),
        battery_isolated_payback_years=iso["bat_iso_payback"], battery_cost_per_discharged_kwh=round(iso["bat_cost_per_kwh"], 4),
        generator_peak_savings_y1_eur=round(sums["gen_peak_sav"], 0), generator_net_value_y1_eur=round(iso["gen_net_val_y1"], 0),
        generator_isolated_payback_years=iso["gen_iso_payback"], generator_cost_per_kwh=round(iso["gen_cost_per_kwh"], 4),
        currency_code=str(getattr(fin_cfg, "currency_code", "EUR") or "EUR"),
        baseline_dso_vol_peak_eur=round(sums["base_dso_vol_pk"], 2), combined_dso_vol_peak_eur=round(sums["comb_dso_vol_pk"], 2),
        baseline_dso_vol_offpeak_eur=round(sums["base_dso_vol_off"], 2), combined_dso_vol_offpeak_eur=round(sums["comb_dso_vol_off"], 2),
        baseline_dso_vol_shoulder_eur=round(sums["base_dso_vol_sh"], 2), combined_dso_vol_shoulder_eur=round(sums["comb_dso_vol_sh"], 2),
        baseline_dso_peak_tou_kwh=round(sums["base_dso_pk_kwh"], 1), combined_dso_peak_tou_kwh=round(sums["comb_dso_pk_kwh"], 1),
        baseline_dso_offpeak_tou_kwh=round(sums["base_dso_off_kwh"], 1), combined_dso_offpeak_tou_kwh=round(sums["comb_dso_off_kwh"], 1),
        baseline_dso_shoulder_tou_kwh=round(sums["base_dso_sh_kwh"], 1), combined_dso_shoulder_tou_kwh=round(sums["comb_dso_sh_kwh"], 1),
        baseline_dso_regulatory_adj_eur=round(sums["base_dso_reg"], 2), combined_dso_regulatory_adj_eur=round(sums["comb_dso_reg"], 2),
        baseline_dso_billed_peak_avg_kw=round(sums["base_dso_billed_pk"] / billed_months_f, 1),
        combined_dso_billed_peak_avg_kw=round(sums["comb_dso_billed_pk"] / billed_months_f, 1),
        baseline_dso_billed_cap_avg_kw=round(sums["base_dso_billed_cap"] / billed_months_f, 1),
        combined_dso_billed_cap_avg_kw=round(sums["comb_dso_billed_cap"] / billed_months_f, 1),
        solar_pricing_mode=hw_res["solar_pricing_mode"], solar_opex_pricing_mode=hw_res["solar_opex_mode"],
        solar_implied_eur_kwp=round(hw_res["solar_implied_kwp"], 2), battery_pricing_mode=hw_res["battery_pricing_mode"],
        battery_opex_pricing_mode=hw_res["battery_opex_mode"], battery_repowering_mode=hw_res["battery_repowering_mode"],
        battery_implied_eur_kwh=round(hw_res["battery_implied_kwh"], 2), battery_implied_eur_kw=round(hw_res["battery_implied_kw"], 2),
        generator_pricing_mode=hw_res["generator_pricing_mode"], generator_opex_pricing_mode=hw_res["generator_opex_mode"],
        generator_implied_eur_kw=round(hw_res["generator_implied_kw"], 2),
        recorded_days=round(recorded_days, 2), is_full_year=is_full_year,
        projection_15y_available=projection_15y_available, is_extrapolated_15y=is_extrapolated_15y,
        extrapolation_factor=round(float(extrap_factor), 2), billed_months_count=billing["n_billed_months"],
    )

    sim_res.financial_config = fin_cfg
    sim_res.financial_kpis = fin_kpis
    sim_res.financial_table_df = build_financial_summary_table_df(
        cfg=cfg, solar_deriv=solar_deriv, kpis=kpis, fin_kpis=fin_kpis,
        simple_payback_years=simple_payback_years, solar_iso_payback=iso["solar_iso_payback"],
        bat_iso_payback=iso["bat_iso_payback"], gen_iso_payback=iso["gen_iso_payback"],
    )
    sim_res.monthly_cost_df = pd.DataFrame(billing["monthly_cost_rows"])
    sim_res.cashflow_15y_df = pd.DataFrame(cashflow_rows)
    sim_res.dso_monthly_df = pd.DataFrame(billing["dso_monthly_rows"])
    sim_res.supplier_monthly_df = pd.DataFrame(billing["supplier_monthly_rows"])
    sim_res.tax_monthly_df = pd.DataFrame(billing["tax_monthly_rows"])
    sim_res.solar_fin_monthly_df = pd.DataFrame(billing["solar_fin_rows"])
    sim_res.battery_fin_monthly_df = pd.DataFrame(billing["battery_fin_rows"])
    sim_res.generator_fin_monthly_df = pd.DataFrame(billing["generator_fin_rows"])
    return sim_res


__all__ = ["evaluate_combined_financials"]
