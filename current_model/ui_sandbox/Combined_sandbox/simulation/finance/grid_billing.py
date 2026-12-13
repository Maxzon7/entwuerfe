"""
Monthly 4-Pillar / Single-Utility grid billing and operational cost loop.
"""

from typing import Any, Dict
import numpy as np

from ...domain.constants import MONTH_NAMES_SHORT
from ...domain.models import CombinedFinancialConfig, CombinedSimulationResult
from .grid_billing_pillars import compute_month_p1_supply, compute_month_p2_dso
from .lifecycle import append_isolated_hardware_monthly_rows


def _estimate_variable_grid_rate(
    rates: Dict[str, Any],
    arrs: Dict[str, np.ndarray],
    comb_credit_ratio: float,
    comb_gross_tax_tot: float,
) -> float:
    """Estimates blended variable grid rate (€/kWh) for monthly Solar & Battery value attribution."""
    eff_supp = rates["supp_kwh_rate"] if rates["en_p1"] else 0.0
    if rates["en_p1"] and rates["is_dual_tou"]:
        tot_ht = float(np.sum(arrs["imp_ht_m"]))
        tot_nt = float(np.sum(arrs["imp_nt_m"]))
        if tot_ht + tot_nt > 1.0:
            eff_supp = (tot_ht * rates["supp_ht_rate"] + tot_nt * rates["supp_nt_rate"]) / (tot_ht + tot_nt)
    if rates["dso_3win_tou"]:
        tot_3w = float(np.sum(arrs["imp_pico_m"]) + np.sum(arrs["imp_valle_m"]) + np.sum(arrs["imp_resto_m"]))
        if tot_3w > 1.0:
            eff_dso = (
                float(np.sum(arrs["imp_pico_m"])) * rates["dso_pk_vol_rate"]
                + float(np.sum(arrs["imp_valle_m"])) * rates["dso_off_vol_rate"]
                + float(np.sum(arrs["imp_resto_m"])) * rates["dso_sh_vol_rate"]
            ) / tot_3w
        else:
            eff_dso = rates["dso_sh_vol_rate"]
    else:
        eff_dso = rates["dso_vol_rate"]
    tax_kwh = rates["tax_kwh_rate"]
    eff_tax = tax_kwh * (1.0 - comb_credit_ratio) if comb_gross_tax_tot > 1e-9 else tax_kwh
    return (eff_supp + rates["gvo_rate"] + eff_dso) * (1.0 + rates["tax_pct"]) + eff_tax


def compute_monthly_grid_billing(
    sim_res: CombinedSimulationResult,
    fin_cfg: CombinedFinancialConfig,
    rates: Dict[str, Any],
    hw_res: Dict[str, Any],
    arrs: Dict[str, np.ndarray],
) -> Dict[str, Any]:
    """
    Runs the monthly 4-Pillar / Single-Utility billing loop across active months and
    returns aggregated sums plus monthly statement row lists.
    """
    cfg = sim_res.system_config
    kpis = sim_res.kpis
    mb_df = sim_res.monthly_balance_df
    recorded_days = float(getattr(sim_res, "recorded_days", 365.0) or 365.0)
    is_full_year = bool(getattr(sim_res, "is_full_year", recorded_days >= 350.0))
    n_billed_months = max(1, len(mb_df)) if not mb_df.empty else 12
    period_frac = 1.0 if is_full_year else min(1.0, max(1.0 / 365.0, recorded_days / 365.0))
    billed_months_f = float(n_billed_months)

    total_cons_kwh_mb = float(mb_df["Consumption (kWh)"].sum()) if not mb_df.empty else 0.0
    total_imp_kwh_mb = float(mb_df["Combined Grid Import (kWh)"].sum()) if not mb_df.empty else 0.0
    period_tax_credit = rates["annual_tax_credit"] * period_frac
    base_gross_tax_tot = total_cons_kwh_mb * rates["tax_kwh_rate"]
    comb_gross_tax_tot = total_imp_kwh_mb * rates["tax_kwh_rate"]
    base_credit_ratio = min(1.0, period_tax_credit / base_gross_tax_tot) if base_gross_tax_tot > 1e-9 else 0.0
    comb_credit_ratio = min(1.0, period_tax_credit / comb_gross_tax_tot) if comb_gross_tax_tot > 1e-9 else 0.0

    var_grid_rate = _estimate_variable_grid_rate(rates, arrs, comb_credit_ratio, comb_gross_tax_tot)
    solar_om_annual = hw_res["solar_om_annual"]
    battery_om_annual = hw_res["battery_om_annual"]
    solar_om_period = solar_om_annual if is_full_year else solar_om_annual * (billed_months_f / 12.0)
    battery_om_period = battery_om_annual if is_full_year else battery_om_annual * (billed_months_f / 12.0)
    gen_lump_svc_monthly = hw_res["gen_lump_svc_annual"] / 12.0
    sol_om_monthly = solar_om_annual / 12.0
    bat_om_monthly = battery_om_annual / 12.0
    om_monthly = sol_om_monthly + bat_om_monthly
    feed_in_rate = max(0.0, float(fin_cfg.solar_export_feed_in_eur_kwh)) if cfg.enable_solar else 0.0
    has_active_mitigation = bool(cfg.enable_solar or cfg.enable_battery or cfg.enable_generator)

    sum_keys = (
        "base_p1", "base_p2", "base_p3", "base_p4", "base_pen",
        "base_supp_energy", "base_supp_ht", "base_supp_nt", "base_supp_gvo",
        "base_dso_cap", "base_dso_peak", "base_dso_vol", "base_dso_vol_pk",
        "base_dso_vol_off", "base_dso_vol_sh", "base_dso_pk_kwh", "base_dso_off_kwh",
        "base_dso_sh_kwh", "base_dso_reg", "base_dso_billed_pk", "base_dso_billed_cap",
        "base_tax_kwh_gross", "base_tax_credit", "base_tax_kwh", "base_tax_surcharge", "base_vat",
        "comb_p1", "comb_p2", "comb_p3", "comb_p4", "comb_pen",
        "comb_supp_energy", "comb_supp_ht", "comb_supp_nt", "comb_supp_gvo",
        "comb_dso_cap", "comb_dso_peak", "comb_dso_vol", "comb_dso_vol_pk",
        "comb_dso_vol_off", "comb_dso_vol_sh", "comb_dso_pk_kwh", "comb_dso_off_kwh",
        "comb_dso_sh_kwh", "comb_dso_reg", "comb_dso_billed_pk", "comb_dso_billed_cap",
        "comb_tax_kwh_gross", "comb_tax_credit", "comb_tax_kwh", "comb_tax_surcharge", "comb_vat",
        "gen_fuel_cost", "gen_maint_cost", "gen_rental_cost",
        "bat_peak_sav", "bat_grid_chg_cost", "gen_peak_sav", "comb_trafo_rent",
    )
    sums: Dict[str, float] = {k: 0.0 for k in sum_keys}
    base_breach_months = 0
    comb_breach_months = 0

    monthly_cost_rows, dso_monthly_rows, supplier_monthly_rows, tax_monthly_rows = [], [], [], []
    solar_fin_rows, battery_fin_rows, generator_fin_rows = [], [], []

    for row_idx, row in mb_df.iterrows():
        m_name = str(row["Month"])
        m_idx_0 = MONTH_NAMES_SHORT.index(m_name) if m_name in MONTH_NAMES_SHORT else min(11, int(row_idx))
        cons_kwh = float(row["Consumption (kWh)"])
        base_peak_kw = float(row["Current situation Peak (kW)"])
        base_over_kw = float(row["Current situation Overload (kW)"])
        comb_imp_kwh = float(row["Combined Grid Import (kWh)"])
        comb_peak_kw = float(row["Combined Grid Peak (kW)"])
        comb_over_kw = float(row["Remaining Overload (kW)"])
        sol_gen_m_kwh = float(row.get("Solar Generation (kWh)", 0.0)) if cfg.enable_solar else 0.0
        sol_dir_m_kwh = float(row.get("Solar Direct (kWh)", 0.0)) if cfg.enable_solar else 0.0
        sol_exp_m_kwh = float(row.get("Solar Export (kWh)", 0.0)) if cfg.enable_solar else 0.0
        sol_bat_m_kwh = float(arrs["sol_via_bess_m"][m_idx_0]) if (cfg.enable_solar and cfg.enable_battery) else 0.0
        b_dis_m_kwh = float(row.get("Battery Discharge (kWh)", 0.0)) if cfg.enable_battery else 0.0
        g_out_m_kwh = float(row.get("Generator Output (kWh)", 0.0)) if cfg.enable_generator else 0.0
        gen_hrs = float(row["Generator Runtime (hrs)"])
        gen_fuel = float(row["Generator Fuel"])

        (b_supp_ht, b_supp_nt, b_supp_gvo, b_supp_en, b_p1), (
            c_supp_ht, c_supp_nt, c_supp_gvo, c_supp_en, c_p1
        ) = compute_month_p1_supply(
            rates, cons_kwh, comb_imp_kwh,
            float(arrs["cons_ht_m"][m_idx_0]), float(arrs["cons_nt_m"][m_idx_0]),
            float(arrs["imp_ht_m"][m_idx_0]), float(arrs["imp_nt_m"][m_idx_0]),
        )

        base_is_breach = bool(base_peak_kw > cfg.grid_limit_kw + 0.05)
        comb_is_breach = bool(comb_peak_kw > cfg.grid_limit_kw + 0.05)
        if base_is_breach:
            base_breach_months += 1
        if comb_is_breach:
            comb_breach_months += 1

        p2 = compute_month_p2_dso(
            rates, cfg, fin_cfg, m_idx_0, arrs, cons_kwh, comb_imp_kwh,
            base_peak_kw, comb_peak_kw, base_over_kw, comb_over_kw,
            comb_is_breach, has_active_mitigation,
        )
        b_p2, c_p2 = p2["b_p2"], p2["c_p2"]
        b_p3 = rates["meter_fixed_mo"] if rates["en_p3"] else 0.0
        c_p3 = b_p3

        b_electric_net = b_p1 + b_p2 + b_p3
        c_electric_net = c_p1 + c_p2 + c_p3
        if rates["en_p4"]:
            b_tax_kwh_gross = cons_kwh * rates["tax_kwh_rate"]
            b_tax_credit = b_tax_kwh_gross * base_credit_ratio
            b_tax_kwh = b_tax_kwh_gross - b_tax_credit
            b_tax_sur = b_electric_net * rates["tax_pct"]
            b_p4 = b_tax_kwh + b_tax_sur

            c_tax_kwh_gross = comb_imp_kwh * rates["tax_kwh_rate"]
            c_tax_credit = c_tax_kwh_gross * comb_credit_ratio
            c_tax_kwh = c_tax_kwh_gross - c_tax_credit
            c_tax_sur = c_electric_net * rates["tax_pct"]
            c_p4 = c_tax_kwh + c_tax_sur
        else:
            b_tax_kwh_gross = b_tax_credit = b_tax_kwh = b_tax_sur = b_p4 = 0.0
            c_tax_kwh_gross = c_tax_credit = c_tax_kwh = c_tax_sur = c_p4 = 0.0

        b_tot = b_electric_net + b_p4
        b_vat_m = (b_tot if rates["vat_on_levies"] else b_electric_net) * rates["vat_frac"]
        c_vat_m = ((c_electric_net + c_p4) if rates["vat_on_levies"] else c_electric_net) * rates["vat_frac"]

        c_fuel = (gen_fuel * fin_cfg.fuel_price_eur_per_unit) if cfg.enable_generator else 0.0
        if cfg.enable_generator:
            if gen_lump_svc_monthly > 0.0:
                c_maint, c_rent = gen_lump_svc_monthly, 0.0
            else:
                c_maint = gen_hrs * fin_cfg.generator_maintenance_eur_per_hour
                gen_active = (gen_hrs > 0.0 or g_out_m_kwh > 0.0)
                if hw_res["gen_is_purchase"] or (
                    bool(getattr(fin_cfg, "generator_rental_active_months_only", False)) and not gen_active
                ):
                    c_rent = 0.0
                else:
                    c_rent = fin_cfg.generator_rental_eur_month
        else:
            c_maint = c_rent = 0.0
        c_tot = c_p1 + c_p2 + c_p3 + c_p4 + c_fuel + c_maint + c_rent + om_monthly

        # Accumulate totals
        sums["base_p1"] += b_p1; sums["base_p2"] += b_p2; sums["base_p3"] += b_p3; sums["base_p4"] += b_p4
        sums["base_pen"] += p2["b_pen"]; sums["base_supp_energy"] += b_supp_en
        sums["base_supp_ht"] += b_supp_ht; sums["base_supp_nt"] += b_supp_nt; sums["base_supp_gvo"] += b_supp_gvo
        sums["base_dso_cap"] += p2["b_cap"]; sums["base_dso_peak"] += p2["b_pk"]; sums["base_dso_vol"] += p2["b_vol"]
        sums["base_dso_vol_pk"] += p2["b_vol_pk"]; sums["base_dso_vol_off"] += p2["b_vol_off"]; sums["base_dso_vol_sh"] += p2["b_vol_sh"]
        sums["base_dso_pk_kwh"] += p2["b_pk_kwh"]; sums["base_dso_off_kwh"] += p2["b_off_kwh"]; sums["base_dso_sh_kwh"] += p2["b_sh_kwh"]
        sums["base_dso_reg"] += rates["dso_reg_adj_mo"]; sums["base_dso_billed_pk"] += p2["b_billed_pk_kw"]; sums["base_dso_billed_cap"] += p2["b_billed_cap_kw"]
        sums["base_tax_kwh_gross"] += b_tax_kwh_gross; sums["base_tax_credit"] += b_tax_credit; sums["base_tax_kwh"] += b_tax_kwh
        sums["base_tax_surcharge"] += b_tax_sur; sums["base_vat"] += b_vat_m

        sums["comb_p1"] += c_p1; sums["comb_p2"] += c_p2; sums["comb_p3"] += c_p3; sums["comb_p4"] += c_p4
        sums["comb_pen"] += p2["c_pen"]; sums["comb_supp_energy"] += c_supp_en
        sums["comb_supp_ht"] += c_supp_ht; sums["comb_supp_nt"] += c_supp_nt; sums["comb_supp_gvo"] += c_supp_gvo
        sums["comb_dso_cap"] += p2["c_cap"]; sums["comb_dso_peak"] += p2["c_pk"]; sums["comb_dso_vol"] += p2["c_vol"]
        sums["comb_dso_vol_pk"] += p2["c_vol_pk"]; sums["comb_dso_vol_off"] += p2["c_vol_off"]; sums["comb_dso_vol_sh"] += p2["c_vol_sh"]
        sums["comb_dso_pk_kwh"] += p2["c_pk_kwh"]; sums["comb_dso_off_kwh"] += p2["c_off_kwh"]; sums["comb_dso_sh_kwh"] += p2["c_sh_kwh"]
        sums["comb_dso_reg"] += rates["dso_reg_adj_mo"]; sums["comb_dso_billed_pk"] += p2["c_billed_pk_kw"]; sums["comb_dso_billed_cap"] += p2["c_billed_cap_kw"]
        sums["comb_tax_kwh_gross"] += c_tax_kwh_gross; sums["comb_tax_credit"] += c_tax_credit; sums["comb_tax_kwh"] += c_tax_kwh
        sums["comb_tax_surcharge"] += c_tax_sur; sums["comb_vat"] += c_vat_m
        sums["comb_trafo_rent"] += p2["c_trafo_rent_mo"]

        sums["gen_fuel_cost"] += c_fuel; sums["gen_maint_cost"] += c_maint; sums["gen_rental_cost"] += c_rent

        m_dso_peak_pen_sav = max(0.0, (p2["b_cap"] - p2["c_cap"]) + (p2["b_pk"] - p2["c_pk"]) + (p2["b_pen"] - p2["c_pen"]) + (rates["trafo_rent_mo"] - p2["c_trafo_rent_mo"]))
        b_shv_kw = float(arrs["bess_shave_kw_m"][m_idx_0]) if cfg.enable_battery else 0.0
        g_shv_kw = float(arrs["gen_shave_kw_m"][m_idx_0]) if cfg.enable_generator else 0.0
        if b_shv_kw > 0.0 and g_shv_kw > 0.0:
            w_bess = b_shv_kw / (b_shv_kw + g_shv_kw)
            w_gen = 1.0 - w_bess
        elif b_shv_kw > 0.0 or (cfg.enable_battery and b_dis_m_kwh > 0.0 and g_shv_kw <= 0.0):
            w_bess, w_gen = 1.0, 0.0
        elif g_shv_kw > 0.0 or (cfg.enable_generator and g_out_m_kwh > 0.0):
            w_bess, w_gen = 0.0, 1.0
        else:
            w_bess, w_gen = 0.0, 0.0

        m_bat_peak_sav = m_dso_peak_pen_sav * w_bess
        m_gen_peak_sav = m_dso_peak_pen_sav * w_gen
        sums["bat_peak_sav"] += m_bat_peak_sav
        sums["gen_peak_sav"] += m_gen_peak_sav
        m_bat_grid_chg_cost = float(arrs["bess_chg_grid_m"][m_idx_0]) * var_grid_rate if cfg.enable_battery else 0.0
        sums["bat_grid_chg_cost"] += m_bat_grid_chg_cost

        append_isolated_hardware_monthly_rows(
            m_name=m_name, cfg=cfg, kpis=kpis, var_grid_rate=var_grid_rate, feed_in_rate=feed_in_rate,
            sol_om_monthly=sol_om_monthly, bat_om_monthly=bat_om_monthly,
            sol_gen_m_kwh=sol_gen_m_kwh, sol_dir_m_kwh=sol_dir_m_kwh, sol_bat_m_kwh=sol_bat_m_kwh,
            sol_exp_m_kwh=sol_exp_m_kwh, b_dis_m_kwh=b_dis_m_kwh,
            pv_chg_b_kwh=float(arrs["pv_chg_bess_m"][m_idx_0]), grd_chg_b_kwh=float(arrs["bess_chg_grid_m"][m_idx_0]),
            b_shv_kw=b_shv_kw, m_bat_peak_sav=m_bat_peak_sav, m_bat_grid_chg_cost=m_bat_grid_chg_cost,
            gen_hrs=gen_hrs, g_out_m_kwh=g_out_m_kwh, gen_fuel=gen_fuel,
            g_shv_kw=g_shv_kw, m_gen_peak_sav=m_gen_peak_sav,
            c_fuel=c_fuel, c_maint=c_maint, c_rent=c_rent,
            solar_fin_rows=solar_fin_rows, battery_fin_rows=battery_fin_rows, generator_fin_rows=generator_fin_rows,
        )

        dso_monthly_rows.append({
            "Month": m_name, "Current Peak (kW)": round(base_peak_kw, 1), "With System Peak (kW)": round(comb_peak_kw, 1),
            "Billed Capacity (kW)": round(p2["c_billed_cap_kw"], 1), "Fixed Fees (€)": round(rates["dso_fixed_mo"], 0),
            "Booked Capacity (€)": round(p2["c_cap"], 0), "Peak Demand Fee (€)": round(p2["c_pk"], 0),
            "kWh Transport (€)": round(p2["c_vol"], 0), "Overload Penalty (€)": round(p2["c_pen"], 0),
            "DSO Current (€)": round(b_p2, 0), "DSO With System (€)": round(c_p2, 0), "DSO Savings (€)": round(b_p2 - c_p2, 0),
        })
        supplier_monthly_rows.append({
            "Month": m_name, "Current Load (kWh)": round(cons_kwh, 0), "Grid Import (kWh)": round(comb_imp_kwh, 0),
            "Import Peak HT (€)": round(c_supp_ht, 0), "Import Off-Peak NT (€)": round(c_supp_nt, 0),
            "Surcharge & Base (€)": round(c_supp_gvo + rates["supp_fixed_mo"], 0),
            "Supplier Current (€)": round(b_p1, 0), "Supplier With System (€)": round(c_p1, 0), "Supplier Savings (€)": round(b_p1 - c_p1, 0),
        })
        tax_monthly_rows.append({
            "Month": m_name, "Metering (€)": round(c_p3, 0), "Energy Tax Gross (€)": round(c_tax_kwh_gross, 0),
            "Tax Credit (-€)": round(-c_tax_credit, 0), "Tax Surcharge (€)": round(c_tax_sur, 0),
            "VAT With System (€)": round(c_vat_m, 0), "Tax & Metering Current (€)": round(b_p3 + b_p4, 0),
            "Tax & Metering System (€)": round(c_p3 + c_p4, 0), "Savings (€)": round((b_p3 + b_p4) - (c_p3 + c_p4), 0),
        })
        supp_fixed_mo, dso_fixed_mo, meter_fixed_mo = rates["supp_fixed_mo"], rates["dso_fixed_mo"], rates["meter_fixed_mo"]
        monthly_cost_rows.append({
            "Month": m_name, "Current situation Peak (kW)": round(base_peak_kw, 1), "Combined Grid Peak (kW)": round(comb_peak_kw, 1),
            "Combined Grid Import (kWh)": round(comb_imp_kwh, 0),
            "Combined Standing & Metering (€)": round(supp_fixed_mo + dso_fixed_mo + meter_fixed_mo, 2),
            "Combined Booked Capacity (€)": round(p2["c_cap"], 2), "Combined Peak Demand Fee (€)": round(p2["c_pk"], 2),
            "Combined DSO Transport (€)": round(p2["c_vol"], 2), "Combined DSO Total (€)": round(c_p2, 2),
            "Current situation DSO Total (€)": round(b_p2, 2), "Combined Supply & Tax (€)": round(c_supp_en + c_p4, 2),
            "Current situation Supply & Tax (€)": round(b_supp_en + b_p4, 2),
            "Current situation Energy & Taxes (€)": round(b_p1 - supp_fixed_mo + b_p4, 2),
            "Current situation Network & Standing (€)": round(b_p2 - p2["b_pen"] + supp_fixed_mo + b_p3, 2),
            "Current situation Overload Penalty (€)": round(p2["b_pen"], 2), "Current situation Total (€)": round(b_tot, 2),
            "Combined Grid Energy & Taxes (€)": round(c_p1 - supp_fixed_mo + c_p4, 2),
            "Combined Network & Standing (€)": round(c_p2 - p2["c_pen"] + supp_fixed_mo + c_p3, 2),
            "Combined Overload Penalty (€)": round(p2["c_pen"], 2),
            "Generator Fuel & Maint & Rental (€)": round(c_fuel + c_maint + c_rent, 2),
            "Solar & Battery O&M (€)": round(om_monthly, 2), "Combined System Total OPEX (€)": round(c_tot, 2),
            "Monthly Savings (€)": round(b_tot - c_tot, 2),
        })

    return {
        "sums": sums,
        "base_breach_months": base_breach_months,
        "comb_breach_months": comb_breach_months,
        "recorded_days": recorded_days,
        "is_full_year": is_full_year,
        "n_billed_months": n_billed_months,
        "billed_months_f": billed_months_f,
        "period_frac": period_frac,
        "var_grid_rate": var_grid_rate,
        "solar_om_period": solar_om_period,
        "battery_om_period": battery_om_period,
        "monthly_cost_rows": monthly_cost_rows,
        "dso_monthly_rows": dso_monthly_rows,
        "supplier_monthly_rows": supplier_monthly_rows,
        "tax_monthly_rows": tax_monthly_rows,
        "solar_fin_rows": solar_fin_rows,
        "battery_fin_rows": battery_fin_rows,
        "generator_fin_rows": generator_fin_rows,
    }


__all__ = ["compute_monthly_grid_billing"]
