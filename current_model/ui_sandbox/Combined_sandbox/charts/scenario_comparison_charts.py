"""
Backward-compatibility shim for `charts/scenario_comparison_charts.py`.
Canonical implementations live in `scenario_common.py`, `scenario_financial.py`,
and `scenario_technical.py`.
"""

from .scenario_common import (
    BASELINE_LINE_COLOR,
    _MARKER_SYMBOLS,
    _apply_comparison_layout,
    _empty_comparison_figure,
    _fin_snapshots,
    _palette_style,
    _resolve_snapshot_currency,
    _short_slot_label,
)
from .scenario_financial import (
    create_ab_15y_tco_comparison_figure,
    create_ab_annual_cost_stack_figure,
    create_ab_capex_vs_opex_shift_figure,
)
from .scenario_technical import (
    create_ab_energy_flow_balance_figure,
    create_ab_monthly_peak_and_grid_import_figure,
    create_ab_supply_and_utilization_figure,
)
