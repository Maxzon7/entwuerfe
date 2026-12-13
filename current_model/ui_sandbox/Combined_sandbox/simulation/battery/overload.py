"""
Overload reference metrics, multi-day cluster deficit kernel, and 4-criterion BESS evaluation.
"""

import math
from typing import Optional, Tuple
import numpy as np

from ...domain.constants import _opt_njit


def determine_smart_modular_units(capacity_kwh: float) -> Tuple[int, float]:
    """
    Calculates physically realistic modular unit count and capacity per unit:
      - Small C&I (<= 500 kWh): 50 kWh rack modules (e.g. 100 kWh -> 2 x 50 kWh)
      - Medium C&I (500 - 2,500 kWh): 100 kWh / 250 kWh cabinets (e.g. 1,000 kWh -> 4 x 250 kWh)
      - Large C&I (2,500 - 10,000 kWh): 500 kWh container blocks (e.g. 5,000 kWh -> 10 x 500 kWh)
      - Utility scale (10,000 - 50,000 kWh): 1,000 kWh (1 MWh) container blocks
      - Mega scale (> 50,000 kWh): 2,500 kWh (2.5 MWh) container units
    Returns:
      (modular_unit_count, capacity_per_unit_kwh)
    """
    c = max(10.0, float(capacity_kwh))
    if c <= 500.0:
        target_unit = 50.0
    elif c <= 2500.0:
        target_unit = 250.0 if c >= 1000.0 else 100.0
    elif c <= 10000.0:
        target_unit = 500.0
    elif c <= 50000.0:
        target_unit = 1000.0
    else:
        target_unit = 2500.0

    units = max(1, int(round(c / target_unit)))
    unit_kwh = round(c / units, 1)
    return units, unit_kwh


def _longest_true_run_steps(mask: np.ndarray) -> int:
    """Vectorized O(N) helper returning the length in steps of the longest continuous True run."""
    if mask.size == 0 or not np.any(mask):
        return 0
    padded = np.empty(len(mask) + 2, dtype=bool)
    padded[0] = False
    padded[-1] = False
    padded[1:-1] = mask
    bounds = np.flatnonzero(padded[1:] != padded[:-1])
    return int(np.max(bounds[1::2] - bounds[0::2]))


def compute_overload_reference(
    load_kw: np.ndarray, grid_limit_kw: float, step_hours: float = 0.25
) -> Tuple[float, float]:
    """Returns (max overload kW, energy of the largest continuous overload event in kWh)."""
    p = np.maximum(0.0, np.nan_to_num(np.asarray(load_kw, dtype=float), nan=0.0))
    over = np.maximum(0.0, p - float(grid_limit_kw))
    if over.size == 0:
        return 0.0, 0.0
    max_kw = float(np.max(over))
    if max_kw <= 0.0:
        return 0.0, 0.0

    is_over = over > 0.0
    padded = np.empty(len(is_over) + 2, dtype=bool)
    padded[0] = False
    padded[-1] = False
    padded[1:-1] = is_over
    bounds = np.flatnonzero(padded[1:] != padded[:-1])
    starts = bounds[0::2]
    ends = bounds[1::2]

    csum = np.empty(len(over) + 1, dtype=float)
    csum[0] = 0.0
    np.cumsum(over, out=csum[1:])
    largest = float(np.max(csum[ends] - csum[starts]) * step_hours)
    return max_kw, largest


@_opt_njit
def _cluster_deficit_kernel(
    p: np.ndarray,
    avail_rech_kw_arr: np.ndarray,
    lim: float,
    eta_dis: float,
    eta_chg: float,
    chg_cap_kw: float,
    dt: float,
    is_gap: np.ndarray,
) -> Tuple[float, int]:
    """Fast JIT/compiled kernel for 35,040-step multi-day cluster deficit integration."""
    n = len(p)
    cum_def = 0.0
    max_cum_def = 0.0
    curr_cluster_steps = 0
    worst_cluster_steps = 0
    inv_eta_dis_dt = dt / eta_dis
    eta_chg_dt = eta_chg * dt

    for i in range(n):
        if is_gap[i]:
            continue
        nl = p[i]
        if nl > lim:
            cum_def += (nl - lim) * inv_eta_dis_dt
            curr_cluster_steps += 1
            if cum_def > max_cum_def:
                max_cum_def = cum_def
                worst_cluster_steps = curr_cluster_steps
        elif cum_def > 0.0:
            av = avail_rech_kw_arr[i]
            rech_kw = av if av < chg_cap_kw else chg_cap_kw
            cum_def -= rech_kw * eta_chg_dt
            if cum_def <= 1e-6:
                cum_def = 0.0
                curr_cluster_steps = 0
            else:
                curr_cluster_steps += 1

    return max_cum_def, worst_cluster_steps


def _evaluate_bess_criteria_for_profile(
    net_load_kw: np.ndarray,
    grid_limit_kw: float,
    min_soc_pct: float,
    max_soc_pct: float,
    round_trip_efficiency_pct: float,
    usable_dod_frac: float,
    extra_recharge_kw: Optional[np.ndarray] = None,
    allow_grid_recharge: bool = True,
    step_hours: float = 0.25,
    is_gap: Optional[np.ndarray] = None,
) -> Tuple[float, float, float, float, float, str, float, float, float]:
    """
    Evaluates the 4 physical BESS sizing criteria on a given net load profile:
      1. Peak Discharge Power (kW)
      2. Single Peak Event Gross Energy (kWh)
      3. Multi-Day Cluster Gross Energy (kWh)
      4. Available Recharge Headroom (max kW, annual kWh)
    Returns (peak_kw, single_gross_kwh, cluster_gross_kwh, max_rech_kw, total_rech_kwh,
             driver_label, usable_chem_kwh, cluster_duration_hrs, req_rech_kwh).
    """
    p = np.maximum(0.0, np.nan_to_num(np.asarray(net_load_kw, dtype=float), nan=0.0))
    n = len(p)
    dt = float(step_hours)
    lim = float(grid_limit_kw)
    gap_mask = np.asarray(is_gap, dtype=bool) if is_gap is not None and len(is_gap) == n else np.zeros(n, dtype=bool)

    rte = float(np.clip(round_trip_efficiency_pct, 50.0, 100.0)) / 100.0
    eta_dis = math.sqrt(rte)
    eta_chg = math.sqrt(rte)
    dod = max(0.05, float(usable_dod_frac))

    peak_kw, single_net_kwh = compute_overload_reference(p, lim, dt)
    single_gross_kwh = (single_net_kwh / (eta_dis * dod)) if single_net_kwh > 0.0 else 0.0

    extra_chg = (
        np.maximum(0.0, np.asarray(extra_recharge_kw, dtype=float))
        if extra_recharge_kw is not None and len(extra_recharge_kw) == n
        else np.zeros(n, dtype=float)
    )
    grid_headroom_arr = np.maximum(0.0, lim - p) if allow_grid_recharge else np.zeros(n, dtype=float)
    avail_rech_kw_arr = np.where(p <= lim, grid_headroom_arr + extra_chg, extra_chg)
    avail_rech_kw_arr[gap_mask] = 0.0

    max_rech_kw = float(np.max(avail_rech_kw_arr)) if n > 0 else 0.0
    total_rech_kwh = float(np.sum(avail_rech_kw_arr) * eta_chg * dt)
    total_req_chem_kwh = float(np.sum(np.maximum(0.0, p - lim) / eta_dis) * dt)

    chg_cap_kw = max(float(peak_kw), float(max_rech_kw), float(lim))
    if peak_kw > 0.0:
        max_cum_def, worst_cluster_steps = _cluster_deficit_kernel(
            p, avail_rech_kw_arr, lim, eta_dis, eta_chg, chg_cap_kw, dt, gap_mask
        )
    else:
        max_cum_def, worst_cluster_steps = 0.0, 0

    cluster_gross_kwh = (max_cum_def / dod) if max_cum_def > 0.0 else 0.0
    cluster_gross_kwh = max(cluster_gross_kwh, single_gross_kwh)
    usable_chem_kwh = round(cluster_gross_kwh * dod, 1)
    cluster_duration_hrs = round(worst_cluster_steps * dt, 1)

    if peak_kw <= 0.05:
        driver = "No Overload"
    elif total_rech_kwh < total_req_chem_kwh:
        driver = "Available Recharge Headroom"
    elif cluster_gross_kwh > single_gross_kwh * 1.05:
        driver = "Multi-Day Cluster Energy"
    else:
        driver = "Single Peak Event Energy"

    return (
        round(peak_kw, 1),
        round(single_gross_kwh, 1),
        round(cluster_gross_kwh, 1),
        round(max_rech_kw, 1),
        round(total_rech_kwh, 1),
        driver,
        usable_chem_kwh,
        cluster_duration_hrs,
        round(total_req_chem_kwh, 1),
    )


__all__ = [
    "determine_smart_modular_units",
    "_longest_true_run_steps",
    "compute_overload_reference",
    "_cluster_deficit_kernel",
    "_evaluate_bess_criteria_for_profile",
]
