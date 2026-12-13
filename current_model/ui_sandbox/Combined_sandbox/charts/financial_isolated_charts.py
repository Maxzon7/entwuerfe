"""
Backward-compatibility shim for `charts/financial_isolated_charts.py`.
Canonical implementations live in `financial_isolated_grid.py` and `financial_isolated_hw.py`.
"""

from .financial_isolated_grid import (
    create_dso_isolated_breakdown_figure,
    create_supplier_isolated_breakdown_figure,
    create_tax_isolated_breakdown_figure,
)
from .financial_isolated_hw import (
    create_battery_isolated_financial_figure,
    create_generator_isolated_financial_figure,
    create_solar_isolated_financial_figure,
)
