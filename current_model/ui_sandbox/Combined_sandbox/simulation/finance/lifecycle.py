"""
N-year lifecycle cashflow projection and isolated hardware monthly row builder.
"""

from typing import Any, Dict, List, Optional
import numpy as np

from .monthly_arrays import _calculate_irr


def compute_15y_lifecycle_projection(
    total_capex: float,
    battery_aug_eur: float,
    aug_yr: int,
    baseline_total_opex: float,
    combined_grid_total: float,
    system_om_and_fuel_y1: float,
    solar_export_rev_y1: float,
    annual_savings: float,
    sys_energy_y1: float,
    solar_capex: float,
    solar_om_annual: float,
    solar_total_generation_kwh: float,
    enable_solar: bool,
    discount_rate_pct: float,
    tariff_escalation_pct_pa: float,
    om_inflation_pct_pa: float,
    system_degradation_pct_pa: float,
    bill_volume_avoided_y1: Optional[float] = None,
    bill_peak_avoided_y1: Optional[float] = None,
    horizon_years: int = 15,
    solar_degradation_pct_pa: Optional[float] = None,
    battery_degradation_pct_pa: Optional[float] = None,
    generator_degradation_pct_pa: float = 0.0,
    solar_vol_share: float = 1.0,
    gen_fuel_y1: float = 0.0,
    pv_inv_repl_eur: float = 0.0,
    pv_inv_repl_yr: int = 12,
    residual_value_eur: float = 0.0,
) -> Dict[str, Any]:
    """
    Evaluates the N-year (default 15, configurable 5-30) escalated/degraded cashflow schedule,
    cumulative TCO curves, simple & discounted payback periods, IRR, NPV, system LCOE, solar LCOE, and BCR.
    """
    n_years = max(5, min(30, int(horizon_years or 15)))
    r_disc = max(0.0, float(discount_rate_pct)) / 100.0
    r_tariff = max(0.0, float(tariff_escalation_pct_pa)) / 100.0
    r_om = max(0.0, float(om_inflation_pct_pa)) / 100.0
    d_sys = max(0.0, float(system_degradation_pct_pa)) / 100.0
    d_sol = max(0.0, float(solar_degradation_pct_pa)) / 100.0 if solar_degradation_pct_pa is not None else d_sys
    d_bat = max(0.0, float(battery_degradation_pct_pa)) / 100.0 if battery_degradation_pct_pa is not None else d_sys
    d_gen = max(0.0, float(generator_degradation_pct_pa)) / 100.0
    sol_share = float(np.clip(solar_vol_share, 0.0, 1.0))

    bill_avoided_y1 = max(0.0, baseline_total_opex - combined_grid_total)
    cashflow_rows: List[dict] = []
    cum_cf = -total_capex
    cum_disc_cf = -total_capex
    npv_acc = -total_capex

    cashflow_rows.append({
        "Year": 0,
        "Tariff Escalation Factor": 1.0,
        "Investment & Augmentation (€)": round(-total_capex, 0),
        "Current situation Bill (€)": 0.0,
        "Combined Grid Bill (€)": 0.0,
        "System O&M & Fuel (€)": 0.0,
        "Export Revenue (€)": 0.0,
        "Combined System OPEX (€)": 0.0,
        "Annual Net Savings (€)": 0.0,
        "Net Cashflow (€)": round(-total_capex, 0),
        "Cumulative Cashflow (€)": round(cum_cf, 0),
        "Discounted Cashflow (€)": round(-total_capex, 0),
        "Cumulative TCO Current situation (€)": 0.0,
        "Cumulative TCO Combined system (€)": round(total_capex, 0),
    })

    tco_base_acc = 0.0
    tco_comb_acc = total_capex
    net_cfs_for_irr = [-total_capex]
    simple_payback_years: Optional[float] = None
    discounted_payback_years: Optional[float] = None
    disc_sys_energy_acc = 0.0
    disc_sys_cost_acc = total_capex
    disc_gross_benefits_acc = 0.0
    pv_inv_repl_total = 0.0

    use_split_deg = (
        bill_volume_avoided_y1 is not None
        and bill_peak_avoided_y1 is not None
        and bill_avoided_y1 > 0.0
    )
    vol_sav_y1 = float(bill_volume_avoided_y1) if use_split_deg else bill_avoided_y1
    pk_sav_y1 = float(bill_peak_avoided_y1) if use_split_deg else 0.0

    for yr in range(1, n_years + 1):
        esc_tariff = (1.0 + r_tariff) ** (yr - 1)
        esc_om = (1.0 + r_om) ** (yr - 1)
        deg_sol = max(0.0, (1.0 - d_sol) ** (yr - 1))

        # Cyclic BESS repowering resets SoH to 100% in repowering years (never on final year)
        is_bess_repower_yr = bool(battery_aug_eur > 0.0 and aug_yr >= 2 and (yr % aug_yr == 0) and yr < n_years)
        bess_age = ((yr - 1) % aug_yr) if (battery_aug_eur > 0.0 and aug_yr >= 2) else (yr - 1)
        deg_bat = max(0.0, (1.0 - d_bat) ** bess_age)
        deg_vol = sol_share * deg_sol + (1.0 - sol_share) * deg_bat

        b_bill_yr = baseline_total_opex * esc_tariff
        if use_split_deg:
            # Volumetric PV & shifted-energy savings degrade with component rates;
            # Peak-shaving & penalty savings remain stable as capacity keeps peaks below limit.
            avoided_bill_yr = max(0.0, (vol_sav_y1 * deg_vol + pk_sav_y1) * esc_tariff)
        else:
            avoided_bill_yr = bill_avoided_y1 * deg_vol * esc_tariff
        c_grid_yr = max(0.0, b_bill_yr - avoided_bill_yr)

        gen_fuel_drift = (
            gen_fuel_y1 * (((1.0 + d_gen) ** (yr - 1)) - 1.0) * esc_om
            if (gen_fuel_y1 > 0.0 and d_gen > 0.0)
            else 0.0
        )
        om_sys_yr = system_om_and_fuel_y1 * esc_om + gen_fuel_drift
        exp_rev_yr = solar_export_rev_y1 * deg_sol * esc_tariff

        c_tot_yr = c_grid_yr + om_sys_yr - exp_rev_yr
        savings_yr = b_bill_yr - c_tot_yr

        yr_aug = -battery_aug_eur if is_bess_repower_yr else 0.0
        yr_inv = -pv_inv_repl_eur if (pv_inv_repl_eur > 0.0 and pv_inv_repl_yr >= 2 and yr == pv_inv_repl_yr and yr < n_years) else 0.0
        if yr_inv < 0.0:
            pv_inv_repl_total += abs(yr_inv)
        yr_resid = residual_value_eur if (residual_value_eur > 0.0 and yr == n_years) else 0.0
        yr_capex_event = yr_aug + yr_inv + yr_resid

        net_cf = savings_yr + yr_capex_event
        net_cfs_for_irr.append(net_cf)

        prev_cf = cum_cf
        cum_cf += net_cf

        disc_cf = net_cf / ((1.0 + r_disc) ** yr)
        prev_disc_cf = cum_disc_cf
        cum_disc_cf += disc_cf
        npv_acc += disc_cf

        if total_capex > 0.0:
            if simple_payback_years is None and cum_cf >= 0.0:
                fraction = (-prev_cf) / max(1e-6, net_cf) if net_cf > 0 else 0.0
                simple_payback_years = round((yr - 1) + max(0.0, min(1.0, fraction)), 1)

            if discounted_payback_years is None and cum_disc_cf >= 0.0:
                fraction = (-prev_disc_cf) / max(1e-6, disc_cf) if disc_cf > 0 else 0.0
                discounted_payback_years = round((yr - 1) + max(0.0, min(1.0, fraction)), 1)

        tco_base_acc += b_bill_yr
        tco_comb_acc += (c_tot_yr - yr_capex_event)

        disc_sys_energy_acc += (sys_energy_y1 * deg_vol) / ((1.0 + r_disc) ** yr)
        disc_sys_cost_acc += (om_sys_yr + abs(yr_aug) + abs(yr_inv) - yr_resid) / ((1.0 + r_disc) ** yr)
        disc_gross_benefits_acc += (avoided_bill_yr + exp_rev_yr) / ((1.0 + r_disc) ** yr)

        cashflow_rows.append({
            "Year": yr,
            "Tariff Escalation Factor": round(esc_tariff, 3),
            "Investment & Augmentation (€)": round(yr_capex_event, 0),
            "Current situation Bill (€)": round(b_bill_yr, 0),
            "Combined Grid Bill (€)": round(c_grid_yr, 0),
            "System O&M & Fuel (€)": round(om_sys_yr, 0),
            "Export Revenue (€)": round(exp_rev_yr, 0),
            "Combined System OPEX (€)": round(c_tot_yr, 0),
            "Annual Net Savings (€)": round(savings_yr, 0),
            "Net Cashflow (€)": round(net_cf, 0),
            "Cumulative Cashflow (€)": round(cum_cf, 0),
            "Discounted Cashflow (€)": round(disc_cf, 0),
            "Cumulative TCO Current situation (€)": round(tco_base_acc, 0),
            "Cumulative TCO Combined system (€)": round(tco_comb_acc, 0),
        })

    if total_capex <= 0.0:
        simple_payback_years = 0.0 if annual_savings >= 0.0 else None
        discounted_payback_years = 0.0 if annual_savings >= 0.0 else None

    irr_val = _calculate_irr(net_cfs_for_irr)
    sys_lcoe = (max(0.0, disc_sys_cost_acc) / disc_sys_energy_acc) if disc_sys_energy_acc > 1.0 else 0.0

    if enable_solar and solar_total_generation_kwh > 1.0:
        disc_sol_cost = solar_capex
        disc_sol_gen = 0.0
        for yr in range(1, n_years + 1):
            sol_inv_yr = pv_inv_repl_eur if (pv_inv_repl_eur > 0.0 and pv_inv_repl_yr >= 2 and yr == pv_inv_repl_yr and yr < n_years) else 0.0
            disc_sol_cost += (solar_om_annual * ((1.0 + r_om) ** (yr - 1)) + sol_inv_yr) / ((1.0 + r_disc) ** yr)
            disc_sol_gen += (solar_total_generation_kwh * max(0.0, (1.0 - d_sol) ** (yr - 1))) / ((1.0 + r_disc) ** yr)
        solar_iso_lcoe = disc_sol_cost / max(1.0, disc_sol_gen)
    else:
        solar_iso_lcoe = 0.0

    bcr_15y = (disc_gross_benefits_acc / max(1.0, disc_sys_cost_acc)) if disc_sys_cost_acc > 1.0 else 0.0

    return {
        "cashflow_rows": cashflow_rows,
        "simple_payback_years": simple_payback_years,
        "discounted_payback_years": discounted_payback_years,
        "npv_acc": npv_acc,
        "irr_val": irr_val,
        "tco_base_acc": tco_base_acc,
        "tco_comb_acc": tco_comb_acc,
        "sys_lcoe": sys_lcoe,
        "solar_iso_lcoe": solar_iso_lcoe,
        "bcr_15y": bcr_15y,
        "horizon_years": n_years,
        "pv_inv_repl_total_eur": pv_inv_repl_total,
        "residual_value_eur": residual_value_eur,
    }


def append_isolated_hardware_monthly_rows(
    m_name: str,
    cfg: Any,
    kpis: Any,
    var_grid_rate: float,
    feed_in_rate: float,
    sol_om_monthly: float,
    bat_om_monthly: float,
    sol_gen_m_kwh: float,
    sol_dir_m_kwh: float,
    sol_bat_m_kwh: float,
    sol_exp_m_kwh: float,
    b_dis_m_kwh: float,
    pv_chg_b_kwh: float,
    grd_chg_b_kwh: float,
    b_shv_kw: float,
    m_bat_peak_sav: float,
    m_bat_grid_chg_cost: float,
    gen_hrs: float,
    g_out_m_kwh: float,
    gen_fuel: float,
    g_shv_kw: float,
    m_gen_peak_sav: float,
    c_fuel: float,
    c_maint: float,
    c_rent: float,
    solar_fin_rows: List[dict],
    battery_fin_rows: List[dict],
    generator_fin_rows: List[dict],
) -> None:
    """Appends one month's isolated Solar, Battery, and Generator financial rows for chart/table verification."""
    m_sol_dir_val = sol_dir_m_kwh * var_grid_rate
    m_sol_shift_val = sol_bat_m_kwh * var_grid_rate
    m_sol_exp_rev = sol_exp_m_kwh * feed_in_rate
    m_sol_om = sol_om_monthly if cfg.enable_solar else 0.0
    m_sol_net = m_sol_dir_val + m_sol_shift_val + m_sol_exp_rev - m_sol_om
    solar_fin_rows.append({
        "Month": m_name,
        "PV Total (kWh)": round(sol_gen_m_kwh, 0),
        "Direct Used (kWh)": round(sol_dir_m_kwh, 0),
        "Via Battery (kWh)": round(sol_bat_m_kwh, 0),
        "Exported (kWh)": round(sol_exp_m_kwh, 0),
        "Direct Savings (€)": round(m_sol_dir_val, 0),
        "Battery-Shift Value (€)": round(m_sol_shift_val, 0),
        "Export Revenue (€)": round(m_sol_exp_rev, 0),
        "Solar O&M (€)": round(m_sol_om, 0),
        "Net Solar Benefit (€)": round(m_sol_net, 0),
    })

    m_bat_om = bat_om_monthly if cfg.enable_battery else 0.0
    m_bat_net = m_bat_peak_sav + m_sol_shift_val - m_bat_grid_chg_cost - m_bat_om
    battery_fin_rows.append({
        "Month": m_name,
        "Discharged (kWh)": round(b_dis_m_kwh, 0),
        "Solar Charged (kWh)": round(pv_chg_b_kwh if cfg.enable_battery else 0.0, 0),
        "Grid Charged (kWh)": round(grd_chg_b_kwh if cfg.enable_battery else 0.0, 0),
        "Peak Shaved (kW)": round(b_shv_kw, 1),
        "DSO Peak & Penalty Savings (€)": round(m_bat_peak_sav, 0),
        "Solar Shift Value (€)": round(m_sol_shift_val, 0),
        "Grid Charging Cost (€)": round(m_bat_grid_chg_cost, 0),
        "Battery O&M (€)": round(m_bat_om, 0),
        "Net Battery Benefit (€)": round(m_bat_net, 0),
    })

    m_gen_opex = c_fuel + c_maint + c_rent
    m_gen_net = m_gen_peak_sav - m_gen_opex
    generator_fin_rows.append({
        "Month": m_name,
        "Runtime (hrs)": round(gen_hrs if cfg.enable_generator else 0.0, 1),
        "Generated (kWh)": round(g_out_m_kwh, 0),
        f"Fuel ({kpis.generator_fuel_unit})": round(gen_fuel if cfg.enable_generator else 0.0, 1),
        "Peak Shaved (kW)": round(g_shv_kw, 1),
        "Avoided DSO Value (€)": round(m_gen_peak_sav, 0),
        "Fuel & Service (€)": round(c_fuel + c_maint, 0),
        "Rental (€)": round(c_rent, 0),
        "Net Generator Impact (€)": round(m_gen_net, 0),
    })


__all__ = ["compute_15y_lifecycle_projection", "append_isolated_hardware_monthly_rows"]
