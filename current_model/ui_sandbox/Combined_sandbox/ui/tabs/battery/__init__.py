"""
Subtab 3: Battery Storage (BESS) package (`ui_sandbox/Combined_sandbox/ui/tabs/battery/`).
"""

from .coverage_tradeoff import (
    _set_cov_tradeoff_callback,
    get_cached_bess_coverage_curve,
    render_bess_coverage_tradeoff_expander,
)
from .diagnostics import render_battery_bottleneck_audit
from .recommended_size import (
    _render_battery_reference_fragment,
    _sync_bess_include_gen_from_b1,
    _sync_bess_include_gen_from_b3,
)
from .view import render_subtab3_battery

__all__ = [
    "render_subtab3_battery",
    "_render_battery_reference_fragment",
    "_set_cov_tradeoff_callback",
    "_sync_bess_include_gen_from_b1",
    "_sync_bess_include_gen_from_b3",
    "get_cached_bess_coverage_curve",
    "render_bess_coverage_tradeoff_expander",
    "render_battery_bottleneck_audit",
]
