"""
Scenario hardware descriptions, A/B comparison matrix, and N-scenario leaderboard
(`ui_sandbox/Combined_sandbox/scenarios/matrices.py`).
"""

from typing import Any, Dict, List, Optional, Sequence
import pandas as pd

from ..domain.formatting import fmt_curr, fmt_num
from ..domain.models import CombinedScenarioSnapshot
from .snapshots import format_currency_value


def _describe_hardware_solar(snap: CombinedScenarioSnapshot) -> str:
    if not snap.system_config.enable_solar:
        return "Off"
    return f"{fmt_num(snap.solar_derivation.installed_kwp, 1)} kWp ({fmt_num(snap.solar_derivation.effective_share_pct, 0)}%)"


def _describe_hardware_bess(snap: CombinedScenarioSnapshot) -> str:
    cfg = snap.system_config
    if not cfg.enable_battery:
        return "Off"
    dur_h = cfg.battery_capacity_kwh / max(1.0, cfg.battery_power_kw)
    return f"{fmt_num(cfg.battery_capacity_kwh, 0)} kWh / {fmt_num(cfg.battery_power_kw, 0)} kW ({fmt_num(dur_h, 1)}h)"


def _describe_hardware_gen(snap: CombinedScenarioSnapshot) -> str:
    cfg = snap.system_config
    if not cfg.enable_generator:
        return "Off"
    return f"{fmt_num(cfg.generator_rated_kw, 0)} kW ({cfg.fuel_type})"


def _describe_rules(snap: CombinedScenarioSnapshot) -> str:
    r = snap.rules_config
    r1 = "Bat 1st" if r.rule1_peak_priority == "battery_first" else "Gen 1st"
    r2 = (
        f"SC+Res({r.peak_reserve_soc_pct:.0f}%)"
        if r.rule2_battery_strategy == "self_consumption_reserve"
        else "Peak Shave"
    )
    r3_map = {
        "solar_only": "Sol",
        "solar_and_grid": "Sol+Grd",
        "solar_and_generator": "Sol+Gen",
        "all_sources": "All",
    }
    r3 = r3_map.get(r.rule3_charging_sources, r.rule3_charging_sources)
    return f"R1: {r1} | R2: {r2} | R3: {r3}"


def build_ab_comparison_matrix_df(
    snap_a: Optional[CombinedScenarioSnapshot] = None,
    snap_b: Optional[CombinedScenarioSnapshot] = None,
    scenarios: Optional[Sequence[CombinedScenarioSnapshot]] = None,
) -> pd.DataFrame:
    """
    Constructs a structured comparison DataFrame across Current Situation (Baseline),
    Scenario A, Scenario B, and Delta (B vs. A) covering Dimensioning, Technical KPIs,
    and 4-Pillar + 15-Year Financial outcomes. Accepts optional `scenarios` list (`1..N` ready).
    """
    if scenarios is not None and snap_a is None and snap_b is None:
        clean_list = [s for s in scenarios if s is not None]
        snap_a = clean_list[0] if len(clean_list) >= 1 else None
        snap_b = clean_list[1] if len(clean_list) >= 2 else None

    cols = ["Category", "Metric / KPI", "Current Situation", "Scenario A", "Scenario B", "Delta (B vs. A)"]
    ref = snap_a if snap_a is not None else snap_b
    if ref is None:
        return pd.DataFrame(columns=cols)

    same_curr = bool(
        snap_a is not None
        and snap_b is not None
        and snap_a.financial_config.currency_code == snap_b.financial_config.currency_code
    )
    ref_curr = str(ref.financial_config.currency_code or "EUR")

    def _fmt_curr_snap(snap: Optional[CombinedScenarioSnapshot], val_fn, signed: bool = False) -> str:
        if snap is None:
            return "—"
        c = str(snap.financial_config.currency_code or "EUR")
        return format_currency_value(float(val_fn(snap)), currency_code=c, signed=signed)

    def _fmt_curr_delta(val_fn) -> str:
        if snap_a is None or snap_b is None:
            return "—"
        if not same_curr:
            return "Mixed Currency"
        diff = float(val_fn(snap_b)) - float(val_fn(snap_a))
        return format_currency_value(diff, currency_code=ref_curr, signed=True)

    def _fmt_num_delta(val_fn, unit: str = "", decimals: int = 1) -> str:
        if snap_a is None or snap_b is None:
            return "—"
        diff = float(val_fn(snap_b)) - float(val_fn(snap_a))
        return f"{fmt_num(diff, decimals, signed=True)}{(' ' + unit) if unit else ''}"

    def _opt_payback(pb: Optional[float]) -> str:
        return f"{fmt_num(pb, 1)} yrs" if pb is not None else "N/A"

    def _opt_payback_delta(attr: str) -> str:
        if snap_a is None or snap_b is None:
            return "—"
        va = getattr(snap_a.financial_kpis, attr, None)
        vb = getattr(snap_b.financial_kpis, attr, None)
        if va is None or vb is None:
            return "N/A"
        return f"{fmt_num(float(vb) - float(va), 1, signed=True)} yrs"

    def _opt_pct(val: Optional[float]) -> str:
        return f"{fmt_num(val, 1)}%" if val is not None else "N/A"

    def _opt_pct_delta(attr: str) -> str:
        if snap_a is None or snap_b is None:
            return "—"
        va = getattr(snap_a.financial_kpis, attr, None)
        vb = getattr(snap_b.financial_kpis, attr, None)
        if va is None or vb is None:
            return "N/A"
        return f"{fmt_num(float(vb) - float(va), 1, signed=True)} pp"

    rows: List[Dict[str, str]] = []

    def add_row(cat: str, metric: str, cur_v: str, a_v: str, b_v: str, d_v: str) -> None:
        rows.append({
            "Category": cat,
            "Metric / KPI": metric,
            "Current Situation": cur_v,
            "Scenario A": a_v,
            "Scenario B": b_v,
            "Delta (B vs. A)": d_v,
        })

    # 1. Dimensioning & Rules
    add_row("Dimensioning & Rules", "Scenario Name", "Status Quo (No Add-On Hardware)", snap_a.name if snap_a else "—", snap_b.name if snap_b else "—", "—")
    add_row("Dimensioning & Rules", "Contracted Grid Limit (kW)", f"{fmt_num(ref.system_config.grid_limit_kw, 0)} kW", f"{fmt_num(snap_a.system_config.grid_limit_kw, 0)} kW" if snap_a else "—", f"{fmt_num(snap_b.system_config.grid_limit_kw, 0)} kW" if snap_b else "—", _fmt_num_delta(lambda s: s.system_config.grid_limit_kw, "kW", 0))
    add_row("Dimensioning & Rules", "Solar PV Size", "Off", _describe_hardware_solar(snap_a) if snap_a else "—", _describe_hardware_solar(snap_b) if snap_b else "—", _fmt_num_delta(lambda s: s.solar_derivation.installed_kwp if s.system_config.enable_solar else 0.0, "kWp", 1))
    add_row("Dimensioning & Rules", "Battery Storage (kWh / kW)", "Off", _describe_hardware_bess(snap_a) if snap_a else "—", _describe_hardware_bess(snap_b) if snap_b else "—", _fmt_num_delta(lambda s: s.system_config.battery_capacity_kwh if s.system_config.enable_battery else 0.0, "kWh", 0))
    add_row("Dimensioning & Rules", "Peaking Generator (kW & Fuel)", "Off", _describe_hardware_gen(snap_a) if snap_a else "—", _describe_hardware_gen(snap_b) if snap_b else "—", _fmt_num_delta(lambda s: s.system_config.generator_rated_kw if s.system_config.enable_generator else 0.0, "kW", 0))
    add_row("Dimensioning & Rules", "Operating Rules (R1 / R2 / R3)", "Grid Only", _describe_rules(snap_a) if snap_a else "—", _describe_rules(snap_b) if snap_b else "—", "—")

    # 2. Technical Performance
    tech_num_specs = [
        ("Peak Grid Demand (kW)", f"{fmt_num(ref.kpis.original_peak_kw, 1)} kW", lambda s: s.kpis.new_grid_peak_kw, "kW", 1, "kW"),
        ("Peak Demand Shaved (kW)", f"{fmt_num(0.0, 1)} kW", lambda s: s.kpis.peak_reduction_kw, "kW", 1, "kW"),
        ("Remaining Overload (hrs/yr)", f"{fmt_num(ref.kpis.baseline_overload_hours, 1)} hrs", lambda s: s.kpis.remaining_overload_hours, "hrs", 1, "hrs"),
        ("Remaining Overload Energy (kWh/yr)", f"{fmt_num(ref.kpis.baseline_overload_kwh, 0)} kWh", lambda s: s.kpis.remaining_overload_kwh, "kWh", 0, "kWh"),
        ("Overload Eliminated (%)", f"{fmt_num(0.0, 1)}%", lambda s: s.kpis.overload_eliminated_pct, "%", 1, "pp"),
        ("On-Site Autarky Share (%)", f"{fmt_num(0.0, 1)}%", lambda s: max(0.0, 100.0 - s.utilization_diagnostics.grid_direct_pct), "%", 1, "pp"),
        ("Supply Share: Grid (%)", f"{fmt_num(100.0, 1)}%", lambda s: s.utilization_diagnostics.grid_direct_pct, "%", 1, "pp"),
        ("Supply Share: Solar Direct (%)", f"{fmt_num(0.0, 1)}%", lambda s: s.utilization_diagnostics.solar_direct_pct, "%", 1, "pp"),
        ("Supply Share: Battery Discharge (%)", f"{fmt_num(0.0, 1)}%", lambda s: s.utilization_diagnostics.battery_discharge_pct, "%", 1, "pp"),
        ("Supply Share: Generator (%)", f"{fmt_num(0.0, 1)}%", lambda s: s.utilization_diagnostics.generator_direct_pct, "%", 1, "pp"),
        ("Annual Residual Grid Import (MWh/yr)", f"{fmt_num(ref.kpis.annual_consumption_kwh / 1000.0, 1)} MWh", lambda s: s.kpis.grid_import_total_kwh / 1000.0, "MWh", 1, "MWh"),
        ("Solar Exported Surplus (MWh/yr)", f"{fmt_num(0.0, 1)} MWh", lambda s: (s.kpis.solar_export_kwh / 1000.0) if s.system_config.enable_solar else 0.0, "MWh", 1, "MWh"),
    ]
    for m_lbl, cur_str, fn, disp_unit, dec, d_unit in tech_num_specs:
        sep_u = "" if disp_unit == "%" else f" {disp_unit}"
        add_row("Technical Performance", m_lbl, cur_str, f"{fmt_num(fn(snap_a), dec)}{sep_u}" if snap_a else "—", f"{fmt_num(fn(snap_b), dec)}{sep_u}" if snap_b else "—", _fmt_num_delta(fn, d_unit, dec))

    add_row(
        "Technical Performance",
        "Solar Generation / Used On-Site",
        "Off",
        f"{fmt_num(snap_a.kpis.solar_total_generation_kwh / 1000.0, 1)} MWh ({fmt_num(snap_a.utilization_diagnostics.solar_utilization_pct, 0)}% used)" if snap_a and snap_a.system_config.enable_solar else ("Off" if snap_a else "—"),
        f"{fmt_num(snap_b.kpis.solar_total_generation_kwh / 1000.0, 1)} MWh ({fmt_num(snap_b.utilization_diagnostics.solar_utilization_pct, 0)}% used)" if snap_b and snap_b.system_config.enable_solar else ("Off" if snap_b else "—"),
        _fmt_num_delta(lambda s: (s.kpis.solar_total_generation_kwh / 1000.0) if s.system_config.enable_solar else 0.0, "MWh", 1),
    )
    add_row(
        "Technical Performance",
        "Battery Cycles / Capacity Used",
        f"{fmt_num(0.0, 1)} cyc",
        f"{fmt_num(snap_a.kpis.battery_equivalent_cycles, 1)} cyc ({fmt_num(snap_a.utilization_diagnostics.bess_capacity_utilization_pct, 0)}%)" if snap_a and snap_a.system_config.enable_battery else ("Off" if snap_a else "—"),
        f"{fmt_num(snap_b.kpis.battery_equivalent_cycles, 1)} cyc ({fmt_num(snap_b.utilization_diagnostics.bess_capacity_utilization_pct, 0)}%)" if snap_b and snap_b.system_config.enable_battery else ("Off" if snap_b else "—"),
        _fmt_num_delta(lambda s: s.kpis.battery_equivalent_cycles, "cyc", 1),
    )
    add_row(
        "Technical Performance",
        "Battery Min SoC / Unused Reserve",
        "Off",
        f"Min {fmt_num(snap_a.utilization_diagnostics.bess_min_soc_reached_pct, 0)}% ({fmt_num(snap_a.utilization_diagnostics.bess_unused_usable_kwh, 0)} kWh unused)" if snap_a and snap_a.system_config.enable_battery else ("Off" if snap_a else "—"),
        f"Min {fmt_num(snap_b.utilization_diagnostics.bess_min_soc_reached_pct, 0)}% ({fmt_num(snap_b.utilization_diagnostics.bess_unused_usable_kwh, 0)} kWh unused)" if snap_b and snap_b.system_config.enable_battery else ("Off" if snap_b else "—"),
        _fmt_num_delta(lambda s: s.utilization_diagnostics.bess_unused_usable_kwh if s.system_config.enable_battery else 0.0, "kWh", 0),
    )
    add_row(
        "Technical Performance",
        "Generator Runtime & Fuel",
        f"{fmt_num(0.0, 1)} hrs",
        f"{fmt_num(snap_a.kpis.generator_runtime_hours, 1)} hrs ({fmt_num(snap_a.kpis.generator_fuel_total, 0)} {snap_a.kpis.generator_fuel_unit})" if snap_a and snap_a.system_config.enable_generator else ("Off" if snap_a else "—"),
        f"{fmt_num(snap_b.kpis.generator_runtime_hours, 1)} hrs ({fmt_num(snap_b.kpis.generator_fuel_total, 0)} {snap_b.kpis.generator_fuel_unit})" if snap_b and snap_b.system_config.enable_generator else ("Off" if snap_b else "—"),
        _fmt_num_delta(lambda s: s.kpis.generator_runtime_hours, "hrs", 1),
    )

    # 3. Economics & 15-Year Financials (only when Financials was enabled on at least one snapshot)
    has_fin_a = bool(snap_a is not None and getattr(snap_a.system_config, "enable_financials", False))
    has_fin_b = bool(snap_b is not None and getattr(snap_b.system_config, "enable_financials", False))
    if not (has_fin_a or has_fin_b):
        return pd.DataFrame(rows, columns=cols)

    fin_ref = snap_a if has_fin_a else snap_b
    assert fin_ref is not None
    fin_ref_curr = str(fin_ref.financial_config.currency_code or "EUR")

    def _fin_curr_cell(snap: Optional[CombinedScenarioSnapshot], fn, signed: bool = False) -> str:
        if snap is None:
            return "—"
        if not getattr(snap.system_config, "enable_financials", False):
            return "Financials Off"
        return _fmt_curr_snap(snap, fn, signed=signed)

    def _fin_curr_delta_cell(fn) -> str:
        return _fmt_curr_delta(fn) if (has_fin_a and has_fin_b) else "—"

    econ_curr_specs = [
        ("Gross Hardware CAPEX", 0.0, lambda s: s.financial_kpis.gross_capex_eur, False),
        ("Avoided Grid Upgrade Credit", 0.0, lambda s: s.financial_kpis.avoided_grid_upgrade_capex_eur, False),
        ("Net CAPEX", 0.0, lambda s: s.financial_kpis.total_capex_eur, False),
        ("Year-1 Pillar 1: Energy Supply", fin_ref.financial_kpis.baseline_pillar1_supply_eur, lambda s: s.financial_kpis.combined_pillar1_supply_eur, False),
        ("Year-1 Pillar 2: DSO Network (excl. Penalties)", max(0.0, fin_ref.financial_kpis.baseline_pillar2_dso_eur - fin_ref.financial_kpis.baseline_penalty_cost_eur), lambda s: max(0.0, s.financial_kpis.combined_pillar2_dso_eur - s.financial_kpis.combined_grid_penalty_cost_eur), False),
        ("Year-1 Pillar 2: Overload Penalties", fin_ref.financial_kpis.baseline_penalty_cost_eur, lambda s: s.financial_kpis.combined_grid_penalty_cost_eur, False),
        ("Year-1 Pillar 3 & 4: Metering & Taxes", fin_ref.financial_kpis.baseline_pillar3_metering_eur + fin_ref.financial_kpis.baseline_pillar4_taxes_eur, lambda s: s.financial_kpis.combined_pillar3_metering_eur + s.financial_kpis.combined_pillar4_taxes_eur, False),
        ("Year-1 Total Grid Bill (4-Pillar)", fin_ref.financial_kpis.baseline_total_opex_eur, lambda s: s.financial_kpis.combined_grid_total_eur, False),
        ("Year-1 Hardware OPEX & Fuel", 0.0, lambda s: s.financial_kpis.system_om_and_fuel_y1_eur, False),
        ("Year-1 Solar Export Revenue", 0.0, lambda s: s.financial_kpis.solar_export_revenue_eur, False),
        ("Year-1 Total Annual OPEX", fin_ref.financial_kpis.baseline_total_opex_eur, lambda s: s.financial_kpis.total_annual_opex_eur, False),
        ("Year-1 Net Annual Savings (vs. Current)", 0.0, lambda s: s.financial_kpis.annual_savings_eur, True),
    ]
    for m_lbl, cur_val, fn, signed in econ_curr_specs:
        add_row("Economics & 15-Year Financials", m_lbl, format_currency_value(cur_val, fin_ref_curr), _fin_curr_cell(snap_a, fn, signed=signed), _fin_curr_cell(snap_b, fn, signed=signed), _fin_curr_delta_cell(fn))

    add_row("Economics & 15-Year Financials", "Payback Period", "—", (_opt_payback(snap_a.financial_kpis.payback_years) if has_fin_a else "Financials Off") if snap_a else "—", (_opt_payback(snap_b.financial_kpis.payback_years) if has_fin_b else "Financials Off") if snap_b else "—", _opt_payback_delta("payback_years") if (has_fin_a and has_fin_b) else "—")
    add_row("Economics & 15-Year Financials", "Discounted Payback Period", "—", (_opt_payback(snap_a.financial_kpis.discounted_payback_years) if has_fin_a else "Financials Off") if snap_a else "—", (_opt_payback(snap_b.financial_kpis.discounted_payback_years) if has_fin_b else "Financials Off") if snap_b else "—", _opt_payback_delta("discounted_payback_years") if (has_fin_a and has_fin_b) else "—")

    econ_15y_specs = [
        ("15-Year Cumulative TCO", fin_ref.financial_kpis.tco_15y_baseline_eur, lambda s: s.financial_kpis.tco_15y_combined_eur, False),
        ("15-Year TCO Net Savings (vs. Current)", 0.0, lambda s: s.financial_kpis.tco_15y_savings_eur, True),
        ("15-Year Net Present Value (NPV)", 0.0, lambda s: s.financial_kpis.npv_15y_eur, True),
    ]
    for m_lbl, cur_val, fn, signed in econ_15y_specs:
        add_row("Economics & 15-Year Financials", m_lbl, format_currency_value(cur_val, fin_ref_curr), _fin_curr_cell(snap_a, fn, signed=signed), _fin_curr_cell(snap_b, fn, signed=signed), _fin_curr_delta_cell(fn))

    add_row("Economics & 15-Year Financials", "15-Year Internal Rate of Return (IRR)", "—", (_opt_pct(snap_a.financial_kpis.irr_15y_pct) if has_fin_a else "Financials Off") if snap_a else "—", (_opt_pct(snap_b.financial_kpis.irr_15y_pct) if has_fin_b else "Financials Off") if snap_b else "—", _opt_pct_delta("irr_15y_pct") if (has_fin_a and has_fin_b) else "—")
    add_row("Economics & 15-Year Financials", "15-Year Benefit-Cost Ratio (BCR)", "—", (f"{fmt_num(snap_a.financial_kpis.benefit_cost_ratio_15y, 2)}x" if has_fin_a else "Financials Off") if snap_a else "—", (f"{fmt_num(snap_b.financial_kpis.benefit_cost_ratio_15y, 2)}x" if has_fin_b else "Financials Off") if snap_b else "—", _fmt_num_delta(lambda s: s.financial_kpis.benefit_cost_ratio_15y, "x", 2) if (has_fin_a and has_fin_b) else "—")
    add_row(
        "Economics & 15-Year Financials",
        "On-Site System LCOE (per kWh)",
        f"{fmt_curr(fin_ref.financial_kpis.effective_blended_grid_rate_eur_kwh, fin_ref_curr, decimals=3)}/kWh (Grid)",
        (f"{fmt_curr(snap_a.financial_kpis.system_lcoe_eur_kwh, str(snap_a.financial_config.currency_code or 'EUR'), decimals=3)}/kWh" if has_fin_a else "Financials Off") if snap_a else "—",
        (f"{fmt_curr(snap_b.financial_kpis.system_lcoe_eur_kwh, str(snap_b.financial_config.currency_code or 'EUR'), decimals=3)}/kWh" if has_fin_b else "Financials Off") if snap_b else "—",
        f"{fmt_num(snap_b.financial_kpis.system_lcoe_eur_kwh - snap_a.financial_kpis.system_lcoe_eur_kwh, 3, signed=True)}/kWh" if (has_fin_a and has_fin_b and same_curr) else "—",
    )
    add_row(
        "Economics & 15-Year Financials",
        "Annualized Cost per Shaved Peak kW",
        "—",
        (_fin_curr_cell(snap_a, lambda s: s.financial_kpis.annualized_cost_per_shaved_kw_eur) + "/kW/yr" if has_fin_a else "Financials Off") if snap_a else "—",
        (_fin_curr_cell(snap_b, lambda s: s.financial_kpis.annualized_cost_per_shaved_kw_eur) + "/kW/yr" if has_fin_b else "Financials Off") if snap_b else "—",
        _fin_curr_delta_cell(lambda s: s.financial_kpis.annualized_cost_per_shaved_kw_eur),
    )

    return pd.DataFrame(rows, columns=cols)


def build_multi_scenario_leaderboard_df(
    scenarios: Sequence[CombinedScenarioSnapshot],
) -> pd.DataFrame:
    """
    Ranks `1..N` scenario snapshots in a decision matrix (1-to-N ready).
    Sorts by 15-Year TCO (when financials are enabled across all scenarios in one currency)
    or by Remaining Overload -> Grid Peak -> On-Site Autarky in technical-only mode.
    """
    clean = [s for s in scenarios if s is not None]
    if not clean:
        return pd.DataFrame()

    all_fin = all(bool(getattr(s.system_config, "enable_financials", False)) for s in clean)
    any_fin = any(bool(getattr(s.system_config, "enable_financials", False)) for s in clean)
    same_curr = len({str(s.financial_config.currency_code or "EUR") for s in clean}) == 1

    if all_fin and same_curr:
        ranked = sorted(clean, key=lambda s: (float(s.financial_kpis.tco_15y_combined_eur), float(s.kpis.remaining_overload_hours), float(s.kpis.new_grid_peak_kw)))
    else:
        ranked = sorted(clean, key=lambda s: (float(s.kpis.remaining_overload_hours), float(s.kpis.new_grid_peak_kw), -(100.0 - float(s.utilization_diagnostics.grid_direct_pct))))

    rows: List[Dict[str, Any]] = []
    for idx, s in enumerate(ranked, start=1):
        hw_parts = []
        if s.system_config.enable_solar:
            hw_parts.append(f"PV {fmt_num(s.solar_derivation.installed_kwp, 0)} kWp")
        if s.system_config.enable_battery:
            hw_parts.append(f"BESS {fmt_num(s.system_config.battery_capacity_kwh, 0)} kWh")
        if s.system_config.enable_generator:
            hw_parts.append(f"Gen {fmt_num(s.system_config.generator_rated_kw, 0)} kW")
        hw_mix = " + ".join(hw_parts) if hw_parts else "Grid Only"
        autarky = round(max(0.0, 100.0 - float(s.utilization_diagnostics.grid_direct_pct)), 1)
        row: Dict[str, Any] = {
            "Rank": idx,
            "Scenario": s.name,
            "Hardware Mix": hw_mix,
            "Grid Peak (kW)": round(float(s.kpis.new_grid_peak_kw), 1),
            "Remaining Overload (hrs)": round(float(s.kpis.remaining_overload_hours), 1),
            "On-Site Autarky (%)": autarky,
        }
        if any_fin:
            has_f = bool(getattr(s.system_config, "enable_financials", False))
            c = str(s.financial_config.currency_code or "EUR")
            fk = s.financial_kpis
            row["Net CAPEX"] = format_currency_value(fk.total_capex_eur, c) if has_f else "Financials Off"
            row["Year-1 Net Savings"] = format_currency_value(fk.annual_savings_eur, c, signed=True) if has_f else "Financials Off"
            row["Payback Period"] = (f"{fmt_num(fk.payback_years, 1)} yrs" if fk.payback_years is not None else "N/A") if has_f else "Financials Off"
            row["15-Year TCO"] = format_currency_value(fk.tco_15y_combined_eur, c) if has_f else "Financials Off"
            row["15-Year NPV"] = format_currency_value(fk.npv_15y_eur, c, signed=True) if has_f else "Financials Off"
        rows.append(row)
    return pd.DataFrame(rows)
