"""
Unified Level 3 Phase Overview & Event Explorer (`views/level3_phase_overview.py`).

Replaces the three separate phase expanders with a single, `@st.fragment`-isolated
`Phase Overview & Event Explorer` below the Master Dispatch Chart, featuring:
  - 4-row At-a-Glance Summary Table (Grid Excess, Solar, Battery Discharge, Charge)
  - Batched `st.form` filter bar (Types, Date Range, Min Energy, Sort Order, Pause Merge)
  - 4 detail tabs (`All Phases`, `Grid Excess`, `Solar`, `Battery`) + CSV exports
  - Explicit, button-driven diagram inspection:
      * `Show Selected Phase in Overview` (inline focused chart inside the expander)
      * `Zoom Main Chart to Selected Phase` & `Reset Main Chart Zoom`
"""

from typing import Any, Dict, List, Optional, Tuple
import pandas as pd
import streamlit as st

from .state_and_helpers import (
    DEFAULT_POWERFLOW_COLORS,
    SORT_OPTIONS,
    build_phase_summary_table,
    build_unified_phase_overview,
    compute_event_chart_focus_window,
    create_phase_focus_preview_figure,
    filter_and_sort_unified_phases,
    fmt_num,
    normalize_date_range_input,
)


def _row_to_focus_payload(
    row: pd.Series,
    source_tab: str,
    grid_limit_kw: float = 0.0,
) -> Dict[str, Any]:
    """Converts a row from any Phase Overview tab into a normalized focus payload."""
    if source_tab == "all":
        return {
            "phase_id": str(row["Phase ID"]),
            "type": str(row["Type"]),
            "start": str(row["Start"]),
            "end": str(row["End"]),
            "duration_h": float(row["Duration (h)"]),
            "energy_kwh": float(row["Energy (kWh)"]),
            "peak_kw": float(row["Peak Power (kW)"]),
        }
    if source_tab == "excess":
        return {
            "phase_id": f"GE-{int(row['Phase #'])}",
            "type": "Grid Excess",
            "start": str(row["Start"]),
            "end": str(row["End"]),
            "duration_h": float(row["Duration (h)"]),
            "energy_kwh": float(row["Excess Energy (kWh)"]),
            "peak_kw": float(row["Peak Excess (kW)"]),
            "grid_limit_kw": float(grid_limit_kw),
        }
    if source_tab == "solar":
        return {
            "phase_id": f"PV-{int(row['Phase #'])}",
            "type": "Solar Production",
            "start": str(row["Start"]),
            "end": str(row["End"]),
            "duration_h": float(row["Daylight (h)"]),
            "energy_kwh": float(row["Solar Production AC (kWh)"]),
            "peak_kw": float(row["Peak AC (kW)"]),
        }
    b_type = str(row["Type"])
    p_type = "Battery Discharge" if b_type == "Discharge" else "Battery Charge"
    prefix = "BD" if b_type == "Discharge" else "BC"
    return {
        "phase_id": f"{prefix}-{int(row['Phase #'])}",
        "type": p_type,
        "start": str(row["Start"]),
        "end": str(row["End"]),
        "duration_h": float(row["Duration (h)"]),
        "energy_kwh": float(row["Energy AC (kWh)"]),
        "peak_kw": float(row["Peak Power (kW)"]),
    }


def _render_selectable_phase_table(
    df_table: pd.DataFrame,
    source_tab: str,
    widget_key: str,
    csv_filename: str,
    dl_key: str,
    empty_msg: str,
    grid_limit_kw: float = 0.0,
) -> Optional[Dict[str, Any]]:
    """Renders a single-row-selectable dataframe with CSV download; returns selected row payload."""
    if df_table.empty:
        st.info(empty_msg)
        return None

    ev = st.dataframe(
        df_table,
        use_container_width=True,
        hide_index=True,
        column_config={
            "Phase ID": st.column_config.TextColumn("Event ID"),
            "Phase #": st.column_config.NumberColumn("Event #"),
        },
        on_select="rerun",
        selection_mode="single-row",
        key=widget_key,
    )
    st.download_button(
        label="Download Filtered Table (.csv)",
        data=df_table.to_csv(index=False).encode("utf-8"),
        file_name=csv_filename,
        mime="text/csv",
        icon=":material/download:",
        key=dl_key,
    )
    sel_rows = getattr(getattr(ev, "selection", None), "rows", None) or []
    if sel_rows:
        idx = int(sel_rows[0])
        if 0 <= idx < len(df_table):
            return _row_to_focus_payload(df_table.iloc[idx], source_tab, grid_limit_kw=grid_limit_kw)
    return None


TAB_KEYS: Tuple[str, ...] = ("all", "excess", "solar", "battery")


def resolve_active_tab_selection(
    tab_selections: Dict[str, Optional[Dict[str, Any]]],
    prev_tab_selections: Dict[str, Optional[Dict[str, Any]]],
    prev_active_tab: Optional[str],
) -> Tuple[Optional[Dict[str, Any]], Optional[str], List[str]]:
    """
    Resolves a single unambiguous active phase selection across the four Event Explorer tabs.

    Because Streamlit renders all `st.tabs` contents on every rerun, an older checkbox
    in another tab (for example `solar`, which renders after `excess`) would otherwise stay
    truthy and shadow a newly clicked row in an earlier tab. Comparing each tab's current
    selection against `prev_tab_selections` ensures the newly clicked row wins and returns
    any other tabs holding stale selections in `tabs_to_reset`.
    """
    changed_tabs = [
        k for k in TAB_KEYS
        if tab_selections.get(k) is not None and tab_selections.get(k) != prev_tab_selections.get(k)
    ]
    if changed_tabs:
        chosen_tab = next((k for k in changed_tabs if k != prev_active_tab), changed_tabs[0])
        chosen_sel = tab_selections[chosen_tab]
        tabs_to_reset = [
            k for k in TAB_KEYS
            if k != chosen_tab and tab_selections.get(k) is not None
        ]
        return chosen_sel, chosen_tab, tabs_to_reset

    if prev_active_tab in TAB_KEYS:
        cur_active = tab_selections.get(prev_active_tab)
        if cur_active is not None:
            tabs_to_reset = [
                k for k in TAB_KEYS
                if k != prev_active_tab and tab_selections.get(k) is not None
            ]
            return cur_active, prev_active_tab, tabs_to_reset
        if prev_tab_selections.get(prev_active_tab) is not None:
            # Active tab selection was explicitly unchecked or filtered out.
            return None, None, []

    non_empty = [k for k in TAB_KEYS if tab_selections.get(k) is not None]
    if non_empty:
        chosen_tab = non_empty[0]
        return tab_selections[chosen_tab], chosen_tab, non_empty[1:]

    return None, None, []


def _filter_component_df_by_window(df_comp: pd.DataFrame, start_dt: pd.Timestamp, end_dt: pd.Timestamp) -> pd.DataFrame:
    """Filters a component event log DataFrame by `[start_dt, end_dt]`."""
    if df_comp.empty:
        return df_comp.copy()
    s_dt = pd.to_datetime(df_comp["Start"])
    e_dt = pd.to_datetime(df_comp["End"])
    return df_comp[(s_dt <= end_dt) & (e_dt >= start_dt)].copy().reset_index(drop=True)


@st.fragment
def render_unified_phase_overview_fragment(sim_res) -> None:
    """
    Renders the unified, fragment-isolated `Phase Overview & Event Explorer` expander
    below the Level 3 Master Dispatch Chart.
    """
    ts_raw = getattr(sim_res, "timestamps", None)
    if ts_raw is None or len(ts_raw) == 0:
        return

    ts_idx = pd.DatetimeIndex(ts_raw)
    min_d, max_d = ts_idx.min().date(), ts_idx.max().date()
    cfg = getattr(sim_res, "system_config", None)
    grid_lim = float(getattr(cfg, "grid_limit_kw", 0.0) or 0.0)
    cur_fp = st.session_state.get("comb_dispatch_fp")
    if cur_fp is not None and st.session_state.get("comb_po_last_fp") != cur_fp:
        st.session_state["comb_po_last_fp"] = cur_fp
        st.session_state.pop("comb_po_prev_tab_sel", None)
        st.session_state.pop("comb_po_active_tab", None)
        st.session_state.pop("comb_overview_selected_event", None)
        for _tk in TAB_KEYS:
            st.session_state[f"comb_po_tbl_ver_{_tk}"] = int(st.session_state.get(f"comb_po_tbl_ver_{_tk}", 0)) + 1

    with st.expander("Event Overview & Explorer", expanded=False, icon=":material/view_timeline:"):
        st.caption(
            "Inspect all Grid Excess, Solar, and Battery events in one place without searching the full-year chart. "
            "Select any row and click a button below to preview it here or zoom the main chart."
        )
        if not st.checkbox(
            "Load Event Overview & Tables",
            value=False,
            key="comb_po_load_explorer_chk",
        ):
            return

        # 1. Batched st.form Filter Bar
        avail_types: List[str] = ["Grid Excess"]
        if cfg is not None and getattr(cfg, "enable_solar", False):
            avail_types.append("Solar Production")
        if cfg is not None and getattr(cfg, "enable_battery", False):
            avail_types.extend(["Battery Discharge", "Battery Charge"])

        with st.form("comb_phase_overview_filter_form"):
            fc1, fc2, fc3, fc4 = st.columns([1.8, 1.4, 1.1, 0.9])
            with fc1:
                sel_types = st.multiselect(
                    "Event Types",
                    options=avail_types,
                    default=avail_types,
                    key="comb_po_types",
                )
            with fc2:
                raw_range = st.date_input(
                    "Date Range Filter",
                    value=(min_d, max_d),
                    min_value=min_d,
                    max_value=max_d,
                    key="comb_po_date_range",
                )
            with fc3:
                sort_by = st.selectbox(
                    "Sort By",
                    options=list(SORT_OPTIONS),
                    index=0,
                    key="comb_po_sort_by",
                )
            with fc4:
                min_kwh = st.number_input(
                    "Min Energy (kWh)",
                    min_value=0.0,
                    max_value=100000.0,
                    value=0.0,
                    step=10.0,
                    key="comb_po_min_kwh",
                )
            fc_opt, fc_btn = st.columns([2.6, 1.0])
            with fc_opt:
                merge_pauses = st.checkbox(
                    "Merge short pauses <= 30 min (Battery & Grid Excess)",
                    value=False,
                    key="comb_po_merge_pauses",
                )
            with fc_btn:
                st.form_submit_button("Apply Filters", icon=":material/filter_alt:", use_container_width=True)

        start_dt, end_dt, d0, d1 = normalize_date_range_input(raw_range)
        merge_steps = 2 if merge_pauses else 0

        # 2. Cached Unified Phase Extraction
        cache_key = (cur_fp, merge_steps)
        cached_bundle = st.session_state.get("comb_cached_phase_overview")
        if (
            isinstance(cached_bundle, tuple)
            and len(cached_bundle) == 2
            and cached_bundle[0] == cache_key
            and cur_fp is not None
        ):
            overview = cached_bundle[1]
        else:
            overview = build_unified_phase_overview(
                sim_res=sim_res,
                merge_bess_gap_steps=merge_steps,
                merge_excess_gap_steps=merge_steps,
            )
            if cur_fp is not None:
                st.session_state["comb_cached_phase_overview"] = (cache_key, overview)

        # 3. At-a-Glance Summary Table (for active date window)
        st.markdown("##### :material/summarize: At-a-Glance Event Summary")
        summary_df = build_phase_summary_table(overview.unified_events_df, sim_res, start_ts=start_dt, end_ts=end_dt)
        st.dataframe(
            summary_df,
            use_container_width=True,
            hide_index=True,
            column_config={
                "Phase Type": st.column_config.TextColumn("Event Type"),
                "Phases (#)": st.column_config.NumberColumn("Events (#)"),
                "Avg Phase (kWh)": st.column_config.NumberColumn("Avg Event (kWh)"),
                "Largest Phase (kWh)": st.column_config.NumberColumn("Largest Event (kWh)"),
            },
        )

        # 4. 4-Tab Event Explorer
        eff_types = sel_types if sel_types else avail_types
        df_unified = filter_and_sort_unified_phases(
            overview.unified_events_df,
            phase_types=eff_types,
            start_ts=start_dt,
            end_ts=end_dt,
            min_energy_kwh=float(min_kwh),
            sort_by=sort_by,
        )
        df_exc = _filter_component_df_by_window(overview.grid_excess_res.events_df, start_dt, end_dt)
        df_sol = _filter_component_df_by_window(overview.solar_res.events_df, start_dt, end_dt)
        df_bat = _filter_component_df_by_window(overview.bess_res.events_df, start_dt, end_dt)

        t_all, t_exc, t_sol, t_bat = st.tabs(
            [
                f":material/list_alt: All Events ({len(df_unified)})",
                f":material/warning: Grid Excess ({len(df_exc)})",
                f":material/solar_power: Solar ({len(df_sol)})",
                f":material/battery_charging_full: Battery ({len(df_bat)})",
            ]
        )

        def _tbl_key(tab_key: str) -> str:
            ver = int(st.session_state.get(f"comb_po_tbl_ver_{tab_key}", 0))
            return f"comb_po_tbl_{tab_key}_v{ver}"

        tab_selections: Dict[str, Optional[Dict[str, Any]]] = {}
        with t_all:
            tab_selections["all"] = _render_selectable_phase_table(
                df_unified, "all", _tbl_key("all"),
                f"All_Events_{d0}_{d1}.csv", "comb_po_dl_all",
                "No events matched the selected filters.", grid_limit_kw=grid_lim,
            )
        with t_exc:
            tab_selections["excess"] = _render_selectable_phase_table(
                df_exc, "excess", _tbl_key("excess"),
                f"Grid_Excess_Events_{d0}_{d1}.csv", "comb_po_dl_exc",
                "No Grid Excess events in this date range (Grid Limit met).", grid_limit_kw=grid_lim,
            )
        with t_sol:
            tab_selections["solar"] = _render_selectable_phase_table(
                df_sol, "solar", _tbl_key("solar"),
                f"Solar_Events_{d0}_{d1}.csv", "comb_po_dl_sol",
                "No Solar events available (enable Solar or widen the date range).",
            )
        with t_bat:
            tab_selections["battery"] = _render_selectable_phase_table(
                df_bat, "battery", _tbl_key("battery"),
                f"Battery_Events_{d0}_{d1}.csv", "comb_po_dl_bat",
                "No Battery events available (enable Battery or widen the date range).",
            )

        prev_tab_sel = dict(st.session_state.get("comb_po_prev_tab_sel") or {})
        prev_active_tab = st.session_state.get("comb_po_active_tab")
        active_sel, active_tab, tabs_to_reset = resolve_active_tab_selection(
            tab_selections=tab_selections,
            prev_tab_selections=prev_tab_sel,
            prev_active_tab=prev_active_tab,
        )

        next_prev_map = dict(tab_selections)
        if tabs_to_reset:
            for stale_tab in tabs_to_reset:
                st.session_state[f"comb_po_tbl_ver_{stale_tab}"] = (
                    int(st.session_state.get(f"comb_po_tbl_ver_{stale_tab}", 0)) + 1
                )
                next_prev_map[stale_tab] = None

        st.session_state["comb_po_prev_tab_sel"] = next_prev_map
        st.session_state["comb_po_active_tab"] = active_tab
        if active_sel is not None:
            st.session_state["comb_overview_selected_event"] = active_sel
        else:
            st.session_state.pop("comb_overview_selected_event", None)

        if tabs_to_reset:
            st.rerun(scope="fragment")

        # 5. Explicit Button-Driven Diagram Inspection (No Accidental Zoom)
        st.markdown("---")
        if active_sel is not None:
            st.caption(
                f":material/ads_click: **Selected Event:** `{active_sel['phase_id']}` ({active_sel['type']}) | "
                f"**{active_sel['start']}** to **{active_sel['end']}** | "
                f"**{fmt_num(active_sel['energy_kwh'], 1)} kWh** ({fmt_num(active_sel['duration_h'], 2)} h, "
                f"Peak {fmt_num(active_sel['peak_kw'], 1)} kW)"
            )
        else:
            st.caption(
                ":material/info: Select any row in the tables above, then click a button to preview it here or zoom the main chart."
            )

        has_master_focus = isinstance(st.session_state.get("comb_master_focus_event"), dict)
        b1, b2, b3 = st.columns([1.4, 1.4, 1.0])
        with b1:
            if st.button(
                "Show Selected Event in Overview",
                icon=":material/preview:",
                type="primary",
                use_container_width=True,
                disabled=(active_sel is None),
                key="comb_po_btn_show_inline",
            ) and active_sel is not None:
                st.session_state["comb_overview_preview_event"] = {**active_sel, "fp": cur_fp}
        with b2:
            if st.button(
                "Zoom Main Chart to Selected Event",
                icon=":material/zoom_in:",
                type="secondary",
                use_container_width=True,
                disabled=(active_sel is None),
                key="comb_po_btn_zoom_main",
            ) and active_sel is not None:
                w_start, w_end, hl_start, hl_end = compute_event_chart_focus_window(
                    start_str=active_sel["start"],
                    end_str=active_sel["end"],
                    min_ts=ts_idx[0],
                    max_ts=ts_idx[-1],
                    pad_hours=12.0,
                )
                st.session_state["comb_master_focus_event"] = {
                    **active_sel,
                    "fp": cur_fp,
                    "initial_range": [w_start, w_end],
                    "hl_start": hl_start,
                    "hl_end": hl_end,
                }
                st.rerun(scope="app")
        with b3:
            if st.button(
                "Reset Main Chart Zoom",
                icon=":material/zoom_out_map:",
                use_container_width=True,
                disabled=(not has_master_focus),
                key="comb_po_btn_reset_main",
            ):
                st.session_state.pop("comb_master_focus_event", None)
                st.rerun(scope="app")

        # 6. Inline Phase Preview Chart (Directly Inside Overview Expander)
        preview_ev = st.session_state.get("comb_overview_preview_event")
        if isinstance(preview_ev, dict) and preview_ev.get("fp") == cur_fp:
            color_overrides = dict(st.session_state.get("comb_powerflow_colors") or DEFAULT_POWERFLOW_COLORS)
            fig_prev = create_phase_focus_preview_figure(
                sim_res=sim_res,
                focus_event=preview_ev,
                pad_hours=12.0,
                color_overrides=color_overrides,
            )
            st.plotly_chart(
                fig_prev,
                use_container_width=True,
                config={"scrollZoom": False, "displayModeBar": "hover", "responsive": True},
                key="comb_po_inline_preview_chart",
            )
            if st.button("Hide Preview", icon=":material/close:", key="comb_po_btn_hide_inline"):
                st.session_state.pop("comb_overview_preview_event", None)
                st.rerun(scope="fragment")
