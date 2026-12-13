"""
Backward-compatibility shim for `engine/cashflow_lifecycle.py`.
Canonical definitions now live in `ui_sandbox/Combined_sandbox/simulation/finance/`.
"""

from ..simulation.finance.monthly_arrays import (  # noqa: F401
    extract_tou_and_dispatch_monthly_arrays,
    _calculate_irr,
)
from ..simulation.finance.hardware_costs import compute_hardware_capex_and_opex  # noqa: F401
from ..simulation.finance.lifecycle import (  # noqa: F401
    compute_15y_lifecycle_projection,
    append_isolated_hardware_monthly_rows,
)
