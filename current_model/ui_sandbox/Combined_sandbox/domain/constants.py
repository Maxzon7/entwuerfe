"""
Core constants, option registries, and optional Numba decorator for Combined Sandbox.
"""

from typing import Dict, List

try:
    from numba import njit as _numba_njit

    def _opt_njit(func):
        return _numba_njit(cache=True, fastmath=True)(func)
except ImportError:
    def _opt_njit(func):
        return func


ENGINE_VERSION = "13.9"
FULL_YEAR_MIN_DAYS: float = 350.0

MONTH_NAMES_SHORT: List[str] = [
    "Jan", "Feb", "Mar", "Apr", "May", "Jun",
    "Jul", "Aug", "Sep", "Oct", "Nov", "Dec",
]

# Rule Option Keys and Display Labels
RULE1_OPTIONS: Dict[str, str] = {
    "battery_first": "Battery first, Generator as backup",
    "generator_first": "Generator first, Battery for small/fast peaks",
}

RULE2_OPTIONS: Dict[str, str] = {
    "peak_shaving_only": "Peak Shaving only",
    "self_consumption_reserve": "Self-Consumption + Peak Reserve",
}

RULE3_OPTIONS: Dict[str, str] = {
    "solar_only": "Solar surplus only",
    "solar_and_grid": "Solar surplus + Grid headroom",
    "solar_and_generator": "Solar surplus + Generator excess (Cycle Charging)",
    "all_sources": "Solar + Grid + Generator excess",
}

QUICK_PRESET_OPTIONS: List[str] = ["20%", "40%", "60%", "100%", "Custom"]

MIX_STRATEGY_OPTIONS: Dict[str, str] = {
    "hybrid_2h": "Hybrid Peak Split: 2h Compact Battery + Generator Backup",
    "hybrid_4h": "Hybrid Peak Split: 4h Peak Battery + Generator Backup",
    "solar_buffer_gen_peak": "Solar Surplus Buffer Battery + Generator Winter Peaks",
    "pure_battery_100": "100% Battery Zero-Overload (No Generator)",
    "pure_generator_100": "100% Generator Zero-Overload (No Battery)",
    "custom": "Custom Manual Mix (Fine-Tune All 4 Sources)",
}

__all__ = [
    "_opt_njit",
    "ENGINE_VERSION",
    "FULL_YEAR_MIN_DAYS",
    "MONTH_NAMES_SHORT",
    "RULE1_OPTIONS",
    "RULE2_OPTIONS",
    "RULE3_OPTIONS",
    "QUICK_PRESET_OPTIONS",
    "MIX_STRATEGY_OPTIONS",
]
