"""
Battery Recommended Size fragment (Block 1 of Subtab 3) and generator-inclusion sync callbacks.
"""

from typing import Any, List, Optional
import numpy as np
import streamlit as st

try:
    from ui_sandbox.Currentsituation_sandbox.engine.config_and_models import LoadSeries2025
except ImportError:
    from current_model.ui_sandbox.Currentsituation_sandbox.engine.config_and_models import LoadSeries2025

from ....domain import RULE1_OPTIONS, RULE2_OPTIONS, RULE3_OPTIONS
from ....domain.models import CombinedSystemConfig, DualBatterySizingResult, InteractionRulesConfig
from ....state import _apply_bess_quick_size
from .coverage_tradeoff import (
    get_cached_bess_coverage_curve,
    render_bess_coverage_tradeoff_expander,
)


def _sync_bess_include_gen_from_b1() -> None:
    """Syncs the shared Without/With Generator switch when toggled inside Block 1."""
    use_gen = st.session_state.get("comb_bess_include_gen_radio_b1") == "With Generator Backup"
    st.session_state["comb_bess_include_gen"] = use_gen
    st.session_state["comb_bess_include_gen_toggle_b3"] = use_gen
    st.session_state["_comb_bess_needs_full_rerun"] = True
    pair = st.session_state.get("comb_cached_dual_bess_pair")
    if isinstance(pair, tuple) and len(pair) == 2:
        st.session_state["comb_cached_dual_bess"] = pair[1] if use_gen else pair[0]


def _sync_bess_include_gen_from_b3() -> None:
    """Syncs the shared Without/With Generator switch when toggled inside Block 3."""
    use_gen = bool(st.session_state.get("comb_bess_include_gen_toggle_b3", False))
    st.session_state["comb_bess_include_gen"] = use_gen
    st.session_state["comb_bess_include_gen_radio_b1"] = (
        "With Generator Backup" if use_gen else "Without Generator (Default)"
    )
    pair = st.session_state.get("comb_cached_dual_bess_pair")
    if isinstance(pair, tuple) and len(pair) == 2:
        st.session_state["comb_cached_dual_bess"] = pair[1] if use_gen else pair[0]


@st.fragment
def _render_battery_reference_fragment(
    dual_bess: DualBatterySizingResult,
    is_active: bool,
    load_series: Optional[LoadSeries2025] = None,
    bess_sizing_fp: Any = None,
) -> None:
    """Renders the interactive Battery Size Recommendation box inside an isolated fragment."""
    st.markdown("##### :material/battery_charging_full: 1. Recommended Battery Size")
    st.caption(
        "Smallest battery needed so your site stays below the Grid Limit all year."
    )

    include_gen = bool(st.session_state.get("comb_bess_include_gen", False))
    mode_options = [
        "Battery Alone (No Solar or Generator)",
        (
            "With Your Active Solar + Generator & Rules"
            if include_gen
            else "With Your Active Solar & Rules (Without Generator)"
        ),
    ]
    cur_mode = st.session_state.get("comb_bess_ref_mode", "With Your Active")
    sel_idx = 0 if (str(cur_mode).startswith("Mode A") or str(cur_mode).startswith("Battery Alone")) else 1

    r_col1, r_col2 = st.columns([1.3, 1.0])
    with r_col1:
        selected_mode = st.radio(
            "Calculate For",
            options=mode_options,
            index=sel_idx,
            horizontal=True,
            disabled=not is_active,
            key="comb_bess_ref_mode_radio",
        )
    with r_col2:
        gen_switch_options = ["Without Generator (Default)", "With Generator Backup"]
        if "comb_bess_include_gen_radio_b1" not in st.session_state:
            st.session_state["comb_bess_include_gen_radio_b1"] = (
                "With Generator Backup" if include_gen else "Without Generator (Default)"
            )
        st.radio(
            "Include Generator in Calculation?",
            options=gen_switch_options,
            horizontal=True,
            key="comb_bess_include_gen_radio_b1",
            on_change=_sync_bess_include_gen_from_b1,
            help=(
                "Without Generator (Default): Calculates the battery size needed without relying on a Generator. "
                "With Generator Backup: Subtracts active Generator capacity from the battery requirement."
            ),
        )
    if st.session_state.pop("_comb_bess_needs_full_rerun", False):
        st.rerun()

    st.session_state["comb_bess_ref_mode"] = selected_mode
    is_sa = selected_mode.startswith("Battery Alone")

    req_gross = dual_bess.standalone_100_kwh if is_sa else dual_bess.coupled_100_kwh
    req_usable = dual_bess.standalone_usable_kwh if is_sa else dual_bess.coupled_usable_kwh
    req_power = dual_bess.standalone_100_kw if is_sa else dual_bess.coupled_100_kw
    req_duration = dual_bess.standalone_cluster_duration_hrs if is_sa else dual_bess.coupled_cluster_duration_hrs

    cur_sys_ref: Optional[CombinedSystemConfig] = st.session_state.get("comb_system_cfg")
    cur_rules_ref: Optional[InteractionRulesConfig] = st.session_state.get("comb_rules_cfg")
    if cur_sys_ref is not None and cur_rules_ref is not None and not is_sa:
        r1_lbl = RULE1_OPTIONS.get(cur_rules_ref.rule1_peak_priority, cur_rules_ref.rule1_peak_priority)
        r2_lbl = RULE2_OPTIONS.get(cur_rules_ref.rule2_battery_strategy, cur_rules_ref.rule2_battery_strategy)
        r3_lbl = RULE3_OPTIONS.get(cur_rules_ref.rule3_charging_sources, cur_rules_ref.rule3_charging_sources)
        r2_detail = (
            f" (Reserve {cur_rules_ref.peak_reserve_soc_pct:.0f}%)"
            if cur_rules_ref.rule2_battery_strategy == "self_consumption_reserve"
            else ""
        )
        active_partners: List[str] = []
        if cur_sys_ref.enable_solar:
            active_partners.append("Solar")
        if include_gen and cur_sys_ref.enable_generator and cur_sys_ref.generator_rated_kw > 0:
            active_partners.append(f"Generator ({cur_sys_ref.generator_rated_kw:,.0f} kW)")
        partners_str = " + ".join(active_partners) if active_partners else "Grid Only"
        gen_mode_note = (
            " | Generator Backup Included"
            if (include_gen and cur_sys_ref.enable_generator and cur_sys_ref.generator_rated_kw > 0)
            else (" | Without Generator" if cur_sys_ref.enable_generator else "")
        )
        st.info(
            f"**Active Sizing Assumptions ({partners_str}{gen_mode_note}):** "
            f"**Rule 1:** {r1_lbl} | **Rule 2:** {r2_lbl}{r2_detail} | **Rule 3:** {r3_lbl}",
            icon=":material/rule:",
        )

    # Clear Summary Table (Matching Solar At-a-Glance Standard)
    min_soc_disp = float(cur_sys_ref.min_soc_pct) if cur_sys_ref is not None else 10.0
    max_soc_disp = float(cur_sys_ref.max_soc_pct) if cur_sys_ref is not None else 95.0
    bess_rows_html = "".join(
        f'<tr style="border-bottom:1px solid #1e293b;">'
        f'<td style="padding:8px 12px; color:#cbd5e1; font-weight:600;">{item}</td>'
        f'<td style="padding:8px 12px; color:#f8fafc; font-weight:700; text-align:right;">{val}</td>'
        f'<td style="padding:8px 12px; color:#94a3b8; font-size:0.86rem;">{note}</td>'
        f'</tr>'
        for item, val, note in [
            (
                "Total Battery Size Needed",
                f"{req_gross:,.1f} kWh",
                f"Full nameplate size including charge limits ({min_soc_disp:.0f}%–{max_soc_disp:.0f}% usable window)",
            ),
            (
                "Usable Energy Needed",
                f"{req_usable:,.1f} kWh",
                "Actual energy discharged across the longest period above your Grid Limit",
            ),
            (
                "Inverter Power Needed",
                f"{req_power:,.1f} kW",
                "Discharge power needed to cut the highest single peak down to the Grid Limit",
            ),
            (
                "Longest Peak Period",
                f"{req_duration:.1f} hrs",
                "Longest continuous period above the Grid Limit before the battery can recharge",
            ),
        ]
    )
    bess_table_html = (
        '<div style="border-radius:8px; border:1px solid #334155; overflow:hidden; margin-bottom:10px;">'
        '<table style="width:100%; border-collapse:collapse; font-family:-apple-system, BlinkMacSystemFont, sans-serif;">'
        '<thead><tr style="background-color:#090d16; border-bottom:1px solid #475569; color:#94a3b8; font-size:0.72rem; text-transform:uppercase; letter-spacing:0.04em;">'
        '<th style="padding:8px 12px; text-align:left;">Requirement</th>'
        '<th style="padding:8px 12px; text-align:right;">Recommended Value</th>'
        '<th style="padding:8px 12px; text-align:left;">What This Means</th>'
        '</tr></thead>'
        f'<tbody style="background-color:#0f172a;">{bess_rows_html}</tbody>'
        '</table>'
        '</div>'
    )
    st.markdown(bess_table_html, unsafe_allow_html=True)

    cov_res, cov_fp, can_compute_cov = get_cached_bess_coverage_curve(
        load_series=load_series,
        cur_sys_ref=cur_sys_ref,
        cur_rules_ref=cur_rules_ref,
        bess_sizing_fp=bess_sizing_fp,
        is_sa=is_sa,
        include_gen=include_gen,
        req_power=req_power,
        req_gross=req_gross,
    )

    # Coverage-based Quick-Apply Buttons + Preliminary Excel Verification (all keep 100% Peak Power kW fixed)
    coupled_scope = (
        "With Solar + Generator"
        if include_gen
        else "With Solar (Without Generator)"
    )
    scope_label = "Battery Alone" if is_sa else coupled_scope
    prelim_gross_kwh = float(
        getattr(dual_bess, "standalone_preliminary_kwh" if is_sa else "coupled_preliminary_kwh", 0.0)
    )
    prelim_net_kwh = float(
        getattr(dual_bess, "standalone_single_event_net_kwh" if is_sa else "coupled_single_event_net_kwh", 0.0)
    )
    if prelim_gross_kwh <= 0.0:
        prelim_gross_kwh = float(
            dual_bess.standalone_single_event_kwh if is_sa else dual_bess.coupled_single_event_kwh
        )
        if prelim_net_kwh <= 0.0 and prelim_gross_kwh > 0.0 and cur_sys_ref is not None:
            dod_fb = max(0.05, (float(cur_sys_ref.max_soc_pct) - float(cur_sys_ref.min_soc_pct)) / 100.0)
            eta_fb = (float(np.clip(cur_sys_ref.round_trip_efficiency_pct, 50.0, 100.0)) / 100.0) ** 0.5
            prelim_net_kwh = round(prelim_gross_kwh * dod_fb * eta_fb, 1)

    prelim_help = (
        f"Verification / control scenario (not for final sizing): sizes the battery nameplate to "
        f"{prelim_gross_kwh:,.1f} kWh / {req_power:,.1f} kW so it covers the single largest Grid Excess "
        f"phase ({prelim_net_kwh:,.1f} kWh raw net excess under an ideal 100% battery and {req_power:,.1f} kW "
        f"peak power violation) for 1:1 comparison with Excel calculations."
    )

    if cov_res is not None and cov_res.has_exceedance:
        sweet_cov = float(cov_res.sweet_spot_coverage_pct)
        sweet_pt = cov_res.interpolate(sweet_cov)
        prelim_ref_note = (
            f" (covers **{prelim_net_kwh:,.1f} kWh** raw net max single Grid Excess phase under an ideal 100% battery)"
            if prelim_net_kwh > 0.0
            else ""
        )
        st.caption(
            f"**Quick Apply ({scope_label} | All keep 100% Peak Power {req_power:,.1f} kW):** "
            f"Compare 100% Zero-Overload against the cost-optimal Sweet Spot "
            f"(**{sweet_cov:.0f}% overload covered**, **-{sweet_pt.capacity_saved_pct:.0f}% battery size**) "
            f"or the **Preliminary** Excel verification size (**{prelim_gross_kwh:,.1f} kWh** nameplate{prelim_ref_note}) "
            f"— or fine-tune any target below."
        )
        q_col1, q_col2, q_col3 = st.columns(3)
        with q_col1:
            if st.button(
                f"Apply 100% Zero-Overload ({req_gross:,.0f} kWh / {req_power:,.1f} kW)",
                icon=":material/bolt:",
                type="primary",
                use_container_width=True,
                disabled=not is_active,
                key="comb_bess_btn_apply_100",
            ):
                st.session_state["comb_bess_cov_tradeoff_slider"] = 100.0
                _apply_bess_quick_size(req_gross, req_power)
                st.rerun()
        with q_col2:
            if st.button(
                f"Apply Sweet Spot — {sweet_cov:.0f}% Covered ({sweet_pt.gross_kwh:,.0f} kWh / {req_power:,.1f} kW)",
                icon=":material/auto_awesome:",
                use_container_width=True,
                disabled=not is_active,
                key="comb_bess_btn_apply_sweet_spot",
            ):
                st.session_state["comb_bess_cov_tradeoff_slider"] = float(sweet_cov)
                _apply_bess_quick_size(sweet_pt.gross_kwh, req_power)
                st.rerun()
        with q_col3:
            if st.button(
                f"Apply Preliminary ({prelim_gross_kwh:,.1f} kWh / {req_power:,.1f} kW)",
                icon=":material/science:",
                use_container_width=True,
                disabled=(not is_active or prelim_gross_kwh <= 0.05),
                key="comb_bess_btn_apply_preliminary",
                help=prelim_help,
            ):
                _apply_bess_quick_size(prelim_gross_kwh, req_power)
                st.rerun()
    else:
        st.caption(
            f"**Quick Apply ({scope_label} | Keeps 100% Peak Power {req_power:,.1f} kW):** "
            "Apply the **100% Zero-Overload** or **Preliminary** verification size immediately, "
            "or load the coverage tradeoff curve below for partial peak-shaving Sweet Spot sizing."
        )
        q_col1, q_col2 = st.columns(2)
        with q_col1:
            if st.button(
                f"Apply 100% Zero-Overload ({req_gross:,.0f} kWh / {req_power:,.1f} kW)",
                icon=":material/bolt:",
                type="primary",
                use_container_width=True,
                disabled=(not is_active or req_gross <= 0.05),
                key="comb_bess_btn_apply_100",
            ):
                _apply_bess_quick_size(req_gross, req_power)
                st.rerun()
        with q_col2:
            if st.button(
                f"Apply Preliminary ({prelim_gross_kwh:,.1f} kWh / {req_power:,.1f} kW)",
                icon=":material/science:",
                use_container_width=True,
                disabled=(not is_active or prelim_gross_kwh <= 0.05),
                key="comb_bess_btn_apply_preliminary",
                help=prelim_help,
            ):
                _apply_bess_quick_size(prelim_gross_kwh, req_power)
                st.rerun()

    if can_compute_cov and load_series is not None and cur_sys_ref is not None and cur_rules_ref is not None:
        render_bess_coverage_tradeoff_expander(
            cov_res=cov_res,
            cov_fp=cov_fp,
            load_series=load_series,
            cur_sys_ref=cur_sys_ref,
            cur_rules_ref=cur_rules_ref,
            is_active=is_active,
            is_sa=is_sa,
            include_gen=include_gen,
            req_power=req_power,
            req_gross=req_gross,
        )
