"""
4-pillar tariff billing, hardware CAPEX/OPEX, and lifecycle financial simulation subpackage.
"""

from .monthly_arrays import extract_tou_and_dispatch_monthly_arrays, _calculate_irr
from .hardware_costs import compute_hardware_capex_and_opex
from .lifecycle import (
    compute_15y_lifecycle_projection,
    append_isolated_hardware_monthly_rows,
)
from .tariff_rates import compute_subsidy_and_net_capex, resolve_tariff_rates
from .grid_billing import compute_monthly_grid_billing
from .isolated_economics import compute_isolated_component_economics, compute_residual_value
from .evaluator import evaluate_combined_financials

__all__ = [
    "extract_tou_and_dispatch_monthly_arrays",
    "compute_hardware_capex_and_opex",
    "compute_15y_lifecycle_projection",
    "append_isolated_hardware_monthly_rows",
    "compute_subsidy_and_net_capex",
    "resolve_tariff_rates",
    "compute_monthly_grid_billing",
    "compute_isolated_component_economics",
    "compute_residual_value",
    "evaluate_combined_financials",
]
