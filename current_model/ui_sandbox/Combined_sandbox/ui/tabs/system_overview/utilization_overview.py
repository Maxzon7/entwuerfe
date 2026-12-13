"""
Reusable Supply Mix Pie Chart & Component Utilization Breakdown
(`ui_sandbox/Combined_sandbox/ui/tabs/system_overview/utilization_overview.py`).
"""

from typing import List
import pandas as pd
import streamlit as st

from ....charts import (
    create_component_utilization_bars_figure,
    create_supply_mix_pie_figure,
    get_or_build_figure,
)
from ....domain.models import SystemUtilizationDiagnostics
from ....simulation.analysis import compute_system_utilization_diagnostics


@st.fragment
def render_supply_mix_and_utilization_overview(
    sim_res,
    key_prefix: str = "subtab5",
) -> None:
    """
    Reusable Supply Mix Pie Chart & Component Utilization Breakdown.
    Shared by Subtab 5 (System Mix & Rules) and Subtab 6 (Financials).
    """
    diag: SystemUtilizationDiagnostics = compute_system_utilization_diagnostics(sim_res)

    with st.container(border=True):
        st.markdown("##### :material/donut_large: 1. Where Your Electricity Comes From & How Much You Use It")
        st.caption(
            "Left: exact electricity supply shares covering your annual consumption. "
            "Right: how much of each installed asset's capacity is actively used vs. sitting idle."
        )

        col_mix, col_util = st.columns([1.0, 1.15])

        fig_cache = st.session_state.setdefault("comb_figure_cache", {})
        cur_disp_fp = st.session_state.get("comb_dispatch_fp")

        with col_mix:
            st.markdown("**a) Electricity Supply Mix**")
            fig_pie = get_or_build_figure(
                fig_cache,
                "supply_mix_pie",
                (cur_disp_fp, 340),
                lambda: create_supply_mix_pie_figure(diag, height=340),
            )
            st.plotly_chart(
                fig_pie,
                use_container_width=True,
                key=f"{key_prefix}_supply_mix_pie_chart",
            )

            mix_rows = [
                {
                    "Source": "Grid Direct",
                    "Energy (MWh/yr)": round(diag.grid_direct_kwh / 1000.0, 1),
                    "Share (%)": round(diag.grid_direct_pct, 1),
                    "Peak Contrib. (kW)": round(diag.grid_peak_import_kw, 1),
                },
                {
                    "Source": "Solar Direct",
                    "Energy (MWh/yr)": round(diag.solar_direct_kwh / 1000.0, 1),
                    "Share (%)": round(diag.solar_direct_pct, 1),
                    "Peak Contrib. (kW)": round(diag.solar_peak_contribution_kw, 1),
                },
                {
                    "Source": "Battery Discharge",
                    "Energy (MWh/yr)": round(diag.battery_discharge_kwh / 1000.0, 1),
                    "Share (%)": round(diag.battery_discharge_pct, 1),
                    "Peak Contrib. (kW)": round(diag.bess_peak_discharged_kw, 1),
                },
                {
                    "Source": "Generator Output",
                    "Energy (MWh/yr)": round(diag.generator_direct_kwh / 1000.0, 1),
                    "Share (%)": round(diag.generator_direct_pct, 1),
                    "Peak Contrib. (kW)": round(diag.gen_peak_used_kw, 1),
                },
            ]
            st.dataframe(
                pd.DataFrame(mix_rows),
                use_container_width=True,
                hide_index=True,
                column_config={
                    "Energy (MWh/yr)": st.column_config.NumberColumn(format="%.1f MWh"),
                    "Share (%)": st.column_config.NumberColumn(format="%.1f%%"),
                    "Peak Contrib. (kW)": st.column_config.NumberColumn(format="%.1f kW"),
                },
            )

            if diag.battery_discharge_kwh > 0.5:
                st.caption(
                    f"Battery discharge origin: {diag.solar_via_battery_kwh / 1000.0:,.1f} MWh/yr "
                    f"from solar surplus + {diag.grid_or_gen_via_battery_kwh / 1000.0:,.1f} MWh/yr "
                    f"from grid/generator recharging."
                )

            if diag.unmet_overload_kwh > 0.5:
                st.warning(
                    f"Remaining unmet overload: {diag.unmet_overload_kwh:,.0f} kWh across "
                    f"{sim_res.kpis.remaining_overload_hours:.1f} hrs above the "
                    f"{diag.grid_limit_kw:,.0f} kW Grid Limit.",
                    icon=":material/warning:",
                )
            else:
                st.success(
                    f"Grid Limit ({diag.grid_limit_kw:,.0f} kW) met with 0.0 hrs remaining overload.",
                    icon=":material/check_circle:",
                )

        with col_util:
            st.markdown("**b) Component Utilization & Right-Sizing Check**")
            fig_bars = get_or_build_figure(
                fig_cache,
                "component_util_bars",
                (cur_disp_fp, 340),
                lambda: create_component_utilization_bars_figure(diag, height=340),
            )
            st.plotly_chart(
                fig_bars,
                use_container_width=True,
                key=f"{key_prefix}_component_util_bars_chart",
            )

            bullets: List[str] = []
            if diag.solar_enabled and diag.solar_installed_kwp > 0:
                used_sol_mwh = (diag.solar_used_direct_kwh + diag.solar_used_via_battery_kwh) / 1000.0
                exp_sol_mwh = diag.solar_exported_unused_kwh / 1000.0
                bullets.append(
                    f"- **Solar ({diag.solar_installed_kwp:,.1f} kWp):** "
                    f"**{used_sol_mwh:,.1f} MWh/yr ({diag.solar_utilization_pct:.1f}%)** used on-site "
                    f"({diag.solar_used_direct_kwh / 1000.0:,.1f} MWh direct + "
                    f"{diag.solar_used_via_battery_kwh / 1000.0:,.1f} MWh via battery); "
                    f"**{exp_sol_mwh:,.1f} MWh/yr** exported/unused."
                )
            else:
                bullets.append("- **Solar:** Inactive.")

            if diag.bess_enabled and diag.bess_installed_kwh > 0:
                if diag.bess_capacity_utilization_pct < 65.0 and diag.bess_right_sized_kwh + 10.0 < diag.bess_installed_kwh:
                    trim_hint = (
                        f" Trimming to **~{diag.bess_right_sized_kwh:,.0f} kWh** removes untouched "
                        "dead capacity while keeping zero extra overload."
                    )
                else:
                    trim_hint = " Storage depth fits the active load profile."
                bullets.append(
                    f"- **Battery Storage ({diag.bess_installed_kwh:,.0f} kWh / {diag.bess_installed_kw:,.1f} kW):** Max "
                    f"**{diag.bess_max_depth_used_kwh:,.0f} kWh** used out of "
                    f"**{diag.bess_usable_window_kwh:,.0f} kWh** usable "
                    f"(**{diag.bess_capacity_utilization_pct:.1f}%** used, "
                    f"SoC {diag.bess_min_soc_reached_pct:.1f}%–{diag.bess_max_soc_reached_pct:.1f}%, "
                    f"{diag.bess_cycles_per_yr:.1f} cyc/yr) -> "
                    f"**{diag.bess_unused_usable_kwh:,.0f} kWh** stayed unused all year.{trim_hint}"
                )
            else:
                bullets.append("- **Battery:** Inactive.")

            if diag.gen_enabled and diag.gen_rated_kw > 0:
                bullets.append(
                    f"- **Generator ({diag.gen_rated_kw:,.1f} kW):** Peak output "
                    f"**{diag.gen_peak_used_kw:,.1f} kW ({diag.gen_power_utilization_pct:.1f}%)** "
                    f"across **{diag.gen_runtime_hours:,.1f} hrs/yr** "
                    f"({diag.gen_starts_count} starts, {diag.gen_energy_kwh / 1000.0:,.1f} MWh/yr)."
                )
            else:
                bullets.append("- **Generator:** Inactive.")

            st.markdown("\n".join(bullets))
