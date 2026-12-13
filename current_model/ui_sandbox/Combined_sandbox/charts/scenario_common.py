"""
Shared theme, palette, currency resolution, and snapshot helpers for Scenario Comparison charts
(`ui_sandbox/Combined_sandbox/charts/scenario_common.py`).
"""

from typing import List, Optional, Sequence, Tuple
import plotly.graph_objects as go

from ..domain.formatting import get_plotly_separators
from ..domain.models import CombinedScenarioSnapshot
from ..scenarios.snapshots import SCENARIO_COMPARISON_PALETTE, normalize_scenario_list


BASELINE_LINE_COLOR = "#F87171"

_MARKER_SYMBOLS: Tuple[str, ...] = (
    "circle",
    "diamond",
    "square",
    "triangle-up",
    "cross",
    "pentagon",
)


def _resolve_snapshot_currency(
    snap_a: Optional[CombinedScenarioSnapshot] = None,
    snap_b: Optional[CombinedScenarioSnapshot] = None,
    scenarios: Optional[Sequence[CombinedScenarioSnapshot]] = None,
) -> Tuple[str, str, str]:
    """Resolves `(currency_code, prefix_symbol, unit_label)` from available snapshots."""
    items = normalize_scenario_list(snap_a, snap_b, scenarios=scenarios)
    ref = items[0] if items else None
    curr = str(getattr(getattr(ref, "financial_config", None), "currency_code", "EUR") or "EUR")
    if curr == "EUR":
        return "EUR", "€", "€"
    if curr == "USD":
        return "USD", "$", "USD"
    return curr, f"{curr} ", curr


def _short_slot_label(slot_id: str, name: str, max_len: int = 24) -> str:
    """Formats a unique, concise axis/legend label for any scenario snapshot."""
    clean = (name or f"Scenario {slot_id}").strip()
    prefix = f"{slot_id}: "
    if clean.upper().startswith(f"SCENARIO {slot_id.upper()}:"):
        clean = clean[len(f"SCENARIO {slot_id}:"):].strip()
    elif clean.upper().startswith(f"{slot_id.upper()}:"):
        clean = clean[len(f"{slot_id}:"):].strip()
    label = f"{prefix}{clean}" if clean else f"Scenario {slot_id}"
    return (label[: max_len - 1] + "…") if len(label) > max_len else label


def _palette_style(idx: int) -> Tuple[str, str]:
    """Returns `(hex_color, marker_symbol)` for scenario index `idx`."""
    color = SCENARIO_COMPARISON_PALETTE[idx % len(SCENARIO_COMPARISON_PALETTE)]
    marker = _MARKER_SYMBOLS[idx % len(_MARKER_SYMBOLS)]
    return color, marker


def _apply_comparison_layout(
    fig: go.Figure,
    title_text: str,
    height: int,
    *,
    barmode: Optional[str] = None,
    margin_t: int = 128,
    margin_l: int = 58,
    legend_y: float = 1.08,
    hovermode: Optional[str] = None,
) -> None:
    """Applies unified dark Plotly theme, spacing, and top horizontal legend without title overlap."""
    layout_kwargs = dict(
        template="plotly_dark",
        separators=get_plotly_separators(),
        height=height,
        margin=dict(l=margin_l, r=25, t=max(margin_t, 120), b=45),
        paper_bgcolor="rgba(15, 23, 42, 0.0)",
        plot_bgcolor="rgba(15, 23, 42, 0.45)",
        title=dict(text=title_text, font=dict(size=15, color="#F8FAFC"), x=0.0, y=0.98, yanchor="top"),
        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=legend_y,
            xanchor="left",
            x=0.0,
            bgcolor="rgba(0,0,0,0)",
            font=dict(size=11),
        ),
    )
    if barmode is not None:
        layout_kwargs["barmode"] = barmode
    if hovermode is not None:
        layout_kwargs["hovermode"] = hovermode
    fig.update_layout(**layout_kwargs)


def _empty_comparison_figure(
    title: str,
    height: int = 420,
    message: str = "Save Scenario A and/or Scenario B to render this comparison chart.",
) -> go.Figure:
    """Returns a styled empty Plotly placeholder figure when no matching snapshot exists."""
    fig = go.Figure()
    fig.add_annotation(
        text=message,
        xref="paper",
        yref="paper",
        x=0.5,
        y=0.5,
        showarrow=False,
        font=dict(size=14, color="#94A3B8"),
    )
    _apply_comparison_layout(fig, title, height, margin_t=70)
    fig.update_xaxes(visible=False)
    fig.update_yaxes(visible=False)
    return fig


def _fin_snapshots(
    snap_a: Optional[CombinedScenarioSnapshot] = None,
    snap_b: Optional[CombinedScenarioSnapshot] = None,
    scenarios: Optional[Sequence[CombinedScenarioSnapshot]] = None,
) -> List[CombinedScenarioSnapshot]:
    """Filters ordered snapshots to those with Financials enabled."""
    return [
        s
        for s in normalize_scenario_list(snap_a, snap_b, scenarios=scenarios)
        if getattr(s.system_config, "enable_financials", False) and s.financial_kpis is not None
    ]
