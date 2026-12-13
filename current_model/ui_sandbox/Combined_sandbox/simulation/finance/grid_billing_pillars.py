"""
Per-month Pillar 1 (Supplier) and Pillar 2 (DSO) calculation helpers.
"""

from typing import Any, Dict, Tuple


def compute_month_p1_supply(
    rates: Dict[str, Any],
    cons_kwh: float,
    comb_imp_kwh: float,
    cons_ht_kwh: float,
    cons_nt_kwh: float,
    imp_ht_kwh: float,
    imp_nt_kwh: float,
) -> Tuple[Tuple[float, float, float, float, float], Tuple[float, float, float, float, float]]:
    """Returns `(base_tuple, comb_tuple)` of `(ht, nt, gvo, energy_total, pillar1_total)`."""
    if not rates["en_p1"]:
        return (0.0, 0.0, 0.0, 0.0, 0.0), (0.0, 0.0, 0.0, 0.0, 0.0)

    supp_fixed_mo = rates["supp_fixed_mo"]
    gvo_rate = rates["gvo_rate"]
    if rates["is_dual_tou"]:
        raw_b_tot = float(cons_ht_kwh + cons_nt_kwh)
        if raw_b_tot > 1e-6:
            b_ht_kwh = cons_kwh * (float(cons_ht_kwh) / raw_b_tot)
            b_nt_kwh = max(0.0, cons_kwh - b_ht_kwh)
        else:
            b_ht_kwh, b_nt_kwh = cons_kwh * 0.55, cons_kwh * 0.45

        raw_c_tot = float(imp_ht_kwh + imp_nt_kwh)
        if raw_c_tot > 1e-6:
            c_ht_kwh = comb_imp_kwh * (float(imp_ht_kwh) / raw_c_tot)
            c_nt_kwh = max(0.0, comb_imp_kwh - c_ht_kwh)
        else:
            c_ht_kwh, c_nt_kwh = comb_imp_kwh * 0.55, comb_imp_kwh * 0.45

        b_supp_ht = b_ht_kwh * rates["supp_ht_rate"]
        b_supp_nt = b_nt_kwh * rates["supp_nt_rate"]
        c_supp_ht = c_ht_kwh * rates["supp_ht_rate"]
        c_supp_nt = c_nt_kwh * rates["supp_nt_rate"]
    else:
        b_supp_ht = cons_kwh * rates["supp_kwh_rate"]
        b_supp_nt = 0.0
        c_supp_ht = comb_imp_kwh * rates["supp_kwh_rate"]
        c_supp_nt = 0.0

    b_supp_gvo = cons_kwh * gvo_rate
    b_supp_en = b_supp_ht + b_supp_nt + b_supp_gvo
    b_p1 = b_supp_en + supp_fixed_mo

    c_supp_gvo = comb_imp_kwh * gvo_rate
    c_supp_en = c_supp_ht + c_supp_nt + c_supp_gvo
    c_p1 = c_supp_en + supp_fixed_mo

    return (b_supp_ht, b_supp_nt, b_supp_gvo, b_supp_en, b_p1), (
        c_supp_ht, c_supp_nt, c_supp_gvo, c_supp_en, c_p1
    )


def compute_month_p2_dso(
    rates: Dict[str, Any],
    cfg: Any,
    fin_cfg: Any,
    m_idx_0: int,
    arrs: Dict[str, Any],
    cons_kwh: float,
    comb_imp_kwh: float,
    base_peak_kw: float,
    comb_peak_kw: float,
    base_over_kw: float,
    comb_over_kw: float,
    comb_is_breach: bool,
    has_active_mitigation: bool,
) -> Dict[str, float]:
    """Computes Pillar 2 DSO capacity, peak, TOU transport, penalty, and transformer rent for one month."""
    if not rates["en_p2"]:
        return {
            "b_billed_cap_kw": 0.0, "c_billed_cap_kw": 0.0,
            "b_billed_pk_kw": 0.0, "c_billed_pk_kw": 0.0,
            "b_pk_kwh": 0.0, "b_off_kwh": 0.0, "b_sh_kwh": 0.0,
            "c_pk_kwh": 0.0, "c_off_kwh": 0.0, "c_sh_kwh": 0.0,
            "b_vol_pk": 0.0, "b_vol_off": 0.0, "b_vol_sh": 0.0,
            "c_vol_pk": 0.0, "c_vol_off": 0.0, "c_vol_sh": 0.0,
            "b_pen": 0.0, "b_cap": 0.0, "b_pk": 0.0, "b_vol": 0.0, "b_p2": 0.0,
            "c_pen": 0.0, "c_cap": 0.0, "c_pk": 0.0, "c_vol": 0.0, "c_p2": 0.0,
            "c_trafo_rent_mo": 0.0,
        }

    grid_lim = cfg.grid_limit_kw
    b_billed_cap_kw = max(grid_lim, base_peak_kw) if fin_cfg.dso_adjust_capacity_on_breach else grid_lim
    c_billed_cap_kw = max(grid_lim, comb_peak_kw) if fin_cfg.dso_adjust_capacity_on_breach else grid_lim
    dso_pico_only = rates["dso_pico_peak_only"]
    base_pico_pk = float(arrs["base_pico_pk_m"][m_idx_0])
    comb_pico_pk = float(arrs["comb_pico_pk_m"][m_idx_0])
    b_billed_pk_kw = base_pico_pk if (dso_pico_only and base_pico_pk > 0.0) else base_peak_kw
    c_billed_pk_kw = comb_pico_pk if (dso_pico_only and comb_pico_pk > 0.0) else comb_peak_kw

    dso_pk_vol_rate = rates["dso_pk_vol_rate"]
    dso_off_vol_rate = rates["dso_off_vol_rate"]
    dso_sh_vol_rate = rates["dso_sh_vol_rate"]

    if rates["dso_3win_tou"]:
        b_pico = float(arrs["cons_pico_m"][m_idx_0])
        b_valle = float(arrs["cons_valle_m"][m_idx_0])
        b_3w_tot = b_pico + b_valle + float(arrs["cons_resto_m"][m_idx_0])
        b_scale = (cons_kwh / b_3w_tot) if b_3w_tot > 1e-6 else 0.0
        b_pk_kwh = b_pico * b_scale if b_3w_tot > 1e-6 else cons_kwh * 0.21
        b_off_kwh = b_valle * b_scale if b_3w_tot > 1e-6 else cons_kwh * 0.21
        b_sh_kwh = max(0.0, cons_kwh - b_pk_kwh - b_off_kwh)

        c_pico = float(arrs["imp_pico_m"][m_idx_0])
        c_valle = float(arrs["imp_valle_m"][m_idx_0])
        c_3w_tot = c_pico + c_valle + float(arrs["imp_resto_m"][m_idx_0])
        c_scale = (comb_imp_kwh / c_3w_tot) if c_3w_tot > 1e-6 else 0.0
        c_pk_kwh = c_pico * c_scale if c_3w_tot > 1e-6 else comb_imp_kwh * 0.21
        c_off_kwh = c_valle * c_scale if c_3w_tot > 1e-6 else comb_imp_kwh * 0.21
        c_sh_kwh = max(0.0, comb_imp_kwh - c_pk_kwh - c_off_kwh)

        b_vol_pk = b_pk_kwh * dso_pk_vol_rate
        b_vol_off = b_off_kwh * dso_off_vol_rate
        b_vol_sh = b_sh_kwh * dso_sh_vol_rate
        c_vol_pk = c_pk_kwh * dso_pk_vol_rate
        c_vol_off = c_off_kwh * dso_off_vol_rate
        c_vol_sh = c_sh_kwh * dso_sh_vol_rate
    else:
        cons_ht = float(arrs["cons_ht_m"][m_idx_0])
        raw_b2_tot = cons_ht + float(arrs["cons_nt_m"][m_idx_0])
        b_pk_kwh = cons_kwh * (cons_ht / raw_b2_tot) if raw_b2_tot > 1e-6 else cons_kwh * 0.55
        b_off_kwh = max(0.0, cons_kwh - b_pk_kwh)
        b_sh_kwh = 0.0

        imp_ht = float(arrs["imp_ht_m"][m_idx_0])
        raw_c2_tot = imp_ht + float(arrs["imp_nt_m"][m_idx_0])
        c_pk_kwh = comb_imp_kwh * (imp_ht / raw_c2_tot) if raw_c2_tot > 1e-6 else comb_imp_kwh * 0.55
        c_off_kwh = max(0.0, comb_imp_kwh - c_pk_kwh)
        c_sh_kwh = 0.0

        b_vol_pk = b_pk_kwh * dso_pk_vol_rate
        b_vol_off = b_off_kwh * dso_off_vol_rate
        b_vol_sh = 0.0
        c_vol_pk = c_pk_kwh * dso_pk_vol_rate
        c_vol_off = c_off_kwh * dso_off_vol_rate
        c_vol_sh = 0.0

    pen_rate = rates["pen_rate_kw"]
    cap_rate = rates["dso_cap_rate"]
    pk_rate = rates["dso_peak_rate"]
    dso_fixed_mo = rates["dso_fixed_mo"]
    trafo_rent_mo = rates["trafo_rent_mo"]
    dso_reg_adj_mo = rates["dso_reg_adj_mo"]

    b_pen = base_over_kw * pen_rate
    b_cap = b_billed_cap_kw * cap_rate
    b_pk = b_billed_pk_kw * pk_rate
    b_vol = b_vol_pk + b_vol_off + b_vol_sh
    b_p2 = b_cap + b_pk + dso_fixed_mo + b_vol + trafo_rent_mo + b_pen + dso_reg_adj_mo

    c_pen = comb_over_kw * pen_rate
    c_cap = c_billed_cap_kw * cap_rate
    c_pk = c_billed_pk_kw * pk_rate
    c_vol = c_vol_pk + c_vol_off + c_vol_sh
    c_trafo_rent_mo = 0.0 if (has_active_mitigation and not comb_is_breach) else trafo_rent_mo
    c_p2 = c_cap + c_pk + dso_fixed_mo + c_vol + c_trafo_rent_mo + c_pen + dso_reg_adj_mo

    return {
        "b_billed_cap_kw": b_billed_cap_kw, "c_billed_cap_kw": c_billed_cap_kw,
        "b_billed_pk_kw": b_billed_pk_kw, "c_billed_pk_kw": c_billed_pk_kw,
        "b_pk_kwh": b_pk_kwh, "b_off_kwh": b_off_kwh, "b_sh_kwh": b_sh_kwh,
        "c_pk_kwh": c_pk_kwh, "c_off_kwh": c_off_kwh, "c_sh_kwh": c_sh_kwh,
        "b_vol_pk": b_vol_pk, "b_vol_off": b_vol_off, "b_vol_sh": b_vol_sh,
        "c_vol_pk": c_vol_pk, "c_vol_off": c_vol_off, "c_vol_sh": c_vol_sh,
        "b_pen": b_pen, "b_cap": b_cap, "b_pk": b_pk, "b_vol": b_vol, "b_p2": b_p2,
        "c_pen": c_pen, "c_cap": c_cap, "c_pk": c_pk, "c_vol": c_vol, "c_p2": c_p2,
        "c_trafo_rent_mo": c_trafo_rent_mo,
    }


__all__ = ["compute_month_p1_supply", "compute_month_p2_dso"]
