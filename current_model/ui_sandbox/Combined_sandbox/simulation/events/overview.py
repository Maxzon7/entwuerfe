"""
Unified Phase Overview Engine (`simulation/events/overview.py`).

Pure-Python, vectorized aggregator uniting Grid Excess, Solar Production, and
Battery Charge/Discharge phase events into At-a-Glance summary and unified timeline tables.
"""

from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Tuple

import pandas as pd

from ...domain.formatting import fmt_num
from ...domain.models import CombinedSimulationResult
from .battery_events import BessPhaseEventsResult, extract_bess_phase_events
from .grid_excess_events import (
    GridExcessPhaseEventsResult,
    extract_grid_excess_phase_events,
)
from .solar_core import SolarPhaseEventsResult
from .solar_events import extract_combined_solar_phase_events


PHASE_TYPE_ORDER: Tuple[str, ...] = (
    "Grid Excess",
    "Solar Production",
    "Battery Discharge",
    "Battery Charge",
)

PHASE_SUMMARY_COLUMNS: List[str] = [
    "Phase Type",
    "Phases (#)",
    "Total Energy (kWh)",
    "Total Duration (h)",
    "Avg Phase (kWh)",
    "Largest Phase (kWh)",
    "Peak Power (kW)",
]

UNIFIED_PHASE_COLUMNS: List[str] = [
    "Phase ID",
    "Type",
    "Start",
    "End",
    "Duration (h)",
    "Energy (kWh)",
    "Peak Power (kW)",
    "Avg Power (kW)",
    "Details / Context",
]

SORT_OPTIONS: Tuple[str, ...] = (
    "Chronological (Start)",
    "Largest Energy (kWh)",
    "Longest Duration (h)",
    "Highest Peak (kW)",
)


@dataclass
class UnifiedPhaseOverviewResult:
    """Container holding unified phase tables and underlying component phase results."""

    summary_df: pd.DataFrame
    unified_events_df: pd.DataFrame
    grid_excess_res: GridExcessPhaseEventsResult
    solar_res: SolarPhaseEventsResult
    bess_res: BessPhaseEventsResult


def _build_unified_rows(
    excess_res: GridExcessPhaseEventsResult,
    solar_res: SolarPhaseEventsResult,
    bess_res: BessPhaseEventsResult,
) -> List[Dict[str, Any]]:
    """Normalizes component phase DataFrames into a single unified schema."""
    rows: List[Dict[str, Any]] = []

    if not excess_res.events_df.empty:
        df_e = excess_res.events_df
        for p_num, s_str, e_str, dur_h, exc_kwh, pk_exc, avg_exc, pk_load, g_lim in zip(
            df_e["Phase #"].tolist(),
            df_e["Start"].tolist(),
            df_e["End"].tolist(),
            df_e["Duration (h)"].tolist(),
            df_e["Excess Energy (kWh)"].tolist(),
            df_e["Peak Excess (kW)"].tolist(),
            df_e["Avg Excess (kW)"].tolist(),
            df_e["Peak Facility Load (kW)"].tolist(),
            df_e["Grid Limit (kW)"].tolist(),
        ):
            rows.append(
                {
                    "Phase ID": f"GE-{int(p_num)}",
                    "Type": "Grid Excess",
                    "Start": str(s_str),
                    "End": str(e_str),
                    "Duration (h)": float(dur_h),
                    "Energy (kWh)": float(exc_kwh),
                    "Peak Power (kW)": float(pk_exc),
                    "Avg Power (kW)": float(avg_exc),
                    "Details / Context": (
                        f"Peak Load {fmt_num(float(pk_load), 1)} kW "
                        f"vs. {fmt_num(float(g_lim), 0)} kW Limit"
                    ),
                }
            )

    if not solar_res.events_df.empty:
        df_s = solar_res.events_df
        for p_num, s_str, e_str, dur_h_raw, prod_kwh_raw, dir_kwh_raw, pk_ac, util_split in zip(
            df_s["Phase #"].tolist(),
            df_s["Start"].tolist(),
            df_s["End"].tolist(),
            df_s["Daylight (h)"].tolist(),
            df_s["Solar Production AC (kWh)"].tolist(),
            df_s["Solar Direct (kWh)"].tolist(),
            df_s["Peak AC (kW)"].tolist(),
            df_s["Utilization / Split"].tolist(),
        ):
            dur_h = float(dur_h_raw)
            prod_kwh = float(prod_kwh_raw)
            dir_kwh = float(dir_kwh_raw)
            rows.append(
                {
                    "Phase ID": f"PV-{int(p_num)}",
                    "Type": "Solar Production",
                    "Start": str(s_str),
                    "End": str(e_str),
                    "Duration (h)": dur_h,
                    "Energy (kWh)": prod_kwh,
                    "Peak Power (kW)": float(pk_ac),
                    "Avg Power (kW)": round(prod_kwh / max(dur_h, 0.25), 1),
                    "Details / Context": f"{util_split} | Direct {fmt_num(dir_kwh, 0)} kWh",
                }
            )

    if not bess_res.events_df.empty:
        df_b = bess_res.events_df
        for p_num, b_type_raw, s_str, e_str, dur_h, e_ac, pk_p, avg_p, soc_s, soc_e, soc_d, chg_role in zip(
            df_b["Phase #"].tolist(),
            df_b["Type"].tolist(),
            df_b["Start"].tolist(),
            df_b["End"].tolist(),
            df_b["Duration (h)"].tolist(),
            df_b["Energy AC (kWh)"].tolist(),
            df_b["Peak Power (kW)"].tolist(),
            df_b["Avg Power (kW)"].tolist(),
            df_b["Start SoC (%)"].tolist(),
            df_b["End SoC (%)"].tolist(),
            df_b["SoC Delta (%)"].tolist(),
            df_b["Charge Source / Role"].tolist(),
        ):
            b_type = str(b_type_raw)
            if b_type == "Discharge":
                p_type = "Battery Discharge"
                pid = f"BD-{int(p_num)}"
                ctx = (
                    f"SoC {fmt_num(float(soc_s), 1)}% -> "
                    f"{fmt_num(float(soc_e), 1)}% ({fmt_num(float(soc_d), 1)}%)"
                )
            else:
                p_type = "Battery Charge"
                pid = f"BC-{int(p_num)}"
                ctx = (
                    f"{chg_role} | "
                    f"SoC {fmt_num(float(soc_s), 1)}% -> {fmt_num(float(soc_e), 1)}%"
                )
            rows.append(
                {
                    "Phase ID": pid,
                    "Type": p_type,
                    "Start": str(s_str),
                    "End": str(e_str),
                    "Duration (h)": float(dur_h),
                    "Energy (kWh)": float(e_ac),
                    "Peak Power (kW)": float(pk_p),
                    "Avg Power (kW)": float(avg_p),
                    "Details / Context": ctx,
                }
            )

    return rows


def build_phase_summary_table(
    unified_df: pd.DataFrame,
    sim_res: CombinedSimulationResult,
    start_ts: Any = None,
    end_ts: Any = None,
) -> pd.DataFrame:
    """
    Builds the compact At-a-Glance summary table across Grid Excess, Solar Production,
    Battery Discharge, and Battery Charge for the active window.
    """
    df_win = unified_df
    if not unified_df.empty and (start_ts is not None or end_ts is not None):
        s_dt = pd.to_datetime(unified_df["Start"])
        e_dt = pd.to_datetime(unified_df["End"])
        mask = pd.Series(True, index=unified_df.index)
        if start_ts is not None:
            mask &= e_dt >= pd.Timestamp(start_ts)
        if end_ts is not None:
            mask &= s_dt <= pd.Timestamp(end_ts)
        df_win = unified_df.loc[mask]

    cfg = getattr(sim_res, "system_config", None)
    active_types: List[str] = ["Grid Excess"]
    if cfg is not None and getattr(cfg, "enable_solar", False):
        active_types.append("Solar Production")
    if cfg is not None and getattr(cfg, "enable_battery", False):
        active_types.extend(["Battery Discharge", "Battery Charge"])

    summary_rows: List[Dict[str, Any]] = []
    for p_type in active_types:
        sub = df_win[df_win["Type"] == p_type] if not df_win.empty else df_win
        cnt = int(len(sub))
        tot_kwh = round(float(sub["Energy (kWh)"].sum()), 1) if cnt > 0 else 0.0
        tot_h = round(float(sub["Duration (h)"].sum()), 2) if cnt > 0 else 0.0
        avg_kwh = round(tot_kwh / cnt, 1) if cnt > 0 else 0.0
        max_kwh = round(float(sub["Energy (kWh)"].max()), 1) if cnt > 0 else 0.0
        peak_kw = round(float(sub["Peak Power (kW)"].max()), 1) if cnt > 0 else 0.0
        summary_rows.append(
            {
                "Phase Type": p_type,
                "Phases (#)": cnt,
                "Total Energy (kWh)": tot_kwh,
                "Total Duration (h)": tot_h,
                "Avg Phase (kWh)": avg_kwh,
                "Largest Phase (kWh)": max_kwh,
                "Peak Power (kW)": peak_kw,
            }
        )

    return pd.DataFrame(summary_rows, columns=PHASE_SUMMARY_COLUMNS)


def build_unified_phase_overview(
    sim_res: CombinedSimulationResult,
    merge_bess_gap_steps: int = 0,
    merge_excess_gap_steps: int = 0,
) -> UnifiedPhaseOverviewResult:
    """
    Aggregates Grid Excess, Solar, and Battery Charge/Discharge phases from
    `CombinedSimulationResult` into a single `UnifiedPhaseOverviewResult`.
    """
    excess_res = extract_grid_excess_phase_events(sim_res, merge_gap_steps=merge_excess_gap_steps)
    solar_res = extract_combined_solar_phase_events(sim_res)
    bess_res = extract_bess_phase_events(sim_res, merge_gap_steps=merge_bess_gap_steps)

    rows = _build_unified_rows(excess_res, solar_res, bess_res)
    if rows:
        unified_df = pd.DataFrame(rows, columns=UNIFIED_PHASE_COLUMNS)
        unified_df = unified_df.sort_values(
            by=["Start", "Type", "Phase ID"],
            ascending=[True, True, True],
        ).reset_index(drop=True)
    else:
        unified_df = pd.DataFrame(columns=UNIFIED_PHASE_COLUMNS)

    summary_df = build_phase_summary_table(unified_df, sim_res)
    return UnifiedPhaseOverviewResult(
        summary_df=summary_df,
        unified_events_df=unified_df,
        grid_excess_res=excess_res,
        solar_res=solar_res,
        bess_res=bess_res,
    )


def filter_and_sort_unified_phases(
    unified_df: pd.DataFrame,
    phase_types: Optional[List[str]] = None,
    start_ts: Any = None,
    end_ts: Any = None,
    min_energy_kwh: float = 0.0,
    sort_by: str = "Chronological (Start)",
) -> pd.DataFrame:
    """Filters and sorts the unified phase DataFrame according to user explorer settings."""
    if unified_df.empty:
        return unified_df.copy()

    mask = pd.Series(True, index=unified_df.index)
    if phase_types is not None:
        mask &= unified_df["Type"].isin(phase_types)
    if start_ts is not None or end_ts is not None:
        s_dt = pd.to_datetime(unified_df["Start"])
        e_dt = pd.to_datetime(unified_df["End"])
        if start_ts is not None:
            mask &= e_dt >= pd.Timestamp(start_ts)
        if end_ts is not None:
            mask &= s_dt <= pd.Timestamp(end_ts)
    if min_energy_kwh > 0.0:
        mask &= unified_df["Energy (kWh)"] >= float(min_energy_kwh)

    df_out = unified_df.loc[mask].copy()
    if df_out.empty:
        return df_out

    if sort_by == "Largest Energy (kWh)":
        df_out = df_out.sort_values(by=["Energy (kWh)", "Start"], ascending=[False, True])
    elif sort_by == "Longest Duration (h)":
        df_out = df_out.sort_values(by=["Duration (h)", "Energy (kWh)"], ascending=[False, False])
    elif sort_by == "Highest Peak (kW)":
        df_out = df_out.sort_values(by=["Peak Power (kW)", "Energy (kWh)"], ascending=[False, False])
    else:
        df_out = df_out.sort_values(by=["Start", "Type", "Phase ID"], ascending=[True, True, True])

    return df_out.reset_index(drop=True)


def compute_event_chart_focus_window(
    start_str: Any,
    end_str: Any,
    min_ts: Any,
    max_ts: Any,
    pad_hours: float = 12.0,
) -> Tuple[str, str, str, str]:
    """
    Computes clamped chart focus window `[win_start_iso, win_end_iso]` and exact
    highlight bounds `[hl_start_iso, hl_end_iso]` for a selected phase event.
    """
    ev_start = pd.Timestamp(start_str)
    ev_end = pd.Timestamp(end_str)
    if ev_end <= ev_start:
        ev_end = ev_start + pd.Timedelta(minutes=15)

    t_min = pd.Timestamp(min_ts)
    t_max = pd.Timestamp(max_ts)
    pad = pd.Timedelta(hours=max(0.5, float(pad_hours)))

    win_start = max(t_min, ev_start - pad)
    win_end = min(t_max, ev_end + pad)
    if win_end <= win_start:
        win_start, win_end = t_min, t_max

    return (
        win_start.isoformat(),
        win_end.isoformat(),
        ev_start.isoformat(),
        ev_end.isoformat(),
    )


__all__ = [
    "PHASE_TYPE_ORDER",
    "PHASE_SUMMARY_COLUMNS",
    "UNIFIED_PHASE_COLUMNS",
    "SORT_OPTIONS",
    "UnifiedPhaseOverviewResult",
    "build_phase_summary_table",
    "build_unified_phase_overview",
    "filter_and_sort_unified_phases",
    "compute_event_chart_focus_window",
]
