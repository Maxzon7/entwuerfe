"""
Backward-compatibility shim for `charts/financial_overview_charts.py`.
Canonical implementations live in `financial_annual.py`, `financial_tco.py`, and `financial_monthly.py`.
"""

from .financial_annual import (
    _resolve_chart_currency,
    create_financial_cost_comparison_figure,
    create_financial_waterfall_bridge_figure,
)
from .financial_monthly import (
    create_financial_monthly_cashflow_figure,
    create_monthly_grid_bill_progression_figure,
)
from .financial_tco import create_financial_tco_trajectory_figure
