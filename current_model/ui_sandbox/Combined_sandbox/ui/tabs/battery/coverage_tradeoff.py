"""
Smart Battery Coverage-vs-Capacity Tradeoff curve helpers and expander UI.
"""

from typing import Any, Optional, Tuple
import streamlit as st

try:
    from ui_sandbox.Currentsituation_sandbox.engine.config_and_models import LoadSeries2025
except ImportError:
    from current_model.ui_sandbox.Currentsituation_sandbox.engine.config_and_models import LoadSeries2025

from ....charts import create_battery_coverage_figure, get_or_build_figure
from ....domain.models import CombinedSystemConfig, InteractionRulesConfig
from ....simulation.battery import BatteryCoverageCurveResult, compute_battery_coverage_curve
from ....state import _apply_bess_quick_size, _extract_active_simulation_arrays


def _set_cov_tradeoff_callback(target_cov: float) -> None:
    """Updates coverage-tradeoff slider state prior to widget instantiation."""
    st.session_state["comb_bess_cov_tradeoff_slider"] = float(target_cov)


def get_cached_bess_coverage_curve(
    load_series: Optional[LoadSeries2025],
    cur_sys_ref: Optional[CombinedSystemConfig],
    cur_rules_ref: Optional[InteractionRulesConfig],
    bess_sizing_fp: Any,
    is_sa: bool,
    include_gen: bool,
    req_power: float,
    req_gross: float,
) -> Tuple[Optional[BatteryCoverageCurveResult], Optional[tuple], bool]:
    """Reuses an already-cached Coverage-vs-Capacity curve if its fingerprint still matches."""
    can_compute_cov = bool(
        load_series is not None and cur_sys_ref is not None and cur_rules_ref is not None
    )
    if not can_compute_cov:
        return None, None, False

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
    return (cached_cov if cov_valid else None), cov_fp, True


def render_bess_coverage_tradeoff_expander(
    cov_res: Optional[BatteryCoverageCurveResult],
    cov_fp: Optional[tuple],
    load_series: LoadSeries2025,
    cur_sys_ref: CombinedSystemConfig,
    cur_rules_ref: InteractionRulesConfig,
    is_active: bool,
    is_sa: bool,
    include_gen: bool,
    req_power: float,
    req_gross: float,
) -> None:
    """Renders the opt-in Smart Battery Sizing (Coverage vs. Capacity Tradeoff) expander."""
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
            return

        st.caption(
            f"Inverter Power stays fixed at 100% Max Peak (**{req_power:,.1f} kW**) across all coverage levels "
            "— only battery storage capacity (kWh) varies along the coverage curve."
        )

        if not cov_res.has_exceedance:
            st.info(
                "No grid overload detected for the active configuration — no additional peak-shaving battery capacity required."
            )
            return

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
