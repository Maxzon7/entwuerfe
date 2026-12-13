"""
Solar PV tab orchestrator (`ui_sandbox/Combined_sandbox/ui/tabs/solar/view.py`).
"""

import streamlit as st

try:
    from ui_sandbox.Currentsituation_sandbox.engine.config_and_models import LoadSeries2025
except ImportError:
    from current_model.ui_sandbox.Currentsituation_sandbox.engine.config_and_models import LoadSeries2025

from ....domain.models import CombinedSystemConfig
from ....simulation.solar.sizing import derive_solar_sizing_and_formula
from ....state import _activate_module_callback, _extract_active_simulation_arrays
from .location_weather import (
    _render_solar_location_and_map_section,
    _render_solar_pre_location_form,
)
from .summary_and_help import _render_solar_summary_and_help
from .technical_form import _render_solar_technical_form


def render_subtab2_solar(load_series: LoadSeries2025) -> None:
    """
    Renders Subtab 2: Solar
      - 1-Click Activate button & pre-location form if inactive
      - Location (City search, Presets, Manual GPS & Interactive Map) + Weather Data Source
      - Dual Sizing (% of Annual Consumption / Direct Size kWp / Panel Count #) + Technology + Inverter
      - Live Summary Table, Standalone Solar Production & Explanations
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
        _render_solar_pre_location_form(cur_sys=cur_sys, ann_kwh=ann_kwh)
        return

    with st.container(border=True):
        st.markdown("##### :material/solar_power: Solar Settings")

        pending_loc_sync = st.session_state.pop("comb_pending_solar_loc_sync", None)
        if isinstance(pending_loc_sync, dict):
            for sk, sv in pending_loc_sync.items():
                st.session_state[sk] = sv

        (
            eff_lat,
            eff_lon,
            eff_w_mode,
            eff_w_year,
            eff_sol_tech,
            eff_sol_tc,
            spec_yield,
            solar_src_label,
            site_disp,
        ) = _render_solar_location_and_map_section(
            cur_sys=cur_sys,
            is_active=is_active,
            ann_kwh=ann_kwh,
            act_sol_ts=act_sol_ts,
            rec_days_sol=rec_days_sol,
            is_full_yr_sol=is_full_yr_sol,
        )

        st.markdown("---")

        _render_solar_technical_form(
            cur_sys=cur_sys,
            is_active=is_active,
            ann_kwh=ann_kwh,
            act_sol_ts=act_sol_ts,
            is_full_yr_sol=is_full_yr_sol,
            spec_yield=spec_yield,
            eff_lat=eff_lat,
            eff_lon=eff_lon,
            eff_w_mode=eff_w_mode,
            eff_w_year=eff_w_year,
            eff_sol_tech=eff_sol_tech,
            eff_sol_tc=eff_sol_tc,
        )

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

        _render_solar_summary_and_help(
            load_series=load_series,
            act_sol_ts=act_sol_ts,
            cur_sys=cur_sys,
            solar_deriv=solar_deriv,
            is_active=is_active,
            ann_kwh=ann_kwh,
            spec_yield=spec_yield,
            site_disp=site_disp,
            solar_src_label=solar_src_label,
            eff_sol_tech=eff_sol_tech,
            eff_sol_tc=eff_sol_tc,
            eff_w_mode=eff_w_mode,
            eff_w_year=eff_w_year,
            eff_lat=eff_lat,
            eff_lon=eff_lon,
        )
