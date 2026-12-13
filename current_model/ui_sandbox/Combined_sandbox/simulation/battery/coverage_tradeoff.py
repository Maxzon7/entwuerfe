"""
Smart Coverage vs. Capacity Battery Sizing Curve (`simulation/battery/coverage_tradeoff.py`).

Pure-Python (zero Streamlit imports) coverage-vs-capacity trade-off curve calculator
using the active 15-minute coupled dispatch kernel.

Crucial invariant: Inverter Discharge / Charge Power (`kW`) ALWAYS stays fixed at
100% of the peak overload power requirement (`fixed_power_kw`) across all target
coverage levels (50% .. 100%). Only storage energy capacity (`kWh`) varies along the
curve so every short peak spike remains fully shaved while extreme multi-day clusters
can be traded off transparently against battery CAPEX.
"""

from dataclasses import replace
from typing import Any, List, Optional
import numpy as np
import pandas as pd

from ...domain.formatting import fmt_num
from ...domain.models import CombinedSystemConfig, InteractionRulesConfig
from ..dispatch.calibration import _execute_coupled_dispatch_arrays
from .coverage_helpers import (
    COVERAGE_TRADEOFF_SUMMARY_COLUMNS,
    _SUPPORT_COVERAGE_GRID,
    BatteryCoverageCurveResult,
    BatteryCoveragePoint,
    _compute_solar_profile_for_coverage,
)


def compute_battery_coverage_curve(
    load_kw: np.ndarray,
    timestamps: Optional[pd.DatetimeIndex],
    system_cfg: Optional[CombinedSystemConfig],
    rules_cfg: Optional[InteractionRulesConfig],
    fixed_power_kw: float,
    full_100_gross_kwh: float,
    standalone_mode: bool = False,
    include_generator: bool = False,
    step_hours: float = 0.25,
    is_gap: Optional[np.ndarray] = None,
) -> BatteryCoverageCurveResult:
    """
    Computes the Smart Coverage vs. Capacity curve using the real 15-minute
    dispatch kernel while holding `battery_power_kw` fixed at `fixed_power_kw`
    (100% max peak inverter power) across every capacity level.
    """
    _ = timestamps  # accepted for symmetric engine signature consistency
    cfg = system_cfg or CombinedSystemConfig()
    rules = rules_cfg or InteractionRulesConfig()
    dt = float(step_hours)
    p_load = np.maximum(0.0, np.nan_to_num(np.asarray(load_kw, dtype=float), nan=0.0))
    n_steps = len(p_load)
    grid_limit = float(cfg.grid_limit_kw) if cfg.enable_grid else 0.0
    fixed_kw = round(float(max(0.0, fixed_power_kw)), 1)
    full_kwh = float(max(0.0, full_100_gross_kwh))

    if standalone_mode:
        p_solar = np.zeros(n_steps, dtype=float)
        base_cfg = replace(
            cfg,
            enable_solar=False,
            enable_generator=False,
            generator_rated_kw=0.0,
        )
        base_rules = InteractionRulesConfig(
            rule1_peak_priority="battery_first",
            rule2_battery_strategy="peak_shaving_only",
            rule3_charging_sources="grid_only",
        )
        mode_label = "Battery Alone"
    else:
        p_solar = _compute_solar_profile_for_coverage(p_load, cfg, dt)
        use_gen = bool(include_generator and cfg.enable_generator and cfg.generator_rated_kw > 0.0)
        base_cfg = cfg if use_gen else replace(cfg, enable_generator=False, generator_rated_kw=0.0)
        base_rules = rules
        mode_label = "With Solar + Generator" if use_gen else "With Solar (Without Generator)"

    solar_direct = np.minimum(p_load, p_solar)
    solar_surplus = np.maximum(0.0, p_solar - solar_direct)
    rem_load = np.maximum(0.0, p_load - solar_direct)

    gap_b = (
        np.asarray(is_gap, dtype=bool)
        if is_gap is not None and len(is_gap) == n_steps
        else np.zeros(n_steps, dtype=bool)
    )

    # Zero-battery baseline (gives denominator for covered share of annual overload energy)
    no_bess_cfg = replace(base_cfg, enable_battery=False, battery_capacity_kwh=0.0, battery_power_kw=0.0)
    out_base = _execute_coupled_dispatch_arrays(
        rem_load_after_solar_kw=rem_load,
        solar_surplus_kw=solar_surplus,
        grid_limit_kw=grid_limit,
        system_cfg=no_bess_cfg,
        rules_cfg=base_rules,
        step_hours=dt,
        gap_mask=gap_b,
    )
    unmet_base = np.maximum(0.0, np.asarray(out_base["unmet_overload_kw"], dtype=float))
    total_overload_kwh = float(np.sum(unmet_base) * dt)
    total_overload_hours = float(np.sum(unmet_base > 0.05) * dt)
    baseline_peak_kw = float(np.max(unmet_base)) if n_steps > 0 else 0.0

    empty_df = pd.DataFrame(columns=COVERAGE_TRADEOFF_SUMMARY_COLUMNS)
    if (
        n_steps == 0
        or not cfg.enable_grid
        or total_overload_kwh <= 0.05
        or fixed_kw <= 0.05
        or full_kwh <= 0.05
    ):
        return BatteryCoverageCurveResult(
            has_exceedance=False,
            mode_label=mode_label,
            fixed_power_kw=fixed_kw,
            full_100_gross_kwh=round(full_kwh, 1),
            total_overload_kwh=round(total_overload_kwh, 1),
            total_overload_hours=round(total_overload_hours, 1),
            sweet_spot_coverage_pct=90.0,
            points=[],
            summary_table_df=empty_df,
        )

    fractions = (0.002, 0.005, 0.01, 0.03, 0.06, 0.10, 0.16, 0.24, 0.35, 0.48, 0.62, 0.76, 0.88, 0.95, 1.00)
    raw_samples: List[Any] = [
        (0.0, 0.0, total_overload_kwh, total_overload_hours, baseline_peak_kw)
    ]

    for frac in fractions:
        cap_kwh = max(1.0, float(full_kwh * frac))
        probe_cfg = replace(
            base_cfg,
            enable_battery=True,
            battery_capacity_kwh=cap_kwh,
            battery_power_kw=fixed_kw,
        )
        out = _execute_coupled_dispatch_arrays(
            rem_load_after_solar_kw=rem_load,
            solar_surplus_kw=solar_surplus,
            grid_limit_kw=grid_limit,
            system_cfg=probe_cfg,
            rules_cfg=base_rules,
            step_hours=dt,
            gap_mask=gap_b,
        )
        unmet = np.maximum(0.0, np.asarray(out["unmet_overload_kw"], dtype=float))
        rem_kwh = float(np.sum(unmet) * dt)
        rem_hrs = float(np.sum(unmet > 0.05) * dt)
        rem_peak = float(np.max(unmet)) if n_steps > 0 else 0.0
        cov_pct = min(100.0, max(0.0, (1.0 - (rem_kwh / total_overload_kwh)) * 100.0))
        raw_samples.append((cov_pct, cap_kwh, rem_kwh, rem_hrs, rem_peak))

    # Sort & enforce strict monotonicity in coverage so np.interp is rock-solid
    raw_samples.sort(key=lambda r: (r[0], r[1]))
    dedup_cov: List[float] = []
    dedup_cap: List[float] = []
    dedup_rkwh: List[float] = []
    dedup_rhrs: List[float] = []
    dedup_rpk: List[float] = []

    for cov, cap, rkwh, rhrs, rpk in raw_samples:
        if dedup_cov and cov <= dedup_cov[-1] + 1e-4:
            if cov >= 99.5 and cap < dedup_cap[-1]:
                dedup_cap[-1] = cap
                dedup_rkwh[-1] = rkwh
                dedup_rhrs[-1] = rhrs
                dedup_rpk[-1] = rpk
            continue
        mon_cap = max(dedup_cap[-1], cap) if dedup_cap else cap
        dedup_cov.append(cov)
        dedup_cap.append(mon_cap)
        dedup_rkwh.append(rkwh)
        dedup_rhrs.append(rhrs)
        dedup_rpk.append(rpk)

    if dedup_cov[-1] < 100.0:
        if dedup_cov[-1] >= 99.5:
            dedup_cov[-1] = 100.0
            dedup_rkwh[-1] = 0.0
            dedup_rhrs[-1] = 0.0
            dedup_rpk[-1] = 0.0
        else:
            dedup_cov.append(100.0)
            dedup_cap.append(max(dedup_cap[-1], full_kwh))
            dedup_rkwh.append(0.0)
            dedup_rhrs.append(0.0)
            dedup_rpk.append(0.0)

    cov_arr = np.asarray(dedup_cov, dtype=float)
    cap_arr = np.asarray(dedup_cap, dtype=float)
    rkwh_arr = np.asarray(dedup_rkwh, dtype=float)
    rhrs_arr = np.asarray(dedup_rhrs, dtype=float)
    rpk_arr = np.asarray(dedup_rpk, dtype=float)

    points: List[BatteryCoveragePoint] = []
    for target_cov in _SUPPORT_COVERAGE_GRID:
        g_kwh = round(float(np.interp(target_cov, cov_arr, cap_arr)), 1)
        if target_cov >= 100.0:
            g_kwh = round(max(g_kwh, full_kwh), 1) if dedup_cap[-1] >= full_kwh - 1.0 else g_kwh
            r_kwh, r_hrs, r_pk = 0.0, 0.0, 0.0
        else:
            r_kwh = round(max(0.0, float(np.interp(target_cov, cov_arr, rkwh_arr))), 1)
            r_hrs = round(max(0.0, float(np.interp(target_cov, cov_arr, rhrs_arr))), 1)
            r_pk = round(max(0.0, float(np.interp(target_cov, cov_arr, rpk_arr))), 1)
        saved_pct = round(max(0.0, (1.0 - (g_kwh / max(1.0, full_kwh))) * 100.0), 1)
        c_rate = round(fixed_kw / max(1.0, g_kwh), 2) if g_kwh > 0.5 else 0.0
        points.append(
            BatteryCoveragePoint(
                coverage_pct=float(target_cov),
                gross_kwh=g_kwh,
                power_kw=fixed_kw,
                capacity_saved_pct=saved_pct,
                residual_overload_kwh=r_kwh,
                residual_overload_hours=r_hrs,
                residual_peak_kw=r_pk,
                c_rate=c_rate,
            )
        )

    # Sweet-spot elbow detection against full [0%, 100%] chord over practical range [50%, 95%]
    ref_full = max(1.0, points[-1].gross_kwh)
    best_sweet = 90.0
    best_score = -1e9
    for pt in points:
        if 50.0 <= pt.coverage_pct <= 95.0:
            score = (pt.coverage_pct / 100.0) - (pt.gross_kwh / ref_full)
            if score > best_score:
                best_score = score
                best_sweet = float(pt.coverage_pct)

    res = BatteryCoverageCurveResult(
        has_exceedance=True,
        mode_label=mode_label,
        fixed_power_kw=fixed_kw,
        full_100_gross_kwh=round(points[-1].gross_kwh, 1),
        total_overload_kwh=round(total_overload_kwh, 1),
        total_overload_hours=round(total_overload_hours, 1),
        sweet_spot_coverage_pct=best_sweet,
        points=points,
        summary_table_df=empty_df,
    )

    summary_rows = []
    for cov_lvl in (80.0, 85.0, 90.0, 95.0, 100.0):
        pt = res.interpolate(cov_lvl)
        summary_rows.append(
            {
                "Target Coverage (%)": f"{cov_lvl:.0f}%",
                "Gross Capacity (kWh)": fmt_num(pt.gross_kwh, 0),
                "Fixed Peak Power (kW)": fmt_num(pt.power_kw, 1),
                "Capacity Saved (%)": f"-{fmt_num(pt.capacity_saved_pct, 1)}%" if pt.capacity_saved_pct > 0 else "0.0%",
                "Remaining Overload (kWh)": fmt_num(pt.residual_overload_kwh, 0),
                "Remaining Hours (hrs/yr)": fmt_num(pt.residual_overload_hours, 1),
                "C-Rate": f"{pt.c_rate:.2f} C",
            }
        )
    res.summary_table_df = pd.DataFrame(summary_rows, columns=COVERAGE_TRADEOFF_SUMMARY_COLUMNS)
    return res


__all__ = ["compute_battery_coverage_curve"]
