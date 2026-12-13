"""
Subtab 6.2 Currency Guard, Solar CAPEX/OPEX expander, and Battery CAPEX/OPEX expander
(`ui_sandbox/Combined_sandbox/ui/tabs/financials/hardware_costs_sections.py`).
"""

import streamlit as st

from ....domain.formatting import fmt_num
from ....domain.models import CombinedFinancialConfig, CombinedSystemConfig
from ....domain.presets import scale_eur_hardware_defaults_to_currency
from ....simulation.battery import determine_smart_modular_units
from ....simulation.finance import evaluate_combined_financials
from .pillar_helpers import _fmt_curr, _render_sub_ledger_html


def _render_subtab6_2_currency_guard(
    sim_res,
    cur_sys: CombinedSystemConfig,
    cur_fin: CombinedFinancialConfig,
    curr: str,
) -> None:
    """Warns if active contract currency is non-EUR while hardware defaults are still on EUR scale, with 1-click FX scaling."""
    if curr == "EUR":
        return

    looks_like_eur_defaults = (
        (cur_sys.enable_solar and cur_fin.solar_lump_sum_capex_eur == 0.0 and abs(cur_fin.solar_turnkey_eur_kwp - 850.0) < 1e-3)
        or (cur_sys.enable_battery and cur_fin.battery_lump_sum_capex_eur == 0.0 and abs(cur_fin.battery_capex_eur_kwh - 280.0) < 1e-3)
        or (cur_sys.enable_generator and cur_fin.generator_lump_sum_capex_eur == 0.0 and abs(cur_fin.generator_capex_eur - 22000.0) < 1e-3)
    )
    if not looks_like_eur_defaults:
        return

    default_fx = 1100.0 if curr == "ARS" else 1.08
    st.warning(
        f":material/currency_exchange: **Currency Check ({curr} Active):** Your electricity bill uses **{curr}**, "
        "while some hardware unit prices are still at default EUR numbers. Enter hardware quotes directly in "
        f"**{curr}** below, or scale the EUR defaults with an exchange rate first."
    )
    with st.form("comb_fin_hw_fx_scale_form"):
        fx_c1, fx_c2 = st.columns([2.2, 1.3])
        with fx_c1:
            fx_rate = st.number_input(
                f"Exchange Rate to Scale EUR Defaults (1 EUR = ? {curr})",
                min_value=0.01,
                max_value=100000.0,
                value=float(default_fx),
                step=10.0 if curr == "ARS" else 0.01,
                key="comb_fin_hw_fx_rate_num",
            )
        with fx_c2:
            st.write("")
            fx_apply = st.form_submit_button(
                f"Scale Defaults to {curr}",
                icon=":material/currency_exchange:",
                use_container_width=True,
            )

    if fx_apply:
        r = max(0.01, float(fx_rate))
        scale_eur_hardware_defaults_to_currency(cur_fin, fx_rate=r)
        for wk in (
            "comb_fin_sol_turnkey", "comb_fin_sol_mod", "comb_fin_sol_inv", "comb_fin_sol_mnt",
            "comb_fin_bat_rack", "comb_fin_bat_inv", "comb_fin_bat_bop",
            "comb_fin_gen_capex", "comb_fin_gen_rent", "comb_fin_gen_fuel", "comb_fin_gen_maint",
        ):
            st.session_state.pop(wk, None)
        evaluate_combined_financials(sim_res, cur_fin)
        st.session_state.pop("comb_cached_excel_bytes", None)
        st.rerun()


def _render_solar_capex_expander(
    cur_sys: CombinedSystemConfig,
    cur_fin: CombinedFinancialConfig,
    fk,
    deriv,
    curr: str,
    c_html: str,
    sel_sol_mode: str,
):
    """Renders Section 1 of the Hardware Costs form: Solar PV System CAPEX & OPEX."""
    sol_badge = f"{fmt_num(deriv.installed_kwp, 1)} kWp Active" if cur_sys.enable_solar else f"INACTIVE — {_fmt_curr(0, curr)}"
    with st.expander(f":material/solar_power: Solar CAPEX & OPEX ({sol_badge})", expanded=cur_sys.enable_solar):
        st.info(
            f":material/info: **Technical Profile:** Installed DC: **{fmt_num(deriv.installed_kwp, 1)} kWp** "
            f"| Panels: **{fmt_num(deriv.panel_count, 0)} x {fmt_num(deriv.panel_wp, 0)} Wp** "
            f"| AC Inverter Limit: **{fmt_num(deriv.inverter_ac_kw, 1)} kW**",
        )
        s_in, s_led = st.columns([0.46, 0.54], gap="large")
        with s_in:
            sol_turnkey = float(cur_fin.solar_turnkey_eur_kwp)
            sol_use_detail = (sel_sol_mode == "detailed")
            sol_mod = float(cur_fin.solar_modules_eur_wp)
            sol_inv = float(cur_fin.solar_inverter_eur_w)
            sol_mnt = float(cur_fin.solar_mounting_eur_wp)
            sol_om = float(cur_fin.solar_om_pct_of_capex)
            sol_lump_capex = float(cur_fin.solar_lump_sum_capex_eur)
            sol_lump_om = float(cur_fin.solar_lump_sum_om_eur_year)

            if sel_sol_mode == "turnkey":
                sol_turnkey = st.number_input(
                    f"Turnkey Solar CAPEX ({curr}/kWp)",
                    min_value=0.0, max_value=1e10, value=sol_turnkey, step=25.0,
                    key="comb_fin_sol_turnkey", disabled=not cur_sys.enable_solar,
                )
                sol_om = st.number_input(
                    "Annual OPEX (% of CAPEX/yr)",
                    min_value=0.0, max_value=25.0, value=sol_om, step=0.25,
                    key="comb_fin_sol_om", disabled=not cur_sys.enable_solar,
                )
            elif sel_sol_mode == "detailed":
                sd1, sd2, sd3 = st.columns(3)
                with sd1:
                    sol_mod = st.number_input(
                        f"Modules ({curr}/Wp)",
                        min_value=0.0, max_value=1e8, value=sol_mod, step=0.02, format="%.2f",
                        key="comb_fin_sol_mod", disabled=not cur_sys.enable_solar,
                    )
                with sd2:
                    sol_inv = st.number_input(
                        f"Inverter ({curr}/W)",
                        min_value=0.0, max_value=1e8, value=sol_inv, step=0.01, format="%.2f",
                        key="comb_fin_sol_inv", disabled=not cur_sys.enable_solar,
                    )
                with sd3:
                    sol_mnt = st.number_input(
                        f"Mounting ({curr}/Wp)",
                        min_value=0.0, max_value=1e8, value=sol_mnt, step=0.02, format="%.2f",
                        key="comb_fin_sol_mnt", disabled=not cur_sys.enable_solar,
                    )
                sol_om = st.number_input(
                    "Annual OPEX (% of CAPEX/yr)",
                    min_value=0.0, max_value=25.0, value=sol_om, step=0.25,
                    key="comb_fin_sol_om", disabled=not cur_sys.enable_solar,
                )
            else:
                so_1, so_2 = st.columns(2)
                with so_1:
                    sol_lump_capex = st.number_input(
                        f"Lump-Sum Solar CAPEX ({curr})",
                        min_value=0.0, max_value=1e12, value=sol_lump_capex, step=1000.0,
                        key="comb_fin_sol_lump_capex", disabled=not cur_sys.enable_solar,
                    )
                with so_2:
                    sol_lump_om = st.number_input(
                        f"Lump-Sum Annual OPEX ({curr}/yr, 0 = use %)",
                        min_value=0.0, max_value=1e12, value=sol_lump_om, step=250.0,
                        key="comb_fin_sol_lump_om", disabled=not cur_sys.enable_solar,
                    )

        with s_led:
            sol_rows = [{"group": f"Solar CAPEX ({fk.solar_pricing_mode})"}]
            if cur_fin.solar_lump_sum_capex_eur > 0.0:
                sol_rows.append({
                    "cells": [
                        "1.1 Lump-Sum Turnkey Quote (Override)",
                        f"Exact quote for {fmt_num(deriv.installed_kwp, 1)} kWp",
                        "&mdash;",
                        _fmt_curr(fk.solar_capex_eur, curr, html=True),
                    ]
                })
            elif cur_fin.solar_use_detailed_breakdown:
                sol_rows.extend([
                    {"cells": ["1.1 Solar Modules", f"{fmt_num(deriv.installed_kwp, 1)} kWp &times; {fmt_num(1000, 0)} &times; {c_html}{fmt_num(cur_fin.solar_modules_eur_wp, 2)}", "&mdash;", _fmt_curr(fk.solar_modules_capex_eur, curr, html=True)]},
                    {"cells": ["1.2 Solar Inverters", f"{fmt_num(deriv.installed_kwp, 1)} kWp &times; {fmt_num(1000, 0)} &times; {c_html}{fmt_num(cur_fin.solar_inverter_eur_w, 2)}", "&mdash;", _fmt_curr(fk.solar_inverter_capex_eur, curr, html=True)]},
                    {"cells": ["1.3 Mounting &amp; Installation", f"{fmt_num(deriv.installed_kwp, 1)} kWp &times; {fmt_num(1000, 0)} &times; {c_html}{fmt_num(cur_fin.solar_mounting_eur_wp, 2)}", "&mdash;", _fmt_curr(fk.solar_mounting_capex_eur, curr, html=True)]},
                ])
            else:
                sol_rows.append({
                    "cells": [
                        "1.1 Turnkey Solar PV System",
                        f"{fmt_num(deriv.installed_kwp, 1)} kWp &times; {c_html}{fmt_num(cur_fin.solar_turnkey_eur_kwp, 0)}/kWp",
                        "&mdash;",
                        _fmt_curr(fk.solar_capex_eur, curr, html=True),
                    ]
                })

            om_calc_txt = (
                "Lump-Sum OPEX Override"
                if cur_fin.solar_lump_sum_om_eur_year > 0.0
                else f"{fmt_num(cur_fin.solar_om_pct_of_capex, 2)}% &times; {_fmt_curr(fk.solar_capex_eur, curr, html=True)}"
            )
            sol_rows.extend([
                {"group": f"Annual Operating Cost (OPEX — {fk.solar_opex_pricing_mode})"},
                {"cells": ["2.1 Annual OPEX (O&amp;M)", om_calc_txt, _fmt_curr(fk.solar_om_eur / 12.0, curr, html=True), _fmt_curr(fk.solar_om_eur, curr, html=True)]},
            ])
            st.markdown(
                _render_sub_ledger_html(
                    header_title=f"Solar PV Cost Summary (Total CAPEX: {_fmt_curr(fk.solar_capex_eur, curr, html=True)})",
                    columns=["Cost Line Item", "Calculation Basis", "Monthly", "CAPEX / Annual OPEX"],
                    rows=sol_rows,
                    footer_cells=[
                        "= TOTAL ANNUAL SOLAR OPEX",
                        f"{_fmt_curr(fk.solar_om_eur / 12.0, curr, html=True)}/mo",
                        f"{_fmt_curr(fk.solar_om_eur, curr, html=True)}/yr",
                    ],
                    accent_color="#FACC15",
                    is_enabled=cur_sys.enable_solar,
                    currency_code=curr,
                ),
                unsafe_allow_html=True,
            )
            if cur_sys.enable_solar and deriv.installed_kwp > 0.0:
                ov_tag = " (Lump-Sum Override Active)" if cur_fin.solar_lump_sum_capex_eur > 0.0 else ""
                st.caption(
                    f":material/fact_check: **Market Check{ov_tag}:** Implied Solar CAPEX = **{_fmt_curr(fk.solar_implied_eur_kwp, curr)} / kWp**"
                )

    return sol_turnkey, sol_use_detail, sol_mod, sol_inv, sol_mnt, sol_om, sol_lump_capex, sol_lump_om


def _render_battery_capex_expander(
    cur_sys: CombinedSystemConfig,
    cur_fin: CombinedFinancialConfig,
    fk,
    curr: str,
    c_html: str,
    sel_bat_mode: str,
):
    """Renders Section 2 of the Hardware Costs form: Battery Storage (BESS) CAPEX, Repowering & OPEX."""
    bat_badge = (
        f"{fmt_num(cur_sys.battery_capacity_kwh, 0)} kWh / {fmt_num(cur_sys.battery_power_kw, 0)} kW Active"
        if cur_sys.enable_battery
        else f"INACTIVE — {_fmt_curr(0, curr)}"
    )
    with st.expander(f":material/battery_charging_full: Battery CAPEX & OPEX ({bat_badge})", expanded=cur_sys.enable_battery):
        b_units = int(st.session_state.get("comb_bess_unit_count", 0) or 0)
        b_ukwh = float(st.session_state.get("comb_bess_unit_kwh", 0.0) or 0.0)
        if (b_units <= 0 or b_ukwh <= 0.0) and cur_sys.battery_capacity_kwh > 0.0:
            b_units, b_ukwh = determine_smart_modular_units(cur_sys.battery_capacity_kwh)
        c_rate = (cur_sys.battery_power_kw / cur_sys.battery_capacity_kwh) if cur_sys.battery_capacity_kwh > 0.0 else 0.0
        dur_h = (cur_sys.battery_capacity_kwh / cur_sys.battery_power_kw) if cur_sys.battery_power_kw > 0.0 else 0.0
        st.info(
            f":material/info: **Technical Profile:** Gross Capacity: **{fmt_num(cur_sys.battery_capacity_kwh, 0)} kWh** "
            f"(**{b_units} x {fmt_num(b_ukwh, 0)} kWh**) "
            f"| Inverter Power: **{fmt_num(cur_sys.battery_power_kw, 1)} kW** "
            f"| C-Rate: **{fmt_num(c_rate, 2)} C ({fmt_num(dur_h, 1)}h storage)**",
        )
        b_in, b_led = st.columns([0.46, 0.54], gap="large")
        with b_in:
            bat_rack = float(cur_fin.battery_capex_eur_kwh)
            bat_inv = float(cur_fin.battery_capex_eur_kw)
            bat_bop = float(cur_fin.battery_fixed_bop_eur)
            bat_om = float(cur_fin.battery_om_pct_of_capex)
            bat_lump_capex = float(cur_fin.battery_lump_sum_capex_eur)
            bat_lump_om = float(cur_fin.battery_lump_sum_om_eur_year)

            if sel_bat_mode == "unit_rates":
                b1, b2 = st.columns(2)
                with b1:
                    bat_rack = st.number_input(
                        f"Storage Racks ({curr}/kWh)",
                        min_value=0.0, max_value=1e10, value=bat_rack, step=10.0,
                        key="comb_fin_bat_rack", disabled=not cur_sys.enable_battery,
                    )
                    bat_bop = st.number_input(
                        f"Installation & BoP ({curr})",
                        min_value=0.0, max_value=1e12, value=bat_bop, step=1000.0,
                        key="comb_fin_bat_bop", disabled=not cur_sys.enable_battery,
                    )
                with b2:
                    bat_inv = st.number_input(
                        f"Power Inverter / PCS ({curr}/kW)",
                        min_value=0.0, max_value=1e10, value=bat_inv, step=10.0,
                        key="comb_fin_bat_inv", disabled=not cur_sys.enable_battery,
                    )
                    bat_om = st.number_input(
                        "Annual OPEX (% of CAPEX/yr)",
                        min_value=0.0, max_value=25.0, value=bat_om, step=0.25,
                        key="comb_fin_bat_om", disabled=not cur_sys.enable_battery,
                    )
            else:
                bo_1, bo_2 = st.columns(2)
                with bo_1:
                    bat_lump_capex = st.number_input(
                        f"Lump-Sum Battery CAPEX ({curr})",
                        min_value=0.0, max_value=1e12, value=bat_lump_capex, step=1000.0,
                        key="comb_fin_bat_lump_capex", disabled=not cur_sys.enable_battery,
                    )
                with bo_2:
                    bat_lump_om = st.number_input(
                        f"Lump-Sum Annual OPEX ({curr}/yr, 0 = use %)",
                        min_value=0.0, max_value=1e12, value=bat_lump_om, step=250.0,
                        key="comb_fin_bat_lump_om", disabled=not cur_sys.enable_battery,
                    )

            st.caption("**Planned Cell Replacement (Repowering — Cyclic Interval):**")
            a1, a2, a3 = st.columns([1.25, 0.85, 0.90])
            with a1:
                en_aug = st.checkbox(
                    "Plan Cell Repowering",
                    value=bool(cur_fin.enable_battery_augmentation),
                    key="comb_fin_bat_aug_chk", disabled=not cur_sys.enable_battery,
                )
            with a2:
                aug_yr = st.number_input(
                    "Interval (yrs)", min_value=5, max_value=29, value=int(cur_fin.battery_augmentation_year), step=1,
                    key="comb_fin_bat_aug_yr", disabled=not (cur_sys.enable_battery and en_aug),
                )
            with a3:
                aug_pct = st.number_input(
                    "Cost (% Base)", min_value=10.0, max_value=100.0, value=float(cur_fin.battery_augmentation_pct_of_racks), step=5.0,
                    key="comb_fin_bat_aug_pct", disabled=not (cur_sys.enable_battery and en_aug),
                    help="Applied to Storage Racks under unit pricing, or to total BESS lump sum if Lump-Sum mode is active.",
                )
            aug_lump = st.number_input(
                f"Repowering Lump-Sum Override ({curr}, 0 = use % above)",
                min_value=0.0, max_value=1e12, value=float(cur_fin.battery_augmentation_lump_sum_eur), step=1000.0,
                key="comb_fin_bat_aug_lump", disabled=not (cur_sys.enable_battery and en_aug),
            )

        with b_led:
            bat_rows = [{"group": f"Battery CAPEX ({fk.battery_pricing_mode})"}]
            if cur_fin.battery_lump_sum_capex_eur > 0.0:
                bat_rows.append({
                    "cells": [
                        "2.1 Lump-Sum Turnkey Quote (Override)",
                        f"Exact quote for {fmt_num(cur_sys.battery_capacity_kwh, 0)} kWh / {fmt_num(cur_sys.battery_power_kw, 0)} kW",
                        "&mdash;",
                        _fmt_curr(fk.battery_capex_eur, curr, html=True),
                    ]
                })
            else:
                bat_rows.extend([
                    {"cells": ["2.1 Storage Racks", f"{fmt_num(cur_sys.battery_capacity_kwh, 0)} kWh &times; {c_html}{fmt_num(cur_fin.battery_capex_eur_kwh, 0)}/kWh", "&mdash;", _fmt_curr(fk.battery_rack_capex_eur, curr, html=True)]},
                    {"cells": ["2.2 Bidirectional Inverter (PCS)", f"{fmt_num(cur_sys.battery_power_kw, 0)} kW &times; {c_html}{fmt_num(cur_fin.battery_capex_eur_kw, 0)}/kW", "&mdash;", _fmt_curr(fk.battery_inverter_capex_eur, curr, html=True)]},
                    {"cells": ["2.3 Installation &amp; BoP", "Fixed Balance of Plant", "&mdash;", _fmt_curr(fk.battery_bop_capex_eur, curr, html=True)]},
                ])
            bat_rows.append({
                "cells": [
                    "<b>= Total Battery CAPEX</b>",
                    "Battery Turnkey CAPEX",
                    "&mdash;",
                    f"<b>{_fmt_curr(fk.battery_capex_eur, curr, html=True)}</b>",
                ]
            })

            rep_desc = (
                f"Year {int(cur_fin.battery_augmentation_year)} ({fk.battery_repowering_mode})"
                if cur_fin.enable_battery_augmentation
                else "Not planned"
            )
            bat_om_desc = (
                "Lump-Sum OPEX Override"
                if cur_fin.battery_lump_sum_om_eur_year > 0.0
                else f"{fmt_num(cur_fin.battery_om_pct_of_capex, 2)}% &times; {_fmt_curr(fk.battery_capex_eur, curr, html=True)}"
            )
            bat_rows.extend([
                {"group": "Mid-Life Repowering &amp; Annual OPEX"},
                {"cells": [f"Planned Cell Repowering (Yr {int(cur_fin.battery_augmentation_year)})", rep_desc, "&mdash;", _fmt_curr(fk.battery_augmentation_eur, curr, html=True)]},
                {"cells": [f"Annual Battery OPEX ({fk.battery_opex_pricing_mode})", bat_om_desc, _fmt_curr(fk.battery_om_eur / 12.0, curr, html=True), _fmt_curr(fk.battery_om_eur, curr, html=True)]},
            ])
            st.markdown(
                _render_sub_ledger_html(
                    header_title=f"Battery Storage Cost Summary (Total CAPEX: {_fmt_curr(fk.battery_capex_eur, curr, html=True)})",
                    columns=["Cost Line Item", "Calculation Basis", "Monthly", "CAPEX / Annual OPEX"],
                    rows=bat_rows,
                    footer_cells=[
                        "= TOTAL ANNUAL BATTERY OPEX",
                        f"{_fmt_curr(fk.battery_om_eur / 12.0, curr, html=True)}/mo",
                        f"{_fmt_curr(fk.battery_om_eur, curr, html=True)}/yr",
                    ],
                    accent_color="#22C55E",
                    is_enabled=cur_sys.enable_battery,
                    currency_code=curr,
                ),
                unsafe_allow_html=True,
            )
            if cur_sys.enable_battery and cur_sys.battery_capacity_kwh > 0.0:
                ov_tag = " (Lump-Sum Override Active)" if cur_fin.battery_lump_sum_capex_eur > 0.0 else ""
                st.caption(
                    f":material/fact_check: **Market Check{ov_tag}:** Implied BESS CAPEX = "
                    f"**{_fmt_curr(fk.battery_implied_eur_kwh, curr)} / kWh** | "
                    f"**{_fmt_curr(fk.battery_implied_eur_kw, curr)} / kW**"
                )

    return bat_rack, bat_inv, bat_bop, bat_om, bat_lump_capex, bat_lump_om, en_aug, aug_yr, aug_pct, aug_lump
