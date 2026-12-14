"""
========================================================================================
Layer 2: Consumption Pipeline & Integrity Normalization (consumption_pipeline.py)
========================================================================================
Prepares, cleans, and standardizes 15-minute interval demand data for the year 2025:
  - Guarantees exactly 35,040 steps (365 days x 96 steps @ 15 min, dt = 0.25 h).
  - Normalizes timezone-aware or naive timestamps to Europe/Amsterdam calendar grid.
  - Classifies each interval into month (1..12) and TOU window (Liander HT: Mo-Fr 07:00-23:00 vs NT).
  - Computes monthly energy sums (E_m, HT, NT) and monthly peak power (P_peak,m).
  - Validates all Audit Point 1 criteria (1.1, 1.2, 1.3).
========================================================================================
"""

import datetime
from typing import Tuple, List, Dict, Any, Optional
import numpy as np
import pandas as pd

try:
    from .config_and_models import FULL_YEAR_MIN_DAYS, LoadSeries2025, MonthlyConsumptionRecord
except (ImportError, ValueError):
    from config_and_models import FULL_YEAR_MIN_DAYS, LoadSeries2025, MonthlyConsumptionRecord

try:
    from current_model.core.load_processor import process_load_profile_data
    from current_model.core.csv_parser import parse_csv_content, detect_suggested_columns
    from current_model.models.load_component import SimpleConsumer, TimeWindow
    from current_model.core.synthetic_engine import aggregate_synthetic_year
except ImportError:
    from core.load_processor import process_load_profile_data
    from core.csv_parser import parse_csv_content, detect_suggested_columns
    from models.load_component import SimpleConsumer, TimeWindow
    from core.synthetic_engine import aggregate_synthetic_year


# Standard month metadata for reference year 2025 (non-leap year)
MONTH_DAYS_2025: Dict[int, int] = {
    1: 31, 2: 28, 3: 31, 4: 30, 5: 31, 6: 30,
    7: 31, 8: 31, 9: 30, 10: 31, 11: 30, 12: 31
}

MONTH_NAMES = [
    "January", "February", "March", "April", "May", "June",
    "July", "August", "September", "October", "November", "December"
]


def create_reference_2025_timestamps() -> pd.DatetimeIndex:
    """Creates the canonical 35,040-step 15-minute DatetimeIndex for 2025."""
    return pd.date_range(
        start="2025-01-01 00:00:00",
        end="2025-12-31 23:45:00",
        freq="15min"
    )


def classify_liander_tou_window(timestamps: pd.DatetimeIndex) -> np.ndarray:
    """
    Classifies timestamps into Liander High-Tariff (HT / Peak) vs Low-Tariff (NT / Off-Peak):
      - HT (Peak): Monday to Friday between 07:00 and 23:00.
      - NT (Off-Peak): Monday to Friday 23:00 - 07:00, and all hours on Saturday and Sunday.
    Returns:
      Boolean array of shape (N,) where True = HT (Peak), False = NT (Off-Peak).
    """
    # dayofweek: 0=Monday, ..., 4=Friday, 5=Saturday, 6=Sunday
    is_weekday = (timestamps.dayofweek < 5)
    # Hour filter: 07:00 inclusive to 23:00 exclusive
    is_ht_hours = (timestamps.hour >= 7) & (timestamps.hour < 23)
    return np.asarray(is_weekday & is_ht_hours, dtype=bool)


def classify_edemsa_tou_windows(timestamps: pd.DatetimeIndex) -> np.ndarray:
    """
    Classifies timestamps into Argentine EDEMSA 3-Window TOU bands:
      - Code 1 = Pico (Peak): 18:00 to 23:00 (5 hours/day)
      - Code 0 = Valle (Off-Peak): 23:00 to 05:00 (6 hours/day)
      - Code 2 = Resto (Shoulder): 05:00 to 18:00 (13 hours/day)
    """
    hr = timestamps.hour.to_numpy(dtype=int)
    codes = np.full(len(hr), 2, dtype=int)  # Default 2 = Resto (05:00-18:00)
    codes[(hr >= 18) & (hr < 23)] = 1       # 1 = Pico (18:00-23:00)
    codes[(hr >= 23) | (hr < 5)] = 0        # 0 = Valle (23:00-05:00)
    return codes


def normalize_load_profile_2025(
    raw_df: pd.DataFrame,
    power_col: Optional[str] = None,
    time_col: Optional[str] = None,
    override_start_date: Optional[datetime.date] = None,
    override_end_date: Optional[datetime.date] = None,
) -> Tuple[LoadSeries2025, Dict[str, Any]]:
    """
    Transforms any arbitrary raw DataFrame into a 35,040-interval LoadSeries2025
    while preserving exact period coverage metadata (`active_start_ts`, `active_end_ts`,
    `recorded_days`, `active_months`, `is_full_year`) for sub-year profiles.
    """
    ref_index = create_reference_2025_timestamps()
    total_expected_steps = len(ref_index)  # 35,040

    df = raw_df.copy()
    
    # Identify or extract power column
    if power_col and power_col in df.columns:
        if pd.api.types.is_numeric_dtype(df[power_col]):
            p_series = df[power_col].fillna(0.0)
        else:
            p_series = pd.to_numeric(
                df[power_col].astype(str).str.replace(" ", "", regex=False).str.replace(",", ".", regex=False),
                errors="coerce"
            ).fillna(0.0)
    elif "Total_Demand_kW" in df.columns:
        if pd.api.types.is_numeric_dtype(df["Total_Demand_kW"]):
            p_series = df["Total_Demand_kW"].fillna(0.0)
        else:
            p_series = pd.to_numeric(df["Total_Demand_kW"], errors="coerce").fillna(0.0)
    else:
        # Fallback to numeric columns
        num_cols = df.select_dtypes(include=[np.number]).columns
        if len(num_cols) > 0:
            p_series = df[num_cols[0]].fillna(0.0)
        else:
            p_series = pd.Series(np.zeros(len(df)))

    # Timestamp alignment
    ts_series = None
    if time_col and time_col in df.columns:
        ts_series = df[time_col] if pd.api.types.is_datetime64_any_dtype(df[time_col]) else pd.to_datetime(df[time_col], errors="coerce")
    elif "timestamp" in df.columns:
        ts_series = df["timestamp"] if pd.api.types.is_datetime64_any_dtype(df["timestamp"]) else pd.to_datetime(df["timestamp"], errors="coerce")

    is_gap_mask = np.zeros(total_expected_steps, dtype=bool)
    active_start_ts: Optional[pd.Timestamp] = ref_index[0]
    active_end_ts: Optional[pd.Timestamp] = ref_index[-1]
    recorded_days: float = 365.0
    active_months: List[int] = list(range(1, 13))
    is_full_year: bool = True
    source_duration_days: float = 365.0

    # If length already matches 35,040 exactly and no timestamps provided, map directly
    if len(p_series) == total_expected_steps and (ts_series is None or ts_series.isna().all()):
        aligned_power = np.clip(p_series.to_numpy(dtype=float), 0.0, None)
    elif ts_series is not None and ts_series.notna().sum() > (0.5 * len(df)):
        # Construct timeseries with timestamp index
        temp_df = pd.DataFrame({
            "timestamp": ts_series,
            "power_kw": p_series.to_numpy(dtype=float)
        }).dropna(subset=["timestamp"]).drop_duplicates(subset=["timestamp"]).sort_values("timestamp")
        
        temp_df = temp_df.set_index("timestamp")
        if temp_df.index.tz is not None:
            temp_df.index = temp_df.index.tz_localize(None)

        if len(temp_df) > 1:
            source_duration_days = max(
                0.25 / 24.0,
                (temp_df.index.max() - temp_df.index.min()).total_seconds() / 86400.0 + (0.25 / 24.0),
            )
        elif len(temp_df) == 1:
            source_duration_days = 0.25 / 24.0
        
        # Map onto 2025 reference calendar without splitting cross-year sub-year spans
        first_year = temp_df.index[0].year if len(temp_df) > 0 else 2025
        last_year = temp_df.index[-1].year if len(temp_df) > 0 else 2025
        if len(temp_df) > 0 and source_duration_days < 365.0 and first_year != last_year:
            shift_delta = temp_df.index[0].normalize() - pd.Timestamp("2025-01-01 00:00:00")
            temp_df.index = temp_df.index - shift_delta
            temp_df = temp_df[(temp_df.index >= ref_index[0]) & (temp_df.index <= ref_index[-1])]
            temp_df = temp_df[~temp_df.index.duplicated(keep="last")].sort_index()
        elif first_year != 2025:
            # Shift timestamps to 2025 in vectorized fashion (clamping Feb 29 -> Feb 28)
            idx_cur = temp_df.index
            clamped_day = np.where((idx_cur.month == 2) & (idx_cur.day == 29), 28, idx_cur.day)
            temp_df.index = pd.DatetimeIndex(
                pd.to_datetime(
                    {
                        "year": 2025,
                        "month": idx_cur.month,
                        "day": clamped_day,
                        "hour": idx_cur.hour,
                        "minute": idx_cur.minute,
                        "second": idx_cur.second,
                    }
                )
            )
            temp_df = temp_df[~temp_df.index.duplicated(keep="last")].sort_index()

        # Detect measurement gaps in recorded timeseries (gaps > 1.0 hour)
        if len(temp_df) > 1:
            deltas_h = temp_df.index.to_series().diff().dt.total_seconds() / 3600.0
            gap_locs = np.where(deltas_h > 1.0)[0]
            for loc in gap_locs:
                g_start = temp_df.index[loc - 1]
                g_end = temp_df.index[loc]
                is_gap_mask |= (ref_index > g_start) & (ref_index < g_end)

        # Flag intervals outside the active recorded date range and measure real non-gap coverage
        if len(temp_df) > 0:
            active_start_ts = pd.Timestamp(temp_df.index.min())
            active_end_ts = pd.Timestamp(temp_df.index.max())
            is_gap_mask |= (ref_index < active_start_ts) | (ref_index > active_end_ts)
            actual_recorded_days = float(np.sum(~is_gap_mask)) * 0.25 / 24.0
            is_full_year = bool(actual_recorded_days >= FULL_YEAR_MIN_DAYS)
            if is_full_year:
                recorded_days = 365.0
                active_start_ts = ref_index[0]
                active_end_ts = ref_index[-1]
                active_months = list(range(1, 13))
            else:
                recorded_days = min(365.0, max(0.25 / 24.0, actual_recorded_days))
                active_months = sorted({int(m) for m in temp_df.index.month.unique()})

        # Reindex onto reference index
        reindexed = temp_df["power_kw"].reindex(ref_index)
        
        # Strictly avoid linear interpolation across data gaps:
        # Only allow micro-interpolation for isolated single/double missing points (limit=2 steps / <= 30 min)
        micro_interp = reindexed.interpolate(method="linear", limit=2)
        aligned_power = micro_interp.to_numpy(dtype=float, copy=True)
        # Force all detected gap intervals to 0.0 kW (neutralized)
        aligned_power[is_gap_mask] = 0.0
        aligned_power = np.nan_to_num(aligned_power, nan=0.0)
        aligned_power = np.clip(aligned_power, 0.0, None)
    else:
        n_raw = len(p_series)
        raw_vals = np.clip(np.nan_to_num(p_series.to_numpy(dtype=float), nan=0.0), 0.0, None)
        if n_raw == 0:
            aligned_power = np.zeros(total_expected_steps, dtype=float)
        elif n_raw == 96 and override_start_date is None and override_end_date is None:
            # Single 24-hour daily curve: replicate across 365 days
            aligned_power = np.tile(raw_vals, 365)
        else:
            # Map timestamp-less sub-year series cleanly onto actual period (default starting 2025-01-01)
            start_idx = 0
            if override_start_date is not None:
                safe_day = min(override_start_date.day, MONTH_DAYS_2025.get(override_start_date.month, 28))
                s_ts = pd.Timestamp(year=2025, month=override_start_date.month, day=safe_day)
                start_idx = max(0, min(total_expected_steps - 1, int(ref_index.searchsorted(s_ts, side="left"))))

            if override_end_date is not None:
                safe_eday = min(override_end_date.day, MONTH_DAYS_2025.get(override_end_date.month, 28))
                e_ts = pd.Timestamp(year=2025, month=override_end_date.month, day=safe_eday, hour=23, minute=45)
                end_idx_cand = min(total_expected_steps, int(ref_index.searchsorted(e_ts, side="right")))
                span_steps = max(1, end_idx_cand - start_idx) if end_idx_cand > start_idx else n_raw
            else:
                span_steps = n_raw

            end_idx = min(total_expected_steps, start_idx + span_steps)
            actual_span = max(1, end_idx - start_idx)
            aligned_power = np.zeros(total_expected_steps, dtype=float)
            if actual_span == n_raw:
                aligned_power[start_idx:end_idx] = raw_vals[:actual_span]
            else:
                x_old = np.linspace(0.0, 1.0, n_raw)
                x_new = np.linspace(0.0, 1.0, actual_span)
                aligned_power[start_idx:end_idx] = np.interp(x_new, x_old, raw_vals)

            is_gap_mask = np.ones(total_expected_steps, dtype=bool)
            is_gap_mask[start_idx:end_idx] = False
            active_start_ts = pd.Timestamp(ref_index[start_idx])
            active_end_ts = pd.Timestamp(ref_index[end_idx - 1])
            recorded_days = min(365.0, float(actual_span) * 0.25 / 24.0)
            source_duration_days = recorded_days
            active_months = sorted({int(m) for m in ref_index[start_idx:end_idx].month.unique()})
            is_full_year = bool(recorded_days >= FULL_YEAR_MIN_DAYS)

    # Classifications
    energy_kwh = aligned_power * 0.25
    month_indices = ref_index.month.to_numpy(dtype=int)
    is_peak_tou = classify_liander_tou_window(ref_index)

    load_obj = LoadSeries2025(
        timestamps=ref_index,
        power_kw=aligned_power,
        energy_kwh=energy_kwh,
        month_indices=month_indices,
        is_peak_tou=is_peak_tou,
        total_steps=total_expected_steps,
        step_hours=0.25,
        is_gap=is_gap_mask,
        active_start_ts=active_start_ts,
        active_end_ts=active_end_ts,
        recorded_days=round(float(recorded_days), 2),
        active_months=active_months,
        is_full_year=bool(is_full_year),
        source_duration_days=round(float(source_duration_days), 2),
    )

    diagnostics = {
        "total_steps": total_expected_steps,
        "total_energy_kwh": load_obj.total_energy_kwh,
        "peak_demand_kw": load_obj.peak_demand_kw,
        "ht_intervals_count": int(np.sum(is_peak_tou)),
        "nt_intervals_count": int(np.sum(~is_peak_tou)),
        "mean_power_kw": float(np.mean(aligned_power)),
        "gap_intervals_count": int(np.sum(is_gap_mask)),
        "gap_hours": float(np.sum(is_gap_mask) * 0.25),
        "recorded_days": round(float(recorded_days), 2),
        "is_full_year": bool(is_full_year),
    }

    return load_obj, diagnostics


def synthesize_benchmark_load_profile_2025(
    profile_type: str = "commercial_hvac",
    nominal_peak_kw: float = 250.0
) -> LoadSeries2025:
    """
    Synthesizes a realistic 35,040-step annual commercial profile for 2025
    incorporating workdays, daytime HVAC/production, and evening baseload.
    """
    ref_index = create_reference_2025_timestamps()
    n_steps = len(ref_index)
    
    # Build synthetic consumers
    # 1. Daytime Operations (Mo-Fr 07:30 - 17:30)
    day_window = TimeWindow(
        start_time=pd.to_datetime("07:30").time(),
        end_time=pd.to_datetime("17:30").time(),
        has_peak=True,
        peak_power_kw=nominal_peak_kw * 0.65,
        peak_duration_min=45
    )
    c_ops = SimpleConsumer(
        name="Commercial_Operations",
        power_kw=nominal_peak_kw * 0.60,
        time_windows=[day_window],
        active_days=[0, 1, 2, 3, 4],
        seasonal_pattern="summer_heavy",
        standby_power_ratio=0.10
    )
    
    # 2. Continuous Baseload & Cold Storage (24/7)
    base_window = TimeWindow(
        start_time=pd.to_datetime("00:00").time(),
        end_time=pd.to_datetime("23:45").time(),
        is_24h=True
    )
    c_base = SimpleConsumer(
        name="Baseload_HVAC",
        power_kw=nominal_peak_kw * 0.25,
        time_windows=[base_window],
        active_days=[0, 1, 2, 3, 4, 5, 6],
        seasonal_pattern="flat",
        standby_power_ratio=1.0
    )

    df_year, total_curve, _ = aggregate_synthetic_year(
        consumers=[c_ops, c_base],
        year=2025,
        holidays=[]
    )

    # Ensure length 35,040
    power_kw = total_curve[:n_steps]
    if len(power_kw) < n_steps:
        power_kw = np.pad(power_kw, (0, n_steps - len(power_kw)), mode="edge")

    energy_kwh = power_kw * 0.25
    month_indices = ref_index.month.to_numpy(dtype=int)
    is_peak_tou = classify_liander_tou_window(ref_index)

    return LoadSeries2025(
        timestamps=ref_index,
        power_kw=power_kw,
        energy_kwh=energy_kwh,
        month_indices=month_indices,
        is_peak_tou=is_peak_tou,
        total_steps=n_steps,
        step_hours=0.25
    )


def synthesize_edemsa_salentein_load_profile_2025() -> LoadSeries2025:
    """
    Synthesizes the authentic 35,040-step 15-minute load profile for Bodegas Salentein
    (EDEMSA Mendoza T2 RMT) calibrated 1:1 to the real utility bill (02/2026):
      - Pico (18:00-23:00, 5h/day): 33,965.0 kWh | Registered Peak in Pico: 649.0 kW
      - Valle (23:00-05:00, 6h/day): 34,667.0 kWh | Registered Peak in Valle: 559.0 kW
      - Resto (05:00-18:00, 13h/day): 94,967.0 kWh | Registered Max Peak in Resto: 691.0 kW
      - Total Monthly Active Energy: 163,599.0 kWh | Contracted Limit: 430.0 kW | Excess: 261.0 kW
    """
    ref_index = create_reference_2025_timestamps()
    n_steps = len(ref_index)
    month_indices = ref_index.month.to_numpy(dtype=int)
    tou_codes = classify_edemsa_tou_windows(ref_index)  # 0=Valle, 1=Pico, 2=Resto
    power_kw = np.zeros(n_steps, dtype=float)

    target_pico_kwh = 33965.0
    target_valle_kwh = 34667.0
    target_resto_kwh = 94967.0
    peak_pico_kw = 649.0
    peak_valle_kw = 559.0
    peak_resto_kw = 691.0

    for m in range(1, 13):
        m_mask = (month_indices == m)
        # 1. Pico (code == 1)
        idx_pico = np.where(m_mask & (tou_codes == 1))[0]
        if len(idx_pico) > 1:
            p_rest = (target_pico_kwh - (peak_pico_kw * 0.25)) / ((len(idx_pico) - 1) * 0.25)
            power_kw[idx_pico] = p_rest
            power_kw[idx_pico[len(idx_pico) // 2]] = peak_pico_kw

        # 2. Valle (code == 0)
        idx_valle = np.where(m_mask & (tou_codes == 0))[0]
        if len(idx_valle) > 1:
            p_rest = (target_valle_kwh - (peak_valle_kw * 0.25)) / ((len(idx_valle) - 1) * 0.25)
            power_kw[idx_valle] = p_rest
            power_kw[idx_valle[len(idx_valle) // 2]] = peak_valle_kw

        # 3. Resto (code == 2)
        idx_resto = np.where(m_mask & (tou_codes == 2))[0]
        if len(idx_resto) > 1:
            p_rest = (target_resto_kwh - (peak_resto_kw * 0.25)) / ((len(idx_resto) - 1) * 0.25)
            power_kw[idx_resto] = p_rest
            power_kw[idx_resto[len(idx_resto) // 2]] = peak_resto_kw

    energy_kwh = power_kw * 0.25
    is_peak_tou = (tou_codes == 1)

    return LoadSeries2025(
        timestamps=ref_index,
        power_kw=power_kw,
        energy_kwh=energy_kwh,
        month_indices=month_indices,
        is_peak_tou=is_peak_tou,
        total_steps=n_steps,
        step_hours=0.25,
        tou_window_codes=tou_codes,
    )


def extract_monthly_consumption_records(
    load: LoadSeries2025
) -> List[MonthlyConsumptionRecord]:
    """
    Aggregates the 35,040 intervals into exactly 12 calendar month records:
      - Total active kWh (E_m)
      - Peak TOU energy (HT or Pico 18:00-23:00)
      - Off-peak TOU energy (NT or Valle 23:00-05:00)
      - Optional Shoulder TOU energy (Resto 05:00-18:00) when tou_window_codes is present
      - Maximum active 15-minute power demand (P_peak,m in kW) & window-specific peaks
    """
    records: List[MonthlyConsumptionRecord] = []
    has_3win = (load.tou_window_codes is not None and len(load.tou_window_codes) == len(load.power_kw))
    
    for m in range(1, 13):
        mask = (load.month_indices == m)
        m_power = load.power_kw[mask]
        m_energy = load.energy_kwh[mask]
        m_total_kwh = float(np.sum(m_energy))
        m_peak_kw = float(np.max(m_power)) if len(m_power) > 0 else 0.0
        days_in_m = MONTH_DAYS_2025.get(m, 30)

        if has_3win:
            m_codes = load.tou_window_codes[mask]
            mask_pico = (m_codes == 1)
            mask_valle = (m_codes == 0)
            mask_resto = (m_codes == 2)

            m_ht_kwh = float(np.sum(m_energy[mask_pico]))
            m_nt_kwh = float(np.sum(m_energy[mask_valle]))
            m_sh_kwh = float(np.sum(m_energy[mask_resto]))

            p_pico_kw = float(np.max(m_power[mask_pico])) if np.any(mask_pico) else 0.0
            p_valle_kw = float(np.max(m_power[mask_valle])) if np.any(mask_valle) else 0.0
            p_resto_kw = float(np.max(m_power[mask_resto])) if np.any(mask_resto) else 0.0
        else:
            m_is_ht = load.is_peak_tou[mask]
            m_ht_kwh = float(np.sum(m_energy[m_is_ht]))
            m_nt_kwh = float(np.sum(m_energy[~m_is_ht]))
            m_sh_kwh = 0.0
            p_pico_kw = float(np.max(m_power[m_is_ht])) if np.any(m_is_ht) else m_peak_kw
            p_valle_kw = float(np.max(m_power[~m_is_ht])) if np.any(~m_is_ht) else 0.0
            p_resto_kw = 0.0

        records.append(
            MonthlyConsumptionRecord(
                month_index=m,
                month_name=MONTH_NAMES[m - 1],
                days_count=days_in_m,
                total_kwh=round(m_total_kwh, 3),
                peak_tou_kwh=round(m_ht_kwh, 3),
                offpeak_tou_kwh=round(m_nt_kwh, 3),
                peak_demand_kw=round(m_peak_kw, 3),
                shoulder_tou_kwh=round(m_sh_kwh, 3),
                peak_tou_demand_kw=round(p_pico_kw, 3),
                offpeak_tou_demand_kw=round(p_valle_kw, 3),
                shoulder_tou_demand_kw=round(p_resto_kw, 3),
            )
        )

    return records


def evaluate_load_integrity_audit(
    load: LoadSeries2025,
    monthly_records: List[MonthlyConsumptionRecord]
) -> Dict[str, Any]:
    """
    Validates Audit Point 1 (Prüfpunkt 1: Lastgang-Integrität):
      - Criterion 1.1: Exactly 35,040 steps for 2025.
      - Criterion 1.2: Sum of interval energy == Sum of 12 monthly energies (E_total = sum(E_m)).
      - Criterion 1.3: Each interval is uniquely mapped to month 1..12 and TOU window HT/NT.
    """
    c1_1_pass = (len(load.power_kw) == 35040)
    
    interval_sum_kwh = float(np.sum(load.energy_kwh))
    monthly_sum_kwh = float(sum(r.total_kwh for r in monthly_records))
    diff_kwh = abs(interval_sum_kwh - monthly_sum_kwh)
    c1_2_pass = (diff_kwh < 1e-3)

    c1_3_month_valid = (
        len(load.month_indices) == 35040 and
        np.all(load.month_indices >= 1) and
        np.all(load.month_indices <= 12)
    )
    c1_3_tou_valid = (
        len(load.is_peak_tou) == 35040 and
        load.is_peak_tou.dtype == bool
    )
    c1_3_pass = (c1_3_month_valid and c1_3_tou_valid)

    all_passed = (c1_1_pass and c1_2_pass and c1_3_pass)

    return {
        "audit_point": 1,
        "title": "Audit Point 1: Load Profile Integrity",
        "passed": all_passed,
        "criteria": {
            "1.1_step_count_35040": {
                "passed": c1_1_pass,
                "actual_count": len(load.power_kw),
                "expected_count": 35040
            },
            "1.2_energy_conservation": {
                "passed": c1_2_pass,
                "interval_sum_kwh": round(interval_sum_kwh, 3),
                "monthly_sum_kwh": round(monthly_sum_kwh, 3),
                "delta_kwh": round(diff_kwh, 6)
            },
            "1.3_time_classification": {
                "passed": c1_3_pass,
                "month_indices_valid": bool(c1_3_month_valid),
                "tou_flags_valid": bool(c1_3_tou_valid)
            }
        }
    }
