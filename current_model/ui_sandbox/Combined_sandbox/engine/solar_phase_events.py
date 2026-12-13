"""
Backward-compatibility shim for `engine/solar_phase_events.py`.
Canonical implementations live in `simulation/events/solar_core.py` and `solar_events.py`.
"""

from ..simulation.events.solar_core import (
    SOLAR_EVENT_LOG_COLUMNS,
    STANDALONE_SOLAR_LOG_COLUMNS,
    SolarPhaseEventsResult,
    _build_solar_phase_core,
    _fmt_kwh_label,
    _format_solar_allocation_split,
)
from ..simulation.events.solar_events import (
    STANDALONE_SOLAR_15MIN_COLUMNS,
    build_standalone_solar_15min_df,
    extract_combined_solar_phase_events,
    extract_standalone_solar_phase_events,
    summarize_solar_window_energy,
)
