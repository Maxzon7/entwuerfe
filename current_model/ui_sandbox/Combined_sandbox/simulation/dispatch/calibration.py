"""
Coupled dispatch array execution and binary-search BESS capacity calibration.
"""

from dataclasses import replace
import math
from typing import Any, Dict, Optional, Tuple
import numpy as np

from ...domain.models import CombinedSystemConfig, InteractionRulesConfig
from ...domain.presets.fuels import resolve_generator_fuel_curve
from .fast_kernel import _fast_combined_dispatch_kernel


def _execute_coupled_dispatch_arrays(
    rem_load_after_solar_kw: np.ndarray,
    solar_surplus_kw: np.ndarray,
    grid_limit_kw: float,
    system_cfg: CombinedSystemConfig,
    rules_cfg: InteractionRulesConfig,
    step_hours: float = 0.25,
    gap_mask: Optional[np.ndarray] = None,
) -> Dict[str, Any]:
    """
    Executes the stateful dispatch kernel for given residual load and solar surplus arrays
    and returns full physical time-series arrays (no Excel/KPI overhead).
    """
    n_steps = len(rem_load_after_solar_kw)
    dt = float(step_hours)
    gaps = (
        np.asarray(gap_mask, dtype=bool)
        if gap_mask is not None and len(gap_mask) == n_steps
        else np.zeros(n_steps, dtype=bool)
    )

    enable_bess = bool(
        system_cfg.enable_battery
        and system_cfg.battery_capacity_kwh > 0.0
        and system_cfg.battery_power_kw > 0.0
    )
    bess_cap_kwh = max(0.0, float(system_cfg.battery_capacity_kwh)) if enable_bess else 0.0
    bess_p_max_kw = max(0.0, float(system_cfg.battery_power_kw)) if enable_bess else 0.0

    min_soc_pct = float(np.clip(system_cfg.min_soc_pct, 0.0, 50.0))
    max_soc_pct = float(np.clip(system_cfg.max_soc_pct, min_soc_pct + 5.0, 100.0))
    e_min_kwh = bess_cap_kwh * (min_soc_pct / 100.0)
    e_max_kwh = bess_cap_kwh * (max_soc_pct / 100.0)

    rte = float(np.clip(system_cfg.round_trip_efficiency_pct, 50.0, 100.0)) / 100.0
    eta_chg = math.sqrt(rte)
    eta_dis = math.sqrt(rte)

    res_soc_pct = float(np.clip(rules_cfg.peak_reserve_soc_pct, min_soc_pct, max_soc_pct))
    effective_rule2_self_cons = (
        rules_cfg.rule2_battery_strategy == "self_consumption_reserve"
        and bool(system_cfg.enable_solar)
    )
    e_reserve_kwh = bess_cap_kwh * (res_soc_pct / 100.0) if effective_rule2_self_cons else e_max_kwh

    allow_grid_chg = (
        rules_cfg.rule3_charging_sources in ("solar_and_grid", "all_sources")
        or not bool(system_cfg.enable_solar)
    )
    allow_gen_chg = rules_cfg.rule3_charging_sources in ("solar_and_generator", "all_sources")
    target_grid_e_kwh = e_reserve_kwh if effective_rule2_self_cons else e_max_kwh

    enable_gen = bool(system_cfg.enable_generator and system_cfg.generator_rated_kw > 0.0)
    gen_rated_kw = max(0.0, float(system_cfg.generator_rated_kw)) if enable_gen else 0.0
    gen_min_kw = gen_rated_kw * (
        float(np.clip(system_cfg.generator_min_load_pct, 0.0, 100.0)) / 100.0
    )
    min_run_steps = max(
        1,
        int(round(max(0, int(system_cfg.gen_min_runtime_minutes)) / max(1.0, dt * 60.0))),
    )
    rule1_battery_first = rules_cfg.rule1_peak_priority == "battery_first"

    if not enable_bess and not enable_gen:
        zeros_f64 = np.zeros(n_steps, dtype=np.float64)
        zeros_bool = np.zeros(n_steps, dtype=bool)
        rem_load_arr = np.asarray(rem_load_after_solar_kw, dtype=np.float64)
        surplus_arr = np.asarray(solar_surplus_kw, dtype=np.float64)
        solar_export_kw = np.where(gaps, 0.0, surplus_arr)
        grid_import_kw = np.where(
            gaps,
            0.0,
            np.where(
                (rem_load_arr > grid_limit_kw) & (rem_load_arr <= grid_limit_kw + 1e-4),
                grid_limit_kw,
                rem_load_arr,
            ),
        )
        raw_unmet_kw = np.maximum(0.0, grid_import_kw - grid_limit_kw)
        unmet_overload_kw = np.where(gaps | (raw_unmet_kw <= 1e-4), 0.0, raw_unmet_kw)
        return {
            "solar_export_kw": solar_export_kw,
            "bess_charge_solar_kw": zeros_f64,
            "bess_charge_grid_kw": zeros_f64,
            "bess_charge_gen_kw": zeros_f64,
            "bess_discharge_kw": zeros_f64,
            "bess_energy_kwh": zeros_f64,
            "bess_soc_pct": zeros_f64,
            "bess_discharge_from_solar_kwh_acc": 0.0,
            "gen_output_kw": zeros_f64,
            "gen_to_load_kw": zeros_f64,
            "gen_to_bess_kw": zeros_f64,
            "gen_fuel_step": zeros_f64,
            "gen_running_mask": zeros_bool,
            "grid_import_kw": grid_import_kw,
            "unmet_overload_kw": unmet_overload_kw,
        }

    init_e_kwh = e_max_kwh if enable_bess else 0.0
    init_solar_e_kwh = 0.0

    (
        solar_export_kw,
        bess_charge_solar_kw,
        bess_charge_grid_kw,
        bess_charge_gen_kw,
        bess_discharge_kw,
        bess_energy_kwh,
        gen_output_kw,
        gen_to_load_kw,
        gen_to_bess_kw,
        bess_discharge_from_solar_kwh_acc,
    ) = _fast_combined_dispatch_kernel(
        rem_load_after_solar_kw=np.ascontiguousarray(rem_load_after_solar_kw, dtype=np.float64),
        solar_surplus_kw=np.ascontiguousarray(solar_surplus_kw, dtype=np.float64),
        grid_limit_kw=float(grid_limit_kw),
        enable_bess=enable_bess,
        bess_p_max_kw=bess_p_max_kw,
        e_min_kwh=e_min_kwh,
        e_max_kwh=e_max_kwh,
        e_reserve_kwh=e_reserve_kwh,
        eta_chg=eta_chg,
        eta_dis=eta_dis,
        enable_gen=enable_gen,
        gen_rated_kw=gen_rated_kw,
        gen_min_kw=gen_min_kw,
        min_run_steps=min_run_steps,
        rule1_battery_first=rule1_battery_first,
        effective_rule2_self_cons=effective_rule2_self_cons,
        allow_grid_chg=allow_grid_chg,
        allow_gen_chg=allow_gen_chg,
        target_grid_e_kwh=target_grid_e_kwh,
        init_e_kwh=init_e_kwh,
        init_solar_e_kwh=init_solar_e_kwh,
        dt=dt,
        is_gap=gaps,
    )

    if enable_bess and bess_cap_kwh > 0.0:
        bess_soc_pct = (bess_energy_kwh / bess_cap_kwh) * 100.0
    else:
        bess_soc_pct = np.zeros(n_steps, dtype=np.float64)

    gen_running_mask = gen_output_kw > 0.001
    slope, intercept = resolve_generator_fuel_curve(system_cfg)
    gen_fuel_step = np.where(
        gen_running_mask,
        (gen_output_kw * slope + gen_rated_kw * intercept) * dt,
        0.0,
    )

    net_load_served_by_grid = np.maximum(
        0.0, rem_load_after_solar_kw - bess_discharge_kw - gen_to_load_kw
    )
    raw_grid_import_kw = net_load_served_by_grid + bess_charge_grid_kw
    grid_import_kw = np.where(
        gaps,
        0.0,
        np.where(
            (raw_grid_import_kw > grid_limit_kw) & (raw_grid_import_kw <= grid_limit_kw + 1e-4),
            grid_limit_kw,
            raw_grid_import_kw,
        ),
    )
    raw_unmet_kw = np.maximum(0.0, grid_import_kw - grid_limit_kw)
    unmet_overload_kw = np.where(gaps | (raw_unmet_kw <= 1e-4), 0.0, raw_unmet_kw)

    return {
        "solar_export_kw": solar_export_kw,
        "bess_charge_solar_kw": bess_charge_solar_kw,
        "bess_charge_grid_kw": bess_charge_grid_kw,
        "bess_charge_gen_kw": bess_charge_gen_kw,
        "bess_discharge_kw": bess_discharge_kw,
        "bess_energy_kwh": bess_energy_kwh,
        "bess_soc_pct": bess_soc_pct,
        "bess_discharge_from_solar_kwh_acc": float(bess_discharge_from_solar_kwh_acc),
        "gen_output_kw": gen_output_kw,
        "gen_to_load_kw": gen_to_load_kw,
        "gen_to_bess_kw": gen_to_bess_kw,
        "gen_fuel_step": gen_fuel_step,
        "gen_running_mask": gen_running_mask,
        "grid_import_kw": grid_import_kw,
        "unmet_overload_kw": unmet_overload_kw,
    }


def _calibrate_coupled_bess_capacity_kwh(
    p_load: np.ndarray,
    p_solar: np.ndarray,
    grid_limit_kw: float,
    bess_p_max_kw: float,
    system_cfg: CombinedSystemConfig,
    rules_cfg: InteractionRulesConfig,
    hi_hint_kwh: float = 2000.0,
    step_hours: float = 0.25,
    gap_mask: Optional[np.ndarray] = None,
) -> Tuple[float, bool]:
    """
    Binary-searches the exact minimum battery nameplate capacity (kWh) required to reach
    zero grid overload under active Solar, Generator, and Rules 1-3 using the real
    35,040-step dispatch kernel.
    """
    n_steps = len(p_load)
    if n_steps == 0 or bess_p_max_kw <= 0.05:
        return 0.0, True

    solar_direct = np.minimum(p_load, p_solar)
    solar_surplus = np.maximum(0.0, p_solar - solar_direct)
    rem_load_after_solar = np.maximum(0.0, p_load - solar_direct)

    def _is_zero_overload(cap_kwh: float) -> bool:
        probe_cfg = replace(
            system_cfg,
            enable_battery=True,
            battery_capacity_kwh=float(cap_kwh),
            battery_power_kw=float(bess_p_max_kw),
        )
        out = _execute_coupled_dispatch_arrays(
            rem_load_after_solar_kw=rem_load_after_solar,
            solar_surplus_kw=solar_surplus,
            grid_limit_kw=grid_limit_kw,
            system_cfg=probe_cfg,
            rules_cfg=rules_cfg,
            step_hours=step_hours,
            gap_mask=gap_mask,
        )
        return float(np.max(out["unmet_overload_kw"])) <= 0.05

    lo = 0.1
    if _is_zero_overload(lo):
        return 0.1, True

    max_cap_bound = max(500_000.0, float(hi_hint_kwh) * 16.0)
    hi = max(10.0, float(hi_hint_kwh))
    while not _is_zero_overload(hi):
        if hi >= max_cap_bound:
            return float(hi_hint_kwh), False
        lo = hi
        hi *= 2.0

    best_kwh = hi
    for _ in range(24):
        if (hi - lo) < 0.25:
            break
        mid = 0.5 * (lo + hi)
        if _is_zero_overload(mid):
            best_kwh = mid
            hi = mid
        else:
            lo = mid

    return round(math.ceil(best_kwh * 10.0 - 1e-9) / 10.0, 1), True


__all__ = [
    "_execute_coupled_dispatch_arrays",
    "_calibrate_coupled_bess_capacity_kwh",
]
