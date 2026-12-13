"""
Backward-compatibility shim for `views/subtab2_solar_production.py`.
Canonical implementations live in `ui/tabs/solar/production.py`.
"""

from ..ui.tabs.solar.production import (
    _render_solar_map_fragment,
    _render_solar_production_fragment,
)
