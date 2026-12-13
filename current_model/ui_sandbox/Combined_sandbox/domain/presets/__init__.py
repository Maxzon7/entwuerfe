"""
Domain presets package (sites, fuels, technologies, tariffs) for Combined System Sandbox.
"""

from .sites import SOLAR_SITE_PRESETS
from .fuels import FUEL_SPECS, resolve_generator_fuel_curve
from .technologies import (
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
from .tariff_data import (
    UTILITY_DSO_PRESETS,
    UTILITY_SUPPLIER_PRESETS,
    UTILITY_METERING_PRESETS,
)
from .tariff_helpers import (
    get_dso_preset_options,
    get_supplier_preset_options,
    get_metering_preset_options,
    scale_eur_hardware_defaults_to_currency,
    apply_utility_tariff_presets,
    sync_financial_config_from_status_quo,
    build_financial_summary_table_df,
)

__all__ = [
    "SOLAR_SITE_PRESETS",
    "FUEL_SPECS",
    "resolve_generator_fuel_curve",
    "CUSTOM_TECH_KEY",
    "SolarTechnologySpec",
    "BatteryTechnologySpec",
    "SOLAR_TECHNOLOGY_SPECS",
    "BATTERY_TECHNOLOGY_SPECS",
    "get_solar_technology_options",
    "get_solar_technology_spec",
    "get_battery_technology_options",
    "get_battery_technology_spec",
    "build_solar_technology_comparison_df",
    "build_battery_technology_comparison_df",
    "UTILITY_DSO_PRESETS",
    "UTILITY_SUPPLIER_PRESETS",
    "UTILITY_METERING_PRESETS",
    "get_dso_preset_options",
    "get_supplier_preset_options",
    "get_metering_preset_options",
    "scale_eur_hardware_defaults_to_currency",
    "apply_utility_tariff_presets",
    "sync_financial_config_from_status_quo",
    "build_financial_summary_table_df",
]
