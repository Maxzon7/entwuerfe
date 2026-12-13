"""
Print-optimized Plotly light-mode theme adapter and Kaleido PNG data-URI exporter
(`ui_sandbox/Combined_sandbox/export/pdf/chart_snapshots.py`).
"""

import base64
import copy
from typing import Any, Dict, Optional

import plotly.graph_objects as go

from ...charts.financial_annual import create_financial_waterfall_bridge_figure
from ...charts.financial_tco import create_financial_tco_trajectory_figure
from ...charts.mix_and_utilization import (
    create_component_utilization_bars_figure,
    create_supply_mix_pie_figure,
)
from ...charts.scenario_financial import create_ab_15y_tco_comparison_figure
from ...domain.formatting import get_plotly_separators
from ...domain.models import CombinedScenarioSnapshot, CombinedSimulationResult
from ...simulation.analysis.utilization import compute_system_utilization_diagnostics
from .peak_week_chart import create_peak_week_dispatch_print_figure


_LIGHT_COLORS_TO_DARKEN = {
    "#F8FAFC": "#0F172A",
    "#E2E8F0": "#1E293B",
    "#CBD5E1": "#334155",
    "#94A3B8": "#475569",
    "#FACC15": "#D97706",
    "#C4B5FD": "#6D28D9",
    "#F87171": "#DC2626",
}


def _darken_color_if_light(color_val: Any) -> Any:
    """Replaces light-on-dark UI colors with crisp print-readable shades."""
    if not isinstance(color_val, str):
        return color_val
    upper = color_val.strip().upper()
    if upper in _LIGHT_COLORS_TO_DARKEN:
        return _LIGHT_COLORS_TO_DARKEN[upper]
    if "248, 250, 252" in color_val or "248,250,252" in color_val:
        return "rgba(100, 116, 139, 0.55)"
    if "255, 255, 255" in color_val or "255,255,255" in color_val:
        return "rgba(30, 41, 59, 0.35)"
    return color_val


def apply_print_light_theme(fig: go.Figure, height: Optional[int] = None) -> go.Figure:
    """Returns a deep-copied Plotly figure restyled for crisp light-mode A4 printing."""
    out = copy.deepcopy(fig)
    layout_updates: Dict[str, Any] = {
        "template": "plotly_white",
        "separators": get_plotly_separators(),
        "paper_bgcolor": "rgba(255, 255, 255, 0.0)",
        "plot_bgcolor": "rgba(255, 255, 255, 0.92)",
        "font": dict(color="#1E293B", family="Arial, Helvetica, sans-serif", size=11),
    }
    if height is not None:
        layout_updates["height"] = int(height)

    if out.layout.title and out.layout.title.text:
        layout_updates["title_font"] = dict(color="#0F172A", size=13)
    if out.layout.legend:
        layout_updates["legend_font"] = dict(color="#1E293B", size=10)
        layout_updates["legend_bgcolor"] = "rgba(255, 255, 255, 0.75)"

    out.update_layout(**layout_updates)

    for axis_key in list(out.layout.to_plotly_json().keys()):
        if axis_key.startswith("xaxis") or axis_key.startswith("yaxis"):
            axis_obj = getattr(out.layout, axis_key, None)
            if axis_obj is not None:
                axis_obj.update(
                    gridcolor="rgba(148, 163, 184, 0.28)",
                    zerolinecolor="rgba(100, 116, 139, 0.55)",
                    tickfont=dict(color="#334155", size=10),
                    title_font=dict(color="#1E293B", size=11),
                )

    for shape in out.layout.shapes or ():
        if getattr(shape, "line", None) and getattr(shape.line, "color", None):
            shape.line.color = _darken_color_if_light(shape.line.color)

    for ann in out.layout.annotations or ():
        if getattr(ann, "font", None) and getattr(ann.font, "color", None):
            ann.font.color = _darken_color_if_light(ann.font.color)

    for tr in out.data:
        tr_json = tr.to_plotly_json()
        if "line" in tr_json and isinstance(tr_json["line"], dict):
            col = tr_json["line"].get("color")
            if col:
                tr.line.color = _darken_color_if_light(col)
        if tr_json.get("type") == "pie" and getattr(tr, "textfont", None):
            tr.textfont.color = "#0F172A"

    return out


def render_plotly_png_data_uri(
    fig: go.Figure,
    width: int = 960,
    height: int = 400,
    scale: float = 2.0,
) -> Optional[str]:
    """Renders a Plotly figure to a base64 PNG data URI via Kaleido, or None if empty."""
    if fig is None or not fig.data:
        return None
    themed = apply_print_light_theme(fig, height=height)
    try:
        png_bytes = themed.to_image(format="png", width=width, height=height, scale=scale)
    except Exception:
        return None
    b64 = base64.b64encode(png_bytes).decode("ascii")
    return f"data:image/png;base64,{b64}"


def collect_report_chart_data_uris(
    sim_res: CombinedSimulationResult,
    saved_scenarios: Optional[Dict[str, CombinedScenarioSnapshot]] = None,
) -> Dict[str, str]:
    """Renders all applicable print-themed PNG chart snapshots for the PDF report."""
    charts: Dict[str, str] = {}

    dispatch_uri = render_plotly_png_data_uri(
        create_peak_week_dispatch_print_figure(sim_res),
        width=980,
        height=440 if sim_res.system_config.enable_battery else 330,
    )
    if dispatch_uri:
        charts["dispatch_peak_week"] = dispatch_uri

    diag = compute_system_utilization_diagnostics(sim_res)

    mix_uri = render_plotly_png_data_uri(
        create_supply_mix_pie_figure(diag),
        width=540,
        height=340,
    )
    if mix_uri:
        charts["supply_mix"] = mix_uri

    util_uri = render_plotly_png_data_uri(
        create_component_utilization_bars_figure(diag),
        width=560,
        height=340,
    )
    if util_uri:
        charts["asset_utilization"] = util_uri

    if sim_res.system_config.enable_financials and sim_res.financial_kpis is not None:
        tco_uri = render_plotly_png_data_uri(
            create_financial_tco_trajectory_figure(sim_res),
            width=980,
            height=480,
        )
        if tco_uri:
            charts["financial_tco"] = tco_uri

        wf_uri = render_plotly_png_data_uri(
            create_financial_waterfall_bridge_figure(sim_res),
            width=960,
            height=360,
        )
        if wf_uri:
            charts["financial_waterfall"] = wf_uri

    if isinstance(saved_scenarios, dict):
        snap_a = saved_scenarios.get("A")
        snap_b = saved_scenarios.get("B")
        if snap_a is not None or snap_b is not None:
            ab_uri = render_plotly_png_data_uri(
                create_ab_15y_tco_comparison_figure(snap_a, snap_b, height=350),
                width=960,
                height=350,
            )
            if ab_uri:
                charts["ab_tco_comparison"] = ab_uri

    return charts
