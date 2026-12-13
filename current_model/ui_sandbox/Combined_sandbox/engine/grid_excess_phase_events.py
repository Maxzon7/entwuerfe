"""
Backward-compatibility shim for `engine/grid_excess_phase_events.py`.
Canonical implementation lives in `ui_sandbox/Combined_sandbox/simulation/events/grid_excess_events.py`.
"""

from ..simulation.events.grid_excess_events import (
    GRID_EXCESS_EVENT_LOG_COLUMNS,
    GridExcessPhaseEventsResult,
    compute_preliminary_single_phase_sizing,
    extract_grid_excess_phase_events,
    summarize_grid_excess_window_energy,
)
