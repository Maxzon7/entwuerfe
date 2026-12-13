"""
Zone 3 Visual Scenario Comparison chart gallery & lazy Power Flow fragment
(`ui_sandbox/Combined_sandbox/ui/tabs/scenario_comparison/chart_gallery.py`).
"""

from typing import Any, Dict, List, Optional, Tuple
import pandas as pd
import streamlit as st

try:
    from ui_sandbox.Currentsituation_sandbox.engine.config_and_models import LoadSeries2025
except ImportError:
    from current_model.ui_sandbox.Currentsituation_sandbox.engine.config_and_models import LoadSeries2025

from ....charts import (
    DEFAULT_POWERFLOW_COLORS,
    build_snapshot_chart_sig,
    create_ab_15y_tco_comparison_figure,
    create_ab_load_profile_overlay_figure,
    create_combined_dispatch_soc_figure,
    create_component_utilization_bars_figure,
    create_financial_tco_trajectory_figure,
    create_financial_waterfall_bridge_figure,
    create_supply_mix_pie_figure,
    get_or_build_figure,
    sync_side_by_side_yaxis,
)
from ....domain.models import CombinedScenarioSnapshot
from ....scenarios import snapshot_to_sim_view


def _build_supply_mix_mini_df(snap: CombinedScenarioSnapshot) -> pd.DataFrame:
    """Builds the 4-row MWh/yr + % + Peak kW summary table matching Sub-Tab 5."""
    d = snap.utilization_diagnostics
    return pd.DataFrame([
        {"Source": "Grid Direct", "Energy (MWh/yr)": round(d.grid_direct_kwh / 1000.0, 1), "Share (%)": round(d.grid_direct_pct, 1), "Peak (kW)": round(d.grid_peak_import_kw, 1)},
        {"Source": "Solar Direct", "Energy (MWh/yr)": round(d.solar_direct_kwh / 1000.0, 1), "Share (%)": round(d.solar_direct_pct, 1), "Peak (kW)": round(d.solar_peak_contribution_kw, 1)},
        {"Source": "Battery Discharge", "Energy (MWh/yr)": round(d.battery_discharge_kwh / 1000.0, 1), "Share (%)": round(d.battery_discharge_pct, 1), "Peak (kW)": round(d.bess_peak_discharged_kw, 1)},
        {"Source": "Generator Output", "Energy (MWh/yr)": round(d.generator_direct_kwh / 1000.0, 1), "Share (%)": round(d.generator_direct_pct, 1), "Peak (kW)": round(d.gen_peak_used_kw, 1)},
    ])


def _render_side_by_side_charts(
    items: List[Tuple[str, CombinedScenarioSnapshot]],
    builder_fn,
    chart_key_prefix: str,
    sync_axes: Optional[Tuple[str, ...]] = None,
) -> None:
    """Renders single-scenario Plotly figures side-by-side with optional Y-axis synchronization."""
    built = [(s_id, snap, builder_fn(snap)) for s_id, snap in items]
    if len(built) == 2 and sync_axes:
        sync_side_by_side_yaxis(built[0][2], built[1][2], axes=sync_axes)
    cols = st.columns(len(built))
    for col, (s_id, snap, fig) in zip(cols, built):
        with col:
            st.markdown(f"**Scenario {s_id}: {snap.name}**")
            st.plotly_chart(
                fig,
                use_container_width=True,
                config={"scrollZoom": False, "displayModeBar": "hover", "responsive": True},
                key=f"{chart_key_prefix}_{s_id}",
            )


def _render_supply_mix_tab(
    active_items: List[Tuple[str, CombinedScenarioSnapshot]],
    chart_cfg: Dict[str, Any],
) -> None:
    """Renders Sub-Tab 5 Supply Mix Donut + mini table and System Usage bars side by side."""
    st.caption("Direct comparison using the Sub-Tab 5 Supply Mix Donut and System Usage bars.")
    fig_cache = st.session_state.setdefault("comb_figure_cache", {})
    mix_cols = st.columns(len(active_items))
    for col, (s_id, snap) in zip(mix_cols, active_items):
        with col:
            st.markdown(f"**Scenario {s_id}: {snap.name}**")
            snap_sig = build_snapshot_chart_sig(snap)
            fig_pie = get_or_build_figure(
                fig_cache,
                f"ab_pie_{s_id}",
                (snap_sig, 320),
                lambda s=snap: create_supply_mix_pie_figure(s.utilization_diagnostics, height=320),
            )
            st.plotly_chart(
                fig_pie,
                use_container_width=True,
                config=chart_cfg,
                key=f"comb_ab_sub5_pie_{s_id}",
            )
            st.dataframe(
                _build_supply_mix_mini_df(snap),
                use_container_width=True,
                hide_index=True,
                column_config={
                    "Energy (MWh/yr)": st.column_config.NumberColumn(format="%.1f MWh"),
                    "Share (%)": st.column_config.NumberColumn(format="%.1f%%"),
                    "Peak (kW)": st.column_config.NumberColumn(format="%.1f kW"),
                },
            )
    st.markdown("###### How Much of Your System You Actually Use")
    _render_side_by_side_charts(
        active_items,
        lambda s: get_or_build_figure(
            fig_cache,
            f"ab_util_{s.slot_id}",
            (build_snapshot_chart_sig(s), 310),
            lambda sn=s: create_component_utilization_bars_figure(sn.utilization_diagnostics, height=310),
        ),
        chart_key_prefix="comb_ab_sub5_util",
    )


def _render_financial_tabs(
    snap_a: Optional[CombinedScenarioSnapshot],
    snap_b: Optional[CombinedScenarioSnapshot],
    fin_items: List[Tuple[str, CombinedScenarioSnapshot]],
    load_series: Optional[LoadSeries2025],
    chart_cfg: Dict[str, Any],
) -> None:
    """Renders Sub-Tab 6.3 Financial charts inside 2 instant client-side inner st.tabs."""
    ft_tco, ft_wf = st.tabs([
        ":material/trending_up: 15-Year TCO & Payback",
        ":material/stacked_bar_chart: Annual Cost Bridge",
    ])
    with ft_tco:
        fig_cache = st.session_state.setdefault("comb_figure_cache", {})
        fig_ab_tco = get_or_build_figure(
            fig_cache,
            "ab_tco_15y",
            (build_snapshot_chart_sig(snap_a), build_snapshot_chart_sig(snap_b), 390),
            lambda: create_ab_15y_tco_comparison_figure(snap_a, snap_b, height=390),
        )
        st.plotly_chart(
            fig_ab_tco,
            use_container_width=True,
            config=chart_cfg,
            key="comb_ab_fin_tco_shared",
        )
        _render_side_by_side_charts(
            fin_items,
            lambda s: create_financial_tco_trajectory_figure(snapshot_to_sim_view(s, load_series)),
            chart_key_prefix="comb_ab_fin_amort",
            sync_axes=("yaxis", "yaxis2"),
        )
    with ft_wf:
        _render_side_by_side_charts(
            fin_items,
            lambda s: create_financial_waterfall_bridge_figure(snapshot_to_sim_view(s, load_series)),
            chart_key_prefix="comb_ab_fin_wf",
            sync_axes=("yaxis",),
        )


@st.fragment
def _render_power_flow_lazy_fragment(
    snap_a: Optional[CombinedScenarioSnapshot],
    snap_b: Optional[CombinedScenarioSnapshot],
    active_items: List[Tuple[str, CombinedScenarioSnapshot]],
    load_series: Optional[LoadSeries2025],
    chart_cfg: Dict[str, Any],
) -> None:
    """Lazy-loaded fragment for heavy 35,040-step WebGL Power Flow comparison charts."""
    st.caption(
        "Enable a chart below to inspect 15-minute data (35,040 steps). "
        "Keeping these off by default keeps tab switching and snapshot saving fast."
    )
    tg1, tg2 = st.columns(2)
    with tg1:
        show_overlay = st.toggle(
            "Show Direct Grid Load & Battery SoC Overlay (35,040 steps)",
            value=False,
            key="comb_ab_show_overlay_pf",
        )
    with tg2:
        show_sbs = st.toggle(
            "Show Full Power Flow & Battery Level Side by Side (35,040 steps)",
            value=False,
            key="comb_ab_show_side_by_side_pf",
        )

    if show_overlay:
        st.plotly_chart(
            create_ab_load_profile_overlay_figure(
                snap_a,
                snap_b,
                baseline_load_kw=getattr(load_series, "power_kw", None),
                timestamps=getattr(load_series, "timestamps", None),
                timeframe="Full Year",
            ),
            use_container_width=True,
            config=chart_cfg,
            key="comb_ab_pf_overlay",
        )

    if show_sbs:
        if any(getattr(s, "dispatch_f32_dict", None) is None for _, s in active_items):
            st.caption("Tip: Re-save older snapshots once to display full Solar, Battery, and Generator traces.")
        clr = dict(st.session_state.get("comb_powerflow_colors") or DEFAULT_POWERFLOW_COLORS)
        _render_side_by_side_charts(
            active_items,
            lambda s: create_combined_dispatch_soc_figure(snapshot_to_sim_view(s, load_series), color_overrides=clr),
            chart_key_prefix="comb_ab_lvl3_pf",
            sync_axes=("yaxis",),
        )


@st.fragment
def _render_ab_chart_gallery_fragment(
    snap_a: Optional[CombinedScenarioSnapshot],
    snap_b: Optional[CombinedScenarioSnapshot],
    load_series: Optional[LoadSeries2025] = None,
) -> None:
    """Zone 3: Instant client-side st.tabs visual comparison + lazy Power Flow fragment."""
    active_items: List[Tuple[str, CombinedScenarioSnapshot]] = []
    if snap_a is not None:
        active_items.append(("A", snap_a))
    if snap_b is not None:
        active_items.append(("B", snap_b))
    if not active_items:
        return

    any_fin = any(bool(getattr(s.system_config, "enable_financials", False) and s.financial_kpis is not None) for _, s in active_items)
    chart_cfg = {"scrollZoom": False, "displayModeBar": "hover", "responsive": True}

    with st.container(border=True):
        st.markdown("##### :material/analytics: Visual Scenario Comparison")
        if any_fin:
            tab_mix, tab_fin, tab_pf = st.tabs([
                ":material/donut_large: Supply Mix & System Usage",
                ":material/account_balance: Financial Charts",
                ":material/monitoring: Power Flow & Battery Level",
            ])
            with tab_mix:
                _render_supply_mix_tab(active_items, chart_cfg)
            with tab_fin:
                fin_items = [
                    (s_id, s)
                    for s_id, s in active_items
                    if getattr(s.system_config, "enable_financials", False) and s.financial_kpis is not None
                ]
                if len(fin_items) < len(active_items):
                    st.caption("Financials are off on one saved slot — showing charts for the slot with Financials enabled.")
                _render_financial_tabs(snap_a, snap_b, fin_items, load_series, chart_cfg)
            with tab_pf:
                _render_power_flow_lazy_fragment(snap_a, snap_b, active_items, load_series, chart_cfg)
        else:
            tab_mix, tab_pf = st.tabs([
                ":material/donut_large: Supply Mix & System Usage",
                ":material/monitoring: Power Flow & Battery Level",
            ])
            with tab_mix:
                _render_supply_mix_tab(active_items, chart_cfg)
            with tab_pf:
                _render_power_flow_lazy_fragment(snap_a, snap_b, active_items, load_series, chart_cfg)
