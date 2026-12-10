"""
Subtab 1: Facility Consumption Profile view (1-Click Reference Presets, CSV & Synthetic Ingestion).
"""

from typing import Dict, Optional
import numpy as np
import pandas as pd
import streamlit as st

from .state_and_helpers import (
    LoadSeries2025,
    CombinedSystemConfig,
    CombinedFinancialConfig,
    GAP_METHOD_OPTIONS,
    EXTENSION_METHOD_OPTIONS,
    LoadQualityDiagnosis,
    LoadRepairConfig,
    render_kpi_card,
    synthesize_benchmark_load_profile_2025,
    synthesize_edemsa_salentein_load_profile_2025,
    render_tab1_consumption,
    apply_utility_tariff_presets,
    _extract_active_simulation_arrays,
    _get_raw_load_series,
    _load_fingerprint,
    _sync_shared_load_series,
    diagnose_load_profile,
    apply_load_repair_and_extension,
    compute_tiled_monthly_kwh_defaults,
    format_load_quality_summary_text,
    create_load_repair_preview_figure,
)
from .subtab6_financials_bill_and_hardware import _queue_fin_cfg_widget_sync

# ======================================================================================
# LEVEL 2 — SUBTAB 1: Consumption (Always Active)
# ======================================================================================

REFERENCE_SCENARIOS: dict = {
    "Commercial Bakery / Office (250 kW Peak / Enexis Netbeheer)": {
        "type": "commercial_hvac",
        "peak_kw": 250.0,
        "grid_limit_kw": 180.0,
    },
    "Rotterdam WKO Heat Pump (110 kW Peak / Stedin Netbeheer)": {
        "type": "commercial_hvac",
        "peak_kw": 110.0,
        "grid_limit_kw": 75.0,
    },
    "Heavy Industrial Logistics (550 kW Peak / Liander Netbeheer)": {
        "type": "commercial_hvac",
        "peak_kw": 550.0,
        "grid_limit_kw": 380.0,
    },
    "Bodegas Salentein Mendoza (430 kW Peak / EDEMSA)": {
        "type": "edemsa_salentein",
        "peak_kw": 691.0,
        "grid_limit_kw": 430.0,
    },
}


def render_subtab1_consumption(load_series: LoadSeries2025) -> None:
    """
    Renders Subtab 1: Consumption (1-Click Reference Scenarios, CSV upload, and 4 Base KPIs).
    """
    cur_sys: CombinedSystemConfig = st.session_state["comb_system_cfg"]
    _, act_load_kw, act_gap, rec_days, is_full_yr = _extract_active_simulation_arrays(load_series)
    valid_load = act_load_kw[~act_gap] if (len(act_load_kw) > 0 and np.any(~act_gap)) else act_load_kw
    ann_kwh = float(load_series.total_energy_kwh)
    peak_kw = float(load_series.peak_demand_kw)
    avg_kw = float(np.mean(valid_load)) if len(valid_load) > 0 else 0.0
    over_arr = np.maximum(0.0, act_load_kw - float(cur_sys.grid_limit_kw))
    over_kw = float(np.max(over_arr)) if len(over_arr) > 0 else 0.0
    over_hrs = float(np.sum(over_arr > 0.05) * 0.25)
    over_kwh = float(np.sum(over_arr) * 0.25)

    # 4 Base KPIs
    k1, k2, k3, k4 = st.columns(4)
    with k1:
        render_kpi_card(
            title="Annual Consumption" if is_full_yr else f"Period Consumption ({rec_days:.0f} days)",
            value=f"{ann_kwh:,.0f} kWh",
            subtext="Total annual electricity demand" if is_full_yr else f"Recorded demand across {rec_days:.0f} days",
            status="default",
        )
    with k2:
        render_kpi_card(
            title="Peak Demand",
            value=f"{peak_kw:,.1f} kW",
            subtext="Highest 15-minute load spike",
            status="default",
        )
    with k3:
        render_kpi_card(
            title="Average Load",
            value=f"{avg_kw:,.1f} kW",
            subtext=f"Load factor: {(avg_kw / max(1.0, peak_kw) * 100.0):.1f}%",
            status="default",
        )
    with k4:
        render_kpi_card(
            title="Overload above Grid Limit",
            value=f"{over_kw:,.1f} kW ({over_hrs:,.1f} hrs)",
            subtext=f"{over_kwh:,.0f} kWh above {cur_sys.grid_limit_kw:,.0f} kW limit",
            status="ok" if over_kw <= 0.05 else "alert",
        )

    if ann_kwh <= 0.0:
        st.info(
            ":material/info: **No consumption profile loaded yet (starting at 0 kWh).** "
            "Upload a CSV file, build a custom profile below, or open **Example Profiles** to load a sample."
        )

    # Reference Profiles (collapsed by default, no pre-selected profile)
    with st.expander(":material/dataset: Example Profiles", expanded=False):
        with st.form("comb_ref_scenario_form"):
            sc1, sc_btn = st.columns([2.5, 1.2])
            with sc1:
                ref_names = list(REFERENCE_SCENARIOS.keys())
                sel_sc = st.selectbox(
                    "Select Profile",
                    options=ref_names,
                    index=None,
                    placeholder="Choose an example profile...",
                    key="comb_ref_scenario_select",
                    help="Loads a ready-made consumption profile and grid limit.",
                )
            with sc_btn:
                st.write("")
                apply_sc = st.form_submit_button(
                    "Load Profile",
                    icon=":material/download:",
                    use_container_width=True,
                )

        if apply_sc and sel_sc is None:
            st.warning("Please select an example profile before clicking **Load Profile**.")
        elif apply_sc and sel_sc in REFERENCE_SCENARIOS:
            sc_info = REFERENCE_SCENARIOS[sel_sc]
            cur_sys.grid_limit_kw = float(sc_info["grid_limit_kw"])
            st.session_state["comb_pending_mix_widget_sync"] = {
                "comb_grid_limit_input": cur_sys.grid_limit_kw,
                "comb_mix_grid_limit_num": cur_sys.grid_limit_kw,
            }
            if sc_info["type"] == "edemsa_salentein":
                bench_profile = synthesize_edemsa_salentein_load_profile_2025()
                dso_match, tier_match = "EDEMSA Mendoza (Single-Utility)", "T2 RMT (Bodegas Salentein 430 kW)"
            elif "Stedin" in sel_sc:
                bench_profile = synthesize_benchmark_load_profile_2025(
                    profile_type=sc_info["type"],
                    nominal_peak_kw=float(sc_info["peak_kw"]),
                )
                dso_match, tier_match = "Stedin Netbeheer B.V.", "Transformer MV/LV (> 50 to 125 kW)"
            elif "Liander" in sel_sc:
                bench_profile = synthesize_benchmark_load_profile_2025(
                    profile_type=sc_info["type"],
                    nominal_peak_kw=float(sc_info["peak_kw"]),
                )
                dso_match, tier_match = "Liander Netbeheer B.V.", "MV-D (125 to 1,500 kW)"
            else:
                bench_profile = synthesize_benchmark_load_profile_2025(
                    profile_type=sc_info["type"],
                    nominal_peak_kw=float(sc_info["peak_kw"]),
                )
                dso_match, tier_match = "Enexis Netbeheer B.V.", "MV-D (125 to 1,500 kW)"

            fin_cfg = st.session_state.get("comb_fin_cfg")
            if isinstance(fin_cfg, CombinedFinancialConfig):
                apply_utility_tariff_presets(
                    dso_choice=dso_match,
                    tier_choice=tier_match,
                    supp_choice="Vattenfall Business",
                    supp_plan="Fixed 1-Year (Dual TOU HT/NT)",
                    meter_choice="Fudura B.V.",
                    meter_tier="15-Min Interval Telemetry MV (Large Consumer)",
                    fin_cfg=fin_cfg,
                )
                _queue_fin_cfg_widget_sync(fin_cfg)
                st.session_state["comb_preset_dso_sel"] = dso_match
                st.session_state["comb_preset_tier_sel"] = tier_match

            st.session_state["active_load_series_2025"] = bench_profile
            st.session_state["comb_active_load_series"] = bench_profile
            st.session_state["active_csv_filename"] = sel_sc
            st.session_state["comb_active_load_label"] = f"Reference: {sel_sc}"
            st.session_state["tab1_active_source"] = "benchmark"
            st.session_state.pop("comb_repaired_load_series", None)
            st.session_state.pop("comb_repaired_raw_fp", None)
            st.session_state.pop("comb_last_repair_cfg", None)
            _sync_shared_load_series()
            st.rerun()

    st.write("")
    render_tab1_consumption(key_prefix="comb_tab1_cons")
    _render_load_quality_and_repair_fragment()
    _sync_shared_load_series()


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
        # Diagnostic summary row
        d1, d2, d3, d4 = st.columns(4)
        with d1:
            render_kpi_card(
                title="Recorded Coverage",
                value=f"{diag.recorded_days:.1f} days",
                subtext="Full year" if diag.is_full_year else "Partial-year sample",
                status="ok" if diag.is_full_year else "alert",
            )
        with d2:
            render_kpi_card(
                title="Interior Gaps",
                value=f"{len(diag.interior_gaps)} ({diag.total_gap_hours:,.1f} h)",
                subtext=(
                    f"{diag.dst_gap_count} probable DST shift(s)"
                    if diag.dst_gap_count > 0
                    else ("No interior gaps" if not diag.interior_gaps else f"Recommended: {GAP_METHOD_OPTIONS.get(diag.recommended_gap_method, '')}")
                ),
                status="ok" if not diag.interior_gaps else "alert",
            )
        with d3:
            render_kpi_card(
                title="Suspicious 0-kW Drops",
                value=f"{len(diag.suspicious_zero_drops)}",
                subtext="Opt-in checkbox below" if diag.suspicious_zero_drops else "None detected",
                status="default" if not diag.suspicious_zero_drops else "alert",
            )
        with d4:
            cv_val = f"{diag.cv_week_pct:.1f}%" if diag.cv_week_pct is not None else "N/A"
            render_kpi_card(
                title="Weekly Stability (CV)",
                value=cv_val,
                subtext=f"{diag.complete_weeks} complete week(s)",
                status="ok" if (diag.cv_week_pct is not None and diag.cv_week_pct < 15.0) else "default",
            )

        for w_msg in diag.warnings:
            st.warning(w_msg, icon=":material/warning:")

        last_cfg: Optional[LoadRepairConfig] = (
            st.session_state.get("comb_last_repair_cfg") if has_active_repair else None
        )

        # Controls Row: Section A (Gap Imputation) + Section B (Year Extension)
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

        monthly_bill_kwh: Optional[Dict[int, float]] = None
        with c_ext:
            if not diag.is_full_year:
                ext_keys = list(EXTENSION_METHOD_OPTIONS.keys())
                default_ext_key = last_cfg.extension_method if last_cfg is not None else "none"
                ext_idx = ext_keys.index(default_ext_key) if default_ext_key in ext_keys else 0
                sel_ext_method = st.selectbox(
                    "Short-Profile Year Extension (365 Days)",
                    options=ext_keys,
                    index=ext_idx,
                    format_func=lambda k: EXTENSION_METHOD_OPTIONS[k],
                    disabled=not diag.extension_eligible,
                    key="comb_repair_ext_method_sel",
                    help="Extends samples >= 7 days to a full 35,040-step year and unlocks 15-year financials.",
                )
            else:
                sel_ext_method = "none"
                st.caption(":material/event_available: Profile already spans a full year (>= 350 days); year extension is not required.")

        # E3 Monthly-Bill Energy Calibration editor
        if not diag.is_full_year and diag.extension_eligible and sel_ext_method == "monthly_bill_energy":
            st.markdown("**Monthly Utility Bill Energy Targets (kWh)**")
            if st.session_state.get("comb_e3_defaults_fp") != (raw_fp, sel_gap_method, treat_zeros):
                base_defaults = compute_tiled_monthly_kwh_defaults(
                    raw_series,
                    LoadRepairConfig(gap_method=sel_gap_method, treat_zero_drops_as_gaps=treat_zeros),
                )
                if last_cfg is not None and last_cfg.monthly_bill_kwh:
                    for m_i, v_i in last_cfg.monthly_bill_kwh.items():
                        base_defaults[int(m_i)] = float(v_i)
                st.session_state["comb_e3_defaults_df"] = pd.DataFrame(
                    {
                        "MonthIdx": list(range(1, 13)),
                        "Month": _MONTH_LABELS_SHORT,
                        "Bill Energy (kWh)": [round(base_defaults[m], 1) for m in range(1, 13)],
                    }
                )
                st.session_state["comb_e3_defaults_fp"] = (raw_fp, sel_gap_method, treat_zeros)

            edited_bill_df = st.data_editor(
                st.session_state["comb_e3_defaults_df"],
                hide_index=True,
                use_container_width=True,
                column_config={
                    "MonthIdx": None,
                    "Month": st.column_config.TextColumn("Month", disabled=True),
                    "Bill Energy (kWh)": st.column_config.NumberColumn("Bill Energy (kWh)", min_value=0.0, step=100.0, format="%.1f"),
                },
                key="comb_repair_e3_bill_editor",
            )
            monthly_bill_kwh = {
                int(row["MonthIdx"]): float(row["Bill Energy (kWh)"] or 0.0)
                for _, row in edited_bill_df.iterrows()
            }

        preview_cfg = LoadRepairConfig(
            gap_method=sel_gap_method,
            treat_zero_drops_as_gaps=treat_zeros,
            extension_method=sel_ext_method,
            monthly_bill_kwh=monthly_bill_kwh,
        )
        preview_res = apply_load_repair_and_extension(raw_series, preview_cfg, diagnosis=diag)

        for pw in preview_res.warnings:
            st.warning(pw, icon=":material/info:")

        # Live Preview KPIs (runs strictly inside @st.fragment)
        pk1, pk2, pk3 = st.columns(3)
        with pk1:
            render_kpi_card(
                title="Energy Change (Preview)",
                value=f"{preview_res.energy_delta_kwh:+,.0f} kWh",
                subtext=f"{preview_res.energy_delta_pct:+.1f}% vs. raw profile",
                status="default",
            )
        with pk2:
            render_kpi_card(
                title="Peak Change (Preview)",
                value=f"{preview_res.peak_delta_kw:+,.1f} kW",
                subtext=f"Preview peak: {preview_res.repaired_series.peak_demand_kw:,.1f} kW",
                status="default",
            )
        with pk3:
            render_kpi_card(
                title="Filled / Extended Share",
                value=f"{preview_res.synthetic_share_pct:.1f}%",
                subtext=format_load_quality_summary_text(preview_res.summary),
                status="ok" if preview_res.synthetic_share_pct == 0.0 else "default",
            )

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
