"""
Backward-compatibility shim for `engine/technology_registry.py`.
Canonical definitions now live in `ui_sandbox/Combined_sandbox/domain/presets/technologies.py`.
"""

from ..domain.presets.technologies import (  # noqa: F401
    CUSTOM_TECH_KEY,
    SolarTechnologySpec,
    BatteryTechnologySpec,
    SOLAR_TECHNOLOGY_SPECS,
    BATTERY_TECHNOLOGY_SPECS,
    get_solar_technology_options,
    get_solar_technology_spec,
    get_battery_technology_options,
    get_battery_technology_spec,
    build_solar_technology_comparison_df,
    build_battery_technology_comparison_df,
)
