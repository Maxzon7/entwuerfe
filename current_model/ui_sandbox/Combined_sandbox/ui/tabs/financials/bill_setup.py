"""
Subtab 6.1 Bill Setup Controls: Grid Congestion Lock, Current Situation Sync,
Bill Structure & Currency bar, and Utility Presets expander
(`ui_sandbox/Combined_sandbox/ui/tabs/financials/bill_setup.py`).
"""

import streamlit as st

from ....domain.models import CombinedFinancialConfig, CombinedSystemConfig
from ....domain.presets import (
    apply_utility_tariff_presets,
    get_dso_preset_options,
    get_metering_preset_options,
    get_supplier_preset_options,
    scale_eur_hardware_defaults_to_currency,
    sync_financial_config_from_status_quo,
)
from ....simulation.finance import evaluate_combined_financials
from .tariff_state import (
    BILL_MODE_OPTIONS,
    _bill_mode_label_for_cfg,
    _queue_fin_cfg_widget_sync,
)


def _render_subtab6_1_bill_setup_controls(
    sim_res,
    cur_sys: CombinedSystemConfig,
    cur_fin: CombinedFinancialConfig,
) -> None:
    """Renders Grid Congestion Lock, Currentsituation Sync, Bill Structure selector & Utility Presets."""
    fk_live = sim_res.financial_kpis
    curr = str(getattr(cur_fin, "currency_code", "EUR") or "EUR")

    # 1. Grid Congestion Lock & Optional Sync from Current Situation Sandbox
    with st.container(border=True):
        cg1, cg2 = st.columns([0.55, 0.45])
        with cg1:
            strict_cong = st.toggle(
                "Strict Grid Congestion Lock: No Grid Upgrade or Contract Breach Allowed",
                value=bool(cur_fin.strict_grid_congestion_mode),
                key="comb_strict_congestion_toggle",
                help=(
                    "Enable when the local grid is congested and exceeding contracted capacity or "
                    "buying a grid upgrade is impossible. Sets avoided grid upgrade credits to 0."
                ),
            )
            if bool(strict_cong) != bool(cur_fin.strict_grid_congestion_mode):
                cur_fin.strict_grid_congestion_mode = bool(strict_cong)
                if cur_fin.strict_grid_congestion_mode:
                    cur_fin.avoided_grid_upgrade_capex_eur = 0.0
                    st.session_state["comb_fin_avoided_upgrade"] = 0.0
                evaluate_combined_financials(sim_res, cur_fin)
                st.session_state.pop("comb_cached_excel_bytes", None)
                st.rerun(scope="fragment")
        with cg2:
            if cur_fin.strict_grid_congestion_mode:
                if fk_live is not None and fk_live.grid_congestion_compliant:
                    st.success(
                        f":material/verified: **COMPLIANT:** Peak stays within the {cur_sys.grid_limit_kw:,.0f} kW limit all year."
                    )
                else:
                    br_kw = fk_live.grid_congestion_breach_kw if fk_live is not None else 0.0
                    br_mo = fk_live.grid_congestion_breach_months if fk_live is not None else 0
                    st.error(
                        f":material/gpp_bad: **VIOLATION:** Peak exceeds limit by **+{br_kw:,.1f} kW** "
                        f"in **{br_mo} month(s)**. Increase Battery or Generator support."
                    )
            else:
                st.caption(
                    ":material/info: Grid Congestion Lock is off. Turn it on if exceeding your grid limit is prohibited."
                )

        snap = st.session_state.get("shared_baseline_snapshot")
        if isinstance(snap, dict) and snap.get("config") is not None:
            sc_l, sc_btn = st.columns([0.68, 0.32])
            with sc_l:
                st.caption(
                    f":material/link: Found saved contract in **Current Situation Sandbox** "
                    f"(`{snap.get('site_label', 'Active Contract')}`)."
                )
            with sc_btn:
                if st.button(
                    "Sync Contract from Current Situation",
                    icon=":material/sync:",
                    use_container_width=True,
                    key="comb_btn_sync_currsit_contract",
                ):
                    sync_financial_config_from_status_quo(snap["config"], cur_fin)
                    _queue_fin_cfg_widget_sync(cur_fin)
                    evaluate_combined_financials(sim_res, cur_fin)
                    st.session_state.pop("comb_cached_excel_bytes", None)
                    st.rerun()

    # 2. Bill Structure & Currency Bar (Separate 4-Part vs Single Utility Argentina vs Custom)
    with st.container(border=True):
        bm_c1, bm_c2 = st.columns([0.72, 0.28])
        cur_mode_lbl = _bill_mode_label_for_cfg(cur_fin)
        if st.session_state.get("comb_fin_bill_mode_sel") not in BILL_MODE_OPTIONS:
            st.session_state["comb_fin_bill_mode_sel"] = cur_mode_lbl
        with bm_c1:
            sel_bill_mode = st.selectbox(
                "Bill Structure (Who is on your electricity bill?)",
                options=BILL_MODE_OPTIONS,
                index=BILL_MODE_OPTIONS.index(st.session_state["comb_fin_bill_mode_sel"]),
                key="comb_fin_bill_mode_sel",
                help=(
                    "Separate Suppliers: Standard 4-part NL/EU bill (Supplier + Grid + Metering + Taxes). "
                    "Single Utility Company: Skips separate Supplier & Metering (e.g. Argentina EDEMSA)."
                ),
            )
        curr_opts = ["EUR", "ARS", "USD"]
        if st.session_state.get("comb_fin_curr_sel") not in curr_opts:
            st.session_state["comb_fin_curr_sel"] = curr if curr in curr_opts else "EUR"
        with bm_c2:
            sel_curr = st.selectbox(
                "Currency",
                options=curr_opts,
                index=curr_opts.index(st.session_state["comb_fin_curr_sel"]),
                key="comb_fin_curr_sel",
            )

        changed_mode = False
        if sel_curr != cur_fin.currency_code:
            cur_fin.currency_code = sel_curr
            if sel_curr == "ARS" and scale_eur_hardware_defaults_to_currency(cur_fin, fx_rate=1100.0):
                _queue_fin_cfg_widget_sync(cur_fin)
            changed_mode = True

        target_mode_code = (
            "single_utility"
            if sel_bill_mode.startswith("Single")
            else ("custom" if sel_bill_mode.startswith("Custom") else "unbundled_4_pillar")
        )
        if target_mode_code != cur_fin.market_mode:
            cur_fin.market_mode = target_mode_code
            if target_mode_code == "single_utility":
                cur_fin.enable_pillar_1_supplier = False
                cur_fin.enable_pillar_2_dso = True
                cur_fin.enable_pillar_3_metering = False
                cur_fin.enable_pillar_4_taxes = True
            elif target_mode_code == "unbundled_4_pillar":
                cur_fin.enable_pillar_1_supplier = True
                cur_fin.enable_pillar_2_dso = True
                cur_fin.enable_pillar_3_metering = True
                cur_fin.enable_pillar_4_taxes = True
            changed_mode = True

        if target_mode_code == "single_utility":
            st.caption(
                ":material/layers_clear: **Single Utility Bill Active:** Separate **Energy Supplier** and **Metering** "
                "charges are bypassed (`0.00`) because electricity supply & grid delivery are combined under Section A."
            )
        elif target_mode_code == "custom":
            ck1, ck2, ck3, ck4 = st.columns(4)
            with ck1:
                c_p2 = st.checkbox("Include Grid / Utility", value=bool(cur_fin.enable_pillar_2_dso), key="comb_fin_en_p2_chk")
            with ck2:
                c_p1 = st.checkbox("Include Energy Supplier", value=bool(cur_fin.enable_pillar_1_supplier), key="comb_fin_en_p1_chk")
            with ck3:
                c_p3 = st.checkbox("Include Metering", value=bool(cur_fin.enable_pillar_3_metering), key="comb_fin_en_p3_chk")
            with ck4:
                c_p4 = st.checkbox("Include Taxes & VAT", value=bool(cur_fin.enable_pillar_4_taxes), key="comb_fin_en_p4_chk")
            if (c_p1, c_p2, c_p3, c_p4) != (
                bool(cur_fin.enable_pillar_1_supplier),
                bool(cur_fin.enable_pillar_2_dso),
                bool(cur_fin.enable_pillar_3_metering),
                bool(cur_fin.enable_pillar_4_taxes),
            ):
                cur_fin.enable_pillar_1_supplier = bool(c_p1)
                cur_fin.enable_pillar_2_dso = bool(c_p2)
                cur_fin.enable_pillar_3_metering = bool(c_p3)
                cur_fin.enable_pillar_4_taxes = bool(c_p4)
                changed_mode = True

        if changed_mode:
            _queue_fin_cfg_widget_sync(cur_fin)
            evaluate_combined_financials(sim_res, cur_fin)
            st.session_state.pop("comb_cached_excel_bytes", None)
            st.rerun()

    # 3. Utility Presets Expander
    with st.expander(":material/account_balance: Utility Presets", expanded=False):
        with st.form("comb_utility_preset_form"):
            dso_opts = get_dso_preset_options()
            supp_opts = get_supplier_preset_options()
            meter_opts = get_metering_preset_options()

            dso_list = list(dso_opts.keys())
            supp_list = list(supp_opts.keys())
            meter_list = list(meter_opts.keys())
            for _sk, _opts in [
                ("comb_preset_dso_sel", dso_list),
                ("comb_preset_supp_sel", supp_list),
                ("comb_preset_meter_sel", meter_list),
            ]:
                if _sk in st.session_state and st.session_state[_sk] not in _opts:
                    st.session_state.pop(_sk, None)

            en_p1 = bool(cur_fin.enable_pillar_1_supplier)
            en_p3 = bool(cur_fin.enable_pillar_3_metering)

            u_c1, u_c2, u_c3, u_btn = st.columns([1.3, 1.3, 1.3, 1.1])
            with u_c1:
                sel_dso = st.selectbox("Grid Operator (DSO)", options=dso_list, index=0, key="comb_preset_dso_sel")
                tier_list = dso_opts.get(sel_dso, ["MV-D (125 to 1,500 kW)"])
                if st.session_state.get("comb_preset_tier_sel") not in tier_list:
                    st.session_state.pop("comb_preset_tier_sel", None)
                sel_tier = st.selectbox("Voltage & Capacity Tier", options=tier_list, index=0, key="comb_preset_tier_sel")
            with u_c2:
                sel_supp = st.selectbox(
                    "Energy Supplier",
                    options=supp_list,
                    index=0,
                    key="comb_preset_supp_sel",
                    disabled=not en_p1,
                )
                plan_list = supp_opts.get(sel_supp, ["Fixed 1-Year (Dual TOU HT/NT)"])
                if st.session_state.get("comb_preset_plan_sel") not in plan_list:
                    st.session_state.pop("comb_preset_plan_sel", None)
                sel_plan = st.selectbox(
                    "Contract Tariff Plan",
                    options=plan_list,
                    index=0,
                    key="comb_preset_plan_sel",
                    disabled=not en_p1,
                )
                if not en_p1:
                    st.caption(":material/layers_clear: *Bypassed in Single Utility mode*")
            with u_c3:
                sel_meter = st.selectbox(
                    "Metering Company",
                    options=meter_list,
                    index=0,
                    key="comb_preset_meter_sel",
                    disabled=not en_p3,
                )
                m_plan_list = meter_opts.get(sel_meter, ["15-Min Interval Telemetry MV (Large Consumer)"])
                if st.session_state.get("comb_preset_mplan_sel") not in m_plan_list:
                    st.session_state.pop("comb_preset_mplan_sel", None)
                sel_m_plan = st.selectbox(
                    "Metering Package",
                    options=m_plan_list,
                    index=0,
                    key="comb_preset_mplan_sel",
                    disabled=not en_p3,
                )
                if not en_p3:
                    st.caption(":material/layers_clear: *Included in Single Utility bill*")
            with u_btn:
                st.write("")
                st.write("")
                apply_tariffs = st.form_submit_button(
                    "Load Selected Utility Tariffs",
                    icon=":material/download:",
                    type="primary",
                    use_container_width=True,
                )

        if apply_tariffs:
            apply_utility_tariff_presets(
                dso_choice=sel_dso,
                tier_choice=sel_tier,
                supp_choice=sel_supp,
                supp_plan=sel_plan,
                meter_choice=sel_meter,
                meter_tier=sel_m_plan,
                fin_cfg=cur_fin,
            )
            _queue_fin_cfg_widget_sync(cur_fin)
            evaluate_combined_financials(sim_res, cur_fin)
            st.session_state.pop("comb_cached_excel_bytes", None)
            st.rerun()
