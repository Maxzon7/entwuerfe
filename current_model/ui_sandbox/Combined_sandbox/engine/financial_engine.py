"""
Backward-compatibility shim for `engine/financial_engine.py`.
Canonical definitions now live in `ui_sandbox/Combined_sandbox/simulation/finance/`.
"""

from ..simulation.finance.evaluator import evaluate_combined_financials  # noqa: F401
from ..simulation.finance.monthly_arrays import _calculate_irr  # noqa: F401
