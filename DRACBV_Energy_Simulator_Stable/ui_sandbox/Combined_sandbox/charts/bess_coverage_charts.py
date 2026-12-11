"""
Smart Coverage vs. Capacity Battery Sizing Chart (`charts/bess_coverage_charts.py`).

Interactive Plotly trade-off figure displaying Required Gross Capacity (kWh) and
Remaining Overload (hrs/yr) vs. Target Overload Energy Coverage (%) while Inverter
Power stays fixed at 100% Max Peak Power.
"""

import plotly.graph_objects as go
from plotly.subplots import make_subplots

from ..combined_sandbox_engine import (
    BatteryCoverageCurveResult,
    fmt_num,
    get_plotly_separators,
)


def create_battery_coverage_figure(
    coverage_res: BatteryCoverageCurveResult,
    selected_coverage_pct: float = 90.0,
) -> go.Figure:
    """
    Creates the dark-theme interactive Plotly coverage trade-off curve highlighting the
    user-selected target coverage and recommended sweet spot, with fixed 100% peak power.
    """
    if not coverage_res.has_exceedance or not coverage_res.points:
        fig = go.Figure()
        fig.update_layout(
            template="plotly_dark",
            height=300,
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(15, 23, 42, 0.45)",
            annotations=[
                dict(
                    text="No grid overload detected — coverage trade-off curve is not needed.",
                    x=0.5, y=0.5, xref="paper", yref="paper", showarrow=False,
                    font=dict(color="#94A3B8", size=13),
                )
            ],
        )
        return fig

    x_cov = [p.coverage_pct for p in coverage_res.points]
    y_kwh = [p.gross_kwh for p in coverage_res.points]
    y_hrs = [p.residual_overload_hours for p in coverage_res.points]
    hover_rem_kwh = [fmt_num(p.residual_overload_kwh, 0) for p in coverage_res.points]
    hover_saved = [fmt_num(p.capacity_saved_pct, 1) for p in coverage_res.points]

    fig = make_subplots(specs=[[{"secondary_y": True}]])

    # 1. Primary Trace: Gross Capacity (kWh)
    fig.add_trace(
        go.Scatter(
            x=x_cov,
            y=y_kwh,
            customdata=list(zip(hover_saved, hover_rem_kwh)),
            mode="lines+markers",
            name="Required Gross Capacity (kWh)",
            line=dict(color="#F59E0B", width=3.0),
            marker=dict(size=7, color="#F59E0B"),
            fill="tozeroy",
            fillcolor="rgba(245, 158, 11, 0.16)",
            hovertemplate=(
                "Coverage: <b>%{x:.0f}%</b><br>"
                "Gross Capacity: <b>%{y:,.0f} kWh</b> (Saved: -%{customdata[0]}%)<br>"
                f"Fixed Peak Power: <b>{fmt_num(coverage_res.fixed_power_kw, 1)} kW</b><br>"
                "Remaining Overload: %{customdata[1]} kWh<extra></extra>"
            ),
        ),
        secondary_y=False,
    )

    # 2. Secondary Trace: Remaining Overload Hours (hrs/yr)
    fig.add_trace(
        go.Scatter(
            x=x_cov,
            y=y_hrs,
            mode="lines+markers",
            name="Remaining Overload (hrs/yr)",
            line=dict(color="#F87171", width=2.2, dash="dash"),
            marker=dict(size=6, symbol="diamond", color="#F87171"),
            hovertemplate="Remaining Hours: <b>%{y:,.1f} hrs/yr</b><extra></extra>",
        ),
        secondary_y=True,
    )

    # 3. Recommended Sweet Spot (Green Diamond)
    sweet_pt = coverage_res.interpolate(coverage_res.sweet_spot_coverage_pct)
    fig.add_trace(
        go.Scatter(
            x=[sweet_pt.coverage_pct],
            y=[sweet_pt.gross_kwh],
            mode="markers",
            name=f"Sweet Spot ({sweet_pt.coverage_pct:.0f}%)",
            marker=dict(
                size=13,
                color="#22C55E",
                symbol="diamond",
                line=dict(color="#F8FAFC", width=1.6),
            ),
            hovertemplate=(
                f"Recommended Sweet Spot ({sweet_pt.coverage_pct:.0f}%): "
                "<b>%{y:,.0f} kWh</b> "
                f"(-{fmt_num(sweet_pt.capacity_saved_pct, 1)}% size)<extra></extra>"
            ),
        ),
        secondary_y=False,
    )

    # 4. Selected Size Marker (Star) + Vertical Dotted Reference
    sel_pt = coverage_res.interpolate(selected_coverage_pct)
    fig.add_vline(
        x=sel_pt.coverage_pct,
        line=dict(color="#E2E8F0", width=1.3, dash="dot"),
        annotation_text=f"Selected {sel_pt.coverage_pct:.0f}%",
        annotation_position="top left",
        annotation_font=dict(color="#F8FAFC", size=11),
    )
    fig.add_trace(
        go.Scatter(
            x=[sel_pt.coverage_pct],
            y=[sel_pt.gross_kwh],
            mode="markers",
            name=f"Selected Size ({sel_pt.coverage_pct:.0f}%)",
            marker=dict(
                size=16,
                color="#F8FAFC",
                symbol="star",
                line=dict(color="#F59E0B", width=2.0),
            ),
            hovertemplate=(
                f"Selected ({sel_pt.coverage_pct:.0f}%): <b>%{{y:,.0f}} kWh</b> / "
                f"<b>{fmt_num(sel_pt.power_kw, 1)} kW</b><extra></extra>"
            ),
        ),
        secondary_y=False,
    )

    fig.update_xaxes(
        title_text="Covered Share of Annual Overload Energy (%)",
        range=[-1.5, 101.5],
        gridcolor="rgba(148, 163, 184, 0.12)",
    )
    fig.update_yaxes(
        title_text="Gross Capacity (kWh)",
        secondary_y=False,
        rangemode="tozero",
        gridcolor="rgba(148, 163, 184, 0.12)",
    )
    fig.update_yaxes(
        title_text="Remaining Overload (hrs/yr)",
        secondary_y=True,
        showgrid=False,
        rangemode="tozero",
    )
    fig.update_layout(
        template="plotly_dark",
        separators=get_plotly_separators(),
        height=410,
        hovermode="x unified",
        title=dict(
            text=f"Fixed Inverter Power: {fmt_num(coverage_res.fixed_power_kw, 1)} kW (100% Max Peak)",
            font=dict(size=12, color="#38BDF8"),
            x=0.0,
            y=0.97,
        ),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(15, 23, 42, 0.45)",
        margin=dict(l=55, r=55, t=68, b=45),
        legend=dict(orientation="h", yanchor="bottom", y=1.01, xanchor="left", x=0.0),
    )
    return fig
