"""
Module activation callbacks and quick-sizing session-state helpers
(`ui_sandbox/Combined_sandbox/state/quick_actions.py`).
"""

from typing import Any, Optional, Tuple
import numpy as np
import streamlit as st

from ..domain.models import (
    CombinedSystemConfig,
    DualBatterySizingResult,
    InteractionRulesConfig,
)
from ..simulation.battery.overload import determine_smart_modular_units
from ..simulation.battery.sizing import compute_dual_battery_sizing
from ..simulation.solar.profile import get_unit_solar_generation_profile
from .load_state import _extract_active_simulation_arrays, _get_active_load_series


def _activate_module_callback(toggle_key: str) -> None:
    """Callback for 1-click module activation buttons inside inactive sub-tabs."""
    st.session_state[toggle_key] = True
    if (
        toggle_key == "comb_enable_battery_toggle"
        and not st.session_state.get("comb_bess_user_configured", False)
    ):
        cfg: Optional[CombinedSystemConfig] = st.session_state.get("comb_system_cfg")
        dual_bess: Optional[DualBatterySizingResult] = st.session_state.get("comb_cached_dual_bess")
        if dual_bess is None and cfg is not None:
            try:
                ls, _ = _get_active_load_series()
                ts, p_kw, gap_arr, _, _ = _extract_active_simulation_arrays(ls)
                rules = st.session_state.get("comb_rules_cfg") or InteractionRulesConfig()
                dual_bess = compute_dual_battery_sizing(
                    load_kw=p_kw,
                    system_cfg=cfg,
                    rules_cfg=rules,
                    is_gap=gap_arr,
                    include_generator_in_coupled=bool(st.session_state.get("comb_bess_include_gen", False)),
                    timestamps=ts,
                )
                st.session_state["comb_cached_dual_bess"] = dual_bess
            except Exception:
                dual_bess = None
        if cfg is not None and dual_bess is not None and dual_bess.coupled_100_kwh > 0.0:
            cfg.battery_capacity_kwh = max(1.0, float(dual_bess.coupled_100_kwh))
            cfg.battery_power_kw = max(1.0, float(dual_bess.coupled_100_kw))
            units, unit_kwh = determine_smart_modular_units(cfg.battery_capacity_kwh)
            st.session_state["comb_bess_unit_count"] = units
            st.session_state["comb_bess_unit_kwh"] = unit_kwh
            st.session_state["comb_bess_unit_count_num"] = units
            st.session_state["comb_bess_unit_kwh_num"] = unit_kwh
            st.session_state["comb_battery_power_kw_num"] = cfg.battery_power_kw
            st.session_state["comb_bess_user_configured"] = True
    st.session_state.pop("comb_cached_excel_bytes", None)


def compute_synced_solar_triple(
    sizing_method: str,
    direct_kwp: float,
    target_share_pct: float,
    panel_count: int,
    panel_wp: float,
    annual_consumption_kwh: float,
    specific_yield_kwh_per_kwp: float,
    inverter_efficiency_pct: float = 98.0,
) -> Tuple[float, float, int]:
    """
    Synchronizes `(solar_kwp, target_share_pct, panel_count)` three-way:
      - `target_share_pct` -> computes `solar_kwp` and `panel_count`
      - `panel_count` -> computes `solar_kwp = panel_count * panel_wp / 1000` and `target_share_pct`
      - `direct_kwp` -> computes `target_share_pct` and `panel_count`
    """
    p_wp = max(100.0, float(panel_wp))
    spec_y = max(100.0, float(specific_yield_kwh_per_kwp))
    ann_load = max(0.0, float(annual_consumption_kwh))
    eff_factor = float(np.clip(inverter_efficiency_pct, 80.0, 100.0)) / 98.0

    if sizing_method == "panel_count":
        cnt = max(1, int(round(panel_count)))
        kwp = round(max(0.1, (cnt * p_wp) / 1000.0), 1)
        share = round(min(1000.0, max(0.1, (kwp * spec_y * eff_factor / ann_load) * 100.0)), 1) if ann_load > 0.0 else round(max(0.1, float(target_share_pct)), 1)
        return kwp, share, cnt

    if sizing_method == "target_share_pct":
        share = max(0.1, float(target_share_pct))
        kwp = round(max(1.0, (ann_load * (share / 100.0)) / spec_y), 1) if ann_load > 0.0 else round(max(1.0, float(direct_kwp)), 1)
        cnt = max(1, int(round((kwp * 1000.0) / p_wp)))
        return kwp, round(share, 1), cnt

    kwp = round(max(1.0, float(direct_kwp)), 1)
    share = round(min(1000.0, max(0.1, (kwp * spec_y * eff_factor / ann_load) * 100.0)), 1) if ann_load > 0.0 else round(max(0.1, float(target_share_pct)), 1)
    cnt = max(1, int(round((kwp * 1000.0) / p_wp)))
    return kwp, share, cnt


def compute_synced_solar_pair(
    sizing_method: str,
    direct_kwp: float,
    target_share_pct: float,
    annual_consumption_kwh: float,
    specific_yield_kwh_per_kwp: float,
    inverter_efficiency_pct: float = 98.0,
) -> Tuple[float, float]:
    """
    Synchronizes `(solar_kwp, target_share_pct)` two-way based on the active sizing mode:
      - `target_share_pct` -> computes matching `solar_kwp`
      - `direct_kwp` -> computes matching `target_share_pct`
    """
    kwp, share, _ = compute_synced_solar_triple(
        sizing_method=sizing_method,
        direct_kwp=direct_kwp,
        target_share_pct=target_share_pct,
        panel_count=max(1, int(round((float(direct_kwp) * 1000.0) / 450.0))),
        panel_wp=450.0,
        annual_consumption_kwh=annual_consumption_kwh,
        specific_yield_kwh_per_kwp=specific_yield_kwh_per_kwp,
        inverter_efficiency_pct=inverter_efficiency_pct,
    )
    return kwp, share


def _apply_solar_quick_share(share_pct: float) -> None:
    """Callback for Solar quick share buttons (20%, 40%, 60%, 100%)."""
    cfg: CombinedSystemConfig = st.session_state["comb_system_cfg"]
    cfg.solar_sizing_method = "target_share_pct"
    cfg.target_consumption_share_pct = float(share_pct)
    cfg.inverter_ac_limit_kw = 0.0
    load_series: Optional[Any] = st.session_state.get("comb_active_load_series")
    ann_kwh = float(load_series.total_energy_kwh) if load_series is not None else 0.0
    eff_lat = float(st.session_state.get("comb_solar_lat", cfg.latitude))
    eff_lon = float(st.session_state.get("comb_solar_lon", cfg.longitude))
    _, spec_yield, _ = get_unit_solar_generation_profile(
        latitude=eff_lat,
        longitude=eff_lon,
        tilt_deg=float(cfg.tilt_deg),
        azimuth_deg=180.0 if eff_lat >= 0.0 else 0.0,
        dc_ac_ratio=float(cfg.dc_ac_ratio),
        weather_mode=str(getattr(cfg, "solar_weather_mode", "single_year")),
        selected_year=int(getattr(cfg, "solar_weather_year", 2025)),
        technology_preset=str(getattr(cfg, "solar_technology", "TOPCon")),
        temp_coefficient_pct_c=getattr(cfg, "solar_temp_coeff_pct_c", None),
    )
    synced_kwp, synced_share, synced_cnt = compute_synced_solar_triple(
        sizing_method="target_share_pct",
        direct_kwp=float(cfg.solar_kwp),
        target_share_pct=float(share_pct),
        panel_count=int(getattr(cfg, "solar_panel_count", 333)),
        panel_wp=float(getattr(cfg, "panel_wp", 450.0)),
        annual_consumption_kwh=ann_kwh,
        specific_yield_kwh_per_kwp=spec_yield,
        inverter_efficiency_pct=float(cfg.inverter_efficiency_pct),
    )
    cfg.solar_kwp = float(synced_kwp)
    cfg.solar_panel_count = int(synced_cnt)
    st.session_state["comb_solar_sizing_radio"] = "% of Annual Consumption"
    st.session_state["comb_solar_target_share_num"] = float(synced_share)
    st.session_state["comb_solar_direct_kwp_num"] = float(synced_kwp)
    st.session_state["comb_solar_panel_count_num"] = int(synced_cnt)
    st.session_state["comb_solar_inv_ac_limit_num"] = 0.0
    st.session_state.pop("comb_cached_excel_bytes", None)


def _apply_bess_quick_size(cap_kwh: float, p_kw: float) -> None:
    """Callback for Battery Dual-Sizing quick buttons (100%, 80%, 50%)."""
    cfg: CombinedSystemConfig = st.session_state["comb_system_cfg"]
    cfg.battery_capacity_kwh = max(1.0, float(cap_kwh))
    cfg.battery_power_kw = max(1.0, float(p_kw))
    units, unit_kwh = determine_smart_modular_units(cfg.battery_capacity_kwh)
    st.session_state["comb_bess_lock_05c"] = False
    st.session_state["comb_bess_lock_05c_box"] = False
    st.session_state["comb_bess_unit_count"] = units
    st.session_state["comb_bess_unit_kwh"] = unit_kwh
    st.session_state["comb_bess_unit_count_num"] = units
    st.session_state["comb_bess_unit_kwh_num"] = unit_kwh
    st.session_state["comb_battery_power_kw_num"] = cfg.battery_power_kw
    st.session_state["comb_bess_user_configured"] = True
    st.session_state.pop("comb_cached_excel_bytes", None)


def _apply_gen_quick_size(p_kw: float) -> None:
    """Callback for Generator Dual-Sizing quick buttons (100%, 80%, 50%)."""
    cfg: CombinedSystemConfig = st.session_state["comb_system_cfg"]
    cfg.generator_rated_kw = max(10.0, float(p_kw))
    st.session_state["comb_generator_rated_kw_num"] = cfg.generator_rated_kw
    st.session_state.pop("comb_cached_excel_bytes", None)
