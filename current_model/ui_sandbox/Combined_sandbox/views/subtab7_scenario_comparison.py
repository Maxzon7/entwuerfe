"""
Backward-compatibility shim for `views/subtab7_scenario_comparison.py`.
Canonical Scenario Comparison tab UI now lives in
`ui_sandbox/Combined_sandbox/ui/tabs/scenario_comparison/`.
"""

from ..ui.tabs.scenario_comparison import (
    _apply_snapshot_to_live_editor,
    _build_supply_mix_mini_df,
    _hardware_badge,
    _highlight_delta_color,
    _render_ab_chart_gallery_fragment,
    _render_comparison_ledger,
    _render_executive_winner_and_kpis,
    _render_financial_tabs,
    _render_power_flow_lazy_fragment,
    _render_scenario_scorecard_column,
    _render_side_by_side_charts,
    _render_supply_mix_tab,
    render_subtab7_scenario_comparison,
)

__all__ = [
    "_hardware_badge",
    "_apply_snapshot_to_live_editor",
    "_render_scenario_scorecard_column",
    "_render_executive_winner_and_kpis",
    "_build_supply_mix_mini_df",
    "_render_side_by_side_charts",
    "_render_supply_mix_tab",
    "_render_financial_tabs",
    "_render_power_flow_lazy_fragment",
    "_render_ab_chart_gallery_fragment",
    "_highlight_delta_color",
    "_render_comparison_ledger",
    "render_subtab7_scenario_comparison",
]
