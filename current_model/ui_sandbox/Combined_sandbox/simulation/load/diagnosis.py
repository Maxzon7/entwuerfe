"""
Non-destructive load profile quality diagnosis (interior gaps, DST shifts, 0-kW drops, weekly CV).
"""

from typing import List, Optional, Tuple
import numpy as np
import pandas as pd

try:
    from ui_sandbox.Currentsituation_sandbox.engine.config_and_models import (
        FULL_YEAR_MIN_DAYS,
        LoadSeries2025,
    )
except ImportError:
    from current_model.ui_sandbox.Currentsituation_sandbox.engine.config_and_models import (
        FULL_YEAR_MIN_DAYS,
        LoadSeries2025,
    )

from ...domain.models.load import (
    STEP_HOURS,
    STEPS_PER_DAY,
    STEPS_PER_WEEK,
    GapInterval,
    LoadQualityDiagnosis,
)


def _find_contiguous_runs(mask: np.ndarray) -> List[Tuple[int, int]]:
    """Returns half-open `[start, end)` index pairs for contiguous True runs in a boolean 1D array."""
    arr = np.asarray(mask, dtype=bool)
    if arr.size == 0 or not np.any(arr):
        return []
    padded = np.concatenate(([False], arr, [False]))
    diffs = np.diff(padded.astype(np.int8))
    starts = np.where(diffs == 1)[0]
    ends = np.where(diffs == -1)[0]
    return [(int(s), int(e)) for s, e in zip(starts, ends)]


def _classify_gap_category(duration_hours: float) -> str:
    if duration_hours <= 2.0 + 1e-9:
        return "micro"
    if duration_hours <= 21.0 * 24.0 + 1e-9:
        return "medium"
    return "long"


def _is_probable_dst_spring_gap(start_ts: pd.Timestamp, n_steps: int) -> bool:
    """Flags a 1-hour (4-step) gap on the last Sunday of March around 02:00-03:00."""
    if n_steps != 4:
        return False
    return bool(
        start_ts.month == 3
        and start_ts.dayofweek == 6
        and start_ts.day >= 25
        and start_ts.hour in (1, 2, 3)
    )


def _compute_slot_medians(
    timestamps: pd.DatetimeIndex,
    power_kw: np.ndarray,
    is_gap: np.ndarray,
) -> Tuple[np.ndarray, float]:
    """Computes a `(7, 96)` median lookup table `(dayofweek, step_of_day)` over positive measured intervals."""
    valid_pos = (~is_gap) & (power_kw > 0.01)
    if not np.any(valid_pos):
        return np.zeros((7, STEPS_PER_DAY), dtype=float), 0.0
    pos_med = float(np.median(power_kw[valid_pos]))
    dow = timestamps.dayofweek.to_numpy(dtype=np.intp)[valid_pos]
    sod = ((timestamps.hour.to_numpy(dtype=np.intp) * 4) + (timestamps.minute.to_numpy(dtype=np.intp) // 15))[valid_pos]
    vals = power_kw[valid_pos]

    df_slots = pd.DataFrame({"dow": dow, "sod": sod, "p": vals})
    dow_meds = df_slots.groupby("dow")["p"].median()
    slot_meds = df_slots.groupby(["dow", "sod"])["p"].median()

    slot_table = np.full((7, STEPS_PER_DAY), pos_med, dtype=float)
    for d_idx, d_val in dow_meds.items():
        slot_table[int(d_idx), :] = float(d_val)
    for (d_idx, s_idx), s_val in slot_meds.items():
        slot_table[int(d_idx), int(s_idx)] = float(s_val)
    return slot_table, pos_med


def diagnose_load_profile(load_series: LoadSeries2025) -> LoadQualityDiagnosis:
    """
    Analyzes a 2025 LoadSeries2025 for interior measurement gaps, probable DST shifts,
    suspicious 0-kW logger drops, and weekly stability for full-year extension.
    """
    n = len(load_series.power_kw)
    if n == 0:
        return LoadQualityDiagnosis(
            total_steps=0,
            recorded_days=0.0,
            is_full_year=False,
            measured_pct=0.0,
        )

    ts = load_series.timestamps
    power = np.asarray(load_series.power_kw, dtype=float)
    raw_gap = getattr(load_series, "is_gap", None)
    is_gap = (
        np.asarray(raw_gap, dtype=bool)
        if raw_gap is not None and len(raw_gap) == n
        else np.zeros(n, dtype=bool)
    )
    s_b, e_b = getattr(load_series, "active_slice_bounds", (0, n))
    s_b = max(0, min(n - 1, int(s_b)))
    e_b = max(s_b + 1, min(n, int(e_b)))

    rec_days = float(getattr(load_series, "recorded_days", 365.0) or 365.0)
    is_full = bool(getattr(load_series, "is_full_year", rec_days >= FULL_YEAR_MIN_DAYS))

    active_len = max(1, e_b - s_b)
    measured_steps = int(np.sum(~is_gap[s_b:e_b]))
    measured_pct = round((measured_steps / active_len) * 100.0, 2)

    # 1. Interior gaps inside active_slice_bounds
    interior_gaps: List[GapInterval] = []
    dst_gap_count = 0
    total_gap_hours = 0.0
    for rs_rel, re_rel in _find_contiguous_runs(is_gap[s_b:e_b]):
        gs = s_b + rs_rel
        ge = s_b + re_rel
        dur_h = round((ge - gs) * STEP_HOURS, 2)
        total_gap_hours += dur_h
        is_dst = _is_probable_dst_spring_gap(pd.Timestamp(ts[gs]), ge - gs)
        if is_dst:
            dst_gap_count += 1
        interior_gaps.append(
            GapInterval(
                start_idx=gs,
                end_idx=ge,
                start_ts=pd.Timestamp(ts[gs]),
                end_ts=pd.Timestamp(ts[ge - 1]),
                duration_hours=dur_h,
                category=_classify_gap_category(dur_h),
                is_probable_dst=is_dst,
                source="gap",
            )
        )

    # 2. Suspicious 0-kW logger drops (>= 2 contiguous intervals <= 0.01 kW during normally active hours)
    slot_table, pos_med = _compute_slot_medians(ts[s_b:e_b], power[s_b:e_b], is_gap[s_b:e_b])
    suspicious_zero_drops: List[GapInterval] = []
    if pos_med > 1.0:
        zero_candidate = (~is_gap[s_b:e_b]) & (power[s_b:e_b] <= 0.01)
        dow_slice = ts[s_b:e_b].dayofweek.to_numpy(dtype=np.intp)
        sod_slice = (ts[s_b:e_b].hour.to_numpy(dtype=np.intp) * 4) + (ts[s_b:e_b].minute.to_numpy(dtype=np.intp) // 15)
        thresh = max(5.0, 0.15 * pos_med)
        for rs_rel, re_rel in _find_contiguous_runs(zero_candidate):
            if (re_rel - rs_rel) < 2:
                continue
            expected_vals = slot_table[dow_slice[rs_rel:re_rel], sod_slice[rs_rel:re_rel]]
            if float(np.mean(expected_vals > thresh)) >= 0.5:
                zs = s_b + rs_rel
                ze = s_b + re_rel
                dur_h = round((ze - zs) * STEP_HOURS, 2)
                suspicious_zero_drops.append(
                    GapInterval(
                        start_idx=zs,
                        end_idx=ze,
                        start_ts=pd.Timestamp(ts[zs]),
                        end_ts=pd.Timestamp(ts[ze - 1]),
                        duration_hours=dur_h,
                        category=_classify_gap_category(dur_h),
                        is_probable_dst=False,
                        source="zero_drop",
                    )
                )

    # 3. Weekly stability & extension readiness
    week_energies: List[float] = []
    pos = s_b
    while pos + STEPS_PER_WEEK <= e_b:
        w_gap = is_gap[pos : pos + STEPS_PER_WEEK]
        if not np.any(w_gap):
            w_kwh = float(np.sum(power[pos : pos + STEPS_PER_WEEK]) * STEP_HOURS)
            week_energies.append(w_kwh)
        pos += STEPS_PER_WEEK

    complete_weeks = len(week_energies)
    cv_week_pct: Optional[float] = None
    has_strong_drift = False
    if complete_weeks >= 2:
        w_arr = np.asarray(week_energies, dtype=float)
        w_mean = float(np.mean(w_arr))
        if w_mean > 1e-6:
            cv_week_pct = round(float(np.std(w_arr, ddof=1) / w_mean * 100.0), 1)
            if complete_weeks >= 3:
                x = np.arange(complete_weeks, dtype=float)
                slope = float(np.polyfit(x, w_arr, 1)[0])
                total_drift_pct = abs(slope * (complete_weeks - 1)) / w_mean * 100.0
                has_strong_drift = bool(total_drift_pct > 20.0)

    extension_eligible = bool(rec_days >= 7.0 and np.any(~is_gap[s_b:e_b]))

    # 4. Recommendation & warnings
    warnings: List[str] = []
    if not interior_gaps:
        recommended_gap_method = "ignore"
    elif all(g.category == "micro" for g in interior_gaps):
        recommended_gap_method = "linear_micro"
    else:
        recommended_gap_method = "auto_hybrid"

    long_gaps = [g for g in interior_gaps if g.category == "long"]
    if long_gaps:
        warnings.append(
            f"{len(long_gaps)} long gap(s) exceed 21 days (stitching skips gaps > 21 days to avoid seasonal distortion)."
        )
    if dst_gap_count > 0:
        warnings.append(
            f"Detected {dst_gap_count} probable 1-hour DST spring-forward gap(s) on the last Sunday of March."
        )
    if suspicious_zero_drops:
        warnings.append(
            f"Detected {len(suspicious_zero_drops)} suspicious 0-kW drop(s) during normally active hours (opt-in required before filling)."
        )
    if not is_full:
        if rec_days < 7.0:
            warnings.append(
                f"Recorded period is {rec_days:.1f} days (< 7 days): at least 1 full week is required for year extension."
            )
        elif cv_week_pct is not None and cv_week_pct > 20.0:
            warnings.append(
                f"High weekly consumption variability (CV_week = {cv_week_pct:.1f}%): naive tiling may misrepresent annual demand without monthly bills."
            )
        if has_strong_drift:
            warnings.append(
                "Strong upward/downward weekly trend detected in sample: consider E3 Monthly-Bill Energy Calibration."
            )

    return LoadQualityDiagnosis(
        total_steps=n,
        recorded_days=round(rec_days, 2),
        is_full_year=is_full,
        measured_pct=measured_pct,
        interior_gaps=interior_gaps,
        suspicious_zero_drops=suspicious_zero_drops,
        total_gap_hours=round(total_gap_hours, 2),
        dst_gap_count=dst_gap_count,
        complete_weeks=complete_weeks,
        cv_week_pct=cv_week_pct,
        has_strong_drift=has_strong_drift,
        extension_eligible=extension_eligible,
        recommended_gap_method=recommended_gap_method,
        warnings=warnings,
    )


__all__ = [
    "_find_contiguous_runs",
    "_classify_gap_category",
    "_is_probable_dst_spring_gap",
    "_compute_slot_medians",
    "diagnose_load_profile",
]
