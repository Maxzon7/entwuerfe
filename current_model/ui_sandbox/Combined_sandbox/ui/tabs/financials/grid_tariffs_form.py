"""
Zone A of Subtab 6.1: Tariff Rates input form and commit logic
(`ui_sandbox/Combined_sandbox/ui/tabs/financials/grid_tariffs_form.py`).
"""

import streamlit as st

from ....domain.models import CombinedFinancialConfig
from ....simulation.finance import evaluate_combined_financials
from .tariff_state import _build_dso_tou_editor_df


def _render_tariff_inputs_column(
    sim_res,
    cur_fin: CombinedFinancialConfig,
    curr: str,
    c_lbl: str,
    en_p1: bool,
    en_p2: bool,
    en_p3: bool,
    en_p4: bool,
    is_single_util: bool,
) -> None:
    """Renders Zone A (`comb_tariff_inputs_form`): DSO, Supplier, Metering, and Tax inputs."""
    st.markdown("##### :material/tune: 1. Tariff Rates")
    tou_v = int(st.session_state.get("comb_fin_dso_tou_v", 0))
    dso_tou_seed_df = _build_dso_tou_editor_df(cur_fin)

    with st.form("comb_tariff_inputs_form"):
        sec_a_title = (
            ":material/cable: A. Utility & Grid Contract (Single Bill)"
            if is_single_util
            else ":material/cable: A. Grid Operator Contract (DSO)"
        )
        with st.expander(sec_a_title, expanded=True):
            g1, g2 = st.columns(2)
            with g1:
                dso_conn = st.number_input(
                    f"Fixed Connection Fee ({c_lbl}/month)",
                    min_value=0.0, max_value=10000000.0, value=float(cur_fin.dso_connection_fee_eur_month), step=10.0,
                    key="comb_fin_dso_conn", disabled=not en_p2,
                    help="Fixed monthly grid connection service fee.",
                )
                dso_fix = st.number_input(
                    f"Fixed Transport / Standing Fee ({c_lbl}/month)",
                    min_value=0.0, max_value=50000000.0, value=float(cur_fin.dso_fixed_fee_eur_month), step=10.0,
                    key="comb_fin_dso_fix", disabled=not en_p2,
                )
                dso_cap = st.number_input(
                    f"Booked Grid Capacity ({c_lbl}/kW/mo)",
                    min_value=0.0, max_value=1000000.0, value=float(cur_fin.dso_capacity_fee_eur_kw_month), step=0.25, format="%.4f",
                    key="comb_fin_dso_cap", disabled=not en_p2,
                    help="Charged monthly per kW of contracted Grid Limit.",
                )
            with g2:
                dso_peak = st.number_input(
                    f"Monthly Peak Demand ({c_lbl}/kW/mo)",
                    min_value=0.0, max_value=1000000.0, value=float(cur_fin.dso_peak_demand_fee_eur_kw_month), step=0.25, format="%.4f",
                    key="comb_fin_dso_peak", disabled=not en_p2,
                    help="Charged monthly on highest 15-min peak demand (or evening peak window if selected below).",
                )
                dso_pen = st.number_input(
                    f"Overload Penalty ({c_lbl}/kW above limit)",
                    min_value=0.0, max_value=1000000.0, value=float(cur_fin.grid_overload_penalty_eur_kw), step=1.0, format="%.2f",
                    key="comb_fin_dso_pen", disabled=not en_p2,
                )
                avoided_trafo = st.number_input(
                    f"Avoided Transformer Rental ({c_lbl}/mo)",
                    min_value=0.0, max_value=50000000.0, value=float(cur_fin.avoided_transformer_rent_eur_month), step=50.0,
                    key="comb_fin_avoided_trafo", disabled=not en_p2,
                    help="Monthly transformer rent saved when staying within contracted capacity.",
                )

            st.markdown(f"**Energy Delivery / Transport Rates ({c_lbl}/kWh)**")
            dso_3win_chk = st.checkbox(
                "Use 3 Time Windows (Evening Peak / Night / Daytime — e.g. EDEMSA)",
                value=bool(cur_fin.dso_enable_three_window_tou),
                key="comb_fin_dso_3win_chk",
                disabled=not en_p2,
            )
            edited_dso_tou = st.data_editor(
                dso_tou_seed_df,
                use_container_width=True,
                hide_index=True,
                disabled=not en_p2,
                column_config={
                    "Window": st.column_config.TextColumn("Time Window", disabled=True),
                    "Rate": st.column_config.NumberColumn(
                        f"Rate ({c_lbl}/kWh)", min_value=0.0, max_value=10000.0, step=0.001, format="%.6f", required=True
                    ),
                    "Hours": st.column_config.TextColumn("Hours", disabled=True),
                },
                key=f"comb_fin_dso_tou_editor_v{tou_v}",
            )

            r_adj1, r_adj2 = st.columns(2)
            with r_adj1:
                dso_reg_adj = st.number_input(
                    f"Monthly Utility Adjustments ({c_lbl}/month)",
                    min_value=-100000000.0, max_value=100000000.0, value=float(cur_fin.dso_regulatory_adjustments_eur_month), step=100.0, format="%.2f",
                    key="comb_fin_dso_reg_adj", disabled=not en_p2,
                    help="Monthly utility pass-through charges or seasonal adjustments (e.g. EDEMSA monthly adjustments).",
                )
            with r_adj2:
                dso_pen_chk = st.checkbox(
                    "Charge Overload Penalty Above Limit",
                    value=bool(cur_fin.dso_enable_excess_capacity_penalty),
                    key="comb_fin_dso_pen_chk", disabled=not en_p2,
                )
                dso_breach_adj = st.checkbox(
                    "Step Up Booked Capacity in Breach Months",
                    value=bool(cur_fin.dso_adjust_capacity_on_breach),
                    key="comb_fin_dso_breach_adj", disabled=not en_p2,
                    help="When enabled, any monthly peak above contracted capacity steps up billed capacity for that month.",
                )
                dso_pico_only = st.checkbox(
                    "Bill Peak Demand Only in Evening Peak Window (EDEMSA T2 Rule)",
                    value=bool(cur_fin.dso_bill_peak_on_pico_only),
                    key="comb_fin_dso_pico_only", disabled=not en_p2,
                )

        b_title = (
            ":material/bolt: B. Energy Supplier [Bypassed — In Section A] & Solar Export"
            if not en_p1
            else ":material/bolt: B. Energy Supplier & Solar Export"
        )
        with st.expander(b_title, expanded=en_p1):
            if not en_p1:
                st.info(
                    ":material/visibility_off: **Included in Utility Bill (Section A):** Separate energy supplier charges "
                    "evaluate to **0.00** because energy supply is already included in the Single Utility contract above."
                )
            _mode_options = ["Single Flat Rate", "Dual TOU Rate (Peak HT / Off-Peak NT)"]
            if st.session_state.get("comb_fin_supp_mode") not in _mode_options:
                st.session_state["comb_fin_supp_mode"] = (
                    "Dual TOU Rate (Peak HT / Off-Peak NT)"
                    if cur_fin.supplier_pricing_mode == "dual_tou"
                    else "Single Flat Rate"
                )
            supp_mode = st.radio(
                "Supplier Pricing Structure",
                options=_mode_options,
                horizontal=True,
                key="comb_fin_supp_mode",
                disabled=not en_p1,
                help="Dual TOU bills Mon-Fri 07:00-23:00 at Peak HT Rate and nights/weekends at Off-Peak NT Rate.",
            )
            s1, s2, s3 = st.columns(3)
            with s1:
                supp_kwh = st.number_input(
                    f"Single Rate ({c_lbl}/kWh)",
                    min_value=0.0, max_value=10000.0, value=float(cur_fin.supplier_energy_price_eur_kwh), step=0.01, format="%.3f",
                    key="comb_fin_supp_kwh", disabled=not en_p1,
                )
                supp_ht = st.number_input(
                    f"Peak HT Rate ({c_lbl}/kWh)",
                    min_value=0.0, max_value=10000.0, value=float(cur_fin.supplier_peak_ht_eur_kwh), step=0.01, format="%.3f",
                    key="comb_fin_supp_ht", disabled=not en_p1,
                )
            with s2:
                supp_nt = st.number_input(
                    f"Off-Peak NT Rate ({c_lbl}/kWh)",
                    min_value=0.0, max_value=10000.0, value=float(cur_fin.supplier_offpeak_nt_eur_kwh), step=0.01, format="%.3f",
                    key="comb_fin_supp_nt", disabled=not en_p1,
                )
                supp_gvo = st.number_input(
                    f"Green Cert. Surcharge ({c_lbl}/kWh)",
                    min_value=0.0, max_value=100.0, value=float(cur_fin.supplier_gvo_surcharge_eur_kwh), step=0.001, format="%.4f",
                    key="comb_fin_supp_gvo", disabled=not en_p1,
                )
            with s3:
                supp_fix = st.number_input(
                    f"Supplier Base Fee ({c_lbl}/mo)",
                    min_value=0.0, max_value=500000.0, value=float(cur_fin.supplier_fixed_fee_eur_month), step=10.0,
                    key="comb_fin_supp_fix", disabled=not en_p1,
                )
                solar_fi = st.number_input(
                    f"Solar Feed-in ({c_lbl}/kWh)",
                    min_value=0.0, max_value=10000.0, value=float(cur_fin.solar_export_feed_in_eur_kwh), step=0.01, format="%.3f",
                    key="comb_fin_solar_fi",
                    help="Revenue received per kWh of solar surplus exported to the grid.",
                )

        with st.expander(":material/receipt: C. Metering, Taxes & VAT", expanded=not en_p1):
            if not en_p3:
                st.caption(":material/layers_clear: *Metering is included in Section A (0.00).*")
            m1, m2 = st.columns(2)
            with m1:
                meter_fix = st.number_input(
                    f"Metering Fee ({c_lbl}/mo)",
                    min_value=0.0, max_value=500000.0, value=float(cur_fin.metering_fixed_fee_eur_month), step=5.0,
                    key="comb_fin_meter_fix", disabled=not en_p3,
                )
                tax_kwh = st.number_input(
                    f"Energy Tax ({c_lbl}/kWh)",
                    min_value=0.0, max_value=10000.0, value=float(cur_fin.energy_tax_eur_kwh), step=0.005, format="%.4f",
                    key="comb_fin_tax_kwh", disabled=not en_p4,
                )
                tax_credit = st.number_input(
                    f"Annual Tax Credit ({c_lbl}/yr)",
                    min_value=0.0, max_value=10000000.0, value=float(cur_fin.annual_tax_reduction_credit_eur), step=50.0,
                    key="comb_fin_tax_credit", disabled=not en_p4,
                    help="Fixed statutory annual energy tax rebate deducted from Energy Tax.",
                )
            with m2:
                tax_pct = st.number_input(
                    "Extra / Municipal Tax Levies (%)",
                    min_value=0.0, max_value=100.0, value=float(cur_fin.tax_surcharge_pct), step=0.5, format="%.4f",
                    key="comb_fin_tax_pct", disabled=not en_p4,
                )
                vat_pct = st.number_input(
                    "VAT Rate (%)",
                    min_value=0.0, max_value=50.0, value=float(cur_fin.vat_rate_pct), step=1.0, format="%.1f",
                    key="comb_fin_vat_pct",
                )
                vat_on_levies = st.checkbox(
                    "Apply VAT on top of taxes & levies (Off for Argentina 27% IVA)",
                    value=bool(cur_fin.vat_applies_to_levies),
                    key="comb_fin_vat_levies_chk",
                    disabled=not en_p4,
                )

        tariffs_submitted = st.form_submit_button(
            "Apply Grid & Electricity Tariffs",
            icon=":material/check_circle:",
            type="primary",
            use_container_width=True,
        )

    if tariffs_submitted:
        cur_fin.dso_connection_fee_eur_month = float(dso_conn)
        cur_fin.dso_fixed_fee_eur_month = float(dso_fix)
        cur_fin.dso_capacity_fee_eur_kw_month = float(dso_cap)
        cur_fin.dso_peak_demand_fee_eur_kw_month = float(dso_peak)
        cur_fin.dso_enable_three_window_tou = bool(dso_3win_chk)
        if edited_dso_tou is not None and not edited_dso_tou.empty:
            for row_t in edited_dso_tou.to_dict(orient="records"):
                w_name = str(row_t.get("Window", "")).lower()
                w_rate = float(row_t.get("Rate", 0.0))
                if "shoulder" in w_name or "resto" in w_name:
                    cur_fin.dso_transport_shoulder_eur_kwh = w_rate
                elif "off" in w_name or "valle" in w_name or "nt" in w_name:
                    cur_fin.dso_transport_offpeak_eur_kwh = w_rate
                else:
                    cur_fin.dso_transport_peak_eur_kwh = w_rate
            cur_fin.dso_transport_eur_kwh = float(
                cur_fin.dso_transport_shoulder_eur_kwh
                if (dso_3win_chk and cur_fin.dso_transport_shoulder_eur_kwh > 0.0)
                else (cur_fin.dso_transport_peak_eur_kwh or cur_fin.dso_transport_eur_kwh)
            )
        cur_fin.dso_regulatory_adjustments_eur_month = float(dso_reg_adj)
        cur_fin.grid_overload_penalty_eur_kw = float(dso_pen)
        cur_fin.dso_enable_excess_capacity_penalty = bool(dso_pen_chk)
        cur_fin.avoided_transformer_rent_eur_month = float(avoided_trafo)
        cur_fin.dso_adjust_capacity_on_breach = bool(dso_breach_adj)
        cur_fin.dso_bill_peak_on_pico_only = bool(dso_pico_only)

        cur_fin.supplier_pricing_mode = "dual_tou" if str(supp_mode).startswith("Dual") else "single"
        cur_fin.supplier_energy_price_eur_kwh = float(supp_kwh)
        cur_fin.supplier_peak_ht_eur_kwh = float(supp_ht)
        cur_fin.supplier_offpeak_nt_eur_kwh = float(supp_nt)
        cur_fin.supplier_gvo_surcharge_eur_kwh = float(supp_gvo)
        cur_fin.supplier_fixed_fee_eur_month = float(supp_fix)
        cur_fin.solar_export_feed_in_eur_kwh = float(solar_fi)

        cur_fin.metering_fixed_fee_eur_month = float(meter_fix)
        cur_fin.energy_tax_eur_kwh = float(tax_kwh)
        cur_fin.annual_tax_reduction_credit_eur = float(tax_credit)
        cur_fin.tax_surcharge_pct = float(tax_pct)
        cur_fin.vat_rate_pct = float(vat_pct)
        cur_fin.vat_applies_to_levies = bool(vat_on_levies)

        evaluate_combined_financials(sim_res, cur_fin)
        st.session_state["comb_fin_dso_tou_v"] = tou_v + 1
        st.session_state.pop("comb_cached_excel_bytes", None)
        st.rerun(scope="fragment")
