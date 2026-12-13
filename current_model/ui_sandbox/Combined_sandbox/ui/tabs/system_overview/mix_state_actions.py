"""
Session-state helpers for Subtab 5: System Mix & Operating Rules
(`ui_sandbox/Combined_sandbox/ui/tabs/system_overview/mix_state_actions.py`).
"""

import numpy as np
import streamlit as st

try:
    from ui_sandbox.Currentsituation_sandbox.engine.config_and_models import LoadSeries2025
except ImportError:
    from current_model.ui_sandbox.Currentsituation_sandbox.engine.config_and_models import LoadSeries2025

from ....domain.models import CombinedSystemConfig, InteractionRulesConfig
from ....simulation.battery import determine_smart_modular_units
from ....simulation.dispatch import simulate_combined_system_dispatch
from ....state import _load_fingerprint, _physical_sys_tuple, _rules_tuple


def _ensure_live_sim_for_mix_tab(
    load_series: LoadSeries2025,
    cur_sys: CombinedSystemConfig,
    cur_rules: InteractionRulesConfig,
):
    """Returns cached simulation result or computes it cleanly once for Zone 1 utilization metrics."""
    dispatch_fp = (
        _load_fingerprint(load_series),
        _physical_sys_tuple(cur_sys),
        _rules_tuple(cur_rules),
    )
    if (
        st.session_state.get("comb_dispatch_fp") == dispatch_fp
        and "comb_sandbox_result" in st.session_state
    ):
        return st.session_state["comb_sandbox_result"]

    sim_res = simulate_combined_system_dispatch(
        load_kw=load_series.power_kw,
        timestamps=load_series.timestamps,
        system_cfg=cur_sys,
        rules_cfg=cur_rules,
        is_gap=getattr(load_series, "is_gap", None),
    )
    if "comb_latest_bottleneck_df" in st.session_state:
        sim_res.bess_bottleneck_df = st.session_state["comb_latest_bottleneck_df"]
    st.session_state["comb_sandbox_result"] = sim_res
    st.session_state["comb_dispatch_fp"] = dispatch_fp
    st.session_state.pop("comb_cached_excel_bytes", None)
    return sim_res


def _derive_effective_solar_share_pct(cur_sys: CombinedSystemConfig, sim_res) -> float:
    """Returns the effective annual solar target share (%) for the current system configuration."""
    if not cur_sys.enable_solar:
        return 0.0
    if getattr(cur_sys, "solar_sizing_method", "target_share_pct") == "target_share_pct":
        return float(cur_sys.target_consumption_share_pct)
    ann_load = max(1.0, float(sim_res.kpis.annual_consumption_kwh))
    return float(np.clip((sim_res.kpis.solar_total_generation_kwh / ann_load) * 100.0, 0.0, 150.0))


def _apply_system_mix_to_state(
    cur_sys: CombinedSystemConfig,
    grid_limit_kw: float,
    solar_enabled: bool,
    solar_share_pct: float,
    solar_kwp: float,
    battery_enabled: bool,
    battery_capacity_kwh: float,
    battery_power_kw: float,
    generator_enabled: bool,
    generator_rated_kw: float,
    solar_sizing_method: str = "target_share_pct",
    inverter_ac_limit_kw: float = 0.0,
) -> None:
    """Commits a coordinated or manually tuned Grid/Solar/Battery/Generator mix to session state."""
    cur_sys.enable_grid = True
    cur_sys.grid_limit_kw = float(max(10.0, grid_limit_kw))

    cur_sys.enable_solar = bool(solar_enabled and (solar_kwp > 0.0 or solar_share_pct > 0.0))
    if cur_sys.enable_solar:
        cur_sys.solar_sizing_method = str(solar_sizing_method or "target_share_pct")
        cur_sys.target_consumption_share_pct = float(solar_share_pct)
        cur_sys.solar_kwp = float(max(0.0, solar_kwp))
        cur_sys.inverter_ac_limit_kw = float(max(0.0, inverter_ac_limit_kw))

    cur_sys.enable_battery = bool(battery_enabled and battery_capacity_kwh > 0.0 and battery_power_kw > 0.0)
    if cur_sys.enable_battery:
        cur_sys.battery_power_kw = max(5.0, float(battery_power_kw))
        cur_sys.battery_capacity_kwh = max(10.0, float(battery_capacity_kwh))
        units, unit_kwh = determine_smart_modular_units(cur_sys.battery_capacity_kwh)
    else:
        units, unit_kwh = (2, 50.0)

    cur_sys.enable_generator = bool(generator_enabled and generator_rated_kw > 0.0)
    if cur_sys.enable_generator:
        cur_sys.generator_rated_kw = max(10.0, float(generator_rated_kw))

    st.session_state["comb_bess_user_configured"] = True
    st.session_state["comb_bess_unit_count"] = units
    st.session_state["comb_bess_unit_kwh"] = unit_kwh

    pending_widgets = {
        "comb_enable_solar_toggle": bool(cur_sys.enable_solar),
        "comb_enable_battery_toggle": bool(cur_sys.enable_battery),
        "comb_enable_generator_toggle": bool(cur_sys.enable_generator),
        "comb_grid_limit_input": float(cur_sys.grid_limit_kw),
        "comb_bess_unit_count_num": units,
        "comb_bess_unit_kwh_num": unit_kwh,
        "comb_battery_power_kw_num": float(cur_sys.battery_power_kw),
        "comb_generator_rated_kw_num": float(cur_sys.generator_rated_kw),
        "comb_mix_grid_limit_num": float(cur_sys.grid_limit_kw),
        "comb_mix_solar_share_slider": int(round(np.clip(solar_share_pct if cur_sys.enable_solar else 0.0, 0.0, 150.0))),
        "comb_mix_bess_kwh_num": float(cur_sys.battery_capacity_kwh if cur_sys.enable_battery else 0.0),
        "comb_mix_bess_kw_num": float(cur_sys.battery_power_kw if cur_sys.enable_battery else 0.0),
        "comb_mix_gen_kw_num": float(cur_sys.generator_rated_kw if cur_sys.enable_generator else 0.0),
    }
    if cur_sys.enable_solar:
        pending_widgets["comb_solar_sizing_radio"] = (
            "% of Annual Consumption"
            if cur_sys.solar_sizing_method == "target_share_pct"
            else "Direct Size (kWp)"
        )
        pending_widgets["comb_solar_target_share_num"] = float(
            np.clip(cur_sys.target_consumption_share_pct, 0.1, 1000.0)
        )
        pending_widgets["comb_solar_direct_kwp_num"] = float(max(1.0, cur_sys.solar_kwp))
        pending_widgets["comb_solar_inv_ac_limit_num"] = float(max(0.0, cur_sys.inverter_ac_limit_kw))

    st.session_state["comb_pending_mix_widget_sync"] = pending_widgets
    for cache_key in (
        "comb_cached_dual_bess",
        "comb_cached_dual_bess_pair",
        "comb_bess_sizing_fp",
        "comb_cached_dual_gen",
        "comb_gen_sizing_fp",
        "comb_cached_excel_bytes",
        "comb_mix_preview",
        "comb_mix_preview_fp",
        "comb_mix_preview_bundle",
        "comb_mix_synced_sys_fp",
    ):
        st.session_state.pop(cache_key, None)
    st.rerun()
