"""
========================================================================================
Data Processor & Normalization Engine (current_model/core/load_processor.py)
========================================================================================

Description:
------------
Transforms raw CSV data tables into unified, standardized, and unit-corrected load profile time series.
Includes smart fallback timestamp recovery if an invalid ID column was selected.
"""

from typing import List, Optional, Tuple, Any
import re
import pandas as pd
import numpy as np


_DT_EXTRACT_RE = re.compile(r'(\b\d{1,4}[./-]\d{1,2}[./-]\d{2,4}(?:\s+\d{1,2}:\d{2}(?::\d{2})?)?\b)')
_TIME_ONLY_RE = re.compile(r'^\s*\d{1,2}:\d{2}(?::\d{2})?\s*$')
_STARTS_WITH_YEAR_RE = re.compile(r'^\s*\d{4}')

_COMMON_DT_FORMATS_DAYFIRST = (
    "%d.%m.%Y %H:%M",
    "%d.%m.%Y %H:%M:%S",
    "%d/%m/%Y %H:%M",
    "%d/%m/%Y %H:%M:%S",
    "%d-%m-%Y %H:%M",
    "%d-%m-%Y %H:%M:%S",
    "%d.%m.%Y",
    "%d/%m/%Y",
)

_COMMON_DT_FORMATS_MONTHFIRST = (
    "%m/%d/%Y %H:%M",
    "%m/%d/%Y %H:%M:%S",
    "%m-%d-%Y %H:%M",
    "%m-%d-%Y %H:%M:%S",
    "%m/%d/%Y",
)

_COMMON_DT_FORMATS_ISO = (
    "%Y-%m-%d %H:%M:%S",
    "%Y-%m-%d %H:%M",
    "%Y-%m-%dT%H:%M:%S",
    "%Y-%m-%dT%H:%M",
    "%Y/%m/%d %H:%M:%S",
    "%Y/%m/%d %H:%M",
    "%Y.%m.%d %H:%M:%S",
    "%Y.%m.%d %H:%M",
    "%Y-%m-%d",
)


def _extract_datetime_string(s: str) -> str:
    """Extracts date/time pattern (e.g. DD.MM.YYYY HH:MM:SS) if mixed with extraneous ID text."""
    s_str = str(s).strip()
    match = _DT_EXTRACT_RE.search(s_str)
    return match.group(1) if match else s_str


def _infer_strptime_format(sample_str: str, dayfirst_pref: bool, starts_with_year: bool) -> Optional[str]:
    """Tests common explicit strptime formats against a single sample string."""
    s = str(sample_str).strip()
    if not s:
        return None
    if starts_with_year:
        candidates = _COMMON_DT_FORMATS_ISO + _COMMON_DT_FORMATS_DAYFIRST + _COMMON_DT_FORMATS_MONTHFIRST
    elif dayfirst_pref:
        candidates = _COMMON_DT_FORMATS_DAYFIRST + _COMMON_DT_FORMATS_ISO + _COMMON_DT_FORMATS_MONTHFIRST
    else:
        candidates = _COMMON_DT_FORMATS_MONTHFIRST + _COMMON_DT_FORMATS_ISO + _COMMON_DT_FORMATS_DAYFIRST
    for fmt in candidates:
        try:
            pd.to_datetime(s, format=fmt)
            return fmt
        except Exception:
            continue
    return None


def _try_parse_timestamps(
    df: pd.DataFrame,
    cols: List[str],
    dayfirst: Optional[bool] = None
) -> Tuple[Optional[pd.Series], bool]:
    """Helper to try parsing a unified timestamp Series from given column(s) with adaptive coverage maximization."""
    if not cols:
        return None, True

    if len(cols) == 1 and pd.api.types.is_datetime64_any_dtype(df[cols[0]]):
        return df[cols[0]], True

    if len(cols) == 1:
        raw_ts = df[cols[0]].astype(str).str.strip()
    else:
        raw_ts = df[cols[0]].astype(str).str.strip()
        for c in cols[1:]:
            raw_ts = raw_ts + " " + df[c].astype(str).str.strip()

    n_total = len(raw_ts)
    if n_total == 0:
        return None, True

    # Only run per-row regex extraction if a sample contains extraneous non-datetime text
    sample_vals = [v for v in raw_ts.head(50).tolist() if v and v.lower() not in ("nan", "none", "nat")]
    sample_first = sample_vals[0] if sample_vals else ""
    needs_regex_extract = any(not (_DT_EXTRACT_RE.fullmatch(v) or _TIME_ONLY_RE.match(v)) for v in sample_vals)
    cleaned_ts = raw_ts.apply(_extract_datetime_string) if needs_regex_extract else raw_ts

    if needs_regex_extract:
        sample_first = _extract_datetime_string(sample_first)

    starts_with_year = bool(_STARTS_WITH_YEAR_RE.match(str(sample_first)))
    pref_dayfirst = (not starts_with_year) if dayfirst is None else bool(dayfirst)

    # Fast-path 0: Time-only sequences (e.g. 00:00..23:45 repeated across days)
    if sample_vals and all(_TIME_ONLY_RE.match(v) for v in sample_vals):
        if float(cleaned_ts.str.match(_TIME_ONLY_RE).mean()) > 0.8:
            anchored_ts = pd.date_range("2026-01-01 00:00:00", periods=len(df), freq="15min")
            return pd.Series(anchored_ts, index=df.index), True

    # Fast-path 1: Explicit strptime format inferred from sample (C-speed vectorized parsing)
    inferred_fmt = _infer_strptime_format(sample_first, pref_dayfirst, starts_with_year)
    if inferred_fmt is not None:
        p_fmt = pd.to_datetime(cleaned_ts, format=inferred_fmt, errors="coerce")
        if p_fmt.notnull().sum() >= max(1, int(0.99 * n_total)):
            used_df = (not starts_with_year) if ("%d" in inferred_fmt and not inferred_fmt.startswith("%m")) else False
            if dayfirst is not None:
                used_df = bool(dayfirst)
            return p_fmt, used_df

    # Fast-path 2: Try preferred dayfirst first and short-circuit at >= 99% coverage
    candidates = []
    if pref_dayfirst:
        p_dtrue = pd.to_datetime(cleaned_ts, dayfirst=True, errors="coerce")
        if p_dtrue.notnull().sum() >= max(1, int(0.99 * n_total)):
            return p_dtrue, True
        candidates.append((p_dtrue.notnull().sum(), True, p_dtrue))

        p_dfalse = pd.to_datetime(cleaned_ts, dayfirst=False, errors="coerce")
        candidates.append((p_dfalse.notnull().sum(), False, p_dfalse))
    else:
        p_dfalse = pd.to_datetime(cleaned_ts, dayfirst=False, errors="coerce")
        if p_dfalse.notnull().sum() >= max(1, int(0.99 * n_total)):
            return p_dfalse, False
        candidates.append((p_dfalse.notnull().sum(), False, p_dfalse))

        p_dtrue = pd.to_datetime(cleaned_ts, dayfirst=True, errors="coerce")
        candidates.append((p_dtrue.notnull().sum(), True, p_dtrue))

    best_so_far = max(c[0] for c in candidates) if candidates else 0
    if best_so_far < max(1, int(0.95 * n_total)):
        try:
            p_mixed = pd.to_datetime(cleaned_ts, format="mixed", errors="coerce")
            candidates.append((p_mixed.notnull().sum(), not starts_with_year, p_mixed))
        except Exception:
            pass

    # Sort candidates by number of successfully parsed timestamps descending
    candidates.sort(key=lambda x: x[0], reverse=True)
    best_count, best_dayfirst, best_parsed = candidates[0]

    # If user explicitly requested dayfirst, and it achieves at least 95% of best_count, respect user choice
    if dayfirst is not None:
        user_candidates = [c for c in candidates if c[1] == dayfirst]
        if user_candidates and user_candidates[0][0] >= max(1, int(0.95 * best_count)):
            best_parsed, best_dayfirst = user_candidates[0][2], dayfirst

    # "No-Date Fallback" Anchor:
    # Detect time-only sequences (e.g. 00:00..23:45 repeated across days) where pd.to_datetime
    # assigns today's date to all rows, causing multi-day series to collapse into a single day.
    if best_parsed is not None and not best_parsed.empty:
        valid_subset = best_parsed.dropna()
        is_time_only = False
        if len(valid_subset) > 96 and valid_subset.dt.date.nunique() == 1:
            time_diffs = valid_subset.diff().dt.total_seconds()
            has_backward_jumps = bool((time_diffs < 0).any())
            time_str_match = bool(cleaned_ts.str.match(_TIME_ONLY_RE).mean() > 0.8)
            if has_backward_jumps or time_str_match:
                is_time_only = True
        elif len(cleaned_ts) > 0 and bool(cleaned_ts.str.match(_TIME_ONLY_RE).mean() > 0.8):
            is_time_only = True

        if is_time_only:
            anchored_ts = pd.date_range("2026-01-01 00:00:00", periods=len(df), freq="15min")
            return pd.Series(anchored_ts, index=df.index), True

    # Otherwise return the highest-coverage parser
    return best_parsed, best_dayfirst


def process_load_profile_data(
    df_raw: pd.DataFrame,
    selected_time_cols: List[str],
    selected_power_cols: List[str],
    selected_unit: str,
    max_rows: Optional[int] = None,
    dayfirst: Optional[bool] = None
) -> pd.DataFrame:
    """
    Transforms raw CSV data into a clean, chronologically sorted DataFrame with:
      - 'timestamp': Unified pandas DatetimeIndex
      - Each selected power measurement column converted to kW
      - 'Total_Demand_kW': Sum of all selected active measurement columns in kW
    """
    if not selected_power_cols:
        raise ValueError("At least one power measurement column must be selected.")

    df_sliced = df_raw.iloc[:max_rows].copy() if max_rows else df_raw.copy()

    # 1. Attempt parsing timestamps from user-selected columns
    parsed_ts, dayfirst_used = _try_parse_timestamps(df_sliced, selected_time_cols, dayfirst)

    # 2. Smart auto-recovery: If user selection yielded no valid dates (e.g. user selected Col_1 instead of Col_2 + Col_3)
    if parsed_ts is None or parsed_ts.notnull().sum() == 0:
        # Search all columns in df_raw for valid date & time columns
        from current_model.core.csv_parser import detect_suggested_columns
        suggested_time, _, _ = detect_suggested_columns(df_sliced)
        if suggested_time and suggested_time != selected_time_cols:
            parsed_ts, dayfirst_used = _try_parse_timestamps(df_sliced, suggested_time, dayfirst)

    if parsed_ts is None or parsed_ts.notnull().sum() == 0:
        cols_str = ", ".join(f"'{c}'" for c in selected_time_cols)
        raise ValueError(
            f"The selected timestamp column(s) ({cols_str}) do not contain valid date/time values. "
            "Please select the Date and Time columns (e.g. 'Col_2' and 'Col_3' or 'FECHA_REG' and 'HORA_REG') in the dropdown."
        )

    df_clean = pd.DataFrame()
    df_clean["timestamp"] = parsed_ts

    valid_mask = df_clean["timestamp"].notnull()
    df_clean = df_clean[valid_mask].copy()

    if df_clean.empty:
        raise ValueError("Could not parse any valid timestamps with the selected column(s).")

    # 3. Process numeric columns and convert units to kW
    for p_col in selected_power_cols:
        if p_col not in df_sliced.columns:
            continue
        series = df_sliced.loc[valid_mask, p_col]

        # Clean European decimal commas and thousand spaces only when column is non-numeric
        if pd.api.types.is_numeric_dtype(series):
            numeric_series = series.fillna(0.0).astype(float)
        else:
            series_str = series.astype(str).str.replace(" ", "", regex=False).str.replace(",", ".", regex=False)
            numeric_series = pd.to_numeric(series_str, errors="coerce").fillna(0.0)

        # Apply Unit Multiplier to convert to active power (kW)
        if "15-min" in selected_unit:
            # 15-minute interval energy (kWh) to active electrical power (kW): E / 0.25h = E * 4
            numeric_series = numeric_series * 4.0
        elif "Hourly" in selected_unit:
            numeric_series = numeric_series * 1.0
        elif "Watt" in selected_unit:
            numeric_series = numeric_series / 1000.0

        df_clean[p_col] = numeric_series

    # 4. Compute Total Demand (kW)
    existing_p_cols = [c for c in selected_power_cols if c in df_clean.columns]
    df_clean["Total_Demand_kW"] = df_clean[existing_p_cols].sum(axis=1)

    # 5. Sort chronologically
    df_clean = df_clean.sort_values("timestamp").reset_index(drop=True)
    return df_clean
