"""
Backward-compatibility shim for `views/subtab3_battery.py`.
Canonical battery tab UI now lives in `ui_sandbox/Combined_sandbox/ui/tabs/battery/`.
"""

from ..ui.tabs.battery import (
    _render_battery_reference_fragment,
    _set_cov_tradeoff_callback,
    _sync_bess_include_gen_from_b1,
    _sync_bess_include_gen_from_b3,
    render_subtab3_battery,
)

__all__ = [
    "render_subtab3_battery",
    "_render_battery_reference_fragment",
    "_set_cov_tradeoff_callback",
    "_sync_bess_include_gen_from_b1",
    "_sync_bess_include_gen_from_b3",
]
