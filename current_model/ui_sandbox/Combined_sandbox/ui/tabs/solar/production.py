"""
Interactive Solar location map fragment and standalone Solar Production log & CSV export
(`ui_sandbox/Combined_sandbox/ui/tabs/solar/production.py`).
"""

from typing import Optional
import pandas as pd
import streamlit as st

try:
    import folium
    from streamlit_folium import st_folium
    _HAS_FOLIUM = True
except ImportError:
    folium = None  # type: ignore
    st_folium = None  # type: ignore
    _HAS_FOLIUM = False

try:
    from ui.common.cards import render_kpi_card
except ImportError:
    from current_model.ui.common.cards import render_kpi_card

from ....charts.cache_core import get_or_build_figure
from ....charts.overlay_geometry import DEFAULT_POWERFLOW_COLORS
from ....charts.solar_production import create_solar_production_figure
from ....domain.formatting import fmt_num
from ....domain.models import CombinedSystemConfig
from ....simulation.events.solar_events import (
    build_standalone_solar_15min_df,
    extract_standalone_solar_phase_events,
    summarize_solar_window_energy,
)
from ....simulation.solar.standalone import compute_standalone_solar_production_summary
from ....state import normalize_date_range_input


@st.fragment
def _render_solar_map_fragment(eff_lat: float, eff_lon: float, site_disp: str, is_active: bool) -> None:
    """Renders an interactive Folium map fragment so panning/zooming never reloads the app."""
    if not _HAS_FOLIUM:
        st.info(
            f"Map preview unavailable (`folium` / `streamlit-folium` not installed). "
            f"Active Pin: **{site_disp}** ({eff_lat:.4f}°N, {eff_lon:.4f}°E).",
            icon=":material/map:",
        )
        return

    st.caption("Click anywhere on the map to move the Solar location pin and recalculate PVGIS irradiance.")
    m = folium.Map(
        location=[eff_lat, eff_lon],
        zoom_start=8,
        tiles="OpenStreetMap",
        control_scale=True,
    )
    folium.Marker(
        [eff_lat, eff_lon],
        tooltip=f"{site_disp} ({eff_lat:.4f}°, {eff_lon:.4f}°)",
        popup=site_disp,
        icon=folium.Icon(color="orange", icon="sun", prefix="fa"),
    ).add_to(m)

    map_out = st_folium(
        m,
        width="100%",
        height=300,
        returned_objects=["last_clicked"],
        key="comb_solar_interactive_map",
    )
    if is_active and map_out and map_out.get("last_clicked"):
        c_lat = float(map_out["last_clicked"]["lat"])
        c_lon = float(map_out["last_clicked"]["lng"])
        click_sig = (round(c_lat, 5), round(c_lon, 5))
        prev_sig = st.session_state.get("comb_solar_last_map_click")
        if click_sig != prev_sig and (abs(c_lat - eff_lat) > 1e-4 or abs(c_lon - eff_lon) > 1e-4):
            st.session_state["comb_solar_last_map_click"] = click_sig
            st.session_state["comb_solar_lat"] = c_lat
            st.session_state["comb_solar_lon"] = c_lon
            st.session_state["comb_solar_site_name"] = f"Map Pin ({c_lat:.4f}°, {c_lon:.4f}°)"
            st.session_state["comb_solar_preset_choice"] = "Custom GPS Coordinates"
            st.session_state["comb_pending_solar_loc_sync"] = {
                "comb_solar_preset_select": "Custom GPS Coordinates",
                "comb_solar_search_input": "",
            }
            cur_sys_ref: Optional[CombinedSystemConfig] = st.session_state.get("comb_system_cfg")
            if cur_sys_ref is not None:
                cur_sys_ref.latitude = c_lat
                cur_sys_ref.longitude = c_lon
            st.session_state.pop("comb_cached_excel_bytes", None)
            st.rerun()


@st.fragment
def _render_solar_production_fragment(
    timestamps,
    cur_sys: CombinedSystemConfig,
    solar_deriv,
    is_active: bool,
    dispatch_fp=None,
) -> None:
    """Renders standalone, consumption-independent Solar Production KPIs, chart, and 15-min/daily CSV export."""
    if not is_active:
        st.info(
            "Activate Solar above to inspect standalone **Solar Production** and inverter clipping metrics.",
            icon=":material/info:",
        )
        return

    prod_summary = compute_standalone_solar_production_summary(
        system_cfg=cur_sys,
        solar_derivation=solar_deriv,
        n_steps=len(timestamps) if timestamps is not None and len(timestamps) > 0 else 35040,
        timestamps=timestamps,
    )
    inv_kw = float(prod_summary["inverter_ac_kw"])
    prod_kwh = float(prod_summary["production_kwh"])
    pot_kwh = float(prod_summary["potential_kwh"])
    clip_kwh = float(prod_summary["clipping_loss_kwh"])
    clip_pct = float(prod_summary["clipping_loss_pct"])
    clip_hrs = float(prod_summary["clipped_hours"])
    peak_prod = float(prod_summary["peak_production_kw"])
    peak_pot = float(prod_summary["peak_potential_kw"])
    flh = float(prod_summary["full_load_hours"])
    active_hrs = float(prod_summary["active_hours"])
    cap_pct = float(prod_summary["captured_pct"])

    st.caption(
        "Shows usable AC solar generation independent of facility consumption or load meter gaps, "
        "comparing inverter-clipped **Solar Production (kW)** against unclipped **Solar Total Potential (kW)**."
    )

    sp1, sp2, sp3, sp4 = st.columns(4)
    with sp1:
        render_kpi_card(
            title="Solar Production",
            value=f"{fmt_num(prod_kwh, 0)} kWh/yr",
            subtext=f"{fmt_num(cap_pct, 1)}% of {fmt_num(pot_kwh, 0)} kWh unclipped potential",
            status="ok",
        )
    with sp2:
        render_kpi_card(
            title="Peak Solar Production",
            value=f"{fmt_num(peak_prod, 1)} kW AC",
            subtext=(
                f"Inverter Limit: {fmt_num(inv_kw, 1)} kW | Potential Peak: {fmt_num(peak_pot, 1)} kW"
                if inv_kw > 0.0
                else f"Inverter Limit: Disabled (Unclipped) | Potential Peak: {fmt_num(peak_pot, 1)} kW"
            ),
            status="default",
        )
    with sp3:
        render_kpi_card(
            title="Inverter Clipping Loss",
            value=f"{fmt_num(clip_kwh, 0)} kWh/yr",
            subtext=f"{fmt_num(clip_pct, 1)}% of potential across {fmt_num(clip_hrs, 1)} hrs/yr at limit",
            status="alert" if clip_pct >= 5.0 else "default",
        )
    with sp4:
        render_kpi_card(
            title="Full-Load / Sun Hours",
            value=f"{fmt_num(flh, 0)} hrs/yr",
            subtext=f"{fmt_num(prod_summary['specific_yield_after_inv_kwh_kwp'], 0)} kWh/kWp | Active: {fmt_num(active_hrs, 0)} hrs/yr",
            status="default",
        )

    pf_colors = dict(st.session_state.get("comb_powerflow_colors") or DEFAULT_POWERFLOW_COLORS)
    fig_cache = st.session_state.setdefault("comb_figure_cache", {})
    fig_prod = get_or_build_figure(
        fig_cache,
        "subtab2_solar_production",
        (dispatch_fp, tuple(sorted(pf_colors.items()))),
        lambda: create_solar_production_figure(
            timestamps=timestamps,
            solar_production_kw=prod_summary["solar_production_kw"],
            solar_potential_kw=prod_summary["solar_potential_kw"],
            inverter_ac_kw=inv_kw,
            color_overrides=pf_colors,
        ),
    )
    st.plotly_chart(
        fig_prod,
        use_container_width=True,
        config={"scrollZoom": False, "displayModeBar": "hover", "responsive": True},
        key="comb_solar_production_chart",
    )

    if timestamps is not None and len(timestamps) > 0:
        ts_idx = pd.DatetimeIndex(timestamps)
        min_d, max_d = ts_idx.min().date(), ts_idx.max().date()
        with st.expander("Daily Solar Production Log (Energy per Day)", expanded=False, icon=":material/event_note:"):
            raw_range = st.date_input(
                "Date Range Filter",
                value=(min_d, max_d),
                min_value=min_d,
                max_value=max_d,
                key="comb_sub2_solar_phase_date_range",
            )
            start_dt, end_dt, d0, d1 = normalize_date_range_input(raw_range)
            installed_kwp_val = float(solar_deriv.installed_kwp)
            solar_res = extract_standalone_solar_phase_events(
                timestamps=timestamps,
                solar_production_kw=prod_summary["solar_production_kw"],
                solar_potential_kw=prod_summary["solar_potential_kw"],
                installed_kwp=installed_kwp_val,
            )
            win = summarize_solar_window_energy(
                timestamps=timestamps,
                start_ts=start_dt,
                end_ts=end_dt,
                solar_production_kw=prod_summary["solar_production_kw"],
                solar_potential_kw=prod_summary["solar_potential_kw"],
            )
            df_ev = solar_res.events_df
            if not df_ev.empty:
                df_win = df_ev[(pd.to_datetime(df_ev["Start"]) <= end_dt) & (pd.to_datetime(df_ev["End"]) >= start_dt)].copy()
            else:
                df_win = df_ev.copy()

            df_15min = build_standalone_solar_15min_df(
                timestamps=timestamps,
                solar_production_kw=prod_summary["solar_production_kw"],
                solar_potential_kw=prod_summary["solar_potential_kw"],
                installed_kwp=installed_kwp_val,
                start_ts=start_dt,
                end_ts=end_dt,
            )

            m1, m2, m3 = st.columns(3)
            m1.metric(
                "Window Production (AC)",
                f"{fmt_num(win['production_kwh'], 1)} kWh",
                delta=f"{len(df_win)} days | Peak {fmt_num(win['peak_production_kw'], 1)} kW",
                delta_color="off",
            )
            m2.metric(
                "Window Unclipped Potential",
                f"{fmt_num(win['potential_kwh'], 1)} kWh",
                delta=f"{fmt_num(win['active_hours'], 1)} active hrs",
                delta_color="off",
            )
            m3.metric(
                "Window Clipping Loss",
                f"{fmt_num(win['clipped_kwh'], 1)} kWh",
                delta="Inverter ceiling" if inv_kw > 0 else "Unclipped",
                delta_color="off",
            )

            if df_win.empty:
                st.info("No Solar production phases matched the selected date range.")
            else:
                st.dataframe(df_win, use_container_width=True, hide_index=True)

            if not df_15min.empty:
                if not df_win.empty:
                    dl_c1, dl_c2 = st.columns([1.2, 1.0])
                    with dl_c1:
                        st.download_button(
                            label="Download 15-Min Solar Data (.csv)",
                            data=df_15min.to_csv(index=False).encode("utf-8"),
                            file_name=f"Solar_15min_Production_{d0}_{d1}.csv",
                            mime="text/csv",
                            type="primary",
                            icon=":material/download:",
                            key="comb_sub2_solar_15min_csv_dl",
                        )
                    with dl_c2:
                        st.download_button(
                            label="Download Daily Summary (.csv)",
                            data=df_win.to_csv(index=False).encode("utf-8"),
                            file_name=f"Solar_Daily_Production_{d0}_{d1}.csv",
                            mime="text/csv",
                            icon=":material/download:",
                            key="comb_sub2_solar_phase_csv_dl",
                        )
                else:
                    st.download_button(
                        label="Download 15-Min Solar Data (.csv)",
                        data=df_15min.to_csv(index=False).encode("utf-8"),
                        file_name=f"Solar_15min_Production_{d0}_{d1}.csv",
                        mime="text/csv",
                        type="primary",
                        icon=":material/download:",
                        key="comb_sub2_solar_15min_csv_dl",
                    )
                st.caption(
                    f"15-min CSV includes **{fmt_num(len(df_15min), 0)} intervals** from **{d0}** to **{d1}** "
                    "(AC power in kW, 15-min energy in kWh, unclipped potential, and inverter clipping)."
                )
            st.caption("Toggle **Solar Phase Energy (kWh)** in the chart legend above to show daily kWh totals directly over peaks.")
