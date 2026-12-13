"""
Top-header scenario persistence controller (`Save / Load Scenario` popover)
(`ui_sandbox/Combined_sandbox/ui/layout/persistence_header.py`).
"""

import streamlit as st

try:
    from ui_sandbox.Currentsituation_sandbox.engine.config_and_models import LoadSeries2025
except ImportError:
    from current_model.ui_sandbox.Currentsituation_sandbox.engine.config_and_models import LoadSeries2025

from ...charts.overlay_geometry import DEFAULT_POWERFLOW_COLORS
from ...domain.models import (
    CombinedFinancialConfig,
    CombinedSystemConfig,
    InteractionRulesConfig,
)
from ...scenarios.bundle_reader import load_scenario_bundle_bytes
from ...scenarios.bundle_writer import build_scenario_bundle_bytes
from ...scenarios.library_io import (
    SCENARIO_FILE_EXT,
    delete_bundle_from_library,
    list_library_scenarios,
    load_bundle_from_library,
    sanitize_scenario_filename,
    save_bundle_to_library,
)
from ...state import _load_fingerprint, _physical_sys_tuple, _rules_tuple
from .persistence_restore import (
    _ensure_sim_res_for_bundle,
    apply_restored_scenario_bundle_to_session,
)


def render_scenario_persistence_header(
    load_series: LoadSeries2025,
    load_label: str,
) -> None:
    """
    Renders the Clean-Screen top header row with the title on the left and a
    `Save / Load Scenario` popover on the right supporting instant `.dracscen`
    upload/download and 1-click local/server Scenario Library access.
    """
    active_name = st.session_state.get("comb_active_scenario_name")

    hdr_left, hdr_right = st.columns([3.2, 1.3], vertical_alignment="center")
    with hdr_left:
        st.markdown("### :material/hub: Combined System")
        cap_parts = ["Grid + Solar + Battery + Generator"]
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
