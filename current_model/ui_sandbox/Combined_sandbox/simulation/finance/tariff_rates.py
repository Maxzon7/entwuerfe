"""
Tariff rate resolution and subsidy / net CAPEX helpers for Combined Financials.
"""

from typing import Any, Dict

from ...domain.models import CombinedFinancialConfig


def compute_subsidy_and_net_capex(hw_res: Dict[str, Any], fin_cfg: CombinedFinancialConfig) -> Dict[str, float]:
    """Resolves gross CAPEX, subsidy credits, avoided grid upgrade offset, and net CAPEX."""
    gross_capex = hw_res["solar_capex"] + hw_res["battery_capex"] + hw_res["generator_capex"]
    sub_mode = str(getattr(fin_cfg, "subsidy_mode", "none") or "none")
    if sub_mode == "pct_of_capex":
        subsidy_credit = gross_capex * (
            max(0.0, min(100.0, float(getattr(fin_cfg, "subsidy_pct", 0.0) or 0.0))) / 100.0
        )
    elif sub_mode == "fixed_amount":
        subsidy_credit = min(gross_capex, max(0.0, float(getattr(fin_cfg, "subsidy_fixed_eur", 0.0) or 0.0)))
    else:
        subsidy_credit = 0.0
    avoided_upgrade_capex = (
        0.0
        if fin_cfg.strict_grid_congestion_mode
        else max(0.0, float(fin_cfg.avoided_grid_upgrade_capex_eur))
    )
    total_capex = max(0.0, gross_capex - subsidy_credit - avoided_upgrade_capex)
    return {
        "gross_capex": gross_capex,
        "subsidy_credit": subsidy_credit,
        "avoided_upgrade_capex": avoided_upgrade_capex,
        "total_capex": total_capex,
    }


def resolve_tariff_rates(fin_cfg: CombinedFinancialConfig) -> Dict[str, Any]:
    """Resolves 4-Pillar, Single-Utility, and legacy flat tariff overrides into effective rates."""
    is_legacy_energy = fin_cfg.grid_energy_price_eur_kwh is not None
    en_p1 = True if is_legacy_energy else bool(fin_cfg.enable_pillar_1_supplier)
    en_p2 = True if fin_cfg.grid_capacity_fee_eur_kw_month is not None else bool(fin_cfg.enable_pillar_2_dso)
    en_p3 = True if fin_cfg.grid_fixed_fee_eur_month is not None else bool(fin_cfg.enable_pillar_3_metering)
    en_p4 = False if is_legacy_energy else bool(fin_cfg.enable_pillar_4_taxes)

    if is_legacy_energy:
        supp_kwh_rate = float(fin_cfg.grid_energy_price_eur_kwh)
        tax_kwh_rate = 0.0
        gvo_rate = 0.0
        is_dual_tou = False
    else:
        supp_kwh_rate = float(fin_cfg.supplier_energy_price_eur_kwh) if en_p1 else 0.0
        tax_kwh_rate = float(fin_cfg.energy_tax_eur_kwh) if en_p4 else 0.0
        gvo_rate = max(0.0, float(fin_cfg.supplier_gvo_surcharge_eur_kwh)) if en_p1 else 0.0
        is_dual_tou = bool(en_p1 and str(fin_cfg.supplier_pricing_mode) == "dual_tou")

    supp_ht_rate = float(fin_cfg.supplier_peak_ht_eur_kwh) if en_p1 else 0.0
    supp_nt_rate = float(fin_cfg.supplier_offpeak_nt_eur_kwh) if en_p1 else 0.0

    if fin_cfg.grid_capacity_fee_eur_kw_month is not None:
        dso_cap_rate = float(fin_cfg.grid_capacity_fee_eur_kw_month)
        dso_peak_rate = 0.0
    else:
        dso_cap_rate = float(fin_cfg.dso_capacity_fee_eur_kw_month) if en_p2 else 0.0
        dso_peak_rate = float(fin_cfg.dso_peak_demand_fee_eur_kw_month) if en_p2 else 0.0

    if fin_cfg.grid_fixed_fee_eur_month is not None:
        supp_fixed_mo = 0.0
        dso_conn_mo = 0.0
        dso_trans_fix_mo = float(fin_cfg.grid_fixed_fee_eur_month) if en_p2 else 0.0
        dso_fixed_mo = dso_trans_fix_mo
        meter_fixed_mo = 0.0
    else:
        supp_fixed_mo = float(fin_cfg.supplier_fixed_fee_eur_month) if en_p1 else 0.0
        dso_conn_mo = max(0.0, float(fin_cfg.dso_connection_fee_eur_month)) if en_p2 else 0.0
        dso_trans_fix_mo = max(0.0, float(fin_cfg.dso_fixed_fee_eur_month)) if en_p2 else 0.0
        dso_fixed_mo = dso_conn_mo + dso_trans_fix_mo
        meter_fixed_mo = float(fin_cfg.metering_fixed_fee_eur_month) if en_p3 else 0.0

    en_excess_pen = bool(fin_cfg.dso_enable_excess_capacity_penalty) and en_p2
    pen_rate_kw = float(fin_cfg.grid_overload_penalty_eur_kw) if en_excess_pen else 0.0
    tax_pct = (float(fin_cfg.tax_surcharge_pct) / 100.0) if en_p4 else 0.0
    dso_vol_rate = float(fin_cfg.dso_transport_eur_kwh) if en_p2 else 0.0
    dso_3win_tou = bool(fin_cfg.dso_enable_three_window_tou) and en_p2
    dso_pk_vol_rate = (
        float(fin_cfg.dso_transport_peak_eur_kwh)
        if fin_cfg.dso_transport_peak_eur_kwh is not None
        else dso_vol_rate
    ) if en_p2 else 0.0
    dso_off_vol_rate = (
        float(fin_cfg.dso_transport_offpeak_eur_kwh)
        if fin_cfg.dso_transport_offpeak_eur_kwh is not None
        else dso_vol_rate
    ) if en_p2 else 0.0
    dso_sh_vol_rate = (
        float(fin_cfg.dso_transport_shoulder_eur_kwh)
        if fin_cfg.dso_transport_shoulder_eur_kwh > 0.0
        else dso_vol_rate
    ) if en_p2 else 0.0
    dso_pico_peak_only = bool(fin_cfg.dso_bill_peak_on_pico_only) and en_p2
    dso_reg_adj_mo = float(fin_cfg.dso_regulatory_adjustments_eur_month) if en_p2 else 0.0
    trafo_rent_mo = float(fin_cfg.avoided_transformer_rent_eur_month) if en_p2 else 0.0
    vat_frac = max(0.0, float(fin_cfg.vat_rate_pct)) / 100.0
    vat_on_levies = bool(fin_cfg.vat_applies_to_levies)
    annual_tax_credit = (
        0.0
        if (is_legacy_energy or not en_p4)
        else max(0.0, float(fin_cfg.annual_tax_reduction_credit_eur))
    )

    return {
        "en_p1": en_p1,
        "en_p2": en_p2,
        "en_p3": en_p3,
        "en_p4": en_p4,
        "supp_kwh_rate": supp_kwh_rate,
        "tax_kwh_rate": tax_kwh_rate,
        "gvo_rate": gvo_rate,
        "is_dual_tou": is_dual_tou,
        "supp_ht_rate": supp_ht_rate,
        "supp_nt_rate": supp_nt_rate,
        "dso_cap_rate": dso_cap_rate,
        "dso_peak_rate": dso_peak_rate,
        "supp_fixed_mo": supp_fixed_mo,
        "dso_conn_mo": dso_conn_mo,
        "dso_trans_fix_mo": dso_trans_fix_mo,
        "dso_fixed_mo": dso_fixed_mo,
        "meter_fixed_mo": meter_fixed_mo,
        "pen_rate_kw": pen_rate_kw,
        "tax_pct": tax_pct,
        "dso_vol_rate": dso_vol_rate,
        "dso_3win_tou": dso_3win_tou,
        "dso_pk_vol_rate": dso_pk_vol_rate,
        "dso_off_vol_rate": dso_off_vol_rate,
        "dso_sh_vol_rate": dso_sh_vol_rate,
        "dso_pico_peak_only": dso_pico_peak_only,
        "dso_reg_adj_mo": dso_reg_adj_mo,
        "trafo_rent_mo": trafo_rent_mo,
        "vat_frac": vat_frac,
        "vat_on_levies": vat_on_levies,
        "annual_tax_credit": annual_tax_credit,
    }


__all__ = ["compute_subsidy_and_net_capex", "resolve_tariff_rates"]
