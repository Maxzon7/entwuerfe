"""
Backward-compatibility shim for `views/subtab6_financials_overview.py`.
Canonical implementations live in `ui_sandbox/Combined_sandbox/ui/tabs/financials/`.
"""

from ..ui.tabs.financials import (
    _render_cashflow_table_expander_fragment,
    _render_financial_chart_gallery_fragment,
    _render_pdf_export_fragment,
    _render_subtab6_3_executive_overview,
    _render_subtab6_supply_mix_bridge_fragment,
    render_subtab6_financials,
)

__all__ = [
    "_render_financial_chart_gallery_fragment",
    "_render_cashflow_table_expander_fragment",
    "_render_pdf_export_fragment",
    "_render_subtab6_3_executive_overview",
    "_render_subtab6_supply_mix_bridge_fragment",
    "render_subtab6_financials",
]
