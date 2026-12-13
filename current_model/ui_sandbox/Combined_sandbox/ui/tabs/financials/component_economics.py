"""
Subtab 6.2 Isolated Solar, Battery, and Generator economics fragment
(`ui_sandbox/Combined_sandbox/ui/tabs/financials/component_economics.py`).
"""

import streamlit as st

try:
    from ui.common.cards import render_kpi_card
except ImportError:
    from current_model.ui.common.cards import render_kpi_card

from ....charts import (
    create_battery_isolated_financial_figure,
    create_generator_isolated_financial_figure,
    create_solar_isolated_financial_figure,
)
from ....domain.formatting import fmt_num
from ....domain.models import CombinedSystemConfig
from .pillar_helpers import _curr_prefix, _fmt_curr, _get_curr_code, _rename_df_currency_cols


@st.fragment
def _render_isolated_component_economics_fragment(sim_res, cur_sys: CombinedSystemConfig) -> None:
    """Isolated Solar, Battery, and Generator economics with KPIs, Plotly charts, and 12-month tables."""
    fk = sim_res.financial_kpis
    kpis = sim_res.kpis
    if fk is None:
        return
    curr = _get_curr_code(sim_res)

    st.markdown("##### :material/analytics: Isolated Hardware Economics (Charts & 12-Month Tables)")
    st.caption(
        "Inspect standalone economics for Solar, Battery, and Generator individually. Each expander shows "
        "asset-level CAPEX, value created, OPEX, and monthly numbers for exact verification."
    )

    with st.expander(":material/wb_sunny: Isolated Solar Economics (Chart & 12-Month Table)", expanded=False):
        if not cur_sys.enable_solar:
            st.info(":material/info: Enable **Solar PV** in Tab 2 or Tab 5 to view isolated solar economics.")
        else:
            sol_pb = f"{fmt_num(fk.solar_isolated_payback_years, 1)} yrs" if fk.solar_isolated_payback_years is not None else "N/A"
            sc1, sc2, sc3, sc4 = st.columns(4)
            with sc1:
                render_kpi_card(
                    title="Solar CAPEX",
                    value=_fmt_curr(fk.solar_capex_eur, curr),
                    subtext=f"{fmt_num(sim_res.solar_derivation.installed_kwp, 1)} kWp installed",
                    status="default",
                )
            with sc2:
                render_kpi_card(
                    title="Gross Annual Solar Value",
                    value=f"{_fmt_curr(fk.solar_gross_value_y1_eur, curr)} / yr",
                    subtext=f"Direct + Battery-shifted + {_fmt_curr(fk.solar_export_revenue_eur, curr)} export",
                    status="ok",
                )
            with sc3:
                render_kpi_card(
                    title="Net Annual Solar Value (after OPEX)",
                    value=f"{_fmt_curr(fk.solar_net_value_y1_eur, curr, signed=True)} / yr",
                    subtext=f"Annual OPEX: {_fmt_curr(fk.solar_om_eur, curr)}/yr",
                    status="ok" if fk.solar_net_value_y1_eur > 0 else "alert",
                )
            with sc4:
                render_kpi_card(
                    title="Payback Period & LCOE",
                    value=f"{sol_pb} | {_curr_prefix(curr)}{fmt_num(fk.solar_isolated_lcoe_eur_kwh, 3)}/kWh",
                    subtext=f"15Y annualized cost across {fmt_num(kpis.solar_total_generation_kwh / 1000.0, 1)} MWh/yr",
                    status="ok" if fk.solar_isolated_payback_years is not None else "default",
                )
            st.plotly_chart(
                create_solar_isolated_financial_figure(sim_res),
                use_container_width=True,
                config={"scrollZoom": False, "displayModeBar": "hover", "responsive": True},
                key="comb_iso_solar_chart",
            )
            if sim_res.solar_fin_monthly_df is not None and not sim_res.solar_fin_monthly_df.empty:
                st.dataframe(_rename_df_currency_cols(sim_res.solar_fin_monthly_df, curr), use_container_width=True, hide_index=True)

    with st.expander(":material/battery_charging_full: Isolated Battery Economics (Chart & 12-Month Table)", expanded=False):
        if not cur_sys.enable_battery:
            st.info(":material/info: Enable **Battery Storage** in Tab 3 or Tab 5 to view isolated battery economics.")
        else:
            bat_pb = f"{fmt_num(fk.battery_isolated_payback_years, 1)} yrs" if fk.battery_isolated_payback_years is not None else "N/A"
            bc1, bc2, bc3, bc4 = st.columns(4)
            with bc1:
                render_kpi_card(
                    title="Battery CAPEX",
                    value=_fmt_curr(fk.battery_capex_eur, curr),
                    subtext=f"{fmt_num(cur_sys.battery_capacity_kwh, 0)} kWh / {fmt_num(cur_sys.battery_power_kw, 0)} kW",
                    status="default",
                )
            with bc2:
                render_kpi_card(
                    title="Attributed Peak & Shift Value",
                    value=f"{_fmt_curr(fk.battery_gross_value_y1_eur, curr)} / yr",
                    subtext=f"Peak savings: {_fmt_curr(fk.battery_peak_savings_y1_eur, curr)} | Solar shift: {_fmt_curr(fk.solar_stored_value_y1_eur, curr)}",
                    status="ok" if fk.battery_gross_value_y1_eur > 0 else "default",
                )
            with bc3:
                render_kpi_card(
                    title="Net Annual Battery Value",
                    value=f"{_fmt_curr(fk.battery_net_value_y1_eur, curr, signed=True)} / yr",
                    subtext=f"OPEX: {_fmt_curr(fk.battery_om_eur, curr)} | Grid charge: {_fmt_curr(fk.battery_grid_charge_cost_y1_eur, curr)}",
                    status="ok" if fk.battery_net_value_y1_eur > 0 else "alert",
                )
            with bc4:
                render_kpi_card(
                    title="Payback Period & Cost/kWh",
                    value=f"{bat_pb} | {_curr_prefix(curr)}{fmt_num(fk.battery_cost_per_discharged_kwh, 3)}/kWh",
                    subtext=f"{fmt_num(kpis.battery_total_discharged_kwh, 0)} kWh discharged ({fmt_num(kpis.battery_equivalent_cycles, 1)} cyc/yr)",
                    status="ok" if fk.battery_isolated_payback_years is not None else "default",
                )
            st.plotly_chart(
                create_battery_isolated_financial_figure(sim_res),
                use_container_width=True,
                config={"scrollZoom": False, "displayModeBar": "hover", "responsive": True},
                key="comb_iso_battery_chart",
            )
            if sim_res.battery_fin_monthly_df is not None and not sim_res.battery_fin_monthly_df.empty:
                st.dataframe(_rename_df_currency_cols(sim_res.battery_fin_monthly_df, curr), use_container_width=True, hide_index=True)

    with st.expander(":material/settings_input_component: Isolated Generator Economics (Chart & 12-Month Table)", expanded=False):
        if not cur_sys.enable_generator:
            st.info(":material/info: Enable **Generator** in Tab 4 or Tab 5 to view isolated generator economics.")
        else:
            gen_pb = f"{fmt_num(fk.generator_isolated_payback_years, 1)} yrs" if fk.generator_isolated_payback_years is not None else "N/A"
            gc1, gc2, gc3, gc4 = st.columns(4)
            with gc1:
                render_kpi_card(
                    title="Generator CAPEX & Model",
                    value=_fmt_curr(fk.generator_capex_eur, curr),
                    subtext=f"{fmt_num(cur_sys.generator_rated_kw, 0)} kW ({sim_res.financial_config.generator_cost_model if sim_res.financial_config else 'Purchase'})",
                    status="default",
                )
            with gc2:
                render_kpi_card(
                    title="Attributed Peak & Penalty Savings",
                    value=f"{_fmt_curr(fk.generator_peak_savings_y1_eur, curr)} / yr",
                    subtext=f"{fmt_num(kpis.generator_total_generation_kwh, 0)} kWh generated in {fmt_num(kpis.generator_runtime_hours, 1)} hrs",
                    status="ok" if fk.generator_peak_savings_y1_eur > 0 else "default",
                )
            with gc3:
                render_kpi_card(
                    title="Annual OPEX (Fuel, Service & Rental)",
                    value=f"{_fmt_curr(fk.generator_total_opex_eur, curr)} / yr",
                    subtext=f"Fuel: {_fmt_curr(fk.generator_fuel_cost_eur, curr)} | Service: {_fmt_curr(fk.generator_maintenance_cost_eur, curr)} | Rent: {_fmt_curr(fk.generator_rental_cost_eur, curr)}",
                    status="default",
                )
            with gc4:
                render_kpi_card(
                    title="Net Impact & Cost/kWh",
                    value=f"{_fmt_curr(fk.generator_net_value_y1_eur, curr, signed=True)} | {_curr_prefix(curr)}{fmt_num(fk.generator_cost_per_kwh, 3)}/kWh",
                    subtext=f"Payback period: {gen_pb}",
                    status="ok" if fk.generator_net_value_y1_eur >= 0 else "alert",
                )
            st.plotly_chart(
                create_generator_isolated_financial_figure(sim_res),
                use_container_width=True,
                config={"scrollZoom": False, "displayModeBar": "hover", "responsive": True},
                key="comb_iso_generator_chart",
            )
            if sim_res.generator_fin_monthly_df is not None and not sim_res.generator_fin_monthly_df.empty:
                st.dataframe(_rename_df_currency_cols(sim_res.generator_fin_monthly_df, curr), use_container_width=True, hide_index=True)
