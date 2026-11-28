"""
Phase Focus Highlight & Inline Overview Preview Charts (`charts/phase_focus_charts.py`).

Provides:
  - `apply_phase_focus_highlight`: overlays a translucent `vrect` + top annotation
    marking a selected phase `[hl_start, hl_end]` on either the master dispatch chart
    or the inline preview chart.
  - `create_phase_focus_preview_figure`: fast, windowed (~100-300 points) Plotly
    figure rendered directly inside the Phase Overview expander when the user clicks
    `Show Selected Phase in Overview`.
"""

from typing import Any, Dict, Optional

import numpy as np
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from ..combined_sandbox_engine import (
    CombinedSimulationResult,
    compute_event_chart_focus_window,
    fmt_num,
    get_plotly_separators,
)
from .phase_overlay_helpers import (
    _hex_to_rgba,
    _mask_gap_for_webgl_fill,
    _resolve_colors,
    build_grid_excess_above_limit_band,
    build_grid_import_excess_hover_suffix,
)

_PHASE_COLOR_KEY: Dict[str, str] = {
    "Grid Excess": "grid_excess",
    "Solar Production": "solar_direct",
    "Battery Discharge": "bess_discharge",
    "Battery Charge": "bess_charge",
}


def apply_phase_focus_highlight(
    fig: go.Figure,
    focus_event: Dict[str, Any],
    color_overrides: Optional[Dict[str, str]] = None,
) -> go.Figure:
    """
    Adds a translucent vertical highlight band (`vrect`) and concise label for
    `focus_event` (`hl_start`, `hl_end`, `type`, `energy_kwh`, `duration_h`).
    """
    if not isinstance(focus_event, dict):
        return fig
    hl_start = focus_event.get("hl_start") or focus_event.get("start")
    hl_end = focus_event.get("hl_end") or focus_event.get("end")
    if not hl_start or not hl_end:
        return fig

    c = _resolve_colors(color_overrides)
    p_type = str(focus_event.get("type", "Phase"))
    hl_color = c.get(_PHASE_COLOR_KEY.get(p_type, "grid_excess"), "#F87171")
    e_kwh = float(focus_event.get("energy_kwh", 0.0) or 0.0)
    dur_h = float(focus_event.get("duration_h", 0.0) or 0.0)
    ann_txt = f"{p_type}: {fmt_num(e_kwh, 1)} kWh ({fmt_num(dur_h, 2)} h)"

    has_row2 = hasattr(fig.layout, "yaxis2") and fig.layout.yaxis2 is not None
    vrect_kwargs: Dict[str, Any] = dict(
        x0=hl_start,
        x1=hl_end,
        fillcolor=_hex_to_rgba(hl_color, 0.22),
        opacity=1.0,
        layer="below",
        line_width=1.8,
        line_dash="dot",
        line_color=hl_color,
        annotation_text=ann_txt,
        annotation_position="top left",
        annotation_font=dict(color=hl_color, size=11),
    )
    if has_row2:
        fig.add_vrect(**vrect_kwargs, row=1, col=1)
        fig.add_vrect(
            x0=hl_start,
            x1=hl_end,
            fillcolor=_hex_to_rgba(hl_color, 0.14),
            opacity=1.0,
            layer="below",
            line_width=1.2,
            line_dash="dot",
            line_color=hl_color,
            row=2,
            col=1,
        )
    else:
        fig.add_vrect(**vrect_kwargs)
    return fig


def create_phase_focus_preview_figure(
    sim_res: CombinedSimulationResult,
    focus_event: Dict[str, Any],
    pad_hours: float = 12.0,
    color_overrides: Optional[Dict[str, str]] = None,
    height: int = 440,
) -> go.Figure:
    """
    Creates a lightweight windowed Plotly figure centered on `focus_event` (`±pad_hours`)
    for direct inspection inside the Phase Overview expander.
    """
    ts = pd.DatetimeIndex(sim_res.timestamps)
    if len(ts) == 0:
        return go.Figure()

    w_start_iso, w_end_iso, hl_start_iso, hl_end_iso = compute_event_chart_focus_window(
        start_str=focus_event.get("start", ts[0]),
        end_str=focus_event.get("end", ts[-1]),
        min_ts=ts[0],
        max_ts=ts[-1],
        pad_hours=pad_hours,
    )
    w_start = pd.Timestamp(w_start_iso)
    w_end = pd.Timestamp(w_end_iso)
    mask = (ts >= w_start) & (ts <= w_end)
    if not np.any(mask):
        mask = np.ones(len(ts), dtype=bool)

    ts_sl = ts[mask]
    p_load = np.asarray(sim_res.load_kw, dtype=np.float32)[mask]
    p_grid_raw = np.asarray(sim_res.grid_import_kw, dtype=np.float32)[mask]
    p_grid = p_grid_raw
    p_sol_dir = np.asarray(sim_res.solar_direct_kw, dtype=np.float32)[mask]
    p_bess_dis = np.asarray(sim_res.bess_discharge_kw, dtype=np.float32)[mask]
    p_bess_chg = np.asarray(
        sim_res.bess_charge_solar_kw + sim_res.bess_charge_grid_kw + sim_res.bess_charge_gen_kw,
        dtype=np.float32,
    )[mask]
    p_gen = np.asarray(sim_res.gen_output_kw, dtype=np.float32)[mask]
    p_unmet_raw = np.asarray(sim_res.unmet_overload_kw, dtype=np.float32)[mask]
    p_unmet = p_unmet_raw
    soc_pct = np.asarray(sim_res.bess_soc_pct, dtype=np.float32)[mask]

    is_gap = getattr(sim_res, "is_gap", None)
    gap_sl: Optional[np.ndarray] = None
    if is_gap is not None and len(is_gap) == len(ts):
        gap_sl = np.asarray(is_gap, dtype=bool)[mask]
        if np.any(gap_sl):
            p_load = np.where(gap_sl, np.nan, p_load)
            p_grid = np.where(gap_sl, np.nan, p_grid)
            p_sol_dir = _mask_gap_for_webgl_fill(p_sol_dir, gap_sl)
            p_bess_dis = _mask_gap_for_webgl_fill(p_bess_dis, gap_sl)
            p_bess_chg = _mask_gap_for_webgl_fill(p_bess_chg, gap_sl)
            p_gen = _mask_gap_for_webgl_fill(p_gen, gap_sl)
            p_unmet = _mask_gap_for_webgl_fill(p_unmet, gap_sl)
            soc_pct = np.where(gap_sl, np.nan, soc_pct)

    cfg = sim_res.system_config
    c = _resolve_colors(color_overrides)

    if cfg.enable_battery:
        fig = make_subplots(
            rows=2,
            cols=1,
            shared_xaxes=True,
            vertical_spacing=0.08,
            row_heights=[0.70, 0.30],
            subplot_titles=(
                f"Focused Phase Preview: {focus_event.get('phase_id', '')} ({focus_event.get('type', 'Phase')})",
                "Battery SoC (%)",
            ),
        )
        r1 = dict(row=1, col=1)
    else:
        fig = go.Figure()
        r1 = {}

    fig.add_trace(
        go.Scatter(
            x=ts_sl, y=p_load, mode="lines", name="Facility Load (kW)",
            line=dict(color=c["facility_load"], width=1.2),
            hovertemplate="Load: <b>%{y:,.1f} kW</b><extra></extra>",
        ),
        **r1,
    )
    has_excess = p_unmet.size > 0 and float(np.nanmax(np.nan_to_num(p_unmet, nan=0.0))) > 0.05
    if has_excess:
        x_poly, y_poly = build_grid_excess_above_limit_band(
            timestamps=ts_sl,
            grid_import_kw=p_grid_raw,
            unmet_overload_kw=p_unmet_raw,
            grid_limit_kw=float(cfg.grid_limit_kw),
            gap_mask=gap_sl,
        )
        if x_poly:
            fig.add_trace(
                go.Scatter(
                    x=x_poly, y=y_poly, mode="lines", name="Grid Excess (Above Limit)",
                    connectgaps=False, line=dict(color="rgba(0,0,0,0)", width=0.0),
                    fill="toself", fillcolor=_hex_to_rgba(c["grid_excess"], 0.45),
                    hoverinfo="skip",
                ),
                **r1,
            )

    grid_hover_sfx = build_grid_import_excess_hover_suffix(p_unmet_raw, [])
    fig.add_trace(
        go.Scatter(
            x=ts_sl, y=p_grid, text=grid_hover_sfx, mode="lines", name="Grid Import (kW)",
            line=dict(color=c["grid_import"], width=1.5),
            hovertemplate="Grid: <b>%{y:,.1f} kW</b>%{text}<extra></extra>",
        ),
        **r1,
    )
    if cfg.enable_solar:
        fig.add_trace(
            go.Scatter(
                x=ts_sl, y=p_sol_dir, mode="lines", name="Solar Direct (kW)",
                line=dict(color=c["solar_direct"], width=1.1),
                fill="tozeroy", fillcolor=_hex_to_rgba(c["solar_direct"], 0.25),
                hovertemplate="Solar Direct: <b>%{y:,.1f} kW</b><extra></extra>",
            ),
            **r1,
        )
    if cfg.enable_battery:
        fig.add_trace(
            go.Scatter(
                x=ts_sl, y=p_bess_dis, mode="lines", name="BESS Discharge (kW)",
                line=dict(color=c["bess_discharge"], width=1.1),
                fill="tozeroy", fillcolor=_hex_to_rgba(c["bess_discharge"], 0.25),
                hovertemplate="Discharge: <b>%{y:,.1f} kW</b><extra></extra>",
            ),
            **r1,
        )
        fig.add_trace(
            go.Scatter(
                x=ts_sl, y=-p_bess_chg, mode="lines", name="BESS Charge (kW)",
                line=dict(color=c["bess_charge"], width=1.1, dash="dot"),
                fill="tozeroy", fillcolor=_hex_to_rgba(c["bess_charge"], 0.18),
                hovertemplate="Charge: <b>%{y:,.1f} kW</b><extra></extra>",
            ),
            **r1,
        )
        fig.add_trace(
            go.Scatter(
                x=ts_sl, y=soc_pct, mode="lines", name="SoC (%)",
                line=dict(color=c["bess_soc"], width=1.5),
                fill="tozeroy", fillcolor=_hex_to_rgba(c["bess_soc"], 0.15),
                hovertemplate="SoC: <b>%{y:.1f}%</b><extra></extra>",
            ),
            row=2, col=1,
        )
        fig.update_yaxes(title_text="SoC (%)", range=[0, 105], gridcolor="rgba(148,163,184,0.12)", row=2, col=1)
    if cfg.enable_generator:
        fig.add_trace(
            go.Scatter(
                x=ts_sl, y=p_gen, mode="lines", name="Generator Output (kW)",
                line=dict(color=c["generator_output"], width=1.2),
                fill="tozeroy", fillcolor=_hex_to_rgba(c["generator_output"], 0.30),
                hovertemplate="Generator: <b>%{y:,.1f} kW</b><extra></extra>",
            ),
            **r1,
        )
    if has_excess:
        fig.add_trace(
            go.Scatter(
                x=ts_sl, y=p_unmet, mode="lines", name="Grid Excess (kW)", visible="legendonly",
                line=dict(color=c["grid_excess"], width=1.8),
                fill="tozeroy", fillcolor=_hex_to_rgba(c["grid_excess"], 0.45),
                hovertemplate="Grid Excess: <b>%{y:,.1f} kW</b><extra></extra>",
            ),
            **r1,
        )

    fig.add_hline(
        y=cfg.grid_limit_kw,
        line=dict(color=c["grid_limit"], width=1.4, dash="dash"),
        annotation_text=f"Grid Limit {cfg.grid_limit_kw:,.0f} kW",
        annotation_position="top right",
        annotation_font_color=c["grid_limit"],
        **r1,
    )

    hl_payload = dict(focus_event)
    hl_payload["hl_start"] = hl_start_iso
    hl_payload["hl_end"] = hl_end_iso
    apply_phase_focus_highlight(fig, hl_payload, color_overrides=c)

    title_str = (
        f"Focused Phase: {focus_event.get('phase_id', '')} — {focus_event.get('type', 'Phase')} "
        f"({focus_event.get('start', '')} to {focus_event.get('end', '')})"
    )
    fig.update_layout(
        template="plotly_dark",
        separators=get_plotly_separators(),
        height=height,
        hovermode="x unified",
        paper_bgcolor="rgba(15, 23, 42, 0.0)",
        plot_bgcolor="rgba(15, 23, 42, 0.45)",
        margin=dict(l=55, r=25, t=65, b=35),
        title=None if cfg.enable_battery else dict(text=title_str, font=dict(size=14, color="#F8FAFC"), x=0.0),
        legend=dict(orientation="h", yanchor="bottom", y=1.05, xanchor="right", x=1.0, bgcolor="rgba(0,0,0,0)"),
    )
    if cfg.enable_battery:
        fig.update_yaxes(title_text="Power (kW)", gridcolor="rgba(148,163,184,0.12)", row=1, col=1)
    else:
        fig.update_yaxes(title_text="Power (kW)", gridcolor="rgba(148,163,184,0.12)")
    fig.update_xaxes(gridcolor="rgba(148,163,184,0.12)")
    return fig
