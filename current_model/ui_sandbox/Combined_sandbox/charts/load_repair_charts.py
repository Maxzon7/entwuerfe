"""
Baseline consumption and Load Repair / Year Extension preview Plotly charts
(`ui_sandbox/Combined_sandbox/charts/load_repair_charts.py`).
"""

from typing import List, Optional, Tuple
import numpy as np
import pandas as pd
import plotly.graph_objects as go

from ..combined_sandbox_engine import (
    fmt_num,
    get_plotly_separators,
)


def _resolve_window_slice(
    timestamps: pd.DatetimeIndex,
    load_kw: np.ndarray,
    timeframe: str = "7D",
) -> Tuple[int, int]:
    """
    Determines the start and end index for a selected timeframe window:
      - "7D" or "Peak Week": 7-day window centered around the annual maximum peak demand
      - "1M": 30-day window centered around the annual maximum peak demand
      - "3M": 90-day window centered around the annual maximum peak demand
      - "All" or "Full Year": Full 35,040 steps
    """
    n = len(load_kw)
    if n == 0 or timeframe in ("All", "Full Year"):
        return 0, n

    peak_idx = int(np.argmax(load_kw))
    steps_per_day = 96

    if timeframe in ("7D", "Peak Week"):
        span = 7 * steps_per_day
    elif timeframe == "1M":
        span = 30 * steps_per_day
    elif timeframe == "3M":
        span = 90 * steps_per_day
    else:
        return 0, n

    half_w = span // 2
    start_i = max(0, peak_idx - half_w)
    end_i = min(n, start_i + span)
    start_i = max(0, end_i - span)
    return start_i, end_i


def create_consumption_baseline_figure(
    timestamps: pd.DatetimeIndex,
    load_kw: np.ndarray,
    timeframe: str = "All",
    is_gap: Optional[np.ndarray] = None,
    provenance_mask: Optional[np.ndarray] = None,
) -> go.Figure:
    """
    Creates the clean 15-minute Consumption Baseline chart with Range-Slider.
    Masks gap intervals as NaN with `connectgaps=False` and optionally highlights
    repaired or extended intervals (`provenance_mask >= 2`).
    """
    s_idx, e_idx = _resolve_window_slice(timestamps, load_kw, timeframe=timeframe)
    ts_slice = timestamps[s_idx:e_idx]
    load_slice = np.asarray(load_kw[s_idx:e_idx], dtype=np.float32).copy()

    n_total = len(load_kw)
    full_gap = (
        np.asarray(is_gap, dtype=bool)
        if is_gap is not None and len(is_gap) == n_total
        else np.zeros(n_total, dtype=bool)
    )
    gap_slice = full_gap[s_idx:e_idx]
    if np.any(gap_slice):
        load_slice[gap_slice] = np.nan

    valid_vals = load_kw[~full_gap] if (n_total > 0 and np.any(~full_gap)) else load_kw
    peak_kw = float(np.max(valid_vals)) if len(valid_vals) > 0 else 0.0
    avg_kw = float(np.mean(valid_vals)) if len(valid_vals) > 0 else 0.0

    fig = go.Figure()

    has_synth = (
        provenance_mask is not None
        and len(provenance_mask) == n_total
        and bool(np.any(np.asarray(provenance_mask[s_idx:e_idx]) >= 2))
    )
    if has_synth:
        prov_slice = np.asarray(provenance_mask[s_idx:e_idx], dtype=np.uint8)
        meas_y = np.where(prov_slice == 0, load_slice, np.nan)
        synth_y = np.where(prov_slice >= 2, load_slice, np.nan)
        fig.add_trace(
            go.Scattergl(
                x=ts_slice,
                y=meas_y,
                mode="lines",
                name="Measured Consumption (kW)",
                connectgaps=False,
                line=dict(color="#38BDF8", width=1.4),
                fill="tozeroy",
                fillcolor="rgba(56, 189, 248, 0.14)",
                hovertemplate="<b>%{x|%Y-%m-%d %H:%M}</b><br>Measured: %{y:,.1f} kW<extra></extra>",
            )
        )
        fig.add_trace(
            go.Scattergl(
                x=ts_slice,
                y=synth_y,
                mode="lines",
                name="Repaired / Extended (kW)",
                connectgaps=False,
                line=dict(color="#F59E0B", width=1.6),
                fill="tozeroy",
                fillcolor="rgba(245, 158, 11, 0.16)",
                hovertemplate="<b>%{x|%Y-%m-%d %H:%M}</b><br>Repaired/Extended: %{y:,.1f} kW<extra></extra>",
            )
        )
    else:
        fig.add_trace(
            go.Scattergl(
                x=ts_slice,
                y=load_slice,
                mode="lines",
                name="Consumption (kW)",
                connectgaps=False,
                line=dict(color="#38BDF8", width=1.4),
                fill="tozeroy",
                fillcolor="rgba(56, 189, 248, 0.14)",
                hovertemplate="<b>%{x|%Y-%m-%d %H:%M}</b><br>Consumption: %{y:,.1f} kW<extra></extra>",
            )
        )

    fig.add_hline(
        y=peak_kw,
        line_dash="dot",
        line_color="#F87171",
        line_width=1.3,
        annotation_text=f"Peak Demand: {peak_kw:,.1f} kW",
        annotation_position="top right",
        annotation_font=dict(color="#F87171", size=11),
    )

    fig.add_hline(
        y=avg_kw,
        line_dash="dash",
        line_color="#94A3B8",
        line_width=1.1,
        annotation_text=f"Average Load: {fmt_num(avg_kw, 1)} kW",
        annotation_position="bottom right",
        annotation_font=dict(color="#94A3B8", size=11),
    )

    fig.update_layout(
        template="plotly_dark",
        separators=get_plotly_separators(),
        height=440,
        margin=dict(l=55, r=25, t=45, b=45),
        paper_bgcolor="rgba(15, 23, 42, 0.0)",
        plot_bgcolor="rgba(15, 23, 42, 0.45)",
        title=dict(
            text=f"Consumption Profile ({timeframe})",
            font=dict(size=15, color="#F8FAFC"),
            x=0.0,
        ),
        xaxis=dict(
            title="Time",
            gridcolor="rgba(148, 163, 184, 0.12)",
            showspikes=True,
            rangeslider=dict(visible=False),
        ),
        yaxis=dict(
            title="Power (kW)",
            gridcolor="rgba(148, 163, 184, 0.12)",
            rangemode="tozero",
        ),
        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=1.02,
            xanchor="right",
            x=1.0,
            bgcolor="rgba(0,0,0,0)",
        ),
        hovermode="x unified",
    )
    return fig


def _downsample_minmax_with_mask(
    timestamps: pd.DatetimeIndex,
    y_vals: np.ndarray,
    max_points: int = 2000,
) -> Tuple[pd.DatetimeIndex, np.ndarray]:
    """
    Preserves min/max peaks and NaN gap boundaries while capping trace length
    at `<= max_points` for fast fragment preview rendering.
    """
    n = len(y_vals)
    if n <= max_points or max_points < 4:
        return timestamps, y_vals
    n_buckets = max(1, max_points // 2)
    bucket_size = max(1, int(np.ceil(n / n_buckets)))
    out_idx: List[int] = []
    for start in range(0, n, bucket_size):
        end = min(n, start + bucket_size)
        seg = y_vals[start:end]
        finite_rel = np.where(np.isfinite(seg))[0]
        if finite_rel.size == 0:
            out_idx.append(start)
            continue
        seg_fin = seg[finite_rel]
        i_min = start + int(finite_rel[int(np.argmin(seg_fin))])
        i_max = start + int(finite_rel[int(np.argmax(seg_fin))])
        if i_min <= i_max:
            out_idx.append(i_min)
            if i_max != i_min:
                out_idx.append(i_max)
        else:
            out_idx.append(i_max)
            out_idx.append(i_min)
    idx_arr = np.asarray(out_idx, dtype=np.intp)
    return timestamps[idx_arr], y_vals[idx_arr]


def create_load_repair_preview_figure(
    timestamps: pd.DatetimeIndex,
    raw_power_kw: np.ndarray,
    repaired_power_kw: np.ndarray,
    provenance_mask: np.ndarray,
    is_gap_repaired: Optional[np.ndarray] = None,
    max_points: int = 2000,
) -> go.Figure:
    """
    Lightweight preview chart comparing Measured vs. Repaired/Extended intervals
    inside the Subtab 1 `@st.fragment` (`<= 2,000` points per trace).
    """
    n = len(repaired_power_kw)
    prov = np.asarray(provenance_mask, dtype=np.uint8) if len(provenance_mask) == n else np.zeros(n, dtype=np.uint8)
    rep_y = np.asarray(repaired_power_kw, dtype=float).copy()
    if is_gap_repaired is not None and len(is_gap_repaired) == n:
        rep_y[np.asarray(is_gap_repaired, dtype=bool)] = np.nan

    meas_y = np.where(prov == 0, rep_y, np.nan)
    synth_y = np.where(prov >= 2, rep_y, np.nan)

    ts_m, y_m = _downsample_minmax_with_mask(timestamps, meas_y, max_points=max_points)
    ts_s, y_s = _downsample_minmax_with_mask(timestamps, synth_y, max_points=max_points)

    fig = go.Figure()
    fig.add_trace(
        go.Scattergl(
            x=ts_m,
            y=y_m,
            mode="lines",
            name="Measured (kW)",
            connectgaps=False,
            line=dict(color="#38BDF8", width=1.4),
            hovertemplate="<b>%{x|%Y-%m-%d %H:%M}</b><br>Measured: %{y:,.1f} kW<extra></extra>",
        )
    )
    if np.any(np.isfinite(y_s)):
        fig.add_trace(
            go.Scattergl(
                x=ts_s,
                y=y_s,
                mode="lines",
                name="Repaired / Extended (kW)",
                connectgaps=False,
                line=dict(color="#F59E0B", width=1.7),
                hovertemplate="<b>%{x|%Y-%m-%d %H:%M}</b><br>Repaired/Extended: %{y:,.1f} kW<extra></extra>",
            )
        )

    fig.update_layout(
        template="plotly_dark",
        separators=get_plotly_separators(),
        height=320,
        margin=dict(l=50, r=20, t=40, b=35),
        paper_bgcolor="rgba(15, 23, 42, 0.0)",
        plot_bgcolor="rgba(15, 23, 42, 0.45)",
        title=dict(
            text="Load Profile Repair & Extension Preview",
            font=dict(size=14, color="#F8FAFC"),
            x=0.0,
        ),
        xaxis=dict(title="Time", gridcolor="rgba(148, 163, 184, 0.12)", rangeslider=dict(visible=False)),
        yaxis=dict(title="Power (kW)", gridcolor="rgba(148, 163, 184, 0.12)", rangemode="tozero"),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1.0, bgcolor="rgba(0,0,0,0)"),
        hovermode="x unified",
    )
    return fig
