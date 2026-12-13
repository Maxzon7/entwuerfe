"""
Backward-compatibility shim for `engine/utilization_and_tables.py`.
Canonical implementations live in `simulation/analysis/` and `simulation/solar/standalone.py`.
"""

from ..simulation.analysis import (
    build_component_summary_table,
    build_monthly_balance_table,
    compute_coordinated_mix_sizing,
    compute_system_utilization_diagnostics,
)
from ..simulation.solar.standalone import compute_standalone_solar_production_summary
