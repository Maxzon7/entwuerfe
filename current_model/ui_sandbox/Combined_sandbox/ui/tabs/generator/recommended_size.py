"""
Generator commercial model presets and Recommended Generator Size fragment (Block 1 of Subtab 4).
"""

import streamlit as st

from ....domain.models import DualGeneratorSizingResult
from ....state import _apply_gen_quick_size

GENERATOR_MODEL_PRESETS: dict = {
    "Custom Size (Manual kW)": {},
    "50 kW Small Diesel Backup (Cummins / Kohler 50 kVA)": {
        "kw": 50.0,
        "fuel": "Diesel",
        "min_load": 25.0,
    },
    "100 kW Medium Commercial Genset (Caterpillar DE110)": {
        "kw": 100.0,
        "fuel": "Diesel",
        "min_load": 25.0,
    },
    "200 kW Heavy Commercial Genset (CAT DE220 / MTU)": {
        "kw": 200.0,
        "fuel": "Diesel",
        "min_load": 25.0,
    },
    "500 kW Industrial Prime Power (Cummins QSK19)": {
        "kw": 500.0,
        "fuel": "Diesel",
        "min_load": 25.0,
    },
    "100 kW Natural Gas Continuous (Jenbacher / MAN)": {
        "kw": 100.0,
        "fuel": "Natural Gas",
        "min_load": 30.0,
    },
    "250 kW Clean HVO Biofuel (Volvo Penta)": {
        "kw": 250.0,
        "fuel": "HVO",
        "min_load": 25.0,
    },
}


@st.fragment
def _render_generator_reference_fragment(dual_gen: DualGeneratorSizingResult, is_active: bool) -> None:
    """Renders the interactive Mode A / Mode B reference box inside an isolated fragment to prevent full app reruns."""
    st.markdown("##### :material/electric_bolt: 1. Recommended Generator Size")
    st.caption(
        "Minimum generator size needed to cover peaks above the Grid Limit."
    )

    mode_options = [
        "Mode A – Standalone (Generator only)",
        "Mode B – Coupled (With active Solar / Battery & Rules)",
    ]
    cur_mode = st.session_state.get("comb_gen_ref_mode", "Mode B – Coupled (With active Solar / Battery & Rules)")
    sel_idx = 0 if cur_mode.startswith("Mode A") else 1
    selected_mode = st.radio(
        "Quick-Sizing Reference Mode",
        options=mode_options,
        index=sel_idx,
        horizontal=True,
        disabled=not is_active,
        key="comb_gen_ref_mode_radio",
    )
    st.session_state["comb_gen_ref_mode"] = selected_mode
    is_sa = selected_mode.startswith("Mode A")

    req_kw = dual_gen.standalone_100_kw if is_sa else dual_gen.coupled_100_kw
    req_mwh = dual_gen.standalone_energy_mwh if is_sa else dual_gen.coupled_energy_mwh
    req_longest = dual_gen.standalone_longest_run_hours if is_sa else dual_gen.coupled_longest_run_hours
    req_runtime = dual_gen.standalone_runtime_hours if is_sa else dual_gen.coupled_runtime_hours
    req_tank = dual_gen.standalone_fuel_tank_liters if is_sa else dual_gen.coupled_fuel_tank_liters

    # 4 Metric Cards
    gm1, gm2, gm3, gm4 = st.columns(4)
    with gm1:
        st.metric("Min. Required Generator Power", f"{req_kw:,.1f} kW")
    with gm2:
        st.metric("Annual Energy to Supply", f"{req_mwh:,.1f} MWh/yr")
    with gm3:
        st.metric(
            "Longest Continuous Run",
            f"{req_longest:,.1f} hrs",
            delta=f"Total: {req_runtime:,.1f} hrs/yr",
        )
    with gm4:
        st.metric(
            "Recommended Fuel Tank",
            f"{req_tank:,.0f} L",
            delta="Includes 48h emergency reserve",
        )

    # 3 Quick Apply Buttons
    st.caption(f"Apply Quick Size ({'Standalone: Full Peak' if is_sa else 'Coupled: Remaining Peak after Solar/Battery'}):")
    gq1, gq2, gq3 = st.columns(3)
    with gq1:
        if st.button(
            f"Apply 100% Zero-Overload ({req_kw:,.1f} kW)",
            icon=":material/bolt:",
            type="primary",
            use_container_width=True,
            disabled=not is_active,
            key="comb_gen_btn_apply_100",
        ):
            _apply_gen_quick_size(req_kw)
            st.rerun()
    with gq2:
        q80_kw = round(req_kw * 0.80, 1)
        if st.button(
            f"Apply 80% Quick-Size ({q80_kw:,.1f} kW)",
            use_container_width=True,
            disabled=not is_active,
            key="comb_gen_btn_apply_80",
        ):
            _apply_gen_quick_size(q80_kw)
            st.rerun()
    with gq3:
        q50_kw = round(req_kw * 0.50, 1)
        if st.button(
            f"Apply 50% Quick-Size ({q50_kw:,.1f} kW)",
            use_container_width=True,
            disabled=not is_active,
            key="comb_gen_btn_apply_50",
        ):
            _apply_gen_quick_size(q50_kw)
            st.rerun()
