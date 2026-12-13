"""
Coordinated mix preset buttons and preview comparison ledger for Subtab 5
(`ui_sandbox/Combined_sandbox/ui/tabs/system_overview/mix_planner.py`).
"""

import pandas as pd
import streamlit as st

try:
    from ui_sandbox.Currentsituation_sandbox.engine.config_and_models import LoadSeries2025
except ImportError:
    from current_model.ui_sandbox.Currentsituation_sandbox.engine.config_and_models import LoadSeries2025

from ....domain.models import (
    CombinedSystemConfig,
    InteractionRulesConfig,
    SystemUtilizationDiagnostics,
)
from ....simulation.analysis import compute_coordinated_mix_sizing
from .mix_state_actions import _apply_system_mix_to_state


def render_mix_quick_preset_buttons(
    load_series: LoadSeries2025,
    cur_sys: CombinedSystemConfig,
    cur_rules: InteractionRulesConfig,
    sim_res,
    diag: SystemUtilizationDiagnostics,
    eff_sol_share_pct: float,
) -> None:
    """Renders the 4 direct 1-click system mix right-sizing buttons."""
    can_trim_bess = bool(
        diag.bess_enabled
        and diag.bess_right_sized_kwh >= 10.0
        and diag.bess_installed_kwh > diag.bess_right_sized_kwh + 10.0
    )
    p1, p2, p3, p4 = st.columns(4)
    with p1:
        trim_help = (
            f"Shrinks Battery energy from {diag.bess_installed_kwh:,.0f} kWh to "
            f"{diag.bess_right_sized_kwh:,.0f} kWh while keeping {diag.bess_installed_kw:,.1f} kW peak power."
            if can_trim_bess
            else "Battery already closely matches its peak depth (or is off)."
        )
        if st.button(
            "Trim Unused Battery Capacity",
            icon=":material/content_cut:",
            disabled=not can_trim_bess,
            help=trim_help,
            use_container_width=True,
            key="comb_btn_trim_bess",
        ):
            _apply_system_mix_to_state(
                cur_sys=cur_sys,
                grid_limit_kw=float(cur_sys.grid_limit_kw),
                solar_enabled=bool(cur_sys.enable_solar),
                solar_share_pct=eff_sol_share_pct,
                solar_kwp=float(sim_res.solar_derivation.installed_kwp),
                battery_enabled=True,
                battery_capacity_kwh=float(diag.bess_right_sized_kwh),
                battery_power_kw=float(cur_sys.battery_power_kw),
                generator_enabled=bool(cur_sys.enable_generator),
                generator_rated_kw=float(cur_sys.generator_rated_kw),
                solar_sizing_method=cur_sys.solar_sizing_method,
                inverter_ac_limit_kw=cur_sys.inverter_ac_limit_kw,
            )

    with p2:
        if st.button(
            "Compact 2h Battery + Generator Backup",
            icon=":material/auto_fix_high:",
            help="Pairs a compact 2h daily/solar Battery with an auto-sized Generator for extended peak clusters.",
            use_container_width=True,
            key="comb_btn_hybrid_2h",
        ):
            rec_2h = compute_coordinated_mix_sizing(
                load_kw=load_series.power_kw,
                system_cfg=cur_sys,
                rules_cfg=cur_rules,
                strategy_key="hybrid_2h",
                target_grid_limit_kw=float(cur_sys.grid_limit_kw),
                solar_share_pct=eff_sol_share_pct,
                solar_enabled=bool(cur_sys.enable_solar),
                bess_duration_hours=2.0,
                gen_cover_remaining_peaks=True,
                is_gap=getattr(load_series, "is_gap", None),
            )
            _apply_system_mix_to_state(
                cur_sys=cur_sys,
                grid_limit_kw=rec_2h.grid_limit_kw,
                solar_enabled=bool(cur_sys.enable_solar),
                solar_share_pct=eff_sol_share_pct,
                solar_kwp=float(sim_res.solar_derivation.installed_kwp) if cur_sys.enable_solar else 0.0,
                battery_enabled=rec_2h.battery_enabled,
                battery_capacity_kwh=rec_2h.battery_capacity_kwh,
                battery_power_kw=rec_2h.battery_power_kw,
                generator_enabled=rec_2h.generator_enabled,
                generator_rated_kw=rec_2h.generator_rated_kw,
                solar_sizing_method=cur_sys.solar_sizing_method,
                inverter_ac_limit_kw=cur_sys.inverter_ac_limit_kw,
            )

    with p3:
        if st.button(
            "100% Battery (No Generator)",
            icon=":material/battery_charging_full:",
            help="Removes the Generator and sizes Battery kWh + kW for 0.0 hrs overload.",
            use_container_width=True,
            key="comb_btn_bess_only",
        ):
            rec_bess = compute_coordinated_mix_sizing(
                load_kw=load_series.power_kw,
                system_cfg=cur_sys,
                rules_cfg=cur_rules,
                strategy_key="pure_battery_100",
                target_grid_limit_kw=float(cur_sys.grid_limit_kw),
                solar_share_pct=eff_sol_share_pct,
                solar_enabled=bool(cur_sys.enable_solar),
                bess_duration_hours=2.0,
                gen_cover_remaining_peaks=False,
                is_gap=getattr(load_series, "is_gap", None),
            )
            _apply_system_mix_to_state(
                cur_sys=cur_sys,
                grid_limit_kw=rec_bess.grid_limit_kw,
                solar_enabled=bool(cur_sys.enable_solar),
                solar_share_pct=eff_sol_share_pct,
                solar_kwp=float(sim_res.solar_derivation.installed_kwp) if cur_sys.enable_solar else 0.0,
                battery_enabled=rec_bess.battery_enabled,
                battery_capacity_kwh=rec_bess.battery_capacity_kwh,
                battery_power_kw=rec_bess.battery_power_kw,
                generator_enabled=False,
                generator_rated_kw=0.0,
                solar_sizing_method=cur_sys.solar_sizing_method,
                inverter_ac_limit_kw=cur_sys.inverter_ac_limit_kw,
            )

    with p4:
        if st.button(
            "100% Generator (No Battery)",
            icon=":material/local_gas_station:",
            help="Removes the Battery and sizes Generator kW for 0.0 hrs overload.",
            use_container_width=True,
            key="comb_btn_gen_only",
        ):
            rec_gen = compute_coordinated_mix_sizing(
                load_kw=load_series.power_kw,
                system_cfg=cur_sys,
                rules_cfg=cur_rules,
                strategy_key="pure_generator_100",
                target_grid_limit_kw=float(cur_sys.grid_limit_kw),
                solar_share_pct=eff_sol_share_pct,
                solar_enabled=bool(cur_sys.enable_solar),
                bess_duration_hours=2.0,
                gen_cover_remaining_peaks=True,
                is_gap=getattr(load_series, "is_gap", None),
            )
            _apply_system_mix_to_state(
                cur_sys=cur_sys,
                grid_limit_kw=rec_gen.grid_limit_kw,
                solar_enabled=bool(cur_sys.enable_solar),
                solar_share_pct=eff_sol_share_pct,
                solar_kwp=float(sim_res.solar_derivation.installed_kwp) if cur_sys.enable_solar else 0.0,
                battery_enabled=False,
                battery_capacity_kwh=0.0,
                battery_power_kw=0.0,
                generator_enabled=rec_gen.generator_enabled,
                generator_rated_kw=rec_gen.generator_rated_kw,
                solar_sizing_method=cur_sys.solar_sizing_method,
                inverter_ac_limit_kw=cur_sys.inverter_ac_limit_kw,
            )


def render_mix_preview_table(sim_res, diag: SystemUtilizationDiagnostics) -> None:
    """Renders the Current System vs. Proposed Mix Preview table when cached."""
    preview_bundle = st.session_state.get("comb_mix_preview_bundle")
    if not (isinstance(preview_bundle, dict) and "diag" in preview_bundle):
        return

    p_cfg: CombinedSystemConfig = preview_bundle["cfg"]
    p_sim = preview_bundle["sim"]
    p_diag: SystemUtilizationDiagnostics = preview_bundle["diag"]

    st.markdown("**Current System vs. Proposed Mix Preview**")
    comp_rows = [
        {
            "Parameter / Outcome": "Grid Limit",
            "Current System": f"{diag.grid_limit_kw:,.0f} kW",
            "Proposed Mix": f"{p_diag.grid_limit_kw:,.0f} kW",
            "Change": f"{p_diag.grid_limit_kw - diag.grid_limit_kw:+,.0f} kW",
        },
        {
            "Parameter / Outcome": "Solar Array",
            "Current System": f"{diag.solar_installed_kwp:,.1f} kWp" if diag.solar_enabled else "Off",
            "Proposed Mix": f"{p_diag.solar_installed_kwp:,.1f} kWp" if p_diag.solar_enabled else "Off",
            "Change": f"{p_diag.solar_installed_kwp - diag.solar_installed_kwp:+,.1f} kWp",
        },
        {
            "Parameter / Outcome": "Battery System",
            "Current System": (
                f"{diag.bess_installed_kwh:,.0f} kWh / {diag.bess_installed_kw:,.1f} kW"
                if diag.bess_enabled
                else "Off"
            ),
            "Proposed Mix": (
                f"{p_diag.bess_installed_kwh:,.0f} kWh / {p_diag.bess_installed_kw:,.1f} kW"
                if p_diag.bess_enabled
                else "Off"
            ),
            "Change": f"{p_diag.bess_installed_kwh - diag.bess_installed_kwh:+,.0f} kWh",
        },
        {
            "Parameter / Outcome": "Generator Power",
            "Current System": f"{diag.gen_rated_kw:,.1f} kW" if diag.gen_enabled else "Off",
            "Proposed Mix": f"{p_diag.gen_rated_kw:,.1f} kW" if p_diag.gen_enabled else "Off",
            "Change": f"{p_diag.gen_rated_kw - diag.gen_rated_kw:+,.1f} kW",
        },
        {
            "Parameter / Outcome": "Supply Split (Grid / Sol / Bat / Gen)",
            "Current System": (
                f"{diag.grid_direct_pct:.0f}% / {diag.solar_direct_pct:.0f}% / "
                f"{diag.battery_discharge_pct:.0f}% / {diag.generator_direct_pct:.0f}%"
            ),
            "Proposed Mix": (
                f"{p_diag.grid_direct_pct:.0f}% / {p_diag.solar_direct_pct:.0f}% / "
                f"{p_diag.battery_discharge_pct:.0f}% / {p_diag.generator_direct_pct:.0f}%"
            ),
            "Change": "-",
        },
        {
            "Parameter / Outcome": "Battery Capacity Utilization",
            "Current System": f"{diag.bess_capacity_utilization_pct:.1f}%" if diag.bess_enabled else "Off",
            "Proposed Mix": f"{p_diag.bess_capacity_utilization_pct:.1f}%" if p_diag.bess_enabled else "Off",
            "Change": (
                f"{p_diag.bess_capacity_utilization_pct - diag.bess_capacity_utilization_pct:+.1f} pp"
                if diag.bess_enabled and p_diag.bess_enabled
                else "-"
            ),
        },
        {
            "Parameter / Outcome": "Remaining Overload",
            "Current System": f"{sim_res.kpis.remaining_overload_hours:.1f} hrs ({diag.unmet_overload_kwh:,.0f} kWh)",
            "Proposed Mix": f"{p_sim.kpis.remaining_overload_hours:.1f} hrs ({p_diag.unmet_overload_kwh:,.0f} kWh)",
            "Change": f"{p_sim.kpis.remaining_overload_hours - sim_res.kpis.remaining_overload_hours:+.1f} hrs",
        },
    ]
    st.dataframe(pd.DataFrame(comp_rows), use_container_width=True, hide_index=True)

    if p_cfg.enable_battery and p_diag.bess_capacity_utilization_pct < 65.0 and p_diag.bess_right_sized_kwh + 10.0 < p_diag.bess_installed_kwh:
        st.info(
            f"Proposed Battery uses {p_diag.bess_max_depth_used_kwh:,.0f} of "
            f"{p_diag.bess_usable_window_kwh:,.0f} kWh usable ({p_diag.bess_capacity_utilization_pct:.1f}%). "
            f"~{p_diag.bess_right_sized_kwh:,.0f} kWh would cover the same peaks without unused reserve.",
            icon=":material/tips_and_updates:",
        )
