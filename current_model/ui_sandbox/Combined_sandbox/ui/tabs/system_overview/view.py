"""
Subtab 5: System Mix & Operating Rules orchestrator
(`ui_sandbox/Combined_sandbox/ui/tabs/system_overview/view.py`).
"""

import copy
from typing import Optional
import numpy as np
import streamlit as st

try:
    from ui_sandbox.Currentsituation_sandbox.engine.config_and_models import LoadSeries2025
except ImportError:
    from current_model.ui_sandbox.Currentsituation_sandbox.engine.config_and_models import LoadSeries2025

from ....domain.models import CombinedSystemConfig, InteractionRulesConfig
from ....simulation.analysis import compute_system_utilization_diagnostics
from ....simulation.dispatch import simulate_combined_system_dispatch
from ....simulation.generator import compute_dual_generator_sizing
from ....simulation.solar import derive_solar_sizing_and_formula, get_unit_solar_generation_profile
from ....state import _get_active_load_series, _physical_sys_tuple
from .mix_planner import render_mix_preview_table, render_mix_quick_preset_buttons
from .mix_state_actions import (
    _apply_system_mix_to_state,
    _derive_effective_solar_share_pct,
    _ensure_live_sim_for_mix_tab,
)
from .utilization_overview import render_supply_mix_and_utilization_overview


def render_subtab5_interaction_rules(load_series: Optional[LoadSeries2025] = None) -> None:
    """
    Renders Subtab 5: System Mix & Rules Cockpit:
      - Section 1: Reusable Supply Mix Pie Chart & Component Utilization Check
      - Section 2: Direct 1-Click Right-Sizing & 4-Column System Mix Form (st.form("comb_system_mix_form"))
      - Section 3: Dispatch Interaction Rules (st.form("comb_rules_form"))
    """
    if load_series is None:
        load_series, _ = _get_active_load_series()

    cur_sys: CombinedSystemConfig = st.session_state["comb_system_cfg"]
    cur_rules: InteractionRulesConfig = st.session_state["comb_rules_cfg"]
    sim_res = _ensure_live_sim_for_mix_tab(load_series, cur_sys, cur_rules)
    diag = compute_system_utilization_diagnostics(sim_res)

    # SECTION 1: Where Your Electricity Comes From & How Much You Use It
    render_supply_mix_and_utilization_overview(sim_res, key_prefix="subtab5")

    # SECTION 2: Adjust System Mix (Right-Sizing)
    eff_sol_share_pct = _derive_effective_solar_share_pct(cur_sys, sim_res)
    eff_sol_slider_seed = int(round(np.clip(eff_sol_share_pct, 0.0, 150.0)))

    orig_peak = float(load_series.peak_demand_kw)
    max_gl = max(100000.0, orig_peak * 2.0, float(cur_sys.grid_limit_kw) * 2.0)
    max_bess_kwh = max(500000.0, float(cur_sys.battery_capacity_kwh) * 2.0)
    max_bess_kw = max(100000.0, float(cur_sys.battery_power_kw) * 2.0)
    max_gen_kw = max(100000.0, float(cur_sys.generator_rated_kw) * 2.0)

    sys_fp = _physical_sys_tuple(cur_sys)
    required_mix_keys = (
        "comb_mix_grid_limit_num",
        "comb_mix_solar_share_slider",
        "comb_mix_bess_kwh_num",
        "comb_mix_bess_kw_num",
        "comb_mix_gen_kw_num",
    )
    if st.session_state.get("comb_mix_synced_sys_fp") != sys_fp or any(
        k not in st.session_state for k in required_mix_keys
    ):
        st.session_state["comb_mix_grid_limit_num"] = float(
            np.clip(cur_sys.grid_limit_kw, 10.0, max_gl)
        )
        st.session_state["comb_mix_solar_share_slider"] = eff_sol_slider_seed
        st.session_state["comb_mix_bess_kwh_num"] = float(
            np.clip(cur_sys.battery_capacity_kwh if cur_sys.enable_battery else 0.0, 0.0, max_bess_kwh)
        )
        st.session_state["comb_mix_bess_kw_num"] = float(
            np.clip(cur_sys.battery_power_kw if cur_sys.enable_battery else 0.0, 0.0, max_bess_kw)
        )
        st.session_state["comb_mix_gen_kw_num"] = float(
            np.clip(cur_sys.generator_rated_kw if cur_sys.enable_generator else 0.0, 0.0, max_gen_kw)
        )
        st.session_state["comb_mix_synced_sys_fp"] = sys_fp
        st.session_state.pop("comb_mix_preview_bundle", None)

    with st.container(border=True):
        st.markdown("##### :material/tune: 2. Adjust System Mix (Right-Sizing)")
        st.caption(
            "Apply a direct 1-click size adjustment from the utilization check above, "
            "or tune Grid Limit, Solar, Battery, and Generator together below."
        )

        render_mix_quick_preset_buttons(
            load_series=load_series,
            cur_sys=cur_sys,
            cur_rules=cur_rules,
            sim_res=sim_res,
            diag=diag,
            eff_sol_share_pct=eff_sol_share_pct,
        )

        # Manual 4-Column System Mix Tuning Form
        with st.form("comb_system_mix_form"):
            mc1, mc2, mc3, mc4 = st.columns(4)

            with mc1:
                st.markdown("**Grid Limit**")
                mix_grid_kw = st.number_input(
                    "Grid Limit (kW)",
                    min_value=10.0,
                    max_value=max_gl,
                    step=10.0,
                    key="comb_mix_grid_limit_num",
                )

            with mc2:
                st.markdown("**Solar Target**")
                mix_solar_pct = st.slider(
                    "Solar Share (% of Annual Load, 0 = Off)",
                    min_value=0,
                    max_value=150,
                    step=5,
                    key="comb_mix_solar_share_slider",
                )

            with mc3:
                st.markdown("**Battery Size**")
                mix_bess_kwh = st.number_input(
                    "Battery Capacity (kWh, 0 = Off)",
                    min_value=0.0,
                    max_value=max_bess_kwh,
                    step=25.0,
                    key="comb_mix_bess_kwh_num",
                )
                mix_bess_kw = st.number_input(
                    "Battery Power (kW, 0 = Off)",
                    min_value=0.0,
                    max_value=max_bess_kw,
                    step=10.0,
                    key="comb_mix_bess_kw_num",
                )

            with mc4:
                st.markdown("**Generator Backup**")
                mix_gen_kw = st.number_input(
                    "Generator Power (kW, 0 = Off)",
                    min_value=0.0,
                    max_value=max_gen_kw,
                    step=10.0,
                    key="comb_mix_gen_kw_num",
                )
                mix_auto_gen = st.checkbox(
                    "Auto-size Generator for remaining peaks",
                    value=bool(st.session_state.get("comb_mix_auto_gen", False)),
                    key="comb_mix_auto_gen_chk",
                )

            btn_c1, btn_c2 = st.columns(2)
            with btn_c1:
                preview_clicked = st.form_submit_button(
                    "Preview Mix",
                    icon=":material/preview:",
                    use_container_width=True,
                )
            with btn_c2:
                apply_mix_clicked = st.form_submit_button(
                    "Apply Mix to System",
                    icon=":material/check_circle:",
                    type="primary",
                    use_container_width=True,
                )

        if preview_clicked or apply_mix_clicked:
            st.session_state["comb_mix_auto_gen"] = bool(mix_auto_gen)

            cand_cfg = copy.copy(cur_sys)
            cand_cfg.enable_grid = True
            cand_cfg.grid_limit_kw = float(max(10.0, mix_grid_kw))

            if int(mix_solar_pct) <= 0:
                cand_cfg.enable_solar = False
                cand_cfg.solar_kwp = 0.0
                cand_share_pct = 0.0
            elif cur_sys.enable_solar and int(mix_solar_pct) == eff_sol_slider_seed:
                cand_cfg.enable_solar = True
                cand_share_pct = eff_sol_share_pct
            else:
                cand_cfg.enable_solar = True
                cand_cfg.solar_sizing_method = "target_share_pct"
                cand_cfg.target_consumption_share_pct = float(mix_solar_pct)
                azim = 180.0 if cand_cfg.latitude >= 0.0 else 0.0
                _, spec_y, _ = get_unit_solar_generation_profile(
                    latitude=cand_cfg.latitude,
                    longitude=cand_cfg.longitude,
                    tilt_deg=cand_cfg.tilt_deg,
                    azimuth_deg=azim,
                    dc_ac_ratio=cand_cfg.dc_ac_ratio,
                    weather_mode=str(getattr(cand_cfg, "solar_weather_mode", "single_year")),
                    selected_year=int(getattr(cand_cfg, "solar_weather_year", 2025)),
                )
                ann_cons_kwh = float(
                    getattr(load_series, "total_energy_kwh", 0.0)
                    or float(np.sum(load_series.power_kw) * 0.25)
                )
                s_info = derive_solar_sizing_and_formula(
                    annual_consumption_kwh=ann_cons_kwh,
                    specific_yield_kwh_per_kwp=spec_y,
                    sizing_method="target_share_pct",
                    direct_kwp=cand_cfg.solar_kwp,
                    target_share_pct=float(mix_solar_pct),
                    panel_wp=cand_cfg.panel_wp,
                    dc_ac_ratio=cand_cfg.dc_ac_ratio,
                    enable_solar=True,
                    inverter_ac_limit_kw=0.0,
                    inverter_efficiency_pct=cand_cfg.inverter_efficiency_pct,
                )
                cand_cfg.solar_kwp = float(s_info.installed_kwp)
                cand_cfg.inverter_ac_limit_kw = 0.0
                cand_share_pct = float(mix_solar_pct)

            cand_cfg.enable_battery = bool(float(mix_bess_kwh) > 0.0 and float(mix_bess_kw) > 0.0)
            cand_cfg.battery_capacity_kwh = float(mix_bess_kwh) if cand_cfg.enable_battery else 0.0
            cand_cfg.battery_power_kw = float(mix_bess_kw) if cand_cfg.enable_battery else 0.0

            cand_cfg.enable_generator = bool(float(mix_gen_kw) > 0.0)
            cand_cfg.generator_rated_kw = float(mix_gen_kw) if cand_cfg.enable_generator else 0.0

            if mix_auto_gen:
                gen_dual = compute_dual_generator_sizing(
                    load_kw=load_series.power_kw,
                    timestamps=load_series.timestamps,
                    system_cfg=cand_cfg,
                    rules_cfg=cur_rules,
                    is_gap=getattr(load_series, "is_gap", None),
                )
                if gen_dual.coupled_100_kw > 0.0:
                    cand_cfg.enable_generator = True
                    cand_cfg.generator_rated_kw = float(gen_dual.coupled_100_kw)
                else:
                    cand_cfg.enable_generator = False
                    cand_cfg.generator_rated_kw = 0.0

            if apply_mix_clicked:
                _apply_system_mix_to_state(
                    cur_sys=cur_sys,
                    grid_limit_kw=cand_cfg.grid_limit_kw,
                    solar_enabled=cand_cfg.enable_solar,
                    solar_share_pct=cand_share_pct,
                    solar_kwp=cand_cfg.solar_kwp,
                    battery_enabled=cand_cfg.enable_battery,
                    battery_capacity_kwh=cand_cfg.battery_capacity_kwh,
                    battery_power_kw=cand_cfg.battery_power_kw,
                    generator_enabled=cand_cfg.enable_generator,
                    generator_rated_kw=cand_cfg.generator_rated_kw,
                    solar_sizing_method=cand_cfg.solar_sizing_method,
                    inverter_ac_limit_kw=cand_cfg.inverter_ac_limit_kw,
                )
            else:
                cand_sim = simulate_combined_system_dispatch(
                    load_kw=load_series.power_kw,
                    timestamps=load_series.timestamps,
                    system_cfg=cand_cfg,
                    rules_cfg=cur_rules,
                    is_gap=getattr(load_series, "is_gap", None),
                )
                cand_diag = compute_system_utilization_diagnostics(cand_sim)
                st.session_state["comb_mix_preview_bundle"] = {
                    "cfg": cand_cfg,
                    "sim": cand_sim,
                    "diag": cand_diag,
                }

        render_mix_preview_table(sim_res=sim_res, diag=diag)

    st.caption(
        ":material/rule: **Dispatch & Interaction Rules** (Peak Priority, Daily Battery Use, Charging Sources) "
        "are located directly below in **Simulation Results** for instant Power Flow chart feedback."
    )
