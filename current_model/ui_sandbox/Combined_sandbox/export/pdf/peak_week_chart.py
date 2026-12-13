"""
Lightweight 2D SVG Peak-Week Dispatch Print Chart Builder for PDF Export
(`ui_sandbox/Combined_sandbox/export/pdf/peak_week_chart.py`).
"""

import numpy as np
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from ...charts.dispatch_main import compute_focus_range_for_timestamps
from ...charts.overlay_geometry import build_grid_excess_above_limit_band
from ...domain.models import CombinedSimulationResult


def create_peak_week_dispatch_print_figure(sim_res: CombinedSimulationResult) -> go.Figure:
    """
    Creates a lightweight 2D SVG `go.Scatter` snapshot focused on the 7-day peak
    window for crisp PDF export without 35,040-point WebGL traces.
    """
    ts = pd.DatetimeIndex(sim_res.timestamps)
    is_gap = getattr(sim_res, "is_gap", None)
    safe_load = (
        np.where(np.asarray(is_gap, dtype=bool), 0.0, sim_res.load_kw)
        if is_gap is not None and len(is_gap) == len(ts)
        else sim_res.load_kw
    )
    focus_range = compute_focus_range_for_timestamps(ts, safe_load, days=7.0)
    if focus_range and len(focus_range) == 2:
        focus_start, focus_end = focus_range
        mask = (ts >= pd.Timestamp(focus_start)) & (ts <= pd.Timestamp(focus_end))
    else:
        mask = np.zeros(len(ts), dtype=bool)
    if not np.any(mask):
        mask = np.ones(len(ts), dtype=bool)
        if len(ts) > 672:
            mask[672:] = False

    idx = np.where(mask)[0]
    ts_w = ts[idx]
    gap_w = np.asarray(is_gap[idx], dtype=bool) if is_gap is not None and len(is_gap) == len(ts) else None

    def _clean(arr: np.ndarray) -> np.ndarray:
        vals = np.asarray(arr[idx], dtype=float).copy()
        if gap_w is not None:
            vals[gap_w] = np.nan
        return vals

    cfg = sim_res.system_config
    fig = make_subplots(
        rows=2 if cfg.enable_battery else 1,
        cols=1,
        shared_xaxes=True,
        vertical_spacing=0.10,
        row_heights=[0.65, 0.35] if cfg.enable_battery else [1.0],
        subplot_titles=(
            ("Peak-Week 15-Minute Power Dispatch (kW)", "Battery State of Charge (%)")
            if cfg.enable_battery
            else ("Peak-Week 15-Minute Power Dispatch (kW)",)
        ),
    )

    fig.add_trace(
        go.Scatter(
            x=ts_w,
            y=_clean(sim_res.load_kw),
            name="Consumption (kW)",
            line=dict(color="#475569", width=1.6),
            connectgaps=False,
        ),
        row=1,
        col=1,
    )
    unmet_w = _clean(sim_res.unmet_overload_kw)
    if np.nanmax(np.nan_to_num(unmet_w, nan=0.0)) > 0.1:
        x_poly, y_poly = build_grid_excess_above_limit_band(
            timestamps=ts_w,
            grid_import_kw=np.asarray(sim_res.grid_import_kw[idx], dtype=float),
            unmet_overload_kw=np.asarray(sim_res.unmet_overload_kw[idx], dtype=float),
            grid_limit_kw=float(cfg.grid_limit_kw),
            gap_mask=gap_w,
        )
        if x_poly:
            fig.add_trace(
                go.Scatter(
                    x=x_poly,
                    y=y_poly,
                    name="Grid Excess (Above Limit)",
                    line=dict(color="rgba(0,0,0,0)", width=0.0),
                    fill="toself",
                    fillcolor="rgba(220, 38, 38, 0.25)",
                    hoverinfo="skip",
                    connectgaps=False,
                ),
                row=1,
                col=1,
            )

    fig.add_trace(
        go.Scatter(
            x=ts_w,
            y=_clean(sim_res.grid_import_kw),
            name="Grid Import (kW)",
            line=dict(color="#2563EB", width=1.8),
            connectgaps=False,
        ),
        row=1,
        col=1,
    )
    if cfg.enable_solar:
        fig.add_trace(
            go.Scatter(
                x=ts_w,
                y=_clean(sim_res.solar_direct_kw),
                name="Solar Direct (kW)",
                line=dict(color="#D97706", width=1.3),
                fill="tozeroy",
                fillcolor="rgba(217, 119, 6, 0.16)",
                connectgaps=False,
            ),
            row=1,
            col=1,
        )
    if cfg.enable_battery:
        fig.add_trace(
            go.Scatter(
                x=ts_w,
                y=_clean(sim_res.bess_discharge_kw),
                name="BESS Discharge (kW)",
                line=dict(color="#16A34A", width=1.3),
                fill="tozeroy",
                fillcolor="rgba(22, 163, 74, 0.18)",
                connectgaps=False,
            ),
            row=1,
            col=1,
        )
    if cfg.enable_generator:
        fig.add_trace(
            go.Scatter(
                x=ts_w,
                y=_clean(sim_res.gen_output_kw),
                name="Generator Output (kW)",
                line=dict(color="#EA580C", width=1.5),
                fill="tozeroy",
                fillcolor="rgba(234, 88, 12, 0.18)",
                connectgaps=False,
            ),
            row=1,
            col=1,
        )

    fig.add_hline(
        y=float(cfg.grid_limit_kw),
        row=1,
        col=1,
        line_dash="dash",
        line_color="#DC2626",
        line_width=1.4,
        annotation_text=f"Grid Limit ({cfg.grid_limit_kw:,.0f} kW)",
        annotation_position="top left",
        annotation_font=dict(color="#DC2626", size=10),
    )

    if cfg.enable_battery:
        fig.add_trace(
            go.Scatter(
                x=ts_w,
                y=_clean(sim_res.bess_soc_pct),
                name="Battery SoC (%)",
                line=dict(color="#7C3AED", width=1.8),
                fill="tozeroy",
                fillcolor="rgba(124, 58, 237, 0.14)",
                connectgaps=False,
            ),
            row=2,
            col=1,
        )
        fig.update_yaxes(title_text="SoC (%)", range=[0, 105], row=2, col=1)

    fig.update_yaxes(title_text="Power (kW)", row=1, col=1)
    fig.update_layout(
        margin=dict(l=55, r=25, t=65, b=35),
        legend=dict(orientation="h", yanchor="bottom", y=1.08, xanchor="left", x=0.0, font=dict(size=9.5)),
    )
    return fig
