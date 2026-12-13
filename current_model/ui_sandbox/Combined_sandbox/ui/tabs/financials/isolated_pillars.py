"""
Monthly Grid Bill Progression and Isolated Contract Pillar Deep-Dive fragments
(`ui_sandbox/Combined_sandbox/ui/tabs/financials/isolated_pillars.py`).
"""

import pandas as pd
import streamlit as st

try:
    from ui.common.cards import render_kpi_card
except ImportError:
    from current_model.ui.common.cards import render_kpi_card

from ....charts import (
    build_financial_chart_fp,
    create_dso_isolated_breakdown_figure,
    create_monthly_grid_bill_progression_figure,
    create_supplier_isolated_breakdown_figure,
    create_tax_isolated_breakdown_figure,
    get_or_build_figure,
)
from ....domain.formatting import fmt_num
from .pillar_helpers import _fmt_curr, _get_curr_code, _rename_df_currency_cols


@st.fragment
def _render_monthly_grid_bill_progression_fragment(sim_res) -> None:
    """Isolates 12-Month Electricity & Grid Bill progression chart & ledger inside a fragment."""
    curr = _get_curr_code(sim_res)
    c_lbl = "€" if curr == "EUR" else curr
    with st.container(border=True):
        st.markdown("##### :material/calendar_month: 3. Monthly Costs")
        view_mode = st.radio(
            "Monthly Progression Perspective",
            options=[
                "Combined System Bill",
                "Current Situation Bill",
                "Monthly Bill Comparison",
            ],
            index=0,
            horizontal=True,
            key="comb_fin_monthly_grid_view_mode",
            label_visibility="collapsed",
        )

        mc_col1, mc_col2 = st.columns([0.52, 0.48], gap="medium")
        with mc_col1:
            fig_cache = st.session_state.setdefault("comb_figure_cache", {})
            fin_fp = build_financial_chart_fp(sim_res)
            fig_monthly = get_or_build_figure(
                fig_cache,
                "fin_grid_bill_prog",
                (fin_fp, str(view_mode)),
                lambda: create_monthly_grid_bill_progression_figure(sim_res, view_mode=view_mode),
            )
            st.plotly_chart(
                fig_monthly,
                use_container_width=True,
                config={"scrollZoom": False, "displayModeBar": "hover", "responsive": True},
                key=f"comb_fin_monthly_grid_chart_{view_mode.lower().replace(' ', '_')}",
            )

        with mc_col2:
            m_df = sim_res.monthly_cost_df
            if m_df is not None and not m_df.empty:
                stmt_rows = []
                for _, r in m_df.iterrows():
                    comb_grid = (
                        float(r["Combined Grid Energy & Taxes (€)"])
                        + float(r["Combined Network & Standing (€)"])
                        + float(r["Combined Overload Penalty (€)"])
                    )
                    base_bill = float(r["Current situation Total (€)"])
                    dso_val = (
                        float(r["Combined DSO Total (€)"])
                        if "Combined DSO Total (€)" in m_df.columns
                        else float(r["Combined Network & Standing (€)"])
                    )
                    supp_tax = (
                        float(r["Combined Supply & Tax (€)"])
                        if "Combined Supply & Tax (€)" in m_df.columns
                        else float(r["Combined Grid Energy & Taxes (€)"])
                    )
                    stmt_rows.append({
                        "Month": str(r["Month"]),
                        "Peak (kW)": round(float(r.get("Combined Grid Peak (kW)", 0.0)), 1),
                        "Grid Import (kWh)": round(float(r.get("Combined Grid Import (kWh)", 0.0)), 0),
                        f"Grid DSO ({c_lbl})": round(dso_val, 0),
                        f"Supply & Tax ({c_lbl})": round(supp_tax, 0),
                        f"Penalty ({c_lbl})": round(float(r["Combined Overload Penalty (€)"]), 0),
                        f"With System ({c_lbl})": round(comb_grid, 0),
                        f"Savings ({c_lbl})": round(base_bill - comb_grid, 0),
                    })
                st.dataframe(
                    pd.DataFrame(stmt_rows),
                    use_container_width=True,
                    hide_index=True,
                    height=370,
                )


@st.fragment
def _render_isolated_pillar_deep_dive_fragment(sim_res) -> None:
    """Collapsible isolated contract breakdown (Grid vs. Supplier vs. Taxes) with chart & monthly table."""
    fk = sim_res.financial_kpis
    fc = getattr(sim_res, "financial_config", None)
    if fk is None:
        return
    curr = _get_curr_code(sim_res)

    with st.expander(":material/troubleshoot: 4. Detailed Breakdown by Bill Part (Chart & Monthly Table)", expanded=False):
        st.caption(
            "Inspect each part of your electricity bill separately — with charts and monthly verification numbers."
        )
        pillar_choice = st.radio(
            "Select Contract Part",
            options=[
                "Grid Operator Contract Only (DSO)",
                "Energy Supplier Contract Only (Retailer)",
                "Metering & Statutory Taxes Only",
            ],
            horizontal=True,
            key="comb_fin_iso_pillar_radio",
        )

        if pillar_choice == "Grid Operator Contract Only (DSO)":
            d1, d2, d3, d4 = st.columns(4)
            with d1:
                render_kpi_card(
                    title="Current DSO Annual Bill",
                    value=f"{_fmt_curr(fk.baseline_pillar2_dso_eur, curr)} / yr",
                    subtext=f"Connection + Transport: {_fmt_curr(fk.baseline_dso_connection_eur + fk.baseline_dso_transport_fixed_eur, curr)}",
                    status="default",
                )
            with d2:
                render_kpi_card(
                    title="With System DSO Bill",
                    value=f"{_fmt_curr(fk.combined_pillar2_dso_eur, curr)} / yr",
                    subtext=f"Peaks: {_fmt_curr(fk.combined_dso_peak_eur, curr)} | Cap: {_fmt_curr(fk.combined_dso_capacity_eur, curr)}",
                    status="ok" if fk.dso_savings_eur >= 0 else "default",
                )
            with d3:
                render_kpi_card(
                    title="Isolated DSO Savings",
                    value=f"{_fmt_curr(fk.dso_savings_eur, curr, signed=True)} / yr",
                    subtext=f"{fmt_num(fk.dso_savings_pct, 1, signed=True)}% vs. current DSO contract",
                    status="ok" if fk.dso_savings_eur > 0 else ("alert" if fk.dso_savings_eur < 0 else "default"),
                )
            with d4:
                render_kpi_card(
                    title="Contract Breach Months",
                    value=f"{fk.combined_dso_breach_months} / 12 mos",
                    subtext=f"Current: {fk.baseline_dso_breach_months} mos above limit",
                    status="ok" if fk.combined_dso_breach_months == 0 else "alert",
                )
            st.plotly_chart(
                create_dso_isolated_breakdown_figure(sim_res),
                use_container_width=True,
                config={"scrollZoom": False, "displayModeBar": "hover", "responsive": True},
                key="comb_iso_dso_chart",
            )
            if sim_res.dso_monthly_df is not None and not sim_res.dso_monthly_df.empty:
                st.dataframe(_rename_df_currency_cols(sim_res.dso_monthly_df, curr), use_container_width=True, hide_index=True)

        elif pillar_choice == "Energy Supplier Contract Only (Retailer)":
            if fc is not None and not getattr(fc, "enable_pillar_1_supplier", True):
                st.info(
                    ":material/info: Separate Energy Supplier charges are currently **bypassed** because this contract uses a single combined utility bill (energy & grid are billed together under Grid Operator DSO)."
                )
            s1, s2, s3, s4 = st.columns(4)
            with s1:
                render_kpi_card(
                    title="Current Supplier Bill",
                    value=f"{_fmt_curr(fk.baseline_pillar1_supply_eur, curr)} / yr",
                    subtext=f"Peak HT: {_fmt_curr(fk.baseline_supply_peak_ht_eur, curr)} | NT: {_fmt_curr(fk.baseline_supply_offpeak_nt_eur, curr)}",
                    status="default",
                )
            with s2:
                render_kpi_card(
                    title="With System Supplier Bill",
                    value=f"{_fmt_curr(fk.combined_pillar1_supply_eur, curr)} / yr",
                    subtext=f"Peak HT: {_fmt_curr(fk.combined_supply_peak_ht_eur, curr)} | NT: {_fmt_curr(fk.combined_supply_offpeak_nt_eur, curr)}",
                    status="ok" if fk.supplier_savings_eur >= 0 else "default",
                )
            with s3:
                render_kpi_card(
                    title="Isolated Supplier Savings",
                    value=f"{_fmt_curr(fk.supplier_savings_eur, curr, signed=True)} / yr",
                    subtext=f"{fmt_num(fk.supplier_savings_pct, 1, signed=True)}% energy cost change",
                    status="ok" if fk.supplier_savings_eur > 0 else "default",
                )
            with s4:
                render_kpi_card(
                    title="Export & Surcharge Impact",
                    value=f"+{_fmt_curr(fk.solar_export_revenue_eur, curr)} export",
                    subtext=f"Green cert. surcharge: {_fmt_curr(fk.combined_supply_gvo_eur, curr)}/yr",
                    status="ok" if fk.solar_export_revenue_eur > 0 else "default",
                )
            st.plotly_chart(
                create_supplier_isolated_breakdown_figure(sim_res),
                use_container_width=True,
                config={"scrollZoom": False, "displayModeBar": "hover", "responsive": True},
                key="comb_iso_supplier_chart",
            )
            if sim_res.supplier_monthly_df is not None and not sim_res.supplier_monthly_df.empty:
                st.dataframe(_rename_df_currency_cols(sim_res.supplier_monthly_df, curr), use_container_width=True, hide_index=True)

        else:
            cur_mt = fk.baseline_pillar3_metering_eur + fk.baseline_pillar4_taxes_eur
            sys_mt = fk.combined_pillar3_metering_eur + fk.combined_pillar4_taxes_eur
            t1, t2, t3, t4 = st.columns(4)
            with t1:
                render_kpi_card(
                    title="Current Metering & Taxes",
                    value=f"{_fmt_curr(cur_mt, curr)} / yr",
                    subtext=f"Gross tax: {_fmt_curr(fk.baseline_energy_tax_gross_eur, curr)} | Metering: {_fmt_curr(fk.baseline_pillar3_metering_eur, curr)}",
                    status="default",
                )
            with t2:
                render_kpi_card(
                    title="With System Metering & Taxes",
                    value=f"{_fmt_curr(sys_mt, curr)} / yr",
                    subtext=f"Net tax after credit: {_fmt_curr(fk.combined_energy_tax_eur, curr)}",
                    status="ok" if fk.tax_and_metering_savings_eur >= 0 else "default",
                )
            with t3:
                render_kpi_card(
                    title="Tax & Metering Savings",
                    value=f"{_fmt_curr(fk.tax_and_metering_savings_eur, curr, signed=True)} / yr",
                    subtext=f"Annual tax credit: -{_fmt_curr(abs(fk.combined_tax_credit_eur), curr)}/yr",
                    status="ok" if fk.tax_and_metering_savings_eur > 0 else "default",
                )
            with t4:
                render_kpi_card(
                    title="VAT & Gross Total (With System)",
                    value=f"{_fmt_curr(fk.combined_grid_gross_eur, curr)} / yr",
                    subtext=f"Net: {_fmt_curr(fk.combined_grid_total_eur, curr)} + VAT: {_fmt_curr(fk.combined_grid_vat_eur, curr)}",
                    status="default",
                )
            st.plotly_chart(
                create_tax_isolated_breakdown_figure(sim_res),
                use_container_width=True,
                config={"scrollZoom": False, "displayModeBar": "hover", "responsive": True},
                key="comb_iso_tax_chart",
            )
            if sim_res.tax_monthly_df is not None and not sim_res.tax_monthly_df.empty:
                st.dataframe(_rename_df_currency_cols(sim_res.tax_monthly_df, curr), use_container_width=True, hide_index=True)
