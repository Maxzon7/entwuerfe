"""
Backward-compatibility shim for `engine/dispatch_simulation.py`.
Canonical definitions now live in `ui_sandbox/Combined_sandbox/simulation/dispatch/`.
"""

from ..simulation.dispatch.fast_kernel import _fast_combined_dispatch_kernel  # noqa: F401
from ..simulation.dispatch.calibration import (  # noqa: F401
    _execute_coupled_dispatch_arrays,
    _calibrate_coupled_bess_capacity_kwh,
)
from ..simulation.dispatch.orchestrator import simulate_combined_system_dispatch  # noqa: F401
