"""
Streamlit UI tabs subpackage (`ui_sandbox/Combined_sandbox/ui/tabs/`).
"""

from .battery import render_subtab3_battery
from .consumption import render_subtab1_consumption
from .financials import render_subtab6_financials
from .generator import render_subtab4_generator
from .scenario_comparison import render_subtab7_scenario_comparison
from .solar import render_subtab2_solar
from .system_overview import (
    render_subtab5_interaction_rules,
    render_supply_mix_and_utilization_overview,
)

__all__ = [
    "render_subtab1_consumption",
    "render_subtab2_solar",
    "render_subtab3_battery",
    "render_subtab4_generator",
    "render_subtab5_interaction_rules",
    "render_supply_mix_and_utilization_overview",
    "render_subtab6_financials",
    "render_subtab7_scenario_comparison",
]
