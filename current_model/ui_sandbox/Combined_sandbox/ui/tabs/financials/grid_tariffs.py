"""
Subtab 6.1 Electricity Bill & Grid Tariffs orchestrator and Zone B Annual Bill Summary
(`ui_sandbox/Combined_sandbox/ui/tabs/financials/grid_tariffs.py`).
"""

import streamlit as st

from ....domain.models import CombinedFinancialConfig, CombinedSystemConfig
from .bill_setup import _render_subtab6_1_bill_setup_controls
from .grid_tariffs_form import _render_tariff_inputs_column
from .isolated_pillars import (
    _render_isolated_pillar_deep_dive_fragment,
    _render_monthly_grid_bill_progression_fragment,
)
from .pillar_helpers import _curr_prefix, _fmt_curr, _render_sub_ledger_html
from .tariff_state import _apply_pending_fin_widget_sync


def _render_annual_bill_summary_column(
    sim_res,
    cur_sys: CombinedSystemConfig,
    cur_fin: CombinedFinancialConfig,
    curr: str,
    en_p1: bool,
    en_p2: bool,
    en_p3: bool,
    en_p4: bool,
    is_single_util: bool,
) -> None:
    """Renders Zone B: 4-pillar Annual Electricity Bill Summary ledger and compliance banner."""
    st.markdown("##### :material/receipt_long: 2. Annual Bill Summary")
    fk = sim_res.financial_kpis
    kpis = sim_res.kpis
    m_df = sim_res.monthly_cost_df
    c_pref = _curr_prefix(curr, html=True)

    base_kwh = float(kpis.annual_consumption_kwh)
    comb_kwh = float(kpis.grid_import_total_kwh)
    avg_base_pk = (
        float(m_df["Current situation Peak (kW)"].mean())
        if (not m_df.empty and "Current situation Peak (kW)" in m_df.columns)
        else float(kpis.original_peak_kw)
    )
    avg_comb_pk = (
        float(m_df["Combined Grid Peak (kW)"].mean())
        if (not m_df.empty and "Combined Grid Peak (kW)" in m_df.columns)
        else float(kpis.new_grid_peak_kw)
    )

    def _row_bill(item: str, calc: str, b_val: float, c_val: float, bypassed: bool = False) -> dict:
        sav = b_val - c_val
        hl = "#22C55E" if sav > 0.5 else ("#EF4444" if sav < -0.5 else None)
        return {
            "cells": [
                item,
                calc,
                _fmt_curr(b_val, curr, html=True),
                _fmt_curr(c_val, curr, html=True),
                _fmt_curr(sav, curr, signed=True, html=True),
            ],
            "highlight": hl,
            "bypassed": bypassed,
        }

    bill_rows = []
    if en_p1:
        bill_rows.append({"group": "1. Electricity Supply (Retailer)"})
        if cur_fin.supplier_pricing_mode == "dual_tou":
            bill_rows.extend([
                _row_bill("1.1a Peak HT Commodity (Mon-Fri 07-23)", f"{c_pref}{cur_fin.supplier_peak_ht_eur_kwh:.3f}/kWh", fk.baseline_supply_peak_ht_eur, fk.combined_supply_peak_ht_eur),
                _row_bill("1.1b Off-Peak NT Commodity", f"{c_pref}{cur_fin.supplier_offpeak_nt_eur_kwh:.3f}/kWh", fk.baseline_supply_offpeak_nt_eur, fk.combined_supply_offpeak_nt_eur),
            ])
        else:
            bill_rows.append(
                _row_bill("1.1 Purchased Energy (Single Rate)", f"{comb_kwh:,.0f} vs {base_kwh:,.0f} kWh &times; {c_pref}{cur_fin.supplier_energy_price_eur_kwh:.3f}", fk.baseline_supply_energy_eur, fk.combined_supply_energy_eur)
            )
        if cur_fin.supplier_gvo_surcharge_eur_kwh > 0.0:
            bill_rows.append(
                _row_bill("1.2 Green Cert. & Surcharge", f"{comb_kwh:,.0f} kWh &times; {c_pref}{cur_fin.supplier_gvo_surcharge_eur_kwh:.4f}/kWh", fk.baseline_supply_gvo_eur, fk.combined_supply_gvo_eur)
            )
        bill_rows.append(
            _row_bill("1.3 Supplier Base Fee", f"12 mos &times; {c_pref}{cur_fin.supplier_fixed_fee_eur_month:.2f}/mo", fk.baseline_supply_fixed_eur, fk.combined_supply_fixed_eur)
        )
    else:
        bill_rows.append({"group": "1. Electricity Supply (Retailer) [BYPASSED — Bundled in Section 2]", "bypassed": True})
        bill_rows.append(
            _row_bill("1.1 Separate Energy Supplier", "Included in Single Utility Contract", 0.0, 0.0, bypassed=True)
        )

    p2_hdr = "2. Utility & Grid Network (Single Bill)" if is_single_util else "2. Grid Network (DSO)"
    if en_p2:
        bill_rows.append({"group": p2_hdr})
        if cur_fin.dso_connection_fee_eur_month > 0.0:
            bill_rows.extend([
                _row_bill("2.1a Fixed Connection Fee", f"12 mos &times; {c_pref}{cur_fin.dso_connection_fee_eur_month:,.2f}/mo", fk.baseline_dso_connection_eur, fk.combined_dso_connection_eur),
                _row_bill("2.1b Fixed Transport / Standing Fee", f"12 mos &times; {c_pref}{cur_fin.dso_fixed_fee_eur_month:,.2f}/mo", fk.baseline_dso_transport_fixed_eur, fk.combined_dso_transport_fixed_eur),
            ])
        else:
            bill_rows.append(
                _row_bill("2.1 Fixed Standing Fee", f"12 mos &times; {c_pref}{cur_fin.dso_fixed_fee_eur_month:,.2f}/mo", fk.baseline_dso_fixed_eur, fk.combined_dso_fixed_eur)
            )
        breach_note = (
            f" [Breach-Adjusted: {fk.combined_dso_breach_months} mos]"
            if (cur_fin.dso_adjust_capacity_on_breach and (fk.combined_dso_breach_months > 0 or fk.baseline_dso_breach_months > 0))
            else ""
        )
        pk_disp_c = fk.combined_dso_billed_peak_avg_kw if fk.combined_dso_billed_peak_avg_kw > 0 else avg_comb_pk
        pk_disp_b = fk.baseline_dso_billed_peak_avg_kw if fk.baseline_dso_billed_peak_avg_kw > 0 else avg_base_pk
        pk_lbl = "2.3 Peak Demand Fee (Evening Window)" if cur_fin.dso_bill_peak_on_pico_only else "2.3 Monthly Peak Demand"
        bill_rows.extend([
            _row_bill("2.2 Booked Grid Capacity", f"{cur_sys.grid_limit_kw:,.0f} kW &times; 12 &times; {c_pref}{cur_fin.dso_capacity_fee_eur_kw_month:,.2f}{breach_note}", fk.baseline_dso_capacity_eur, fk.combined_dso_capacity_eur),
            _row_bill(pk_lbl, f"Avg {pk_disp_c:.0f} vs {pk_disp_b:.0f} kW &times; 12 &times; {c_pref}{cur_fin.dso_peak_demand_fee_eur_kw_month:,.2f}", fk.baseline_dso_peak_eur, fk.combined_dso_peak_eur),
        ])
        if cur_fin.dso_enable_three_window_tou:
            r_pk = float(cur_fin.dso_transport_peak_eur_kwh or cur_fin.dso_transport_eur_kwh)
            r_off = float(cur_fin.dso_transport_offpeak_eur_kwh or cur_fin.dso_transport_eur_kwh)
            r_sh = float(cur_fin.dso_transport_shoulder_eur_kwh or cur_fin.dso_transport_eur_kwh)
            bill_rows.extend([
                _row_bill("2.4a Active Energy — Peak / Pico (18–23h)", f"{fk.combined_dso_peak_tou_kwh:,.0f} kWh &times; {c_pref}{r_pk:.4f}", fk.baseline_dso_vol_peak_eur, fk.combined_dso_vol_peak_eur),
                _row_bill("2.4b Active Energy — Off-Peak / Valle (23–05h)", f"{fk.combined_dso_offpeak_tou_kwh:,.0f} kWh &times; {c_pref}{r_off:.4f}", fk.baseline_dso_vol_offpeak_eur, fk.combined_dso_vol_offpeak_eur),
                _row_bill("2.4c Active Energy — Shoulder / Resto (05–18h)", f"{fk.combined_dso_shoulder_tou_kwh:,.0f} kWh &times; {c_pref}{r_sh:.4f}", fk.baseline_dso_vol_shoulder_eur, fk.combined_dso_vol_shoulder_eur),
            ])
        else:
            bill_rows.append(
                _row_bill("2.4 Grid Transport Volume", f"{comb_kwh:,.0f} kWh &times; {c_pref}{cur_fin.dso_transport_eur_kwh:.3f}/kWh", fk.baseline_dso_transport_eur, fk.combined_dso_transport_eur)
            )
        if cur_fin.dso_enable_excess_capacity_penalty or fk.baseline_penalty_cost_eur > 0.5 or fk.combined_grid_penalty_cost_eur > 0.5:
            bill_rows.append(
                _row_bill("2.5 Overload Penalties", f"Peak &gt; {cur_sys.grid_limit_kw:,.0f} kW &times; {c_pref}{cur_fin.grid_overload_penalty_eur_kw:,.2f}/kW", fk.baseline_penalty_cost_eur, fk.combined_grid_penalty_cost_eur)
            )
        if abs(cur_fin.dso_regulatory_adjustments_eur_month) > 0.01:
            bill_rows.append(
                _row_bill("2.6 Monthly Utility Adjustments", f"12 mos &times; {c_pref}{cur_fin.dso_regulatory_adjustments_eur_month:,.0f}/mo", fk.baseline_dso_regulatory_adj_eur, fk.combined_dso_regulatory_adj_eur)
            )
        if cur_fin.avoided_transformer_rent_eur_month > 0.0:
            bill_rows.append(
                _row_bill("2.7 Avoided Transformer Rent", f"12 mos &times; {c_pref}{cur_fin.avoided_transformer_rent_eur_month:,.0f}/mo", fk.baseline_dso_transformer_rent_eur, fk.combined_dso_transformer_rent_eur)
            )
    else:
        bill_rows.append({"group": "2. Grid Network (DSO) [BYPASSED]", "bypassed": True})

    bill_rows.append({"group": "3. Metering & Statutory Taxes"})
    if en_p3:
        bill_rows.append(
            _row_bill("3.1 Metering Service", f"12 mos &times; {c_pref}{cur_fin.metering_fixed_fee_eur_month:.2f}/mo", fk.baseline_pillar3_metering_eur, fk.combined_pillar3_metering_eur)
        )
    else:
        bill_rows.append(
            _row_bill("3.1 Metering [Bypassed — In Section 2]", "Included in Single Utility Contract", 0.0, 0.0, bypassed=True)
        )
    if en_p4:
        if cur_fin.energy_tax_eur_kwh > 0.0 or fk.baseline_energy_tax_gross_eur > 0.5:
            bill_rows.append(
                _row_bill("3.2 Energy Tax (Gross)", f"{comb_kwh:,.0f} kWh &times; {c_pref}{cur_fin.energy_tax_eur_kwh:.4f}/kWh", fk.baseline_energy_tax_gross_eur, fk.combined_energy_tax_gross_eur)
            )
        if cur_fin.annual_tax_reduction_credit_eur > 0.0 or fk.baseline_tax_credit_eur > 0.5:
            bill_rows.append(
                _row_bill("3.3 Annual Tax Credit", f"Fixed rebate {_fmt_curr(cur_fin.annual_tax_reduction_credit_eur, curr, html=True)}/yr", -fk.baseline_tax_credit_eur, -fk.combined_tax_credit_eur)
            )
        if cur_fin.tax_surcharge_pct > 0.0:
            bill_rows.append(
                _row_bill("3.4 Municipal & Extra Tax Levies", f"{cur_fin.tax_surcharge_pct:.4f}% on electric net", fk.baseline_tax_surcharge_eur, fk.combined_tax_surcharge_eur)
            )
    else:
        bill_rows.append(_row_bill("3.2 Statutory Taxes [Bypassed]", "Disabled in Custom Bill Parts", 0.0, 0.0, bypassed=True))

    if cur_sys.enable_solar and fk.solar_export_revenue_eur > 0.0:
        bill_rows.append({"group": "4. Solar Export Credit"})
        bill_rows.append({
            "cells": [
                "4.1 Grid Feed-in Revenue",
                f"{kpis.solar_export_kwh:,.0f} kWh &times; {c_pref}{cur_fin.solar_export_feed_in_eur_kwh:.3f}",
                _fmt_curr(0.0, curr, html=True),
                f"-{_fmt_curr(fk.solar_export_revenue_eur, curr, html=True)}",
                _fmt_curr(fk.solar_export_revenue_eur, curr, signed=True, html=True),
            ],
            "highlight": "#22C55E",
        })

    comb_bill_net_of_export = fk.combined_grid_total_eur - fk.solar_export_revenue_eur
    bill_savings_total = fk.baseline_total_opex_eur - comb_bill_net_of_export
    sub_html = _render_sub_ledger_html(
        header_title=f"Annual Electricity Bill Breakdown ({curr}, Net Excl. VAT)",
        columns=["Bill Line Item", "Calculation (Qty &times; Rate)", "Current (/yr)", "With System (/yr)", "Savings (/yr)"],
        rows=bill_rows,
        footer_cells=[
            "= TOTAL ANNUAL UTILITY BILL (NET OF EXPORT)",
            _fmt_curr(fk.baseline_total_opex_eur, curr, html=True),
            _fmt_curr(comb_bill_net_of_export, curr, html=True),
            _fmt_curr(bill_savings_total, curr, signed=True, html=True),
        ],
        accent_color="#38BDF8",
        is_enabled=True,
        currency_code=curr,
    )
    st.markdown(sub_html, unsafe_allow_html=True)
    if cur_fin.vat_rate_pct > 0.0:
        vat_note = "on electric parts only" if not cur_fin.vat_applies_to_levies else "on total net bill"
        st.caption(
            f":material/receipt: **Gross Bill Incl. {cur_fin.vat_rate_pct:.1f}% VAT ({vat_note}):** "
            f"Current **{_fmt_curr(fk.baseline_total_gross_eur, curr)}/yr** (VAT {_fmt_curr(fk.baseline_vat_eur, curr)}) -> "
            f"With System **{_fmt_curr(fk.combined_grid_gross_eur, curr)}/yr** (VAT {_fmt_curr(fk.combined_grid_vat_eur, curr)})."
        )

    if kpis.grid_limit_met:
        st.success(
            f":material/check_circle: **Grid Compliance & Bill Impact:** Peak reduced from **{kpis.original_peak_kw:,.1f} kW** to **{kpis.new_grid_peak_kw:,.1f} kW** "
            f"(within {cur_sys.grid_limit_kw:,.0f} kW limit).  \n"
            f"**Where Grid Savings Come From:** **{_fmt_curr(fk.grid_volume_savings_y1_eur, curr)}/yr** from reduced energy imports + "
            f"**{_fmt_curr(fk.grid_peak_and_penalty_savings_y1_eur, curr)}/yr** from peak shaving & avoided penalties"
            + (f" + **{_fmt_curr(fk.solar_export_revenue_eur, curr)}/yr** solar export income." if fk.solar_export_revenue_eur > 0 else ".")
        )
    else:
        st.warning(
            f":material/warning: **Remaining Overload Warning:** Peak reduced from **{kpis.original_peak_kw:,.1f} kW** to **{kpis.new_grid_peak_kw:,.1f} kW** "
            f"(**+{kpis.remaining_overload_kw:,.1f} kW** above {cur_sys.grid_limit_kw:,.0f} kW limit).  \n"
            f"**Where Grid Savings Come From:** **{_fmt_curr(fk.grid_volume_savings_y1_eur, curr)}/yr** from reduced energy imports + "
            f"**{_fmt_curr(fk.grid_peak_and_penalty_savings_y1_eur, curr)}/yr** from peak & penalty reductions."
        )


def _render_subtab6_1_grid_tariffs(
    sim_res,
    cur_sys: CombinedSystemConfig,
    cur_fin: CombinedFinancialConfig,
) -> None:
    """Sub-Tab 6.1: Electricity Bill & Grid Tariffs (Utility Presets, Zone A Tariff Inputs & Zone B Bill Summary)."""
    _apply_pending_fin_widget_sync()
    _render_subtab6_1_bill_setup_controls(sim_res, cur_sys, cur_fin)

    curr = str(getattr(cur_fin, "currency_code", "EUR") or "EUR")
    c_lbl = "€" if curr == "EUR" else curr
    en_p1 = bool(cur_fin.enable_pillar_1_supplier)
    en_p2 = bool(cur_fin.enable_pillar_2_dso)
    en_p3 = bool(cur_fin.enable_pillar_3_metering)
    en_p4 = bool(cur_fin.enable_pillar_4_taxes)
    is_single_util = (not en_p1 and not en_p3)

    col_za, col_zb = st.columns([0.48, 0.52], gap="large")
    with col_za:
        _render_tariff_inputs_column(sim_res, cur_fin, curr, c_lbl, en_p1, en_p2, en_p3, en_p4, is_single_util)
    with col_zb:
        _render_annual_bill_summary_column(sim_res, cur_sys, cur_fin, curr, en_p1, en_p2, en_p3, en_p4, is_single_util)

    _render_monthly_grid_bill_progression_fragment(sim_res)
    _render_isolated_pillar_deep_dive_fragment(sim_res)
