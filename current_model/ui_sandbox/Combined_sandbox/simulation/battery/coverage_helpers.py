"""
BESS coverage tradeoff dataclasses, coupled solar helper, and recharge power check.
"""

from dataclasses import dataclass
import math
from typing import List, Optional, Tuple
import numpy as np
import pandas as pd

from ...domain.models import CombinedSystemConfig
from ..solar.profile import get_unit_solar_generation_profile
from ..solar.sizing import derive_solar_sizing_and_formula
from .overload import _cluster_deficit_kernel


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


__all__ = [
    "COVERAGE_TRADEOFF_SUMMARY_COLUMNS",
    "COVERAGE_CURVE_SCHEMA",
    "_SUPPORT_COVERAGE_GRID",
    "BatteryCoveragePoint",
    "BatteryCoverageCurveResult",
    "_compute_solar_profile_for_coverage",
    "evaluate_bess_recharge_power_check",
]
