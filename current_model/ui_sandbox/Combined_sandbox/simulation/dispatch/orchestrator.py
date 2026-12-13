"""
Main 35,040-step physical simulation orchestrator and KPI aggregation.
"""

from typing import Any, Dict, List, Optional
import numpy as np
import pandas as pd

try:
    from current_model.core.bess_engine import analyze_grid_violations
except ImportError:
    from core.bess_engine import analyze_grid_violations

from ...domain.constants import FULL_YEAR_MIN_DAYS
from ...domain.models import (
    CombinedSimulationResult,
    CombinedSystemConfig,
    CombinedTechnicalKPIs,
    InteractionRulesConfig,
)
from ...domain.presets.fuels import FUEL_SPECS
from ..solar.profile import get_unit_solar_generation_profile, slice_unit_solar_to_timestamps
from ..solar.sizing import derive_solar_sizing_and_formula
from .calibration import _execute_coupled_dispatch_arrays


def simulate_combined_system_dispatch(
    load_kw: np.ndarray,
    timestamps: pd.DatetimeIndex,
    system_cfg: CombinedSystemConfig,
    rules_cfg: InteractionRulesConfig,
    step_hours: float = 0.25,
    is_gap: Optional[np.ndarray] = None,
    provenance_mask: Optional[np.ndarray] = None,
    load_quality_summary: Optional[Dict[str, Any]] = None,
) -> CombinedSimulationResult:
    """
    Executes the 35,040-step (15-minute) physical interaction between Grid, Solar, Battery,
    and Generator governed by Rules 1, 2, and 3.
    """
    p_load = np.maximum(0.0, np.nan_to_num(np.asarray(load_kw, dtype=float), nan=0.0))
    n_steps = len(p_load)
    dt = float(step_hours)
    gap_mask = (
        np.asarray(is_gap, dtype=bool)
        if is_gap is not None and len(is_gap) == n_steps
        else np.zeros(n_steps, dtype=bool)
    )
    annual_consumption_kwh = float(np.sum(p_load) * dt)
    orig_peak_kw = float(np.max(p_load)) if n_steps > 0 else 0.0
    avg_load_kw = float(np.mean(p_load[~gap_mask])) if np.any(~gap_mask) else 0.0

    grid_limit_kw = (
        max(0.0, float(system_cfg.grid_limit_kw))
        if getattr(system_cfg, "enable_grid", True)
        else 0.0
    )

    # 0. Period coverage metrics (counted on actual non-gap intervals)
    if n_steps > 0 and isinstance(timestamps, pd.DatetimeIndex) and len(timestamps) == n_steps:
        valid_steps = int(np.sum(~gap_mask))
        eff_steps = valid_steps if valid_steps > 0 else n_steps
        recorded_days = round(min(365.0, max(dt / 24.0, (eff_steps * dt) / 24.0)), 2)
        valid_ts = timestamps[~gap_mask] if valid_steps > 0 else timestamps
        active_months = sorted({int(m) for m in valid_ts.month.unique()})
    else:
        valid_steps = int(np.sum(~gap_mask)) if n_steps > 0 else 0
        eff_steps = valid_steps if valid_steps > 0 else n_steps
        recorded_days = round(min(365.0, max(dt / 24.0, (eff_steps * dt) / 24.0)), 2) if n_steps > 0 else 365.0
        active_months = list(range(1, 13))
    is_full_year = bool(recorded_days >= FULL_YEAR_MIN_DAYS)
    mo_cnt = len(active_months)
    period_label = (
        "Full Year (365 days)"
        if is_full_year
        else f"{recorded_days:.0f} days ({mo_cnt} mo{'s' if mo_cnt != 1 else ''})"
    )

    # 1. Solar Profile & Derivation
    azim = 180.0 if system_cfg.latitude >= 0.0 else 0.0
    w_mode = str(getattr(system_cfg, "solar_weather_mode", "single_year") or "single_year")
    w_year = int(getattr(system_cfg, "solar_weather_year", 2025) or 2025)
    sol_tech = str(getattr(system_cfg, "solar_technology", "TOPCon") or "TOPCon")
    sol_temp_coeff = getattr(system_cfg, "solar_temp_coeff_pct_c", None)
    if system_cfg.enable_solar:
        unit_solar_kw, spec_yield, solar_src_label = get_unit_solar_generation_profile(
            latitude=system_cfg.latitude,
            longitude=system_cfg.longitude,
            tilt_deg=system_cfg.tilt_deg,
            azimuth_deg=azim,
            dc_ac_ratio=system_cfg.dc_ac_ratio,
            weather_mode=w_mode,
            selected_year=w_year,
            technology_preset=sol_tech,
            temp_coefficient_pct_c=sol_temp_coeff,
        )
        unit_solar_kw = slice_unit_solar_to_timestamps(unit_solar_kw, timestamps, n_steps)
        eff_spec_yield = max(1.0, float(np.sum(unit_solar_kw) * dt)) if (not is_full_year and n_steps > 0) else spec_yield
    else:
        eff_spec_yield = 1000.0
        solar_src_label = "Solar Disabled"

    solar_derivation = derive_solar_sizing_and_formula(
        annual_consumption_kwh=annual_consumption_kwh,
        specific_yield_kwh_per_kwp=eff_spec_yield,
        sizing_method=system_cfg.solar_sizing_method,
        direct_kwp=system_cfg.solar_kwp,
        target_share_pct=system_cfg.target_consumption_share_pct,
        panel_wp=system_cfg.panel_wp,
        dc_ac_ratio=system_cfg.dc_ac_ratio,
        enable_solar=system_cfg.enable_solar,
        inverter_ac_limit_kw=getattr(system_cfg, "inverter_ac_limit_kw", 0.0),
        inverter_efficiency_pct=getattr(system_cfg, "inverter_efficiency_pct", 98.0),
        data_source_label=solar_src_label,
        disable_inverter_limit=bool(getattr(system_cfg, "disable_solar_inverter_limit", False)),
        panel_count_direct=getattr(system_cfg, "solar_panel_count", None),
    )

    if system_cfg.enable_solar and solar_derivation.installed_kwp > 0.0:
        eff_scale = solar_derivation.inverter_efficiency_pct / 98.0
        unit_potential_kw, _, _ = get_unit_solar_generation_profile(
            latitude=system_cfg.latitude,
            longitude=system_cfg.longitude,
            tilt_deg=system_cfg.tilt_deg,
            azimuth_deg=azim,
            dc_ac_ratio=1.0,
            weather_mode=w_mode,
            selected_year=w_year,
            technology_preset=sol_tech,
            temp_coefficient_pct_c=sol_temp_coeff,
        )
        unit_potential_kw = slice_unit_solar_to_timestamps(unit_potential_kw, timestamps, n_steps)
        solar_potential_kw = unit_potential_kw * solar_derivation.installed_kwp * eff_scale
        if solar_derivation.inverter_ac_kw > 0.0:
            solar_gen_kw = np.minimum(solar_potential_kw, solar_derivation.inverter_ac_kw)
        else:
            solar_gen_kw = solar_potential_kw.copy()
    else:
        solar_gen_kw = np.zeros(n_steps, dtype=float)
        solar_potential_kw = np.zeros(n_steps, dtype=float)

    fuel_spec = FUEL_SPECS.get(system_cfg.fuel_type, FUEL_SPECS["Diesel"])
    fuel_unit = str(fuel_spec["unit"])
    enable_bess = bool(
        system_cfg.enable_battery
        and system_cfg.battery_capacity_kwh > 0.0
        and system_cfg.battery_power_kw > 0.0
    )
    bess_cap_kwh = max(0.0, float(system_cfg.battery_capacity_kwh)) if enable_bess else 0.0

    # Pre-allocate Solar Split Arrays & Run Dispatch Arrays Helper
    solar_direct_kw = np.minimum(p_load, solar_gen_kw)
    solar_surplus_kw = np.maximum(0.0, solar_gen_kw - solar_direct_kw)
    rem_load_after_solar_kw = np.maximum(0.0, p_load - solar_direct_kw)

    dispatch_out = _execute_coupled_dispatch_arrays(
        rem_load_after_solar_kw=rem_load_after_solar_kw,
        solar_surplus_kw=solar_surplus_kw,
        grid_limit_kw=grid_limit_kw,
        system_cfg=system_cfg,
        rules_cfg=rules_cfg,
        step_hours=dt,
        gap_mask=gap_mask,
    )
    solar_export_kw = dispatch_out["solar_export_kw"]
    bess_charge_solar_kw = dispatch_out["bess_charge_solar_kw"]
    bess_charge_grid_kw = dispatch_out["bess_charge_grid_kw"]
    bess_charge_gen_kw = dispatch_out["bess_charge_gen_kw"]
    bess_discharge_kw = dispatch_out["bess_discharge_kw"]
    bess_energy_kwh = dispatch_out["bess_energy_kwh"]
    bess_soc_pct = dispatch_out["bess_soc_pct"]
    bess_discharge_from_solar_kwh_acc = dispatch_out["bess_discharge_from_solar_kwh_acc"]
    gen_output_kw = dispatch_out["gen_output_kw"]
    gen_to_load_kw = dispatch_out["gen_to_load_kw"]
    gen_to_bess_kw = dispatch_out["gen_to_bess_kw"]
    gen_fuel_step = dispatch_out["gen_fuel_step"]
    gen_running_mask = dispatch_out["gen_running_mask"]
    grid_import_kw = dispatch_out["grid_import_kw"]
    unmet_overload_kw = dispatch_out["unmet_overload_kw"]

    # 6. Compute Technical KPIs
    diag_before = analyze_grid_violations(p_load, grid_limit_kw, step_hours=dt)
    diag_after = analyze_grid_violations(grid_import_kw, grid_limit_kw, step_hours=dt)

    new_grid_peak_kw = float(np.max(grid_import_kw)) if n_steps > 0 else 0.0
    peak_reduction_kw = max(0.0, orig_peak_kw - new_grid_peak_kw)
    rem_overload_kw = max(0.0, new_grid_peak_kw - grid_limit_kw)
    grid_limit_met = bool(new_grid_peak_kw <= grid_limit_kw + 0.05)

    baseline_overload_kwh = float(diag_before["total_exceedance_energy_kwh"])
    remaining_overload_kwh = float(diag_after["total_exceedance_energy_kwh"])
    overload_eliminated_pct = (
        ((baseline_overload_kwh - remaining_overload_kwh) / baseline_overload_kwh * 100.0)
        if baseline_overload_kwh > 0.01
        else 100.0
    )

    # Energy Totals (kWh)
    solar_total_gen_kwh = float(np.sum(solar_gen_kw) * dt)
    solar_direct_kwh = float(np.sum(solar_direct_kw) * dt)
    solar_export_kwh = float(np.sum(solar_export_kw) * dt)

    bess_chg_solar_kwh = float(np.sum(bess_charge_solar_kw) * dt)
    bess_chg_grid_kwh = float(np.sum(bess_charge_grid_kw) * dt)
    bess_chg_gen_kwh = float(np.sum(bess_charge_gen_kw) * dt)
    bess_dis_total_kwh = float(np.sum(bess_discharge_kw) * dt)
    bess_dis_from_solar_kwh = float(min(bess_dis_total_kwh, bess_discharge_from_solar_kwh_acc))
    bess_losses_kwh = max(
        0.0, (bess_chg_solar_kwh + bess_chg_grid_kwh + bess_chg_gen_kwh) - bess_dis_total_kwh
    )
    min_soc_e = float(np.clip(system_cfg.min_soc_pct, 0.0, 50.0))
    max_soc_e = float(np.clip(system_cfg.max_soc_pct, min_soc_e + 5.0, 100.0))
    bess_usable_kwh = bess_cap_kwh * ((max_soc_e - min_soc_e) / 100.0)
    bess_cycles = (bess_dis_total_kwh / bess_usable_kwh) if bess_usable_kwh > 0.0 else 0.0

    gen_total_gen_kwh = float(np.sum(gen_output_kw) * dt)
    gen_to_load_kwh = float(np.sum(gen_to_load_kw) * dt)
    gen_to_bess_kwh = float(np.sum(gen_to_bess_kw) * dt)
    gen_curtailed_kwh = max(0.0, gen_total_gen_kwh - gen_to_load_kwh - gen_to_bess_kwh)
    gen_runtime_hours = float(np.sum(gen_running_mask) * dt)
    gen_fuel_total = float(np.sum(gen_fuel_step))
    if n_steps > 0:
        gen_starts = int(
            np.sum((gen_running_mask[1:] == True) & (gen_running_mask[:-1] == False))
        ) + (1 if gen_running_mask[0] else 0)
    else:
        gen_starts = 0

    grid_import_total_kwh = float(np.sum(grid_import_kw) * dt)
    grid_supplied_to_load_kwh = max(0.0, grid_import_total_kwh - bess_chg_grid_kwh)

    # Supply Split Shares (% of Annual Consumption)
    denom = max(1.0, annual_consumption_kwh)
    solar_total_supplied_kwh = solar_direct_kwh + bess_dis_from_solar_kwh
    solar_direct_share_pct = (solar_direct_kwh / denom) * 100.0
    bess_dis_share_pct = (bess_dis_total_kwh / denom) * 100.0
    solar_supply_share_pct = min(100.0, (solar_total_supplied_kwh / denom) * 100.0)
    if (bess_chg_grid_kwh + bess_chg_gen_kwh) > 0:
        gen_via_bess_kwh = (bess_dis_total_kwh - bess_dis_from_solar_kwh) * (
            bess_chg_gen_kwh / max(0.01, bess_chg_grid_kwh + bess_chg_gen_kwh)
        )
        gen_supply_share_pct = min(100.0, ((gen_to_load_kwh + gen_via_bess_kwh) / denom) * 100.0)
    else:
        gen_supply_share_pct = min(100.0, (gen_to_load_kwh / denom) * 100.0)
    grid_supply_share_pct = max(0.0, 100.0 - solar_supply_share_pct - gen_supply_share_pct)

    kpis = CombinedTechnicalKPIs(
        annual_consumption_kwh=round(annual_consumption_kwh, 0),
        original_peak_kw=round(orig_peak_kw, 1),
        average_load_kw=round(avg_load_kw, 1),
        grid_limit_kw=round(grid_limit_kw, 1),
        baseline_overload_kw=round(float(diag_before["overload_peak_kw"]), 1),
        baseline_overload_hours=round(float(diag_before["total_violation_hours"]), 1),
        baseline_overload_kwh=round(baseline_overload_kwh, 1),
        new_grid_peak_kw=round(new_grid_peak_kw, 1),
        peak_reduction_kw=round(peak_reduction_kw, 1),
        grid_limit_met=grid_limit_met,
        remaining_overload_kw=round(rem_overload_kw, 1),
        remaining_overload_hours=round(float(diag_after["total_violation_hours"]), 1),
        remaining_overload_kwh=round(remaining_overload_kwh, 1),
        overload_eliminated_pct=round(overload_eliminated_pct, 1),
        grid_supplied_to_load_kwh=round(grid_supplied_to_load_kwh, 0),
        grid_import_total_kwh=round(grid_import_total_kwh, 0),
        solar_total_generation_kwh=round(solar_total_gen_kwh, 0),
        solar_direct_kwh=round(solar_direct_kwh, 0),
        solar_via_battery_kwh=round(bess_dis_from_solar_kwh, 0),
        solar_total_supplied_kwh=round(solar_total_supplied_kwh, 0),
        solar_export_kwh=round(solar_export_kwh, 0),
        battery_total_discharged_kwh=round(bess_dis_total_kwh, 0),
        battery_charged_from_solar_kwh=round(bess_chg_solar_kwh, 0),
        battery_charged_from_grid_kwh=round(bess_chg_grid_kwh, 0),
        battery_charged_from_gen_kwh=round(bess_chg_gen_kwh, 0),
        battery_losses_kwh=round(bess_losses_kwh, 0),
        battery_equivalent_cycles=round(bess_cycles, 1),
        generator_total_generation_kwh=round(gen_total_gen_kwh, 0),
        generator_to_load_kwh=round(gen_to_load_kwh, 0),
        generator_to_battery_kwh=round(gen_to_bess_kwh, 0),
        generator_curtailed_kwh=round(gen_curtailed_kwh, 0),
        grid_supply_share_pct=round(grid_supply_share_pct, 1),
        solar_supply_share_pct=round(solar_supply_share_pct, 1),
        solar_direct_share_pct=round(solar_direct_share_pct, 1),
        battery_discharge_share_pct=round(bess_dis_share_pct, 1),
        generator_supply_share_pct=round(gen_supply_share_pct, 1),
        generator_runtime_hours=round(gen_runtime_hours, 1),
        generator_starts_count=gen_starts,
        generator_fuel_total=round(gen_fuel_total, 1),
        generator_fuel_unit=fuel_unit,
        recorded_days=recorded_days,
        is_full_year=is_full_year,
        period_label=period_label,
    )

    from ..analysis.tables import (
        build_component_summary_table,
        build_monthly_balance_table,
    )

    summary_df = build_component_summary_table(
        system_cfg=system_cfg,
        solar_derivation=solar_derivation,
        kpis=kpis,
        solar_gen_kw=solar_gen_kw,
        bess_discharge_kw=bess_discharge_kw,
        gen_output_kw=gen_output_kw,
    )

    monthly_df = build_monthly_balance_table(
        timestamps=timestamps,
        load_kw=p_load,
        grid_limit_kw=grid_limit_kw,
        solar_gen_kw=solar_gen_kw,
        solar_direct_kw=solar_direct_kw,
        solar_export_kw=solar_export_kw,
        bess_discharge_kw=bess_discharge_kw,
        gen_output_kw=gen_output_kw,
        gen_running_mask=gen_running_mask,
        gen_fuel_step=gen_fuel_step,
        grid_import_kw=grid_import_kw,
        unmet_overload_kw=unmet_overload_kw,
        step_hours=dt,
    )

    return CombinedSimulationResult(
        system_config=system_cfg,
        rules_config=rules_cfg,
        solar_derivation=solar_derivation,
        kpis=kpis,
        timestamps=timestamps,
        load_kw=p_load,
        solar_gen_kw=solar_gen_kw,
        solar_direct_kw=solar_direct_kw,
        solar_surplus_kw=solar_surplus_kw,
        solar_export_kw=solar_export_kw,
        bess_charge_solar_kw=bess_charge_solar_kw,
        bess_charge_grid_kw=bess_charge_grid_kw,
        bess_charge_gen_kw=bess_charge_gen_kw,
        bess_discharge_kw=bess_discharge_kw,
        bess_soc_pct=bess_soc_pct,
        bess_energy_kwh=bess_energy_kwh,
        gen_output_kw=gen_output_kw,
        gen_to_load_kw=gen_to_load_kw,
        gen_to_bess_kw=gen_to_bess_kw,
        gen_fuel_step=gen_fuel_step,
        gen_running_mask=gen_running_mask,
        grid_import_kw=grid_import_kw,
        unmet_overload_kw=unmet_overload_kw,
        is_gap=gap_mask,
        solar_potential_kw=solar_potential_kw,
        recorded_days=recorded_days,
        is_full_year=is_full_year,
        active_months=active_months,
        provenance_mask=provenance_mask,
        load_quality_summary=load_quality_summary,
        summary_table_df=summary_df,
        monthly_balance_df=monthly_df,
    )


__all__ = ["simulate_combined_system_dispatch"]
