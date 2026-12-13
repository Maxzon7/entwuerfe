"""
Battery sizing, bottleneck diagnostics, and coverage-tradeoff subpackage.
"""

from .overload import (
    determine_smart_modular_units,
    _longest_true_run_steps,
    compute_overload_reference,
    _cluster_deficit_kernel,
    _evaluate_bess_criteria_for_profile,
)
from .bottlenecks import (
    build_bess_bottleneck_table_df,
    refresh_bottleneck_table_configured_status,
)
from .sizing import compute_dual_battery_sizing
from .coverage_helpers import (
    COVERAGE_TRADEOFF_SUMMARY_COLUMNS,
    COVERAGE_CURVE_SCHEMA,
    BatteryCoveragePoint,
    BatteryCoverageCurveResult,
    _compute_solar_profile_for_coverage,
    evaluate_bess_recharge_power_check,
)
from .coverage_tradeoff import compute_battery_coverage_curve

__all__ = [
    "determine_smart_modular_units",
    "compute_overload_reference",
    "build_bess_bottleneck_table_df",
    "refresh_bottleneck_table_configured_status",
    "compute_dual_battery_sizing",
    "COVERAGE_TRADEOFF_SUMMARY_COLUMNS",
    "COVERAGE_CURVE_SCHEMA",
    "BatteryCoveragePoint",
    "BatteryCoverageCurveResult",
    "evaluate_bess_recharge_power_check",
    "compute_battery_coverage_curve",
]
