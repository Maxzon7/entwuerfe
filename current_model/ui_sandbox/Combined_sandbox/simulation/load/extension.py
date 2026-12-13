"""
Short-profile full-year extension (E1 weekly tiling, E3 bill calibration) and metadata rebuild.
"""

from typing import Any, Dict, List, Optional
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
    EXTENSION_METHOD_OPTIONS,
    GAP_METHOD_OPTIONS,
    PROV_EXTRAPOLATED_BILL_CALIBRATED,
    PROV_EXTRAPOLATED_TILED,
    PROV_GAP_UNFILLED,
    PROV_LINEAR_IMPUTED,
    PROV_MEASURED,
    PROV_STITCHED,
    STEP_HOURS,
    STEPS_PER_DAY,
    LoadQualityDiagnosis,
    LoadRepairConfig,
    LoadRepairResult,
)
from .diagnosis import _compute_slot_medians, _find_contiguous_runs, diagnose_load_profile
from .repair import (
    _evaluate_repair_accuracy,
    _impute_bidirectional_stitching,
    _impute_linear_micro_gaps,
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
    if not np.any(~gap_mask):
        return 0

    slot_table, global_med = _compute_slot_medians(timestamps, power_kw, gap_mask)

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
        template = pool[week_idx % len(pool)] if pool else slot_table[d_of_wk]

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


__all__ = [
    "_rebuild_load_series_with_metadata",
    "_extend_weekly_tiling",
    "_calibrate_monthly_bill_energy",
    "compute_tiled_monthly_kwh_defaults",
    "apply_load_repair_and_extension",
    "format_load_quality_summary_text",
]
