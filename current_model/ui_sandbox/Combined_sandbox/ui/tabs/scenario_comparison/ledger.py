"""
Zone 4 Incremental BWL head-to-head comparison and segmented comparison ledger
(`ui_sandbox/Combined_sandbox/ui/tabs/scenario_comparison/ledger.py`).
"""

from typing import Optional
import streamlit as st

try:
    from ui.common.cards import render_kpi_card
except ImportError:
    from current_model.ui.common.cards import render_kpi_card

from ....domain.formatting import fmt_num
from ....domain.models import CombinedScenarioSnapshot
from ....scenarios import (
    build_ab_comparison_matrix_df,
    build_segmented_comparison_tables,
    compute_incremental_bwl_evaluation,
    format_currency_value,
)
from ..financials.pillar_helpers import _render_sub_ledger_html


def _highlight_delta_color(metric_low: str, delta_txt: str) -> Optional[str]:
    """Determines semantic green/amber/red highlight color for a scenario B vs. A delta."""
    if not (delta_txt.startswith("+") or delta_txt.startswith("-")):
        return None
    is_positive_benefit = any(
        kw in metric_low
        for kw in ("savings", "npv", "irr", "bcr", "export revenue", "autarky", "shaved", "eliminated")
    )
    if is_positive_benefit:
        return "#22C55E" if delta_txt.startswith("+") else "#EF4444"
    is_cost_or_overload = any(
        kw in metric_low
        for kw in ("capex", "cost", "opex", "pillar", "bill", "overload", "tco", "payback", "peak", "runtime", "import", "unused battery value", "lcoe")
    )
    if is_cost_or_overload and not metric_low.startswith("avoided"):
        return "#22C55E" if delta_txt.startswith("-") else "#F59E0B"
    return None


@st.fragment
def _render_comparison_ledger(
    snap_a: Optional[CombinedScenarioSnapshot],
    snap_b: Optional[CombinedScenarioSnapshot],
) -> None:
    """Zone 4: Plain-language upgrade payback summary & collapsible comparison tables."""
    if snap_a is None and snap_b is None:
        return

    tables = build_segmented_comparison_tables(snap_a, snap_b)
    if not tables:
        return

    ref = snap_a if snap_a is not None else snap_b
    assert ref is not None
    curr = str(ref.financial_config.currency_code or "EUR")
    any_fin = "capex_y1_pnl" in tables

    if any_fin:
        bwl_inc = compute_incremental_bwl_evaluation(snap_a, snap_b)
        if bwl_inc is not None:
            inc_curr = bwl_inc["currency_code"]
            high_n = bwl_inc["high_cap_name"]
            low_n = bwl_inc["low_cap_name"]
            d_cap = float(bwl_inc["delta_capex_eur"])
            d_sav = float(bwl_inc["delta_annual_opex_savings_eur"])
            d_tco = float(bwl_inc["delta_tco_15y_savings_eur"])
            never_pb = bool(bwl_inc.get("never_pays_back", d_cap > 0.5 and d_sav <= 1.0))
            if bwl_inc["incremental_payback_years"] is not None:
                inc_pb = f"{fmt_num(bwl_inc['incremental_payback_years'], 1)} yrs"
                pb_sub = "Time for extra savings to repay extra CAPEX"
            elif never_pb:
                inc_pb = "Never"
                pb_sub = f"{low_n[:24]} has lower CAPEX & saves more"
            else:
                inc_pb = "> 15 yrs (N/A)"
                pb_sub = "Extra CAPEX / extra annual savings"
            banner_fn = st.success if bwl_inc["is_upgrade_value_accretive"] else st.info
            with st.container(border=True):
                st.markdown(f"##### :material/balance: Head-to-Head Comparison: {high_n} vs. {low_n}")
                st.caption("Direct comparison between the two saved options (this compares them against each other, not against the Current Situation).")
                banner_fn(f"**{bwl_inc['verdict_title']}** — {bwl_inc['verdict_text']}", icon=":material/insights:")
                m1, m2, m3, m4 = st.columns(4)
                with m1:
                    render_kpi_card(
                        title="CAPEX Difference",
                        value=format_currency_value(d_cap, inc_curr, signed=True),
                        subtext=(
                            f"{high_n[:22]} CAPEX is higher than {low_n[:22]}"
                            if d_cap > 0.5
                            else "Both options have the same CAPEX"
                        ),
                        status="default",
                    )
                with m2:
                    render_kpi_card(
                        title="Annual Savings Difference",
                        value=f"{format_currency_value(d_sav, inc_curr, signed=True)}/yr",
                        subtext=(
                            f"{high_n[:22]} saves more/yr than {low_n[:22]}"
                            if d_sav >= 0.0
                            else f"{high_n[:20]} saves {format_currency_value(abs(d_sav), inc_curr)}/yr less than {low_n[:20]}"
                        ),
                        status="ok" if d_sav > 0 else "alert",
                    )
                with m3:
                    render_kpi_card(
                        title="Incremental Payback Period",
                        value=inc_pb,
                        subtext=pb_sub,
                        status="ok" if (bwl_inc["incremental_payback_years"] is not None and bwl_inc["incremental_payback_years"] <= 10.0) else "default",
                    )
                with m4:
                    winner_n = str(bwl_inc.get("winner_name") or (high_n if d_tco > 0 else low_n))
                    render_kpi_card(
                        title="15-Year Profit Difference",
                        value=format_currency_value(d_tco, inc_curr, signed=True),
                        subtext=f"{winner_n[:22]} ahead by {format_currency_value(abs(d_tco), inc_curr)} (NPV: {format_currency_value(bwl_inc['delta_npv_15y_eur'], inc_curr, signed=True)})",
                        status="ok" if d_tco > 0 else "alert",
                    )

    col_a_hdr = f"Scenario A ({snap_a.name[:22]})" if snap_a else "Scenario A (Empty)"
    col_b_hdr = f"Scenario B ({snap_b.name[:22]})" if snap_b else "Scenario B (Empty)"
    table_keys = ["sizing_rules", "grid_balance", "utilization_dead_cap"]
    if any_fin:
        table_keys.extend(["capex_y1_pnl", "bwl_15y_metrics"])
    keys_to_show = [key for key in table_keys if key in tables]

    with st.container(border=True):
        st.markdown("##### :material/table_chart: Detailed Comparison Tables (Expand as Needed)")

        for t_key in keys_to_show:
            spec = tables[t_key]
            rows_html = []
            for rec in spec["df"].to_dict(orient="records"):
                delta_txt = str(rec["Delta (B vs. A)"])
                rows_html.append({
                    "cells": [
                        str(rec["Metric / KPI"]),
                        str(rec["Current Situation"]),
                        str(rec["Scenario A"]),
                        str(rec["Scenario B"]),
                        delta_txt,
                    ],
                    "highlight": _highlight_delta_color(str(rec["Metric / KPI"]).lower(), delta_txt),
                })
            with st.expander(spec["title"], expanded=False):
                st.markdown(
                    _render_sub_ledger_html(
                        header_title=spec["header_title"],
                        columns=["Metric / KPI", "Current Situation", col_a_hdr, col_b_hdr, "Delta (B vs. A)"],
                        rows=rows_html,
                        footer_cells=spec["footer_cells"],
                        accent_color=spec["accent_color"],
                        is_enabled=True,
                        currency_code=curr,
                        left_aligned_cols=1,
                    ),
                    unsafe_allow_html=True,
                )

        with st.expander(":material/dataset: Copy / Inspect Complete Tabular Matrix", expanded=False):
            st.dataframe(build_ab_comparison_matrix_df(snap_a, snap_b), use_container_width=True, hide_index=True)
