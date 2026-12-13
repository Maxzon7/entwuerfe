"""
Backward-compatibility shim for `engine/bess_phase_events.py`.
Canonical implementation lives in `ui_sandbox/Combined_sandbox/simulation/events/battery_events.py`.
"""

from ..simulation.events.battery_events import (
    EVENT_LOG_COLUMNS,
    BessPhaseEventsResult,
    _bridge_short_idle_gaps,
    _find_true_runs,
    _format_charge_sources,
    _format_clock_span,
    extract_bess_phase_events,
    summarize_bess_window_energy,
)
