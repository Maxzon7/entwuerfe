"""
Backward-compatibility shim for `views/subtab6_hardware_costs.py`.
Canonical implementations live in `ui_sandbox/Combined_sandbox/ui/tabs/financials/`.
"""

from ..ui.tabs.financials import (
    _render_isolated_component_economics_fragment,
    _render_subtab6_2_currency_guard,
    _render_subtab6_2_hardware_costs,
)

__all__ = [
    "_render_subtab6_2_currency_guard",
    "_render_subtab6_2_hardware_costs",
    "_render_isolated_component_economics_fragment",
]
