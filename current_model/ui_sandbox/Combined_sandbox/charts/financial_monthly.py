"""
12-Month seasonal financial cashflow and grid bill progression Plotly figures
(`ui_sandbox/Combined_sandbox/charts/financial_monthly.py`).
"""

import plotly.graph_objects as go
from plotly.subplots import make_subplots

from ..domain.formatting import get_plotly_separators
from ..domain.models import CombinedSimulationResult
from .financial_annual import _resolve_chart_currency


def create_financial_monthly_cashflow_figure(
    sim_res: CombinedSimulationResult,
) -> go.Figure:
    """
    Creates the 12-Month Seasonal Financial Cashflow Chart,
    comparing monthly Current situation bills vs. Combined system OPEX,
    with an overlaid line for monthly net savings.
    """
    m_df = sim_res.monthly_cost_df
    if m_df.empty:
        return go.Figure()

    _, curr_sym, c_lbl = _resolve_chart_currency(sim_res)
    months = m_df["Month"].tolist()
    base_bills = m_df["Current situation Total (€)"].tolist()
    comb_opex = m_df["Combined System Total OPEX (€)"].tolist()
    m_savings = m_df["Monthly Savings (€)"].tolist()

    fig = make_subplots(specs=[[{"secondary_y": True}]])

    fig.add_trace(
        go.Bar(
            x=months,
            y=base_bills,
            name=f"Current situation Bill ({c_lbl})",
            marker_color="#F87171",
            hovertemplate=f"%{{x}}<br>Current situation: {curr_sym}%{{y:,.0f}}<extra></extra>",
        ),
        secondary_y=False,
    )

    fig.add_trace(
        go.Bar(
            x=months,
            y=comb_opex,
            name=f"Combined System OPEX ({c_lbl})",
            marker_color="#38BDF8",
            hovertemplate=f"%{{x}}<br>Combined System: {curr_sym}%{{y:,.0f}}<extra></extra>",
        ),
        secondary_y=False,
    )

    fig.add_trace(
        go.Scatter(
            x=months,
            y=m_savings,
            mode="lines+markers",
            name=f"Monthly Net Savings ({c_lbl})",
            line=dict(color="#22C55E", width=2.4),
            marker=dict(size=7, color="#22C55E"),
            hovertemplate=f"%{{x}}<br>Monthly Savings: {curr_sym}%{{y:,.0f}}<extra></extra>",
        ),
        secondary_y=True,
    )

    fig.update_layout(
        barmode="group",
        template="plotly_dark",
        separators=get_plotly_separators(),
        height=430,
        margin=dict(l=55, r=55, t=75, b=45),
        paper_bgcolor="rgba(15, 23, 42, 0.0)",
        plot_bgcolor="rgba(15, 23, 42, 0.45)",
        title=dict(
            text=f"Monthly Costs & Net Savings ({c_lbl}/month)",
            font=dict(size=15, color="#F8FAFC"),
            x=0.0,
        ),
        yaxis=dict(
            title=f"Monthly Expense ({c_lbl}/month)",
            gridcolor="rgba(148, 163, 184, 0.12)",
            rangemode="tozero",
        ),
        yaxis2=dict(
            title=f"Monthly Savings ({c_lbl}/month)",
            gridcolor="rgba(0,0,0,0)",
            overlaying="y",
            side="right",
            showgrid=False,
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


def create_monthly_grid_bill_progression_figure(
    sim_res: CombinedSimulationResult,
    view_mode: str = "Combined System Bill",
) -> go.Figure:
    """
    Creates the 12-Month Grid & Electricity Bill Progression Chart (inspired by
    Currentsituation_sandbox), decomposing monthly utility charges across cost drivers.
    Supports:
      - "Combined System Bill": Stacked bars by tariff driver + Total Grid Bill line
      - "Current Situation Bill": Stacked baseline utility charges + Total Bill line
      - "Monthly Bill Comparison": Side-by-side grid bill bars + savings trajectory
    """
    m_df = sim_res.monthly_cost_df
    if m_df is None or m_df.empty:
        return go.Figure()

    _, curr_sym, c_lbl = _resolve_chart_currency(sim_res)
    months = m_df["Month"].tolist()

    if view_mode == "Monthly Bill Comparison":
        base_bills = m_df["Current situation Total (€)"].tolist()
        comb_grid_bills = [
            float(r["Combined Grid Energy & Taxes (€)"])
            + float(r["Combined Network & Standing (€)"])
            + float(r["Combined Overload Penalty (€)"])
            for _, r in m_df.iterrows()
        ]
        grid_savings = [b - c for b, c in zip(base_bills, comb_grid_bills)]

        fig = make_subplots(specs=[[{"secondary_y": True}]])
        fig.add_trace(
            go.Bar(
                x=months,
                y=base_bills,
                name=f"Current Situation Grid Bill ({c_lbl})",
                marker_color="#F87171",
                hovertemplate=f"%{{x}}<br>Current Bill: {curr_sym}%{{y:,.0f}}<extra></extra>",
            ),
            secondary_y=False,
        )
        fig.add_trace(
            go.Bar(
                x=months,
                y=comb_grid_bills,
                name=f"With System Grid Bill ({c_lbl})",
                marker_color="#38BDF8",
                hovertemplate=f"%{{x}}<br>With System Grid Bill: {curr_sym}%{{y:,.0f}}<extra></extra>",
            ),
            secondary_y=False,
        )
        fig.add_trace(
            go.Scatter(
                x=months,
                y=grid_savings,
                mode="lines+markers",
                name=f"Gross Monthly Grid Savings ({c_lbl})",
                line=dict(color="#22C55E", width=2.4),
                marker=dict(size=7, color="#22C55E"),
                hovertemplate=f"%{{x}}<br>Grid Bill Savings: {curr_sym}%{{y:,.0f}}<extra></extra>",
            ),
            secondary_y=True,
        )
        fig.update_layout(
            barmode="group",
            template="plotly_dark",
            separators=get_plotly_separators(),
            height=380,
            margin=dict(l=50, r=50, t=70, b=40),
            paper_bgcolor="rgba(15, 23, 42, 0.0)",
            plot_bgcolor="rgba(15, 23, 42, 0.45)",
            title=dict(
                text=f"Monthly Electricity Bill Comparison ({c_lbl}/month)",
                font=dict(size=14, color="#F8FAFC"),
                x=0.0,
            ),
            yaxis=dict(title=f"Monthly Bill ({c_lbl})", gridcolor="rgba(148, 163, 184, 0.12)", rangemode="tozero"),
            yaxis2=dict(title=f"Grid Bill Savings ({c_lbl})", gridcolor="rgba(0,0,0,0)", overlaying="y", side="right", showgrid=False),
            legend=dict(orientation="h", yanchor="bottom", y=1.04, xanchor="left", x=0.0, bgcolor="rgba(0,0,0,0)", font=dict(size=11)),
            hovermode="x unified",
        )
        return fig

    fig = go.Figure()

    if view_mode == "Current Situation Bill":
        series_defs = [
            (f"Network, Capacity & Standing ({c_lbl})", m_df["Current situation Network & Standing (€)"].tolist(), "#F59E0B"),
            (f"Electricity & Taxes ({c_lbl})", m_df["Current situation Energy & Taxes (€)"].tolist(), "#3B82F6"),
            (f"Overload Penalties ({c_lbl})", m_df["Current situation Overload Penalty (€)"].tolist(), "#EF4444"),
        ]
        total_line = m_df["Current situation Total (€)"].tolist()
        chart_title = f"Monthly Electricity & Grid Cost Progression — Current Situation ({c_lbl}/month)"
    else:
        has_granular = "Combined Booked Capacity (€)" in m_df.columns
        if has_granular:
            series_defs = [
                ("Standing & Metering", m_df["Combined Standing & Metering (€)"].tolist(), "#8B5CF6"),
                ("Booked Grid Capacity", m_df["Combined Booked Capacity (€)"].tolist(), "#F59E0B"),
                ("Measured Peak Demand Fee", m_df["Combined Peak Demand Fee (€)"].tolist(), "#F97316"),
                ("Grid Transport (kWh)", m_df["Combined DSO Transport (€)"].tolist(), "#06B6D4"),
                ("Electricity Supply & Taxes", m_df["Combined Supply & Tax (€)"].tolist(), "#3B82F6"),
                ("Overload Penalties", m_df["Combined Overload Penalty (€)"].tolist(), "#EF4444"),
            ]
        else:
            series_defs = [
                ("Network & Standing", m_df["Combined Network & Standing (€)"].tolist(), "#F59E0B"),
                ("Electricity & Taxes", m_df["Combined Grid Energy & Taxes (€)"].tolist(), "#3B82F6"),
                ("Overload Penalties", m_df["Combined Overload Penalty (€)"].tolist(), "#EF4444"),
            ]
        total_line = [
            float(r["Combined Grid Energy & Taxes (€)"])
            + float(r["Combined Network & Standing (€)"])
            + float(r["Combined Overload Penalty (€)"])
            for _, r in m_df.iterrows()
        ]
        chart_title = f"Monthly Electricity & Grid Cost Progression — Combined System ({c_lbl}/month)"

    for label, vals, color_hex in series_defs:
        if sum(abs(float(v)) for v in vals) > 0.01:
            fig.add_trace(
                go.Bar(
                    x=months,
                    y=vals,
                    name=label,
                    marker_color=color_hex,
                    hovertemplate=f"%{{x}}<br>{label}: {curr_sym}%{{y:,.0f}}<extra></extra>",
                )
            )

    fig.add_trace(
        go.Scatter(
            x=months,
            y=total_line,
            mode="lines+markers",
            name=f"Total Grid Bill ({c_lbl})",
            line=dict(color="#F8FAFC", width=2.2),
            marker=dict(size=6, color="#F8FAFC"),
            hovertemplate=f"%{{x}}<br>Total Grid Bill: {curr_sym}%{{y:,.0f}}<extra></extra>",
        )
    )

    fig.update_layout(
        barmode="stack",
        template="plotly_dark",
        separators=get_plotly_separators(),
        height=380,
        margin=dict(l=50, r=20, t=70, b=40),
        paper_bgcolor="rgba(15, 23, 42, 0.0)",
        plot_bgcolor="rgba(15, 23, 42, 0.45)",
        title=dict(
            text=chart_title,
            font=dict(size=14, color="#F8FAFC"),
            x=0.0,
        ),
        yaxis=dict(
            title=f"Monthly Cost ({c_lbl})",
            gridcolor="rgba(148, 163, 184, 0.12)",
            rangemode="tozero",
        ),
        xaxis=dict(gridcolor="rgba(148, 163, 184, 0.12)"),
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
