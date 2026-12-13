"""
Coordinated 4-source system mix recommendations across Grid, Solar, Battery, and Generator.
"""

from dataclasses import replace
import math
from typing import Optional
import numpy as np

from ...domain.constants import MIX_STRATEGY_OPTIONS
from ...domain.models import (
    CombinedSystemConfig,
    CoordinatedMixRecommendation,
    InteractionRulesConfig,
)
from ..dispatch.calibration import (
    _calibrate_coupled_bess_capacity_kwh,
    _execute_coupled_dispatch_arrays,
)
from ..solar.profile import get_unit_solar_generation_profile
from ..solar.sizing import derive_solar_sizing_and_formula


def compute_coordinated_mix_sizing(
    load_kw: np.ndarray,
    system_cfg: CombinedSystemConfig,
    rules_cfg: InteractionRulesConfig,
    strategy_key: str,
    target_grid_limit_kw: float,
    solar_share_pct: float = 60.0,
    solar_enabled: bool = True,
    bess_duration_hours: float = 2.0,
    gen_cover_remaining_peaks: bool = True,
    step_hours: float = 0.25,
    is_gap: Optional[np.ndarray] = None,
) -> CoordinatedMixRecommendation:
    """
    Computes a coordinated 4-source sizing recommendation across Grid, Solar, Battery,
    and Generator, evaluating all KPIs over the full 35,040-step coupled dispatch kernel.
    """
    p_load = np.maximum(0.0, np.nan_to_num(np.asarray(load_kw, dtype=float), nan=0.0))
    n_steps = len(p_load)
    dt = float(step_hours)
    gap_mask = (
        np.asarray(is_gap, dtype=bool)
        if is_gap is not None and len(is_gap) == n_steps
        else np.zeros(n_steps, dtype=bool)
    )
    grid_limit = max(0.0, float(target_grid_limit_kw))

    eff_solar_enabled = bool(solar_enabled and float(solar_share_pct) > 0.0)
    eff_solar_share = float(np.clip(solar_share_pct, 0.0, 200.0)) if eff_solar_enabled else 0.0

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

    ann_kwh = float(np.sum(p_load) * dt)
    solar_deriv = derive_solar_sizing_and_formula(
        annual_consumption_kwh=ann_kwh,
        specific_yield_kwh_per_kwp=spec_yield,
        sizing_method="target_share_pct",
        direct_kwp=system_cfg.solar_kwp,
        target_share_pct=eff_solar_share,
        panel_wp=system_cfg.panel_wp,
        dc_ac_ratio=system_cfg.dc_ac_ratio,
        enable_solar=eff_solar_enabled,
        inverter_ac_limit_kw=system_cfg.inverter_ac_limit_kw,
        inverter_efficiency_pct=system_cfg.inverter_efficiency_pct,
        disable_inverter_limit=bool(getattr(system_cfg, "disable_solar_inverter_limit", False)),
    )
    if eff_solar_enabled and solar_deriv.installed_kwp > 0.0:
        eff_scale = solar_deriv.inverter_efficiency_pct / 98.0
        p_solar = unit_solar_kw * solar_deriv.installed_kwp * eff_scale
        if solar_deriv.inverter_ac_kw > 0.0:
            p_solar = np.minimum(p_solar, solar_deriv.inverter_ac_kw)
    else:
        p_solar = np.zeros(n_steps, dtype=float)

    solar_direct = np.minimum(p_load, p_solar)
    p_after_solar = np.maximum(0.0, p_load - solar_direct)
    p_surplus = np.maximum(0.0, p_solar - solar_direct)
    over_after_solar = np.maximum(0.0, p_after_solar - grid_limit)
    peak_overload_kw = float(np.max(over_after_solar)) if n_steps > 0 else 0.0

    min_soc = float(np.clip(system_cfg.min_soc_pct, 0.0, 50.0))
    max_soc = float(np.clip(system_cfg.max_soc_pct, min_soc + 5.0, 100.0))
    full_dod = max(0.05, (max_soc - min_soc) / 100.0)

    strategy_key_clean = strategy_key if strategy_key in MIX_STRATEGY_OPTIONS else "hybrid_2h"
    strategy_label = MIX_STRATEGY_OPTIONS[strategy_key_clean]

    bat_en = False
    bat_kw = 0.0
    bat_kwh = 0.0
    gen_en = False
    gen_kw = 0.0
    rationale = ""

    base_solar_cfg = replace(
        system_cfg,
        enable_grid=True,
        grid_limit_kw=grid_limit,
        enable_solar=eff_solar_enabled,
        solar_sizing_method="target_share_pct",
        target_consumption_share_pct=eff_solar_share,
        solar_kwp=solar_deriv.installed_kwp,
    )

    if strategy_key_clean == "pure_generator_100":
        gen_en = peak_overload_kw > 0.05
        gen_kw = round(math.ceil(peak_overload_kw * 10.0) / 10.0, 1) if gen_en else 0.0
        rationale = (
            f"Generator-only peak shaving ({gen_kw:.1f} kW) covers 100% of net overload above "
            f"{grid_limit:.0f} kW; no battery installed."
        )
    elif strategy_key_clean == "pure_battery_100":
        bat_en = peak_overload_kw > 0.05
        if bat_en:
            bat_kw = round(math.ceil(peak_overload_kw * 10.0) / 10.0, 1)
            no_gen_cfg = replace(base_solar_cfg, enable_generator=False, generator_rated_kw=0.0)
            cal_kwh, _ = _calibrate_coupled_bess_capacity_kwh(
                p_load=p_load,
                p_solar=p_solar,
                grid_limit_kw=grid_limit,
                bess_p_max_kw=bat_kw,
                system_cfg=no_gen_cfg,
                rules_cfg=rules_cfg,
                hi_hint_kwh=max(500.0, bat_kw * 6.0),
                step_hours=dt,
                gap_mask=gap_mask,
            )
            bat_kwh = float(math.ceil(cal_kwh))
        rationale = (
            f"Battery-only zero-overload sizing ({bat_kw:.1f} kW / {bat_kwh:,.0f} kWh) covers "
            "every single and multi-day peak cluster without a generator."
        )
    else:
        if strategy_key_clean == "hybrid_2h":
            eff_dur_hrs = 2.0
        elif strategy_key_clean == "hybrid_4h":
            eff_dur_hrs = 4.0
        else:
            eff_dur_hrs = max(0.5, float(bess_duration_hours))

        if strategy_key_clean == "custom" and not gen_cover_remaining_peaks:
            bat_en = bool(system_cfg.enable_battery and system_cfg.battery_capacity_kwh > 0.0)
            bat_kw = float(system_cfg.battery_power_kw) if bat_en else 0.0
            bat_kwh = float(system_cfg.battery_capacity_kwh) if bat_en else 0.0
            gen_en = bool(system_cfg.enable_generator and system_cfg.generator_rated_kw > 0.0)
            gen_kw = float(system_cfg.generator_rated_kw) if gen_en else 0.0
        elif strategy_key_clean == "solar_buffer_gen_peak":
            pos_surplus = p_surplus[p_surplus > 0.1]
            p95_surplus = float(np.percentile(pos_surplus, 95)) if pos_surplus.size > 0 else 0.0
            if peak_overload_kw > 0.05:
                bat_kw = round(
                    max(min(peak_overload_kw, max(p95_surplus, peak_overload_kw * 0.40)), 1.0),
                    1,
                )
            elif p95_surplus > 0.5:
                bat_kw = round(p95_surplus, 1)
            else:
                bat_kw = 0.0
            bat_en = bat_kw > 0.05
            bat_kwh = float(math.ceil((bat_kw * eff_dur_hrs) / full_dod)) if bat_en else 0.0
        else:
            if strategy_key_clean == "custom":
                bat_en = bool(
                    system_cfg.enable_battery
                    and system_cfg.battery_capacity_kwh > 0.0
                    and system_cfg.battery_power_kw > 0.0
                )
                bat_kw = float(system_cfg.battery_power_kw) if bat_en else 0.0
                bat_kwh = float(system_cfg.battery_capacity_kwh) if bat_en else 0.0
            else:
                bat_en = peak_overload_kw > 0.05
                if bat_en:
                    bat_kw = round(math.ceil(peak_overload_kw * 10.0) / 10.0, 1)
                    bat_kwh = float(math.ceil((bat_kw * eff_dur_hrs) / full_dod))

        should_auto_gen = gen_cover_remaining_peaks and peak_overload_kw > 0.05
        if should_auto_gen:
            probe_no_gen = replace(
                base_solar_cfg,
                enable_battery=bat_en,
                battery_power_kw=bat_kw,
                battery_capacity_kwh=bat_kwh,
                enable_generator=False,
                generator_rated_kw=0.0,
            )
            out_no_gen = _execute_coupled_dispatch_arrays(
                rem_load_after_solar_kw=p_after_solar,
                solar_surplus_kw=p_surplus,
                grid_limit_kw=grid_limit,
                system_cfg=probe_no_gen,
                rules_cfg=rules_cfg,
                step_hours=dt,
                gap_mask=gap_mask,
            )
            max_rem_ov = float(np.max(out_no_gen["unmet_overload_kw"])) if n_steps > 0 else 0.0
            if max_rem_ov > 0.05:
                gen_en = True
                gen_kw = round(math.ceil(max_rem_ov * 10.0) / 10.0, 1)
                probe_with_gen = replace(probe_no_gen, enable_generator=True, generator_rated_kw=gen_kw)
                out_chk = _execute_coupled_dispatch_arrays(
                    rem_load_after_solar_kw=p_after_solar,
                    solar_surplus_kw=p_surplus,
                    grid_limit_kw=grid_limit,
                    system_cfg=probe_with_gen,
                    rules_cfg=rules_cfg,
                    step_hours=dt,
                    gap_mask=gap_mask,
                )
                rem2 = float(np.max(out_chk["unmet_overload_kw"])) if n_steps > 0 else 0.0
                if rem2 > 0.05:
                    gen_kw = round(
                        math.ceil(max(peak_overload_kw, gen_kw + rem2) * 10.0) / 10.0,
                        1,
                    )
            else:
                gen_en = False
                gen_kw = 0.0

    final_cfg = replace(
        base_solar_cfg,
        enable_battery=bat_en,
        battery_power_kw=bat_kw,
        battery_capacity_kwh=bat_kwh,
        enable_generator=gen_en,
        generator_rated_kw=gen_kw,
    )
    out_final = _execute_coupled_dispatch_arrays(
        rem_load_after_solar_kw=p_after_solar,
        solar_surplus_kw=p_surplus,
        grid_limit_kw=grid_limit,
        system_cfg=final_cfg,
        rules_cfg=rules_cfg,
        step_hours=dt,
        gap_mask=gap_mask,
    )

    if bat_en and bat_kwh > 0.0 and np.any(~gap_mask):
        est_min_soc = round(float(np.min(out_final["bess_soc_pct"][~gap_mask])), 1)
    else:
        est_min_soc = 0.0
    est_cycles = round(
        float(np.sum(out_final["bess_discharge_kw"]) * dt / max(1e-6, bat_kwh))
        if (bat_en and bat_kwh > 0.0)
        else 0.0,
        1,
    )
    est_gen_hrs = round(float(np.sum(out_final["gen_running_mask"]) * dt), 1)
    est_gen_mwh = round(float(np.sum(out_final["gen_output_kw"]) * dt / 1000.0), 2)
    est_unmet_hrs = round(float(np.sum(out_final["unmet_overload_kw"] > 0.05) * dt), 1)

    if not rationale:
        if bat_en and gen_en:
            rationale = (
                f"Compact {bat_kw:.1f} kW / {bat_kwh:,.0f} kWh Battery ({est_cycles:.1f} cyc/yr) "
                f"covers short daily peaks and Solar surplus, while the {gen_kw:.1f} kW Generator "
                f"covers extended peak clusters ({est_gen_hrs:.1f} hrs/yr) for {est_unmet_hrs:.1f}h overload."
            )
        elif bat_en:
            rationale = (
                f"Battery ({bat_kw:.1f} kW / {bat_kwh:,.0f} kWh, {est_cycles:.1f} cyc/yr) "
                f"covers all peaks without starting a generator ({est_unmet_hrs:.1f}h overload)."
            )
        elif gen_en:
            rationale = (
                f"Generator ({gen_kw:.1f} kW, {est_gen_hrs:.1f} hrs/yr) handles peaks above "
                f"{grid_limit:.0f} kW ({est_unmet_hrs:.1f}h overload)."
            )
        else:
            rationale = (
                f"Grid Limit ({grid_limit:.0f} kW) plus Solar ({eff_solar_share:.0f}%) already "
                "covers peak demand with zero overload."
            )

    return CoordinatedMixRecommendation(
        strategy_key=strategy_key_clean,
        strategy_label=strategy_label,
        grid_limit_kw=round(grid_limit, 1),
        solar_enabled=eff_solar_enabled,
        solar_share_pct=round(eff_solar_share, 1),
        solar_kwp=round(solar_deriv.installed_kwp, 1) if eff_solar_enabled else 0.0,
        battery_enabled=bat_en,
        battery_capacity_kwh=round(bat_kwh, 0),
        battery_power_kw=round(bat_kw, 1),
        generator_enabled=gen_en,
        generator_rated_kw=round(gen_kw, 1),
        est_battery_min_soc_pct=est_min_soc,
        est_battery_cycles=est_cycles,
        est_generator_runtime_hrs=est_gen_hrs,
        est_generator_energy_mwh=est_gen_mwh,
        est_unmet_overload_hrs=est_unmet_hrs,
        rationale_text=rationale,
    )


__all__ = ["compute_coordinated_mix_sizing"]
