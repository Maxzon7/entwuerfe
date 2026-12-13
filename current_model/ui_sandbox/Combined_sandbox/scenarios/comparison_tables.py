"""
Segmented 5-domain scenario comparison table builders
(`ui_sandbox/Combined_sandbox/scenarios/comparison_tables.py`).
"""

from typing import Any, Dict, List, Optional, Sequence
import pandas as pd

from ..domain.formatting import fmt_curr, fmt_num
from ..domain.models import CombinedScenarioSnapshot
from .bwl_metrics import compute_snapshot_bwl_extensions
from .matrices import build_ab_comparison_matrix_df
from .snapshots import format_currency_value


def _short_hw_signature(snap: Optional[CombinedScenarioSnapshot]) -> str:
    """Compact system hardware signature for domain table footers."""
    if snap is None:
        return "—"
    c = snap.system_config
    parts: List[str] = []
    if c.enable_solar:
        parts.append(f"PV {fmt_num(snap.solar_derivation.installed_kwp, 0)}kWp")
    if c.enable_battery:
        parts.append(f"BESS {fmt_num(c.battery_capacity_kwh, 0)}kWh")
    if c.enable_generator:
        parts.append(f"Gen {fmt_num(c.generator_rated_kw, 0)}kW")
    return " + ".join(parts) if parts else "Grid Only"


def build_segmented_comparison_tables(
    snap_a: Optional[CombinedScenarioSnapshot] = None,
    snap_b: Optional[CombinedScenarioSnapshot] = None,
    scenarios: Optional[Sequence[CombinedScenarioSnapshot]] = None,
) -> Dict[str, Dict[str, Any]]:
    """
    Builds 5 focused domain comparison tables (`3` technical + `2` BWL/financial when Financials is active)
    reusing `build_ab_comparison_matrix_df` and adding BWL dead-capital, LCOE spread, capital productivity,
    and 15Y fixed-vs-variable risk rows.
    """
    if scenarios is not None and snap_a is None and snap_b is None:
        clean_list = [s for s in scenarios if s is not None]
        snap_a = clean_list[0] if len(clean_list) >= 1 else None
        snap_b = clean_list[1] if len(clean_list) >= 2 else None

    df_full = build_ab_comparison_matrix_df(snap_a, snap_b)
    if df_full.empty:
        return {}

    ref = snap_a if snap_a is not None else snap_b
    assert ref is not None
    cols = list(df_full.columns)
    row_by_metric = {str(r["Metric / KPI"]): dict(r) for r in df_full.to_dict(orient="records")}

    ext_a = compute_snapshot_bwl_extensions(snap_a) if snap_a is not None else None
    ext_b = compute_snapshot_bwl_extensions(snap_b) if snap_b is not None else None
    has_fin_a = bool(ext_a and ext_a["has_financials"])
    has_fin_b = bool(ext_b and ext_b["has_financials"])
    any_fin = has_fin_a or has_fin_b
    same_curr = bool(
        snap_a is not None
        and snap_b is not None
        and snap_a.financial_config.currency_code == snap_b.financial_config.currency_code
    )
    curr_a = str(snap_a.financial_config.currency_code or "EUR") if snap_a else "EUR"
    curr_b = str(snap_b.financial_config.currency_code or "EUR") if snap_b else "EUR"
    ref_curr = curr_a if has_fin_a else curr_b

    def _subset_df(metrics_order: List[str], extra_rows: Optional[List[Dict[str, str]]] = None) -> pd.DataFrame:
        selected = [row_by_metric[m] for m in metrics_order if m in row_by_metric]
        if extra_rows:
            selected.extend(extra_rows)
        return pd.DataFrame(selected, columns=cols)

    def _info_row(metric: str, cur_s: str, a_s: str, b_s: str, d_s: str) -> Dict[str, str]:
        return {
            "Category": "Value & Efficiency",
            "Metric / KPI": metric,
            "Current Situation": cur_s,
            "Scenario A": a_s,
            "Scenario B": b_s,
            "Delta (B vs. A)": d_s,
        }

    # 1. Hardware Sizing & Operating Rules
    sizing_df = _subset_df([
        "Scenario Name",
        "Contracted Grid Limit (kW)",
        "Solar PV Size",
        "Battery Storage (kWh / kW)",
        "Peaking Generator (kW & Fuel)",
        "Operating Rules (R1 / R2 / R3)",
    ])

    # 2. Grid Compliance, Peak Shaving & Energy Balance
    grid_df = _subset_df([
        "Peak Grid Demand (kW)",
        "Peak Demand Shaved (kW)",
        "Remaining Overload (hrs/yr)",
        "Remaining Overload Energy (kWh/yr)",
        "Overload Eliminated (%)",
        "On-Site Autarky Share (%)",
        "Annual Residual Grid Import (MWh/yr)",
        "Supply Share: Grid (%)",
        "Supply Share: Solar Direct (%)",
        "Supply Share: Battery Discharge (%)",
        "Supply Share: Generator (%)",
    ])

    # 3. Asset Utilization & Oversizing Diagnostics (Dead-Capital Check)
    idle_extra: List[Dict[str, str]] = []
    if any_fin:
        idle_a = (
            format_currency_value(ext_a["idle_bess_capex_eur"], curr_a) if has_fin_a else "Financials Off"
        ) if snap_a else "—"
        idle_b = (
            format_currency_value(ext_b["idle_bess_capex_eur"], curr_b) if has_fin_b else "Financials Off"
        ) if snap_b else "—"
        idle_d = (
            format_currency_value(ext_b["idle_bess_capex_eur"] - ext_a["idle_bess_capex_eur"], ref_curr, signed=True)
            if (has_fin_a and has_fin_b and same_curr)
            else "—"
        )
        idle_extra.append(_info_row("Unused Battery Value", format_currency_value(0.0, ref_curr), idle_a, idle_b, idle_d))

    util_df = _subset_df(
        [
            "Solar Generation / Used On-Site",
            "Solar Exported Surplus (MWh/yr)",
            "Battery Cycles / Capacity Used",
            "Battery Min SoC / Unused Reserve",
        ],
        extra_rows=idle_extra,
    )
    if "Generator Runtime & Fuel" in row_by_metric:
        util_df = pd.concat([util_df, pd.DataFrame([row_by_metric["Generator Runtime & Fuel"]], columns=cols)], ignore_index=True)

    def _compliance_badge(snap: Optional[CombinedScenarioSnapshot]) -> str:
        if snap is None:
            return "—"
        hrs = float(snap.kpis.remaining_overload_hours)
        return f"COMPLIANT ({fmt_num(0.0, 1)} hrs)" if hrs <= 0.05 else f"BREACH ({fmt_num(hrs, 1)} hrs)"

    def _unused_footer(snap: Optional[CombinedScenarioSnapshot], ext: Optional[Dict[str, Any]], curr_c: str) -> str:
        if snap is None or ext is None:
            return "—"
        if not snap.system_config.enable_battery:
            return "No BESS"
        if ext["has_financials"]:
            return f"{fmt_num(ext['idle_bess_kwh'], 0)} kWh ({format_currency_value(ext['idle_bess_capex_eur'], curr_c)})"
        return f"{fmt_num(ext['idle_bess_kwh'], 0)} kWh unused"

    delta_peak_str = row_by_metric.get("Peak Grid Demand (kW)", {}).get("Delta (B vs. A)", "—")
    delta_idle_str = idle_extra[0]["Delta (B vs. A)"] if idle_extra else row_by_metric.get("Battery Min SoC / Unused Reserve", {}).get("Delta (B vs. A)", "—")

    tables: Dict[str, Dict[str, Any]] = {
        "sizing_rules": {
            "title": ":material/tune: 1. System Size & Operating Rules",
            "header_title": "1. System Size &amp; Operating Rules",
            "accent_color": "#38BDF8",
            "df": sizing_df,
            "footer_cells": [
                "System Summary",
                "Grid Only",
                _short_hw_signature(snap_a),
                _short_hw_signature(snap_b),
                f"{fmt_num(snap_b.system_config.grid_limit_kw - snap_a.system_config.grid_limit_kw, 0, signed=True)} kW Limit" if (snap_a and snap_b) else "—",
            ],
        },
        "grid_balance": {
            "title": ":material/bolt: 2. Grid Limit & Electricity Supply",
            "header_title": "2. Grid Limit &amp; Electricity Supply",
            "accent_color": "#10B981",
            "df": grid_df,
            "footer_cells": [
                "Grid Limit Status",
                f"Overload ({fmt_num(ref.kpis.baseline_overload_hours, 1)} hrs)",
                _compliance_badge(snap_a),
                _compliance_badge(snap_b),
                f"Peak {delta_peak_str}" if delta_peak_str != "—" else "—",
            ],
        },
        "utilization_dead_cap": {
            "title": ":material/speed: 3. System Usage & Unused Capacity",
            "header_title": "3. System Usage &amp; Unused Capacity",
            "accent_color": "#F59E0B",
            "df": util_df,
            "footer_cells": [
                "Unused Battery / Idle Value",
                "N/A",
                _unused_footer(snap_a, ext_a, curr_a),
                _unused_footer(snap_b, ext_b, curr_b),
                delta_idle_str,
            ],
        },
    }

    if not any_fin:
        return tables

    # 4. CAPEX & Yearly Electricity Bill
    pnl_df = _subset_df([
        "Gross Hardware CAPEX",
        "Avoided Grid Upgrade Credit",
        "Net CAPEX",
        "Year-1 Pillar 1: Energy Supply",
        "Year-1 Pillar 2: DSO Network (excl. Penalties)",
        "Year-1 Pillar 2: Overload Penalties",
        "Year-1 Pillar 3 & 4: Metering & Taxes",
        "Year-1 Total Grid Bill (4-Pillar)",
        "Year-1 Hardware OPEX & Fuel",
        "Year-1 Solar Export Revenue",
        "Year-1 Total Annual OPEX",
        "Year-1 Net Annual Savings (vs. Current)",
    ])
    fin_ref = snap_a if has_fin_a else snap_b
    assert fin_ref is not None
    opex_a_str = format_currency_value(snap_a.financial_kpis.total_annual_opex_eur, curr_a) if has_fin_a else ("Financials Off" if snap_a else "—")
    opex_b_str = format_currency_value(snap_b.financial_kpis.total_annual_opex_eur, curr_b) if has_fin_b else ("Financials Off" if snap_b else "—")
    sav_delta_str = row_by_metric.get("Year-1 Net Annual Savings (vs. Current)", {}).get("Delta (B vs. A)", "—")

    tables["capex_y1_pnl"] = {
        "title": f":material/receipt_long: 4. CAPEX & Yearly Electricity Bill ({ref_curr})",
        "header_title": f"4. CAPEX &amp; Yearly Electricity Bill ({ref_curr})",
        "accent_color": "#6366F1",
        "df": pnl_df,
        "footer_cells": [
            "Annual OPEX & Net Electricity Cost",
            format_currency_value(fin_ref.financial_kpis.baseline_total_opex_eur, ref_curr),
            opex_a_str,
            opex_b_str,
            f"Y1 Savings {sav_delta_str}" if sav_delta_str != "—" else "—",
        ],
    }

    # 5. 15-Year Costs, Payback & Profit
    def _fmt_spread(snap: Optional[CombinedScenarioSnapshot], ext: Optional[Dict[str, Any]], curr_c: str) -> str:
        if snap is None:
            return "—"
        if not ext or not ext["has_financials"]:
            return "Financials Off"
        return f"{fmt_curr(ext['lcoe_spread_eur_kwh'], curr_c, decimals=3, signed=True)}/kWh"

    def _fmt_prod(snap: Optional[CombinedScenarioSnapshot], ext: Optional[Dict[str, Any]], curr_c: str) -> str:
        if snap is None:
            return "—"
        if not ext or not ext["has_financials"]:
            return "Financials Off"
        return f"{format_currency_value(ext['capital_productivity_per_1k'], curr_c)} / 1k"

    def _fmt_risk(snap: Optional[CombinedScenarioSnapshot], ext: Optional[Dict[str, Any]]) -> str:
        if snap is None:
            return "—"
        if not ext or not ext["has_financials"]:
            return "Financials Off"
        return f"{fmt_num(ext['fixed_capex_share_15y_pct'], 0)}% CAPEX / {fmt_num(ext['variable_opex_share_15y_pct'], 0)}% OPEX"

    bwl_extra_rows = [
        _info_row(
            "Savings per kWh vs. Grid",
            f"{fmt_num(0.0, 3)}/kWh",
            _fmt_spread(snap_a, ext_a, curr_a),
            _fmt_spread(snap_b, ext_b, curr_b),
            f"{fmt_num(ext_b['lcoe_spread_eur_kwh'] - ext_a['lcoe_spread_eur_kwh'], 3, signed=True)}/kWh" if (has_fin_a and has_fin_b and same_curr) else "—",
        ),
        _info_row(
            "Yearly Savings per 1,000 Invested",
            "—",
            _fmt_prod(snap_a, ext_a, curr_a),
            _fmt_prod(snap_b, ext_b, curr_b),
            format_currency_value(ext_b["capital_productivity_per_1k"] - ext_a["capital_productivity_per_1k"], ref_curr, signed=True)
            if (has_fin_a and has_fin_b and same_curr)
            else "—",
        ),
        _info_row(
            "15-Year Cost Split (CAPEX vs. OPEX & Grid)",
            "0% CAPEX / 100% OPEX",
            _fmt_risk(snap_a, ext_a),
            _fmt_risk(snap_b, ext_b),
            f"{fmt_num(ext_b['fixed_capex_share_15y_pct'] - ext_a['fixed_capex_share_15y_pct'], 0, signed=True)} pp CAPEX"
            if (has_fin_a and has_fin_b)
            else "—",
        ),
    ]

    bwl_df = _subset_df(
        [
            "Payback Period",
            "Discounted Payback Period",
            "15-Year Cumulative TCO",
            "15-Year TCO Net Savings (vs. Current)",
            "15-Year Net Present Value (NPV)",
            "15-Year Internal Rate of Return (IRR)",
            "15-Year Benefit-Cost Ratio (BCR)",
            "On-Site System LCOE (per kWh)",
        ],
        extra_rows=bwl_extra_rows,
    )
    if "Annualized Cost per Shaved Peak kW" in row_by_metric:
        bwl_df = pd.concat([bwl_df, pd.DataFrame([row_by_metric["Annualized Cost per Shaved Peak kW"]], columns=cols)], ignore_index=True)

    tco_a_str = format_currency_value(snap_a.financial_kpis.tco_15y_combined_eur, curr_a) if has_fin_a else ("Financials Off" if snap_a else "—")
    tco_b_str = format_currency_value(snap_b.financial_kpis.tco_15y_combined_eur, curr_b) if has_fin_b else ("Financials Off" if snap_b else "—")
    tco_d_str = row_by_metric.get("15-Year Cumulative TCO", {}).get("Delta (B vs. A)", "—")

    tables["bwl_15y_metrics"] = {
        "title": f":material/monitoring: 5. 15-Year Costs, Payback & Profit ({ref_curr})",
        "header_title": f"5. 15-Year Costs, Payback &amp; Profit ({ref_curr})",
        "accent_color": "#A855F7",
        "df": bwl_df,
        "footer_cells": [
            "15-Year Total Cost",
            format_currency_value(fin_ref.financial_kpis.tco_15y_baseline_eur, ref_curr),
            tco_a_str,
            tco_b_str,
            tco_d_str,
        ],
    }
    return tables
