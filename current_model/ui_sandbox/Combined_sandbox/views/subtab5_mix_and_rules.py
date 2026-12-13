"""
Backward-compatibility shim for `views/subtab5_mix_and_rules.py`.
Canonical System Overview tab UI now lives in
`ui_sandbox/Combined_sandbox/ui/tabs/system_overview/`.
"""

from ..ui.tabs.system_overview import (
    _apply_system_mix_to_state,
    render_subtab5_interaction_rules,
    render_supply_mix_and_utilization_overview,
)

__all__ = [
    "_apply_system_mix_to_state",
    "render_supply_mix_and_utilization_overview",
    "render_subtab5_interaction_rules",
]
