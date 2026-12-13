"""
Helper functions for the unified Phase Overview & Event Explorer
(`ui_sandbox/Combined_sandbox/ui/layout/phase_overview_helpers.py`).
"""

from typing import Any, Dict, List, Optional, Tuple
import pandas as pd
import streamlit as st


TAB_KEYS: Tuple[str, ...] = ("all", "excess", "solar", "battery")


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


def resolve_active_tab_selection(
    tab_selections: Dict[str, Optional[Dict[str, Any]]],
    prev_tab_selections: Dict[str, Optional[Dict[str, Any]]],
    prev_active_tab: Optional[str],
) -> Tuple[Optional[Dict[str, Any]], Optional[str], List[str]]:
    """
    Resolves a single unambiguous active phase selection across the four Event Explorer tabs.

    Comparing each tab's current selection against `prev_tab_selections` ensures the newly
    clicked row wins and returns any other tabs holding stale selections in `tabs_to_reset`.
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
            return None, None, []

    non_empty = [k for k in TAB_KEYS if tab_selections.get(k) is not None]
    if non_empty:
        chosen_tab = non_empty[0]
        return tab_selections[chosen_tab], chosen_tab, non_empty[1:]

    return None, None, []


def _filter_component_df_by_window(
    df_comp: pd.DataFrame,
    start_dt: pd.Timestamp,
    end_dt: pd.Timestamp,
) -> pd.DataFrame:
    """Filters a component event log DataFrame by `[start_dt, end_dt]`."""
    if df_comp.empty:
        return df_comp.copy()
    s_dt = pd.to_datetime(df_comp["Start"])
    e_dt = pd.to_datetime(df_comp["End"])
    return df_comp[(s_dt <= end_dt) & (e_dt >= start_dt)].copy().reset_index(drop=True)
