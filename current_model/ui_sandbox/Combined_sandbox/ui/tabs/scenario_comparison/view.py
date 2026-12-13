"""
Subtab 7: Scenario Comparison orchestrator
(`ui_sandbox/Combined_sandbox/ui/tabs/scenario_comparison/view.py`).

Completely encapsulated inside `@st.fragment` and `st.form` so snapshot capture,
renaming, clearing, and chart perspective switching never re-trigger the 35,040-step
live dispatch simulation kernel.
"""

import copy
from typing import Dict, List, Optional
import streamlit as st

try:
    from ui_sandbox.Currentsituation_sandbox.engine.config_and_models import LoadSeries2025
except ImportError:
    from current_model.ui_sandbox.Currentsituation_sandbox.engine.config_and_models import LoadSeries2025

from ....domain.formatting import fmt_num
from ....domain.models import (
    CombinedFinancialConfig,
    CombinedScenarioSnapshot,
    CombinedSimulationResult,
    CombinedSystemConfig,
    InteractionRulesConfig,
)
from ....scenarios import (
    build_baseline_tariff_fingerprint,
    capture_scenario_snapshot,
    format_currency_value,
    generate_quick_ab_preset_snapshots,
    recalculate_snapshot_on_active_load,
)
from ....state import _load_fingerprint, _physical_sys_tuple
from .chart_gallery import _render_ab_chart_gallery_fragment
from .ledger import _render_comparison_ledger
from .scorecards import (
    _apply_snapshot_to_live_editor,
    _hardware_badge,
    _render_executive_winner_and_kpis,
)


@st.fragment
def render_subtab7_scenario_comparison(
    sim_res: CombinedSimulationResult,
    load_series: LoadSeries2025,
) -> None:
    """
    Renders Sub-Tab 7: Scenario Comparison (Scenario A vs. Scenario B vs. Current Situation).
      - Zone 1: Quick-Generate A/B Preset Pair, Consistency Guard, and Slot A / Slot B cards
      - Zone 2: Executive Winner Banner & 4 Delta KPI cards
      - Zone 3: Isolated Plotly Comparison Chart Gallery
      - Zone 4: Detailed Technical & 4-Pillar/15Y Financial Comparison Matrix
    """
    cur_sys: CombinedSystemConfig = st.session_state["comb_system_cfg"]
    cur_rules: InteractionRulesConfig = st.session_state["comb_rules_cfg"]
    cur_fin: CombinedFinancialConfig = st.session_state["comb_fin_cfg"]

    saved_scenarios: Dict[str, CombinedScenarioSnapshot] = st.session_state.setdefault(
        "comb_saved_scenarios", {}
    )

    pending_names = st.session_state.pop("comb_pending_slot_name_sync", None)
    if isinstance(pending_names, dict):
        for wk, wv in pending_names.items():
            st.session_state[wk] = wv

    cur_load_fp = _load_fingerprint(load_series)
    cur_tariff_fp = build_baseline_tariff_fingerprint(cur_fin)
    cur_phys_fp = _physical_sys_tuple(cur_sys)

    # Zone 1: Quick-Generate Bar + Consistency Guard + Slot A & Slot B Cards
    with st.container(border=True):
        hdr_c1, hdr_c2 = st.columns([2.2, 1.4])
        with hdr_c1:
            st.markdown("##### :material/compare_arrows: Scenario A vs. Scenario B Workbench")
            st.caption(
                "Save snapshots of your configured systems to compare Scenario A vs. Scenario B "
                "side by side across headline cards, familiar charts, and expandable summary tables."
            )
        with hdr_c2:
            st.write("")
            quick_gen_clicked = st.button(
                "Quick-Generate A/B Preset Pair",
                icon=":material/auto_awesome_motion:",
                use_container_width=True,
                key="comb_btn_quick_generate_ab",
                help=(
                    "Automatically computes Scenario A (100% Battery - Zero Overload) and "
                    "Scenario B (Compact 2h Battery + Generator) on your active load profile & solar settings."
                ),
            )

        if quick_gen_clicked:
            if float(load_series.total_energy_kwh) <= 0.0:
                st.warning(
                    ":material/info: Load or select a consumption profile in **1. Consumption** "
                    "before generating an A/B preset pair."
                )
            else:
                qa_snap, qb_snap = generate_quick_ab_preset_snapshots(
                    load_series=load_series,
                    base_sys_cfg=cur_sys,
                    base_rules_cfg=cur_rules,
                    fin_cfg=cur_fin,
                )
                saved_scenarios["A"] = qa_snap
                saved_scenarios["B"] = qb_snap
                st.session_state["comb_pending_slot_name_sync"] = {
                    "comb_sc_name_input_A": qa_snap.name,
                    "comb_sc_name_input_B": qb_snap.name,
                }
                st.session_state.pop("comb_cached_excel_bytes", None)
                st.rerun(scope="fragment")

        # Consistency Guard: detect Load Profile or Baseline Tariff / Currency changes since snapshot capture
        stale_reasons: List[str] = []
        for s_id in ("A", "B"):
            s_obj = saved_scenarios.get(s_id)
            if s_obj is None:
                continue
            if tuple(s_obj.load_fingerprint) != tuple(cur_load_fp):
                stale_reasons.append(f"Slot {s_id} load profile differs")
            elif tuple(s_obj.baseline_tariff_fingerprint) != tuple(cur_tariff_fp):
                stale_reasons.append(f"Slot {s_id} baseline tariff/currency differs")

        if stale_reasons:
            g_col1, g_col2 = st.columns([2.4, 1.2])
            with g_col1:
                st.warning(
                    f":material/warning: **Baseline Changed ({', '.join(stale_reasons)}):** "
                    "Your active consumption profile, currency, or electricity tariff has changed since "
                    "these snapshots were saved. Recalculate to keep comparisons aligned."
                )
            with g_col2:
                st.write("")
                if st.button(
                    "Recalculate Snapshots on Active Baseline",
                    icon=":material/sync:",
                    type="primary",
                    use_container_width=True,
                    key="comb_btn_recalc_snapshots",
                ):
                    for s_id in list(saved_scenarios.keys()):
                        saved_scenarios[s_id] = recalculate_snapshot_on_active_load(
                            snapshot=saved_scenarios[s_id],
                            load_series=load_series,
                            active_fin_cfg=cur_fin,
                        )
                    st.session_state.pop("comb_cached_excel_bytes", None)
                    st.rerun(scope="app")

        col_a, col_b = st.columns(2, gap="medium")
        for col_slot, slot_id, default_name in [
            (col_a, "A", "Scenario A: 100% Battery"),
            (col_b, "B", "Scenario B: 2h Battery + Generator"),
        ]:
            snap: Optional[CombinedScenarioSnapshot] = saved_scenarios.get(slot_id)
            with col_slot:
                with st.container(border=True):
                    if snap is not None:
                        st.markdown(f"###### :material/bookmark_added: Slot {slot_id}: {snap.name}")
                        st.caption(f"Captured {snap.created_at} | `{_hardware_badge(snap)}`")
                        if getattr(snap.system_config, "enable_financials", False):
                            s_curr = str(snap.financial_config.currency_code or "EUR")
                            fk_s = snap.financial_kpis
                            pb_s = f"{fmt_num(fk_s.payback_years, 1)} yrs" if fk_s.payback_years is not None else "N/A"
                            st.markdown(
                                f"**Net CAPEX:** {format_currency_value(fk_s.total_capex_eur, s_curr)} | "
                                f"**Y1 Savings:** {format_currency_value(fk_s.annual_savings_eur, s_curr, signed=True)}/yr | "
                                f"**Payback Period:** {pb_s} | "
                                f"**15Y TCO:** {format_currency_value(fk_s.tco_15y_combined_eur, s_curr)}"
                            )
                        else:
                            kp_s = snap.kpis
                            onsite_s = max(0.0, 100.0 - float(snap.utilization_diagnostics.grid_direct_pct))
                            st.markdown(
                                f"**Grid Peak:** {fmt_num(kp_s.new_grid_peak_kw, 1)} kW | "
                                f"**Overload:** {fmt_num(kp_s.remaining_overload_hours, 1)} hrs | "
                                f"**On-Site Share:** {fmt_num(onsite_s, 1)}% | "
                                f"**Financials:** Off"
                            )
                    else:
                        st.markdown(f"###### :material/bookmark_border: Slot {slot_id} (Empty)")
                        st.caption(
                            "Configure your system in Sub-Tabs 1–6 and capture it here for side-by-side comparison."
                        )

                    input_key = f"comb_sc_name_input_{slot_id}"
                    seed_name = snap.name if snap is not None else default_name
                    with st.form(f"comb_save_slot_{slot_id}_form"):
                        name_input = st.text_input(
                            f"Scenario {slot_id} Label",
                            value=st.session_state.get(input_key, seed_name),
                            key=input_key,
                            placeholder=default_name,
                        )
                        save_clicked = st.form_submit_button(
                            f"Save Current System as Scenario {slot_id}",
                            icon=":material/photo_camera:",
                            type="primary",
                            use_container_width=True,
                        )

                    if save_clicked:
                        captured = capture_scenario_snapshot(
                            sim_res=sim_res,
                            fin_cfg=cur_fin,
                            slot_id=slot_id,
                            custom_name=(name_input or default_name).strip(),
                            load_fp=cur_load_fp,
                            physical_fp=cur_phys_fp,
                        )
                        saved_scenarios[slot_id] = captured
                        st.session_state.pop("comb_cached_excel_bytes", None)
                        st.rerun(scope="fragment")

                    if snap is not None:
                        act1, act2 = st.columns([1.6, 1.0])
                        with act1:
                            if st.button(
                                "Load into Live Editor",
                                icon=":material/upload:",
                                use_container_width=True,
                                key=f"comb_btn_load_slot_{slot_id}",
                                help="Restores all technical, rules, and tariff/hardware settings into Sub-Tabs 1–6.",
                            ):
                                _apply_snapshot_to_live_editor(copy.deepcopy(snap))
                                st.rerun(scope="app")
                        with act2:
                            if st.button(
                                "Clear Slot",
                                icon=":material/delete:",
                                use_container_width=True,
                                key=f"comb_btn_clear_slot_{slot_id}",
                            ):
                                saved_scenarios.pop(slot_id, None)
                                st.session_state.pop("comb_cached_excel_bytes", None)
                                st.rerun(scope="fragment")

    snap_a = saved_scenarios.get("A")
    snap_b = saved_scenarios.get("B")

    if snap_a is None and snap_b is None:
        st.info(
            ":material/compare_arrows: **No scenarios saved yet.** "
            "Use **Save Current System as Scenario A / B** above or click **Quick-Generate A/B Preset Pair** "
            "to generate an instant head-to-head comparison against the Current Situation."
        )
        return

    # Zone 2: Executive Winner Banner & 4 Delta KPIs
    _render_executive_winner_and_kpis(snap_a, snap_b)

    # Zone 3: Isolated Comparison Chart Gallery (with 15-min Load Profile Comparison)
    _render_ab_chart_gallery_fragment(snap_a, snap_b, load_series=load_series)

    # Zone 4: BWL Incremental Investment & Segmented 5-Domain Comparison Tables
    _render_comparison_ledger(snap_a, snap_b)
