"""
Isolated grid contract-pillar Plotly charts (DSO Network, Energy Supplier, Metering & Taxes)
(`ui_sandbox/Combined_sandbox/charts/financial_isolated_grid.py`).
"""

import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from ..domain.formatting import get_plotly_separators
from ..domain.models import CombinedSimulationResult
from .financial_annual import _resolve_chart_currency


def create_dso_isolated_breakdown_figure(
    sim_res: CombinedSimulationResult,
    height: int = 360,
) -> go.Figure:
    """
    Creates a 2-panel isolated Grid Operator (DSO) contract visual:
      - Left: Stacked annual DSO cost breakdown (Current vs. With System)
      - Right: 12-month DSO bill comparison with monthly grid peak demand (kW)
    """
    fk = sim_res.financial_kpis
    d_df = getattr(sim_res, "dso_monthly_df", pd.DataFrame())
    if fk is None or d_df is None or d_df.empty:
        return go.Figure()

    curr, curr_sym, _ = _resolve_chart_currency(sim_res)

    fig = make_subplots(
        rows=1,
        cols=2,
        column_widths=[0.36, 0.64],
        horizontal_spacing=0.09,
        specs=[[{"type": "bar"}, {"secondary_y": True}]],
        subplot_titles=(
            f"Annual DSO Cost Structure ({curr}/yr)",
            f"12-Month DSO Contract Bill ({curr}) & Peak (kW)",
        ),
    )

    x_cats = ["Current", "With System"]
    segments = [
        ("Fixed Connection & Transport", [fk.baseline_dso_fixed_eur, fk.combined_dso_fixed_eur], "#64748B"),
        ("Booked Capacity Fee", [fk.baseline_dso_capacity_eur, fk.combined_dso_capacity_eur], "#0EA5E9"),
        ("Monthly Peak Demand Fee", [fk.baseline_dso_peak_eur, fk.combined_dso_peak_eur], "#F59E0B"),
        ("Grid Transport Volume", [fk.baseline_dso_transport_eur, fk.combined_dso_transport_eur], "#6366F1"),
        ("Overload Penalty", [fk.baseline_penalty_cost_eur, fk.combined_grid_penalty_cost_eur], "#EF4444"),
    ]
    if fk.baseline_dso_transformer_rent_eur > 0.0:
        segments.append(
            ("Transformer Rental", [fk.baseline_dso_transformer_rent_eur, fk.combined_dso_transformer_rent_eur], "#A855F7")
        )
    if abs(fk.baseline_dso_regulatory_adj_eur) > 0.0 or abs(fk.combined_dso_regulatory_adj_eur) > 0.0:
        segments.append(
            ("Regulatory Adjustments", [fk.baseline_dso_regulatory_adj_eur, fk.combined_dso_regulatory_adj_eur], "#EC4899")
        )

    cum_base = [0.0, 0.0]
    for label, vals, color in segments:
        fig.add_trace(
            go.Bar(
                name=label,
                x=x_cats,
                y=vals,
                base=list(cum_base),
                offsetgroup="dso_annual_stack",
                marker_color=color,
                hovertemplate=f"%{{x}}<br>{label}: {curr_sym}%{{y:,.0f}}/yr<extra></extra>",
            ),
            row=1,
            col=1,
        )
        cum_base[0] += float(vals[0])
        cum_base[1] += float(vals[1])

    months = d_df["Month"].tolist()
    fig.add_trace(
        go.Bar(
            name=f"DSO Current ({curr})",
            x=months,
            y=d_df["DSO Current (€)"].tolist(),
            offsetgroup="dso_mo_curr",
            marker_color="#F87171",
            hovertemplate=f"%{{x}}<br>DSO Current: {curr_sym}%{{y:,.0f}}<extra></extra>",
        ),
        row=1,
        col=2,
        secondary_y=False,
    )
    fig.add_trace(
        go.Bar(
            name=f"DSO With System ({curr})",
            x=months,
            y=d_df["DSO With System (€)"].tolist(),
            offsetgroup="dso_mo_sys",
            marker_color="#38BDF8",
            hovertemplate=f"%{{x}}<br>DSO With System: {curr_sym}%{{y:,.0f}}<extra></extra>",
        ),
        row=1,
        col=2,
        secondary_y=False,
    )
    fig.add_trace(
        go.Scatter(
            name="Grid Peak With System (kW)",
            x=months,
            y=d_df["With System Peak (kW)"].tolist(),
            mode="lines+markers",
            line=dict(color="#22C55E", width=2.2),
            marker=dict(size=6, color="#22C55E"),
            hovertemplate="%{x}<br>With System Peak: %{y:,.1f} kW<extra></extra>",
        ),
        row=1,
        col=2,
        secondary_y=True,
    )
    fig.add_trace(
        go.Scatter(
            name="Current Peak (kW)",
            x=months,
            y=d_df["Current Peak (kW)"].tolist(),
            mode="lines",
            line=dict(color="rgba(248, 113, 113, 0.55)", width=1.6, dash="dot"),
            hovertemplate="%{x}<br>Current Peak: %{y:,.1f} kW<extra></extra>",
        ),
        row=1,
        col=2,
        secondary_y=True,
    )

    fig.update_layout(
        barmode="group",
        template="plotly_dark",
        separators=get_plotly_separators(),
        height=height,
        margin=dict(l=45, r=45, t=65, b=70),
        paper_bgcolor="rgba(15, 23, 42, 0.0)",
        plot_bgcolor="rgba(15, 23, 42, 0.45)",
        legend=dict(
            orientation="h",
            yanchor="top",
            y=-0.22,
            xanchor="center",
            x=0.5,
            bgcolor="rgba(0,0,0,0)",
            font=dict(size=10),
        ),
        hovermode="x unified",
    )
    fig.update_yaxes(title_text=f"Annual DSO Cost ({curr})", row=1, col=1, gridcolor="rgba(148, 163, 184, 0.12)", rangemode="tozero")
    fig.update_yaxes(title_text=f"Monthly DSO Cost ({curr})", row=1, col=2, secondary_y=False, gridcolor="rgba(148, 163, 184, 0.12)", rangemode="tozero")
    fig.update_yaxes(title_text="Peak Demand (kW)", row=1, col=2, secondary_y=True, showgrid=False, rangemode="tozero")
    return fig


def create_supplier_isolated_breakdown_figure(
    sim_res: CombinedSimulationResult,
    height: int = 340,
) -> go.Figure:
    """
    Creates the isolated 12-month Energy Supplier contract chart (Current vs. With System cost & MWh).
    """
    s_df = getattr(sim_res, "supplier_monthly_df", pd.DataFrame())
    if s_df is None or s_df.empty:
        return go.Figure()

    curr, curr_sym, _ = _resolve_chart_currency(sim_res)
    months = s_df["Month"].tolist()
    fig = make_subplots(specs=[[{"secondary_y": True}]])
    fig.add_trace(
        go.Bar(
            name=f"Supplier Current ({curr})",
            x=months,
            y=s_df["Supplier Current (€)"].tolist(),
            marker_color="#F87171",
            hovertemplate=f"%{{x}}<br>Current Supplier Bill: {curr_sym}%{{y:,.0f}}<extra></extra>",
        ),
        secondary_y=False,
    )
    fig.add_trace(
        go.Bar(
            name=f"Supplier With System ({curr})",
            x=months,
            y=s_df["Supplier With System (€)"].tolist(),
            marker_color="#3B82F6",
            hovertemplate=f"%{{x}}<br>With System Supplier Bill: {curr_sym}%{{y:,.0f}}<extra></extra>",
        ),
        secondary_y=False,
    )
    fig.add_trace(
        go.Scatter(
            name="Grid Import (MWh)",
            x=months,
            y=[v / 1000.0 for v in s_df["Grid Import (kWh)"].tolist()],
            mode="lines+markers",
            line=dict(color="#22C55E", width=2.2),
            marker=dict(size=6, color="#22C55E"),
            hovertemplate="%{x}<br>Grid Import: %{y:,.1f} MWh<extra></extra>",
        ),
        secondary_y=True,
    )
    fig.update_layout(
        barmode="group",
        template="plotly_dark",
        separators=get_plotly_separators(),
        height=height,
        margin=dict(l=45, r=45, t=60, b=40),
        paper_bgcolor="rgba(15, 23, 42, 0.0)",
        plot_bgcolor="rgba(15, 23, 42, 0.45)",
        title=dict(
            text=f"Isolated Energy Supplier Contract: Monthly Bill ({curr}) & Import Volume (MWh)",
            font=dict(size=14, color="#F8FAFC"),
            x=0.0,
        ),
        yaxis=dict(title=f"Supplier Cost ({curr}/mo)", gridcolor="rgba(148, 163, 184, 0.12)", rangemode="tozero"),
        yaxis2=dict(title="Grid Import (MWh)", overlaying="y", side="right", showgrid=False, rangemode="tozero"),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1.0, bgcolor="rgba(0,0,0,0)", font=dict(size=11)),
        hovermode="x unified",
    )
    return fig


def create_tax_isolated_breakdown_figure(
    sim_res: CombinedSimulationResult,
    height: int = 330,
) -> go.Figure:
    """
    Isolated Metering & Statutory Taxes chart comparing Current vs. With System
    monthly Metering, Net Energy Tax, Surcharge, and VAT.
    """
    df = getattr(sim_res, "tax_monthly_df", pd.DataFrame())
    fig = go.Figure()
    if df is None or df.empty:
        fig.update_layout(template="plotly_dark", separators=get_plotly_separators(), height=height, title="No Metering & Tax Data Available")
        return fig

    curr, curr_sym, _ = _resolve_chart_currency(sim_res)
    months = df["Month"].tolist()
    fig.add_trace(
        go.Bar(
            name=f"Current Metering & Taxes ({curr})",
            x=months,
            y=df["Tax & Metering Current (€)"].tolist(),
            marker_color="rgba(248, 113, 113, 0.65)",
            offsetgroup="curr_tax",
            hovertemplate=f"%{{x}}<br>Current: {curr_sym}%{{y:,.0f}}<extra></extra>",
        )
    )
    fig.add_trace(
        go.Bar(
            name=f"With System: Metering ({curr})",
            x=months,
            y=df["Metering (€)"].tolist(),
            marker_color="#94A3B8",
            offsetgroup="sys_tax_stack",
            hovertemplate=f"%{{x}}<br>Metering: {curr_sym}%{{y:,.0f}}<extra></extra>",
        )
    )
    net_tax_after_credit = [
        float(g) + float(c)
        for g, c in zip(df["Energy Tax Gross (€)"].tolist(), df["Tax Credit (-€)"].tolist())
    ]
    fig.add_trace(
        go.Bar(
            name=f"With System: Net Energy Tax ({curr})",
            x=months,
            y=net_tax_after_credit,
            base=df["Metering (€)"].tolist(),
            marker_color="#F59E0B",
            offsetgroup="sys_tax_stack",
            hovertemplate=f"%{{x}}<br>Net Energy Tax: {curr_sym}%{{y:,.0f}}<extra></extra>",
        )
    )
    base_surcharge = [float(m) + float(nt) for m, nt in zip(df["Metering (€)"].tolist(), net_tax_after_credit)]
    fig.add_trace(
        go.Bar(
            name=f"With System: Surcharge & VAT ({curr})",
            x=months,
            y=[float(s) + float(v) for s, v in zip(df["Tax Surcharge (€)"].tolist(), df["VAT With System (€)"].tolist())],
            base=base_surcharge,
            marker_color="#38BDF8",
            offsetgroup="sys_tax_stack",
            hovertemplate=f"%{{x}}<br>Surcharge & VAT: {curr_sym}%{{y:,.0f}}<extra></extra>",
        )
    )
    fig.update_layout(
        barmode="group",
        template="plotly_dark",
        separators=get_plotly_separators(),
        height=height,
        margin=dict(l=45, r=25, t=60, b=40),
        paper_bgcolor="rgba(15, 23, 42, 0.0)",
        plot_bgcolor="rgba(15, 23, 42, 0.45)",
        title=dict(text=f"Isolated Metering & Taxes: Monthly Breakdown ({curr}/month)", font=dict(size=14, color="#F8FAFC"), x=0.0),
        yaxis=dict(title=f"Monthly Cost ({curr})", gridcolor="rgba(148, 163, 184, 0.12)"),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1.0, bgcolor="rgba(0,0,0,0)", font=dict(size=10)),
        hovermode="x unified",
    )
    return fig
