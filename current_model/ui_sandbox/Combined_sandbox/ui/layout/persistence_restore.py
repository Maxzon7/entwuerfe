"""
Session-state bundle restoration and pre-export simulation ensure helpers
(`ui_sandbox/Combined_sandbox/ui/layout/persistence_restore.py`).
"""

from typing import Any, Dict
import pandas as pd
import streamlit as st

try:
    from core.metrics_engine import compute_load_profile_kpis
    from ui.common.session_utils import detect_load_profile_gaps
    from ui_sandbox.Currentsituation_sandbox.engine.config_and_models import LoadSeries2025
except ImportError:
    from current_model.core.metrics_engine import compute_load_profile_kpis
    from current_model.ui.common.session_utils import detect_load_profile_gaps
    from current_model.ui_sandbox.Currentsituation_sandbox.engine.config_and_models import LoadSeries2025

from ...charts.cache_core import make_figure_cache_key
from ...charts.overlay_geometry import DEFAULT_POWERFLOW_COLORS
from ...domain.constants import ENGINE_VERSION
from ...domain.models import (
    CombinedFinancialConfig,
    CombinedSystemConfig,
    InteractionRulesConfig,
)
from ...simulation.dispatch.orchestrator import simulate_combined_system_dispatch
from ...simulation.events.overview import build_unified_phase_overview
from ...state import _load_fingerprint, _physical_sys_tuple, _rules_tuple


def apply_restored_scenario_bundle_to_session(bundle: Dict[str, Any]) -> None:
    """
    Populates all Combined Sandbox session state caches, configs, load data,
    pre-built Plotly figures, and staged widget sync payloads from a loaded
    `.dracscen` bundle so the app renders immediately without re-simulation.
    """
    fps = bundle.get("fingerprints", {})
    ui_state = bundle.get("ui_state", {})
    load_series: LoadSeries2025 = bundle["load_series"]
    sys_cfg: CombinedSystemConfig = bundle["system_config"]
    rules_cfg: InteractionRulesConfig = bundle["rules_config"]
    fin_cfg: CombinedFinancialConfig = bundle["financial_config"]
    sim_res = bundle["sim_res"]

    dispatch_fp = fps.get("dispatch_fp") or (
        _load_fingerprint(load_series),
        _physical_sys_tuple(sys_cfg),
        _rules_tuple(rules_cfg),
    )

    st.session_state["comb_active_scenario_name"] = bundle.get("scenario_name", "Restored Scenario")
    st.session_state["comb_engine_version"] = ENGINE_VERSION
    st.session_state["comb_load_fingerprint"] = fps.get("load_fp") or _load_fingerprint(load_series)

    # Load baseline restoration
    st.session_state.pop("comb_repaired_load_series", None)
    st.session_state.pop("comb_repaired_raw_fp", None)
    st.session_state.pop("comb_last_repair_cfg", None)
    st.session_state["active_load_series_2025"] = load_series
    st.session_state["comb_active_load_series"] = load_series
    st.session_state["comb_active_load_label"] = bundle.get("load_label", "Restored Load Profile")
    src_mode = str(bundle.get("tab1_active_source", "csv") or "csv")
    st.session_state["tab1_active_source"] = src_mode

    # Clear live raw file cache so restored CSV or synthetic view activates cleanly
    st.session_state.pop("comb_tab1_cons_csv_cached_files", None)
    csv_df = bundle.get("active_csv_df")
    csv_fname = bundle.get("active_csv_filename")
    if isinstance(csv_df, pd.DataFrame) and not csv_df.empty:
        eff_fname = str(csv_fname or "Restored_Meter_Data.csv")
        st.session_state["active_csv_df"] = csv_df
        st.session_state["active_csv_filename"] = eff_fname
        total_col = "Total_Demand_kW"
        if total_col in csv_df.columns:
            kpis_csv = compute_load_profile_kpis(csv_df, power_col=total_col)
            gaps_csv = detect_load_profile_gaps(csv_df, max_gap_hours=max(1.0, kpis_csv.hours_per_step * 3))
            min_d = csv_df["timestamp"].min().date() if "timestamp" in csv_df.columns and not csv_df["timestamp"].dropna().empty else None
            max_d = csv_df["timestamp"].max().date() if "timestamp" in csv_df.columns and not csv_df["timestamp"].dropna().empty else None
            st.session_state["comb_tab1_cons_csv_restored_cache"] = {
                "sig": (eff_fname, len(csv_df), tuple(csv_df.columns)),
                "df_clean": csv_df,
                "kpis": kpis_csv,
                "detected_gaps": gaps_csv,
                "min_date": min_d,
                "max_date": max_d,
            }
    else:
        st.session_state.pop("active_csv_df", None)
        st.session_state.pop("comb_tab1_cons_csv_restored_cache", None)
        if csv_fname:
            st.session_state["active_csv_filename"] = str(csv_fname)

    syn_consumers = bundle.get("synthetic_consumers")
    if syn_consumers:
        st.session_state["comb_tab1_cons_synthetic_consumers"] = syn_consumers
        syn_hol = bundle.get("synthetic_holidays_df")
        if isinstance(syn_hol, pd.DataFrame):
            st.session_state["comb_tab1_cons_synthetic_holidays_df"] = syn_hol
        st.session_state.pop("comb_tab1_cons_synthetic_baseline_cache", None)

    # Configs & pre-computed simulation + sizing caches
    st.session_state["comb_system_cfg"] = sys_cfg
    st.session_state["comb_rules_cfg"] = rules_cfg
    st.session_state["comb_fin_cfg"] = fin_cfg
    st.session_state["comb_sandbox_result"] = sim_res
    st.session_state["comb_dispatch_fp"] = dispatch_fp
    st.session_state["comb_latest_bottleneck_df"] = sim_res.bess_bottleneck_df

    bess_include_gen = bool(ui_state.get("bess_include_gen", False))
    bess_ref_mode = str(ui_state.get("bess_ref_mode", "With Your Active Solar & Rules (Without Generator)"))
    gen_ref_mode = str(ui_state.get("gen_ref_mode", "Mode B – Coupled (With active Solar / Battery & Rules)"))
    merge_pauses = bool(ui_state.get("merge_pauses", False))

    st.session_state["comb_bess_include_gen"] = bess_include_gen
    st.session_state["comb_bess_ref_mode"] = bess_ref_mode
    st.session_state["comb_gen_ref_mode"] = gen_ref_mode

    dual_pair = bundle.get("dual_bess_pair")
    if isinstance(dual_pair, tuple) and len(dual_pair) == 2:
        st.session_state["comb_cached_dual_bess_pair"] = dual_pair
        st.session_state["comb_cached_dual_bess"] = dual_pair[1] if bess_include_gen else dual_pair[0]
        st.session_state["comb_bess_sizing_fp"] = fps.get("bess_sizing_fp")
    else:
        st.session_state.pop("comb_cached_dual_bess_pair", None)
        st.session_state.pop("comb_cached_dual_bess", None)
        st.session_state.pop("comb_bess_sizing_fp", None)

    cov_curve = bundle.get("bess_cov_curve")
    if cov_curve is not None and fps.get("bess_cov_fp") is not None:
        st.session_state["comb_cached_bess_cov_curve"] = cov_curve
        st.session_state["comb_bess_cov_fp"] = fps.get("bess_cov_fp")
    else:
        st.session_state.pop("comb_cached_bess_cov_curve", None)
        st.session_state.pop("comb_bess_cov_fp", None)

    dual_gen = bundle.get("dual_gen")
    if dual_gen is not None:
        st.session_state["comb_cached_dual_gen"] = dual_gen
        st.session_state["comb_gen_sizing_fp"] = fps.get("gen_sizing_fp")
    else:
        st.session_state.pop("comb_cached_dual_gen", None)
        st.session_state.pop("comb_gen_sizing_fp", None)

    # Pre-build unified phase overview so Level 3 Phase Explorer opens without delay
    merge_steps = 2 if merge_pauses else 0
    st.session_state["comb_cached_phase_overview"] = (
        (dispatch_fp, merge_steps),
        build_unified_phase_overview(
            sim_res=sim_res,
            merge_bess_gap_steps=merge_steps,
            merge_excess_gap_steps=merge_steps,
        ),
    )
    st.session_state["comb_po_last_fp"] = dispatch_fp

    # Scenario A / B Comparison snapshots & Plotly figure cache
    saved_snaps = bundle.get("saved_scenarios") or {}
    st.session_state["comb_saved_scenarios"] = dict(saved_snaps)
    slot_name_sync: Dict[str, str] = {}
    for sid in ("A", "B"):
        if sid in saved_snaps and saved_snaps[sid] is not None:
            slot_name_sync[f"comb_sc_name_input_{sid}"] = str(saved_snaps[sid].name)
    if slot_name_sync:
        st.session_state["comb_pending_slot_name_sync"] = slot_name_sync

    pf_colors = ui_state.get("powerflow_colors")
    if isinstance(pf_colors, dict) and pf_colors:
        st.session_state["comb_powerflow_colors"] = dict(pf_colors)
    else:
        st.session_state["comb_powerflow_colors"] = dict(DEFAULT_POWERFLOW_COLORS)

    st.session_state["comb_figure_cache"] = dict(bundle.get("figure_cache") or {})

    # Optional pre-cached Sub-Tab 1 restored CSV figure for instant load-profile rendering
    st.session_state.pop("comb_tab1_restored_fig_cache", None)
    if isinstance(csv_df, pd.DataFrame) and not csv_df.empty:
        eff_fname = str(csv_fname or "Restored_Meter_Data.csv")
        csv_sig = (eff_fname, len(csv_df), tuple(csv_df.columns), None)
        csv_fig_key = make_figure_cache_key("subtab1_csv_restored", csv_sig)
        cached_csv_fig = st.session_state["comb_figure_cache"].get(csv_fig_key)
        if cached_csv_fig is not None:
            st.session_state["comb_tab1_restored_fig_cache"] = (csv_sig, cached_csv_fig)

    # Stage widget sync dicts so _init_session_defaults applies them cleanly before widgets render
    ws = bundle.get("widget_sync", {})
    mix_sync = dict(ws.get("comb_pending_mix_widget_sync", {}))
    mix_sync["comb_bess_lock_05c"] = bool(ui_state.get("bess_lock_05c", False))
    mix_sync["comb_bess_lock_05c_box"] = bool(ui_state.get("bess_lock_05c", False))
    mix_sync["comb_bess_include_gen_radio_b1"] = (
        "With Generator Backup" if bess_include_gen else "Without Generator (Default)"
    )
    mix_sync["comb_bess_include_gen_toggle_b3"] = bess_include_gen
    mix_sync["comb_bess_ref_mode_radio"] = bess_ref_mode
    mix_sync["comb_gen_ref_mode_radio"] = gen_ref_mode
    mix_sync["comb_bess_cov_tradeoff_slider"] = float(ui_state.get("bess_cov_slider", 90.0))
    mix_sync["comb_fin_chart_gallery_sel"] = str(
        ui_state.get("fin_chart_gallery_sel", "15-Year Cumulative TCO & Break-Even Trajectory")
    )
    mix_sync["comb_po_merge_pauses"] = merge_pauses
    mix_sync["comb_tab1_cons_mode_radio"] = (
        ":material/upload_file: Upload CSV Data"
        if src_mode == "csv"
        else ":material/bolt: Custom Profile Builder"
    )
    for ck, cv in st.session_state["comb_powerflow_colors"].items():
        mix_sync[f"comb_clr_{ck}"] = cv

    st.session_state["comb_pending_mix_widget_sync"] = mix_sync
    st.session_state["comb_pending_solar_widget_sync"] = dict(ws.get("comb_pending_solar_widget_sync", {}))
    st.session_state["comb_pending_fin_widget_sync"] = dict(ws.get("comb_pending_fin_widget_sync", {}))

    # Clear transient export & focus states
    for transient_key in (
        "comb_cached_excel_bytes",
        "comb_cached_pdf_bytes",
        "comb_prepared_bundle_bytes",
        "comb_prepared_bundle_sig",
        "comb_master_focus_event",
    ):
        st.session_state.pop(transient_key, None)


def _ensure_sim_res_for_bundle(
    load_series: LoadSeries2025,
    cur_sys: CombinedSystemConfig,
    cur_rules: InteractionRulesConfig,
) -> Any:
    """Returns up-to-date `sim_res` for the active configs, running dispatch only if stale."""
    dispatch_fp = (
        _load_fingerprint(load_series),
        _physical_sys_tuple(cur_sys),
        _rules_tuple(cur_rules),
    )
    if (
        st.session_state.get("comb_dispatch_fp") == dispatch_fp
        and "comb_sandbox_result" in st.session_state
    ):
        sim_res = st.session_state["comb_sandbox_result"]
        sim_res.system_config.enable_financials = bool(cur_sys.enable_financials)
        return sim_res

    sim_res = simulate_combined_system_dispatch(
        load_kw=load_series.power_kw,
        timestamps=load_series.timestamps,
        system_cfg=cur_sys,
        rules_cfg=cur_rules,
        is_gap=getattr(load_series, "is_gap", None),
    )
    st.session_state["comb_sandbox_result"] = sim_res
    st.session_state["comb_dispatch_fp"] = dispatch_fp
    return sim_res
