"""
Public Solar phase extraction, window summaries, and 15-minute standalone DataFrame builders.
"""

from typing import Any, Dict, List, Optional

import numpy as np
import pandas as pd

from ...domain.models import CombinedSimulationResult
from .solar_core import (
    SOLAR_EVENT_LOG_COLUMNS,
    SolarPhaseEventsResult,
    _build_solar_phase_core,
)


STANDALONE_SOLAR_15MIN_COLUMNS: List[str] = [
    "Timestamp",
    "Solar Production AC (kW)",
    "Solar Production AC (kWh)",
    "Unclipped Potential (kW)",
    "Unclipped Potential (kWh)",
    "Clipped (kW)",
    "Clipped (kWh)",
    "Specific Yield (kWh/kWp)",
]


def extract_combined_solar_phase_events(
    sim_res: CombinedSimulationResult,
    threshold_kw: float = 0.1,
) -> SolarPhaseEventsResult:
    """Segments Solar Production and Solar Direct daylight phases from `CombinedSimulationResult`."""
    ts_raw = getattr(sim_res, "timestamps", None)
    n = len(ts_raw) if ts_raw is not None else 0
    cfg = getattr(sim_res, "system_config", None)
    if n == 0 or cfg is None or not getattr(cfg, "enable_solar", False):
        return SolarPhaseEventsResult(
            events_df=pd.DataFrame(columns=SOLAR_EVENT_LOG_COLUMNS),
            direct_hover_suffix=[""] * n,
            prod_hover_suffix=[""] * n,
            pot_hover_suffix=[""] * n,
        )

    raw_pot = getattr(sim_res, "solar_potential_kw", None)
    return _build_solar_phase_core(
        timestamps=ts_raw,
        solar_production_kw=sim_res.solar_gen_kw,
        solar_potential_kw=raw_pot if raw_pot is not None else sim_res.solar_gen_kw,
        solar_direct_kw=sim_res.solar_direct_kw,
        bess_charge_solar_kw=sim_res.bess_charge_solar_kw,
        solar_export_kw=sim_res.solar_export_kw,
        is_gap=getattr(sim_res, "is_gap", None),
        installed_kwp=float(getattr(getattr(sim_res, "solar_derivation", None), "installed_kwp", 0.0) or 0.0),
        standalone_mode=False,
        threshold_kw=threshold_kw,
    )


def extract_standalone_solar_phase_events(
    timestamps: Any,
    solar_production_kw: np.ndarray,
    solar_potential_kw: Optional[np.ndarray] = None,
    installed_kwp: float = 0.0,
    threshold_kw: float = 0.1,
) -> SolarPhaseEventsResult:
    """Consumption-independent Solar daylight segmentation for Sub-Tab 2 `Solar Production`."""
    return _build_solar_phase_core(
        timestamps=timestamps,
        solar_production_kw=solar_production_kw,
        solar_potential_kw=solar_potential_kw,
        installed_kwp=installed_kwp,
        standalone_mode=True,
        threshold_kw=threshold_kw,
    )


def summarize_solar_window_energy(
    timestamps: Any,
    start_ts: Any,
    end_ts: Any,
    solar_production_kw: np.ndarray,
    solar_potential_kw: Optional[np.ndarray] = None,
    solar_direct_kw: Optional[np.ndarray] = None,
    bess_charge_solar_kw: Optional[np.ndarray] = None,
    solar_export_kw: Optional[np.ndarray] = None,
    is_gap: Optional[np.ndarray] = None,
) -> Dict[str, float]:
    """Computes exact Solar Production, Direct Use, Battery Charge, Export, and Clipping over `[start_ts, end_ts]`."""
    empty = {
        "production_kwh": 0.0,
        "potential_kwh": 0.0,
        "clipped_kwh": 0.0,
        "direct_kwh": 0.0,
        "to_battery_kwh": 0.0,
        "export_kwh": 0.0,
        "peak_production_kw": 0.0,
        "peak_direct_kw": 0.0,
        "active_hours": 0.0,
    }
    if timestamps is None or len(timestamps) == 0:
        return empty

    ts = pd.DatetimeIndex(timestamps)
    n = len(ts)
    gap_b = (
        np.asarray(is_gap, dtype=bool)
        if is_gap is not None and len(is_gap) == n
        else np.zeros(n, dtype=bool)
    )
    win_mask = (ts >= pd.Timestamp(start_ts)) & (ts <= pd.Timestamp(end_ts)) & (~gap_b)
    if not np.any(win_mask):
        return empty

    dt = 0.25
    p_prod = np.maximum(0.0, np.asarray(solar_production_kw, dtype=float))[win_mask]
    p_pot_src = np.maximum(0.0, np.asarray(solar_potential_kw, dtype=float))[win_mask] if solar_potential_kw is not None else p_prod
    p_pot = np.maximum(p_prod, p_pot_src)

    prod_kwh = float(np.sum(p_prod) * dt)
    pot_kwh = float(np.sum(p_pot) * dt)
    dir_arr = np.maximum(0.0, np.asarray(solar_direct_kw, dtype=float))[win_mask] if solar_direct_kw is not None else np.zeros_like(p_prod)
    bess_arr = np.maximum(0.0, np.asarray(bess_charge_solar_kw, dtype=float))[win_mask] if bess_charge_solar_kw is not None else np.zeros_like(p_prod)
    exp_arr = np.maximum(0.0, np.asarray(solar_export_kw, dtype=float))[win_mask] if solar_export_kw is not None else np.zeros_like(p_prod)

    return {
        "production_kwh": prod_kwh,
        "potential_kwh": pot_kwh,
        "clipped_kwh": max(0.0, pot_kwh - prod_kwh),
        "direct_kwh": float(np.sum(dir_arr) * dt),
        "to_battery_kwh": float(np.sum(bess_arr) * dt),
        "export_kwh": float(np.sum(exp_arr) * dt),
        "peak_production_kw": float(np.max(p_prod)) if p_prod.size > 0 else 0.0,
        "peak_direct_kw": float(np.max(dir_arr)) if dir_arr.size > 0 else 0.0,
        "active_hours": float(np.sum(p_prod > 0.1) * dt),
    }


def build_standalone_solar_15min_df(
    timestamps: Any,
    solar_production_kw: np.ndarray,
    solar_potential_kw: Optional[np.ndarray] = None,
    installed_kwp: float = 0.0,
    start_ts: Optional[Any] = None,
    end_ts: Optional[Any] = None,
    step_hours: float = 0.25,
) -> pd.DataFrame:
    """Builds a complete 15-minute standalone Solar production DataFrame over `[start_ts, end_ts]` (including 0.0 nighttime intervals)."""
    if timestamps is None or len(timestamps) == 0:
        return pd.DataFrame(columns=STANDALONE_SOLAR_15MIN_COLUMNS)

    ts = pd.DatetimeIndex(timestamps)
    n = len(ts)
    p_prod_all = np.maximum(0.0, np.asarray(solar_production_kw, dtype=float))
    if len(p_prod_all) != n:
        p_prod_all = np.resize(p_prod_all, n)
    if solar_potential_kw is not None:
        p_pot_raw = np.maximum(0.0, np.asarray(solar_potential_kw, dtype=float))
        if len(p_pot_raw) != n:
            p_pot_raw = np.resize(p_pot_raw, n)
    else:
        p_pot_raw = p_prod_all
    p_pot_all = np.maximum(p_prod_all, p_pot_raw)

    mask = np.ones(n, dtype=bool)
    if start_ts is not None:
        mask &= ts >= pd.Timestamp(start_ts)
    if end_ts is not None:
        mask &= ts <= pd.Timestamp(end_ts)
    if not np.any(mask):
        return pd.DataFrame(columns=STANDALONE_SOLAR_15MIN_COLUMNS)

    dt = float(step_hours)
    ts_sel = ts[mask]
    prod_kw = p_prod_all[mask]
    pot_kw = p_pot_all[mask]
    clip_kw = np.maximum(0.0, pot_kw - prod_kw)

    prod_kwh = prod_kw * dt
    pot_kwh = pot_kw * dt
    clip_kwh = clip_kw * dt
    spec_y = (prod_kwh / float(installed_kwp)) if float(installed_kwp) > 0.0 else np.zeros_like(prod_kwh)

    return pd.DataFrame(
        {
            "Timestamp": ts_sel.strftime("%Y-%m-%d %H:%M"),
            "Solar Production AC (kW)": np.round(prod_kw, 2),
            "Solar Production AC (kWh)": np.round(prod_kwh, 3),
            "Unclipped Potential (kW)": np.round(pot_kw, 2),
            "Unclipped Potential (kWh)": np.round(pot_kwh, 3),
            "Clipped (kW)": np.round(clip_kw, 2),
            "Clipped (kWh)": np.round(clip_kwh, 3),
            "Specific Yield (kWh/kWp)": np.round(spec_y, 4),
        },
        columns=STANDALONE_SOLAR_15MIN_COLUMNS,
    )


__all__ = [
    "STANDALONE_SOLAR_15MIN_COLUMNS",
    "extract_combined_solar_phase_events",
    "extract_standalone_solar_phase_events",
    "summarize_solar_window_energy",
    "build_standalone_solar_15min_df",
]
