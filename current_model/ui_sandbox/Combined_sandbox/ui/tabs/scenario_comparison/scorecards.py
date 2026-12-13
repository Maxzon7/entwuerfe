"""
Scenario scorecards, snapshot restore helper, and Zone 2 Winner Banner for Subtab 7
(`ui_sandbox/Combined_sandbox/ui/tabs/scenario_comparison/scorecards.py`).
"""

from typing import Optional
import streamlit as st

try:
    from ui.common.cards import render_kpi_card
except ImportError:
    from current_model.ui.common.cards import render_kpi_card

from ....domain.formatting import fmt_num
from ....domain.models import CombinedScenarioSnapshot
from ....scenarios import build_restore_widget_sync_payload, format_currency_value


def _hardware_badge(snap: CombinedScenarioSnapshot) -> str:
    """Formats a concise hardware summary badge for a saved snapshot card."""
    cfg = snap.system_config
    parts = [f"Grid Limit {fmt_num(cfg.grid_limit_kw, 0)} kW"]
    if cfg.enable_solar:
        parts.append(f"PV {fmt_num(snap.solar_derivation.installed_kwp, 1)} kWp")
    else:
        parts.append("PV Off")
    if cfg.enable_battery:
        parts.append(f"BESS {fmt_num(cfg.battery_capacity_kwh, 0)} kWh / {fmt_num(cfg.battery_power_kw, 0)} kW")
    else:
        parts.append("BESS Off")
    if cfg.enable_generator:
        parts.append(f"Gen {fmt_num(cfg.generator_rated_kw, 0)} kW ({cfg.fuel_type})")
    else:
        parts.append("Gen Off")
    return " | ".join(parts)


def _apply_snapshot_to_live_editor(snapshot: CombinedScenarioSnapshot) -> None:
    """Commits a snapshot's configs and staged widget keys to live session state and clears stale caches."""
    payload = build_restore_widget_sync_payload(
        snapshot=snapshot,
        current_dso_tou_v=int(st.session_state.get("comb_fin_dso_tou_v", 0)),
    )
    st.session_state["comb_system_cfg"] = payload["system_config"]
    st.session_state["comb_rules_cfg"] = payload["rules_config"]
    st.session_state["comb_fin_cfg"] = payload["financial_config"]
    st.session_state["comb_pending_mix_widget_sync"] = payload["comb_pending_mix_widget_sync"]
    st.session_state["comb_pending_solar_widget_sync"] = payload["comb_pending_solar_widget_sync"]
    st.session_state["comb_pending_fin_widget_sync"] = payload["comb_pending_fin_widget_sync"]

    for stale_key in (
        "comb_dispatch_fp",
        "comb_sandbox_result",
        "comb_cached_excel_bytes",
        "comb_bess_sizing_fp",
        "comb_cached_dual_bess",
        "comb_cached_dual_bess_pair",
        "comb_gen_sizing_fp",
        "comb_cached_dual_gen",
        "comb_mix_preview_bundle",
        "comb_mix_preview_fp",
        "comb_mix_synced_sys_fp",
        "comb_latest_bottleneck_df",
    ):
        st.session_state.pop(stale_key, None)


def _render_scenario_scorecard_column(slot_id: str, snap: CombinedScenarioSnapshot) -> None:
    """Renders Sub-Tab 6.3 + Level 3 style KPI cards inside one scenario column for direct visual comparison."""
    kp = snap.kpis
    ut = snap.utilization_diagnostics
    has_fin = bool(getattr(snap.system_config, "enable_financials", False) and snap.financial_kpis is not None)
    fk = snap.financial_kpis
    curr = str(snap.financial_config.currency_code or "EUR")

    with st.container(border=True):
        st.markdown(f"###### Scenario {slot_id}: {snap.name}")
        st.caption(_hardware_badge(snap))

        if has_fin and fk is not None:
            pb_str = f"{fmt_num(fk.payback_years, 1)} yrs" if fk.payback_years is not None else "N/A"
            irr_str = f"{fmt_num(fk.irr_15y_pct, 1)}%" if fk.irr_15y_pct is not None else "N/A"
            f1, f2 = st.columns(2)
            with f1:
                render_kpi_card(
                    title="Total CAPEX",
                    value=format_currency_value(fk.total_capex_eur, curr),
                    subtext=(
                        f"Avoided grid upgrade: -{format_currency_value(fk.avoided_grid_upgrade_capex_eur, curr)}"
                        if fk.avoided_grid_upgrade_capex_eur > 0
                        else "Net system CAPEX"
                    ),
                    status="default",
                )
            with f2:
                render_kpi_card(
                    title="Annual Savings (Year 1)",
                    value=f"{format_currency_value(fk.annual_savings_eur, curr, signed=True)} / yr",
                    subtext=f"New Annual OPEX: {format_currency_value(fk.total_annual_opex_eur, curr)}/yr",
                    status="ok" if fk.annual_savings_eur > 0 else "alert",
                )
            f3, f4 = st.columns(2)
            with f3:
                render_kpi_card(
                    title="Payback Period",
                    value=pb_str,
                    subtext=f"NPV: {format_currency_value(fk.npv_15y_eur, curr, signed=True)} | IRR: {irr_str}",
                    status="ok" if fk.payback_years is not None else "alert",
                )
            with f4:
                h_yrs = int(getattr(fk, "analysis_horizon_years", 15) or 15)
                render_kpi_card(
                    title=f"{h_yrs}-Year Net Profit",
                    value=format_currency_value(fk.tco_15y_savings_eur, curr, signed=True),
                    subtext=f"{h_yrs}Y total cost: {format_currency_value(fk.tco_15y_combined_eur, curr)}",
                    status="ok" if fk.tco_15y_savings_eur > 0 else "alert",
                )

        t1, t2 = st.columns(2)
        with t1:
            render_kpi_card(
                title="Grid Peak Demand",
                value=f"{fmt_num(kp.original_peak_kw, 1)} → {fmt_num(kp.new_grid_peak_kw, 1)} kW",
                subtext=f"Limit {fmt_num(kp.grid_limit_kw, 0)} kW (-{fmt_num(kp.peak_reduction_kw, 1)} kW shaved)",
                status="ok" if kp.grid_limit_met else "alert",
            )
        with t2:
            render_kpi_card(
                title="Remaining Overload",
                value=f"{fmt_num(kp.remaining_overload_hours, 1)} hrs | {fmt_num(kp.remaining_overload_kwh, 0)} kWh",
                subtext=f"{fmt_num(0.0, 1)} hrs remaining" if kp.remaining_overload_hours <= 0.05 else f"{fmt_num(kp.overload_eliminated_pct, 1)}% eliminated",
                status="ok" if kp.remaining_overload_hours <= 0.05 else "alert",
            )
        t3, t4 = st.columns(2)
        with t3:
            render_kpi_card(
                title="Electricity Supply Split",
                value=f"Grid {fmt_num(ut.grid_direct_pct, 0)}% | Solar {fmt_num(ut.solar_direct_pct, 0)}%",
                subtext=f"Battery {fmt_num(ut.battery_discharge_pct, 0)}% | Generator {fmt_num(ut.generator_direct_pct, 0)}%",
                status="default",
            )
        with t4:
            render_kpi_card(
                title="System Operation",
                value=f"{fmt_num(kp.battery_equivalent_cycles, 1)} cyc | {fmt_num(kp.generator_runtime_hours, 1)} hrs",
                subtext=(
                    f"Gen fuel: {fmt_num(kp.generator_fuel_total, 0)} {kp.generator_fuel_unit}"
                    if snap.system_config.enable_generator
                    else f"On-site supply: {fmt_num(max(0.0, 100.0 - ut.grid_direct_pct), 1)}%"
                ),
                status="default",
            )


def _render_executive_winner_and_kpis(
    snap_a: Optional[CombinedScenarioSnapshot],
    snap_b: Optional[CombinedScenarioSnapshot],
) -> None:
    """Renders Zone 2 Winner Banner and direct side-by-side single-scenario KPI scorecards."""
    if snap_a is None and snap_b is None:
        return

    has_fin_a = bool(snap_a is not None and getattr(snap_a.system_config, "enable_financials", False))
    has_fin_b = bool(snap_b is not None and getattr(snap_b.system_config, "enable_financials", False))
    both_fin = (snap_a is not None and snap_b is not None and has_fin_a and has_fin_b)

    if snap_a is not None and snap_b is not None:
        kp_a, kp_b = snap_a.kpis, snap_b.kpis
        ut_a, ut_b = snap_a.utilization_diagnostics, snap_b.utilization_diagnostics
        ov_a_ok, ov_b_ok = kp_a.remaining_overload_hours <= 0.05, kp_b.remaining_overload_hours <= 0.05
        if ov_a_ok and ov_b_ok:
            ov_summary = "Both A & B meet the grid limit with 0.0 hrs overload"
        elif ov_a_ok or ov_b_ok:
            ov_summary = f"{snap_a.name if ov_a_ok else snap_b.name} meets the grid limit with 0.0 hrs overload"
        else:
            better = snap_a if kp_a.remaining_overload_hours <= kp_b.remaining_overload_hours else snap_b
            ov_summary = f"Lowest remaining overload: {better.name}"

        if not both_fin:
            peak_winner = snap_a if kp_a.new_grid_peak_kw <= kp_b.new_grid_peak_kw else snap_b
            onsite_a = max(0.0, 100.0 - float(ut_a.grid_direct_pct))
            onsite_b = max(0.0, 100.0 - float(ut_b.grid_direct_pct))
            onsite_winner = snap_a if onsite_a >= onsite_b else snap_b
            st.success(
                f":material/emoji_events: **Side-by-Side Comparison Summary (Financials Off):**  \n"
                f"- **Lowest Grid Peak:** **{peak_winner.name}** ({fmt_num(peak_winner.kpis.new_grid_peak_kw, 1)} kW)  \n"
                f"- **Highest On-Site Supply:** **{onsite_winner.name}** ({fmt_num(max(onsite_a, onsite_b), 1)}%)  \n"
                f"- **Grid Compliance:** **{ov_summary}**"
            )
            st.info(
                ":material/info: **Financials Off:** Enable **Financials** in the top bar and re-save a scenario to compare CAPEX, OPEX savings, and payback period."
            )
        else:
            curr_a = str(snap_a.financial_config.currency_code or "EUR")
            curr_b = str(snap_b.financial_config.currency_code or "EUR")
            fk_a, fk_b = snap_a.financial_kpis, snap_b.financial_kpis
            hz_a = int(getattr(fk_a, "analysis_horizon_years", 15) or 15)
            hz_b = int(getattr(fk_b, "analysis_horizon_years", 15) or 15)
            if hz_a != hz_b:
                st.warning(
                    f":material/warning: **Analysis Horizon Mismatch:** Scenario A uses **{hz_a} years** while "
                    f"Scenario B uses **{hz_b} years**. Re-save both scenarios with the same horizon in Tab 6.3 "
                    "for apples-to-apples TCO and NPV comparison."
                )
            if curr_a == curr_b:
                tco_winner = snap_a if fk_a.tco_15y_combined_eur <= fk_b.tco_15y_combined_eur else snap_b
                capex_winner = snap_a if fk_a.total_capex_eur <= fk_b.total_capex_eur else snap_b
                pb_a = fk_a.payback_years if fk_a.payback_years is not None else float("inf")
                pb_b = fk_b.payback_years if fk_b.payback_years is not None else float("inf")
                pb_winner_txt = snap_a.name if pb_a < pb_b else (snap_b.name if pb_b < pb_a else ("Tie" if pb_a < float("inf") else "N/A"))
                st.success(
                    f":material/emoji_events: **Comparison Summary:**  \n"
                    f"- **Best 15-Year Cost / Profit:** **{tco_winner.name}** ({format_currency_value(tco_winner.financial_kpis.tco_15y_combined_eur, curr_a)} total cost)  \n"
                    f"- **Lowest CAPEX:** **{capex_winner.name}** ({format_currency_value(capex_winner.financial_kpis.total_capex_eur, curr_a)})  \n"
                    f"- **Fastest Payback Period:** **{pb_winner_txt}** | **Grid Limit:** **{ov_summary}**"
                )
            else:
                st.warning(
                    f":material/currency_exchange: **Mixed Currencies ({curr_a} vs. {curr_b}):** "
                    "Recalculate snapshots on the active baseline currency above for same-currency financial comparisons."
                )

        c_left, c_right = st.columns(2)
        with c_left:
            _render_scenario_scorecard_column("A", snap_a)
        with c_right:
            _render_scenario_scorecard_column("B", snap_b)
        return

    single_slot = "A" if snap_a is not None else "B"
    single_snap = snap_a if snap_a is not None else snap_b
    assert single_snap is not None
    st.info(
        f":material/info: **Slot {single_slot} Saved ({single_snap.name}):** "
        f"Save a second system in Slot {'B' if single_slot == 'A' else 'A'} for direct side-by-side comparison."
    )
    _render_scenario_scorecard_column(single_slot, single_snap)
