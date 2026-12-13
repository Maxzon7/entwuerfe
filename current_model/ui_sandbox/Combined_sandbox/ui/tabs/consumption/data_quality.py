"""
Load quality diagnostics, gap imputation, and short-profile year extension fragment
(`ui_sandbox/Combined_sandbox/ui/tabs/consumption/data_quality.py`).
"""

from typing import Dict, List, Optional
import numpy as np
import pandas as pd
import streamlit as st

try:
    from ui.common.cards import render_kpi_card
    from ui_sandbox.Currentsituation_sandbox.engine.config_and_models import LoadSeries2025
except ImportError:
    from current_model.ui.common.cards import render_kpi_card
    from current_model.ui_sandbox.Currentsituation_sandbox.engine.config_and_models import LoadSeries2025

from ....charts.load_repair_charts import create_load_repair_preview_figure
from ....domain.models.load import (
    EXTENSION_METHOD_OPTIONS,
    GAP_METHOD_OPTIONS,
    LoadQualityDiagnosis,
    LoadRepairConfig,
)
from ....simulation.load.diagnosis import diagnose_load_profile
from ....simulation.load.extension import (
    apply_load_repair_and_extension,
    format_load_quality_summary_text,
)
from ....state import _get_raw_load_series, _load_fingerprint, _sync_shared_load_series


_MONTH_LABELS_SHORT = [
    "Jan", "Feb", "Mar", "Apr", "May", "Jun",
    "Jul", "Aug", "Sep", "Oct", "Nov", "Dec",
]


@st.cache_data(show_spinner=False)
def _cached_diagnose_load_profile(
    fp_key: tuple,
    power_kw: np.ndarray,
    is_gap: np.ndarray,
    ts_ns: np.ndarray,
    month_indices: np.ndarray,
    is_peak_tou: np.ndarray,
    recorded_days: float,
    is_full_year: bool,
    active_start_iso: Optional[str],
    active_end_iso: Optional[str],
) -> LoadQualityDiagnosis:
    """Cached load-profile diagnostic keyed on the raw profile fingerprint."""
    _ = fp_key
    ts = pd.DatetimeIndex(pd.to_datetime(ts_ns, unit="ns"))
    series = LoadSeries2025(
        timestamps=ts,
        power_kw=power_kw,
        energy_kwh=power_kw * 0.25,
        month_indices=month_indices,
        is_peak_tou=is_peak_tou,
        is_gap=is_gap,
        active_start_ts=pd.Timestamp(active_start_iso) if active_start_iso else None,
        active_end_ts=pd.Timestamp(active_end_iso) if active_end_iso else None,
        recorded_days=recorded_days,
        is_full_year=is_full_year,
    )
    return diagnose_load_profile(series)


@st.fragment
def _render_load_quality_and_repair_fragment() -> None:
    """
    Isolated `@st.fragment` for Data Quality Diagnostics, Gap Imputation, and Short-Profile
    Year Extension (zero downstream reruns until the user clicks `Apply to Simulation`).
    """
    raw_series, _ = _get_raw_load_series()
    if float(raw_series.total_energy_kwh) <= 0.0:
        return

    raw_fp = _load_fingerprint(raw_series)
    act_s = getattr(raw_series, "active_start_ts", None)
    act_e = getattr(raw_series, "active_end_ts", None)
    raw_gap = (
        np.asarray(raw_series.is_gap, dtype=bool)
        if getattr(raw_series, "is_gap", None) is not None
        else np.zeros(len(raw_series.power_kw), dtype=bool)
    )
    diag = _cached_diagnose_load_profile(
        fp_key=raw_fp,
        power_kw=np.asarray(raw_series.power_kw, dtype=float),
        is_gap=raw_gap,
        ts_ns=raw_series.timestamps.asi8.astype(np.int64),
        month_indices=np.asarray(raw_series.month_indices, dtype=np.intp),
        is_peak_tou=np.asarray(raw_series.is_peak_tou, dtype=bool),
        recorded_days=float(getattr(raw_series, "recorded_days", 365.0) or 365.0),
        is_full_year=bool(getattr(raw_series, "is_full_year", True)),
        active_start_iso=act_s.isoformat() if act_s is not None else None,
        active_end_iso=act_e.isoformat() if act_e is not None else None,
    )

    has_active_repair = (
        isinstance(st.session_state.get("comb_repaired_load_series"), LoadSeries2025)
        and st.session_state.get("comb_repaired_raw_fp") == raw_fp
    )

    # Clean Screen Policy: keep collapsed 1-line badge for complete full-year profiles
    if (
        len(diag.interior_gaps) == 0
        and len(diag.suspicious_zero_drops) == 0
        and diag.is_full_year
        and not has_active_repair
    ):
        with st.expander(":material/verified: Data Quality: Complete Full-Year Profile (100% Measured)", expanded=False):
            st.caption("No interior gaps, suspicious 0-kW drops, or partial-year truncation detected.")
        return

    st.write("")
    expander_title = ":material/build_circle: Data Quality, Gap Repair & Year Extension"
    if has_active_repair:
        rep_s = st.session_state["comb_repaired_load_series"]
        expander_title += f" — Active: {format_load_quality_summary_text(getattr(rep_s, 'repair_metadata', None))}"

    with st.expander(expander_title, expanded=True):
        # Diagnostic summary row (2 essential cards)
        d1, d2 = st.columns(2)
        with d1:
            render_kpi_card(
                title="Measured Data",
                value=f"{diag.recorded_days:.1f} days",
                subtext="Full year" if diag.is_full_year else "Partial-year sample",
                status="ok" if diag.is_full_year else "default",
            )
        with d2:
            gap_notes: List[str] = []
            if diag.dst_gap_count > 0:
                gap_notes.append(f"{diag.dst_gap_count} probable DST shift(s)")
            if diag.suspicious_zero_drops:
                gap_notes.append(f"{len(diag.suspicious_zero_drops)} suspicious 0-kW drop(s)")
            if not gap_notes:
                gap_sub = (
                    "No interior gaps"
                    if not diag.interior_gaps
                    else f"Recommended: {GAP_METHOD_OPTIONS.get(diag.recommended_gap_method, '')}"
                )
            else:
                gap_sub = " | ".join(gap_notes)
            render_kpi_card(
                title="Detected Gaps",
                value=f"{len(diag.interior_gaps)} gap(s) ({diag.total_gap_hours:,.1f} h)",
                subtext=gap_sub,
                status="ok" if (not diag.interior_gaps and not diag.suspicious_zero_drops) else "default",
            )

        if diag.warnings:
            st.caption(f":material/info: {' | '.join(diag.warnings)}")

        last_cfg: Optional[LoadRepairConfig] = (
            st.session_state.get("comb_last_repair_cfg") if has_active_repair else None
        )

        # Controls Panel: Section A (Gap Imputation) + Section B (Year Extension)
        monthly_bill_kwh: Optional[Dict[int, float]] = None
        with st.container(border=True):
            st.markdown("**Repair & Extension Settings**")
            c_gap, c_ext = st.columns(2)
            with c_gap:
                gap_keys = list(GAP_METHOD_OPTIONS.keys())
                default_gap_key = last_cfg.gap_method if last_cfg is not None else "ignore"
                gap_idx = gap_keys.index(default_gap_key) if default_gap_key in gap_keys else 0
                sel_gap_method = st.selectbox(
                    "Gap Imputation Method",
                    options=gap_keys,
                    index=gap_idx,
                    format_func=lambda k: GAP_METHOD_OPTIONS[k],
                    key="comb_repair_gap_method_sel",
                )
                treat_zeros = False
                if diag.suspicious_zero_drops:
                    treat_zeros = st.checkbox(
                        f"Include {len(diag.suspicious_zero_drops)} suspicious 0-kW drop(s) as gaps",
                        value=bool(last_cfg.treat_zero_drops_as_gaps) if last_cfg is not None else False,
                        key="comb_repair_zero_drops_chk",
                    )
                has_long_gaps = any(
                    g.category == "long" for g in getattr(diag, "interior_gaps", [])
                )
                allow_long_gaps = False
                if sel_gap_method in ("stitch", "auto_hybrid") and has_long_gaps:
                    allow_long_gaps = st.checkbox(
                        "Allow stitching of long gaps (> 21 days — reduces seasonal accuracy)",
                        value=bool(getattr(last_cfg, "allow_long_gaps", False)) if last_cfg is not None else False,
                        key="comb_repair_allow_long_gaps_chk",
                        help=(
                            "Bridges gaps longer than 21 days via bidirectional slot-median stitching. "
                            "Check the Estimated Accuracy card below before applying."
                        ),
                    )

            with c_ext:
                if not diag.is_full_year:
                    ext_keys = ["none", "weekly_tiling"]
                    default_ext_key = last_cfg.extension_method if last_cfg is not None else "none"
                    if default_ext_key == "monthly_bill_energy":
                        default_ext_key = "weekly_tiling"
                    ext_idx = ext_keys.index(default_ext_key) if default_ext_key in ext_keys else 0
                    sel_ext_method = st.selectbox(
                        "Full-Year Extension (365 Days)",
                        options=ext_keys,
                        index=ext_idx,
                        format_func=lambda k: EXTENSION_METHOD_OPTIONS[k],
                        disabled=not diag.extension_eligible,
                        key="comb_repair_ext_method_sel",
                        help="Keep only your measured dates, or repeat your typical week to fill a full 365-day year (needed for multi-year financials).",
                    )
                else:
                    sel_ext_method = "none"
                    st.caption(":material/event_available: Profile already spans a full year (>= 350 days); year extension is not required.")

        preview_cfg = LoadRepairConfig(
            gap_method=sel_gap_method,
            treat_zero_drops_as_gaps=treat_zeros,
            allow_long_gaps=allow_long_gaps,
            extension_method=sel_ext_method,
            monthly_bill_kwh=monthly_bill_kwh,
        )
        preview_res = apply_load_repair_and_extension(raw_series, preview_cfg, diagnosis=diag)

        # Live Preview KPIs + Integrated Accuracy Card (runs strictly inside @st.fragment)
        acc = (preview_res.summary or {}).get("accuracy_assessment") or {}
        tier = str(acc.get("confidence_tier", "Exact (Measured)"))
        err_pct = float(acc.get("estimated_energy_uncertainty_pct", 0.0))
        expl = str(acc.get("explanation", ""))
        short_tier = "Low — Verify" if tier.startswith("Low") else tier

        pk1, pk2, pk3 = st.columns(3)
        with pk1:
            peak_sub = (
                f"{preview_res.peak_delta_kw:+,.1f} kW vs. raw"
                if abs(preview_res.peak_delta_kw) >= 0.05
                else "Unchanged vs. raw"
            )
            render_kpi_card(
                title="Resulting Peak Demand",
                value=f"{preview_res.repaired_series.peak_demand_kw:,.1f} kW",
                subtext=peak_sub,
                status="default",
            )
        with pk2:
            render_kpi_card(
                title="Repaired Data Share",
                value=f"{preview_res.synthetic_share_pct:.1f}%",
                subtext=format_load_quality_summary_text(preview_res.summary),
                status="ok" if preview_res.synthetic_share_pct == 0.0 else "default",
            )
        with pk3:
            render_kpi_card(
                title="Annual Energy Uncertainty",
                value="Exact" if preview_res.synthetic_share_pct <= 0.0 else f"±{err_pct:.1f}%",
                subtext="100% measured" if preview_res.synthetic_share_pct <= 0.0 else f"Shape/Peak Confidence: {short_tier}",
                status="ok" if (preview_res.synthetic_share_pct <= 0.0 or tier == "High") else "default",
            )

        if preview_res.synthetic_share_pct > 0.0 and expl:
            st.caption(f":material/analytics: {expl}")
        elif preview_res.warnings:
            st.caption(f":material/info: {' | '.join(preview_res.warnings)}")

        fig_prev = create_load_repair_preview_figure(
            timestamps=preview_res.repaired_series.timestamps,
            raw_power_kw=raw_series.power_kw,
            repaired_power_kw=preview_res.repaired_series.power_kw,
            provenance_mask=preview_res.provenance_mask,
            is_gap_repaired=preview_res.repaired_series.is_gap,
        )
        st.plotly_chart(fig_prev, use_container_width=True, key="comb_repair_preview_chart")

        # Explicit Apply / Reset Action Buttons
        b_apply, b_reset = st.columns(2)
        with b_apply:
            if st.button(
                "Apply to Simulation",
                type="primary",
                icon=":material/check_circle:",
                use_container_width=True,
                key="comb_repair_apply_btn",
            ):
                st.session_state["comb_repaired_load_series"] = preview_res.repaired_series
                st.session_state["comb_repaired_raw_fp"] = raw_fp
                st.session_state["comb_last_repair_cfg"] = preview_cfg
                _sync_shared_load_series()
                st.rerun()
        with b_reset:
            if st.button(
                "Reset to Raw",
                icon=":material/restart_alt:",
                disabled=not has_active_repair,
                use_container_width=True,
                key="comb_repair_reset_btn",
            ):
                st.session_state.pop("comb_repaired_load_series", None)
                st.session_state.pop("comb_repaired_raw_fp", None)
                st.session_state.pop("comb_last_repair_cfg", None)
                _sync_shared_load_series()
                st.rerun()

        with st.expander("How Gap Repair, Year Extension & Accuracy Work", expanded=False, icon=":material/help_outline:"):
            cv_live = float(acc.get("weekly_cv_pct", diag.cv_week_pct if diag.cv_week_pct is not None else 25.0))
            max_gap_live = float(acc.get("max_filled_gap_days", 0.0))
            drift_live = (
                1.0
                if max_gap_live <= 7.0
                else (1.35 if max_gap_live <= 21.0 else 1.35 + 0.025 * min(120.0, max_gap_live - 21.0))
            )
            ext_live = 1.5 if sel_ext_method == "weekly_tiling" else (0.6 if sel_ext_method == "monthly_bill_energy" else 1.0)
            if preview_res.synthetic_share_pct > 0.0:
                live_calc_block = (
                    f"\n**Live Calculation for Current Preview**\n"
                    f"- `Repaired Share = {preview_res.synthetic_share_pct:.1f}%` "
                    f"(the remaining `{100.0 - preview_res.synthetic_share_pct:.1f}%` is directly measured with `0%` error)\n"
                    f"- `Weekly Stability (CV) = {cv_live:.1f}%` "
                    f"(measured across `{diag.complete_weeks}` complete week(s))\n"
                    f"- `Gap Drift Factor = {drift_live:.2f}` "
                    f"(from largest bridged gap `{max_gap_live:.1f} days`)\n"
                    f"- `Extension Factor = {ext_live:.1f}` "
                    f"(`1.0` = no year extension, `1.5` = full-year extension)\n"
                    f"- **Result:** `{preview_res.synthetic_share_pct:.1f}% * {cv_live:.1f}% * {drift_live:.2f} * {ext_live:.1f} ≈ ±{err_pct:.1f}%` "
                    f"(bounded to `0.5%–45.0%`) -> **Shape/Peak Confidence: `{short_tier}`**\n"
                )
            else:
                live_calc_block = (
                    "\n**Live Calculation for Current Preview**\n"
                    "- `Repaired Share = 0.0%` — all active intervals are measured, so **Annual Energy Uncertainty = `Exact` (`0.0%`)**.\n"
                )

            st.markdown(
                f"""
**1. Gap Imputation Methods**
- **Linear Micro-Gap (`<= 2 h` / `<= 8 steps`):** Draws a straight line between the last measured value before the gap and the first measured value after it: `P(t) = P_start + alpha * (P_end - P_start)`. Best for short meter dropouts or DST clock shifts.
- **Pre/Post Calendar Stitching:** Replaces missing intervals using the matching **weekday & 15-minute slot** measured directly before and after the gap, blending smoothly across the gap: `P(t) = w(t) * P_before(slot) + (1 - w(t)) * P_after(slot)`, where `w(t)` ramps linearly from `1` at the start of the gap to `0` at the end.
- **Auto-Hybrid (Recommended):** Uses fast linear interpolation for micro-gaps (`<= 2 h`) and calendar stitching for medium/multi-day gaps.
- **Long Gaps (`> 21 days`, opt-in):** Skipped by default because seasonal weather and holiday schedules can differ across months. Enabling long-gap stitching closes them mathematically via boundary calendar blending, but seasonal shifts inside the gap remain unknown.

**2. Full-Year Extension (`>= 7 days -> 365 days`)**
- **Keep Measured Period Only (No Extension):** Simulates only your recorded dates with no synthetic months added.
- **Extend to Full Year (Repeat Typical Week):** Computes the typical power per `(weekday, 15-min slot)` from all recorded days (median profile) and tiles it across the unmeasured months to create a complete 365-day year.

**3. Annual Energy Uncertainty vs. Shape/Peak Confidence (Formulas)**
- **Weekly Stability (`CV`):** `CV = StdDev(Weekly kWh) / Mean(Weekly kWh)`. A low CV (`< 15%`) means week-to-week electricity demand is consistent and predictable.
- **Gap Drift Factor:** `1.0` for gaps `<= 7 d`, `1.35` for `7–21 d`, and `1.35 + 0.025 * min(120, gap_days - 21)` above `21 d`.
- **Extension Factor:** `1.0` (no year extension) or `1.5` (Full-Year Extension repeating the typical week across unmeasured seasons).
- **Annual Energy Uncertainty (`±%`):** `Repaired Share * Weekly CV * Gap Drift Factor * Extension Factor` (bounded between `0.5%` and `45.0%`).
- **Why `±%` can be small while Shape/Peak Confidence is `Low — Verify`:**
  The `±%` metric applies **only to the total annual energy (`kWh`)** — because most of the year is directly measured (`0%` error), even a large uncertainty inside a 3-week gap only shifts the annual total by a few percent. **Shape/Peak Confidence** (`High`: `< 5%` synthetic & gaps `<= 7 d`; `Moderate`: `7–21 d` or `5–25%` synthetic; `Low — Verify`: gaps `> 21 d`, `> 25%` synthetic, or `>= 12%` energy uncertainty) warns that individual **15-minute peaks, holidays, or weather shifts inside a long gap** cannot be known and should be checked before battery sizing.
{live_calc_block}
                """.strip()
            )
