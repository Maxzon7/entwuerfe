"""
Facility Consumption tab view (1-Click Example Profiles, CSV & Synthetic Ingestion)
(`ui_sandbox/Combined_sandbox/ui/tabs/consumption/view.py`).
"""

import numpy as np
import streamlit as st

try:
    from ui.common.cards import render_kpi_card
    from ui_sandbox.Currentsituation_sandbox.consumption.view import render_tab1_consumption
    from ui_sandbox.Currentsituation_sandbox.engine.config_and_models import LoadSeries2025
    from ui_sandbox.Currentsituation_sandbox.engine.consumption_pipeline import (
        synthesize_benchmark_load_profile_2025,
        synthesize_edemsa_salentein_load_profile_2025,
    )
except ImportError:
    from current_model.ui.common.cards import render_kpi_card
    from current_model.ui_sandbox.Currentsituation_sandbox.consumption.view import render_tab1_consumption
    from current_model.ui_sandbox.Currentsituation_sandbox.engine.config_and_models import LoadSeries2025
    from current_model.ui_sandbox.Currentsituation_sandbox.engine.consumption_pipeline import (
        synthesize_benchmark_load_profile_2025,
        synthesize_edemsa_salentein_load_profile_2025,
    )

from ....domain.models import CombinedFinancialConfig, CombinedSystemConfig
from ....domain.presets import apply_utility_tariff_presets
from ....state import _extract_active_simulation_arrays, _sync_shared_load_series
from .data_quality import _render_load_quality_and_repair_fragment


REFERENCE_SCENARIOS: dict = {
    "Commercial Bakery / Office (250 kW Peak / Enexis Netbeheer)": {
        "type": "commercial_hvac",
        "peak_kw": 250.0,
        "grid_limit_kw": 180.0,
    },
    "Rotterdam WKO Heat Pump (110 kW Peak / Stedin Netbeheer)": {
        "type": "commercial_hvac",
        "peak_kw": 110.0,
        "grid_limit_kw": 75.0,
    },
    "Heavy Industrial Logistics (550 kW Peak / Liander Netbeheer)": {
        "type": "commercial_hvac",
        "peak_kw": 550.0,
        "grid_limit_kw": 380.0,
    },
    "Bodegas Salentein Mendoza (430 kW Peak / EDEMSA)": {
        "type": "edemsa_salentein",
        "peak_kw": 691.0,
        "grid_limit_kw": 430.0,
    },
}


def render_subtab1_consumption(load_series: LoadSeries2025) -> None:
    """
    Renders Subtab 1: Consumption (1-Click Reference Scenarios, CSV upload, and 4 Base KPIs).
    """
    cur_sys: CombinedSystemConfig = st.session_state["comb_system_cfg"]
    _, act_load_kw, _, _, _ = _extract_active_simulation_arrays(load_series)
    ann_kwh = float(load_series.total_energy_kwh)
    peak_kw = float(load_series.peak_demand_kw)
    over_arr = np.maximum(0.0, act_load_kw - float(cur_sys.grid_limit_kw))
    over_kw = float(np.max(over_arr)) if len(over_arr) > 0 else 0.0
    over_hrs = float(np.sum(over_arr > 0.05) * 0.25)
    over_kwh = float(np.sum(over_arr) * 0.25)

    # 2 Base KPIs (Peak Demand & Overload above Grid Limit)
    k1, k2 = st.columns(2)
    with k1:
        render_kpi_card(
            title="Peak Demand",
            value=f"{peak_kw:,.1f} kW",
            subtext="Highest 15-minute load spike",
            status="default",
        )
    with k2:
        render_kpi_card(
            title="Overload above Grid Limit",
            value=f"{over_kw:,.1f} kW ({over_hrs:,.1f} hrs)",
            subtext=f"{over_kwh:,.0f} kWh above {cur_sys.grid_limit_kw:,.0f} kW limit",
            status="default",
        )

    if ann_kwh <= 0.0:
        st.info(
            ":material/info: **No consumption profile loaded yet (starting at 0 kWh).** "
            "Upload a CSV file, build a custom profile below, or open **Example Profiles** to load a sample."
        )

    # Reference Profiles (collapsed by default, no pre-selected profile)
    with st.expander(":material/dataset: Example Profiles", expanded=False):
        with st.form("comb_ref_scenario_form"):
            sc1, sc_btn = st.columns([2.5, 1.2])
            with sc1:
                ref_names = list(REFERENCE_SCENARIOS.keys())
                sel_sc = st.selectbox(
                    "Select Profile",
                    options=ref_names,
                    index=None,
                    placeholder="Choose an example profile...",
                    key="comb_ref_scenario_select",
                    help="Loads a ready-made consumption profile and grid limit.",
                )
            with sc_btn:
                st.write("")
                apply_sc = st.form_submit_button(
                    "Load Profile",
                    icon=":material/download:",
                    use_container_width=True,
                )

        if apply_sc and sel_sc is None:
            st.warning("Please select an example profile before clicking **Load Profile**.")
        elif apply_sc and sel_sc in REFERENCE_SCENARIOS:
            sc_info = REFERENCE_SCENARIOS[sel_sc]
            cur_sys.grid_limit_kw = float(sc_info["grid_limit_kw"])
            st.session_state["comb_pending_mix_widget_sync"] = {
                "comb_grid_limit_input": cur_sys.grid_limit_kw,
                "comb_mix_grid_limit_num": cur_sys.grid_limit_kw,
            }
            if sc_info["type"] == "edemsa_salentein":
                bench_profile = synthesize_edemsa_salentein_load_profile_2025()
                dso_match, tier_match = "EDEMSA Mendoza (Single-Utility)", "T2 RMT (Bodegas Salentein 430 kW)"
            elif "Stedin" in sel_sc:
                bench_profile = synthesize_benchmark_load_profile_2025(
                    profile_type=sc_info["type"],
                    nominal_peak_kw=float(sc_info["peak_kw"]),
                )
                dso_match, tier_match = "Stedin Netbeheer B.V.", "Transformer MV/LV (> 50 to 125 kW)"
            elif "Liander" in sel_sc:
                bench_profile = synthesize_benchmark_load_profile_2025(
                    profile_type=sc_info["type"],
                    nominal_peak_kw=float(sc_info["peak_kw"]),
                )
                dso_match, tier_match = "Liander Netbeheer B.V.", "MV-D (125 to 1,500 kW)"
            else:
                bench_profile = synthesize_benchmark_load_profile_2025(
                    profile_type=sc_info["type"],
                    nominal_peak_kw=float(sc_info["peak_kw"]),
                )
                dso_match, tier_match = "Enexis Netbeheer B.V.", "MV-D (125 to 1,500 kW)"

            fin_cfg = st.session_state.get("comb_fin_cfg")
            if isinstance(fin_cfg, CombinedFinancialConfig):
                apply_utility_tariff_presets(
                    dso_choice=dso_match,
                    tier_choice=tier_match,
                    supp_choice="Vattenfall Business",
                    supp_plan="Fixed 1-Year (Dual TOU HT/NT)",
                    meter_choice="Fudura B.V.",
                    meter_tier="15-Min Interval Telemetry MV (Large Consumer)",
                    fin_cfg=fin_cfg,
                )
                from ..financials.tariff_state import _queue_fin_cfg_widget_sync
                _queue_fin_cfg_widget_sync(fin_cfg)
                st.session_state["comb_preset_dso_sel"] = dso_match
                st.session_state["comb_preset_tier_sel"] = tier_match

            st.session_state["active_load_series_2025"] = bench_profile
            st.session_state["comb_active_load_series"] = bench_profile
            st.session_state["active_csv_filename"] = sel_sc
            st.session_state["comb_active_load_label"] = f"Reference: {sel_sc}"
            st.session_state["tab1_active_source"] = "benchmark"
            st.session_state.pop("comb_repaired_load_series", None)
            st.session_state.pop("comb_repaired_raw_fp", None)
            st.session_state.pop("comb_last_repair_cfg", None)
            _sync_shared_load_series()
            st.rerun()

    st.write("")
    render_tab1_consumption(key_prefix="comb_tab1_cons")
    _render_load_quality_and_repair_fragment()
    _sync_shared_load_series()
