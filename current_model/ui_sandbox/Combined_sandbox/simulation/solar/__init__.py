"""
Solar PV simulation and sizing subpackage.
"""

from .profile import (
    _UNIT_SOLAR_CACHE,
    get_unit_solar_generation_profile,
    slice_unit_solar_to_timestamps,
)
from .sizing import derive_solar_sizing_and_formula
from .standalone import compute_standalone_solar_production_summary

__all__ = [
    "get_unit_solar_generation_profile",
    "slice_unit_solar_to_timestamps",
    "derive_solar_sizing_and_formula",
    "compute_standalone_solar_production_summary",
]
