"""
Hardware CAPEX, mid-life repowering, and annual O&M baseline computation.
"""

from typing import Any, Dict


def compute_hardware_capex_and_opex(cfg: Any, solar_deriv: Any, fin_cfg: Any) -> Dict[str, Any]:
    """
    Computes Solar, Battery (incl. Repowering), and Generator CAPEX, annual fixed/O&M baselines,
    pricing mode flags (Unit Rates vs. >0 Lump-Sum Override), and implied unit benchmarks.
    """
    # Solar CAPEX & O&M
    sol_lump_cap = max(0.0, float(getattr(fin_cfg, "solar_lump_sum_capex_eur", 0.0) or 0.0))
    sol_lump_om = max(0.0, float(getattr(fin_cfg, "solar_lump_sum_om_eur_year", 0.0) or 0.0))
    sol_ui_mode = getattr(fin_cfg, "solar_pricing_mode_ui", None)
    if not cfg.enable_solar:
        solar_capex = solar_modules_capex = solar_inverter_capex = solar_mounting_capex = 0.0
        solar_pricing_mode = "Inactive"
        solar_implied_kwp = 0.0
        solar_om_annual = 0.0
        solar_opex_mode = "Inactive"
    else:
        kwp = float(solar_deriv.installed_kwp)
        use_sol_lump = (sol_ui_mode == "lump_sum") or (sol_ui_mode is None and sol_lump_cap > 0.0)
        use_sol_detail = (sol_ui_mode == "detailed") or (
            sol_ui_mode is None and bool(getattr(fin_cfg, "solar_use_detailed_breakdown", False))
        )
        if use_sol_lump and sol_lump_cap > 0.0:
            solar_capex = sol_lump_cap
            solar_modules_capex = solar_capex
            solar_inverter_capex = 0.0
            solar_mounting_capex = 0.0
            solar_pricing_mode = "Lump-Sum Override"
        elif sol_ui_mode is None and fin_cfg.solar_capex_eur_kwp is not None:
            solar_capex = kwp * float(fin_cfg.solar_capex_eur_kwp)
            solar_modules_capex = solar_capex
            solar_inverter_capex = 0.0
            solar_mounting_capex = 0.0
            solar_pricing_mode = "Lump-Sum Override"
        elif use_sol_detail:
            solar_modules_capex = kwp * 1000.0 * float(fin_cfg.solar_modules_eur_wp)
            solar_inverter_capex = kwp * 1000.0 * float(fin_cfg.solar_inverter_eur_w)
            solar_mounting_capex = kwp * 1000.0 * float(fin_cfg.solar_mounting_eur_wp)
            solar_capex = solar_modules_capex + solar_inverter_capex + solar_mounting_capex
            solar_pricing_mode = "Detailed Breakdown"
        else:
            turnkey_rate = float(getattr(fin_cfg, "solar_turnkey_eur_kwp", 850.0))
            solar_capex = kwp * turnkey_rate
            w_mod = max(0.0, float(fin_cfg.solar_modules_eur_wp))
            w_inv = max(0.0, float(fin_cfg.solar_inverter_eur_w))
            w_mnt = max(0.0, float(fin_cfg.solar_mounting_eur_wp))
            w_sum = w_mod + w_inv + w_mnt
            if w_sum > 1e-6:
                solar_modules_capex = solar_capex * (w_mod / w_sum)
                solar_inverter_capex = solar_capex * (w_inv / w_sum)
                solar_mounting_capex = solar_capex - solar_modules_capex - solar_inverter_capex
            else:
                solar_modules_capex = solar_capex
                solar_inverter_capex = 0.0
                solar_mounting_capex = 0.0
            solar_pricing_mode = "Turnkey Unit Rate"

        solar_implied_kwp = (solar_capex / kwp) if kwp > 0.01 else 0.0
        if (sol_ui_mode == "lump_sum" or sol_ui_mode is None) and sol_lump_om > 0.0:
            solar_om_annual = sol_lump_om
            solar_opex_mode = "Lump-Sum Override"
        else:
            solar_om_annual = solar_capex * (fin_cfg.solar_om_pct_of_capex / 100.0)
            solar_opex_mode = "% of CAPEX"

    # Battery CAPEX, Repowering & O&M
    bat_lump_cap = max(0.0, float(getattr(fin_cfg, "battery_lump_sum_capex_eur", 0.0) or 0.0))
    bat_lump_om = max(0.0, float(getattr(fin_cfg, "battery_lump_sum_om_eur_year", 0.0) or 0.0))
    bat_lump_aug = max(0.0, float(getattr(fin_cfg, "battery_augmentation_lump_sum_eur", 0.0) or 0.0))
    bat_ui_mode = getattr(fin_cfg, "battery_pricing_mode_ui", None)
    if not cfg.enable_battery:
        battery_rack_capex = battery_inv_capex = battery_bop_capex = battery_capex = 0.0
        battery_pricing_mode = "Inactive"
        battery_implied_kwh = battery_implied_kw = 0.0
        battery_aug_eur = 0.0
        battery_repowering_mode = "Inactive"
        battery_om_annual = 0.0
        battery_opex_mode = "Inactive"
    else:
        use_bat_lump = (bat_ui_mode == "lump_sum") or (bat_ui_mode is None and bat_lump_cap > 0.0)
        if use_bat_lump and bat_lump_cap > 0.0:
            battery_capex = bat_lump_cap
            battery_rack_capex = battery_capex
            battery_inv_capex = 0.0
            battery_bop_capex = 0.0
            battery_pricing_mode = "Lump-Sum Override"
        else:
            battery_rack_capex = cfg.battery_capacity_kwh * fin_cfg.battery_capex_eur_kwh
            battery_inv_capex = cfg.battery_power_kw * fin_cfg.battery_capex_eur_kw
            battery_bop_capex = fin_cfg.battery_fixed_bop_eur if cfg.battery_capacity_kwh > 0 else 0.0
            battery_capex = battery_rack_capex + battery_inv_capex + battery_bop_capex
            battery_pricing_mode = "Unit Rates"

        battery_implied_kwh = (battery_capex / cfg.battery_capacity_kwh) if cfg.battery_capacity_kwh > 0.0 else 0.0
        battery_implied_kw = (battery_capex / cfg.battery_power_kw) if cfg.battery_power_kw > 0.0 else 0.0

        if fin_cfg.enable_battery_augmentation:
            if bat_lump_aug > 0.0:
                battery_aug_eur = bat_lump_aug
                battery_repowering_mode = "Lump-Sum Override"
            elif use_bat_lump and bat_lump_cap > 0.0:
                battery_aug_eur = battery_capex * (fin_cfg.battery_augmentation_pct_of_racks / 100.0)
                battery_repowering_mode = "% of Lump-Sum CAPEX"
            else:
                battery_aug_eur = battery_rack_capex * (fin_cfg.battery_augmentation_pct_of_racks / 100.0)
                battery_repowering_mode = "% of Racks"
        else:
            battery_aug_eur = 0.0
            battery_repowering_mode = "Disabled"

        if (bat_ui_mode == "lump_sum" or bat_ui_mode is None) and bat_lump_om > 0.0:
            battery_om_annual = bat_lump_om
            battery_opex_mode = "Lump-Sum Override"
        else:
            battery_om_annual = battery_capex * (fin_cfg.battery_om_pct_of_capex / 100.0)
            battery_opex_mode = "% of CAPEX"

    # Generator CAPEX & Service Override
    gen_ui_mode = getattr(fin_cfg, "generator_pricing_mode_ui", None)
    gen_is_purchase = (
        (gen_ui_mode in ("purchase", "lump_sum"))
        if gen_ui_mode is not None
        else (fin_cfg.generator_cost_model == "Purchase (CAPEX)")
    )
    gen_lump_cap = max(0.0, float(getattr(fin_cfg, "generator_lump_sum_capex_eur", 0.0) or 0.0))
    gen_lump_svc = max(0.0, float(getattr(fin_cfg, "generator_lump_sum_service_opex_eur_year", 0.0) or 0.0))
    if not cfg.enable_generator:
        generator_capex = 0.0
        generator_pricing_mode = "Inactive"
        generator_opex_mode = "Inactive"
        generator_implied_kw = 0.0
    else:
        use_gen_lump = (gen_ui_mode == "lump_sum") or (gen_ui_mode is None and gen_lump_cap > 0.0)
        if gen_is_purchase:
            if use_gen_lump and gen_lump_cap > 0.0:
                generator_capex = gen_lump_cap
                generator_pricing_mode = "Lump-Sum Override"
            else:
                generator_capex = float(fin_cfg.generator_capex_eur)
                generator_pricing_mode = "Purchase (CAPEX)"
        else:
            generator_capex = 0.0
            generator_pricing_mode = "Monthly Rental (OPEX)"
        generator_implied_kw = (
            (generator_capex / cfg.generator_rated_kw)
            if (generator_capex > 0.0 and cfg.generator_rated_kw > 0.0)
            else 0.0
        )
        use_gen_lump_svc = (gen_ui_mode == "lump_sum" or gen_ui_mode is None) and gen_lump_svc > 0.0
        generator_opex_mode = "Lump-Sum Service Override + Fuel" if use_gen_lump_svc else "Runtime & Fuel"
        if not use_gen_lump_svc:
            gen_lump_svc = 0.0

    return {
        "solar_capex": solar_capex,
        "solar_modules_capex": solar_modules_capex,
        "solar_inverter_capex": solar_inverter_capex,
        "solar_mounting_capex": solar_mounting_capex,
        "solar_om_annual": solar_om_annual,
        "solar_pricing_mode": solar_pricing_mode,
        "solar_opex_mode": solar_opex_mode,
        "solar_implied_kwp": solar_implied_kwp,
        "battery_capex": battery_capex,
        "battery_rack_capex": battery_rack_capex,
        "battery_inv_capex": battery_inv_capex,
        "battery_bop_capex": battery_bop_capex,
        "battery_aug_eur": battery_aug_eur,
        "battery_om_annual": battery_om_annual,
        "battery_pricing_mode": battery_pricing_mode,
        "battery_opex_mode": battery_opex_mode,
        "battery_repowering_mode": battery_repowering_mode,
        "battery_implied_kwh": battery_implied_kwh,
        "battery_implied_kw": battery_implied_kw,
        "gen_is_purchase": gen_is_purchase,
        "generator_capex": generator_capex,
        "generator_pricing_mode": generator_pricing_mode,
        "generator_opex_mode": generator_opex_mode,
        "generator_implied_kw": generator_implied_kw,
        "gen_lump_svc_annual": gen_lump_svc,
    }


__all__ = ["compute_hardware_capex_and_opex"]
