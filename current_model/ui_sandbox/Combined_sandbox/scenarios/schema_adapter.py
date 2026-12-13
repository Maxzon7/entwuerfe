"""
Legacy (flat v1) and nested (v2) schema adapters for `.dracscen` Scenario Bundles
(`ui_sandbox/Combined_sandbox/scenarios/schema_adapter.py`).

Allows existing `.dracscen` files using flat dataclass dictionaries and newer v2
nested dictionaries (`grid`/`solar`/`battery`/`generator` and
`market`/`tariffs`/`hardware`/`lifecycle`) to deserialize transparently into
`CombinedSystemConfig` and `CombinedFinancialConfig`.
"""

from __future__ import annotations

from dataclasses import fields
from typing import Any, Dict, Optional

from ..domain.models import (
    CombinedFinancialConfig,
    CombinedSystemConfig,
    HardwareCostConfig,
    LifecycleConfig,
    TariffConfig,
)

_GRID_KEY_MAP = {
    "enabled": "enable_grid",
    "limit_kw": "grid_limit_kw",
}

_SOLAR_KEY_MAP = {
    "enabled": "enable_solar",
    "site_preset": "site_preset",
    "latitude": "latitude",
    "longitude": "longitude",
    "elevation_m": "elevation_m",
    "tilt_deg": "tilt_deg",
    "azimuth_deg": "azimuth_deg",
    "sizing_method": "solar_sizing_method",
    "kwp": "solar_kwp",
    "panel_count": "solar_panel_count",
    "panel_wp": "panel_wp",
    "technology": "solar_technology",
    "temp_coeff_pct_c": "solar_temp_coeff_pct_c",
    "annual_deg_pct": "solar_annual_deg_pct",
    "dc_ac_ratio": "dc_ac_ratio",
    "target_consumption_share_pct": "target_consumption_share_pct",
    "inverter_ac_limit_kw": "inverter_ac_limit_kw",
    "disable_inverter_limit": "disable_solar_inverter_limit",
    "inverter_efficiency_pct": "inverter_efficiency_pct",
    "weather_mode": "solar_weather_mode",
    "weather_year": "solar_weather_year",
}

_BATTERY_KEY_MAP = {
    "enabled": "enable_battery",
    "technology": "battery_technology",
    "capacity_kwh": "battery_capacity_kwh",
    "power_kw": "battery_power_kw",
    "min_soc_pct": "min_soc_pct",
    "max_soc_pct": "max_soc_pct",
    "round_trip_efficiency_pct": "round_trip_efficiency_pct",
    "annual_deg_pct": "battery_annual_deg_pct",
}

_GENERATOR_KEY_MAP = {
    "enabled": "enable_generator",
    "rated_kw": "generator_rated_kw",
    "min_load_pct": "generator_min_load_pct",
    "fuel_type": "fuel_type",
    "slope_per_kwh": "gen_slope_per_kwh",
    "intercept_per_kw_rated": "gen_intercept_per_kw_rated",
    "min_runtime_minutes": "gen_min_runtime_minutes",
    "annual_deg_pct": "generator_annual_deg_pct",
}

_MARKET_KEY_MAP = {
    "currency_code": "currency_code",
    "market_mode": "market_mode",
    "enable_supplier": "enable_pillar_1_supplier",
    "enable_dso": "enable_pillar_2_dso",
    "enable_metering": "enable_pillar_3_metering",
    "enable_taxes": "enable_pillar_4_taxes",
}

_DIRECT_FIN_GROUPS = (
    ("tariffs", TariffConfig),
    ("hardware", HardwareCostConfig),
    ("lifecycle", LifecycleConfig),
)


def nest_system_config_dict(cfg: CombinedSystemConfig) -> Dict[str, Any]:
    """Serializes `CombinedSystemConfig` to the grouped v2 nested dict."""
    return cfg.to_nested_dict()


def flatten_system_config_dict(data: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    """
    Normalizes either a flat v1 or nested v2 `CombinedSystemConfig` dict
    into flat constructor kwargs without losing any legacy fields.
    """
    if not isinstance(data, dict):
        return {}
    valid_flat = {f.name for f in fields(CombinedSystemConfig)}
    out: Dict[str, Any] = {k: v for k, v in data.items() if k in valid_flat}

    for section_key, key_map in (
        ("grid", _GRID_KEY_MAP),
        ("solar", _SOLAR_KEY_MAP),
        ("battery", _BATTERY_KEY_MAP),
        ("generator", _GENERATOR_KEY_MAP),
    ):
        sec = data.get(section_key)
        if isinstance(sec, dict):
            for nested_k, flat_k in key_map.items():
                if nested_k in sec:
                    out[flat_k] = sec[nested_k]
    return out


def nest_financial_config_dict(cfg: CombinedFinancialConfig) -> Dict[str, Any]:
    """Serializes `CombinedFinancialConfig` to the grouped v2 nested dict."""
    return cfg.to_nested_dict()


def flatten_financial_config_dict(data: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    """
    Normalizes either a flat v1 or nested v2 `CombinedFinancialConfig` dict
    into flat constructor kwargs without losing any legacy fields.
    """
    if not isinstance(data, dict):
        return {}
    valid_flat = {f.name for f in fields(CombinedFinancialConfig)}
    out: Dict[str, Any] = {k: v for k, v in data.items() if k in valid_flat}

    market_sec = data.get("market")
    if isinstance(market_sec, dict):
        for nested_k, flat_k in _MARKET_KEY_MAP.items():
            if nested_k in market_sec:
                out[flat_k] = market_sec[nested_k]

    for section_key, sub_cls in _DIRECT_FIN_GROUPS:
        sec = data.get(section_key)
        if isinstance(sec, dict):
            sub_fields = {f.name for f in fields(sub_cls)}
            for k, v in sec.items():
                if k in sub_fields:
                    out[k] = v
    return out


__all__ = [
    "nest_system_config_dict",
    "flatten_system_config_dict",
    "nest_financial_config_dict",
    "flatten_financial_config_dict",
]
