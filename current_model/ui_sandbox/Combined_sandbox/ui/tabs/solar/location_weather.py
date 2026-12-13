"""
Solar location search, site presets, GPS/weather selectors, and map pin section
(`ui_sandbox/Combined_sandbox/ui/tabs/solar/location_weather.py`).
"""

import streamlit as st

try:
    from core.solar_engine import search_locations_open_meteo
except ImportError:
    from current_model.core.solar_engine import search_locations_open_meteo

from ....domain.models import CombinedSystemConfig
from ....domain.presets import SOLAR_SITE_PRESETS
from ....simulation.solar.profile import (
    get_unit_solar_generation_profile,
    slice_unit_solar_to_timestamps,
)
from ....state import compute_synced_solar_triple
from .production import _render_solar_map_fragment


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


def _render_search_disambiguator(
    *,
    cur_sys: CombinedSystemConfig,
    ref_lat: float,
    ref_lon: float,
    ann_kwh: float,
    sel_key: str,
    btn_key: str,
    compute_yield: bool,
) -> None:
    """Renders multi-match geocoding selector when city search returns multiple hits."""
    matches = st.session_state.get("comb_solar_search_matches", [])
    if not (isinstance(matches, list) and len(matches) > 1):
        return
    match_labels = [
        f"{m.get('display_name', m.get('name', 'Place'))} ({float(m['lat']):.4f}°, {float(m['lon']):.4f}°)"
        for m in matches
    ]
    cur_match_idx = 0
    for idx_m, m_item in enumerate(matches):
        if abs(float(m_item["lat"]) - ref_lat) < 1e-4 and abs(float(m_item["lon"]) - ref_lon) < 1e-4:
            cur_match_idx = idx_m
            break
    m_c1, m_c2 = st.columns([3.0, 1.0])
    with m_c1:
        picked_label = st.selectbox(
            "Multiple matching places found — select the right one:",
            options=match_labels,
            index=cur_match_idx,
            key=sel_key,
        )
    with m_c2:
        st.write("")
        if st.button("Use Selected Location", use_container_width=True, key=btn_key):
            chosen_m = matches[match_labels.index(picked_label)]
            c_lat, c_lon = float(chosen_m["lat"]), float(chosen_m["lon"])
            st.session_state["comb_solar_lat"] = c_lat
            st.session_state["comb_solar_lon"] = c_lon
            st.session_state["comb_solar_site_name"] = chosen_m["display_name"]
            st.session_state["comb_solar_preset_choice"] = "Custom GPS Coordinates"
            cur_sys.latitude = c_lat
            cur_sys.longitude = c_lon
            st.session_state["comb_pending_solar_loc_sync"] = {
                "comb_solar_preset_select": "Custom GPS Coordinates",
            }
            if compute_yield:
                _, m_spec_y, _ = get_unit_solar_generation_profile(
                    latitude=c_lat,
                    longitude=c_lon,
                    tilt_deg=float(cur_sys.tilt_deg),
                    azimuth_deg=180.0 if c_lat >= 0.0 else 0.0,
                    dc_ac_ratio=float(cur_sys.dc_ac_ratio),
                    weather_mode=str(getattr(cur_sys, "solar_weather_mode", "single_year") or "single_year"),
                    selected_year=int(getattr(cur_sys, "solar_weather_year", 2025) or 2025),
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


def _render_solar_pre_location_form(cur_sys: CombinedSystemConfig, ann_kwh: float) -> None:
    """Renders the pre-activation location & weather form without triggering PVGIS fetches."""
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
                pre_lat_in = st.number_input("Latitude (°N)", min_value=-90.0, max_value=90.0, value=pre_lat, step=0.01, format="%.4f", key="comb_solar_pre_lat_num")
            with pg2:
                pre_lon_in = st.number_input("Longitude (°E)", min_value=-180.0, max_value=180.0, value=pre_lon, step=0.01, format="%.4f", key="comb_solar_pre_lon_num")
            with pw1:
                pre_ws_opts = ["Specific Year (Solar Data)", "Typical Year (PVGIS TMY)"]
                pre_w_mode = str(getattr(cur_sys, "solar_weather_mode", "single_year") or "single_year")
                pre_ws_choice = st.selectbox("Weather Data Source", options=pre_ws_opts, index=0 if pre_w_mode == "single_year" else 1, key="comb_solar_pre_weather_mode_sel")
            with pw2:
                pre_yr_opts = [2025, 2024, 2023, 2022, 2021, 2020]
                pre_w_yr = int(getattr(cur_sys, "solar_weather_year", 2025) or 2025)
                pre_yr_choice = st.selectbox("Year", options=pre_yr_opts, index=pre_yr_opts.index(pre_w_yr) if pre_w_yr in pre_yr_opts else 0, key="comb_solar_pre_weather_year_sel")
            with pbtn:
                st.write("")
                pre_loc_submitted = st.form_submit_button("Apply Location", use_container_width=True)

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

        _render_search_disambiguator(
            cur_sys=cur_sys,
            ref_lat=pre_lat,
            ref_lon=pre_lon,
            ann_kwh=ann_kwh,
            sel_key="comb_solar_pre_match_pick_sel",
            btn_key="comb_solar_pre_match_apply_btn",
            compute_yield=False,
        )


def _render_solar_location_and_map_section(
    cur_sys: CombinedSystemConfig,
    is_active: bool,
    ann_kwh: float,
    act_sol_ts,
    rec_days_sol: float,
    is_full_yr_sol: bool,
) -> tuple:
    """Renders active location/weather form, disambiguator, unit profile fetch, and map expander."""
    curr_lat = float(st.session_state.get("comb_solar_lat", 52.3676))
    curr_lon = float(st.session_state.get("comb_solar_lon", 4.9041))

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
            preset_choice = st.selectbox(
                "Location Presets (Default: Amsterdam)",
                options=preset_options,
                index=preset_options.index(curr_preset) if curr_preset in preset_options else 0,
                disabled=not is_active,
                key="comb_solar_preset_select",
            )

        gps_c1, gps_c2, ws_c1, ws_c2, loc_btn = st.columns([1.0, 1.0, 1.5, 0.75, 0.95])
        with gps_c1:
            lat_input = st.number_input("Latitude (°N)", min_value=-90.0, max_value=90.0, value=curr_lat, step=0.01, format="%.4f", disabled=not is_active)
        with gps_c2:
            lon_input = st.number_input("Longitude (°E)", min_value=-180.0, max_value=180.0, value=curr_lon, step=0.01, format="%.4f", disabled=not is_active)
        with ws_c1:
            ws_opts = ["Specific Year (Solar Data)", "Typical Year (PVGIS TMY)"]
            cur_w_mode = str(getattr(cur_sys, "solar_weather_mode", "single_year") or "single_year")
            weather_src_choice = st.selectbox(
                "Weather Data Source",
                options=ws_opts,
                index=0 if cur_w_mode == "single_year" else 1,
                disabled=not is_active,
                key="comb_solar_weather_mode_sel",
                help="Specific Year uses actual historical weather for the selected year (good for checking against real meter data). TMY uses a multi-year typical average.",
            )
        with ws_c2:
            yr_opts = [2025, 2024, 2023, 2022, 2021, 2020]
            cur_w_yr = int(getattr(cur_sys, "solar_weather_year", 2025) or 2025)
            weather_year_choice = st.selectbox(
                "Year",
                options=yr_opts,
                index=yr_opts.index(cur_w_yr) if cur_w_yr in yr_opts else 0,
                disabled=not is_active,
                key="comb_solar_weather_year_sel",
                help="Calendar year used when Specific Year (Solar Data) is active.",
            )
        with loc_btn:
            st.write("")
            loc_submitted = st.form_submit_button("Apply Location", use_container_width=True, disabled=not is_active)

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

    if is_active:
        _render_search_disambiguator(
            cur_sys=cur_sys,
            ref_lat=eff_lat,
            ref_lon=eff_lon,
            ann_kwh=ann_kwh,
            sel_key="comb_solar_match_pick_sel",
            btn_key="comb_solar_match_apply_btn",
            compute_yield=True,
        )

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
        if st.checkbox("Load Interactive Map", value=False, key="comb_solar_load_map_chk"):
            _render_solar_map_fragment(eff_lat=eff_lat, eff_lon=eff_lon, site_disp=site_disp, is_active=is_active)

    return eff_lat, eff_lon, eff_w_mode, eff_w_year, eff_sol_tech, eff_sol_tc, spec_yield, solar_src_label, site_disp
