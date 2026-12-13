"""
Dual Generator Sizing and Quick Proportional Sizing for Combined System Sandbox.
"""

from dataclasses import replace
import math
from typing import Optional
import numpy as np
import pandas as pd

from ...domain.models import (
    CombinedSystemConfig,
    DualGeneratorSizingResult,
    InteractionRulesConfig,
    QuickSizingResult,
)
from ...domain.presets.fuels import resolve_generator_fuel_curve
from ..battery.overload import (
    _cluster_deficit_kernel,
    _longest_true_run_steps,
    compute_overload_reference,
)
from ..solar.profile import get_unit_solar_generation_profile


def compute_dual_generator_sizing(
    load_kw: np.ndarray,
    timestamps: Optional[pd.DatetimeIndex] = None,
    system_cfg: Optional[CombinedSystemConfig] = None,
    rules_cfg: Optional[InteractionRulesConfig] = None,
    step_hours: float = 0.25,
    is_gap: Optional[np.ndarray] = None,
) -> DualGeneratorSizingResult:
    """
    Computes Dual Sizing for the Generator:
      - Mode A (Standalone: Generator only): Sized to full unmitigated peak overload above Grid Limit.
      - Mode B (Coupled: With active Solar / Battery & Interaction Rules): Sized to the residual peak
        that remains after Solar and Battery dispatch.
    """
    p_load = np.maximum(0.0, np.nan_to_num(np.asarray(load_kw, dtype=float), nan=0.0))
    if timestamps is None:
        freq_str = f"{max(1, int(round(float(step_hours) * 60.0)))}min"
        timestamps = pd.date_range("2025-01-01 00:00:00", periods=len(p_load), freq=freq_str)
    if system_cfg is None:
        system_cfg = CombinedSystemConfig()
    if rules_cfg is None:
        rules_cfg = InteractionRulesConfig()
    grid_limit = float(system_cfg.grid_limit_kw) if system_cfg.enable_grid else 0.0
    raw_over_kw, _ = compute_overload_reference(p_load, grid_limit, step_hours)
    sa_100 = round(math.ceil(raw_over_kw * 10.0) / 10.0, 1) if raw_over_kw > 0.05 else 0.0

    # Diagnostic metrics for Standalone Generator
    over_sa = np.maximum(0.0, p_load - grid_limit)
    sa_kwh = float(np.sum(over_sa) * step_hours)
    sa_mwh = round(sa_kwh / 1000.0, 1)
    sa_is_over = over_sa > 0.05
    sa_runtime_hrs = round(float(np.sum(sa_is_over) * step_hours), 1)

    sa_max_steps = _longest_true_run_steps(sa_is_over)
    sa_longest_hrs = round(float(sa_max_steps * step_hours), 1)

    slope, intercept = resolve_generator_fuel_curve(system_cfg)
    sa_event_fuel = (slope * raw_over_kw + intercept * sa_100) * sa_longest_hrs
    sa_avg_kw = (sa_kwh / max(0.1, sa_runtime_hrs)) if sa_runtime_hrs > 0 else (sa_100 * 0.5)
    sa_reserve_48h = (slope * sa_avg_kw + intercept * sa_100) * 48.0
    sa_tank = round(max(100.0, sa_event_fuel + sa_reserve_48h), 0) if sa_100 > 0 else 0.0

    # Simulate with Generator disabled to measure exact residual peak left after active Solar & Battery
    cfg_no_gen = replace(system_cfg, enable_generator=False, generator_rated_kw=0.0)
    from ..dispatch.orchestrator import simulate_combined_system_dispatch
    res_no_gen = simulate_combined_system_dispatch(
        load_kw=p_load, timestamps=timestamps, system_cfg=cfg_no_gen,
        rules_cfg=rules_cfg, step_hours=step_hours, is_gap=is_gap,
    )
    rem_over_kw = float(res_no_gen.kpis.remaining_overload_kw)
    cp_100 = round(math.ceil(rem_over_kw * 10.0) / 10.0, 1) if rem_over_kw > 0.05 else 0.0

    # Diagnostic metrics for Coupled Generator
    over_cp = np.maximum(0.0, res_no_gen.unmet_overload_kw)
    cp_kwh = float(np.sum(over_cp) * step_hours)
    cp_mwh = round(cp_kwh / 1000.0, 1)
    cp_is_over = over_cp > 0.05
    cp_runtime_hrs = round(float(np.sum(cp_is_over) * step_hours), 1)

    cp_max_steps = _longest_true_run_steps(cp_is_over)
    cp_longest_hrs = round(float(cp_max_steps * step_hours), 1)

    cp_event_fuel = (slope * rem_over_kw + intercept * cp_100) * cp_longest_hrs
    cp_avg_kw = (cp_kwh / max(0.1, cp_runtime_hrs)) if cp_runtime_hrs > 0 else (cp_100 * 0.5)
    cp_reserve_48h = (slope * cp_avg_kw + intercept * cp_100) * 48.0
    cp_tank = round(max(100.0, cp_event_fuel + cp_reserve_48h), 0) if cp_100 > 0 else 0.0

    return DualGeneratorSizingResult(
        standalone_100_kw=sa_100,
        standalone_80_kw=round(sa_100 * 0.80, 1),
        standalone_50_kw=round(sa_100 * 0.50, 1),
        coupled_100_kw=cp_100,
        coupled_80_kw=round(cp_100 * 0.80, 1),
        coupled_50_kw=round(cp_100 * 0.50, 1),
        standalone_energy_mwh=sa_mwh,
        standalone_runtime_hours=sa_runtime_hrs,
        standalone_longest_run_hours=sa_longest_hrs,
        standalone_fuel_tank_liters=sa_tank,
        coupled_energy_mwh=cp_mwh,
        coupled_runtime_hours=cp_runtime_hrs,
        coupled_longest_run_hours=cp_longest_hrs,
        coupled_fuel_tank_liters=cp_tank,
    )


def derive_quick_sizing(
    load_kw: np.ndarray,
    grid_limit_kw: float,
    solar_share_pct: float,
    battery_share_pct: float,
    specific_yield_kwh_per_kwp: float,
    min_soc_pct: float = 10.0,
    max_soc_pct: float = 90.0,
    round_trip_efficiency_pct: float = 88.0,
    step_hours: float = 0.25,
    solar_profile_kw: Optional[np.ndarray] = None,
    rules_cfg: Optional[InteractionRulesConfig] = None,
    is_gap: Optional[np.ndarray] = None,
) -> QuickSizingResult:
    """
    Derives source sizes from percentage shares with accurate 100% Zero-Overload sizing:
      - Solar: % of annual Consumption (overall energy source).
      - Battery: Exact 35,040-step cumulative deficit integration taking direct solar
        self-consumption, multi-day peak clustering, and recharge from solar surplus and
        grid headroom (governed by Rules 2 and 3) into account.
      - Generator: Sized to cover the maximum remaining overload peak above the Grid limit.
    """
    p = np.maximum(0.0, np.nan_to_num(np.asarray(load_kw, dtype=float), nan=0.0))
    n_steps = len(p)
    dt = float(step_hours)
    gap_mask = np.asarray(is_gap, dtype=bool) if is_gap is not None and len(is_gap) == n_steps else np.zeros(n_steps, dtype=bool)
    annual_kwh = float(np.sum(p) * dt)
    bat_share = float(np.clip(battery_share_pct, 0.0, 100.0))
    gen_share = 100.0 - bat_share
    sol_share = float(np.clip(solar_share_pct, 0.0, 250.0))
    eff_grid_limit = float(grid_limit_kw)

    spec = max(1.0, float(specific_yield_kwh_per_kwp))
    solar_kwp = round(annual_kwh * sol_share / 100.0 / spec, 1)

    # 1. Solar Profile & Net Load (subtract direct solar self-consumption)
    if solar_profile_kw is not None:
        p_solar = np.maximum(0.0, np.nan_to_num(np.asarray(solar_profile_kw, dtype=float), nan=0.0))
        if len(p_solar) != n_steps and n_steps > 0:
            reps = int(math.ceil(n_steps / max(1, len(p_solar))))
            p_solar = np.tile(p_solar, reps)[:n_steps]
    elif solar_kwp > 0.0 and n_steps > 0:
        unit_profile, _, _ = get_unit_solar_generation_profile(
            latitude=52.3676, longitude=4.9041, tilt_deg=30.0, azimuth_deg=180.0, dc_ac_ratio=1.18,
        )
        if len(unit_profile) != n_steps:
            reps = int(math.ceil(n_steps / max(1, len(unit_profile))))
            unit_profile = np.tile(unit_profile, reps)[:n_steps]
        p_solar = unit_profile * solar_kwp
    else:
        p_solar = np.zeros(n_steps, dtype=float)

    p_direct = np.minimum(p, p_solar)
    p_net = np.maximum(0.0, p - p_direct)
    p_surplus = np.maximum(0.0, p_solar - p_direct)

    # 2. Overload above Grid Limit
    overload_arr = np.maximum(0.0, p_net - eff_grid_limit)
    rem_peak_overload = float(np.max(overload_arr)) if n_steps > 0 else 0.0
    _, event_kwh = compute_overload_reference(p_net, eff_grid_limit, dt)

    # 3. DoD Envelope & Efficiency
    min_soc = float(np.clip(min_soc_pct, 0.0, 50.0))
    max_soc = float(np.clip(max_soc_pct, min_soc + 5.0, 100.0))
    rte = float(np.clip(round_trip_efficiency_pct, 50.0, 100.0)) / 100.0
    eta_dis = math.sqrt(rte)
    eta_chg = math.sqrt(rte)

    rule2 = getattr(rules_cfg, "rule2_battery_strategy", "self_consumption_reserve") if rules_cfg else "self_consumption_reserve"
    peak_reserve = float(getattr(rules_cfg, "peak_reserve_soc_pct", 30.0)) if rules_cfg else 30.0
    rule3 = getattr(rules_cfg, "rule3_charging_sources", "solar_and_grid") if rules_cfg else "solar_and_grid"

    if rule2 == "self_consumption_reserve" and sol_share > 0.0:
        usable_dod = max(0.05, (peak_reserve - min_soc) / 100.0)
    else:
        usable_dod = max(0.05, (max_soc - min_soc) / 100.0)

    allow_grid_rech = (rule3 in ("solar_and_grid", "all_sources")) or (sol_share <= 0.0)

    # 4. 35,040-Step Cumulative Deficit Integration (via compiled kernel)
    avail_rech_qs = (p_surplus + np.maximum(0.0, eff_grid_limit - p_net)) if allow_grid_rech else p_surplus
    avail_rech_qs[gap_mask] = 0.0
    if rem_peak_overload > 0.0:
        max_cum_deficit, _ = _cluster_deficit_kernel(
            p_net, avail_rech_qs, eff_grid_limit, eta_dis, eta_chg,
            float(np.max(avail_rech_qs)) if n_steps > 0 else eff_grid_limit, dt, gap_mask,
        )
    else:
        max_cum_deficit = 0.0

    # 5. 100% Sizing Anchors
    if rem_peak_overload > 0.05:
        bess_kw_100 = round(math.ceil(rem_peak_overload * 10.0) / 10.0, 1)
        bess_kwh_100 = round(max_cum_deficit / usable_dod, 1) if max_cum_deficit > 0 else 0.0
        gen_kw_100 = round(math.ceil(rem_peak_overload * 10.0) / 10.0, 1)
    else:
        bess_kw_100 = 0.0
        bess_kwh_100 = 0.0
        gen_kw_100 = 0.0

    # 6. Proportional Share Sizing
    bat_kw = round(bess_kw_100 * (bat_share / 100.0), 1)
    bat_kwh = round(bess_kwh_100 * (bat_share / 100.0), 1)
    gen_kw = round(bess_kw_100 - bat_kw, 1) if (0.0 < bat_share < 100.0) else round(gen_kw_100 * (gen_share / 100.0), 1)

    return QuickSizingResult(
        solar_share_pct=sol_share, battery_share_pct=bat_share, generator_share_pct=gen_share,
        max_overload_kw=rem_peak_overload, largest_overload_event_kwh=event_kwh,
        solar_kwp=solar_kwp, battery_power_kw=bat_kw, battery_capacity_kwh=bat_kwh,
        generator_rated_kw=gen_kw,
    )


__all__ = ["compute_dual_generator_sizing", "derive_quick_sizing"]
