"""
Backward-compatibility shim for `views/subtab6_financials_bill_and_hardware.py`.
Canonical implementations live in `ui_sandbox/Combined_sandbox/ui/tabs/financials/`.
"""

from ..ui.tabs.financials import (
    BILL_MODE_OPTIONS,
    _apply_pending_fin_widget_sync,
    _bill_mode_label_for_cfg,
    _build_dso_tou_editor_df,
    _queue_fin_cfg_widget_sync,
    _render_subtab6_1_bill_setup_controls,
    _render_subtab6_1_grid_tariffs,
)

__all__ = [
    "BILL_MODE_OPTIONS",
    "_bill_mode_label_for_cfg",
    "_queue_fin_cfg_widget_sync",
    "_apply_pending_fin_widget_sync",
    "_build_dso_tou_editor_df",
    "_render_subtab6_1_bill_setup_controls",
    "_render_subtab6_1_grid_tariffs",
]
