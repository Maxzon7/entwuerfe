"""
Subtab 6: Financials package (`ui_sandbox/Combined_sandbox/ui/tabs/financials/`).
"""

from .bill_setup import _render_subtab6_1_bill_setup_controls
from .component_economics import _render_isolated_component_economics_fragment
from .executive_overview import _render_subtab6_3_executive_overview
from .grid_tariffs import _render_subtab6_1_grid_tariffs
from .hardware_costs import _render_subtab6_2_hardware_costs
from .hardware_costs_sections import _render_subtab6_2_currency_guard
from .isolated_pillars import (
    _render_isolated_pillar_deep_dive_fragment,
    _render_monthly_grid_bill_progression_fragment,
)
from .pdf_and_charts import (
    _render_cashflow_table_expander_fragment,
    _render_financial_chart_gallery_fragment,
    _render_pdf_export_fragment,
)
from .pillar_helpers import (
    _curr_prefix,
    _fmt_curr,
    _get_curr_code,
    _render_master_cost_equation_bar,
    _render_sub_ledger_html,
    _rename_df_currency_cols,
)
from .tariff_state import (
    BILL_MODE_OPTIONS,
    _apply_pending_fin_widget_sync,
    _bill_mode_label_for_cfg,
    _build_dso_tou_editor_df,
    _queue_fin_cfg_widget_sync,
)
from .view import (
    _render_subtab6_supply_mix_bridge_fragment,
    render_subtab6_financials,
)

__all__ = [
    "BILL_MODE_OPTIONS",
    "_bill_mode_label_for_cfg",
    "_queue_fin_cfg_widget_sync",
    "_apply_pending_fin_widget_sync",
    "_build_dso_tou_editor_df",
    "_render_subtab6_1_bill_setup_controls",
    "_render_subtab6_1_grid_tariffs",
    "_render_subtab6_2_currency_guard",
    "_render_subtab6_2_hardware_costs",
    "_render_isolated_component_economics_fragment",
    "_render_subtab6_3_executive_overview",
    "_render_financial_chart_gallery_fragment",
    "_render_cashflow_table_expander_fragment",
    "_render_pdf_export_fragment",
    "_render_subtab6_supply_mix_bridge_fragment",
    "_render_monthly_grid_bill_progression_fragment",
    "_render_isolated_pillar_deep_dive_fragment",
    "_get_curr_code",
    "_curr_prefix",
    "_fmt_curr",
    "_rename_df_currency_cols",
    "_render_master_cost_equation_bar",
    "_render_sub_ledger_html",
    "render_subtab6_financials",
]
