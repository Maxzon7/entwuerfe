"""
Collision-resistant load profile and system/rules fingerprint builders
(`ui_sandbox/Combined_sandbox/state/fingerprints.py`).
"""

from typing import Any, Tuple
import zlib
import numpy as np

from ..domain.constants import ENGINE_VERSION
from ..domain.models import CombinedSystemConfig, InteractionRulesConfig


def _load_fingerprint(load_series: Any) -> Tuple[int, float, float, float, int, int, int, bool]:
    """Returns a fast O(1) collision-resistant tuple fingerprint of the active load profile."""
    bounds = getattr(load_series, "active_slice_bounds", (0, len(load_series.power_kw)))
    p_arr = np.ascontiguousarray(load_series.power_kw, dtype=np.float64)
    g_raw = getattr(load_series, "is_gap", None)
    g_arr = (
        np.ascontiguousarray(g_raw, dtype=np.uint8)
        if g_raw is not None and len(g_raw) == len(p_arr)
        else np.zeros(len(p_arr), dtype=np.uint8)
    )
    return (
        len(load_series.power_kw),
        round(float(load_series.total_energy_kwh), 2),
        round(float(load_series.peak_demand_kw), 2),
        round(float(getattr(load_series, "recorded_days", 365.0) or 365.0), 2),
        int(bounds[0]),
        int(zlib.crc32(p_arr.tobytes())),
        int(zlib.crc32(g_arr.tobytes())),
        bool(getattr(load_series, "is_full_year", True)),
    )


def _rules_tuple(rules_cfg: InteractionRulesConfig) -> Tuple:
    """Returns an immutable tuple of the interaction rules for fingerprint comparison."""
    return (
        rules_cfg.rule1_peak_priority,
        rules_cfg.rule2_battery_strategy,
        round(float(rules_cfg.peak_reserve_soc_pct), 2),
        rules_cfg.rule3_charging_sources,
    )


def _physical_sys_tuple(sys_cfg: CombinedSystemConfig) -> Tuple:
    """Returns an immutable tuple of all physical system parameters (excluding financials)."""
    return (
        ENGINE_VERSION,
        bool(sys_cfg.enable_grid),
        round(float(sys_cfg.grid_limit_kw), 2),
        bool(sys_cfg.enable_solar),
        round(float(sys_cfg.latitude), 4),
        round(float(sys_cfg.longitude), 4),
        round(float(sys_cfg.tilt_deg), 2),
        round(float(sys_cfg.azimuth_deg), 2),
        sys_cfg.solar_sizing_method,
        round(float(sys_cfg.solar_kwp), 2),
        int(getattr(sys_cfg, "solar_panel_count", 333)),
        round(float(sys_cfg.panel_wp), 1),
        str(getattr(sys_cfg, "solar_technology", "TOPCon")),
        round(float(getattr(sys_cfg, "solar_temp_coeff_pct_c", -0.29)), 3),
        round(float(getattr(sys_cfg, "solar_annual_deg_pct", 0.40)), 3),
        round(float(sys_cfg.dc_ac_ratio), 3),
        round(float(sys_cfg.target_consumption_share_pct), 2),
        round(float(sys_cfg.inverter_ac_limit_kw), 2),
        bool(getattr(sys_cfg, "disable_solar_inverter_limit", False)),
        round(float(sys_cfg.inverter_efficiency_pct), 2),
        str(getattr(sys_cfg, "solar_weather_mode", "single_year")),
        int(getattr(sys_cfg, "solar_weather_year", 2025)),
        bool(sys_cfg.enable_battery),
        str(getattr(sys_cfg, "battery_technology", "LFP (Lithium Iron Phosphate)")),
        round(float(sys_cfg.battery_capacity_kwh), 2),
        round(float(sys_cfg.battery_power_kw), 2),
        round(float(sys_cfg.min_soc_pct), 2),
        round(float(sys_cfg.max_soc_pct), 2),
        round(float(sys_cfg.round_trip_efficiency_pct), 2),
        round(float(getattr(sys_cfg, "battery_annual_deg_pct", 1.5)), 3),
        bool(sys_cfg.enable_generator),
        round(float(sys_cfg.generator_rated_kw), 2),
        round(float(sys_cfg.generator_min_load_pct), 2),
        str(sys_cfg.fuel_type),
        round(float(sys_cfg.gen_min_runtime_minutes), 1),
    )
