"""
Load profile session state accessors, gap/slice extraction, and cache invalidation
(`ui_sandbox/Combined_sandbox/state/load_state.py`).
"""

from typing import Tuple
import numpy as np
import pandas as pd
import streamlit as st

try:
    from ui_sandbox.Currentsituation_sandbox.engine.config_and_models import LoadSeries2025
    from ui_sandbox.Currentsituation_sandbox.engine.consumption_pipeline import normalize_load_profile_2025
except ImportError:
    from current_model.ui_sandbox.Currentsituation_sandbox.engine.config_and_models import LoadSeries2025
    from current_model.ui_sandbox.Currentsituation_sandbox.engine.consumption_pipeline import (
        normalize_load_profile_2025,
    )

from ..domain.constants import ENGINE_VERSION
from .fingerprints import _load_fingerprint


def _create_empty_load_series_2025() -> LoadSeries2025:
    """Returns a valid 35,040-step all-zero 2025 LoadSeries2025 for a clean zero-start baseline."""
    ts = pd.date_range("2025-01-01 00:00:00", "2025-12-31 23:45:00", freq="15min")
    n = len(ts)
    zeros = np.zeros(n, dtype=float)
    is_peak = np.asarray((ts.dayofweek < 5) & (ts.hour >= 7) & (ts.hour < 23), dtype=bool)
    return LoadSeries2025(
        timestamps=ts,
        power_kw=zeros,
        energy_kwh=zeros,
        month_indices=ts.month.to_numpy(dtype=np.intp),
        is_peak_tou=is_peak,
    )


def _get_raw_load_series() -> Tuple[LoadSeries2025, str]:
    """Retrieves or normalizes the raw unmodified 35,040-step load profile for 2025 from session state."""
    if (
        "active_load_series_2025" in st.session_state
        and isinstance(st.session_state["active_load_series_2025"], LoadSeries2025)
    ):
        fname = st.session_state.get("active_csv_filename", "Active Baseline Profile")
        label = f"CSV: {fname}" if st.session_state.get("tab1_active_source") == "csv" else "Synthetic Load Profile"
        return st.session_state["active_load_series_2025"], label

    if "active_csv_df" in st.session_state and isinstance(st.session_state["active_csv_df"], pd.DataFrame):
        df_csv = st.session_state["active_csv_df"]
        if not df_csv.empty:
            fname = st.session_state.get("active_csv_filename", "Uploaded Meter File")
            p_col = "Total_Demand_kW" if "Total_Demand_kW" in df_csv.columns else df_csv.columns[1]
            t_col = "timestamp" if "timestamp" in df_csv.columns else None
            try:
                load_norm, _ = normalize_load_profile_2025(raw_df=df_csv, power_col=p_col, time_col=t_col)
                st.session_state["active_load_series_2025"] = load_norm
                return load_norm, f"CSV: {fname}"
            except Exception:
                pass

    if (
        "comb_active_load_series" in st.session_state
        and isinstance(st.session_state["comb_active_load_series"], LoadSeries2025)
    ):
        return (
            st.session_state["comb_active_load_series"],
            st.session_state.get("comb_active_load_label", "Active Load Profile"),
        )

    empty_series = _create_empty_load_series_2025()
    return empty_series, "No Profile Loaded (0 kWh)"


def _get_active_load_series() -> Tuple[LoadSeries2025, str]:
    """
    Retrieves the active 35,040-step load profile for 2025.
    If an isolated `comb_repaired_load_series` overlay matches the current raw profile's
    fingerprint, it is returned without overwriting `active_load_series_2025`.
    """
    raw_series, raw_label = _get_raw_load_series()
    raw_fp = _load_fingerprint(raw_series)
    repaired = st.session_state.get("comb_repaired_load_series")
    if isinstance(repaired, LoadSeries2025):
        if st.session_state.get("comb_repaired_raw_fp") == raw_fp:
            meta = getattr(repaired, "repair_metadata", None) or {}
            tag = str(meta.get("short_tag") or "Repaired")
            eff_label = f"{raw_label} [{tag}]"
            st.session_state["comb_active_load_series"] = repaired
            st.session_state["comb_active_load_label"] = eff_label
            return repaired, eff_label
        # Underlying raw profile changed: discard stale repaired overlay
        st.session_state.pop("comb_repaired_load_series", None)
        st.session_state.pop("comb_repaired_raw_fp", None)
        st.session_state.pop("comb_last_repair_cfg", None)

    st.session_state["comb_active_load_series"] = raw_series
    st.session_state["comb_active_load_label"] = raw_label
    return raw_series, raw_label


def _extract_active_simulation_arrays(
    load_series: LoadSeries2025,
) -> Tuple[pd.DatetimeIndex, np.ndarray, np.ndarray, float, bool]:
    """Extracts the active `(timestamps, power_kw, is_gap, recorded_days, is_full_year)` slice."""
    n = len(load_series.power_kw)
    if n == 0:
        return load_series.timestamps, load_series.power_kw, np.zeros(0, dtype=bool), 365.0, True
    bounds = getattr(load_series, "active_slice_bounds", (0, n))
    s_i = max(0, min(n - 1, int(bounds[0])))
    e_i = max(s_i + 1, min(n, int(bounds[1])))
    raw_gap = getattr(load_series, "is_gap", None)
    gap_arr = np.asarray(raw_gap, dtype=bool) if raw_gap is not None and len(raw_gap) == n else np.zeros(n, dtype=bool)
    rec_days = float(getattr(load_series, "recorded_days", 365.0) or 365.0)
    is_full = bool(getattr(load_series, "is_full_year", rec_days >= 350.0))
    return (
        load_series.timestamps[s_i:e_i],
        np.asarray(load_series.power_kw[s_i:e_i], dtype=float),
        gap_arr[s_i:e_i],
        rec_days,
        is_full,
    )


def _sync_shared_load_series() -> None:
    """Invalidates cached simulation outputs when the underlying load profile changes or engine updates."""
    load_series, _ = _get_active_load_series()
    fingerprint = _load_fingerprint(load_series)
    if (
        st.session_state.get("comb_load_fingerprint") != fingerprint
        or st.session_state.get("comb_engine_version") != ENGINE_VERSION
    ):
        st.session_state["comb_load_fingerprint"] = fingerprint
        st.session_state["comb_engine_version"] = ENGINE_VERSION
        st.session_state.pop("comb_sandbox_result", None)
        st.session_state.pop("comb_dispatch_fp", None)
        st.session_state.pop("comb_bess_sizing_fp", None)
        st.session_state.pop("comb_cached_dual_bess", None)
        st.session_state.pop("comb_cached_dual_bess_pair", None)
        st.session_state.pop("comb_gen_sizing_fp", None)
        st.session_state.pop("comb_cached_dual_gen", None)
        st.session_state.pop("comb_mix_preview_bundle", None)
        st.session_state.pop("comb_cached_excel_bytes", None)


def normalize_date_range_input(raw_range) -> Tuple[pd.Timestamp, pd.Timestamp, object, object]:
    """Normalizes single-date, 1-tuple, or 2-tuple returns from `st.date_input` into `(start_ts, end_ts, d0, d1)`."""
    if isinstance(raw_range, (tuple, list)) and len(raw_range) == 2:
        d0, d1 = raw_range[0], raw_range[1]
    elif isinstance(raw_range, (tuple, list)) and len(raw_range) == 1:
        d0 = d1 = raw_range[0]
    else:
        d0 = d1 = raw_range
    if d0 > d1:
        d0, d1 = d1, d0
    return pd.Timestamp(d0), pd.Timestamp(d1) + pd.Timedelta(hours=23, minutes=59, seconds=59), d0, d1
