"""
Vectorized Grid Excess Phase Segmentation (`engine/grid_excess_phase_events.py`).

Extracts contiguous Grid Excess (unmet overload above Grid Limit) phases from
15-minute `CombinedSimulationResult` arrays (`dt = 0.25 h`) without modifying the
core dispatch simulation kernel.
Provides:
  - Per-interval hover suffixes (`excess_hover_suffix`) matching Solar & BESS tooltips
  - Peak label anchor coordinates (`label_x`, `label_y`, `label_text`, `label_hover`)
  - Event summary DataFrame (`events_df`) and arbitrary time-window aggregation
"""

from dataclasses import dataclass, field
import math
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import pandas as pd

from .bess_phase_events import (
    _bridge_short_idle_gaps,
    _find_true_runs,
    _format_clock_span,
)
from .formatting import fmt_num
from .models_and_presets import CombinedSimulationResult


GRID_EXCESS_EVENT_LOG_COLUMNS: List[str] = [
    "Phase #",
    "Start",
    "End",
    "Duration (h)",
    "Excess Energy (kWh)",
    "Peak Excess (kW)",
    "Avg Excess (kW)",
    "Peak Facility Load (kW)",
    "Grid Limit (kW)",
]


@dataclass
class GridExcessPhaseEventsResult:
    """Container for segmented Grid Excess phases and Plotly overlay arrays."""

    events_df: pd.DataFrame
    excess_hover_suffix: List[str] = field(default_factory=list)
    label_x: List[Any] = field(default_factory=list)
    label_y: List[float] = field(default_factory=list)
    label_text: List[str] = field(default_factory=list)
    label_hover: List[str] = field(default_factory=list)


def extract_grid_excess_phase_events(
    sim_res: CombinedSimulationResult,
    threshold_kw: float = 0.05,
    merge_gap_steps: int = 0,
) -> GridExcessPhaseEventsResult:
    """
    Segments 15-minute Grid Excess (`unmet_overload_kw > threshold_kw`) into discrete
    overload phases, computing excess energy (`kWh`), duration (`h`), peak/average
    power (`kW`), hover suffixes, and peak label anchors.
    """
    ts_raw = getattr(sim_res, "timestamps", None)
    n = len(ts_raw) if ts_raw is not None else 0
    empty_df = pd.DataFrame(columns=GRID_EXCESS_EVENT_LOG_COLUMNS)
    raw_unmet = getattr(sim_res, "unmet_overload_kw", None)
    if n == 0 or raw_unmet is None or len(raw_unmet) != n:
        return GridExcessPhaseEventsResult(
            events_df=empty_df,
            excess_hover_suffix=[""] * n,
        )

    ts = pd.DatetimeIndex(ts_raw)
    dt = 0.25

    p_exc = np.maximum(0.0, np.asarray(raw_unmet, dtype=float))
    raw_load = getattr(sim_res, "load_kw", None)
    p_load = (
        np.maximum(0.0, np.asarray(raw_load, dtype=float))
        if raw_load is not None and len(raw_load) == n
        else np.empty(0, dtype=float)
    )
    cfg = getattr(sim_res, "system_config", None)
    grid_lim = float(getattr(cfg, "grid_limit_kw", 0.0) or 0.0)

    is_gap = getattr(sim_res, "is_gap", None)
    gap_b = (
        np.asarray(is_gap, dtype=bool)
        if is_gap is not None and len(is_gap) == n
        else np.zeros(n, dtype=bool)
    )

    exc_raw = (p_exc > threshold_kw) & (~gap_b)
    if merge_gap_steps > 0:
        exc_mask = _bridge_short_idle_gaps(exc_raw, gap_b, merge_gap_steps)
    else:
        exc_mask = exc_raw

    runs = _find_true_runs(exc_mask)
    excess_hover_suffix = [""] * n
    if not runs:
        return GridExcessPhaseEventsResult(
            events_df=empty_df,
            excess_hover_suffix=excess_hover_suffix,
        )

    run_energies = [float(np.sum(p_exc[s:e]) * dt) for s, e in runs]
    min_label_kwh = max(0.5, 0.01 * max(run_energies))

    lx: List[Any] = []
    ly: List[float] = []
    ltxt: List[str] = []
    lhover: List[str] = []
    rows: List[Dict[str, Any]] = []

    for phase_num, (s, e) in enumerate(runs, start=1):
        start_ts = pd.Timestamp(ts[s])
        end_ts = pd.Timestamp(ts[e - 1]) + pd.Timedelta(minutes=15)
        dur_h = round((e - s) * dt, 2)
        energy_kwh = float(np.sum(p_exc[s:e]) * dt)
        peak_idx = s + int(np.argmax(p_exc[s:e]))
        peak_exc_kw = float(p_exc[peak_idx])
        avg_exc_kw = energy_kwh / max(dur_h, dt)
        peak_load_kw = (
            float(np.max(p_load[s:e]))
            if p_load.size == n
            else peak_exc_kw + grid_lim
        )
        span_str = _format_clock_span(start_ts, end_ts)

        suffix = f" | Phase: <b>{fmt_num(energy_kwh, 1)} kWh</b> ({fmt_num(dur_h, 2)} h, {span_str})"
        for k in range(s, e):
            if not gap_b[k]:
                excess_hover_suffix[k] = suffix

        if energy_kwh >= min_label_kwh and peak_exc_kw > threshold_kw:
            lbl_val = f"{fmt_num(energy_kwh, 0)} kWh" if energy_kwh >= 10.0 else f"{fmt_num(energy_kwh, 1)} kWh"
            lx.append(ts[peak_idx])
            ly.append(peak_exc_kw)
            ltxt.append(lbl_val)
            lhover.append(
                f"Grid Excess Phase: <b>{fmt_num(energy_kwh, 1)} kWh</b><br>"
                f"{start_ts.strftime('%Y-%m-%d %H:%M')} - {end_ts.strftime('%H:%M')} ({fmt_num(dur_h, 2)} h)<br>"
                f"Peak Excess: {fmt_num(peak_exc_kw, 1)} kW | Peak Load: {fmt_num(peak_load_kw, 1)} kW (Limit {fmt_num(grid_lim, 0)} kW)"
            )

        rows.append(
            {
                "Phase #": phase_num,
                "Start": start_ts.strftime("%Y-%m-%d %H:%M"),
                "End": end_ts.strftime("%Y-%m-%d %H:%M"),
                "Duration (h)": round(dur_h, 2),
                "Excess Energy (kWh)": round(energy_kwh, 1),
                "Peak Excess (kW)": round(peak_exc_kw, 1),
                "Avg Excess (kW)": round(avg_exc_kw, 1),
                "Peak Facility Load (kW)": round(peak_load_kw, 1),
                "Grid Limit (kW)": round(grid_lim, 1),
            }
        )

    events_df = pd.DataFrame(rows, columns=GRID_EXCESS_EVENT_LOG_COLUMNS) if rows else empty_df
    return GridExcessPhaseEventsResult(
        events_df=events_df,
        excess_hover_suffix=excess_hover_suffix,
        label_x=lx,
        label_y=ly,
        label_text=ltxt,
        label_hover=lhover,
    )


def summarize_grid_excess_window_energy(
    sim_res: CombinedSimulationResult,
    start_ts: Any,
    end_ts: Any,
) -> Dict[str, float]:
    """Computes exact Grid Excess energy, peak excess power, and overload hours across `[start_ts, end_ts]`."""
    empty_summary = {
        "excess_kwh": 0.0,
        "peak_excess_kw": 0.0,
        "excess_hours": 0.0,
        "hours_covered": 0.0,
    }
    ts_raw = getattr(sim_res, "timestamps", None)
    raw_unmet = getattr(sim_res, "unmet_overload_kw", None)
    if ts_raw is None or len(ts_raw) == 0 or raw_unmet is None or len(raw_unmet) != len(ts_raw):
        return empty_summary

    ts = pd.DatetimeIndex(ts_raw)
    n = len(ts)
    is_gap = getattr(sim_res, "is_gap", None)
    gap_b = (
        np.asarray(is_gap, dtype=bool)
        if is_gap is not None and len(is_gap) == n
        else np.zeros(n, dtype=bool)
    )
    win_mask = (ts >= pd.Timestamp(start_ts)) & (ts <= pd.Timestamp(end_ts)) & (~gap_b)
    if not np.any(win_mask):
        return empty_summary

    dt = 0.25
    p_exc = np.maximum(0.0, np.asarray(raw_unmet, dtype=float))[win_mask]
    return {
        "excess_kwh": float(np.sum(p_exc) * dt),
        "peak_excess_kw": float(np.max(p_exc)) if p_exc.size > 0 else 0.0,
        "excess_hours": float(np.sum(p_exc > 0.05) * dt),
        "hours_covered": float(np.sum(win_mask) * dt),
    }


def compute_preliminary_single_phase_sizing(
    net_load_kw: np.ndarray,
    grid_limit_kw: float,
    round_trip_efficiency_pct: float,
    usable_dod_frac: float,
    step_hours: float = 0.25,
    is_gap: Optional[np.ndarray] = None,
) -> Tuple[float, float]:
    """
    Computes the Preliminary single-phase control sizing from the single largest
    continuous Grid Excess phase above Grid Limit:
      Returns `(preliminary_gross_kwh, single_event_net_kwh)` where:
        - `preliminary_gross_kwh` is the minimum nameplate capacity (ceiled to 0.1 kWh)
          required to deliver `single_event_net_kwh` under the configured full SoC
          window (`usable_dod_frac`) and discharge efficiency (`sqrt(RTE)`).
        - `single_event_net_kwh` is the raw net energy (kWh) of that single phase
          under an ideal 100% battery.
    """
    p = np.maximum(0.0, np.nan_to_num(np.asarray(net_load_kw, dtype=float), nan=0.0))
    n = len(p)
    if n == 0:
        return 0.0, 0.0
    if is_gap is not None and len(is_gap) == n:
        p = np.where(np.asarray(is_gap, dtype=bool), 0.0, p)

    over = np.maximum(0.0, p - float(grid_limit_kw))
    runs = _find_true_runs(over > 0.0)
    if not runs:
        return 0.0, 0.0

    dt = float(step_hours)
    single_net_kwh = max(float(np.sum(over[s:e]) * dt) for s, e in runs)
    if single_net_kwh <= 0.0:
        return 0.0, 0.0

    rte = float(np.clip(round_trip_efficiency_pct, 50.0, 100.0)) / 100.0
    eta_dis = math.sqrt(rte)
    dod = max(0.05, float(usable_dod_frac))
    gross_raw = single_net_kwh / (eta_dis * dod)
    prelim_gross_kwh = round(math.ceil(gross_raw * 10.0 - 1e-9) / 10.0, 1)
    return prelim_gross_kwh, round(single_net_kwh, 1)
