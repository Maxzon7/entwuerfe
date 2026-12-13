"""
Shared Solar daylight phase segmentation core (`simulation/events/solar_core.py`).
"""

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

import numpy as np
import pandas as pd

from ...domain.formatting import fmt_num
from .battery_events import _find_true_runs, _format_clock_span


SOLAR_EVENT_LOG_COLUMNS: List[str] = [
    "Phase #",
    "Start",
    "End",
    "Daylight (h)",
    "Solar Production AC (kWh)",
    "Solar Direct (kWh)",
    "To Battery (kWh)",
    "Grid Export (kWh)",
    "Unclipped Potential (kWh)",
    "Clipped (kWh)",
    "Peak AC (kW)",
    "Utilization / Split",
]

STANDALONE_SOLAR_LOG_COLUMNS: List[str] = [
    "Phase #",
    "Start",
    "End",
    "Daylight (h)",
    "Solar Production AC (kWh)",
    "Unclipped Potential (kWh)",
    "Clipped (kWh)",
    "Peak AC (kW)",
    "Specific Yield (kWh/kWp)",
]


@dataclass
class SolarPhaseEventsResult:
    """Container for segmented Solar daylight/production phases and Plotly overlay arrays."""

    events_df: pd.DataFrame
    direct_hover_suffix: List[str] = field(default_factory=list)
    prod_hover_suffix: List[str] = field(default_factory=list)
    pot_hover_suffix: List[str] = field(default_factory=list)
    dir_label_x: List[Any] = field(default_factory=list)
    dir_label_y: List[float] = field(default_factory=list)
    dir_label_text: List[str] = field(default_factory=list)
    dir_label_hover: List[str] = field(default_factory=list)
    prod_label_x: List[Any] = field(default_factory=list)
    prod_label_y: List[float] = field(default_factory=list)
    prod_label_text: List[str] = field(default_factory=list)
    prod_label_hover: List[str] = field(default_factory=list)


def _format_solar_allocation_split(
    prod_kwh: float,
    dir_kwh: float,
    bess_kwh: float,
    exp_kwh: float,
) -> str:
    """Builds a concise percentage split string for Solar AC generation use."""
    if prod_kwh <= 1e-6:
        return "Idle"
    parts: List[str] = []
    for label, val in (("Direct", dir_kwh), ("BESS", bess_kwh), ("Export", exp_kwh)):
        pct = (val / prod_kwh) * 100.0
        if pct >= 1.0:
            parts.append(f"{label} {pct:.0f}%")
    return " / ".join(parts) if parts else "Direct/Export"


def _fmt_kwh_label(kwh: float) -> str:
    """Formats concise chart peak labels (`kWh`)."""
    return f"{fmt_num(kwh, 0)} kWh" if kwh >= 10.0 else f"{fmt_num(kwh, 1)} kWh"


def _build_solar_phase_core(
    timestamps: Any,
    solar_production_kw: np.ndarray,
    solar_potential_kw: Optional[np.ndarray],
    solar_direct_kw: Optional[np.ndarray] = None,
    bess_charge_solar_kw: Optional[np.ndarray] = None,
    solar_export_kw: Optional[np.ndarray] = None,
    is_gap: Optional[np.ndarray] = None,
    installed_kwp: float = 0.0,
    standalone_mode: bool = False,
    threshold_kw: float = 0.1,
) -> SolarPhaseEventsResult:
    """Shared vectorized phase segmentation for coupled and standalone Solar views."""
    n = len(timestamps) if timestamps is not None else 0
    cols = STANDALONE_SOLAR_LOG_COLUMNS if standalone_mode else SOLAR_EVENT_LOG_COLUMNS
    empty_df = pd.DataFrame(columns=cols)
    if n == 0:
        return SolarPhaseEventsResult(events_df=empty_df)

    ts = pd.DatetimeIndex(timestamps)
    dt = 0.25

    p_prod = np.maximum(0.0, np.asarray(solar_production_kw, dtype=float))
    p_pot_raw = np.maximum(0.0, np.asarray(solar_potential_kw, dtype=float)) if solar_potential_kw is not None else p_prod
    p_pot = np.maximum(p_prod, p_pot_raw)

    gap_b = (
        np.asarray(is_gap, dtype=bool)
        if is_gap is not None and len(is_gap) == n
        else np.zeros(n, dtype=bool)
    )

    p_dir = np.maximum(0.0, np.asarray(solar_direct_kw, dtype=float)) if solar_direct_kw is not None else np.zeros(n, dtype=float)
    p_bess = np.maximum(0.0, np.asarray(bess_charge_solar_kw, dtype=float)) if bess_charge_solar_kw is not None else np.zeros(n, dtype=float)
    p_exp = np.maximum(0.0, np.asarray(solar_export_kw, dtype=float)) if solar_export_kw is not None else np.zeros(n, dtype=float)

    active_prod_mask = (np.maximum(p_prod, p_pot) > threshold_kw) & (~gap_b)
    prod_runs = _find_true_runs(active_prod_mask)

    direct_hover_suffix = [""] * n
    prod_hover_suffix = [""] * n
    pot_hover_suffix = [""] * n

    dir_lx: List[Any] = []
    dir_ly: List[float] = []
    dir_ltxt: List[str] = []
    dir_lhover: List[str] = []

    prod_lx: List[Any] = []
    prod_ly: List[float] = []
    prod_ltxt: List[str] = []
    prod_lhover: List[str] = []

    prod_energies = [float(np.sum(p_prod[s:e]) * dt) for s, e in prod_runs] if prod_runs else [0.0]
    min_prod_label_kwh = max(1.0, 0.01 * max(prod_energies))

    rows: List[Dict[str, Any]] = []
    for phase_num, (s, e) in enumerate(prod_runs, start=1):
        start_ts = pd.Timestamp(ts[s])
        end_ts = pd.Timestamp(ts[e - 1]) + pd.Timedelta(minutes=15)
        dur_h = round((e - s) * dt, 2)
        span_str = _format_clock_span(start_ts, end_ts)

        prod_kwh = float(np.sum(p_prod[s:e]) * dt)
        pot_kwh = float(np.sum(p_pot[s:e]) * dt)
        clip_kwh = max(0.0, pot_kwh - prod_kwh)
        peak_prod_idx = s + int(np.argmax(p_prod[s:e]))
        peak_prod_kw = float(p_prod[peak_prod_idx])

        if standalone_mode:
            prod_suffix = f" | Day/Phase: <b>{fmt_num(prod_kwh, 1)} kWh</b> ({fmt_num(dur_h, 2)} h, {span_str})"
            spec_y = (prod_kwh / float(installed_kwp)) if installed_kwp > 0.0 else 0.0
            rows.append(
                {
                    "Phase #": phase_num,
                    "Start": start_ts.strftime("%Y-%m-%d %H:%M"),
                    "End": end_ts.strftime("%Y-%m-%d %H:%M"),
                    "Daylight (h)": round(dur_h, 2),
                    "Solar Production AC (kWh)": round(prod_kwh, 1),
                    "Unclipped Potential (kWh)": round(pot_kwh, 1),
                    "Clipped (kWh)": round(clip_kwh, 1),
                    "Peak AC (kW)": round(peak_prod_kw, 1),
                    "Specific Yield (kWh/kWp)": round(spec_y, 2),
                }
            )
        else:
            dir_kwh = float(np.sum(p_dir[s:e]) * dt)
            bess_kwh = float(np.sum(p_bess[s:e]) * dt)
            exp_kwh = float(np.sum(p_exp[s:e]) * dt)
            split_str = _format_solar_allocation_split(prod_kwh, dir_kwh, bess_kwh, exp_kwh)
            prod_suffix = f" | Phase: <b>{fmt_num(prod_kwh, 1)} kWh</b> ({fmt_num(dur_h, 2)} h, {split_str})"
            rows.append(
                {
                    "Phase #": phase_num,
                    "Start": start_ts.strftime("%Y-%m-%d %H:%M"),
                    "End": end_ts.strftime("%Y-%m-%d %H:%M"),
                    "Daylight (h)": round(dur_h, 2),
                    "Solar Production AC (kWh)": round(prod_kwh, 1),
                    "Solar Direct (kWh)": round(dir_kwh, 1),
                    "To Battery (kWh)": round(bess_kwh, 1),
                    "Grid Export (kWh)": round(exp_kwh, 1),
                    "Unclipped Potential (kWh)": round(pot_kwh, 1),
                    "Clipped (kWh)": round(clip_kwh, 1),
                    "Peak AC (kW)": round(peak_prod_kw, 1),
                    "Utilization / Split": split_str,
                }
            )

        pot_suffix = f" | Day/Phase: <b>{fmt_num(pot_kwh, 1)} kWh</b>" + (
            f" (Clipped -{fmt_num(clip_kwh, 1)} kWh)" if clip_kwh >= 0.1 else ""
        )
        for k in range(s, e):
            if p_prod[k] > threshold_kw:
                prod_hover_suffix[k] = prod_suffix
            if p_pot[k] > threshold_kw:
                pot_hover_suffix[k] = pot_suffix

        if prod_kwh >= min_prod_label_kwh and peak_prod_kw > threshold_kw:
            prod_lx.append(ts[peak_prod_idx])
            prod_ly.append(peak_prod_kw)
            prod_ltxt.append(_fmt_kwh_label(prod_kwh))
            prod_lhover.append(
                f"Solar Production Phase: <b>{fmt_num(prod_kwh, 1)} kWh</b><br>"
                f"{start_ts.strftime('%Y-%m-%d %H:%M')} - {end_ts.strftime('%H:%M')} ({fmt_num(dur_h, 2)} h)<br>"
                f"Peak: {fmt_num(peak_prod_kw, 1)} kW AC"
                + (f" | Clipped: {fmt_num(clip_kwh, 1)} kWh" if clip_kwh >= 0.1 else "")
            )

    if not standalone_mode:
        dir_runs = _find_true_runs((p_dir > threshold_kw) & (~gap_b))
        dir_energies = [float(np.sum(p_dir[s:e]) * dt) for s, e in dir_runs] if dir_runs else [0.0]
        min_dir_label_kwh = max(1.0, 0.01 * max(dir_energies))
        for ds, de in dir_runs:
            d_start = pd.Timestamp(ts[ds])
            d_end = pd.Timestamp(ts[de - 1]) + pd.Timedelta(minutes=15)
            d_dur_h = round((de - ds) * dt, 2)
            d_kwh = float(np.sum(p_dir[ds:de]) * dt)
            d_peak_idx = ds + int(np.argmax(p_dir[ds:de]))
            d_peak_kw = float(p_dir[d_peak_idx])
            d_span = _format_clock_span(d_start, d_end)

            d_suffix = f" | Phase: <b>{fmt_num(d_kwh, 1)} kWh</b> ({fmt_num(d_dur_h, 2)} h, {d_span})"
            for k in range(ds, de):
                if p_dir[k] > threshold_kw:
                    direct_hover_suffix[k] = d_suffix

            if d_kwh >= min_dir_label_kwh and d_peak_kw > threshold_kw:
                dir_lx.append(ts[d_peak_idx])
                dir_ly.append(d_peak_kw)
                dir_ltxt.append(_fmt_kwh_label(d_kwh))
                dir_lhover.append(
                    f"Solar Direct Phase: <b>{fmt_num(d_kwh, 1)} kWh</b><br>"
                    f"{d_start.strftime('%Y-%m-%d %H:%M')} - {d_end.strftime('%H:%M')} ({fmt_num(d_dur_h, 2)} h)<br>"
                    f"Peak Direct: {fmt_num(d_peak_kw, 1)} kW"
                )

    events_df = pd.DataFrame(rows, columns=cols) if rows else empty_df
    return SolarPhaseEventsResult(
        events_df=events_df,
        direct_hover_suffix=direct_hover_suffix,
        prod_hover_suffix=prod_hover_suffix,
        pot_hover_suffix=pot_hover_suffix,
        dir_label_x=dir_lx,
        dir_label_y=dir_ly,
        dir_label_text=dir_ltxt,
        dir_label_hover=dir_lhover,
        prod_label_x=prod_lx,
        prod_label_y=prod_ly,
        prod_label_text=prod_ltxt,
        prod_label_hover=prod_lhover,
    )


__all__ = [
    "SOLAR_EVENT_LOG_COLUMNS",
    "STANDALONE_SOLAR_LOG_COLUMNS",
    "SolarPhaseEventsResult",
    "_format_solar_allocation_split",
    "_fmt_kwh_label",
    "_build_solar_phase_core",
]
