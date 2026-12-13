"""
Monthly TOU/dispatch array extraction and IRR solver.
"""

from typing import Any, Dict, List, Optional
import numpy as np
import pandas as pd


def extract_tou_and_dispatch_monthly_arrays(sim_res: Any, cfg: Any, kpis: Any) -> Dict[str, np.ndarray]:
    """Aggregates 15-minute 2-window (HT/NT), 3-window (Pico/Valle/Resto), and component dispatch arrays per month."""
    n_steps = len(sim_res.load_kw)
    dt = 0.25
    out: Dict[str, np.ndarray] = {
        k: np.zeros(12, dtype=float)
        for k in (
            "cons_ht_m", "cons_nt_m", "imp_ht_m", "imp_nt_m",
            "cons_pico_m", "cons_valle_m", "cons_resto_m",
            "imp_pico_m", "imp_valle_m", "imp_resto_m",
            "base_pico_pk_m", "comb_pico_pk_m",
            "pv_chg_bess_m", "bess_chg_grid_m", "bess_chg_gen_m", "gen_to_load_m",
            "bess_shave_kw_m", "gen_shave_kw_m",
        )
    }
    ts = sim_res.timestamps
    if n_steps > 0 and isinstance(ts, pd.DatetimeIndex) and len(ts) == n_steps:
        m_arr = ts.month.to_numpy(dtype=np.intp) - 1
        hr_arr = ts.hour.to_numpy(dtype=np.intp)
        is_peak_tou = (ts.dayofweek < 5) & (ts.hour >= 7) & (ts.hour < 23)
        is_pico_tou = (hr_arr >= 18) & (hr_arr < 23)
        is_valle_tou = (hr_arr >= 23) | (hr_arr < 5)
        is_resto_tou = (hr_arr >= 5) & (hr_arr < 18)

        p_load = np.maximum(0.0, np.asarray(sim_res.load_kw, dtype=float))
        p_imp = np.maximum(0.0, np.asarray(sim_res.grid_import_kw, dtype=float))
        p_dis = np.maximum(0.0, np.asarray(sim_res.bess_discharge_kw, dtype=float))
        p_csol = np.maximum(0.0, np.asarray(sim_res.bess_charge_solar_kw, dtype=float))
        p_cgrd = np.maximum(0.0, np.asarray(sim_res.bess_charge_grid_kw, dtype=float))
        p_cgen = np.maximum(0.0, np.asarray(sim_res.bess_charge_gen_kw, dtype=float))
        p_gen = np.maximum(0.0, np.asarray(sim_res.gen_to_load_kw, dtype=float))

        out["cons_ht_m"] = np.bincount(m_arr, weights=p_load * is_peak_tou, minlength=12) * dt
        out["cons_nt_m"] = np.bincount(m_arr, weights=p_load * (~is_peak_tou), minlength=12) * dt
        out["imp_ht_m"] = np.bincount(m_arr, weights=p_imp * is_peak_tou, minlength=12) * dt
        out["imp_nt_m"] = np.bincount(m_arr, weights=p_imp * (~is_peak_tou), minlength=12) * dt
        out["cons_pico_m"] = np.bincount(m_arr, weights=p_load * is_pico_tou, minlength=12) * dt
        out["cons_valle_m"] = np.bincount(m_arr, weights=p_load * is_valle_tou, minlength=12) * dt
        out["cons_resto_m"] = np.bincount(m_arr, weights=p_load * is_resto_tou, minlength=12) * dt
        out["imp_pico_m"] = np.bincount(m_arr, weights=p_imp * is_pico_tou, minlength=12) * dt
        out["imp_valle_m"] = np.bincount(m_arr, weights=p_imp * is_valle_tou, minlength=12) * dt
        out["imp_resto_m"] = np.bincount(m_arr, weights=p_imp * is_resto_tou, minlength=12) * dt
        out["pv_chg_bess_m"] = np.bincount(m_arr, weights=p_csol, minlength=12) * dt
        out["bess_chg_grid_m"] = np.bincount(m_arr, weights=p_cgrd, minlength=12) * dt
        out["bess_chg_gen_m"] = np.bincount(m_arr, weights=p_cgen, minlength=12) * dt
        out["gen_to_load_m"] = np.bincount(m_arr, weights=p_gen, minlength=12) * dt

        over_mask = p_load > cfg.grid_limit_kw
        for m_i in range(12):
            m_pico = (m_arr == m_i) & is_pico_tou
            if np.any(m_pico):
                out["base_pico_pk_m"][m_i] = float(np.max(p_load[m_pico]))
                out["comb_pico_pk_m"][m_i] = float(np.max(p_imp[m_pico]))
            m_over = (m_arr == m_i) & over_mask
            if np.any(m_over):
                if cfg.enable_battery:
                    out["bess_shave_kw_m"][m_i] = float(np.max(p_dis[m_over]))
                if cfg.enable_generator:
                    out["gen_shave_kw_m"][m_i] = float(np.max(p_gen[m_over]))

    if cfg.enable_solar and cfg.enable_battery and np.sum(out["pv_chg_bess_m"]) > 1e-6:
        out["sol_via_bess_m"] = out["pv_chg_bess_m"] * (
            float(getattr(kpis, "solar_via_battery_kwh", 0.0)) / float(np.sum(out["pv_chg_bess_m"]))
        )
    else:
        out["sol_via_bess_m"] = np.zeros(12, dtype=float)
    return out


def _calculate_irr(cashflows: List[float], max_iter: int = 200, tol: float = 1e-5) -> Optional[float]:
    """
    Computes the Internal Rate of Return (IRR in %) for an investment cashflow stream.
    cashflows[0] is initial negative investment (-CAPEX).
    Returns None if cashflows never break even or do not cross zero.
    """
    if len(cashflows) < 2 or cashflows[0] >= 0.0 or sum(cashflows[1:]) <= 0.0:
        return None

    def npv_at_r(r: float) -> float:
        val = 0.0
        for t, cf in enumerate(cashflows):
            val += cf / ((1.0 + r) ** t)
        return val

    low, high = -0.90, 5.0
    f_low, f_high = npv_at_r(low), npv_at_r(high)
    if f_low * f_high > 0:
        return None

    for _ in range(max_iter):
        mid = (low + high) / 2.0
        f_mid = npv_at_r(mid)
        if abs(f_mid) < tol or (high - low) / 2.0 < tol:
            return round(mid * 100.0, 1)
        if f_low * f_mid < 0:
            high = mid
            f_high = f_mid
        else:
            low = mid
            f_low = f_mid

    return round(((low + high) / 2.0) * 100.0, 1)


__all__ = ["extract_tou_and_dispatch_monthly_arrays", "_calculate_irr"]
