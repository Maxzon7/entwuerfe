"""
Streamlit UI package for Combined System Sandbox (`ui_sandbox/Combined_sandbox/ui/`).
"""

from .layout import (
    apply_restored_scenario_bundle_to_session,
    render_level1_overview_bar,
    render_level3_permanent_master_output,
    render_scenario_persistence_header,
    render_unified_phase_overview_fragment,
    resolve_active_tab_selection,
)
from .tabs import (
    render_subtab1_consumption,
    render_subtab2_solar,
    render_subtab3_battery,
    render_subtab4_generator,
    render_subtab5_interaction_rules,
    render_subtab6_financials,
    render_subtab7_scenario_comparison,
    render_supply_mix_and_utilization_overview,
)

__all__ = [
    "apply_restored_scenario_bundle_to_session",
    "render_scenario_persistence_header",
    "render_level1_overview_bar",
    "render_level3_permanent_master_output",
    "render_unified_phase_overview_fragment",
    "resolve_active_tab_selection",
    "render_subtab1_consumption",
    "render_subtab2_solar",
    "render_subtab3_battery",
    "render_subtab4_generator",
    "render_subtab5_interaction_rules",
    "render_supply_mix_and_utilization_overview",
    "render_subtab6_financials",
    "render_subtab7_scenario_comparison",
]
