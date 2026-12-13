"""
Default Streamlit `st.session_state` initialization for Combined System Sandbox
(`ui_sandbox/Combined_sandbox/state/defaults.py`).
"""

import streamlit as st

from ..domain.models import (
    CombinedFinancialConfig,
    CombinedSystemConfig,
    InteractionRulesConfig,
)


def _init_session_defaults() -> None:
    """Initializes default session state values and applies any pending coordinated-mix widget sync."""
    if "comb_system_cfg" not in st.session_state:
        st.session_state["comb_system_cfg"] = CombinedSystemConfig(
            enable_grid=True,
            grid_limit_kw=180.0,
            enable_solar=False,
            enable_battery=False,
            enable_generator=False,
            enable_financials=False,
        )
    if "comb_rules_cfg" not in st.session_state:
        st.session_state["comb_rules_cfg"] = InteractionRulesConfig()
    if "comb_fin_cfg" not in st.session_state:
        st.session_state["comb_fin_cfg"] = CombinedFinancialConfig()
    if "comb_saved_scenarios" not in st.session_state:
        st.session_state["comb_saved_scenarios"] = {}
    if "comb_figure_cache" not in st.session_state:
        st.session_state["comb_figure_cache"] = {}

    for _pending_key in (
        "comb_pending_mix_widget_sync",
        "comb_pending_solar_widget_sync",
        "comb_pending_fin_widget_sync",
    ):
        pending_sync = st.session_state.pop(_pending_key, None)
        if isinstance(pending_sync, dict):
            for sk, sv in pending_sync.items():
                st.session_state[sk] = sv

    defaults = {
        "tab1_active_source": "csv",
        "comb_allow_empty_baseline": True,
        "comb_load_source_mode": "CSV Upload",
        "comb_dispatch_timeframe": "7D",
        # Global Overview Switches: All add-on modules start OFF
        "comb_enable_solar_toggle": False,
        "comb_enable_battery_toggle": False,
        "comb_enable_generator_toggle": False,
        "comb_enable_financials_toggle": False,
        # Solar defaults (Amsterdam)
        "comb_solar_site_name": "Amsterdam, Netherlands",
        "comb_solar_preset_choice": "Amsterdam (Default GPS)",
        "comb_solar_lat": 52.3676,
        "comb_solar_lon": 4.9041,
        # Dual-Sizing mode selections
        "comb_bess_sizing_mode": "Coupled (With active Solar / Generator & Rules)",
        "comb_bess_include_gen": False,
        "comb_bess_include_gen_toggle_b3": False,
        "comb_bess_include_gen_radio_b1": "Without Generator (Default)",
        "comb_gen_sizing_mode": "Coupled (With active Solar / Battery & Rules)",
        "comb_mix_strategy_key": "hybrid_2h",
    }
    for k, v in defaults.items():
        if k not in st.session_state:
            st.session_state[k] = v
