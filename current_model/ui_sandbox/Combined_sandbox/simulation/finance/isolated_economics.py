"""
Isolated component economics, residual value, actor savings, and shaved-kW unit cost helpers.
"""

from typing import Any, Dict


def compute_residual_value(
    cfg: Any,
    fin_cfg: Any,
    hw_res: Dict[str, Any],
    horizon_years: int,
) -> float:
    """Computes straight-line end-of-horizon residual hardware value when enabled."""
    if not bool(getattr(fin_cfg, "include_residual_value", False)):
        return 0.0
    residual_value_eur = 0.0
    solar_capex = hw_res["solar_capex"]
    battery_capex = hw_res["battery_capex"]
    battery_aug_eur = hw_res["battery_aug_eur"]
    generator_capex = hw_res["generator_capex"]
    if cfg.enable_solar and solar_capex > 0.0:
        sol_life = max(1, int(getattr(fin_cfg, "solar_lifetime_years", 25) or 25))
        residual_value_eur += max(0.0, (sol_life - horizon_years) / sol_life) * solar_capex
    if cfg.enable_battery and battery_capex > 0.0:
        bat_life = max(1, int(getattr(fin_cfg, "battery_lifetime_years", 12) or 12))
        aug_yr_val = int(fin_cfg.battery_augmentation_year)
        repowered = bool(battery_aug_eur > 0.0 and aug_yr_val >= 2 and aug_yr_val < horizon_years)
        bat_end_age = (horizon_years % aug_yr_val) if repowered else horizon_years
        bat_basis = battery_aug_eur if repowered else battery_capex
        residual_value_eur += max(0.0, (bat_life - bat_end_age) / bat_life) * bat_basis
    if cfg.enable_generator and generator_capex > 0.0:
        gen_life = max(1, int(getattr(fin_cfg, "generator_lifetime_years", 15) or 15))
        residual_value_eur += max(0.0, (gen_life - horizon_years) / gen_life) * generator_capex
    return residual_value_eur


def compute_isolated_component_economics(
    cfg: Any,
    kpis: Any,
    hw_res: Dict[str, Any],
    billing: Dict[str, Any],
    total_capex: float,
    baseline_total_opex: float,
    system_om_and_fuel_y1: float,
    solar_export_rev_y1: float,
    gen_total_opex: float,
    r_disc: float,
    horizon_years: int,
) -> Dict[str, Any]:
    """Computes isolated Solar/Battery/Generator payback & LCOE, actor savings, and shaved-kW cost."""
    sums = billing["sums"]
    period_frac = billing["period_frac"]
    is_full_year = billing["is_full_year"]
    var_grid_rate = billing["var_grid_rate"]
    solar_om_period = billing["solar_om_period"]
    battery_om_period = billing["battery_om_period"]
    solar_capex = hw_res["solar_capex"]
    battery_capex = hw_res["battery_capex"]
    generator_capex = hw_res["generator_capex"]
    battery_om_annual = hw_res["battery_om_annual"]

    ann_cons = max(1.0, float(kpis.annual_consumption_kwh))
    eff_grid_rate = baseline_total_opex / ann_cons

    solar_direct_val = float(getattr(kpis, "solar_direct_kwh", 0.0)) * var_grid_rate if cfg.enable_solar else 0.0
    solar_stored_val = (
        float(getattr(kpis, "solar_via_battery_kwh", 0.0)) * var_grid_rate
        if (cfg.enable_solar and cfg.enable_battery)
        else 0.0
    )

    solar_gross_val_y1 = (solar_direct_val + solar_stored_val + solar_export_rev_y1) if cfg.enable_solar else 0.0
    solar_net_val_y1 = (solar_gross_val_y1 - solar_om_period) if cfg.enable_solar else 0.0
    solar_net_val_ann = solar_net_val_y1 / max(1e-6, period_frac) if not is_full_year else solar_net_val_y1
    solar_iso_payback = (
        round(solar_capex / solar_net_val_ann, 1)
        if (cfg.enable_solar and solar_capex > 0.0 and solar_net_val_ann > 1.0)
        else (0.0 if (cfg.enable_solar and solar_capex <= 0.0 and solar_net_val_ann >= 0.0) else None)
    )

    bat_gross_val_y1 = (
        (sums["bat_peak_sav"] + solar_stored_val - sums["bat_grid_chg_cost"])
        if cfg.enable_battery
        else 0.0
    )
    bat_net_val_y1 = (bat_gross_val_y1 - battery_om_period) if cfg.enable_battery else 0.0
    bat_net_val_ann = bat_net_val_y1 / max(1e-6, period_frac) if not is_full_year else bat_net_val_y1
    bat_iso_payback = (
        round(battery_capex / bat_net_val_ann, 1)
        if (cfg.enable_battery and battery_capex > 0.0 and bat_net_val_ann > 1.0)
        else (0.0 if (cfg.enable_battery and battery_capex <= 0.0 and bat_net_val_ann >= 0.0) else None)
    )
    bat_dis_kwh_yr = float(getattr(kpis, "battery_total_discharged_kwh", 0.0))
    bat_annuity = (
        battery_capex * ((r_disc * ((1.0 + r_disc) ** horizon_years)) / (((1.0 + r_disc) ** horizon_years) - 1.0))
        if (r_disc > 0 and battery_capex > 0)
        else (battery_capex / float(horizon_years))
    )
    bat_cost_per_kwh = (
        (bat_annuity + battery_om_annual + sums["bat_grid_chg_cost"]) / bat_dis_kwh_yr
        if (cfg.enable_battery and bat_dis_kwh_yr > 1.0)
        else 0.0
    )

    gen_net_val_y1 = (sums["gen_peak_sav"] - gen_total_opex) if cfg.enable_generator else 0.0
    gen_net_val_ann = gen_net_val_y1 / max(1e-6, period_frac) if not is_full_year else gen_net_val_y1
    gen_iso_payback = (
        round(generator_capex / gen_net_val_ann, 1)
        if (cfg.enable_generator and generator_capex > 0.0 and gen_net_val_ann > 1.0)
        else (0.0 if (cfg.enable_generator and generator_capex <= 0.0 and gen_net_val_ann >= 0.0) else None)
    )
    gen_kwh_yr = float(getattr(kpis, "generator_to_load_kwh", 0.0))
    gen_annuity = (
        generator_capex * ((r_disc * ((1.0 + r_disc) ** horizon_years)) / (((1.0 + r_disc) ** horizon_years) - 1.0))
        if (r_disc > 0 and generator_capex > 0)
        else (generator_capex / float(horizon_years))
    )
    gen_cost_per_kwh = (
        (gen_annuity + gen_total_opex) / gen_kwh_yr
        if (cfg.enable_generator and gen_kwh_yr > 1.0)
        else 0.0
    )

    dso_savings_eur = sums["base_p2"] - sums["comb_p2"]
    dso_savings_pct = (dso_savings_eur / sums["base_p2"] * 100.0) if sums["base_p2"] > 1e-6 else 0.0
    supplier_savings_eur = sums["base_p1"] - sums["comb_p1"]
    supplier_savings_pct = (supplier_savings_eur / sums["base_p1"] * 100.0) if sums["base_p1"] > 1e-6 else 0.0
    tax_metering_savings_eur = (sums["base_p3"] + sums["base_p4"]) - (sums["comb_p3"] + sums["comb_p4"])

    congestion_breach_kw = float(getattr(kpis, "remaining_overload_kw", 0.0))
    congestion_compliant = bool(congestion_breach_kw <= 0.05)

    peak_red = float(getattr(kpis, "peak_reduction_kw", 0.0))
    if peak_red > 0.1:
        if r_disc > 0:
            annuity_factor = (r_disc * ((1.0 + r_disc) ** horizon_years)) / (((1.0 + r_disc) ** horizon_years) - 1.0)
            ann_capex = total_capex * annuity_factor
        else:
            ann_capex = total_capex / float(horizon_years)
        ann_cost_shaved_kw = (ann_capex + system_om_and_fuel_y1) / peak_red
    else:
        ann_cost_shaved_kw = 0.0

    return {
        "eff_grid_rate": eff_grid_rate,
        "solar_direct_val": solar_direct_val,
        "solar_stored_val": solar_stored_val,
        "solar_gross_val_y1": solar_gross_val_y1,
        "solar_net_val_y1": solar_net_val_y1,
        "solar_iso_payback": solar_iso_payback,
        "bat_gross_val_y1": bat_gross_val_y1,
        "bat_net_val_y1": bat_net_val_y1,
        "bat_iso_payback": bat_iso_payback,
        "bat_cost_per_kwh": bat_cost_per_kwh,
        "gen_net_val_y1": gen_net_val_y1,
        "gen_iso_payback": gen_iso_payback,
        "gen_cost_per_kwh": gen_cost_per_kwh,
        "dso_savings_eur": dso_savings_eur,
        "dso_savings_pct": dso_savings_pct,
        "supplier_savings_eur": supplier_savings_eur,
        "supplier_savings_pct": supplier_savings_pct,
        "tax_metering_savings_eur": tax_metering_savings_eur,
        "congestion_breach_kw": congestion_breach_kw,
        "congestion_compliant": congestion_compliant,
        "ann_cost_shaved_kw": ann_cost_shaved_kw,
    }


__all__ = ["compute_residual_value", "compute_isolated_component_economics"]
