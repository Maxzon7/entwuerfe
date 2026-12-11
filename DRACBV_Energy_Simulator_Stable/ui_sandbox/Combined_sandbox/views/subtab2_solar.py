"""
Subtab 2: Solar PV view (GPS search, interactive Folium map fragment, dual quick-sizing & explainer).
"""

from typing import Optional
import pandas as pd
import streamlit as st

from .state_and_helpers import (
    _HAS_FOLIUM,
    folium,
    st_folium,
    fmt_num,
    DEFAULT_POWERFLOW_COLORS,
    CUSTOM_TECH_KEY,
    search_locations_open_meteo,
    LoadSeries2025,
    SOLAR_SITE_PRESETS,
    CombinedSystemConfig,
    get_solar_technology_options,
    get_solar_technology_spec,
    build_solar_technology_comparison_df,
    get_unit_solar_generation_profile,
    slice_unit_solar_to_timestamps,
    derive_solar_sizing_and_formula,
    compute_standalone_solar_production_summary,
    compute_synced_solar_pair,
    compute_synced_solar_triple,
    render_kpi_card,
    create_solar_production_figure,
    get_or_build_figure,
    extract_standalone_solar_phase_events,
    summarize_solar_window_energy,
    normalize_date_range_input,
    _load_fingerprint,
    _extract_active_simulation_arrays,
    _physical_sys_tuple,
    _rules_tuple,
    _activate_module_callback,
    _apply_solar_quick_share,
)

# ======================================================================================
# LEVEL 2 — SUBTAB 2: Solar (Grayed Out Until Activated)
# ======================================================================================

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
    """Renders standalone, consumption-independent Solar Production KPIs and comparison chart."""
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
        render_kpi_card(title="Solar Production", value=f"{fmt_num(prod_kwh, 0)} kWh/yr", subtext=f"{fmt_num(cap_pct, 1)}% of {fmt_num(pot_kwh, 0)} kWh unclipped potential", status="ok")
    with sp2:
        render_kpi_card(title="Peak Solar Production", value=f"{fmt_num(peak_prod, 1)} kW AC", subtext=f"Inverter Limit: {fmt_num(inv_kw, 1)} kW | Potential Peak: {fmt_num(peak_pot, 1)} kW" if inv_kw > 0.0 else f"Inverter Limit: Disabled (Unclipped) | Potential Peak: {fmt_num(peak_pot, 1)} kW", status="default")
    with sp3:
        render_kpi_card(title="Inverter Clipping Loss", value=f"{fmt_num(clip_kwh, 0)} kWh/yr", subtext=f"{fmt_num(clip_pct, 1)}% of potential across {fmt_num(clip_hrs, 1)} hrs/yr at limit", status="alert" if clip_pct >= 5.0 else "default")
    with sp4:
        render_kpi_card(title="Full-Load / Sun Hours", value=f"{fmt_num(flh, 0)} hrs/yr", subtext=f"{fmt_num(prod_summary['specific_yield_after_inv_kwh_kwp'], 0)} kWh/kWp | Active: {fmt_num(active_hrs, 0)} hrs/yr", status="default")

    pf_colors = dict(st.session_state.get("comb_powerflow_colors") or DEFAULT_POWERFLOW_COLORS)
    fig_cache = st.session_state.setdefault("comb_figure_cache", {})
    fig_prod = get_or_build_figure(
        fig_cache, "subtab2_solar_production", (dispatch_fp, tuple(sorted(pf_colors.items()))),
        lambda: create_solar_production_figure(
            timestamps=timestamps, solar_production_kw=prod_summary["solar_production_kw"],
            solar_potential_kw=prod_summary["solar_potential_kw"], inverter_ac_kw=inv_kw, color_overrides=pf_colors,
        ),
    )
    st.plotly_chart(fig_prod, use_container_width=True, config={"scrollZoom": False, "displayModeBar": "hover", "responsive": True}, key="comb_solar_production_chart")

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
            solar_res = extract_standalone_solar_phase_events(
                timestamps=timestamps,
                solar_production_kw=prod_summary["solar_production_kw"],
                solar_potential_kw=prod_summary["solar_potential_kw"],
                installed_kwp=float(solar_deriv.installed_kwp),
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

            m1, m2, m3 = st.columns(3)
            m1.metric("Window Production (AC)", f"{fmt_num(win['production_kwh'], 1)} kWh", delta=f"{len(df_win)} days | Peak {fmt_num(win['peak_production_kw'], 1)} kW", delta_color="off")
            m2.metric("Window Unclipped Potential", f"{fmt_num(win['potential_kwh'], 1)} kWh", delta=f"{fmt_num(win['active_hours'], 1)} active hrs", delta_color="off")
            m3.metric("Window Clipping Loss", f"{fmt_num(win['clipped_kwh'], 1)} kWh", delta="Inverter ceiling" if inv_kw > 0 else "Unclipped", delta_color="off")

            if df_win.empty:
                st.info("No Solar production phases matched the selected date range.")
            else:
                st.dataframe(df_win, use_container_width=True, hide_index=True)
                st.download_button(
                    label="Download Daily Solar Log (.csv)",
                    data=df_win.to_csv(index=False).encode("utf-8"),
                    file_name=f"Solar_Daily_Production_{d0}_{d1}.csv",
                    mime="text/csv",
                    icon=":material/download:",
                    key="comb_sub2_solar_phase_csv_dl",
                )
            st.caption("Toggle **Solar Phase Energy (kWh)** in the chart legend above to show daily kWh totals directly over peaks.")


def _handle_solar_location_submit(
    cur_sys: CombinedSystemConfig,
    search_query: str,
    preset_choice: str,
    lat_input: float,
    lon_input: float,
    weather_src_choice: str,
    weather_year_choice: int,
    curr_lat: float,
    curr_lon: float,
    ann_kwh: float,
    compute_yield: bool,
) -> None:
    """Apply solar location/weather form submission to session state and cur_sys."""
    clean_q = (search_query or "").strip()
    manual_changed = (
        abs(float(lat_input) - curr_lat) > 1e-5
        or abs(float(lon_input) - curr_lon) > 1e-5
    )
    preset_changed = (
        preset_choice in SOLAR_SITE_PRESETS
        and preset_choice != st.session_state.get("comb_solar_preset_choice")
    )
    search_changed = (
        len(clean_q) >= 2
        and clean_q != st.session_state.get("comb_solar_last_search", "")
    )

    if preset_changed:
        p_data = SOLAR_SITE_PRESETS[preset_choice]
        st.session_state["comb_solar_lat"] = float(p_data["latitude"])
        st.session_state["comb_solar_lon"] = float(p_data["longitude"])
        st.session_state["comb_solar_site_name"] = p_data["name"]
        st.session_state["comb_solar_preset_choice"] = preset_choice
        st.session_state["comb_pending_solar_loc_sync"] = {"comb_solar_search_input": ""}
        st.session_state.pop("comb_solar_search_matches", None)
        st.session_state.pop("comb_solar_last_search", None)
    elif search_changed:
        search_results = search_locations_open_meteo(clean_q, count=8)
        st.session_state["comb_solar_search_matches"] = list(search_results or [])
        if search_results:
            chosen = search_results[0]
            st.session_state["comb_solar_lat"] = float(chosen["lat"])
            st.session_state["comb_solar_lon"] = float(chosen["lon"])
            st.session_state["comb_solar_site_name"] = chosen["display_name"]
            st.session_state["comb_solar_preset_choice"] = "Custom GPS Coordinates"
            st.session_state["comb_pending_solar_loc_sync"] = {
                "comb_solar_preset_select": "Custom GPS Coordinates",
            }
        st.session_state["comb_solar_last_search"] = clean_q
    elif manual_changed:
        st.session_state["comb_solar_lat"] = float(lat_input)
        st.session_state["comb_solar_lon"] = float(lon_input)
        st.session_state["comb_solar_site_name"] = (
            f"Custom ({float(lat_input):.4f}°N, {float(lon_input):.4f}°E)"
        )
        st.session_state["comb_solar_preset_choice"] = "Custom GPS Coordinates"
        st.session_state["comb_pending_solar_loc_sync"] = {
            "comb_solar_preset_select": "Custom GPS Coordinates",
            "comb_solar_search_input": "",
        }
        st.session_state.pop("comb_solar_search_matches", None)
        st.session_state.pop("comb_solar_last_search", None)
    elif preset_choice in SOLAR_SITE_PRESETS:
        p_data = SOLAR_SITE_PRESETS[preset_choice]
        st.session_state["comb_solar_lat"] = float(p_data["latitude"])
        st.session_state["comb_solar_lon"] = float(p_data["longitude"])
        st.session_state["comb_solar_site_name"] = p_data["name"]
        st.session_state["comb_solar_preset_choice"] = preset_choice
        st.session_state["comb_pending_solar_loc_sync"] = {"comb_solar_search_input": ""}
        st.session_state.pop("comb_solar_search_matches", None)
        st.session_state.pop("comb_solar_last_search", None)

    new_lat = float(st.session_state.get("comb_solar_lat", cur_sys.latitude))
    new_lon = float(st.session_state.get("comb_solar_lon", cur_sys.longitude))
    cur_sys.latitude = new_lat
    cur_sys.longitude = new_lon
    cur_sys.solar_weather_mode = (
        "single_year" if weather_src_choice.startswith("Specific") else "TMY"
    )
    cur_sys.solar_weather_year = int(weather_year_choice)

    if compute_yield:
        eff_sol_tech = str(getattr(cur_sys, "solar_technology", "TOPCon") or "TOPCon")
        eff_sol_tc = float(getattr(cur_sys, "solar_temp_coeff_pct_c", -0.29))
        _, new_spec_y, _ = get_unit_solar_generation_profile(
            latitude=new_lat,
            longitude=new_lon,
            tilt_deg=float(cur_sys.tilt_deg),
            azimuth_deg=180.0 if new_lat >= 0.0 else 0.0,
            dc_ac_ratio=float(cur_sys.dc_ac_ratio),
            weather_mode=cur_sys.solar_weather_mode,
            selected_year=cur_sys.solar_weather_year,
            technology_preset=eff_sol_tech,
            temp_coefficient_pct_c=eff_sol_tc,
        )
        s_kwp, s_share, s_cnt = compute_synced_solar_triple(
            sizing_method=cur_sys.solar_sizing_method,
            direct_kwp=float(cur_sys.solar_kwp),
            target_share_pct=float(cur_sys.target_consumption_share_pct),
            panel_count=int(getattr(cur_sys, "solar_panel_count", 333)),
            panel_wp=float(cur_sys.panel_wp),
            annual_consumption_kwh=ann_kwh,
            specific_yield_kwh_per_kwp=new_spec_y,
            inverter_efficiency_pct=float(cur_sys.inverter_efficiency_pct),
        )
        cur_sys.solar_kwp = float(s_kwp)
        cur_sys.target_consumption_share_pct = float(s_share)
        cur_sys.solar_panel_count = int(s_cnt)
        st.session_state["comb_pending_solar_widget_sync"] = {
            "comb_solar_target_share_num": float(s_share),
            "comb_solar_direct_kwp_num": float(s_kwp),
            "comb_solar_panel_count_num": int(s_cnt),
        }
        st.session_state.pop("comb_cached_excel_bytes", None)


def render_subtab2_solar(load_series: LoadSeries2025) -> None:
    """
    Renders Subtab 2: Solar
      - 1-Click Activate button if inactive
      - Location (City search, Presets, Manual GPS & Interactive Map) + EU PVGIS source line
      - Dual Quick-Sizing (% of Annual Consumption: 20/40/60/100% vs. Direct Size kWp)
      - Blue live formula box + Plain-language Solar & Weather Explanation Expander
      - Inverter AC Limit (kW) & Inverter Efficiency (%) (Default: 98%)
    """
    cur_sys: CombinedSystemConfig = st.session_state["comb_system_cfg"]
    is_active = bool(cur_sys.enable_solar)
    ann_kwh = float(load_series.total_energy_kwh)

    act_sol_ts, _, _, rec_days_sol, is_full_yr_sol = _extract_active_simulation_arrays(load_series)
    if not is_active:
        with st.container(border=True):
            b_col1, b_col2 = st.columns([2.5, 1.2])
            with b_col1:
                st.markdown(
                    "**Solar is currently paused for maximum simulation speed.** Pre-configure your "
                    "location & weather settings below, then click **Activate Solar** when ready to "
                    "fetch weather profiles and run PV sizing."
                )
            with b_col2:
                st.button(
                    "Activate Solar",
                    icon=":material/power_settings_new:",
                    type="primary",
                    use_container_width=True,
                    key="comb_btn_activate_solar",
                    on_click=_activate_module_callback,
                    args=("comb_enable_solar_toggle",),
                )

        with st.container(border=True):
            st.markdown("##### :material/location_on: Pre-Configuration: Location & Weather (No Simulation Run Yet)")
            pre_lat = float(st.session_state.get("comb_solar_lat", getattr(cur_sys, "latitude", 52.3676)))
            pre_lon = float(st.session_state.get("comb_solar_lon", getattr(cur_sys, "longitude", 4.9041)))
            pre_site = str(st.session_state.get("comb_solar_site_name", "Amsterdam, Netherlands"))
            st.caption(
                f"Selected site: **{pre_site}** (`{pre_lat:.4f}°N, {pre_lon:.4f}°E`). "
                "Weather data will only be fetched once you click **Activate Solar**."
            )

            with st.form("comb_solar_pre_location_form"):
                pre_c1, pre_c2 = st.columns(2)
                with pre_c1:
                    pre_search_query = st.text_input(
                        "City Search",
                        value="",
                        placeholder="Type city (e.g. Amsterdam, Berlin, Madrid)...",
                        key="comb_solar_pre_search_input",
                    )
                with pre_c2:
                    pre_preset_opts = list(SOLAR_SITE_PRESETS.keys()) + ["Custom GPS Coordinates"]
                    pre_curr_preset = st.session_state.get("comb_solar_preset_choice", "Amsterdam (Default GPS)")
                    pre_preset_idx = pre_preset_opts.index(pre_curr_preset) if pre_curr_preset in pre_preset_opts else 0
                    pre_preset_choice = st.selectbox(
                        "Location Presets (Default: Amsterdam)",
                        options=pre_preset_opts,
                        index=pre_preset_idx,
                        key="comb_solar_pre_preset_select",
                    )

                pg1, pg2, pw1, pw2, pbtn = st.columns([1.0, 1.0, 1.5, 0.75, 0.95])
                with pg1:
                    pre_lat_in = st.number_input(
                        "Latitude (°N)",
                        min_value=-90.0,
                        max_value=90.0,
                        value=pre_lat,
                        step=0.01,
                        format="%.4f",
                        key="comb_solar_pre_lat_num",
                    )
                with pg2:
                    pre_lon_in = st.number_input(
                        "Longitude (°E)",
                        min_value=-180.0,
                        max_value=180.0,
                        value=pre_lon,
                        step=0.01,
                        format="%.4f",
                        key="comb_solar_pre_lon_num",
                    )
                with pw1:
                    pre_ws_opts = ["Specific Year (Solar Data)", "Typical Year (PVGIS TMY)"]
                    pre_w_mode = str(getattr(cur_sys, "solar_weather_mode", "single_year") or "single_year")
                    pre_ws_idx = 0 if pre_w_mode == "single_year" else 1
                    pre_ws_choice = st.selectbox(
                        "Weather Data Source",
                        options=pre_ws_opts,
                        index=pre_ws_idx,
                        key="comb_solar_pre_weather_mode_sel",
                    )
                with pw2:
                    pre_yr_opts = [2025, 2024, 2023, 2022, 2021, 2020]
                    pre_w_yr = int(getattr(cur_sys, "solar_weather_year", 2025) or 2025)
                    pre_yr_idx = pre_yr_opts.index(pre_w_yr) if pre_w_yr in pre_yr_opts else 0
                    pre_yr_choice = st.selectbox(
                        "Year",
                        options=pre_yr_opts,
                        index=pre_yr_idx,
                        key="comb_solar_pre_weather_year_sel",
                    )
                with pbtn:
                    st.write("")
                    pre_loc_submitted = st.form_submit_button(
                        "Apply Location",
                        use_container_width=True,
                    )

            if pre_loc_submitted:
                _handle_solar_location_submit(
                    cur_sys=cur_sys,
                    search_query=pre_search_query,
                    preset_choice=pre_preset_choice,
                    lat_input=pre_lat_in,
                    lon_input=pre_lon_in,
                    weather_src_choice=pre_ws_choice,
                    weather_year_choice=pre_yr_choice,
                    curr_lat=pre_lat,
                    curr_lon=pre_lon,
                    ann_kwh=ann_kwh,
                    compute_yield=False,
                )
                st.rerun()

            pre_matches = st.session_state.get("comb_solar_search_matches", [])
            if isinstance(pre_matches, list) and len(pre_matches) > 1:
                pre_match_labels = [
                    f"{m.get('display_name', m.get('name', 'Place'))} ({float(m['lat']):.4f}°, {float(m['lon']):.4f}°)"
                    for m in pre_matches
                ]
                pre_match_idx = 0
                for idx_m, m_item in enumerate(pre_matches):
                    if (
                        abs(float(m_item["lat"]) - pre_lat) < 1e-4
                        and abs(float(m_item["lon"]) - pre_lon) < 1e-4
                    ):
                        pre_match_idx = idx_m
                        break
                pm_c1, pm_c2 = st.columns([3.0, 1.0])
                with pm_c1:
                    pre_picked_label = st.selectbox(
                        "Multiple matching places found — select the right one:",
                        options=pre_match_labels,
                        index=pre_match_idx,
                        key="comb_solar_pre_match_pick_sel",
                    )
                with pm_c2:
                    st.write("")
                    if st.button("Use Selected Location", use_container_width=True, key="comb_solar_pre_match_apply_btn"):
                        p_idx = pre_match_labels.index(pre_picked_label)
                        chosen_pm = pre_matches[p_idx]
                        st.session_state["comb_solar_lat"] = float(chosen_pm["lat"])
                        st.session_state["comb_solar_lon"] = float(chosen_pm["lon"])
                        st.session_state["comb_solar_site_name"] = chosen_pm["display_name"]
                        st.session_state["comb_solar_preset_choice"] = "Custom GPS Coordinates"
                        cur_sys.latitude = float(chosen_pm["lat"])
                        cur_sys.longitude = float(chosen_pm["lon"])
                        st.session_state["comb_pending_solar_loc_sync"] = {
                            "comb_solar_preset_select": "Custom GPS Coordinates",
                        }
                        st.rerun()
        return

    with st.container(border=True):
        st.markdown("##### :material/solar_power: Solar Settings")

        pending_loc_sync = st.session_state.pop("comb_pending_solar_loc_sync", None)
        if isinstance(pending_loc_sync, dict):
            for sk, sv in pending_loc_sync.items():
                st.session_state[sk] = sv

        curr_lat = float(st.session_state.get("comb_solar_lat", 52.3676))
        curr_lon = float(st.session_state.get("comb_solar_lon", 4.9041))

        # 1. Location: City Search, Presets & Manual GPS Coordinates (Default: Amsterdam)
        with st.form("comb_solar_location_form"):
            loc_c1, loc_c2 = st.columns(2)
            with loc_c1:
                search_query = st.text_input(
                    "City Search",
                    value=st.session_state.get("comb_solar_search_input", ""),
                    placeholder="Type city (e.g. Amsterdam, Berlin, Madrid)...",
                    disabled=not is_active,
                    key="comb_solar_search_input",
                )
            with loc_c2:
                preset_options = list(SOLAR_SITE_PRESETS.keys()) + ["Custom GPS Coordinates"]
                curr_preset = st.session_state.get("comb_solar_preset_choice", "Amsterdam (Default GPS)")
                preset_idx = preset_options.index(curr_preset) if curr_preset in preset_options else 0
                preset_choice = st.selectbox(
                    "Location Presets (Default: Amsterdam)",
                    options=preset_options,
                    index=preset_idx,
                    disabled=not is_active,
                    key="comb_solar_preset_select",
                )

            gps_c1, gps_c2, ws_c1, ws_c2, loc_btn = st.columns([1.0, 1.0, 1.5, 0.75, 0.95])
            with gps_c1:
                lat_input = st.number_input(
                    "Latitude (°N)",
                    min_value=-90.0,
                    max_value=90.0,
                    value=curr_lat,
                    step=0.01,
                    format="%.4f",
                    disabled=not is_active,
                )
            with gps_c2:
                lon_input = st.number_input(
                    "Longitude (°E)",
                    min_value=-180.0,
                    max_value=180.0,
                    value=curr_lon,
                    step=0.01,
                    format="%.4f",
                    disabled=not is_active,
                )
            with ws_c1:
                ws_opts = ["Specific Year (Solar Data)", "Typical Year (PVGIS TMY)"]
                cur_w_mode = str(getattr(cur_sys, "solar_weather_mode", "single_year") or "single_year")
                ws_idx = 0 if cur_w_mode == "single_year" else 1
                weather_src_choice = st.selectbox(
                    "Weather Data Source",
                    options=ws_opts,
                    index=ws_idx,
                    disabled=not is_active,
                    key="comb_solar_weather_mode_sel",
                    help="Specific Year uses actual historical weather for the selected year (good for checking against real meter data). TMY uses a multi-year typical average.",
                )
            with ws_c2:
                yr_opts = [2025, 2024, 2023, 2022, 2021, 2020]
                cur_w_yr = int(getattr(cur_sys, "solar_weather_year", 2025) or 2025)
                yr_idx = yr_opts.index(cur_w_yr) if cur_w_yr in yr_opts else 0
                weather_year_choice = st.selectbox(
                    "Year",
                    options=yr_opts,
                    index=yr_idx,
                    disabled=not is_active,
                    key="comb_solar_weather_year_sel",
                    help="Calendar year used when Specific Year (Solar Data) is active.",
                )
            with loc_btn:
                st.write("")
                loc_submitted = st.form_submit_button(
                    "Apply Location",
                    use_container_width=True,
                    disabled=not is_active,
                )

        if loc_submitted:
            _handle_solar_location_submit(
                cur_sys=cur_sys,
                search_query=search_query,
                preset_choice=preset_choice,
                lat_input=lat_input,
                lon_input=lon_input,
                weather_src_choice=weather_src_choice,
                weather_year_choice=weather_year_choice,
                curr_lat=curr_lat,
                curr_lon=curr_lon,
                ann_kwh=ann_kwh,
                compute_yield=True,
            )
            st.rerun()

        eff_lat = float(st.session_state.get("comb_solar_lat", 52.3676))
        eff_lon = float(st.session_state.get("comb_solar_lon", 4.9041))
        eff_w_mode = str(getattr(cur_sys, "solar_weather_mode", "single_year") or "single_year")
        eff_w_year = int(getattr(cur_sys, "solar_weather_year", 2025) or 2025)

        search_matches = st.session_state.get("comb_solar_search_matches", [])
        if is_active and isinstance(search_matches, list) and len(search_matches) > 1:
            match_labels = [
                f"{m.get('display_name', m.get('name', 'Place'))} ({float(m['lat']):.4f}°, {float(m['lon']):.4f}°)"
                for m in search_matches
            ]
            cur_match_idx = 0
            for idx_m, m_item in enumerate(search_matches):
                if (
                    abs(float(m_item["lat"]) - eff_lat) < 1e-4
                    and abs(float(m_item["lon"]) - eff_lon) < 1e-4
                ):
                    cur_match_idx = idx_m
                    break
            m_c1, m_c2 = st.columns([3.0, 1.0])
            with m_c1:
                picked_label = st.selectbox(
                    "Multiple matching places found — select the right one:",
                    options=match_labels,
                    index=cur_match_idx,
                    key="comb_solar_match_pick_sel",
                )
            with m_c2:
                st.write("")
                if st.button("Use Selected Location", use_container_width=True, key="comb_solar_match_apply_btn"):
                    picked_idx = match_labels.index(picked_label)
                    chosen_m = search_matches[picked_idx]
                    st.session_state["comb_solar_lat"] = float(chosen_m["lat"])
                    st.session_state["comb_solar_lon"] = float(chosen_m["lon"])
                    st.session_state["comb_solar_site_name"] = chosen_m["display_name"]
                    st.session_state["comb_solar_preset_choice"] = "Custom GPS Coordinates"
                    st.session_state["comb_pending_solar_loc_sync"] = {
                        "comb_solar_preset_select": "Custom GPS Coordinates",
                    }
                    _, m_spec_y, _ = get_unit_solar_generation_profile(
                        latitude=float(chosen_m["lat"]),
                        longitude=float(chosen_m["lon"]),
                        tilt_deg=float(cur_sys.tilt_deg),
                        azimuth_deg=180.0 if float(chosen_m["lat"]) >= 0.0 else 0.0,
                        dc_ac_ratio=float(cur_sys.dc_ac_ratio),
                        weather_mode=eff_w_mode,
                        selected_year=eff_w_year,
                        technology_preset=str(getattr(cur_sys, "solar_technology", "TOPCon") or "TOPCon"),
                        temp_coefficient_pct_c=getattr(cur_sys, "solar_temp_coeff_pct_c", None),
                    )
                    m_kwp, m_share, m_cnt = compute_synced_solar_triple(
                        sizing_method=cur_sys.solar_sizing_method,
                        direct_kwp=float(cur_sys.solar_kwp),
                        target_share_pct=float(cur_sys.target_consumption_share_pct),
                        panel_count=int(getattr(cur_sys, "solar_panel_count", 333)),
                        panel_wp=float(cur_sys.panel_wp),
                        annual_consumption_kwh=ann_kwh,
                        specific_yield_kwh_per_kwp=m_spec_y,
                        inverter_efficiency_pct=float(cur_sys.inverter_efficiency_pct),
                    )
                    cur_sys.solar_kwp = float(m_kwp)
                    cur_sys.target_consumption_share_pct = float(m_share)
                    cur_sys.solar_panel_count = int(m_cnt)
                    st.session_state["comb_pending_solar_widget_sync"] = {
                        "comb_solar_target_share_num": float(m_share),
                        "comb_solar_direct_kwp_num": float(m_kwp),
                        "comb_solar_panel_count_num": int(m_cnt),
                    }
                    st.session_state.pop("comb_cached_excel_bytes", None)
                    st.rerun()
        eff_sol_tech = str(getattr(cur_sys, "solar_technology", "TOPCon") or "TOPCon")
        eff_sol_tc = float(getattr(cur_sys, "solar_temp_coeff_pct_c", -0.29))
        unit_sol_arr, annual_spec_yield, solar_src_label = get_unit_solar_generation_profile(
            latitude=eff_lat,
            longitude=eff_lon,
            tilt_deg=float(cur_sys.tilt_deg),
            azimuth_deg=180.0 if eff_lat >= 0.0 else 0.0,
            dc_ac_ratio=cur_sys.dc_ac_ratio,
            weather_mode=eff_w_mode,
            selected_year=eff_w_year,
            technology_preset=eff_sol_tech,
            temp_coefficient_pct_c=eff_sol_tc,
        )
        sliced_sol_u = slice_unit_solar_to_timestamps(unit_sol_arr, act_sol_ts, len(act_sol_ts))
        spec_yield = (
            max(1.0, float(sum(sliced_sol_u) * 0.25))
            if (not is_full_yr_sol and len(act_sol_ts) > 0)
            else annual_spec_yield
        )
        site_disp = st.session_state.get("comb_solar_site_name", "Amsterdam, Netherlands")
        yield_note = (
            f"Specific Yield: **{spec_yield:,.0f} kWh/kWp/year**"
            if is_full_yr_sol
            else f"Period Yield ({rec_days_sol:.0f}d): **{spec_yield:,.0f} kWh/kWp** (Annual ref: {annual_spec_yield:,.0f} kWh/kWp/yr)"
        )
        st.caption(
            f"Data source: **{solar_src_label}** | Location: **{site_disp}** "
            f"(`{eff_lat:.4f}°N, {eff_lon:.4f}°E`) | {yield_note}"
        )

        with st.expander("Location Map & Pin Selection", expanded=False, icon=":material/map:"):
            if st.checkbox(
                "Load Interactive Map",
                value=False,
                key="comb_solar_load_map_chk",
            ):
                _render_solar_map_fragment(
                    eff_lat=eff_lat,
                    eff_lon=eff_lon,
                    site_disp=site_disp,
                    is_active=is_active,
                )

        st.markdown("---")

        # 2. Dual Sizing & Manual Input (clean 3-column st.form: Sizing | Panel Technology | Inverter & Apply)
        if cur_sys.solar_sizing_method == "target_share_pct":
            preview_kwp = round((ann_kwh * (float(cur_sys.target_consumption_share_pct) / 100.0)) / max(100.0, spec_yield), 1)
        elif cur_sys.solar_sizing_method == "panel_count":
            preview_kwp = round((max(1, int(getattr(cur_sys, "solar_panel_count", 333))) * float(cur_sys.panel_wp)) / 1000.0, 1)
        else:
            preview_kwp = round(float(cur_sys.solar_kwp), 1)
        auto_inv_kw = round(preview_kwp / max(1.0, cur_sys.dc_ac_ratio), 1)

        pending_sol_sync = st.session_state.pop("comb_pending_solar_widget_sync", None)
        if isinstance(pending_sol_sync, dict):
            for sk, sv in pending_sol_sync.items():
                st.session_state[sk] = sv

        sizing_mode_options = ["% of Annual Consumption", "Direct Size (kWp)", "Panel Count (#)"]
        mode_to_idx = {"target_share_pct": 0, "direct_kwp": 1, "panel_count": 2}
        tech_options = get_solar_technology_options()
        cur_tech_idx = tech_options.index(eff_sol_tech) if eff_sol_tech in tech_options else 0
        cur_tech_spec = get_solar_technology_spec(eff_sol_tech)

        with st.form("comb_solar_form"):
            sz_c1, sz_c2, sz_c3 = st.columns(3)
            with sz_c1:
                st.markdown("**1. Array Sizing**")
                sizing_mode_label = st.radio(
                    "Sizing Mode",
                    options=sizing_mode_options,
                    index=mode_to_idx.get(cur_sys.solar_sizing_method, 0),
                    disabled=not is_active,
                    key="comb_solar_sizing_radio",
                    help="Choose whether to size by % of annual electricity demand, direct kWp capacity, or exact number of solar panels.",
                )
                raw_share = float(cur_sys.target_consumption_share_pct)
                safe_share = min(1000.0, max(0.1, raw_share))
                target_share_val = st.number_input(
                    "Share of Consumption (%)",
                    min_value=0.1,
                    max_value=1000.0,
                    value=safe_share,
                    step=5.0,
                    disabled=not is_active,
                    key="comb_solar_target_share_num",
                    help="Used when Sizing Mode = '% of Annual Consumption'. Synced automatically when changing kWp or panel count.",
                )
                raw_solar_kwp = float(cur_sys.solar_kwp)
                max_solar_kwp = max(100000.0, raw_solar_kwp * 2)
                safe_solar_kwp = min(max_solar_kwp, max(0.1, raw_solar_kwp))
                direct_kwp_val = st.number_input(
                    "Direct Size (kWp)",
                    min_value=0.1,
                    max_value=max_solar_kwp,
                    value=safe_solar_kwp,
                    step=10.0,
                    disabled=not is_active,
                    key="comb_solar_direct_kwp_num",
                    help="Used when Sizing Mode = 'Direct Size (kWp)'. Synced automatically from % share or panel count.",
                )
                raw_p_cnt = int(getattr(cur_sys, "solar_panel_count", max(1, int(round(preview_kwp * 1000.0 / max(100.0, float(cur_sys.panel_wp)))))))
                max_p_cnt = max(500000, raw_p_cnt * 2)
                panel_count_val = st.number_input(
                    "Number of Panels (#)",
                    min_value=1,
                    max_value=max_p_cnt,
                    value=min(max_p_cnt, max(1, raw_p_cnt)),
                    step=10,
                    disabled=not is_active,
                    key="comb_solar_panel_count_num",
                    help="Used when Sizing Mode = 'Panel Count (#)': Installed kWp = Panels × Panel Power (Wp) / 1,000.",
                )

            with sz_c2:
                st.markdown("**2. Panel Technology**")
                panel_type_val = st.selectbox(
                    "Panel Type",
                    options=tech_options,
                    index=cur_tech_idx,
                    disabled=not is_active,
                    key="comb_solar_tech_select",
                    help="Select a generic cell technology preset (auto-updates Wp and temperature loss coefficient) or choose Custom.",
                )
                panel_wp_val = st.number_input(
                    "Panel Power (Wp)",
                    min_value=100.0,
                    max_value=1000.0,
                    value=min(1000.0, max(100.0, float(cur_sys.panel_wp))),
                    step=5.0,
                    disabled=not is_active,
                    key="comb_solar_panel_wp_num",
                    help="Rated DC wattage per module (Wp). Selecting a preset fills its standard Wp; editing switches to Custom.",
                )
                temp_coeff_val = st.number_input(
                    "Temp. Coefficient (%/°C)",
                    min_value=-0.80,
                    max_value=0.0,
                    value=min(0.0, max(-0.80, float(eff_sol_tc))),
                    step=0.01,
                    format="%.2f",
                    disabled=not is_active,
                    key="comb_solar_temp_coeff_num",
                    help="Power loss per °C cell temperature above 25°C (e.g. -0.29%/°C for TOPCon, -0.25%/°C assignment baseline).",
                )
                st.caption(
                    f"Active aging ref: **{float(getattr(cur_sys, 'solar_annual_deg_pct', cur_tech_spec.annual_deg_pct)):.2f}%/yr** | "
                    f"{cur_tech_spec.description}"
                )

            with sz_c3:
                st.markdown("**3. Inverter & Apply**")
                disable_inv_val = st.checkbox(
                    "Disable Inverter AC Limit (100% Unclipped Output)",
                    value=bool(getattr(cur_sys, "disable_solar_inverter_limit", False)),
                    disabled=not is_active,
                    key="comb_solar_disable_inv_limit_chk",
                    help="When enabled, no AC ceiling is applied so 100% of solar potential is usable without clipping.",
                )
                raw_inv_ac = max(0.0, float(cur_sys.inverter_ac_limit_kw))
                max_inv_ac = max(100000.0, raw_inv_ac * 2, auto_inv_kw * 2)
                safe_inv_ac = min(max_inv_ac, max(0.0, raw_inv_ac))
                inv_ac_limit_val = st.number_input(
                    "Inverter AC Limit (kW, 0 = Auto)",
                    min_value=0.0,
                    max_value=max_inv_ac,
                    value=safe_inv_ac,
                    step=10.0,
                    disabled=(not is_active) or disable_inv_val,
                    key="comb_solar_inv_ac_limit_num",
                    help="Maximum power the inverter can feed into your site (0 = auto-sized).",
                )
                if not disable_inv_val and raw_inv_ac <= 0.0:
                    st.caption(f"Auto-sized when 0: **{auto_inv_kw:,.1f} kW AC** (DC/AC {cur_sys.dc_ac_ratio:.2f})")
                inv_eff_val = st.slider(
                    "Inverter Efficiency (%)",
                    min_value=85,
                    max_value=100,
                    value=int(round(cur_sys.inverter_efficiency_pct)),
                    step=1,
                    disabled=not is_active,
                    key="comb_solar_inv_eff_num",
                )
                st.write("")
                sol_submitted = st.form_submit_button(
                    "Update Solar Settings & Run Simulation",
                    icon=":material/refresh:",
                    type="primary",
                    use_container_width=True,
                    disabled=not is_active,
                )

        if sol_submitted:
            label_to_method = {
                "% of Annual Consumption": "target_share_pct",
                "Direct Size (kWp)": "direct_kwp",
                "Panel Count (#)": "panel_count",
            }
            sizing_method_key = label_to_method.get(sizing_mode_label, "target_share_pct")

            # Resolve Panel Technology preset vs. manual Custom override
            chosen_tech = str(panel_type_val or eff_sol_tech)
            wp_unchanged = abs(float(panel_wp_val) - float(cur_sys.panel_wp)) < 1e-3
            tc_unchanged = abs(float(temp_coeff_val) - eff_sol_tc) < 1e-4
            if chosen_tech != eff_sol_tech and chosen_tech != CUSTOM_TECH_KEY and wp_unchanged and tc_unchanged:
                t_spec = get_solar_technology_spec(chosen_tech)
                final_tech = chosen_tech
                final_wp = float(t_spec.panel_wp)
                final_tc = float(t_spec.temp_coeff_pct_c)
                final_deg = float(t_spec.annual_deg_pct)
            elif chosen_tech != CUSTOM_TECH_KEY:
                t_spec = get_solar_technology_spec(chosen_tech)
                if abs(float(panel_wp_val) - float(t_spec.panel_wp)) > 0.1 or abs(float(temp_coeff_val) - float(t_spec.temp_coeff_pct_c)) > 0.005:
                    final_tech = CUSTOM_TECH_KEY
                    final_wp = float(panel_wp_val)
                    final_tc = float(temp_coeff_val)
                    final_deg = float(getattr(cur_sys, "solar_annual_deg_pct", 0.40))
                else:
                    final_tech = chosen_tech
                    final_wp = float(t_spec.panel_wp)
                    final_tc = float(t_spec.temp_coeff_pct_c)
                    final_deg = float(t_spec.annual_deg_pct)
            else:
                final_tech = CUSTOM_TECH_KEY
                final_wp = float(panel_wp_val)
                final_tc = float(temp_coeff_val)
                final_deg = float(getattr(cur_sys, "solar_annual_deg_pct", 0.40))

            # Re-fetch unit solar profile if panel technology / temp coeff changed
            eff_spec_for_sync = spec_yield
            if final_tech != eff_sol_tech or abs(final_tc - eff_sol_tc) > 1e-4:
                new_u, new_ann_sy, _ = get_unit_solar_generation_profile(
                    latitude=eff_lat,
                    longitude=eff_lon,
                    tilt_deg=float(cur_sys.tilt_deg),
                    azimuth_deg=180.0 if eff_lat >= 0.0 else 0.0,
                    dc_ac_ratio=cur_sys.dc_ac_ratio,
                    weather_mode=eff_w_mode,
                    selected_year=eff_w_year,
                    technology_preset=final_tech,
                    temp_coefficient_pct_c=final_tc,
                )
                new_sl = slice_unit_solar_to_timestamps(new_u, act_sol_ts, len(act_sol_ts))
                eff_spec_for_sync = max(1.0, float(sum(new_sl) * 0.25)) if (not is_full_yr_sol and len(act_sol_ts) > 0) else new_ann_sy

            synced_kwp, synced_share, synced_cnt = compute_synced_solar_triple(
                sizing_method=sizing_method_key,
                direct_kwp=float(direct_kwp_val),
                target_share_pct=float(target_share_val),
                panel_count=int(panel_count_val),
                panel_wp=final_wp,
                annual_consumption_kwh=ann_kwh,
                specific_yield_kwh_per_kwp=eff_spec_for_sync,
                inverter_efficiency_pct=float(inv_eff_val),
            )
            cur_sys.solar_sizing_method = sizing_method_key
            cur_sys.solar_kwp = float(synced_kwp)
            cur_sys.target_consumption_share_pct = float(synced_share)
            cur_sys.solar_panel_count = int(synced_cnt)
            cur_sys.solar_technology = final_tech
            cur_sys.panel_wp = float(final_wp)
            cur_sys.solar_temp_coeff_pct_c = float(final_tc)
            cur_sys.solar_annual_deg_pct = float(final_deg)
            cur_sys.disable_solar_inverter_limit = bool(disable_inv_val)
            cur_sys.inverter_ac_limit_kw = float(inv_ac_limit_val)
            cur_sys.inverter_efficiency_pct = float(inv_eff_val)
            st.session_state["comb_pending_solar_widget_sync"] = {
                "comb_solar_target_share_num": float(synced_share),
                "comb_solar_direct_kwp_num": float(synced_kwp),
                "comb_solar_panel_count_num": int(synced_cnt),
                "comb_solar_tech_select": final_tech,
                "comb_solar_panel_wp_num": float(final_wp),
                "comb_solar_temp_coeff_num": float(final_tc),
            }
            st.session_state.pop("comb_cached_excel_bytes", None)
            st.rerun()

        cur_sys.latitude = eff_lat
        cur_sys.longitude = eff_lon

        solar_deriv = derive_solar_sizing_and_formula(
            annual_consumption_kwh=ann_kwh,
            specific_yield_kwh_per_kwp=spec_yield,
            sizing_method=cur_sys.solar_sizing_method,
            direct_kwp=float(cur_sys.solar_kwp),
            target_share_pct=float(cur_sys.target_consumption_share_pct),
            panel_wp=cur_sys.panel_wp,
            dc_ac_ratio=cur_sys.dc_ac_ratio,
            enable_solar=True,
            inverter_ac_limit_kw=float(cur_sys.inverter_ac_limit_kw),
            inverter_efficiency_pct=float(cur_sys.inverter_efficiency_pct),
            data_source_label=solar_src_label,
            disable_inverter_limit=bool(getattr(cur_sys, "disable_solar_inverter_limit", False)),
            panel_count_direct=getattr(cur_sys, "solar_panel_count", None),
        )

        with st.expander("Your Solar System at a Glance", expanded=True, icon=":material/calculate:"):
            dc_ac_actual = (
                (solar_deriv.installed_kwp / solar_deriv.inverter_ac_kw)
                if solar_deriv.inverter_ac_kw > 0.0
                else float(cur_sys.dc_ac_ratio)
            )
            w_mode_short = (
                f"Solar Data {eff_w_year}"
                if eff_w_mode == "single_year"
                else "PVGIS TMY (Multi-Year Typical)"
            )
            summary_rows_html = "".join(
                f'<tr style="border-bottom:1px solid #1e293b;">'
                f'<td style="padding:8px 12px; color:#cbd5e1; font-weight:600;">{item}</td>'
                f'<td style="padding:8px 12px; color:#f8fafc; font-weight:700; text-align:right;">{val}</td>'
                f'<td style="padding:8px 12px; color:#94a3b8; font-size:0.86rem;">{note}</td>'
                f'</tr>'
                for item, val, note in [
                    (
                        "Weather Data Source",
                        w_mode_short,
                        solar_src_label,
                    ),
                    (
                        "System Size",
                        f"{fmt_num(solar_deriv.installed_kwp, 1)} kWp",
                        f"{fmt_num(solar_deriv.panel_count, 0)} panels ({fmt_num(solar_deriv.panel_wp, 0)} Wp, {eff_sol_tech}, {eff_sol_tc:+.2f}%/°C)",
                    ),
                    (
                        "Sun at Your Location",
                        f"{fmt_num(solar_deriv.specific_yield_kwh_per_kwp, 0)} kWh / kWp / yr",
                        f"Expected yearly output per installed kWp in {site_disp}",
                    ),
                    (
                        "Expected Yearly Production",
                        f"{fmt_num(solar_deriv.expected_annual_yield_kwh, 0)} kWh / yr",
                        f"{fmt_num(solar_deriv.installed_kwp, 1)} kWp &times; {fmt_num(solar_deriv.specific_yield_kwh_per_kwp, 0)} kWh/kWp (at {fmt_num(solar_deriv.inverter_efficiency_pct, 0)}% inverter efficiency)",
                    ),
                    (
                        "Annual Production vs. Demand",
                        f"{fmt_num(solar_deriv.effective_share_pct, 1)}%",
                        (
                            f"Yearly PV production equals {fmt_num(solar_deriv.effective_share_pct, 1)}% of your {fmt_num(ann_kwh, 0)} kWh/yr annual demand (total yearly ratio, not direct coverage &mdash; midday surplus is exported unless stored)."
                            if ann_kwh > 0.0
                            else "Upload or select a consumption profile to compare yearly PV production against annual demand."
                        ),
                    ),
                    (
                        "Inverter Size",
                        (
                            f"{fmt_num(solar_deriv.inverter_ac_kw, 1)} kW AC"
                            if solar_deriv.inverter_ac_kw > 0.0
                            else "No AC Limit (Unclipped)"
                        ),
                        (
                            f"DC/AC ratio {fmt_num(dc_ac_actual, 2)} &middot; {fmt_num(solar_deriv.inverter_efficiency_pct, 0)}% efficiency"
                            if solar_deriv.inverter_ac_kw > 0.0
                            else f"100% of solar potential usable (AC clipping disabled) &middot; {fmt_num(solar_deriv.inverter_efficiency_pct, 0)}% efficiency"
                        ),
                    ),
                ]
            )
            table_html = (
                '<div style="border-radius:8px; border:1px solid #334155; overflow:hidden; margin-bottom:10px;">'
                '<table style="width:100%; border-collapse:collapse; font-family:-apple-system, BlinkMacSystemFont, sans-serif;">'
                '<thead><tr style="background-color:#090d16; border-bottom:1px solid #475569; color:#94a3b8; font-size:0.72rem; text-transform:uppercase; letter-spacing:0.04em;">'
                '<th style="padding:8px 12px; text-align:left;">Setting / Result</th>'
                '<th style="padding:8px 12px; text-align:right;">Value</th>'
                '<th style="padding:8px 12px; text-align:left;">What This Means</th>'
                '</tr></thead>'
                f'<tbody style="background-color:#0f172a;">{summary_rows_html}</tbody>'
                '</table>'
                '</div>'
            )
            st.markdown(table_html, unsafe_allow_html=True)

            st.caption(
                "Yearly production is not the same as power used directly on site — sunny midday surplus is fed into the grid "
                "unless a battery stores it. Inspect pure PV output in **Solar Production** below or compare against load in the **Power Flow** chart."
            )

            if ann_kwh > 0.0 and solar_deriv.effective_share_pct > 100.0:
                st.warning(
                    "This system produces more energy over the year than your site consumes. "
                    "Extra midday energy will mostly be fed into the grid unless stored.",
                    icon=":material/info:",
                )
            if solar_deriv.installed_kwp > 0.0 and solar_deriv.inverter_ac_kw < solar_deriv.installed_kwp * 0.5:
                st.warning(
                    "The inverter limit is less than half of the panel size, so sunny midday peaks will be cut back.",
                    icon=":material/warning:",
                )

        with st.expander("Solar Production", expanded=False, icon=":material/solar_power:"):
            if st.checkbox(
                "Load Solar Production Chart & Daily Log",
                value=False,
                key="comb_solar_load_prod_chart_chk",
            ):
                cur_dispatch_fp = (
                    _load_fingerprint(load_series),
                    _physical_sys_tuple(cur_sys),
                    _rules_tuple(st.session_state["comb_rules_cfg"]),
                )
                _render_solar_production_fragment(
                    timestamps=act_sol_ts,
                    cur_sys=cur_sys,
                    solar_deriv=solar_deriv,
                    is_active=is_active,
                    dispatch_fp=cur_dispatch_fp,
                )
            else:
                st.caption(
                    "Enable this option to generate the PV yield summary, production chart, and daily log."
                )

        with st.expander("How Solar Sizing, Panel Technology & Weather Data Work", expanded=False, icon=":material/help_outline:"):
            st.markdown(
                f"""
**1. Sizing Modes (`% of Annual Consumption` vs. `Direct Size (kWp)` vs. `Panel Count (#)`)**  
- **% of Annual Consumption:** Scales the array so expected yearly production matches that share of annual demand (`{ann_kwh:,.0f} kWh/yr`): `Required kWp = (Annual kWh × Target Share %) / Specific Yield ({spec_yield:,.0f} kWh/kWp/yr)`.  
- **Direct Size (kWp):** Sets total DC capacity directly and computes the matching panel count and annual consumption share.  
- **Panel Count (#):** Sizes directly from module count and panel wattage: `Installed kWp = (Number of Panels × Panel Power Wp) / 1,000`.

**2. How Panel Technology Affects the Simulation (`{eff_sol_tech}`)**  
Every 15-minute step computes cell temperature from ambient air temperature and tilted plane-of-array irradiance (`T_cell = T_amb + G_POA × (NMOT - 20) / 800`), then applies thermal derating above 25°C using the selected panel's temperature coefficient (`{eff_sol_tc:+.2f}%/°C`):  
`f_temp = 1.0 - max(0, T_cell - 25°C) × |γ| / 100` (assignment baseline `-0.25%/°C`, customizable via **Custom**).  
The technology registry is modular — new module types can be added as single entries without changing simulation logic.

**3. Why 100% Annual Solar Does Not Mean 100% Direct Self-Consumption**  
Solar irradiance peaks around midday and in summer, whereas site demand also occurs at night and in winter. Excess daytime PV exports to the grid unless stored in a battery.

**4. Weather Data Basis (Specific Year vs. Typical Meteorological Year — TMY)**  
Switch between historical **Open-Meteo** calendar years (`{eff_w_year}`) or multi-year **EU PVGIS (ERA5) TMY** for your GPS pin (`{eff_lat:.4f}°N, {eff_lon:.4f}°E`).
                """.strip()
            )
            st.dataframe(build_solar_technology_comparison_df(), use_container_width=True, hide_index=True)
