"""
Persistent layout components for Combined System Sandbox
(`ui_sandbox/Combined_sandbox/ui/layout/`):
  - Scenario persistence header & bundle restore
  - Level 1 System Overview Bar
  - Level 3 Permanent Master Output & Phase Event Explorer
"""

from .master_output import render_level3_permanent_master_output
from .overview_bar import render_level1_overview_bar
from .persistence_header import render_scenario_persistence_header
from .persistence_restore import apply_restored_scenario_bundle_to_session
from .phase_overview import render_unified_phase_overview_fragment
from .phase_overview_helpers import resolve_active_tab_selection

__all__ = [
    "apply_restored_scenario_bundle_to_session",
    "render_scenario_persistence_header",
    "render_level1_overview_bar",
    "render_level3_permanent_master_output",
    "render_unified_phase_overview_fragment",
    "resolve_active_tab_selection",
]
