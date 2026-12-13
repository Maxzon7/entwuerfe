"""
Backward-compatibility shim for `engine/bess_coverage_tradeoff.py`.
Canonical definitions now live in `ui_sandbox/Combined_sandbox/simulation/battery/`.
"""

from ..simulation.battery.coverage_helpers import (  # noqa: F401
    COVERAGE_TRADEOFF_SUMMARY_COLUMNS,
    COVERAGE_CURVE_SCHEMA,
    _SUPPORT_COVERAGE_GRID,
    BatteryCoveragePoint,
    BatteryCoverageCurveResult,
    _compute_solar_profile_for_coverage,
    evaluate_bess_recharge_power_check,
)
from ..simulation.battery.coverage_tradeoff import (  # noqa: F401
    compute_battery_coverage_curve,
)
