"""
Backward-compatibility shim for `engine/phase_overview_engine.py`.
Canonical implementation lives in `ui_sandbox/Combined_sandbox/simulation/events/overview.py`.
"""

from ..simulation.events.overview import (
    PHASE_SUMMARY_COLUMNS,
    PHASE_TYPE_ORDER,
    SORT_OPTIONS,
    UNIFIED_PHASE_COLUMNS,
    UnifiedPhaseOverviewResult,
    _build_unified_rows,
    build_phase_summary_table,
    build_unified_phase_overview,
    compute_event_chart_focus_window,
    filter_and_sort_unified_phases,
)
