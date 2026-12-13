"""
Backward-compatibility shim for `views/subtab6_isolated_pillars.py`.
Canonical implementations live in `ui_sandbox/Combined_sandbox/ui/tabs/financials/`.
"""

from ..ui.tabs.financials import (
    _curr_prefix,
    _fmt_curr,
    _get_curr_code,
    _render_isolated_pillar_deep_dive_fragment,
    _render_master_cost_equation_bar,
    _render_monthly_grid_bill_progression_fragment,
    _render_sub_ledger_html,
    _rename_df_currency_cols,
)

__all__ = [
    "_get_curr_code",
    "_curr_prefix",
    "_fmt_curr",
    "_rename_df_currency_cols",
    "_render_master_cost_equation_bar",
    "_render_sub_ledger_html",
    "_render_monthly_grid_bill_progression_fragment",
    "_render_isolated_pillar_deep_dive_fragment",
]
