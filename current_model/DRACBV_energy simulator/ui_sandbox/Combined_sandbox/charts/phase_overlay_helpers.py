"""
Lightweight Plotly Text-Overlay Helpers for BESS & Solar Phase Energies
(`charts/phase_overlay_helpers.py`).

Produces compact Python-list-backed `go.Scatter(mode="text")` traces so 60 FPS
WebGL dispatch traces stay untouched and `dispatch_and_mix_charts.py` stays well
below the 960-line architectural limit.
"""

from typing import Any, Dict, List, Optional
import numpy as np
import plotly.graph_objects as go

from ..combined_sandbox_engine import (
    BessPhaseEventsResult,
    GridExcessPhaseEventsResult,
    SolarPhaseEventsResult,
)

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


def _mask_gap_for_webgl_fill(arr: np.ndarray, gap_b: np.ndarray) -> np.ndarray:
    """
    Masks measurement data gaps for WebGL Scattergl traces that use fill='tozeroy'.
    Sets interior gap indices to NaN (preserving blank breaks) while anchoring the
    first and last index of multi-step gaps (>2 steps) to 0.0 so WebGL never draws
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
    for s, e in zip(starts, ends):
        if (e - s) > 2:
            out[s] = np.float32(0.0)
            out[s + 1 : e - 1] = np.nan
            out[e - 1] = np.float32(0.0)
        else:
            out[s:e] = np.nan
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
) -> List[go.Scatter]:
    """Returns legend-toggleable `Grid Excess Phase (kWh)` peak label trace for integrated dispatch."""
    if not excess_res.label_x:
        return []
    vis: Any = True if show_phase_labels else "legendonly"
    return [
        _make_phase_text_trace(
            excess_res.label_x, excess_res.label_y, excess_res.label_text,
            excess_res.label_hover, "Grid Excess Phase (kWh)", "grid_excess_phase_labels",
            True, vis, "top center", "#F87171",
        )
    ]
