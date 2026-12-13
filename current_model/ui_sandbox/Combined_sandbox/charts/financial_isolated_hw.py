"""
Standalone hardware financial value vs. OPEX Plotly charts (Solar, Battery, Generator)
(`ui_sandbox/Combined_sandbox/charts/financial_isolated_hw.py`).
"""

import pandas as pd
import plotly.graph_objects as go

from ..domain.formatting import get_plotly_separators
from ..domain.models import CombinedSimulationResult
from .financial_annual import _resolve_chart_currency


def create_solar_isolated_financial_figure(
    sim_res: CombinedSimulationResult,
    height: int = 330,
) -> go.Figure:
    """
    Creates the isolated 12-month Solar PV financial value vs. O&M chart.
    """
    df = getattr(sim_res, "solar_fin_monthly_df", pd.DataFrame())
    if df is None or df.empty:
        return go.Figure()

    curr, curr_sym, _ = _resolve_chart_currency(sim_res)
    months = df["Month"].tolist()
    fig = go.Figure()
    fig.add_trace(
        go.Bar(
            name=f"Direct Grid Savings ({curr})",
            x=months,
            y=df["Direct Savings (€)"].tolist(),
            marker_color="#FACC15",
            hovertemplate=f"%{{x}}<br>Direct Savings: {curr_sym}%{{y:,.0f}}<extra></extra>",
        )
    )
    fig.add_trace(
        go.Bar(
            name=f"Battery-Shift Solar Value ({curr})",
            x=months,
            y=df["Battery-Shift Value (€)"].tolist(),
            marker_color="#22C55E",
            hovertemplate=f"%{{x}}<br>Battery-Shift Value: {curr_sym}%{{y:,.0f}}<extra></extra>",
        )
    )
    fig.add_trace(
        go.Bar(
            name=f"Export Revenue ({curr})",
            x=months,
            y=df["Export Revenue (€)"].tolist(),
            marker_color="#38BDF8",
            hovertemplate=f"%{{x}}<br>Export Revenue: {curr_sym}%{{y:,.0f}}<extra></extra>",
        )
    )
    fig.add_trace(
        go.Bar(
            name=f"Solar O&M Cost (-{curr})",
            x=months,
            y=[-float(v) for v in df["Solar O&M (€)"].tolist()],
            marker_color="#EF4444",
            hovertemplate=f"%{{x}}<br>Solar O&M: {curr_sym}%{{y:,.0f}}<extra></extra>",
        )
    )
    fig.add_trace(
        go.Scatter(
            name=f"Net Solar Benefit ({curr})",
            x=months,
            y=df["Net Solar Benefit (€)"].tolist(),
            mode="lines+markers",
            line=dict(color="#F8FAFC", width=2.3),
            marker=dict(size=6, color="#F8FAFC"),
            hovertemplate=f"%{{x}}<br>Net Solar Benefit: {curr_sym}%{{y:,.0f}}<extra></extra>",
        )
    )
    fig.update_layout(
        barmode="relative",
        template="plotly_dark",
        separators=get_plotly_separators(),
        height=height,
        margin=dict(l=45, r=25, t=60, b=40),
        paper_bgcolor="rgba(15, 23, 42, 0.0)",
        plot_bgcolor="rgba(15, 23, 42, 0.45)",
        title=dict(text=f"Isolated Solar Economics: Monthly Value vs. O&M ({curr}/month)", font=dict(size=14, color="#F8FAFC"), x=0.0),
        yaxis=dict(title=f"Monthly Value / Cost ({curr})", gridcolor="rgba(148, 163, 184, 0.12)", zeroline=True, zerolinecolor="rgba(248, 250, 252, 0.35)"),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1.0, bgcolor="rgba(0,0,0,0)", font=dict(size=10)),
        hovermode="x unified",
    )
    return fig


def create_battery_isolated_financial_figure(
    sim_res: CombinedSimulationResult,
    height: int = 330,
) -> go.Figure:
    """
    Creates the isolated 12-month Battery (BESS) financial value vs. charging & O&M chart.
    """
    df = getattr(sim_res, "battery_fin_monthly_df", pd.DataFrame())
    if df is None or df.empty:
        return go.Figure()

    curr, curr_sym, _ = _resolve_chart_currency(sim_res)
    months = df["Month"].tolist()
    fig = go.Figure()
    fig.add_trace(
        go.Bar(
            name=f"DSO Peak & Penalty Savings ({curr})",
            x=months,
            y=df["DSO Peak & Penalty Savings (€)"].tolist(),
            marker_color="#10B981",
            hovertemplate=f"%{{x}}<br>DSO Peak & Penalty Savings: {curr_sym}%{{y:,.0f}}<extra></extra>",
        )
    )
    fig.add_trace(
        go.Bar(
            name=f"Solar Shift Value ({curr})",
            x=months,
            y=df["Solar Shift Value (€)"].tolist(),
            marker_color="#FACC15",
            hovertemplate=f"%{{x}}<br>Solar Shift Value: {curr_sym}%{{y:,.0f}}<extra></extra>",
        )
    )
    fig.add_trace(
        go.Bar(
            name=f"Grid Charging Cost (-{curr})",
            x=months,
            y=[-float(v) for v in df["Grid Charging Cost (€)"].tolist()],
            marker_color="#F59E0B",
            hovertemplate=f"%{{x}}<br>Grid Charging Cost: {curr_sym}%{{y:,.0f}}<extra></extra>",
        )
    )
    fig.add_trace(
        go.Bar(
            name=f"Battery O&M Cost (-{curr})",
            x=months,
            y=[-float(v) for v in df["Battery O&M (€)"].tolist()],
            marker_color="#EF4444",
            hovertemplate=f"%{{x}}<br>Battery O&M: {curr_sym}%{{y:,.0f}}<extra></extra>",
        )
    )
    fig.add_trace(
        go.Scatter(
            name=f"Net Battery Benefit ({curr})",
            x=months,
            y=df["Net Battery Benefit (€)"].tolist(),
            mode="lines+markers",
            line=dict(color="#F8FAFC", width=2.3),
            marker=dict(size=6, color="#F8FAFC"),
            hovertemplate=f"%{{x}}<br>Net Battery Benefit: {curr_sym}%{{y:,.0f}}<extra></extra>",
        )
    )
    fig.update_layout(
        barmode="relative",
        template="plotly_dark",
        separators=get_plotly_separators(),
        height=height,
        margin=dict(l=45, r=25, t=60, b=40),
        paper_bgcolor="rgba(15, 23, 42, 0.0)",
        plot_bgcolor="rgba(15, 23, 42, 0.45)",
        title=dict(text=f"Isolated Battery Economics: Monthly Value vs. O&M & Grid Charging ({curr}/month)", font=dict(size=14, color="#F8FAFC"), x=0.0),
        yaxis=dict(title=f"Monthly Value / Cost ({curr})", gridcolor="rgba(148, 163, 184, 0.12)", zeroline=True, zerolinecolor="rgba(248, 250, 252, 0.35)"),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1.0, bgcolor="rgba(0,0,0,0)", font=dict(size=10)),
        hovermode="x unified",
    )
    return fig


def create_generator_isolated_financial_figure(
    sim_res: CombinedSimulationResult,
    height: int = 330,
) -> go.Figure:
    """
    Creates the isolated 12-month Backup Generator financial value vs. fuel, service & rental chart.
    """
    df = getattr(sim_res, "generator_fin_monthly_df", pd.DataFrame())
    if df is None or df.empty:
        return go.Figure()

    curr, curr_sym, _ = _resolve_chart_currency(sim_res)
    months = df["Month"].tolist()
    fig = go.Figure()
    fig.add_trace(
        go.Bar(
            name=f"Avoided DSO Value ({curr})",
            x=months,
            y=df["Avoided DSO Value (€)"].tolist(),
            marker_color="#22C55E",
            hovertemplate=f"%{{x}}<br>Avoided DSO Value: {curr_sym}%{{y:,.0f}}<extra></extra>",
        )
    )
    fig.add_trace(
        go.Bar(
            name=f"Fuel & Service (-{curr})",
            x=months,
            y=[-float(v) for v in df["Fuel & Service (€)"].tolist()],
            marker_color="#F97316",
            hovertemplate=f"%{{x}}<br>Fuel & Service: {curr_sym}%{{y:,.0f}}<extra></extra>",
        )
    )
    fig.add_trace(
        go.Bar(
            name=f"Rental Cost (-{curr})",
            x=months,
            y=[-float(v) for v in df["Rental (€)"].tolist()],
            marker_color="#EF4444",
            hovertemplate=f"%{{x}}<br>Rental Cost: {curr_sym}%{{y:,.0f}}<extra></extra>",
        )
    )
    fig.add_trace(
        go.Scatter(
            name=f"Net Generator Impact ({curr})",
            x=months,
            y=df["Net Generator Impact (€)"].tolist(),
            mode="lines+markers",
            line=dict(color="#F8FAFC", width=2.3),
            marker=dict(size=6, color="#F8FAFC"),
            hovertemplate=f"%{{x}}<br>Net Generator Impact: {curr_sym}%{{y:,.0f}}<extra></extra>",
        )
    )
    fig.update_layout(
        barmode="relative",
        template="plotly_dark",
        separators=get_plotly_separators(),
        height=height,
        margin=dict(l=45, r=25, t=60, b=40),
        paper_bgcolor="rgba(15, 23, 42, 0.0)",
        plot_bgcolor="rgba(15, 23, 42, 0.45)",
        title=dict(text=f"Isolated Generator Economics: Avoided Peak Value vs. Fuel & Service ({curr}/month)", font=dict(size=14, color="#F8FAFC"), x=0.0),
        yaxis=dict(title=f"Monthly Value / Cost ({curr})", gridcolor="rgba(148, 163, 184, 0.12)", zeroline=True, zerolinecolor="rgba(248, 250, 252, 0.35)"),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1.0, bgcolor="rgba(0,0,0,0)", font=dict(size=10)),
        hovermode="x unified",
    )
    return fig
