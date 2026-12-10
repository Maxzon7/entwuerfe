"""
Subtab 3: Battery Storage (BESS) view (Dual-Sizing reference fragment, modular sizing form & bottleneck check).
"""

from typing import Any, List, Optional
import numpy as np
import streamlit as st

from .state_and_helpers import (
    ENGINE_VERSION,
    CUSTOM_TECH_KEY,
    RULE1_OPTIONS,
    RULE2_OPTIONS,
    RULE3_OPTIONS,
    LoadSeries2025,
    CombinedSystemConfig,
    InteractionRulesConfig,
    DualBatterySizingResult,
    BatteryCoverageCurveResult,
    get_battery_technology_options,
    get_battery_technology_spec,
    build_battery_technology_comparison_df,
    compute_dual_battery_sizing,
    compute_battery_coverage_curve,
    evaluate_bess_recharge_power_check,
    create_battery_coverage_figure,
    get_or_build_figure,
    refresh_bottleneck_table_configured_status,
    determine_smart_modular_units,
    _load_fingerprint,
    _extract_active_simulation_arrays,
    _rules_tuple,
    _activate_module_callback,
    _apply_bess_quick_size,
)

# ======================================================================================
# LEVEL 2 — SUBTAB 3: Battery (Dual-Sizing & 4-Bottleneck Diagnostic Table)
# ======================================================================================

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


def _set_cov_tradeoff_callback(target_cov: float) -> None:
    """Updates coverage-tradeoff slider state prior to widget instantiation."""
    st.session_state["comb_bess_cov_tradeoff_slider"] = float(target_cov)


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

    # Only reuse an already-cached Coverage-vs-Capacity curve automatically;
    # full 16-point sweeps are triggered lazily via the expander opt-in below.
    cov_res: Optional[BatteryCoverageCurveResult] = None
    cov_fp: Optional[tuple] = None
    can_compute_cov = bool(
        load_series is not None and cur_sys_ref is not None and cur_rules_ref is not None
    )
    if can_compute_cov:
        cov_fp = (
            "0pct_v2",
            bess_sizing_fp,
            bool(is_sa),
            bool(include_gen),
            round(float(req_power), 1),
            round(float(req_gross), 1),
        )
        cached_cov = st.session_state.get("comb_cached_bess_cov_curve")
        cov_valid = (
            st.session_state.get("comb_bess_cov_fp") == cov_fp
            and cached_cov is not None
            and not (
                getattr(cached_cov, "has_exceedance", False)
                and (
                    not getattr(cached_cov, "points", None)
                    or float(cached_cov.points[0].coverage_pct) > 0.1
                )
            )
        )
        if cov_valid:
            cov_res = cached_cov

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

    if can_compute_cov:
        with st.expander(
            "Smart Battery Sizing (Coverage vs. Capacity Tradeoff)",
            expanded=False,
            icon=":material/ssid_chart:",
        ):
            load_cov_curve = st.checkbox(
                "Load Coverage Tradeoff Curve & Sweet Spot",
                value=(cov_res is not None),
                key="comb_bess_load_cov_curve_chk",
            )
            if load_cov_curve and cov_res is None:
                cov_ts, cov_load, cov_gap, _, _ = _extract_active_simulation_arrays(load_series)
                cov_res = compute_battery_coverage_curve(
                    load_kw=cov_load,
                    timestamps=cov_ts,
                    system_cfg=cur_sys_ref,
                    rules_cfg=cur_rules_ref,
                    fixed_power_kw=req_power,
                    full_100_gross_kwh=req_gross,
                    standalone_mode=is_sa,
                    include_generator=include_gen,
                    is_gap=cov_gap,
                )
                st.session_state["comb_cached_bess_cov_curve"] = cov_res
                st.session_state["comb_bess_cov_fp"] = cov_fp

            if cov_res is None:
                st.caption(
                    "Enable the checkbox above to run the 16-point coverage-vs-capacity sweep "
                    "and find the cost-optimal Sweet Spot."
                )
            else:
                st.caption(
                    f"Inverter Power stays fixed at 100% Max Peak (**{req_power:,.1f} kW**) across all coverage levels "
                    "— only battery storage capacity (kWh) varies along the coverage curve."
                )

                if not cov_res.has_exceedance:
                    st.info(
                        "No grid overload detected for the active configuration — no additional peak-shaving battery capacity required."
                    )
                else:
                    if "comb_bess_cov_tradeoff_slider" not in st.session_state:
                        st.session_state["comb_bess_cov_tradeoff_slider"] = float(
                            round(cov_res.sweet_spot_coverage_pct)
                        )

                    p_ctrl, p_verdict = st.columns([1.25, 1.0])
                    with p_ctrl:
                        st.markdown("**Quick Target Coverage:**")
                        qp1, qp2, qp3, qp4, qp5 = st.columns([1, 1, 1, 1, 1.35])
                        qp1.button(
                            "80%",
                            use_container_width=True,
                            key="comb_bess_cov_q80",
                            on_click=_set_cov_tradeoff_callback,
                            args=(80.0,),
                        )
                        qp2.button(
                            "85%",
                            use_container_width=True,
                            key="comb_bess_cov_q85",
                            on_click=_set_cov_tradeoff_callback,
                            args=(85.0,),
                        )
                        qp3.button(
                            "90%",
                            use_container_width=True,
                            key="comb_bess_cov_q90",
                            on_click=_set_cov_tradeoff_callback,
                            args=(90.0,),
                        )
                        qp4.button(
                            "95%",
                            use_container_width=True,
                            key="comb_bess_cov_q95",
                            on_click=_set_cov_tradeoff_callback,
                            args=(95.0,),
                        )
                        qp5.button(
                            f"Sweet Spot ({cov_res.sweet_spot_coverage_pct:.0f}%)",
                            icon=":material/auto_awesome:",
                            use_container_width=True,
                            key="comb_bess_cov_qsweet",
                            on_click=_set_cov_tradeoff_callback,
                            args=(float(cov_res.sweet_spot_coverage_pct),),
                        )
                        selected_cov = st.slider(
                            "Target Overload Energy Coverage (%)",
                            min_value=0.0,
                            max_value=100.0,
                            step=1.0,
                            key="comb_bess_cov_tradeoff_slider",
                        )

                    sel_pt = cov_res.interpolate(selected_cov)

                    with p_verdict:
                        st.markdown("**Smart Sizing Verdict:**")
                        vk1, vk2, vk3 = st.columns(3)
                        with vk1:
                            st.metric(
                                "Battery Size",
                                f"{sel_pt.gross_kwh:,.0f} kWh",
                                delta=f"{sel_pt.power_kw:,.1f} kW peak",
                                delta_color="off",
                            )
                        with vk2:
                            st.metric(
                                "Capacity Saved",
                                f"-{sel_pt.capacity_saved_pct:.1f}%",
                                delta="vs. 100% size",
                                delta_color="normal",
                            )
                        with vk3:
                            st.metric(
                                "Remaining Overload",
                                f"{sel_pt.residual_overload_kwh:,.0f} kWh",
                                delta=f"{sel_pt.residual_overload_hours:,.1f} hrs/yr left",
                                delta_color="inverse",
                            )
                        if st.button(
                            f"Apply {selected_cov:.0f}% Coverage Size ({sel_pt.gross_kwh:,.0f} kWh / {sel_pt.power_kw:,.1f} kW)",
                            icon=":material/check:",
                            type="primary",
                            use_container_width=True,
                            disabled=not is_active,
                            key="comb_bess_btn_apply_cov_tradeoff",
                        ):
                            _apply_bess_quick_size(sel_pt.gross_kwh, sel_pt.power_kw)
                            st.rerun()

                    if sel_pt.c_rate > 1.0:
                        st.caption(
                            f":material/info: Note: At {selected_cov:.0f}% coverage with fixed 100% peak power "
                            f"({sel_pt.power_kw:,.1f} kW), the resulting C-rate is **{sel_pt.c_rate:.2f} C**. "
                            "Verify battery cell continuous C-rate suitability or select higher coverage."
                        )

                    fig_cache = st.session_state.setdefault("comb_figure_cache", {})
                    cur_cov_fp = st.session_state.get("comb_bess_cov_fp")
                    fig_cov = get_or_build_figure(
                        fig_cache,
                        "subtab3_bess_coverage",
                        (cur_cov_fp, round(float(selected_cov), 1)),
                        lambda: create_battery_coverage_figure(cov_res, selected_coverage_pct=selected_cov),
                    )
                    st.plotly_chart(fig_cov, use_container_width=True, key="comb_bess_cov_tradeoff_chart")

                    st.dataframe(cov_res.summary_table_df, use_container_width=True, hide_index=True)


def render_subtab3_battery(load_series: LoadSeries2025) -> None:
    """
    Renders Subtab 3: Battery
      - 1-Click Activate button if inactive
      - Block 1: Minimum Required Battery Sizing (100% Zero-Overload Reference) with 4 metrics & quick apply
      - Block 2: 3-Column Battery Hardware & Operating Limits Form with single Battery Power (kW)
      - Block 3: Simultaneous Bottleneck Audit & Physical Constraints (status banner + 4 diagnostic cards)
    """
    cur_sys: CombinedSystemConfig = st.session_state["comb_system_cfg"]
    cur_rules: InteractionRulesConfig = st.session_state["comb_rules_cfg"]
    is_active = bool(cur_sys.enable_battery)

    if not is_active:
        with st.container(border=True):
            b_col1, b_col2 = st.columns([2.5, 1.2])
            with b_col1:
                st.markdown(
                    "**Battery is currently paused for maximum simulation speed.** Click **Activate Battery** "
                    "to compute 100% Zero-Overload sizing, Smart Coverage tradeoffs, and System Limit checks."
                )
            with b_col2:
                st.button(
                    "Activate Battery",
                    icon=":material/power_settings_new:",
                    type="primary",
                    use_container_width=True,
                    key="comb_btn_activate_battery",
                    on_click=_activate_module_callback,
                    args=("comb_enable_battery_toggle",),
                )
        return

    # Fingerprint-cached Dual Battery Sizing (runs 35,040-step loop only when upstream parameters change)
    bess_sizing_fp = (
        ENGINE_VERSION,
        _load_fingerprint(load_series),
        bool(cur_sys.enable_grid),
        round(float(cur_sys.grid_limit_kw), 2),
        bool(cur_sys.enable_solar),
        round(float(cur_sys.latitude), 4),
        round(float(cur_sys.longitude), 4),
        cur_sys.solar_sizing_method,
        round(float(cur_sys.solar_kwp), 2),
        int(getattr(cur_sys, "solar_panel_count", 333)),
        round(float(cur_sys.panel_wp), 1),
        str(getattr(cur_sys, "solar_technology", "TOPCon")),
        round(float(getattr(cur_sys, "solar_temp_coeff_pct_c", -0.29)), 3),
        round(float(cur_sys.target_consumption_share_pct), 2),
        round(float(cur_sys.inverter_ac_limit_kw), 2),
        bool(getattr(cur_sys, "disable_solar_inverter_limit", False)),
        round(float(cur_sys.inverter_efficiency_pct), 2),
        str(getattr(cur_sys, "solar_weather_mode", "single_year")),
        int(getattr(cur_sys, "solar_weather_year", 2025)),
        bool(cur_sys.enable_generator),
        round(float(cur_sys.generator_rated_kw), 2),
        round(float(cur_sys.generator_min_load_pct), 2),
        round(float(cur_sys.min_soc_pct), 2),
        round(float(cur_sys.max_soc_pct), 2),
        round(float(cur_sys.round_trip_efficiency_pct), 2),
        _rules_tuple(cur_rules),
    )
    act_ts, act_load, act_gap, rec_days_b, is_full_yr_b = _extract_active_simulation_arrays(load_series)
    if (
        st.session_state.get("comb_bess_sizing_fp") != bess_sizing_fp
        or "comb_cached_dual_bess_pair" not in st.session_state
    ):
        dual_no_gen = compute_dual_battery_sizing(
            load_kw=act_load, system_cfg=cur_sys, rules_cfg=cur_rules,
            is_gap=act_gap, include_generator_in_coupled=False, timestamps=act_ts,
        )
        if cur_sys.enable_generator and cur_sys.generator_rated_kw > 0.0:
            dual_with_gen = compute_dual_battery_sizing(
                load_kw=act_load, system_cfg=cur_sys, rules_cfg=cur_rules,
                is_gap=act_gap, include_generator_in_coupled=True, timestamps=act_ts,
            )
        else:
            dual_with_gen = dual_no_gen
        st.session_state["comb_cached_dual_bess_pair"] = (dual_no_gen, dual_with_gen)
        st.session_state["comb_bess_sizing_fp"] = bess_sizing_fp

    include_gen = bool(st.session_state.get("comb_bess_include_gen", False))
    dual_no_gen, dual_with_gen = st.session_state["comb_cached_dual_bess_pair"]
    dual_bess = dual_with_gen if include_gen else dual_no_gen
    st.session_state["comb_cached_dual_bess"] = dual_bess

    # Block 1: Minimum Required Battery Sizing Reference Box
    with st.container(border=True):
        _render_battery_reference_fragment(
            dual_bess=dual_bess,
            is_active=is_active,
            load_series=load_series,
            bess_sizing_fp=bess_sizing_fp,
        )

    # Block 2: Battery Hardware & Operating Limits Form
    pending_bess_sync = st.session_state.pop("comb_pending_bess_widget_sync", None)
    if isinstance(pending_bess_sync, dict):
        for sk, sv in pending_bess_sync.items():
            st.session_state[sk] = sv

    with st.container(border=True):
        st.markdown("##### :material/tune: 2. Battery Size & Settings")
        bat_tech_options = get_battery_technology_options()
        cur_bat_tech = str(getattr(cur_sys, "battery_technology", "LFP (Lithium Iron Phosphate)") or "LFP (Lithium Iron Phosphate)")
        cur_bat_tech_idx = bat_tech_options.index(cur_bat_tech) if cur_bat_tech in bat_tech_options else 0
        cur_bat_spec = get_battery_technology_spec(cur_bat_tech)

        with st.form("comb_battery_form"):
            bt_c1, bt_c2 = st.columns([1.15, 1.85])
            with bt_c1:
                bat_tech_val = st.selectbox(
                    "Battery Type",
                    options=bat_tech_options,
                    index=cur_bat_tech_idx,
                    disabled=not is_active,
                    key="comb_battery_tech_select",
                    help="Select a generic battery chemistry preset (auto-updates RTE % and SoC limits) or choose Custom.",
                )
            with bt_c2:
                st.write("")
                lock_05c = st.checkbox(
                    "Lock to Standard 0.5 C (2-Hour Storage: Capacity kWh = 2 × Battery Power kW)",
                    value=st.session_state.get("comb_bess_lock_05c", False),
                    disabled=not is_active,
                    key="comb_bess_lock_05c_box",
                    help="When checked, applying this form automatically sets Battery Power (kW) to half of total kWh. Turned off automatically when you click a Quick-Size button.",
                )
            st.caption(f"Selected chemistry profile: **{cur_bat_spec.display_name}** — {cur_bat_spec.description}")
            col_b1, col_b2, col_b3 = st.columns(3)
            with col_b1:
                st.markdown("**Modular Storage Units:**")
                def_cap = float(cur_sys.battery_capacity_kwh)
                def_units, def_unit_kwh = determine_smart_modular_units(def_cap) if def_cap > 0 else (2, 50.0)

                raw_units = int(st.session_state.get("comb_bess_unit_count", def_units))
                max_units = max(100000, raw_units * 2)
                safe_units = min(max_units, max(1, raw_units))
                unit_count = st.number_input(
                    "Modular Unit Count", min_value=1, max_value=max_units,
                    value=safe_units, step=1, disabled=not is_active, key="comb_bess_unit_count_num",
                )
                raw_unit_kwh = float(st.session_state.get("comb_bess_unit_kwh", def_unit_kwh))
                max_unit_kwh = max(50000.0, raw_unit_kwh * 2)
                safe_unit_kwh = min(max_unit_kwh, max(1.0, raw_unit_kwh))
                cap_per_unit = st.number_input(
                    "Capacity per Unit (kWh)", min_value=1.0, max_value=max_unit_kwh,
                    value=safe_unit_kwh, step=10.0, disabled=not is_active, key="comb_bess_unit_kwh_num",
                )
                total_kwh_disp = float(unit_count * cap_per_unit)
                st.caption(f"Configured Gross Nameplate: **{total_kwh_disp:,.1f} kWh**")

            with col_b2:
                st.markdown("**Inverter Power & Efficiency:**")
                def_kw = round(total_kwh_disp / 2.0, 1) if lock_05c else float(cur_sys.battery_power_kw)
                max_bat_kw = max(100000.0, float(def_kw) * 2)
                safe_bat_kw = min(max_bat_kw, max(1.0, float(def_kw)))
                bat_kw = st.number_input(
                    "Battery Power (kW)",
                    min_value=1.0,
                    max_value=max_bat_kw,
                    value=safe_bat_kw,
                    step=10.0,
                    disabled=not is_active,
                    key="comb_battery_power_kw_num",
                    help="Unified bidirectional power rating for charging and discharging.",
                )
                if st.session_state.get("comb_bess_lock_05c", False):
                    st.caption("Locked to **0.5 C**: Power updates to half of total kWh when you apply. Uncheck above to set power freely.")
                rte_val = st.slider(
                    "Round-Trip Efficiency (RTE %)",
                    min_value=70,
                    max_value=98,
                    value=int(round(cur_sys.round_trip_efficiency_pct)),
                    step=1,
                    disabled=not is_active,
                    key="comb_battery_rte_slider",
                )

            with col_b3:
                st.markdown("**State of Charge Boundaries:**")
                min_soc_val = st.slider(
                    "SoC Minimum Buffer (%)",
                    min_value=0,
                    max_value=40,
                    value=int(round(cur_sys.min_soc_pct)),
                    step=1,
                    disabled=not is_active,
                    key="comb_battery_min_soc_slider",
                )
                max_soc_val = st.slider(
                    "SoC Maximum Limit (%)",
                    min_value=60,
                    max_value=100,
                    value=int(round(cur_sys.max_soc_pct)),
                    step=1,
                    disabled=not is_active,
                    key="comb_battery_max_soc_slider",
                )
                usable_window = max(0, max_soc_val - min_soc_val)
                st.caption(f"Usable DoD Window: **{usable_window}%**")

            st.write("")
            bess_submitted = st.form_submit_button(
                "Update Battery Settings & Run Simulation",
                icon=":material/refresh:",
                type="primary",
                use_container_width=True,
                disabled=not is_active,
            )

        if bess_submitted:
            st.session_state["comb_bess_lock_05c"] = bool(lock_05c)
            st.session_state["comb_bess_unit_count"] = int(unit_count)
            st.session_state["comb_bess_unit_kwh"] = float(cap_per_unit)
            st.session_state["comb_bess_user_configured"] = True
            new_kwh = float(unit_count * cap_per_unit)
            new_kw = round(new_kwh / 2.0, 1) if lock_05c else float(bat_kw)

            # Resolve Battery Type preset vs. manual Custom override
            chosen_bat_tech = str(bat_tech_val or cur_bat_tech)
            sliders_unchanged = (
                abs(cur_sys.min_soc_pct - float(min_soc_val)) < 1e-4
                and abs(cur_sys.max_soc_pct - float(max_soc_val)) < 1e-4
                and abs(cur_sys.round_trip_efficiency_pct - float(rte_val)) < 1e-4
            )
            preset_applied = False
            if chosen_bat_tech != cur_bat_tech and chosen_bat_tech != CUSTOM_TECH_KEY and sliders_unchanged:
                b_spec = get_battery_technology_spec(chosen_bat_tech)
                final_bat_tech = chosen_bat_tech
                final_rte = float(b_spec.round_trip_efficiency_pct)
                final_min_soc = float(b_spec.min_soc_pct)
                final_max_soc = float(b_spec.max_soc_pct)
                final_deg = float(b_spec.annual_deg_pct)
                preset_applied = True
            elif chosen_bat_tech != CUSTOM_TECH_KEY:
                b_spec = get_battery_technology_spec(chosen_bat_tech)
                if (
                    abs(float(rte_val) - float(b_spec.round_trip_efficiency_pct)) > 0.5
                    or abs(float(min_soc_val) - float(b_spec.min_soc_pct)) > 0.5
                    or abs(float(max_soc_val) - float(b_spec.max_soc_pct)) > 0.5
                ):
                    final_bat_tech = CUSTOM_TECH_KEY
                    final_deg = float(getattr(cur_sys, "battery_annual_deg_pct", 1.5))
                else:
                    final_bat_tech = chosen_bat_tech
                    final_deg = float(b_spec.annual_deg_pct)
                final_rte = float(rte_val)
                final_min_soc = float(min_soc_val)
                final_max_soc = float(max_soc_val)
            else:
                final_bat_tech = CUSTOM_TECH_KEY
                final_rte = float(rte_val)
                final_min_soc = float(min_soc_val)
                final_max_soc = float(max_soc_val)
                final_deg = float(getattr(cur_sys, "battery_annual_deg_pct", 1.5))

            so_c_changed = (
                abs(cur_sys.min_soc_pct - final_min_soc) > 1e-4
                or abs(cur_sys.max_soc_pct - final_max_soc) > 1e-4
                or abs(cur_sys.round_trip_efficiency_pct - final_rte) > 1e-4
            )
            cur_sys.battery_technology = final_bat_tech
            cur_sys.battery_annual_deg_pct = final_deg
            cur_sys.battery_capacity_kwh = new_kwh
            cur_sys.battery_power_kw = new_kw
            cur_sys.min_soc_pct = final_min_soc
            cur_sys.max_soc_pct = final_max_soc
            cur_sys.round_trip_efficiency_pct = final_rte
            if so_c_changed:
                dual_no_gen = compute_dual_battery_sizing(
                    load_kw=act_load, system_cfg=cur_sys, rules_cfg=cur_rules,
                    is_gap=act_gap, include_generator_in_coupled=False, timestamps=act_ts,
                )
                if cur_sys.enable_generator and cur_sys.generator_rated_kw > 0.0:
                    dual_with_gen = compute_dual_battery_sizing(
                        load_kw=act_load, system_cfg=cur_sys, rules_cfg=cur_rules,
                        is_gap=act_gap, include_generator_in_coupled=True, timestamps=act_ts,
                    )
                else:
                    dual_with_gen = dual_no_gen
                st.session_state["comb_cached_dual_bess_pair"] = (dual_no_gen, dual_with_gen)
                dual_bess = dual_with_gen if include_gen else dual_no_gen
                st.session_state["comb_cached_dual_bess"] = dual_bess
            st.session_state.pop("comb_cached_excel_bytes", None)
            sync_payload = {}
            if preset_applied:
                sync_payload.update({
                    "comb_battery_rte_slider": int(round(final_rte)),
                    "comb_battery_min_soc_slider": int(round(final_min_soc)),
                    "comb_battery_max_soc_slider": int(round(final_max_soc)),
                })
            if final_bat_tech != chosen_bat_tech:
                sync_payload["comb_battery_tech_select"] = final_bat_tech
            if lock_05c and abs(float(bat_kw) - float(new_kw)) > 0.05:
                sync_payload["comb_battery_power_kw_num"] = float(new_kw)
            if sync_payload:
                st.session_state["comb_pending_bess_widget_sync"] = sync_payload
                st.rerun()

        with st.expander("How Battery Technology & Operating Limits Work", expanded=False, icon=":material/help_outline:"):
            eff_dod_pct = max(0.0, float(cur_sys.max_soc_pct) - float(cur_sys.min_soc_pct))
            eff_usable_kwh = float(cur_sys.battery_capacity_kwh) * (eff_dod_pct / 100.0)
            st.markdown(
                f"""
**1. How the Active Battery Type Shapes the Simulation (`{cur_sys.battery_technology}`)**  
- **Usable Energy Window (`SoC Min` to `SoC Max`):** Only the usable window (`{cur_sys.min_soc_pct:.0f}%–{cur_sys.max_soc_pct:.0f}%` = **{eff_dod_pct:.0f}% DoD**, or **{eff_usable_kwh:,.1f} kWh** usable out of `{cur_sys.battery_capacity_kwh:,.1f} kWh` nameplate) participates in peak shaving and solar shifting.  
- **Symmetric Charge & Discharge Losses (`RTE`):** Round-trip efficiency (`{cur_sys.round_trip_efficiency_pct:.0f}%`) is split equally across charging and discharging (`η_chg = η_dis = sqrt(RTE)`). Lower RTE requires slightly more gross nameplate capacity to cover the same AC peak.  
- **Power & C-Rate:** Inverter discharge/charge power (`{cur_sys.battery_power_kw:,.1f} kW`) caps every 15-minute interval; selecting **Custom** lets you model any chemistry or operating envelope freely.
                """.strip()
            )
            st.dataframe(build_battery_technology_comparison_df(), use_container_width=True, hide_index=True)

    # Block 3: Simultaneous Bottleneck Audit & Physical Constraints
    with st.container(border=True):
        cfg_kw = float(cur_sys.battery_power_kw) if is_active else 0.0
        cfg_kwh = float(cur_sys.battery_capacity_kwh) if is_active else 0.0
        req_kw = dual_bess.coupled_100_kw
        req_kwh = dual_bess.coupled_100_kwh

        pass_power = cfg_kw >= (req_kw - 0.1)
        pass_capacity = cfg_kwh >= (req_kwh - 0.5)
        pass_recharge = dual_bess.controlling_driver_coupled != "Available Recharge Headroom"

        # Live utilization insights when prior simulation matches current physical sizing
        sim_cached = st.session_state.get("comb_sandbox_result")
        live_min_soc_pct: Optional[float] = None
        live_cycles: Optional[float] = None
        if (
            sim_cached is not None
            and is_active
            and getattr(sim_cached, "bess_soc_pct", None) is not None
            and abs(float(sim_cached.system_config.battery_capacity_kwh) - cfg_kwh) < 1.0
            and abs(float(sim_cached.system_config.battery_power_kw) - cfg_kw) < 0.5
        ):
            gaps = getattr(sim_cached, "is_gap", None)
            soc_arr = np.asarray(sim_cached.bess_soc_pct, dtype=float)
            valid_soc = soc_arr[~np.asarray(gaps, dtype=bool)] if gaps is not None and len(gaps) == len(soc_arr) else soc_arr
            if valid_soc.size > 0:
                live_min_soc_pct = float(np.min(valid_soc))
            live_cycles = float(sim_cached.kpis.battery_equivalent_cycles)

        if is_active and req_kw > 0.05:
            if (
                cur_sys.enable_solar
                and sim_cached is not None
                and len(getattr(sim_cached, "load_kw", [])) == len(act_load)
            ):
                p_for_rech = np.maximum(0.0, act_load - np.asarray(sim_cached.solar_direct_kw, dtype=float))
                extra_rech = np.asarray(sim_cached.solar_surplus_kw, dtype=float)
            else:
                p_for_rech = act_load
                extra_rech = None
            allow_grid_rech_b3 = (
                cur_rules.rule3_charging_sources in ("solar_and_grid", "all_sources")
                or not cur_sys.enable_solar
            )
            pass_rech_inv, req_rech_p = evaluate_bess_recharge_power_check(
                net_load_kw=p_for_rech, grid_limit_kw=float(cur_sys.grid_limit_kw) if cur_sys.enable_grid else 0.0,
                configured_kwh=cfg_kwh, configured_charge_kw=cfg_kw, required_ideal_gross_kwh=req_kwh,
                min_soc_pct=float(cur_sys.min_soc_pct), max_soc_pct=float(cur_sys.max_soc_pct),
                round_trip_efficiency_pct=float(cur_sys.round_trip_efficiency_pct),
                extra_recharge_kw=extra_rech, allow_grid_recharge=allow_grid_rech_b3, is_gap=act_gap,
            )
        else:
            pass_rech_inv = True
            req_rech_p = 0.0

        pass_all = pass_power and pass_capacity and pass_rech_inv and pass_recharge and is_active

        hdr_c1, hdr_c2 = st.columns([2.4, 1.4])
        with hdr_c1:
            st.markdown("##### :material/fact_check: 3. System Limit Check")
            st.caption("Checks whether inverter discharge power, storage capacity, and recharge power cover every peak.")
        with hdr_c2:
            st.write("")
            if "comb_bess_include_gen_toggle_b3" not in st.session_state:
                st.session_state["comb_bess_include_gen_toggle_b3"] = include_gen
            st.toggle(
                "Include Generator Backup in Limit Check",
                key="comb_bess_include_gen_toggle_b3",
                on_change=_sync_bess_include_gen_from_b3,
                help=(
                    "Default OFF: Checks whether the Battery (+ Solar) covers all peaks without Generator backup. "
                    "Turn ON to include the active Generator when checking residual battery limits."
                ),
            )

        if pass_all:
            limit_ok_msg = (
                "Your Battery + active Generator cover every peak above the Grid Limit."
                if (include_gen and cur_sys.enable_generator and cur_sys.generator_rated_kw > 0)
                else "Your battery covers every peak above the Grid Limit."
            )
            st.success(
                f":material/check_circle: **Grid Limit Met (Zero Overload)**  \n{limit_ok_msg}"
            )
            if live_min_soc_pct is not None and live_min_soc_pct > max(50.0, float(cur_sys.min_soc_pct) + 35.0):
                st.info(
                    f":material/compress: **Battery Oversized (Min SoC {live_min_soc_pct:.1f}% | "
                    f"{live_cycles or 0.0:.1f} cyc/yr)**  \n"
                    f"Over {live_min_soc_pct - float(cur_sys.min_soc_pct):.0f}% of usable capacity stayed untouched all year "
                    "(usually sized around a rare multi-day winter cluster). Visit **5. System Mix & Rules** "
                    "to pair a compact 2h/4h Battery with Generator backup.",
                )
        elif not is_active:
            st.info("Battery is inactive. Activate to check limits.")
        else:
            diag_reasons: List[str] = []
            if not pass_power:
                diag_reasons.append(
                    f"**Inverter Power Bottleneck (`kW`):** Configured **{cfg_kw:,.1f} kW** is below required "
                    f"**{req_kw:,.1f} kW**. Discharge power clips during steep peaks even while battery energy (SoC%) remains."
                )
            if not pass_capacity:
                diag_reasons.append(
                    f"**Energy Capacity Bottleneck (`kWh`):** Configured **{cfg_kwh:,.1f} kWh** is below required "
                    f"**{req_kwh:,.1f} kWh**. Storage depletes down to SoC Min ({cur_sys.min_soc_pct:.0f}%) during sustained peak clusters."
                )
            if not pass_rech_inv:
                diag_reasons.append(
                    f"**Recharge Power Bottleneck (`kW`):** Configured **{cfg_kw:,.1f} kW** charge power is below required "
                    f"**{req_rech_p:,.1f} kW** needed to refill the battery between consecutive peak clusters."
                )
            if not pass_recharge:
                diag_reasons.append(
                    "**Recharge Headroom Deficit:** Available below-limit periods cannot refill all consecutive peaks cleanly without Solar or Generator support."
                )
            reason_body = "  \n".join(diag_reasons) if diag_reasons else "Check the 3 items below."
            if not include_gen and cur_sys.enable_generator and cur_sys.generator_rated_kw > 0:
                st.warning(
                    f":material/warning: **Battery Alone Insufficient for All Peaks (Without Generator)**  \n{reason_body}"
                )
                st.info(
                    f":material/electric_bolt: **Generator Backup Active in Combined Simulation ({cur_sys.generator_rated_kw:,.0f} kW):** "
                    "Your active Generator covers the remaining multi-day peaks once the Battery reaches SoC Min. "
                    "Turn ON **Include Generator Backup in Limit Check** above to check combined Battery + Generator compliance."
                )
            else:
                st.warning(
                    f":material/warning: **Remaining Overload Expected**  \n{reason_body}"
                )

        # 3 Diagnostic Check Cards (Inverter Discharge, Storage Capacity, Recharge Power)
        chk_col1, chk_col2, chk_col3 = st.columns(3)
        with chk_col1:
            icon_p = ":material/check_circle:" if pass_power else ":material/error:"
            delta_kw = cfg_kw - req_kw
            delta_kw_str = f"+{delta_kw:,.1f} kW" if delta_kw >= 0 else f"{delta_kw:,.1f} kW"
            st.markdown(f"**{icon_p} Inverter Discharge Power**")
            st.metric(
                label="Configured vs. Required", value=f"{cfg_kw:,.1f} kW",
                delta=f"Req: {req_kw:,.1f} kW ({delta_kw_str})",
                delta_color="normal" if pass_power else "inverse",
                help="Continuous inverter discharge power required to shave the highest peak overload down to the grid limit.",
            )
        with chk_col2:
            icon_c = ":material/check_circle:" if pass_capacity else ":material/error:"
            delta_kwh = cfg_kwh - req_kwh
            delta_kwh_str = f"+{delta_kwh:,.1f} kWh" if delta_kwh >= 0 else f"{delta_kwh:,.1f} kWh"
            st.markdown(f"**{icon_c} Storage Capacity (Multi-Peak Clusters)**")
            st.metric(
                label="Configured vs. Required", value=f"{cfg_kwh:,.1f} kWh",
                delta=f"Req: {req_kwh:,.1f} kWh ({delta_kwh_str})",
                delta_color="normal" if pass_capacity else "inverse",
                help="Minimum nameplate storage capacity required across consecutive peak days without sufficient recharge time.",
            )
            if live_min_soc_pct is not None:
                st.caption(
                    f"Observed Min SoC: **{live_min_soc_pct:.1f}%** "
                    f"(Limit: {cur_sys.min_soc_pct:.0f}%–{cur_sys.max_soc_pct:.0f}%)"
                )
        with chk_col3:
            icon_r = ":material/check_circle:" if pass_rech_inv else ":material/error:"
            delta_rech = cfg_kw - req_rech_p
            delta_rech_str = f"+{delta_rech:,.1f} kW" if delta_rech >= 0 else f"{delta_rech:,.1f} kW"
            st.markdown(f"**{icon_r} Recharge Inverter Power**")
            st.metric(
                label="Configured vs. Required", value=f"{cfg_kw:,.1f} kW",
                delta=f"Req: {req_rech_p:,.1f} kW ({delta_rech_str})",
                delta_color="normal" if pass_rech_inv else "inverse",
                help="Inverter recharge power capability to replenish the battery buffer during off-peak periods.",
            )

        with st.expander(":material/table_chart: Sizing Comparison Table", expanded=False):
            bottleneck_df = refresh_bottleneck_table_configured_status(
                dual_bess=dual_bess, configured_kwh=cur_sys.battery_capacity_kwh,
                configured_kw=cur_sys.battery_power_kw, enable_battery=is_active,
            )
            st.dataframe(bottleneck_df, use_container_width=True, hide_index=True)
