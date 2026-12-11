"""
========================================================================================
Combined System Sandbox Application (ui_sandbox/Combined_sandbox/app.py)
========================================================================================

Standalone Execution:
    python -m streamlit run "ui_sandbox/Combined_sandbox/app.py"

3-Level Modular Architecture ("Clean Screen Policy"):
  - Level 1 (Top — System Overview Bar): `views/level1_overview_bar.py`
  - Level 2 (Middle — 6 Modular Sub-Tabs): `views/subtab1_consumption.py` through
    `views/subtab6_financials_overview.py`
  - Level 3 (Bottom — Permanent Master Output): `views/level3_master_output.py`
========================================================================================
"""

import os
import sys
import streamlit as st

_CURRENT_DIR = os.path.abspath(os.path.dirname(__file__))
_UI_SANDBOX_DIR = os.path.abspath(os.path.join(_CURRENT_DIR, ".."))
_PROJECT_ROOT = os.path.abspath(os.path.join(_UI_SANDBOX_DIR, ".."))
if _PROJECT_ROOT not in sys.path:
    sys.path.insert(0, _PROJECT_ROOT)
import _bootstrap
_bootstrap.bootstrap_standalone_root()
if _UI_SANDBOX_DIR not in sys.path:
    sys.path.insert(0, _UI_SANDBOX_DIR)

_stale_views = sys.modules.get("ui_sandbox.Combined_sandbox.views") or sys.modules.get(
    "current_model.ui_sandbox.Combined_sandbox.views"
)
if _stale_views is not None and not hasattr(_stale_views, "render_scenario_persistence_header"):
    for _mod_name in [m for m in list(sys.modules.keys()) if "Combined_sandbox" in m]:
        del sys.modules[_mod_name]

try:
    from ui_sandbox.Combined_sandbox.views import (
        apply_custom_styles,
        CombinedSystemConfig,
        InteractionRulesConfig,
        simulate_combined_system_dispatch,
        _init_session_defaults,
        _get_active_load_series,
        _extract_active_simulation_arrays,
        _load_fingerprint,
        _physical_sys_tuple,
        _rules_tuple,
        render_level1_overview_bar,
        render_subtab1_consumption,
        render_subtab2_solar,
        render_subtab3_battery,
        render_subtab4_generator,
        render_subtab5_interaction_rules,
        render_subtab6_financials,
        render_subtab7_scenario_comparison,
        render_level3_permanent_master_output,
        render_scenario_persistence_header,
    )
except ModuleNotFoundError as _exc:
    if not (_exc.name or "").startswith("ui_sandbox"):
        raise
    from current_model.ui_sandbox.Combined_sandbox.views import (
        apply_custom_styles,
        CombinedSystemConfig,
        InteractionRulesConfig,
        simulate_combined_system_dispatch,
        _init_session_defaults,
        _get_active_load_series,
        _extract_active_simulation_arrays,
        _load_fingerprint,
        _physical_sys_tuple,
        _rules_tuple,
        render_level1_overview_bar,
        render_subtab1_consumption,
        render_subtab2_solar,
        render_subtab3_battery,
        render_subtab4_generator,
        render_subtab5_interaction_rules,
        render_subtab6_financials,
        render_subtab7_scenario_comparison,
        render_level3_permanent_master_output,
        render_scenario_persistence_header,
    )


def main() -> None:
    st.set_page_config(
        page_title="DRACBV Energy Simulator (Stable)",
        layout="wide",
        initial_sidebar_state="collapsed",
    )
    apply_custom_styles()
    _init_session_defaults()

    load_series, load_label = _get_active_load_series()
    render_scenario_persistence_header(load_series, load_label)

    # LEVEL 1: System Overview Bar (Top)
    render_level1_overview_bar(load_series, load_label)

    # LEVEL 2: 7 Modular Sub-Tabs (Middle)
    subtabs = st.tabs(
        [
            ":material/analytics: 1. Consumption",
            ":material/solar_power: 2. Solar",
            ":material/battery_charging_full: 3. Battery",
            ":material/power: 4. Generator",
            ":material/dashboard: 5. System Overview",
            ":material/payments: 6. Financials",
            ":material/compare_arrows: 7. Scenario Comparison",
        ]
    )

    with subtabs[0]:
        render_subtab1_consumption(load_series)

    # Refresh load_series if changed inside Subtab 1
    load_series, load_label = _get_active_load_series()

    with subtabs[1]:
        render_subtab2_solar(load_series)

    with subtabs[2]:
        render_subtab3_battery(load_series)

    with subtabs[3]:
        render_subtab4_generator(load_series)

    with subtabs[4]:
        render_subtab5_interaction_rules(load_series)

    # Run fast physical 15-minute simulation only when physical fingerprint changes
    cur_sys: CombinedSystemConfig = st.session_state["comb_system_cfg"]
    cur_rules: InteractionRulesConfig = st.session_state["comb_rules_cfg"]
    dispatch_fp = (
        _load_fingerprint(load_series),
        _physical_sys_tuple(cur_sys),
        _rules_tuple(cur_rules),
    )
    if (
        st.session_state.get("comb_dispatch_fp") != dispatch_fp
        or "comb_sandbox_result" not in st.session_state
    ):
        sim_ts, sim_load, sim_gap, _, _ = _extract_active_simulation_arrays(load_series)
        raw_prov = getattr(load_series, "provenance_mask", None)
        if raw_prov is not None and len(raw_prov) == len(load_series.power_kw):
            b_s, b_e = getattr(load_series, "active_slice_bounds", (0, len(load_series.power_kw)))
            sim_prov = raw_prov[b_s:b_e]
        else:
            sim_prov = None
        sim_res = simulate_combined_system_dispatch(
            load_kw=sim_load,
            timestamps=sim_ts,
            system_cfg=cur_sys,
            rules_cfg=cur_rules,
            is_gap=sim_gap,
            provenance_mask=sim_prov,
            load_quality_summary=getattr(load_series, "repair_metadata", None),
        )
        if "comb_latest_bottleneck_df" in st.session_state:
            sim_res.bess_bottleneck_df = st.session_state["comb_latest_bottleneck_df"]
        st.session_state["comb_sandbox_result"] = sim_res
        st.session_state["comb_dispatch_fp"] = dispatch_fp
        st.session_state.pop("comb_cached_excel_bytes", None)
    else:
        sim_res = st.session_state["comb_sandbox_result"]
        sim_res.system_config.enable_financials = bool(cur_sys.enable_financials)
        if "comb_latest_bottleneck_df" in st.session_state:
            sim_res.bess_bottleneck_df = st.session_state["comb_latest_bottleneck_df"]

    with subtabs[5]:
        render_subtab6_financials(sim_res)

    with subtabs[6]:
        render_subtab7_scenario_comparison(sim_res, load_series)

    # LEVEL 3: Permanent Master Output (Bottom — outside subtabs so always visible)
    render_level3_permanent_master_output(sim_res)


if __name__ == "__main__":
    main()
