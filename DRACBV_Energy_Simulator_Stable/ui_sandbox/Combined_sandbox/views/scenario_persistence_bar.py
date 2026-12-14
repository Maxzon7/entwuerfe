"""
Top-Header Scenario Persistence Controller (`views/scenario_persistence_bar.py`).

Provides a clean-screen `st.popover` in the top-right header for:
  - Downloading & re-uploading self-contained `.dracscen` scenario bundles
    (with pre-cached simulation arrays, sizing caches, and Plotly figures)
  - 1-Click Quick-Load & Save to the local/server `saved_scenarios/` library
"""

from typing import Any, Dict, Optional
import pandas as pd
import streamlit as st

from .state_and_helpers import (
    ENGINE_VERSION,
    DEFAULT_POWERFLOW_COLORS,
    SCENARIO_FILE_EXT,
    LoadSeries2025,
    CombinedSystemConfig,
    InteractionRulesConfig,
    CombinedFinancialConfig,
    build_scenario_bundle_bytes,
    load_scenario_bundle_bytes,
    sanitize_scenario_filename,
    list_library_scenarios,
    save_bundle_to_library,
    load_bundle_from_library,
    delete_bundle_from_library,
    simulate_combined_system_dispatch,
    build_unified_phase_overview,
    compute_load_profile_kpis,
    detect_load_profile_gaps,
    _load_fingerprint,
    _physical_sys_tuple,
    _rules_tuple,
    make_figure_cache_key,
)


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


APP_DISPLAY_NAME = "DRAC Energy Simulator"
APP_RELEASE_VERSION = "1.0"
WHATS_NEW_RELEASES = [
    (
        "1.0",
        "Initial DRAC Energy Simulator Release",
        [
            "Coupled 15-minute simulation for Grid, Solar PV, Battery Storage (BESS), and Peaking Generator.",
            "Consumption data quality diagnostics, gap repair, and 365-day profile extension.",
            "4-Pillar electricity billing (DSO, Supplier, Metering, Levies) and 5-30 year lifecycle TCO.",
            "Instant .dracscen scenario persistence, side-by-side Scenario Comparison, Excel (.xlsx) export, and DRACBV A4 PDF feasibility reports.",
        ],
    ),
]


def render_scenario_persistence_header(
    load_series: LoadSeries2025,
    load_label: str,
) -> None:
    """
    Renders the Clean-Screen top header row with the title, Version 1.0, and a
    `Save / Load Scenario` popover on the right, followed by a collapsible
    `What's New` release-notes expander.
    """
    active_name = st.session_state.get("comb_active_scenario_name")

    hdr_left, hdr_right = st.columns([3.2, 1.3], vertical_alignment="center")
    with hdr_left:
        st.markdown(f"### :material/bolt: {APP_DISPLAY_NAME}")
        cap_parts = [
            f"**Version {APP_RELEASE_VERSION}**",
            "Grid + Solar + Battery + Generator",
        ]
        if active_name:
            cap_parts.append(f":material/bookmark_added: **Active Scenario:** {active_name}")
        st.caption(" | ".join(cap_parts))

    toast_msg = st.session_state.pop("comb_persistence_flash_msg", None)
    if toast_msg:
        st.toast(toast_msg, icon=":material/check_circle:")

    with hdr_right:
        with st.popover(":material/folder_open: Save / Load Scenario", use_container_width=True):
            # 1. LOAD SCENARIO SECTION
            st.markdown("##### :material/upload_file: Load Scenario (Instant Ready)")
            st.caption(
                "Load a `.dracscen` bundle to restore all inputs, cached simulations, "
                "sizing tables, and interactive charts immediately."
            )
            uploaded_bundle = st.file_uploader(
                "Upload `.dracscen` File",
                type=["dracscen", "zip"],
                key="comb_scen_bundle_uploader",
            )
            if st.button(
                "Load Uploaded Scenario",
                icon=":material/play_arrow:",
                type="primary",
                use_container_width=True,
                disabled=(uploaded_bundle is None),
                key="comb_btn_load_uploaded_bundle",
            ):
                try:
                    bundle = load_scenario_bundle_bytes(uploaded_bundle.getvalue())
                    apply_restored_scenario_bundle_to_session(bundle)
                    st.session_state["comb_persistence_flash_msg"] = (
                        f"Loaded scenario '{bundle['scenario_name']}' with all cached charts."
                    )
                    st.rerun()
                except Exception as exc:
                    st.error(f"Could not load scenario bundle: {exc}")

            lib_items = list_library_scenarios()
            if lib_items:
                st.markdown("**Quick-Load from Scenario Library**")
                lib_labels = [
                    f"{it['name']} ({it['created_at'] or 'Saved'} — {it['size_kb']:.0f} KB)"
                    for it in lib_items
                ]
                sel_lib_label = st.selectbox(
                    "Saved Scenarios",
                    options=lib_labels,
                    index=0,
                    key="comb_scen_lib_select",
                    label_visibility="collapsed",
                )
                sel_item = lib_items[lib_labels.index(sel_lib_label)]
                lb1, lb2 = st.columns([2.2, 1.0])
                with lb1:
                    if st.button(
                        "Load Selected",
                        icon=":material/bolt:",
                        use_container_width=True,
                        key="comb_btn_load_lib_scen",
                    ):
                        try:
                            raw_b = load_bundle_from_library(sel_item["filename"])
                            bundle = load_scenario_bundle_bytes(raw_b)
                            apply_restored_scenario_bundle_to_session(bundle)
                            st.session_state["comb_persistence_flash_msg"] = (
                                f"Loaded scenario '{bundle['scenario_name']}' from library."
                            )
                            st.rerun()
                        except Exception as exc:
                            st.error(f"Could not load library scenario: {exc}")
                with lb2:
                    if st.button(
                        "Delete",
                        icon=":material/delete:",
                        use_container_width=True,
                        key="comb_btn_del_lib_scen",
                    ):
                        delete_bundle_from_library(sel_item["filename"])
                        st.rerun()
            else:
                st.caption("No scenarios saved in the library yet.")

            st.divider()

            # 2. SAVE CURRENT SCENARIO SECTION
            st.markdown("##### :material/save: Save Current Scenario")
            default_save_name = str(
                active_name
                or st.session_state.get("active_csv_filename")
                or "Combined System Scenario"
            )
            scen_name_input = st.text_input(
                "Scenario Name",
                value=default_save_name,
                key="comb_scen_save_name_input",
            )

            cur_sys: CombinedSystemConfig = st.session_state["comb_system_cfg"]
            cur_rules: InteractionRulesConfig = st.session_state["comb_rules_cfg"]
            cur_fin: CombinedFinancialConfig = st.session_state["comb_fin_cfg"]
            saved_scenarios = st.session_state.get("comb_saved_scenarios") or {}
            pf_colors = st.session_state.get("comb_powerflow_colors") or DEFAULT_POWERFLOW_COLORS

            bundle_sig = (
                _load_fingerprint(load_series),
                _physical_sys_tuple(cur_sys),
                _rules_tuple(cur_rules),
                bool(cur_sys.enable_financials),
                round(float(cur_fin.supplier_energy_price_eur_kwh), 4),
                round(float(cur_fin.dso_peak_demand_fee_eur_kw_month), 4),
                str(cur_fin.currency_code),
                tuple(sorted((k, getattr(v, "name", ""), getattr(v, "created_at", "")) for k, v in saved_scenarios.items() if v is not None)),
                tuple(sorted(pf_colors.items())),
                scen_name_input.strip(),
            )
            if st.session_state.get("comb_prepared_bundle_sig") != bundle_sig:
                st.session_state.pop("comb_prepared_bundle_bytes", None)
                st.session_state["comb_prepared_bundle_sig"] = bundle_sig

            if st.button(
                "Prepare & Cache Scenario (.dracscen)",
                icon=":material/bolt:",
                type="primary",
                use_container_width=True,
                key="comb_btn_prepare_bundle",
            ):
                with st.spinner("Caching simulation results and diagrams..."):
                    sim_res = _ensure_sim_res_for_bundle(load_series, cur_sys, cur_rules)
                    st.session_state["comb_prepared_bundle_bytes"] = build_scenario_bundle_bytes(
                        scenario_name=scen_name_input,
                        load_series=load_series,
                        load_label=load_label,
                        system_cfg=cur_sys,
                        rules_cfg=cur_rules,
                        financial_cfg=cur_fin,
                        sim_res=sim_res,
                        dual_bess_pair=st.session_state.get("comb_cached_dual_bess_pair"),
                        bess_cov_curve=st.session_state.get("comb_cached_bess_cov_curve"),
                        dual_gen=st.session_state.get("comb_cached_dual_gen"),
                        saved_scenarios=saved_scenarios,
                        figure_cache=st.session_state.get("comb_figure_cache"),
                        tab1_active_source=str(st.session_state.get("tab1_active_source", "csv")),
                        active_csv_df=st.session_state.get("active_csv_df"),
                        active_csv_filename=st.session_state.get("active_csv_filename"),
                        synthetic_consumers=st.session_state.get("comb_tab1_cons_synthetic_consumers"),
                        synthetic_holidays_df=st.session_state.get("comb_tab1_cons_synthetic_holidays_df"),
                        powerflow_colors=pf_colors,
                        bess_include_gen=bool(st.session_state.get("comb_bess_include_gen", False)),
                        bess_ref_mode=str(st.session_state.get("comb_bess_ref_mode", "With Your Active Solar & Rules (Without Generator)")),
                        gen_ref_mode=str(st.session_state.get("comb_gen_ref_mode", "Mode B – Coupled (With active Solar / Battery & Rules)")),
                        bess_lock_05c=bool(st.session_state.get("comb_bess_lock_05c", False)),
                        bess_cov_slider=float(st.session_state.get("comb_bess_cov_tradeoff_slider", 90.0)),
                        fin_chart_gallery_sel=str(st.session_state.get("comb_fin_chart_gallery_sel", "15-Year Cumulative TCO & Break-Even Trajectory")),
                        merge_pauses=bool(st.session_state.get("comb_po_merge_pauses", False)),
                        include_figures=True,
                        include_heavy_timeseries_figures=False,
                    )

            prepared_bytes = st.session_state.get("comb_prepared_bundle_bytes")
            if isinstance(prepared_bytes, (bytes, bytearray)) and len(prepared_bytes) > 0:
                dl_filename = sanitize_scenario_filename(scen_name_input)
                st.caption(
                    f":material/check_circle: Ready: **{len(prepared_bytes) / 1024.0:,.1f} KB** "
                    "(compact bundle with cached simulations & summary charts)."
                )
                sv1, sv2 = st.columns(2)
                with sv1:
                    st.download_button(
                        label=f"Download ({SCENARIO_FILE_EXT})",
                        data=bytes(prepared_bytes),
                        file_name=dl_filename,
                        mime="application/octet-stream",
                        icon=":material/download:",
                        use_container_width=True,
                        type="primary",
                        key="comb_btn_dl_bundle",
                    )
                with sv2:
                    if st.button(
                        "Save to Library",
                        icon=":material/library_add:",
                        use_container_width=True,
                        key="comb_btn_save_lib_scen",
                    ):
                        saved_fname = save_bundle_to_library(bytes(prepared_bytes), scen_name_input)
                        st.session_state["comb_active_scenario_name"] = scen_name_input.strip() or saved_fname
                        st.success(f"Saved `{saved_fname}` to library.")

    with st.expander(f":material/new_releases: What's New (Version {APP_RELEASE_VERSION})", expanded=False):
        for rel_ver, rel_summary, rel_items in WHATS_NEW_RELEASES:
            st.markdown(f"**Version {rel_ver}** — {rel_summary}")
            for item in rel_items:
                st.markdown(f"- {item}")
