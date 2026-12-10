"""
========================================================================================
Load Profile Data Quality Diagnosis, Gap Imputation & Year Extension Engine
(`ui_sandbox/Combined_sandbox/engine/load_repair_and_extension.py`)
========================================================================================

Pure NumPy/Pandas module (zero Streamlit imports) providing:
  - Non-destructive load profile quality diagnosis (interior gaps, probable DST
    spring-forward gaps, suspicious 0-kW logger drops, weekly stability CV_week)
  - Vectorized gap imputation:
      * Ignore Gaps (Default)
      * Linear Interpolation for Micro-Gaps (<= 2 h / <= 8 intervals)
      * Bidirectional Pre-/Post-Gap Calendar Stitching (<= 21 days) with
        consistent level normalization
      * Auto-Hybrid (Linear <= 2 h + Stitching <= 21 d)
  - Short-profile full-year extension (35,040 steps):
      * E1: Calendar-Synchronized Weekly Tiling
      * E3: Monthly-Bill Energy Calibration (12 monthly kWh targets)
  - Full `LoadSeries2025` metadata recomputation (`recorded_days`, `is_full_year`,
    `active_start_ts`, `active_end_ts`, `active_months`, `is_gap`) to prevent
    downstream financial double-extrapolation.
========================================================================================
"""

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple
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


# Provenance codes stored in uint8 array of length 35,040
PROV_MEASURED: int = 0
PROV_GAP_UNFILLED: int = 1
PROV_LINEAR_IMPUTED: int = 2
PROV_STITCHED: int = 3
PROV_EXTRAPOLATED_TILED: int = 4
PROV_EXTRAPOLATED_BILL_CALIBRATED: int = 5

STEPS_PER_DAY: int = 96
STEPS_PER_WEEK: int = 672
STEP_HOURS: float = 0.25

GAP_METHOD_OPTIONS: Dict[str, str] = {
    "ignore": "Ignore Gaps (Default)",
    "linear_micro": "Linear Micro-Gaps (<= 2 h)",
    "stitch": "Pre/Post Calendar Stitching (<= 21 d)",
    "auto_hybrid": "Auto-Hybrid (Linear <= 2 h + Stitching <= 21 d)",
}

EXTENSION_METHOD_OPTIONS: Dict[str, str] = {
    "none": "Keep Partial Period",
    "weekly_tiling": "E1: Calendar-Sync Weekly Tiling (365 d)",
    "monthly_bill_energy": "E3: Monthly-Bill Energy Calibration (365 d)",
}


@dataclass
class GapInterval:
    """Represents a contiguous gap or suspicious zero-drop interval in the load profile."""

    start_idx: int
    end_idx: int
    start_ts: pd.Timestamp
    end_ts: pd.Timestamp
    duration_hours: float
    category: str  # "micro" | "medium" | "long"
    is_probable_dst: bool = False
    source: str = "gap"  # "gap" | "zero_drop"


@dataclass
class LoadQualityDiagnosis:
    """Diagnostic summary of a 2025 15-minute load profile."""

    total_steps: int
    recorded_days: float
    is_full_year: bool
    measured_pct: float
    interior_gaps: List[GapInterval] = field(default_factory=list)
    suspicious_zero_drops: List[GapInterval] = field(default_factory=list)
    total_gap_hours: float = 0.0
    dst_gap_count: int = 0
    complete_weeks: int = 0
    cv_week_pct: Optional[float] = None
    has_strong_drift: bool = False
    extension_eligible: bool = False
    recommended_gap_method: str = "ignore"
    warnings: List[str] = field(default_factory=list)


@dataclass
class LoadRepairConfig:
    """User-selected repair and extension configuration."""

    gap_method: str = "ignore"
    treat_zero_drops_as_gaps: bool = False
    allow_long_gaps: bool = False
    extension_method: str = "none"
    monthly_bill_kwh: Optional[Dict[int, float]] = None


@dataclass
class LoadRepairResult:
    """Result of applying gap imputation and/or year extension to a LoadSeries2025."""

    repaired_series: LoadSeries2025
    provenance_mask: np.ndarray
    summary: Dict[str, Any]
    energy_delta_kwh: float
    energy_delta_pct: float
    peak_delta_kw: float
    synthetic_share_pct: float
    warnings: List[str] = field(default_factory=list)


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


def _rebuild_load_series_with_metadata(
    base_series: LoadSeries2025,
    new_power_kw: np.ndarray,
    new_is_gap: np.ndarray,
    provenance_mask: np.ndarray,
    repair_metadata: Dict[str, Any],
    force_full_year: bool = False,
) -> LoadSeries2025:
    """
    Constructs an updated `LoadSeries2025` with fully recomputed period coverage metadata
    (`recorded_days`, `is_full_year`, `active_start_ts`, `active_end_ts`, `active_months`,
    `is_gap`) so downstream dispatch and financial engines never double-extrapolate.
    """
    ts = base_series.timestamps
    n = len(ts)
    clean_power = np.clip(np.nan_to_num(np.asarray(new_power_kw, dtype=float), nan=0.0), 0.0, None)
    clean_gap = np.asarray(new_is_gap, dtype=bool)
    clean_power[clean_gap] = 0.0
    clean_prov = np.asarray(provenance_mask, dtype=np.uint8)

    if force_full_year:
        clean_gap = np.zeros(n, dtype=bool)
        rec_days = 365.0
        is_full = True
        act_start = pd.Timestamp(ts[0]) if n > 0 else None
        act_end = pd.Timestamp(ts[-1]) if n > 0 else None
        act_months = list(range(1, 13))
    else:
        valid_mask = ~clean_gap
        if np.any(valid_mask):
            valid_count = int(np.sum(valid_mask))
            rec_days = round(min(365.0, max(STEP_HOURS / 24.0, valid_count * STEP_HOURS / 24.0)), 2)
            is_full = bool(rec_days >= FULL_YEAR_MIN_DAYS)
            if is_full:
                rec_days = 365.0
                act_start = pd.Timestamp(ts[0])
                act_end = pd.Timestamp(ts[-1])
                act_months = list(range(1, 13))
            else:
                valid_idx = np.where(valid_mask)[0]
                act_start = pd.Timestamp(ts[int(valid_idx[0])])
                act_end = pd.Timestamp(ts[int(valid_idx[-1])])
                act_months = sorted({int(m) for m in ts[valid_mask].month.unique()})
        else:
            rec_days = 0.0
            is_full = False
            act_start = base_series.active_start_ts
            act_end = base_series.active_end_ts
            act_months = list(base_series.active_months or range(1, 13))

    return LoadSeries2025(
        timestamps=ts,
        power_kw=clean_power,
        energy_kwh=clean_power * float(base_series.step_hours),
        month_indices=base_series.month_indices,
        is_peak_tou=base_series.is_peak_tou,
        total_steps=base_series.total_steps,
        step_hours=base_series.step_hours,
        tou_window_codes=base_series.tou_window_codes,
        is_gap=clean_gap,
        active_start_ts=act_start,
        active_end_ts=act_end,
        recorded_days=rec_days,
        active_months=act_months,
        is_full_year=is_full,
        source_duration_days=float(getattr(base_series, "source_duration_days", 365.0) or 365.0),
        provenance_mask=clean_prov,
        repair_metadata=repair_metadata,
    )


def _impute_linear_micro_gaps(
    power_kw: np.ndarray,
    gap_mask: np.ndarray,
    provenance_mask: np.ndarray,
    active_bounds: Tuple[int, int],
    max_steps: int = 8,
) -> int:
    """Linearly interpolates contiguous interior gaps of length `<= max_steps` (default 2 h)."""
    s_b, e_b = active_bounds
    filled_steps = 0
    for rs_rel, re_rel in _find_contiguous_runs(gap_mask[s_b:e_b]):
        gs = s_b + rs_rel
        ge = s_b + re_rel
        gap_len = ge - gs
        if gap_len > max_steps:
            continue
        left_idx = gs - 1
        right_idx = ge
        if left_idx < s_b or right_idx >= e_b:
            continue
        if gap_mask[left_idx] or gap_mask[right_idx]:
            continue
        p0 = float(power_kw[left_idx])
        p1 = float(power_kw[right_idx])
        interp_vals = np.linspace(p0, p1, gap_len + 2, dtype=float)[1:-1]
        power_kw[gs:ge] = np.clip(interp_vals, 0.0, None)
        gap_mask[gs:ge] = False
        provenance_mask[gs:ge] = PROV_LINEAR_IMPUTED
        filled_steps += gap_len
    return filled_steps


def _impute_bidirectional_stitching(
    timestamps: pd.DatetimeIndex,
    power_kw: np.ndarray,
    gap_mask: np.ndarray,
    provenance_mask: np.ndarray,
    active_bounds: Tuple[int, int],
    max_gap_days: float = 21.0,
) -> Tuple[int, int]:
    """
    Fills contiguous interior gaps up to `max_gap_days` by cloning weekday- and time-matched
    intervals from pre-gap (`t - 7k`) and post-gap (`t + 7m`) neighbors with consistent
    linear level normalization (`target_level(t) / mean_pre` or `target_level(t) / mean_post`).
    Returns `(filled_steps, skipped_long_gaps)`.
    """
    s_b, e_b = active_bounds
    slot_table, _ = _compute_slot_medians(timestamps[s_b:e_b], power_kw[s_b:e_b], gap_mask[s_b:e_b])
    dow = timestamps.dayofweek.to_numpy(dtype=np.intp)
    sod = (timestamps.hour.to_numpy(dtype=np.intp) * 4) + (timestamps.minute.to_numpy(dtype=np.intp) // 15)

    filled_steps = 0
    skipped_long = 0
    # Snapshot clean original values before filling to avoid chaining stitched values into later gaps
    orig_power = power_kw.copy()
    orig_gap = gap_mask.copy()

    for rs_rel, re_rel in _find_contiguous_runs(orig_gap[s_b:e_b]):
        gs = s_b + rs_rel
        ge = s_b + re_rel
        gap_len = ge - gs
        dur_days = (gap_len * STEP_HOURS) / 24.0
        if dur_days > max_gap_days:
            skipped_long += 1
            continue

        pre_start = max(s_b, gs - STEPS_PER_WEEK)
        pre_mask = ~orig_gap[pre_start:gs]
        pre_vals = orig_power[pre_start:gs][pre_mask]

        post_end = min(e_b, ge + STEPS_PER_WEEK)
        post_mask = ~orig_gap[ge:post_end]
        post_vals = orig_power[ge:post_end][post_mask]

        has_pre = pre_vals.size > 0
        has_post = post_vals.size > 0
        mean_pre = float(np.mean(pre_vals)) if has_pre else (float(np.mean(post_vals)) if has_post else 0.0)
        mean_post = float(np.mean(post_vals)) if has_post else mean_pre

        mid = (gs + ge) // 2
        denom = max(1, gap_len - 1)

        for i in range(gs, ge):
            frac = (i - gs) / denom
            target_level = mean_pre + frac * (mean_post - mean_pre)

            donor_val: Optional[float] = None
            donor_side: str = "fallback"

            search_order = ("pre", "post") if i < mid else ("post", "pre")
            for side in search_order:
                if side == "pre":
                    for k in range(1, 7):
                        cand = i - k * STEPS_PER_WEEK
                        if cand < s_b:
                            break
                        if not orig_gap[cand]:
                            donor_val = float(orig_power[cand])
                            donor_side = "pre"
                            break
                else:
                    for k in range(1, 7):
                        cand = i + k * STEPS_PER_WEEK
                        if cand >= e_b:
                            break
                        if not orig_gap[cand]:
                            donor_val = float(orig_power[cand])
                            donor_side = "post"
                            break
                if donor_val is not None:
                    break

            if donor_val is None:
                donor_val = float(slot_table[dow[i], sod[i]])
                scale = 1.0
            elif donor_side == "pre" and mean_pre > 1e-3:
                scale = float(np.clip(target_level / mean_pre, 0.5, 2.0))
            elif donor_side == "post" and mean_post > 1e-3:
                scale = float(np.clip(target_level / mean_post, 0.5, 2.0))
            else:
                scale = 1.0

            power_kw[i] = max(0.0, donor_val * scale)
            gap_mask[i] = False
            provenance_mask[i] = PROV_STITCHED
            filled_steps += 1

    return filled_steps, skipped_long


def _extend_weekly_tiling(
    timestamps: pd.DatetimeIndex,
    power_kw: np.ndarray,
    gap_mask: np.ndarray,
    provenance_mask: np.ndarray,
) -> int:
    """
    E1: Calendar-Synchronized Weekly Tiling.
    Preserves all non-gap measured/repaired values and fills every remaining `gap_mask`
    step by cyclically matching `(dayofweek, step_of_day)` from clean measured days.
    """
    n = len(power_kw)
    if n == 0 or not np.any(gap_mask):
        return 0

    dow = timestamps.dayofweek.to_numpy(dtype=np.intp)
    sod = (timestamps.hour.to_numpy(dtype=np.intp) * 4) + (timestamps.minute.to_numpy(dtype=np.intp) // 15)
    valid = ~gap_mask
    if not np.any(valid):
        return 0

    slot_table, global_med = _compute_slot_medians(timestamps, power_kw, gap_mask)

    # Build a pool of complete clean day curves per weekday (0=Mon .. 6=Sun)
    day_pools: Dict[int, List[np.ndarray]] = {d: [] for d in range(7)}
    n_days = n // STEPS_PER_DAY
    for day_i in range(n_days):
        s_i = day_i * STEPS_PER_DAY
        e_i = s_i + STEPS_PER_DAY
        if not np.any(gap_mask[s_i:e_i]):
            d_of_wk = int(dow[s_i])
            day_pools[d_of_wk].append(power_kw[s_i:e_i].copy())

    all_clean_days = [arr for lst in day_pools.values() for arr in lst]
    if not all_clean_days and global_med <= 0.0:
        return 0

    extended_steps = 0
    for day_i in range(n_days):
        s_i = day_i * STEPS_PER_DAY
        e_i = min(n, s_i + STEPS_PER_DAY)
        day_gaps = gap_mask[s_i:e_i]
        if not np.any(day_gaps):
            continue
        d_of_wk = int(dow[s_i])
        pool = day_pools[d_of_wk]
        week_idx = day_i // 7
        if pool:
            template = pool[week_idx % len(pool)]
        else:
            template = slot_table[d_of_wk]

        gap_rel = np.where(day_gaps)[0]
        for rel in gap_rel:
            idx = s_i + int(rel)
            power_kw[idx] = max(0.0, float(template[sod[idx]]))
            gap_mask[idx] = False
            provenance_mask[idx] = PROV_EXTRAPOLATED_TILED
            extended_steps += 1

    return extended_steps


def _calibrate_monthly_bill_energy(
    month_indices: np.ndarray,
    power_kw: np.ndarray,
    provenance_mask: np.ndarray,
    monthly_bill_kwh: Dict[int, float],
) -> int:
    """
    E3: Monthly-Bill Energy Calibration.
    Scales each month `m` (1..12) where `monthly_bill_kwh[m] > 0` so its total monthly
    energy matches the real utility bill kWh target. Returns number of calibrated months.
    """
    calibrated_months = 0
    for m in range(1, 13):
        target_kwh = float(monthly_bill_kwh.get(m, 0.0) or 0.0)
        if target_kwh <= 0.0:
            continue
        m_mask = month_indices == m
        if not np.any(m_mask):
            continue
        cur_kwh = float(np.sum(power_kw[m_mask]) * STEP_HOURS)
        if cur_kwh <= 1e-6:
            # Uniform flat fill if the month was completely zero
            n_m = int(np.sum(m_mask))
            power_kw[m_mask] = target_kwh / (n_m * STEP_HOURS)
        else:
            factor = target_kwh / cur_kwh
            power_kw[m_mask] = np.clip(power_kw[m_mask] * factor, 0.0, None)
        ext_in_month = m_mask & (provenance_mask != PROV_MEASURED)
        provenance_mask[ext_in_month] = PROV_EXTRAPOLATED_BILL_CALIBRATED
        calibrated_months += 1
    return calibrated_months


def compute_tiled_monthly_kwh_defaults(
    raw_series: LoadSeries2025,
    cfg: Optional[LoadRepairConfig] = None,
) -> Dict[int, float]:
    """Computes default 12-month kWh totals from E1 Weekly Tiling to pre-fill E3 UI inputs."""
    tmp_cfg = LoadRepairConfig(
        gap_method=cfg.gap_method if cfg is not None else "ignore",
        treat_zero_drops_as_gaps=cfg.treat_zero_drops_as_gaps if cfg is not None else False,
        extension_method="weekly_tiling",
    )
    res = apply_load_repair_and_extension(raw_series, tmp_cfg)
    p = res.repaired_series.power_kw
    m_idx = res.repaired_series.month_indices
    return {
        m: round(float(np.sum(p[m_idx == m]) * STEP_HOURS), 1)
        for m in range(1, 13)
    }


def apply_load_repair_and_extension(
    raw_series: LoadSeries2025,
    cfg: LoadRepairConfig,
    diagnosis: Optional[LoadQualityDiagnosis] = None,
) -> LoadRepairResult:
    """
    Applies the configured gap imputation and optional full-year extension to `raw_series`
    non-destructively, returning a new `LoadSeries2025` with recomputed coverage metadata
    and a `uint8` `provenance_mask`.
    """
    diag = diagnosis if diagnosis is not None else diagnose_load_profile(raw_series)
    n = len(raw_series.power_kw)
    ts = raw_series.timestamps

    work_power = np.asarray(raw_series.power_kw, dtype=float).copy()
    raw_gap = getattr(raw_series, "is_gap", None)
    work_gap = (
        np.asarray(raw_gap, dtype=bool).copy()
        if raw_gap is not None and len(raw_gap) == n
        else np.zeros(n, dtype=bool)
    )
    prov = np.where(work_gap, PROV_GAP_UNFILLED, PROV_MEASURED).astype(np.uint8)
    warnings: List[str] = []

    s_b, e_b = getattr(raw_series, "active_slice_bounds", (0, n))
    s_b = max(0, min(n - 1, int(s_b))) if n > 0 else 0
    e_b = max(s_b + 1, min(n, int(e_b))) if n > 0 else 0

    # Optional opt-in: convert detected suspicious 0-kW drops into explicit gaps
    if cfg.treat_zero_drops_as_gaps and diag.suspicious_zero_drops:
        for drop in diag.suspicious_zero_drops:
            work_gap[drop.start_idx : drop.end_idx] = True
            work_power[drop.start_idx : drop.end_idx] = 0.0
            prov[drop.start_idx : drop.end_idx] = PROV_GAP_UNFILLED

    pre_gap_mask = work_gap.copy()
    stitch_max_gap_days = 366.0 if bool(cfg.allow_long_gaps) else 21.0

    # 1. Gap Imputation inside active_slice_bounds
    gap_method = str(cfg.gap_method or "ignore")
    if gap_method == "linear_micro":
        _impute_linear_micro_gaps(work_power, work_gap, prov, (s_b, e_b), max_steps=8)
    elif gap_method == "stitch":
        _, skipped_long = _impute_bidirectional_stitching(
            ts, work_power, work_gap, prov, (s_b, e_b), max_gap_days=stitch_max_gap_days
        )
        if skipped_long > 0:
            warnings.append(
                f"{skipped_long} gap(s) > 21 days were left unfilled by stitching. "
                "Enable long-gap stitching in Load Data Quality if you want to bridge them."
            )
    elif gap_method == "auto_hybrid":
        _impute_linear_micro_gaps(work_power, work_gap, prov, (s_b, e_b), max_steps=8)
        _, skipped_long = _impute_bidirectional_stitching(
            ts, work_power, work_gap, prov, (s_b, e_b), max_gap_days=stitch_max_gap_days
        )
        if skipped_long > 0:
            warnings.append(
                f"{skipped_long} gap(s) > 21 days were left unfilled by Auto-Hybrid. "
                "Enable long-gap stitching in Load Data Quality if you want to bridge them."
            )

    filled_interior_runs = _find_contiguous_runs(pre_gap_mask[s_b:e_b] & (~work_gap[s_b:e_b]))
    max_filled_gap_days = max(
        ((re_r - rs_r) * STEP_HOURS / 24.0 for rs_r, re_r in filled_interior_runs),
        default=0.0,
    )
    if max_filled_gap_days > 21.0:
        warnings.append(
            f"Long-gap stitching active (largest bridged gap: {max_filled_gap_days:.1f} days). "
            "Weekly rhythm is preserved across boundaries, but seasonal weather shifts are not captured."
        )

    # 2. Optional Short-Profile Year Extension
    ext_method = str(cfg.extension_method or "none")
    force_full_year = False
    calibrated_months = 0
    if not raw_series.is_full_year and ext_method in ("weekly_tiling", "monthly_bill_energy"):
        if not diag.extension_eligible:
            warnings.append(
                f"Year extension skipped: recorded duration ({diag.recorded_days:.1f} days) is below the 7-day minimum."
            )
            ext_method = "none"
        else:
            _extend_weekly_tiling(ts, work_power, work_gap, prov)
            if ext_method == "monthly_bill_energy" and cfg.monthly_bill_kwh:
                calibrated_months = _calibrate_monthly_bill_energy(
                    raw_series.month_indices, work_power, prov, cfg.monthly_bill_kwh
                )
            force_full_year = True
            warnings.append(
                "Annual Peak Caveat: Short samples may not capture the true annual facility peak; "
                "verify peak demand before finalizing BESS sizing."
            )

    # 3. Provenance shares & metadata summary
    if force_full_year:
        eval_mask = np.ones(n, dtype=bool)
    else:
        eval_mask = np.zeros(n, dtype=bool)
        eval_mask[s_b:e_b] = True

    eval_total = max(1, int(np.sum(eval_mask)))
    prov_eval = prov[eval_mask]
    measured_count = int(np.sum(prov_eval == PROV_MEASURED))
    gap_unfilled_count = int(np.sum(prov_eval == PROV_GAP_UNFILLED))
    linear_count = int(np.sum(prov_eval == PROV_LINEAR_IMPUTED))
    stitched_count = int(np.sum(prov_eval == PROV_STITCHED))
    ext_tiled_count = int(np.sum(prov_eval == PROV_EXTRAPOLATED_TILED))
    ext_bill_count = int(np.sum(prov_eval == PROV_EXTRAPOLATED_BILL_CALIBRATED))
    synthetic_count = linear_count + stitched_count + ext_tiled_count + ext_bill_count

    measured_share = round((measured_count / eval_total) * 100.0, 1)
    synthetic_share = round((synthetic_count / eval_total) * 100.0, 1)

    gap_label = GAP_METHOD_OPTIONS.get(gap_method, gap_method)
    ext_label = EXTENSION_METHOD_OPTIONS.get(ext_method, ext_method)
    if ext_method != "none":
        short_tag = "E3 Bill-Calibrated" if ext_method == "monthly_bill_energy" else "E1 Tiled 365d"
    elif gap_method != "ignore":
        short_tag = "Auto-Hybrid" if gap_method == "auto_hybrid" else ("Stitched" if gap_method == "stitch" else "Micro-Repaired")
    else:
        short_tag = "Raw"

    accuracy_assessment = _evaluate_repair_accuracy(
        diag=diag,
        synthetic_share_pct=synthetic_share,
        max_filled_gap_days=max_filled_gap_days,
        ext_method=ext_method,
        calibrated_months=calibrated_months,
        allow_long_gaps=bool(cfg.allow_long_gaps),
    )

    summary: Dict[str, Any] = {
        "gap_method": gap_method,
        "gap_method_label": gap_label,
        "treat_zero_drops_as_gaps": bool(cfg.treat_zero_drops_as_gaps),
        "allow_long_gaps": bool(cfg.allow_long_gaps),
        "extension_method": ext_method,
        "extension_method_label": ext_label,
        "calibrated_months": calibrated_months,
        "short_tag": short_tag,
        "measured_pct": measured_share,
        "synthetic_pct": synthetic_share,
        "gap_unfilled_pct": round((gap_unfilled_count / eval_total) * 100.0, 1),
        "linear_imputed_steps": linear_count,
        "stitched_steps": stitched_count,
        "extrapolated_steps": ext_tiled_count + ext_bill_count,
        "max_filled_gap_days": round(max_filled_gap_days, 1),
        "accuracy_assessment": accuracy_assessment,
    }

    repaired_series = _rebuild_load_series_with_metadata(
        base_series=raw_series,
        new_power_kw=work_power,
        new_is_gap=work_gap,
        provenance_mask=prov,
        repair_metadata=summary,
        force_full_year=force_full_year,
    )

    raw_energy = float(raw_series.total_energy_kwh)
    new_energy = float(repaired_series.total_energy_kwh)
    energy_delta_kwh = round(new_energy - raw_energy, 1)
    energy_delta_pct = round((energy_delta_kwh / raw_energy) * 100.0, 2) if raw_energy > 1e-6 else 0.0
    peak_delta_kw = round(float(repaired_series.peak_demand_kw) - float(raw_series.peak_demand_kw), 2)

    return LoadRepairResult(
        repaired_series=repaired_series,
        provenance_mask=prov,
        summary=summary,
        energy_delta_kwh=energy_delta_kwh,
        energy_delta_pct=energy_delta_pct,
        peak_delta_kw=peak_delta_kw,
        synthetic_share_pct=synthetic_share,
        warnings=warnings,
    )


def _evaluate_repair_accuracy(
    *,
    diag: LoadQualityDiagnosis,
    synthetic_share_pct: float,
    max_filled_gap_days: float,
    ext_method: str,
    calibrated_months: int,
    allow_long_gaps: bool,
) -> Dict[str, Any]:
    """Compute a transparent mathematical accuracy & uncertainty estimate for repaired/extended loads."""
    cv_week_pct = float(diag.cv_week_pct) if diag.cv_week_pct is not None else 25.0
    max_gap_d = round(float(max_filled_gap_days), 1)
    synth_pct = float(synthetic_share_pct)

    if synth_pct <= 0.0:
        return {
            "confidence_tier": "Exact (Measured)",
            "estimated_energy_uncertainty_pct": 0.0,
            "max_filled_gap_days": 0.0,
            "weekly_cv_pct": round(cv_week_pct, 1),
            "explanation": "No synthetic intervals were added; all active data points are directly measured.",
        }

    gap_drift = (
        1.0
        if max_gap_d <= 7.0
        else (1.35 if max_gap_d <= 21.0 else 1.35 + 0.025 * min(120.0, max_gap_d - 21.0))
    )
    ext_factor = 1.5 if ext_method == "weekly_tiling" else (0.6 if ext_method == "monthly_bill_energy" else 1.0)
    raw_err_pct = (synth_pct / 100.0) * max(10.0, cv_week_pct) * gap_drift * ext_factor
    est_err_pct = round(max(0.5, min(45.0, raw_err_pct)), 1)

    if max_gap_d > 21.0 or (allow_long_gaps and max_gap_d > 21.0) or synth_pct > 25.0 or est_err_pct >= 12.0:
        tier = "Low (Long-Gap / Heavy Extrapolation — Verify)"
    elif max_gap_d > 7.0 or synth_pct >= 5.0 or est_err_pct >= 4.0:
        tier = "Moderate"
    else:
        tier = "High"

    reasons: List[str] = [
        f"~{synth_pct:.1f}% of active steps are synthetic",
        f"observed week-to-week CV is {cv_week_pct:.1f}%"
        if diag.cv_week_pct is not None
        else "conservative baseline weekly CV of 25.0% assumed",
    ]
    if max_gap_d > 0.0:
        reasons.append(f"largest bridged interior gap is {max_gap_d:.1f} days")
    if ext_method == "monthly_bill_energy" and calibrated_months > 0:
        reasons.append(f"extended period calibrated to {calibrated_months} utility bill month(s)")
    elif ext_method == "weekly_tiling":
        reasons.append("year extension repeats typical recorded weeks across unmeasured seasons")

    caveat = (
        "Boundary stitching preserves weekday/diurnal rhythm, not seasonal weather shifts or unseen peak spikes."
        if max_gap_d > 21.0 or ext_method == "weekly_tiling"
        else "Local gap fills follow neighboring patterns closely, though rare unmeasured spikes cannot be reconstructed."
    )
    explanation = (
        f"Estimated total-energy uncertainty +/-{est_err_pct:.1f}% ({'; '.join(reasons)}). {caveat}"
    )

    return {
        "confidence_tier": tier,
        "estimated_energy_uncertainty_pct": est_err_pct,
        "max_filled_gap_days": max_gap_d,
        "weekly_cv_pct": round(cv_week_pct, 1),
        "explanation": explanation,
    }


def format_load_quality_summary_text(summary: Optional[Dict[str, Any]]) -> str:
    """Formats a concise 1-line provenance string for Excel & PDF reports."""
    if not summary:
        return "100.0% measured (unmodified baseline)"
    meas = float(summary.get("measured_pct", 100.0))
    synth = float(summary.get("synthetic_pct", 0.0))
    gap_pct = float(summary.get("gap_unfilled_pct", 0.0))
    parts: List[str] = [f"{meas:.1f}% measured"]
    if synth > 0.0:
        tag = str(summary.get("short_tag") or summary.get("gap_method_label") or "Repaired")
        parts.append(f"{synth:.1f}% filled/extended ({tag})")
    if gap_pct > 0.0:
        parts.append(f"{gap_pct:.1f}% unfilled gap")
    return ", ".join(parts)

