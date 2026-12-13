"""
Vectorized phase event segmentation and unified event overview subpackage.
"""

from .battery_events import (
    EVENT_LOG_COLUMNS,
    BessPhaseEventsResult,
    extract_bess_phase_events,
    summarize_bess_window_energy,
)
from .solar_core import (
    SOLAR_EVENT_LOG_COLUMNS,
    STANDALONE_SOLAR_LOG_COLUMNS,
    SolarPhaseEventsResult,
)
from .solar_events import (
    STANDALONE_SOLAR_15MIN_COLUMNS,
    extract_combined_solar_phase_events,
    extract_standalone_solar_phase_events,
    summarize_solar_window_energy,
    build_standalone_solar_15min_df,
)
from .grid_excess_events import (
    GRID_EXCESS_EVENT_LOG_COLUMNS,
    GridExcessPhaseEventsResult,
    extract_grid_excess_phase_events,
    summarize_grid_excess_window_energy,
    compute_preliminary_single_phase_sizing,
)
from .overview import (
    PHASE_TYPE_ORDER,
    PHASE_SUMMARY_COLUMNS,
    UNIFIED_PHASE_COLUMNS,
    SORT_OPTIONS,
    UnifiedPhaseOverviewResult,
    build_phase_summary_table,
    build_unified_phase_overview,
    filter_and_sort_unified_phases,
    compute_event_chart_focus_window,
)

__all__ = [
    "EVENT_LOG_COLUMNS",
    "BessPhaseEventsResult",
    "extract_bess_phase_events",
    "summarize_bess_window_energy",
    "SOLAR_EVENT_LOG_COLUMNS",
    "STANDALONE_SOLAR_LOG_COLUMNS",
    "STANDALONE_SOLAR_15MIN_COLUMNS",
    "SolarPhaseEventsResult",
    "extract_combined_solar_phase_events",
    "extract_standalone_solar_phase_events",
    "summarize_solar_window_energy",
    "build_standalone_solar_15min_df",
    "GRID_EXCESS_EVENT_LOG_COLUMNS",
    "GridExcessPhaseEventsResult",
    "extract_grid_excess_phase_events",
    "summarize_grid_excess_window_energy",
    "compute_preliminary_single_phase_sizing",
    "PHASE_TYPE_ORDER",
    "PHASE_SUMMARY_COLUMNS",
    "UNIFIED_PHASE_COLUMNS",
    "SORT_OPTIONS",
    "UnifiedPhaseOverviewResult",
    "build_phase_summary_table",
    "build_unified_phase_overview",
    "filter_and_sort_unified_phases",
    "compute_event_chart_focus_window",
]
