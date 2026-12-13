"""
Gap imputation methods (Linear Micro-Gaps, Bidirectional Stitching) and accuracy estimation.
"""

from typing import Any, Dict, List, Optional, Tuple
import numpy as np
import pandas as pd

from ...domain.models.load import (
    PROV_LINEAR_IMPUTED,
    PROV_STITCHED,
    STEP_HOURS,
    STEPS_PER_WEEK,
    LoadQualityDiagnosis,
)
from .diagnosis import _compute_slot_medians, _find_contiguous_runs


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


__all__ = [
    "_impute_linear_micro_gaps",
    "_impute_bidirectional_stitching",
    "_evaluate_repair_accuracy",
]
