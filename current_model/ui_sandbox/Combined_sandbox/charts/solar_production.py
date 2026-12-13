"""
Standalone consumption-independent Solar Production vs. Potential Plotly WebGL chart
(`ui_sandbox/Combined_sandbox/charts/solar_production.py`).
"""

from typing import Any, Dict, List, Optional
import numpy as np
import pandas as pd
import plotly.graph_objects as go

from ..domain.formatting import get_plotly_separators
from ..simulation.events import extract_standalone_solar_phase_events
from .dispatch_main import compute_focus_range_for_timestamps
from .overlay_geometry import _hex_to_rgba, _resolve_colors
from .overlay_labels import build_solar_production_label_traces


def create_solar_production_figure(
    timestamps: pd.DatetimeIndex,
    solar_production_kw: np.ndarray,
    solar_potential_kw: np.ndarray,
    inverter_ac_kw: float = 0.0,
    initial_range: Optional[List[Any]] = None,
    height: int = 430,
    color_overrides: Optional[Dict[str, str]] = None,
    show_phase_labels: bool = False,
) -> go.Figure:
    """
    Standalone consumption-independent WebGL chart comparing Solar Production (kW),
    unclipped Solar Total Potential (kW), and optional Inverter Limit (kW).
    """
    ts = timestamps
    prod_arr = np.asarray(solar_production_kw, dtype=np.float32)
    pot_arr = np.asarray(solar_potential_kw, dtype=np.float32)
    c = _resolve_colors(color_overrides)
    sol_phase = extract_standalone_solar_phase_events(ts, prod_arr, pot_arr)

    fig = go.Figure()
    fig.add_trace(
        go.Scattergl(
            x=ts, y=prod_arr, text=sol_phase.prod_hover_suffix, mode="lines",
            name="Solar Production (kW)", line=dict(color=c["solar_production"], width=2.0),
            fill="tozeroy", fillcolor=_hex_to_rgba(c["solar_production"], 0.16),
            hovertemplate="Solar Production (Usable AC): <b>%{y:,.1f} kW</b>%{text}<extra></extra>",
        )
    )
    fig.add_trace(
        go.Scattergl(
            x=ts, y=pot_arr, text=sol_phase.pot_hover_suffix, mode="lines",
            name="Solar Total Potential (kW)", line=dict(color=c["solar_potential"], width=1.6, dash="dash"),
            hovertemplate="Solar Total Potential (Unclipped): <b>%{y:,.1f} kW</b>%{text}<extra></extra>",
        )
    )
    for lbl_tr in build_solar_production_label_traces(sol_phase, show_phase_labels=show_phase_labels):
        fig.add_trace(lbl_tr)
    inv_kw = float(inverter_ac_kw or 0.0)
    if inv_kw > 0.0 and len(ts) > 0:
        fig.add_trace(
            go.Scattergl(
                x=ts,
                y=np.full(len(ts), inv_kw, dtype=np.float32),
                mode="lines",
                name=f"Inverter Limit ({inv_kw:,.0f} kW)",
                line=dict(color=c["inverter_limit"], width=1.6, dash="dash"),
                hovertemplate="Inverter AC Limit: <b>%{y:,.1f} kW</b><extra></extra>",
            )
        )

    focus_range = initial_range or compute_focus_range_for_timestamps(ts, pot_arr if len(pot_arr) > 0 else prod_arr, days=7.0)
    fig.update_layout(
        template="plotly_dark", height=height, hovermode="x unified", separators=get_plotly_separators(),
        paper_bgcolor="rgba(15, 23, 42, 0.0)", plot_bgcolor="rgba(15, 23, 42, 0.45)",
        margin=dict(l=55, r=25, t=65, b=45),
        title=dict(text="Solar Production vs. Unclipped Solar Potential (kW)", font=dict(size=14, color="#F8FAFC"), x=0.0),
        xaxis=dict(
            title="Time (15-min intervals)", gridcolor="rgba(148, 163, 184, 0.12)", range=focus_range,
            rangeselector=dict(
                buttons=[
                    dict(count=1, label="1 Day", step="day", stepmode="backward"),
                    dict(count=7, label="1 Week", step="day", stepmode="backward"),
                    dict(count=14, label="2 Weeks", step="day", stepmode="backward"),
                    dict(count=1, label="1 Month", step="month", stepmode="backward"),
                    dict(step="all", label="Full Year"),
                ],
                bgcolor="rgba(30, 41, 59, 0.85)", activecolor="#F59E0B", font=dict(color="#E2E8F0"),
            ),
            rangeslider=dict(visible=True, thickness=0.06),
        ),
        yaxis=dict(title="Power (kW)", gridcolor="rgba(148, 163, 184, 0.12)", rangemode="tozero"),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1.0, bgcolor="rgba(0,0,0,0)"),
    )
    return fig
