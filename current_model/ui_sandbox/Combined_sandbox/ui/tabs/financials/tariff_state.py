"""
Subtab 6.1 widget synchronization state helpers and TOU editor table builder
(`ui_sandbox/Combined_sandbox/ui/tabs/financials/tariff_state.py`).
"""

import pandas as pd
import streamlit as st

from ....domain.models import CombinedFinancialConfig

BILL_MODE_OPTIONS = [
    "Separate Suppliers (4-Part Bill — NL / EU)",
    "Single Utility Company (1 Combined Bill — Argentina EDEMSA)",
    "Custom Bill Parts",
]


def _bill_mode_label_for_cfg(cur_fin: CombinedFinancialConfig) -> str:
    """Maps `CombinedFinancialConfig.market_mode` to the display label in `BILL_MODE_OPTIONS`."""
    mode = str(getattr(cur_fin, "market_mode", "unbundled_4_pillar")).lower()
    if "single" in mode:
        return BILL_MODE_OPTIONS[1]
    if "custom" in mode:
        return BILL_MODE_OPTIONS[2]
    return BILL_MODE_OPTIONS[0]


def _queue_fin_cfg_widget_sync(cur_fin: CombinedFinancialConfig) -> None:
    """Queues CombinedFinancialConfig values to be applied safely before 6.1 widgets render."""
    st.session_state["comb_pending_fin_widget_sync"] = {
        "comb_fin_bill_mode_sel": _bill_mode_label_for_cfg(cur_fin),
        "comb_fin_curr_sel": str(getattr(cur_fin, "currency_code", "EUR") or "EUR"),
        "comb_fin_en_p1_chk": bool(cur_fin.enable_pillar_1_supplier),
        "comb_fin_en_p2_chk": bool(cur_fin.enable_pillar_2_dso),
        "comb_fin_en_p3_chk": bool(cur_fin.enable_pillar_3_metering),
        "comb_fin_en_p4_chk": bool(cur_fin.enable_pillar_4_taxes),
        "comb_fin_supp_mode": (
            "Dual TOU Rate (Peak HT / Off-Peak NT)"
            if cur_fin.supplier_pricing_mode == "dual_tou"
            else "Single Flat Rate"
        ),
        "comb_fin_supp_kwh": float(cur_fin.supplier_energy_price_eur_kwh),
        "comb_fin_supp_ht": float(cur_fin.supplier_peak_ht_eur_kwh),
        "comb_fin_supp_nt": float(cur_fin.supplier_offpeak_nt_eur_kwh),
        "comb_fin_supp_gvo": float(cur_fin.supplier_gvo_surcharge_eur_kwh),
        "comb_fin_supp_fix": float(cur_fin.supplier_fixed_fee_eur_month),
        "comb_fin_dso_conn": float(cur_fin.dso_connection_fee_eur_month),
        "comb_fin_dso_fix": float(cur_fin.dso_fixed_fee_eur_month),
        "comb_fin_dso_cap": float(cur_fin.dso_capacity_fee_eur_kw_month),
        "comb_fin_dso_peak": float(cur_fin.dso_peak_demand_fee_eur_kw_month),
        "comb_fin_dso_vol": float(cur_fin.dso_transport_eur_kwh),
        "comb_fin_dso_3win_chk": bool(cur_fin.dso_enable_three_window_tou),
        "comb_fin_dso_pen": float(cur_fin.grid_overload_penalty_eur_kw),
        "comb_fin_dso_pen_chk": bool(cur_fin.dso_enable_excess_capacity_penalty),
        "comb_fin_dso_breach_adj": bool(cur_fin.dso_adjust_capacity_on_breach),
        "comb_fin_dso_pico_only": bool(cur_fin.dso_bill_peak_on_pico_only),
        "comb_fin_dso_reg_adj": float(cur_fin.dso_regulatory_adjustments_eur_month),
        "comb_fin_avoided_trafo": float(cur_fin.avoided_transformer_rent_eur_month),
        "comb_fin_meter_fix": float(cur_fin.metering_fixed_fee_eur_month),
        "comb_fin_tax_kwh": float(cur_fin.energy_tax_eur_kwh),
        "comb_fin_tax_pct": float(cur_fin.tax_surcharge_pct),
        "comb_fin_tax_credit": float(cur_fin.annual_tax_reduction_credit_eur),
        "comb_fin_vat_pct": float(cur_fin.vat_rate_pct),
        "comb_fin_vat_levies_chk": bool(cur_fin.vat_applies_to_levies),
        "comb_fin_sol_turnkey": float(cur_fin.solar_turnkey_eur_kwp),
        "comb_fin_sol_mod": float(cur_fin.solar_modules_eur_wp),
        "comb_fin_sol_inv": float(cur_fin.solar_inverter_eur_w),
        "comb_fin_sol_mnt": float(cur_fin.solar_mounting_eur_wp),
        "comb_fin_bat_rack": float(cur_fin.battery_capex_eur_kwh),
        "comb_fin_bat_inv": float(cur_fin.battery_capex_eur_kw),
        "comb_fin_bat_bop": float(cur_fin.battery_fixed_bop_eur),
        "comb_fin_gen_capex": float(cur_fin.generator_capex_eur),
        "comb_fin_gen_rent": float(cur_fin.generator_rental_eur_month),
        "comb_fin_gen_fuel": float(cur_fin.fuel_price_eur_per_unit),
        "comb_fin_gen_maint": float(cur_fin.generator_maintenance_eur_per_hour),
        "comb_fin_dso_tou_v": int(st.session_state.get("comb_fin_dso_tou_v", 0)) + 1,
    }


def _apply_pending_fin_widget_sync() -> None:
    """Applies any pending Subtab 6.1 widget values prior to widget instantiation."""
    pending = st.session_state.pop("comb_pending_fin_widget_sync", None)
    if isinstance(pending, dict):
        for sk, sv in pending.items():
            st.session_state[sk] = sv


def _build_dso_tou_editor_df(cur_fin: CombinedFinancialConfig) -> pd.DataFrame:
    """Builds the 2-window (HT/NT) or 3-window (Pico/Valle/Resto) rate editor table."""
    r_pk = (
        float(cur_fin.dso_transport_peak_eur_kwh)
        if cur_fin.dso_transport_peak_eur_kwh is not None
        else float(cur_fin.dso_transport_eur_kwh)
    )
    r_off = (
        float(cur_fin.dso_transport_offpeak_eur_kwh)
        if cur_fin.dso_transport_offpeak_eur_kwh is not None
        else float(cur_fin.dso_transport_eur_kwh)
    )
    r_sh = (
        float(cur_fin.dso_transport_shoulder_eur_kwh)
        if float(cur_fin.dso_transport_shoulder_eur_kwh) > 0.0
        else float(cur_fin.dso_transport_eur_kwh)
    )
    if cur_fin.dso_enable_three_window_tou:
        return pd.DataFrame([
            {"Window": "Peak / Pico", "Rate": r_pk, "Hours": "18:00–23:00"},
            {"Window": "Off-Peak / Valle", "Rate": r_off, "Hours": "23:00–05:00"},
            {"Window": "Shoulder / Resto", "Rate": r_sh, "Hours": "05:00–18:00"},
        ])
    return pd.DataFrame([
        {"Window": "Peak Hours (HT)", "Rate": r_pk, "Hours": "07:00–23:00 (Mon–Fri)"},
        {"Window": "Off-Peak Hours (NT)", "Rate": r_off, "Hours": "23:00–07:00 & Weekends"},
    ])
