"""
Subtab 4: Generator orchestrator (`ui_sandbox/Combined_sandbox/ui/tabs/generator/view.py`).
"""

import streamlit as st

try:
    from ui_sandbox.Currentsituation_sandbox.engine.config_and_models import LoadSeries2025
except ImportError:
    from current_model.ui_sandbox.Currentsituation_sandbox.engine.config_and_models import LoadSeries2025

from ....domain import ENGINE_VERSION, FUEL_SPECS
from ....domain.models import CombinedSystemConfig, InteractionRulesConfig
from ....simulation.generator import compute_dual_generator_sizing
from ....state import (
    _activate_module_callback,
    _extract_active_simulation_arrays,
    _load_fingerprint,
    _rules_tuple,
)
from .recommended_size import (
    GENERATOR_MODEL_PRESETS,
    _render_generator_reference_fragment,
)


def render_subtab4_generator(load_series: LoadSeries2025) -> None:
    """
    Renders Subtab 4: Generator
      - 1-Click Activate button if inactive
      - Block 1: Minimum Required Generator Sizing (100% Zero-Overload Reference) with 4 metrics & quick apply
      - Block 2: Standard Generator Models Preset Mini-Form (encapsulated to prevent intermediate reruns)
      - Block 3: Generator Hardware & Operating Limits Form
    """
    cur_sys: CombinedSystemConfig = st.session_state["comb_system_cfg"]
    cur_rules: InteractionRulesConfig = st.session_state["comb_rules_cfg"]
    is_active = bool(cur_sys.enable_generator)

    if not is_active:
        with st.container(border=True):
            g_col1, g_col2 = st.columns([2.5, 1.2])
            with g_col1:
                st.markdown(
                    "**Generator is currently paused for maximum simulation speed.** Click **Activate Generator** "
                    "to compute minimum backup sizing, fuel curves, and coupled dispatch."
                )
            with g_col2:
                st.button(
                    "Activate Generator",
                    icon=":material/power_settings_new:",
                    type="primary",
                    use_container_width=True,
                    key="comb_btn_activate_generator",
                    on_click=_activate_module_callback,
                    args=("comb_enable_generator_toggle",),
                )
        return

    # Fingerprint-cached Dual Generator Sizing (runs only when upstream Solar/Battery/Grid/Rules change)
    gen_sizing_fp = (
        ENGINE_VERSION,
        _load_fingerprint(load_series),
        bool(cur_sys.enable_grid),
        round(float(cur_sys.grid_limit_kw), 2),
        bool(cur_sys.enable_solar),
        round(float(cur_sys.latitude), 4),
        round(float(cur_sys.longitude), 4),
        cur_sys.solar_sizing_method,
        round(float(cur_sys.solar_kwp), 2),
        int(getattr(cur_sys, "solar_panel_count", 333)),
        round(float(cur_sys.panel_wp), 1),
        str(getattr(cur_sys, "solar_technology", "TOPCon")),
        round(float(getattr(cur_sys, "solar_temp_coeff_pct_c", -0.29)), 3),
        round(float(cur_sys.target_consumption_share_pct), 2),
        round(float(cur_sys.inverter_ac_limit_kw), 2),
        bool(getattr(cur_sys, "disable_solar_inverter_limit", False)),
        round(float(cur_sys.inverter_efficiency_pct), 2),
        str(getattr(cur_sys, "solar_weather_mode", "single_year")),
        int(getattr(cur_sys, "solar_weather_year", 2025)),
        bool(cur_sys.enable_battery),
        round(float(cur_sys.battery_capacity_kwh), 2),
        round(float(cur_sys.battery_power_kw), 2),
        round(float(cur_sys.min_soc_pct), 2),
        round(float(cur_sys.max_soc_pct), 2),
        round(float(cur_sys.round_trip_efficiency_pct), 2),
        _rules_tuple(cur_rules),
    )
    if (
        st.session_state.get("comb_gen_sizing_fp") != gen_sizing_fp
        or "comb_cached_dual_gen" not in st.session_state
    ):
        g_ts, g_load, g_gap, _, _ = _extract_active_simulation_arrays(load_series)
        st.session_state["comb_cached_dual_gen"] = compute_dual_generator_sizing(
            load_kw=g_load,
            timestamps=g_ts,
            system_cfg=cur_sys,
            rules_cfg=cur_rules,
            is_gap=g_gap,
        )
        st.session_state["comb_gen_sizing_fp"] = gen_sizing_fp

    dual_gen = st.session_state["comb_cached_dual_gen"]

    # Block 1: Minimum Required Generator Sizing Reference Box
    with st.container(border=True):
        _render_generator_reference_fragment(dual_gen=dual_gen, is_active=is_active)

    # Block 2: Standard Generator Models Preset Mini-Form
    with st.container(border=True):
        st.markdown("##### :material/category: 2. Generator Models")
        with st.form("comb_gen_preset_form"):
            gp_c1, gp_btn = st.columns([2.5, 1.2])
            with gp_c1:
                preset_keys = list(GENERATOR_MODEL_PRESETS.keys())
                sel_preset = st.selectbox(
                    "Select Model",
                    options=preset_keys,
                    index=0,
                    disabled=not is_active,
                    key="comb_gen_preset_select",
                    help="Loads standard commercial power ratings and fuel configurations.",
                )
            with gp_btn:
                st.write("")
                apply_preset_submitted = st.form_submit_button(
                    "Apply Generator Model",
                    icon=":material/done:",
                    use_container_width=True,
                    disabled=not is_active,
                )

        if apply_preset_submitted and sel_preset in GENERATOR_MODEL_PRESETS:
            p_data = GENERATOR_MODEL_PRESETS[sel_preset]
            if p_data:
                cur_sys.generator_rated_kw = float(p_data["kw"])
                cur_sys.fuel_type = str(p_data["fuel"])
                f_spec = FUEL_SPECS.get(cur_sys.fuel_type, FUEL_SPECS["Diesel"])
                cur_sys.gen_slope_per_kwh = float(f_spec["slope_per_kwh"])
                cur_sys.gen_intercept_per_kw_rated = float(f_spec["intercept_per_kw_rated"])
                cur_sys.generator_min_load_pct = float(p_data["min_load"])
                st.session_state["comb_generator_rated_kw_num"] = cur_sys.generator_rated_kw
                st.session_state["comb_generator_fuel_type_select"] = cur_sys.fuel_type
                st.session_state["comb_generator_min_load_num"] = int(round(cur_sys.generator_min_load_pct))
                st.session_state.pop("comb_cached_excel_bytes", None)
                st.rerun()

    # Block 3: Generator Hardware & Operating Limits Form
    with st.container(border=True):
        st.markdown("##### :material/tune: 3. Generator Size & Settings")
        with st.form("comb_generator_form"):
            gc1, gc2, gc3, gc4 = st.columns(4)
            with gc1:
                raw_gen_kw = float(cur_sys.generator_rated_kw)
                max_gen_kw = max(100000.0, raw_gen_kw * 2)
                safe_gen_kw = min(max_gen_kw, max(10.0, raw_gen_kw))
                gen_kw_val = st.number_input(
                    "Generator Power (kW)",
                    min_value=10.0,
                    max_value=max_gen_kw,
                    value=safe_gen_kw,
                    step=10.0,
                    disabled=not is_active,
                    key="comb_generator_rated_kw_num",
                    help="Rated continuous prime power output of the generator.",
                )
            with gc2:
                fuel_keys = list(FUEL_SPECS.keys())
                fuel_idx = fuel_keys.index(cur_sys.fuel_type) if cur_sys.fuel_type in fuel_keys else 0
                fuel_type_val = st.selectbox(
                    "Fuel Type",
                    options=fuel_keys,
                    index=fuel_idx,
                    disabled=not is_active,
                    key="comb_generator_fuel_type_select",
                )
            with gc3:
                gen_min_pct_val = st.slider(
                    "Minimum Load (%)",
                    min_value=15,
                    max_value=50,
                    value=int(round(cur_sys.generator_min_load_pct)),
                    step=5,
                    disabled=not is_active,
                    key="comb_generator_min_load_num",
                    help="Prevents engine damage from light-load operation by enforcing minimum loading.",
                )
            with gc4:
                gen_deg_val = st.number_input(
                    "Fuel Drift (%/yr)",
                    min_value=0.0,
                    max_value=5.0,
                    value=float(getattr(cur_sys, "generator_annual_deg_pct", 0.0)),
                    step=0.1,
                    format="%.2f",
                    disabled=not is_active,
                    key="comb_generator_annual_deg_num",
                    help="Optional annual increase in fuel consumption rate due to engine aging (default 0.0%/yr for peaking standby).",
                )

            st.write("")
            gen_submitted = st.form_submit_button(
                "Update Generator Settings & Run Simulation",
                icon=":material/refresh:",
                type="primary",
                use_container_width=True,
                disabled=not is_active,
            )

        if gen_submitted:
            cur_sys.generator_rated_kw = float(gen_kw_val)
            cur_sys.generator_min_load_pct = float(gen_min_pct_val)
            cur_sys.generator_annual_deg_pct = float(gen_deg_val)
            cur_sys.fuel_type = str(fuel_type_val)
            f_spec = FUEL_SPECS.get(cur_sys.fuel_type, FUEL_SPECS["Diesel"])
            cur_sys.gen_slope_per_kwh = float(f_spec["slope_per_kwh"])
            cur_sys.gen_intercept_per_kw_rated = float(f_spec["intercept_per_kw_rated"])
            st.session_state.pop("comb_cached_excel_bytes", None)
