"""
Annual 4-Pillar financial cost comparison bar chart and Year-1 waterfall bridge
(`ui_sandbox/Combined_sandbox/charts/financial_annual.py`).
"""

import plotly.graph_objects as go

from ..domain.formatting import fmt_curr, get_plotly_separators
from ..domain.models import CombinedSimulationResult


def _resolve_chart_currency(sim_res: CombinedSimulationResult) -> tuple[str, str, str]:
    """Returns `(curr_code, prefix_symbol, unit_label)` for dynamic Plotly currency formatting."""
    fk = getattr(sim_res, "financial_kpis", None)
    fc = getattr(sim_res, "financial_config", None)
    curr = str(
        getattr(fc, "currency_code", None)
        or getattr(fk, "currency_code", None)
        or "EUR"
    )
    if curr == "EUR":
        return "EUR", "€", "€"
    if curr == "USD":
        return "USD", "$", "USD"
    return curr, f"{curr} ", curr


def create_financial_cost_comparison_figure(
    sim_res: CombinedSimulationResult,
) -> go.Figure:
    """
    Creates the Side-by-Side Annual Cost Comparison Bar Chart for Sub-Tab 6 (Financials),
    comparing `Current situation (Without System)` vs. `Combined system (With System)`
    across the 4 Tariff Pillars and System Operations (O&M, Fuel, Rental).
    """
    fk = sim_res.financial_kpis
    scenarios = ["Current situation (Without System)", "Combined system (With System)"]

    if fk is None:
        return go.Figure()

    _, curr_sym, c_lbl = _resolve_chart_currency(sim_res)

    p1_vals = [fk.baseline_pillar1_supply_eur, fk.combined_pillar1_supply_eur]
    p2_net_vals = [
        max(0.0, fk.baseline_pillar2_dso_eur - fk.baseline_penalty_cost_eur),
        max(0.0, fk.combined_pillar2_dso_eur - fk.combined_grid_penalty_cost_eur),
    ]
    pen_vals = [fk.baseline_penalty_cost_eur, fk.combined_grid_penalty_cost_eur]
    p3_vals = [fk.baseline_pillar3_metering_eur, fk.combined_pillar3_metering_eur]
    p4_vals = [fk.baseline_pillar4_taxes_eur, fk.combined_pillar4_taxes_eur]
    sys_opex_vals = [
        0.0,
        fk.solar_om_eur + fk.battery_om_eur + fk.generator_total_opex_eur,
    ]

    fig = go.Figure()

    fig.add_trace(
        go.Bar(
            name="Pillar 1: Energy Supply",
            x=scenarios,
            y=p1_vals,
            marker_color="#3B82F6",
            hovertemplate=f"%{{x}}<br>Energy Supply: {curr_sym}%{{y:,.0f}}/yr<extra></extra>",
        )
    )
    fig.add_trace(
        go.Bar(
            name="Pillar 2: Grid Network (DSO)",
            x=scenarios,
            y=p2_net_vals,
            marker_color="#0EA5E9",
            hovertemplate=f"%{{x}}<br>Grid Network (DSO): {curr_sym}%{{y:,.0f}}/yr<extra></extra>",
        )
    )
    fig.add_trace(
        go.Bar(
            name="Pillar 2: Overload Penalties",
            x=scenarios,
            y=pen_vals,
            marker_color="#EF4444",
            hovertemplate=f"%{{x}}<br>Overload Penalties: {curr_sym}%{{y:,.0f}}/yr<extra></extra>",
        )
    )
    fig.add_trace(
        go.Bar(
            name="Pillar 3: Metering",
            x=scenarios,
            y=p3_vals,
            marker_color="#A855F7",
            hovertemplate=f"%{{x}}<br>Metering: {curr_sym}%{{y:,.0f}}/yr<extra></extra>",
        )
    )
    fig.add_trace(
        go.Bar(
            name="Pillar 4: Taxes & Levies",
            x=scenarios,
            y=p4_vals,
            marker_color="#F59E0B",
            hovertemplate=f"%{{x}}<br>Taxes & Levies: {curr_sym}%{{y:,.0f}}/yr<extra></extra>",
        )
    )
    fig.add_trace(
        go.Bar(
            name="System O&M, Fuel & Rental",
            x=scenarios,
            y=sys_opex_vals,
            marker_color="#10B981",
            hovertemplate=f"%{{x}}<br>System O&M, Fuel & Rental: {curr_sym}%{{y:,.0f}}/yr<extra></extra>",
        )
    )

    fig.update_layout(
        barmode="stack",
        template="plotly_dark",
        separators=get_plotly_separators(),
        height=420,
        margin=dict(l=55, r=25, t=75, b=45),
        paper_bgcolor="rgba(15, 23, 42, 0.0)",
        plot_bgcolor="rgba(15, 23, 42, 0.45)",
        title=dict(
            text=f"Annual Cost Comparison: Current situation vs. Combined system ({c_lbl}/year)",
            font=dict(size=15, color="#F8FAFC"),
            x=0.0,
        ),
        yaxis=dict(
            title=f"Annual Cost ({c_lbl}/year)",
            gridcolor="rgba(148, 163, 184, 0.12)",
            rangemode="tozero",
        ),
        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=1.04,
            xanchor="left",
            x=0.0,
            bgcolor="rgba(0,0,0,0)",
            font=dict(size=11),
        ),
        hovermode="x unified",
    )

    return fig


def create_financial_waterfall_bridge_figure(
    sim_res: CombinedSimulationResult,
) -> go.Figure:
    """
    Creates the Year-1 Annual Cost Bridge Waterfall chart, decomposing the transition
    from Current situation Bill down to Combined System Net OPEX.
    """
    fk = sim_res.financial_kpis
    if fk is None:
        return go.Figure()

    curr, curr_sym, c_lbl = _resolve_chart_currency(sim_res)

    supply_sav = -(fk.baseline_pillar1_supply_eur - fk.combined_pillar1_supply_eur)
    dso_base_net = max(0.0, fk.baseline_pillar2_dso_eur - fk.baseline_penalty_cost_eur)
    dso_comb_net = max(0.0, fk.combined_pillar2_dso_eur - fk.combined_grid_penalty_cost_eur)
    dso_sav = -(dso_base_net - dso_comb_net)
    pen_sav = -(fk.baseline_penalty_cost_eur - fk.combined_grid_penalty_cost_eur)
    tax_sav = -(fk.baseline_pillar4_taxes_eur - fk.combined_pillar4_taxes_eur)
    export_rev = -fk.solar_export_revenue_eur
    sol_om = fk.solar_om_eur
    bat_om = fk.battery_om_eur
    gen_opex = fk.generator_total_opex_eur

    x_labels = ["Current situation Bill"]
    y_vals = [fk.baseline_total_opex_eur]
    measures = ["absolute"]

    if abs(supply_sav) > 0.5:
        x_labels.append("Supply Savings")
        y_vals.append(supply_sav)
        measures.append("relative")

    if abs(dso_sav) > 0.5:
        x_labels.append("Grid Capacity Savings")
        y_vals.append(dso_sav)
        measures.append("relative")

    if abs(pen_sav) > 0.5:
        x_labels.append("Avoided Penalties")
        y_vals.append(pen_sav)
        measures.append("relative")

    if abs(tax_sav) > 0.5:
        x_labels.append("Tax Reductions")
        y_vals.append(tax_sav)
        measures.append("relative")

    if abs(export_rev) > 0.5:
        x_labels.append("Solar Feed-in Export")
        y_vals.append(export_rev)
        measures.append("relative")

    if sol_om > 0.5:
        x_labels.append("Solar O&M")
        y_vals.append(sol_om)
        measures.append("relative")

    if bat_om > 0.5:
        x_labels.append("Battery O&M")
        y_vals.append(bat_om)
        measures.append("relative")

    if gen_opex > 0.5:
        x_labels.append("Generator OPEX")
        y_vals.append(gen_opex)
        measures.append("relative")

    x_labels.append("Combined System Net OPEX")
    y_vals.append(0.0)
    measures.append("total")

    fig = go.Figure(
        go.Waterfall(
            name="Cost Bridge",
            orientation="v",
            measure=measures,
            x=x_labels,
            y=y_vals,
            textposition="outside",
            text=[fmt_curr(abs(v), curr) if m != "total" else fmt_curr(fk.total_annual_opex_eur, curr) for v, m in zip(y_vals, measures)],
            connector={"line": {"color": "rgba(148, 163, 184, 0.4)"}},
            decreasing={"marker": {"color": "#22C55E"}},
            increasing={"marker": {"color": "#EF4444"}},
            totals={"marker": {"color": "#3B82F6"}},
            hovertemplate=f"%{{x}}<br>Amount: {curr_sym}%{{y:,.0f}}<extra></extra>",
        )
    )

    fig.update_layout(
        template="plotly_dark",
        separators=get_plotly_separators(),
        height=430,
        margin=dict(l=55, r=25, t=75, b=65),
        paper_bgcolor="rgba(15, 23, 42, 0.0)",
        plot_bgcolor="rgba(15, 23, 42, 0.45)",
        title=dict(
            text=f"Year-1 Annual Cost Bridge: Current situation to Combined System ({c_lbl}/year)",
            font=dict(size=15, color="#F8FAFC"),
            x=0.0,
        ),
        yaxis=dict(
            title=f"Annual Cost ({c_lbl}/year)",
            gridcolor="rgba(148, 163, 184, 0.12)",
        ),
        xaxis=dict(
            tickangle=-25,
            gridcolor="rgba(148, 163, 184, 0.12)",
        ),
        hovermode="x unified",
    )

    return fig
