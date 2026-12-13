"""
Dual Battery Sizing (Standalone vs. Coupled) for Combined System Sandbox.
"""

from dataclasses import replace
import math
from typing import Optional
import numpy as np
import pandas as pd

from ...domain.models import (
    CombinedSystemConfig,
    DualBatterySizingResult,
    InteractionRulesConfig,
)
from ..events.grid_excess_events import compute_preliminary_single_phase_sizing
from ..solar.profile import get_unit_solar_generation_profile, slice_unit_solar_to_timestamps
from ..solar.sizing import derive_solar_sizing_and_formula
from .bottlenecks import build_bess_bottleneck_table_df
from .overload import _evaluate_bess_criteria_for_profile


def compute_dual_battery_sizing(
    load_kw: np.ndarray,
    system_cfg: CombinedSystemConfig,
    rules_cfg: InteractionRulesConfig,
    step_hours: float = 0.25,
    is_gap: Optional[np.ndarray] = None,
    include_generator_in_coupled: bool = False,
    timestamps: Optional[pd.DatetimeIndex] = None,
) -> DualBatterySizingResult:
    """
    Computes both Mode A (Standalone: Battery only) and Mode B (Coupled: With active Solar,
    Interaction Rules, and optionally active Generator) battery sizing along with the
    4-Criterion Bottleneck Diagnostic Table.

    By default (`include_generator_in_coupled=False`), Mode B evaluates what the Battery needs
    without Generator backup covering deficits, so adding a BESS or prioritizing Battery first
    remains transparent.
    """
    p_load = np.maximum(0.0, np.nan_to_num(np.asarray(load_kw, dtype=float), nan=0.0))
    n_steps = len(p_load)
    dt = float(step_hours)
    grid_limit = float(system_cfg.grid_limit_kw) if system_cfg.enable_grid else 0.0

    min_soc = float(np.clip(system_cfg.min_soc_pct, 0.0, 50.0))
    max_soc = float(np.clip(system_cfg.max_soc_pct, min_soc + 5.0, 100.0))
    rte = float(np.clip(system_cfg.round_trip_efficiency_pct, 50.0, 100.0))
    full_dod = max(0.05, (max_soc - min_soc) / 100.0)

    # 1. Mode A: Standalone (Battery only, full DoD window, grid headroom recharge allowed)
    (
        sa_peak_kw, sa_single_kwh, sa_cluster_kwh, sa_rech_kw, sa_rech_kwh,
        sa_driver, sa_usable_kwh, sa_cluster_duration_hrs, sa_req_rech_kwh,
    ) = _evaluate_bess_criteria_for_profile(
        p_load, grid_limit, min_soc, max_soc, rte, full_dod,
        extra_recharge_kw=None, allow_grid_recharge=True, step_hours=dt, is_gap=is_gap,
    )
    sa_100_kw = round(math.ceil(sa_peak_kw * 10.0) / 10.0, 1) if sa_peak_kw > 0.05 else 0.0
    sa_100_kwh = round(math.ceil(sa_cluster_kwh * 10.0 - 1e-9) / 10.0, 1) if sa_cluster_kwh > 0.0 else 0.0
    sa_prelim_kwh, sa_single_net_kwh = compute_preliminary_single_phase_sizing(
        p_load, grid_limit, rte, full_dod, dt, is_gap
    )

    # 2. Mode B: Coupled (With active Solar, active Generator, and Rules 1-3)
    if system_cfg.enable_solar and n_steps > 0:
        azim = 180.0 if system_cfg.latitude >= 0.0 else 0.0
        unit_solar_kw, spec_yield, _ = get_unit_solar_generation_profile(
            latitude=system_cfg.latitude, longitude=system_cfg.longitude,
            tilt_deg=system_cfg.tilt_deg, azimuth_deg=azim, dc_ac_ratio=system_cfg.dc_ac_ratio,
            weather_mode=str(getattr(system_cfg, "solar_weather_mode", "single_year") or "single_year"),
            selected_year=int(getattr(system_cfg, "solar_weather_year", 2025) or 2025),
            technology_preset=str(getattr(system_cfg, "solar_technology", "TOPCon") or "TOPCon"),
            temp_coefficient_pct_c=getattr(system_cfg, "solar_temp_coeff_pct_c", None),
        )
        unit_solar_kw = slice_unit_solar_to_timestamps(unit_solar_kw, timestamps, n_steps)
        eff_spec_yield = max(1.0, float(np.sum(unit_solar_kw) * dt)) if n_steps < 35040 else spec_yield
        ann_kwh = float(np.sum(p_load) * dt)
        deriv = derive_solar_sizing_and_formula(
            annual_consumption_kwh=ann_kwh, specific_yield_kwh_per_kwp=eff_spec_yield,
            sizing_method=system_cfg.solar_sizing_method, direct_kwp=system_cfg.solar_kwp,
            target_share_pct=system_cfg.target_consumption_share_pct, panel_wp=system_cfg.panel_wp,
            dc_ac_ratio=system_cfg.dc_ac_ratio, enable_solar=True,
            inverter_ac_limit_kw=system_cfg.inverter_ac_limit_kw,
            inverter_efficiency_pct=system_cfg.inverter_efficiency_pct,
            disable_inverter_limit=bool(getattr(system_cfg, "disable_solar_inverter_limit", False)),
            panel_count_direct=getattr(system_cfg, "solar_panel_count", None),
        )
        p_solar = unit_solar_kw * deriv.installed_kwp * (deriv.inverter_efficiency_pct / 98.0)
        if deriv.inverter_ac_kw > 0.0:
            p_solar = np.minimum(p_solar, deriv.inverter_ac_kw)
    else:
        p_solar = np.zeros(n_steps, dtype=float)

    p_direct = np.minimum(p_load, p_solar)
    p_after_solar = np.maximum(0.0, p_load - p_direct)
    p_surplus = np.maximum(0.0, p_solar - p_direct)

    # Account for active Generator only when explicitly requested (include_generator_in_coupled=True)
    gen_excess_chg = np.zeros(n_steps, dtype=float)
    use_gen_in_coupled = bool(
        include_generator_in_coupled
        and system_cfg.enable_generator
        and system_cfg.generator_rated_kw > 0.0
    )
    if use_gen_in_coupled:
        g_rated = float(system_cfg.generator_rated_kw)
        g_min = g_rated * (float(system_cfg.generator_min_load_pct) / 100.0)
        over_arr = np.maximum(0.0, p_after_solar - grid_limit)
        if rules_cfg.rule1_peak_priority == "generator_first":
            g_out = np.where(over_arr >= g_min, np.minimum(over_arr, g_rated), 0.0)
            p_for_bess = np.where(
                over_arr >= g_min,
                grid_limit + np.maximum(0.0, over_arr - g_out),
                p_after_solar,
            )
        else:
            g_assist = np.minimum(over_arr, g_rated)
            p_for_bess = np.where(
                over_arr > 0.0,
                grid_limit + np.maximum(0.0, over_arr - g_assist),
                p_after_solar,
            )
            if rules_cfg.rule3_charging_sources in ("solar_and_generator", "all_sources"):
                gen_excess_chg = np.where(
                    (over_arr > 0.0) & (g_assist < g_min),
                    g_min - g_assist,
                    0.0,
                )
    else:
        p_for_bess = p_after_solar

    if rules_cfg.rule2_battery_strategy == "self_consumption_reserve" and system_cfg.enable_solar:
        coupled_dod = max(0.05, (float(rules_cfg.peak_reserve_soc_pct) - min_soc) / 100.0)
    else:
        coupled_dod = full_dod

    allow_grid_rech_coupled = (
        rules_cfg.rule3_charging_sources in ("solar_and_grid", "all_sources")
        or not system_cfg.enable_solar
    )
    extra_rech_coupled = p_surplus + gen_excess_chg

    (
        cp_peak_kw, cp_single_kwh, cp_cluster_kwh, cp_rech_kw, cp_rech_kwh,
        cp_driver, cp_usable_kwh, cp_cluster_duration_hrs, cp_req_rech_kwh,
    ) = _evaluate_bess_criteria_for_profile(
        p_for_bess, grid_limit, min_soc, max_soc, rte, coupled_dod,
        extra_recharge_kw=extra_rech_coupled, allow_grid_recharge=allow_grid_rech_coupled,
        step_hours=dt, is_gap=is_gap,
    )
    cp_100_kw = round(math.ceil(cp_peak_kw * 10.0) / 10.0, 1) if cp_peak_kw > 0.05 else 0.0
    cp_100_kwh = round(math.ceil(cp_cluster_kwh * 10.0 - 1e-9) / 10.0, 1) if cp_cluster_kwh > 0.0 else 0.0
    cp_prelim_kwh, cp_single_net_kwh = compute_preliminary_single_phase_sizing(
        p_for_bess, grid_limit, rte, full_dod, dt, is_gap
    )

    if cp_100_kw > 0.05 and n_steps > 0:
        gap_b = (
            np.asarray(is_gap, dtype=bool)
            if is_gap is not None and len(is_gap) == n_steps
            else np.zeros(n_steps, dtype=bool)
        )
        from ..dispatch.calibration import _calibrate_coupled_bess_capacity_kwh
        calib_cfg = (
            system_cfg
            if use_gen_in_coupled
            else replace(system_cfg, enable_generator=False, generator_rated_kw=0.0)
        )
        cal_kwh, feasible = _calibrate_coupled_bess_capacity_kwh(
            p_load=p_load,
            p_solar=p_solar,
            grid_limit_kw=grid_limit,
            bess_p_max_kw=cp_100_kw,
            system_cfg=calib_cfg,
            rules_cfg=rules_cfg,
            hi_hint_kwh=max(100.0, sa_100_kwh * 2.0, cp_100_kwh * 1.25),
            step_hours=dt,
            gap_mask=gap_b,
        )
        if feasible and cal_kwh > 0.0:
            cp_100_kwh = round(math.ceil(cal_kwh * 10.0 - 1e-9) / 10.0, 1)
            cp_cluster_kwh = cp_100_kwh
            cp_single_kwh = round(min(cp_single_kwh, cp_100_kwh), 1)
            cp_usable_kwh = round(cp_100_kwh * full_dod, 1)
            if cp_driver == "Available Recharge Headroom":
                cp_driver = (
                    "Multi-Day Cluster Energy"
                    if cp_100_kwh > cp_single_kwh * 1.05
                    else "Single Peak Event Energy"
                )
        elif not feasible:
            cp_driver = "Available Recharge Headroom"

    # Build the 4-Criterion Bottleneck Diagnostic Table
    cfg_kw = float(system_cfg.battery_power_kw) if system_cfg.enable_battery else 0.0
    cfg_kwh = float(system_cfg.battery_capacity_kwh) if system_cfg.enable_battery else 0.0

    bottleneck_df = build_bess_bottleneck_table_df(
        sa_100_kw=sa_100_kw,
        cp_100_kw=cp_100_kw,
        sa_single_kwh=sa_single_kwh,
        cp_single_kwh=cp_single_kwh,
        sa_100_kwh=sa_100_kwh,
        cp_100_kwh=cp_100_kwh,
        sa_rech_kw=sa_rech_kw,
        sa_rech_kwh=sa_rech_kwh,
        cp_rech_kw=cp_rech_kw,
        cp_rech_kwh=cp_rech_kwh,
        cp_driver=cp_driver,
        cfg_kw=cfg_kw,
        cfg_kwh=cfg_kwh,
    )

    return DualBatterySizingResult(
        standalone_100_kw=sa_100_kw,
        standalone_100_kwh=sa_100_kwh,
        standalone_80_kw=sa_100_kw,
        standalone_80_kwh=round(sa_100_kwh * 0.80, 1),
        standalone_50_kw=sa_100_kw,
        standalone_50_kwh=round(sa_100_kwh * 0.50, 1),
        standalone_usable_kwh=sa_usable_kwh,
        standalone_cluster_duration_hrs=sa_cluster_duration_hrs,
        coupled_100_kw=cp_100_kw,
        coupled_100_kwh=cp_100_kwh,
        coupled_80_kw=cp_100_kw,
        coupled_80_kwh=round(cp_100_kwh * 0.80, 1),
        coupled_50_kw=cp_100_kw,
        coupled_50_kwh=round(cp_100_kwh * 0.50, 1),
        coupled_usable_kwh=cp_usable_kwh,
        coupled_cluster_duration_hrs=cp_cluster_duration_hrs,
        standalone_peak_discharge_kw=sa_peak_kw,
        coupled_peak_discharge_kw=cp_peak_kw,
        standalone_single_event_kwh=sa_single_kwh,
        coupled_single_event_kwh=cp_single_kwh,
        standalone_multiday_cluster_kwh=sa_cluster_kwh,
        coupled_multiday_cluster_kwh=cp_cluster_kwh,
        standalone_recharge_headroom_kw=sa_rech_kw,
        standalone_recharge_headroom_kwh=sa_rech_kwh,
        coupled_recharge_headroom_kw=cp_rech_kw,
        coupled_recharge_headroom_kwh=cp_rech_kwh,
        controlling_driver_standalone=sa_driver,
        controlling_driver_coupled=cp_driver,
        bottleneck_table_df=bottleneck_df,
        standalone_required_recharge_kwh=sa_req_rech_kwh,
        coupled_required_recharge_kwh=cp_req_rech_kwh,
        standalone_single_event_net_kwh=sa_single_net_kwh,
        coupled_single_event_net_kwh=cp_single_net_kwh,
        standalone_preliminary_kwh=sa_prelim_kwh,
        coupled_preliminary_kwh=cp_prelim_kwh,
    )


__all__ = ["compute_dual_battery_sizing"]
