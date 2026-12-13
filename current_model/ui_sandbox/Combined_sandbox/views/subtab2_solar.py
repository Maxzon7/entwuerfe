"""
Backward-compatibility shim for `views/subtab2_solar.py`.
Canonical implementations live in `ui/tabs/solar/`.
"""

from ..ui.tabs.solar.location_weather import _handle_solar_location_submit
from ..ui.tabs.solar.production import (
    _render_solar_map_fragment,
    _render_solar_production_fragment,
)
from ..ui.tabs.solar.view import render_subtab2_solar
