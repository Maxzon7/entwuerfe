"""
Smart Coverage vs. Capacity Battery Sizing Engine (`engine/bess_coverage_tradeoff.py`).

Pure-Python (zero Streamlit imports) coverage-vs-capacity trade-off curve calculator
using the active 15-minute coupled dispatch kernel.

Crucial invariant: Inverter Discharge / Charge Power (`kW`) ALWAYS stays fixed at
100% of the peak overload power requirement (`fixed_power_kw`) across all target
coverage levels (50% .. 100%). Only storage energy capacity (`kWh`) varies along the
curve so every short peak spike remains fully shaved while extreme multi-day clusters
can be traded off transparently against battery CAPEX.
"""

from dataclasses import dataclass, replace
import math
from typing import Any, List, Optional, Tuple
import numpy as np
import pandas as pd

from .dispatch_simulation import _execute_coupled_dispatch_arrays
from .formatting import fmt_num
from .models_and_presets import CombinedSystemConfig, InteractionRulesConfig
from .solar_and_sizing import (
    _cluster_deficit_kernel,
    derive_solar_sizing_and_formula,
    get_unit_solar_generation_profile,
)


COVERAGE_TRADEOFF_SUMMARY_COLUMNS: List[str] = [
    "Target Coverage (%)",
    "Gross Capacity (kWh)",
    "Fixed Peak Power (kW)",
    "Capacity Saved (%)",
    "Remaining Overload (kWh)",
    "Remaining Hours (hrs/yr)",
    "C-Rate",
]

COVERAGE_CURVE_SCHEMA = "0pct_v2"

_SUPPORT_COVERAGE_GRID: Tuple[float, ...] = (
    0.0, 5.0, 10.0, 20.0, 30.0, 40.0, 50.0, 60.0, 70.0, 75.0, 80.0, 85.0, 90.0, 95.0, 98.0, 100.0
)


@dataclass
class BatteryCoveragePoint:
    """Single evaluated or interpolated operating point on the BESS coverage curve."""

    coverage_pct: float
    gross_kwh: float
    power_kw: float
    capacity_saved_pct: float
    residual_overload_kwh: float
    residual_overload_hours: float
    residual_peak_kw: float
    c_rate: float


@dataclass
class BatteryCoverageCurveResult:
    """Complete coverage-vs-capacity curve with fixed 100% peak inverter power."""

    has_exceedance: bool
    mode_label: str
    fixed_power_kw: float
    full_100_gross_kwh: float
    total_overload_kwh: float
    total_overload_hours: float
    sweet_spot_coverage_pct: float
    points: List[BatteryCoveragePoint]
    summary_table_df: pd.DataFrame

    def interpolate(self, target_coverage_pct: float) -> BatteryCoveragePoint:
        """
        Interpolates capacity and residual overload metrics for `target_coverage_pct`
        in `[0.0, 100.0]` while keeping `power_kw` strictly fixed at `fixed_power_kw`.
        """
        fixed_kw = round(float(self.fixed_power_kw), 1)
        if not self.has_exceedance or not self.points or self.full_100_gross_kwh <= 0.05:
            return BatteryCoveragePoint(
                coverage_pct=round(float(target_coverage_pct), 1),
                gross_kwh=0.0,
                power_kw=fixed_kw,
                capacity_saved_pct=0.0,
                residual_overload_kwh=0.0,
                residual_overload_hours=0.0,
                residual_peak_kw=0.0,
                c_rate=0.0,
            )

        cov = float(np.clip(float(target_coverage_pct), 0.0, 100.0))
        xs = np.array([p.coverage_pct for p in self.points], dtype=float)
        cap_y = np.array([p.gross_kwh for p in self.points], dtype=float)
        rem_kwh_y = np.array([p.residual_overload_kwh for p in self.points], dtype=float)
        rem_hrs_y = np.array([p.residual_overload_hours for p in self.points], dtype=float)
        rem_pk_y = np.array([p.residual_peak_kw for p in self.points], dtype=float)

        gross_kwh = round(float(np.interp(cov, xs, cap_y)), 1)
        rem_kwh = round(max(0.0, float(np.interp(cov, xs, rem_kwh_y))), 1)
        rem_hrs = round(max(0.0, float(np.interp(cov, xs, rem_hrs_y))), 1)
        rem_peak = round(max(0.0, float(np.interp(cov, xs, rem_pk_y))), 1)
        saved_pct = round(
            max(0.0, (1.0 - (gross_kwh / max(1.0, float(self.full_100_gross_kwh)))) * 100.0),
            1,
        )
        c_rate = round(fixed_kw / max(1.0, gross_kwh), 2) if gross_kwh > 0.5 else 0.0

        return BatteryCoveragePoint(
            coverage_pct=round(cov, 1),
            gross_kwh=gross_kwh,
            power_kw=fixed_kw,
            capacity_saved_pct=saved_pct,
            residual_overload_kwh=rem_kwh,
            residual_overload_hours=rem_hrs,
            residual_peak_kw=rem_peak,
            c_rate=c_rate,
        )


def _compute_solar_profile_for_coverage(
    p_load: np.ndarray,
    system_cfg: CombinedSystemConfig,
    step_hours: float,
) -> np.ndarray:
    """Computes the coupled PV profile matching `compute_dual_battery_sizing`."""
    n_steps = len(p_load)
    if not system_cfg.enable_solar or n_steps == 0:
        return np.zeros(n_steps, dtype=float)

    azim = 180.0 if system_cfg.latitude >= 0.0 else 0.0
    unit_solar_kw, spec_yield, _ = get_unit_solar_generation_profile(
        latitude=system_cfg.latitude,
        longitude=system_cfg.longitude,
        tilt_deg=system_cfg.tilt_deg,
        azimuth_deg=azim,
        dc_ac_ratio=system_cfg.dc_ac_ratio,
        weather_mode=str(getattr(system_cfg, "solar_weather_mode", "single_year") or "single_year"),
        selected_year=int(getattr(system_cfg, "solar_weather_year", 2025) or 2025),
        technology_preset=str(getattr(system_cfg, "solar_technology", "TOPCon") or "TOPCon"),
        temp_coefficient_pct_c=getattr(system_cfg, "solar_temp_coeff_pct_c", None),
    )
    if len(unit_solar_kw) != n_steps:
        reps = int(math.ceil(n_steps / max(1, len(unit_solar_kw))))
        unit_solar_kw = np.tile(unit_solar_kw, reps)[:n_steps]

    ann_kwh = float(np.sum(p_load) * step_hours)
    deriv = derive_solar_sizing_and_formula(
        annual_consumption_kwh=ann_kwh,
        specific_yield_kwh_per_kwp=spec_yield,
        sizing_method=system_cfg.solar_sizing_method,
        direct_kwp=system_cfg.solar_kwp,
        target_share_pct=system_cfg.target_consumption_share_pct,
        panel_wp=system_cfg.panel_wp,
        dc_ac_ratio=system_cfg.dc_ac_ratio,
        enable_solar=True,
        inverter_ac_limit_kw=system_cfg.inverter_ac_limit_kw,
        inverter_efficiency_pct=system_cfg.inverter_efficiency_pct,
        disable_inverter_limit=bool(getattr(system_cfg, "disable_solar_inverter_limit", False)),
        panel_count_direct=getattr(system_cfg, "solar_panel_count", None),
    )
    p_solar = unit_solar_kw * deriv.installed_kwp * (deriv.inverter_efficiency_pct / 98.0)
    if deriv.inverter_ac_kw > 0.0:
        p_solar = np.minimum(p_solar, deriv.inverter_ac_kw)
    return p_solar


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


def evaluate_bess_recharge_power_check(
    net_load_kw: np.ndarray,
    grid_limit_kw: float,
    configured_kwh: float,
    configured_charge_kw: float,
    required_ideal_gross_kwh: float,
    min_soc_pct: float,
    max_soc_pct: float,
    round_trip_efficiency_pct: float,
    extra_recharge_kw: Optional[np.ndarray] = None,
    allow_grid_recharge: bool = True,
    step_hours: float = 0.25,
    is_gap: Optional[np.ndarray] = None,
) -> Tuple[bool, float]:
    """
    Evaluates Criterion 4 (Recharge Inverter Power) against multi-peak cluster recovery
    using the exact same logic as BESS_sandbox `evaluate_comprehensive_bottlenecks`.
    Returns `(passed, required_charge_kw)`.
    """
    p = np.maximum(0.0, np.nan_to_num(np.asarray(net_load_kw, dtype=float), nan=0.0))
    n = len(p)
    if n == 0:
        return True, round(max(0.0, float(configured_charge_kw)), 1)

    dt = float(step_hours)
    lim = float(grid_limit_kw)
    gap_mask = (
        np.asarray(is_gap, dtype=bool)
        if is_gap is not None and len(is_gap) == n
        else np.zeros(n, dtype=bool)
    )
    min_soc = float(np.clip(min_soc_pct, 0.0, 50.0))
    max_soc = float(np.clip(max_soc_pct, min_soc + 5.0, 100.0))
    dod = max(0.05, (max_soc - min_soc) / 100.0)
    rte = float(np.clip(round_trip_efficiency_pct, 50.0, 100.0)) / 100.0
    eta_dis = math.sqrt(rte)
    eta_chg = math.sqrt(rte)

    extra_chg = (
        np.maximum(0.0, np.asarray(extra_recharge_kw, dtype=float))
        if extra_recharge_kw is not None and len(extra_recharge_kw) == n
        else np.zeros(n, dtype=float)
    )
    grid_headroom = np.maximum(0.0, lim - p) if allow_grid_recharge else np.zeros(n, dtype=float)
    avail_rech_kw_arr = np.where(p <= lim, grid_headroom + extra_chg, extra_chg)
    avail_rech_kw_arr[gap_mask] = 0.0

    p_chg = max(0.0, float(configured_charge_kw))
    e_cfg, _ = _cluster_deficit_kernel(
        p, avail_rech_kw_arr, lim, eta_dis, eta_chg, p_chg, dt, gap_mask
    )
    gross_cfg = e_cfg / dod
    target_gross = max(float(configured_kwh), float(required_ideal_gross_kwh))
    passed = gross_cfg <= target_gross + 0.5
    if passed:
        return True, round(p_chg, 1)

    lo = p_chg
    hi = max(lo, float(np.max(avail_rech_kw_arr)) if n > 0 else lo)
    for _ in range(14):
        mid = 0.5 * (lo + hi)
        e_mid, _ = _cluster_deficit_kernel(
            p, avail_rech_kw_arr, lim, eta_dis, eta_chg, mid, dt, gap_mask
        )
        if (e_mid / dod) <= target_gross + 0.5:
            hi = mid
        else:
            lo = mid
    return False, round(float(hi), 1)
