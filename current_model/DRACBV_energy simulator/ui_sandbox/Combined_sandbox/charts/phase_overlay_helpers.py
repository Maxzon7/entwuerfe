"""
Lightweight Plotly Text-Overlay Helpers for BESS & Solar Phase Energies
(`charts/phase_overlay_helpers.py`).

Produces compact Python-list-backed `go.Scatter(mode="text")` traces so 60 FPS
WebGL dispatch traces stay untouched and `dispatch_and_mix_charts.py` stays well
below the 960-line architectural limit.
"""

from typing import Any, Dict, List, Optional, Tuple
import numpy as np
import pandas as pd
import plotly.graph_objects as go

from ..combined_sandbox_engine import (
    BessPhaseEventsResult,
    GridExcessPhaseEventsResult,
    SolarPhaseEventsResult,
    fmt_num,
)
from ..engine.bess_phase_events import _find_true_runs

DEFAULT_POWERFLOW_COLORS: Dict[str, str] = {
    "facility_load": "#94A3B8",
    "grid_import": "#3B82F6",
    "grid_limit": "#F87171",
    "grid_excess": "#EF4444",
    "solar_direct": "#FACC15",
    "solar_production": "#F59E0B",
    "solar_potential": "#E879F9",
    "inverter_limit": "#FACC15",
    "bess_discharge": "#22C55E",
    "bess_charge": "#06B6D4",
    "bess_soc": "#A78BFA",
    "generator_output": "#F97316",
}


def _hex_to_rgba(hex_color: str, alpha: float) -> str:
    h = str(hex_color or "").strip().lstrip("#")
    if len(h) == 6:
        try:
            r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
            return f"rgba({r}, {g}, {b}, {alpha:.2f})"
        except ValueError:
            pass
    return f"rgba(148, 163, 184, {alpha:.2f})"


def _resolve_colors(color_overrides: Optional[Dict[str, str]] = None) -> Dict[str, str]:
    merged = dict(DEFAULT_POWERFLOW_COLORS)
    if isinstance(color_overrides, dict):
        for k, v in color_overrides.items():
            if k in merged and isinstance(v, str) and v.startswith("#"):
                merged[k] = v
    return merged


def _mask_gap_for_webgl_fill(
    arr: np.ndarray,
    gap_b: np.ndarray,
    anchor_value: float = 0.0,
) -> np.ndarray:
    """
    Masks measurement data gaps for WebGL Scattergl traces that use fill='tozeroy' or 'tonexty'.
    Sets interior gap indices to NaN (preserving blank breaks) while anchoring the
    first and last index of multi-step gaps (>2 steps) to `anchor_value` so WebGL never draws
    diagonal filled polygons across missing weeks.
    """
    out = np.asarray(arr, dtype=np.float32).copy()
    if out.size == 0 or not np.any(gap_b):
        return out
    padded = np.empty(len(gap_b) + 2, dtype=bool)
    padded[0] = False
    padded[-1] = False
    padded[1:-1] = gap_b
    diffs = np.diff(padded.astype(np.int8))
    starts = np.where(diffs == 1)[0]
    ends = np.where(diffs == -1)[0]
    anchor = np.float32(anchor_value)
    for s, e in zip(starts, ends):
        if (e - s) > 2:
            out[s] = anchor
            out[s + 1 : e - 1] = np.nan
            out[e - 1] = anchor
        else:
            out[s:e] = np.nan
    return out


def build_grid_excess_above_limit_band(
    timestamps: Any,
    grid_import_kw: np.ndarray,
    unmet_overload_kw: np.ndarray,
    grid_limit_kw: float,
    gap_mask: Optional[np.ndarray] = None,
    threshold_kw: float = 0.05,
) -> Tuple[List[Any], List[Optional[float]]]:
    """
    Builds compact `(x_poly, y_poly)` polygon coordinates separated by `None` for
    rendering Grid Excess above `grid_limit_kw` as a single SVG `go.Scatter(..., fill='toself')`
    trace without WebGL `tonexty` bugs.

    Each contiguous exceedance run `[s, e)` starts at the interpolated threshold
    crossing `(t_in, limit)`, follows `limit + p_exc[s:e]`, returns to `(t_out, limit)`,
    closes at `(t_in, limit)`, and terminates with `(None, None)`.
    """
    ts_idx = pd.DatetimeIndex(timestamps)
    n = len(ts_idx)
    if n == 0:
        return [], []

    limit = float(max(0.0, grid_limit_kw))
    p_imp = np.asarray(grid_import_kw, dtype=np.float64)
    p_exc = np.maximum(0.0, np.asarray(unmet_overload_kw, dtype=np.float64))
    gap_b = (
        np.asarray(gap_mask, dtype=bool)
        if gap_mask is not None and len(gap_mask) == n
        else np.zeros(n, dtype=bool)
    )

    is_exc = (p_exc > threshold_kw) & (~gap_b)
    runs = _find_true_runs(is_exc)
    if not runs:
        return [], []

    ts_ns = ts_idx.asi8
    tz = ts_idx.tz

    def _crossing_ts(idx_limit: int, idx_exc: int, limit_before: bool) -> pd.Timestamp:
        g_lim = float(p_imp[idx_limit])
        g_exc = limit + float(p_exc[idx_exc])
        denom = g_exc - g_lim
        if abs(denom) > 1e-6 and np.isfinite(denom) and g_lim < limit:
            alpha = float(np.clip((limit - g_lim) / denom, 0.001, 0.999))
        else:
            alpha = 0.5
        if limit_before:
            ns_val = int(ts_ns[idx_limit] + round(alpha * int(ts_ns[idx_exc] - ts_ns[idx_limit])))
        else:
            ns_val = int(ts_ns[idx_exc] + round((1.0 - alpha) * int(ts_ns[idx_limit] - ts_ns[idx_exc])))
        return pd.Timestamp(ns_val, tz=tz)

    x_poly: List[Any] = []
    y_poly: List[Optional[float]] = []

    for s, e in runs:
        if s > 0 and not gap_b[s - 1] and np.isfinite(p_imp[s - 1]) and p_imp[s - 1] < limit:
            t_in = _crossing_ts(s - 1, s, limit_before=True)
        else:
            t_in = pd.Timestamp(ts_ns[s], tz=tz)

        if e < n and not gap_b[e] and np.isfinite(p_imp[e]) and p_imp[e] < limit:
            t_out = _crossing_ts(e, e - 1, limit_before=False)
        else:
            t_out = pd.Timestamp(ts_ns[e - 1], tz=tz)

        x_poly.append(t_in)
        y_poly.append(limit)
        for k in range(s, e):
            x_poly.append(pd.Timestamp(ts_ns[k], tz=tz))
            y_poly.append(float(limit + p_exc[k]))
        x_poly.append(t_out)
        y_poly.append(limit)
        x_poly.append(t_in)
        y_poly.append(limit)
        x_poly.append(None)
        y_poly.append(None)

    return x_poly, y_poly


def build_grid_import_excess_hover_suffix(
    unmet_overload_kw: np.ndarray,
    excess_hover_suffix: List[str],
    threshold_kw: float = 0.05,
) -> List[str]:
    """Builds compact Grid Import hover suffixes highlighting excess power & phase when overloaded."""
    p_exc = np.maximum(0.0, np.asarray(unmet_overload_kw, dtype=float))
    n = len(p_exc)
    out: List[str] = [""] * n
    has_suf = len(excess_hover_suffix) == n
    for i in range(n):
        if p_exc[i] > threshold_kw:
            ph = excess_hover_suffix[i] if has_suf else ""
            out[i] = f" | Excess: <b>{fmt_num(p_exc[i], 1)} kW</b>{ph}"
    return out


def _make_phase_text_trace(
    x: List[Any],
    y: List[float],
    text: List[str],
    hover: List[str],
    name: str,
    legendgroup: str,
    showlegend: bool,
    visible: Any,
    textposition: str,
    color: str,
) -> go.Scatter:
    """Builds a lightweight `go.Scatter(mode='text')` overlay trace from Python lists."""
    return go.Scatter(
        x=list(x),
        y=[float(v) for v in y],
        text=list(text),
        customdata=list(hover),
        mode="text",
        name=name,
        legendgroup=legendgroup,
        showlegend=showlegend,
        visible=visible,
        cliponaxis=True,
        textposition=textposition,
        textfont=dict(color=color, size=10),
        hovertemplate="%{customdata}<extra></extra>",
    )


def build_bess_phase_label_traces(
    phase_res: BessPhaseEventsResult,
    show_phase_labels: bool = False,
) -> List[go.Scatter]:
    """
    Returns legend-toggleable `go.Scatter(mode="text")` peak/valley label traces
    showing delivered AC energy (`kWh`) per Charge and Discharge phase.
    """
    vis: Any = True if show_phase_labels else "legendonly"
    traces: List[go.Scatter] = []
    has_dis = bool(phase_res.dis_label_x)

    if has_dis:
        traces.append(
            _make_phase_text_trace(
                phase_res.dis_label_x, phase_res.dis_label_y, phase_res.dis_label_text,
                phase_res.dis_label_hover, "BESS Phase Energy (kWh)", "bess_phase_labels",
                True, vis, "top center", "#4ADE80",
            )
        )
    if phase_res.chg_label_x:
        traces.append(
            _make_phase_text_trace(
                phase_res.chg_label_x, phase_res.chg_label_y, phase_res.chg_label_text,
                phase_res.chg_label_hover, "BESS Phase Energy (kWh)", "bess_phase_labels",
                not has_dis, vis, "bottom center", "#22D3EE",
            )
        )
    return traces


def build_solar_direct_label_traces(
    solar_res: SolarPhaseEventsResult,
    show_phase_labels: bool = False,
) -> List[go.Scatter]:
    """Returns legend-toggleable `Solar Direct Phase (kWh)` peak label trace for integrated dispatch."""
    if not solar_res.dir_label_x:
        return []
    vis: Any = True if show_phase_labels else "legendonly"
    return [
        _make_phase_text_trace(
            solar_res.dir_label_x, solar_res.dir_label_y, solar_res.dir_label_text,
            solar_res.dir_label_hover, "Solar Direct Phase (kWh)", "solar_direct_phase_labels",
            True, vis, "top center", "#FACC15",
        )
    ]


def build_solar_production_label_traces(
    solar_res: SolarPhaseEventsResult,
    show_phase_labels: bool = False,
) -> List[go.Scatter]:
    """Returns legend-toggleable `Solar Phase Energy (kWh)` peak label trace for standalone Solar Production."""
    if not solar_res.prod_label_x:
        return []
    vis: Any = True if show_phase_labels else "legendonly"
    return [
        _make_phase_text_trace(
            solar_res.prod_label_x, solar_res.prod_label_y, solar_res.prod_label_text,
            solar_res.prod_label_hover, "Solar Phase Energy (kWh)", "solar_prod_phase_labels",
            True, vis, "top center", "#FACC15",
        )
    ]


def build_grid_excess_label_traces(
    excess_res: GridExcessPhaseEventsResult,
    show_phase_labels: bool = False,
    y_offset_kw: float = 0.0,
) -> List[go.Scatter]:
    """Returns legend-toggleable `Grid Excess Phase (kWh)` peak label trace for integrated dispatch."""
    if not excess_res.label_x:
        return []
    vis: Any = True if show_phase_labels else "legendonly"
    shifted_y = [float(v) + float(y_offset_kw) for v in excess_res.label_y]
    return [
        _make_phase_text_trace(
            excess_res.label_x, shifted_y, excess_res.label_text,
            excess_res.label_hover, "Grid Excess Phase (kWh)", "grid_excess_phase_labels",
            True, vis, "top center", "#F87171",
        )
    ]
