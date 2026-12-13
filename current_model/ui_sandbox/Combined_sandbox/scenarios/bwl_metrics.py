"""
BWL investment efficiency, dead-capital check, and incremental investment evaluation
(`ui_sandbox/Combined_sandbox/scenarios/bwl_metrics.py`).
"""

from typing import Any, Dict, Optional, Sequence

from ..domain.formatting import curr_prefix, fmt_num
from ..domain.models import CombinedScenarioSnapshot
from .snapshots import format_currency_value, normalize_scenario_list


def _curr_prefix(currency_code: str = "EUR") -> str:
    """Returns compact currency prefix (`€`, `$`, or `<ISO> `)."""
    return curr_prefix(currency_code)


def compute_snapshot_bwl_extensions(snap: CombinedScenarioSnapshot) -> Dict[str, Any]:
    """
    Computes BWL investment efficiency & dead-capital indicators for a single
    `CombinedScenarioSnapshot`:
      - `idle_bess_kwh` & `idle_bess_capex_eur`: unused usable battery reserve valued at implied EUR/kWh
      - `lcoe_spread_eur_kwh`: Blended Grid Rate minus On-Site System LCOE (+ = cheaper than grid)
      - `capital_productivity_per_1k`: Year-1 Net Savings generated per 1,000 invested Net CAPEX
      - `fixed_capex_share_15y_pct` / `variable_opex_share_15y_pct`: 15Y inflation-shield vs. tariff-exposed split
    """
    u = snap.utilization_diagnostics
    fk = snap.financial_kpis
    fin_cfg = snap.financial_config
    has_fin = bool(getattr(snap.system_config, "enable_financials", False) and fk is not None)

    idle_bess_kwh = float(u.bess_unused_usable_kwh) if snap.system_config.enable_battery else 0.0
    implied_bess_unit = float(getattr(fin_cfg, "battery_capex_eur_kwh", 0.0) or 0.0)
    if fk is not None and float(getattr(fk, "battery_implied_eur_kwh", 0.0) or 0.0) > 0.0:
        implied_bess_unit = float(fk.battery_implied_eur_kwh)
    idle_bess_capex_eur = (idle_bess_kwh * implied_bess_unit) if (has_fin and snap.system_config.enable_battery) else 0.0

    if not has_fin or fk is None:
        return {
            "has_financials": False,
            "idle_bess_kwh": idle_bess_kwh,
            "implied_bess_eur_kwh": implied_bess_unit,
            "idle_bess_capex_eur": 0.0,
            "lcoe_spread_eur_kwh": 0.0,
            "capital_productivity_per_1k": 0.0,
            "fixed_capex_share_15y_pct": 0.0,
            "variable_opex_share_15y_pct": 100.0,
        }

    net_capex = float(fk.total_capex_eur)
    rep_capex = float(fk.battery_augmentation_eur) if snap.system_config.enable_battery else 0.0
    tco_15y = float(fk.tco_15y_combined_eur)

    lcoe_spread = float(fk.effective_blended_grid_rate_eur_kwh) - float(fk.system_lcoe_eur_kwh)
    cap_prod = (float(fk.annual_savings_eur) / net_capex * 1000.0) if net_capex > 0.0 else 0.0
    fixed_share = min(100.0, max(0.0, ((net_capex + rep_capex) / max(1.0, tco_15y)) * 100.0)) if tco_15y > 0.0 else 0.0

    return {
        "has_financials": True,
        "idle_bess_kwh": idle_bess_kwh,
        "implied_bess_eur_kwh": implied_bess_unit,
        "idle_bess_capex_eur": idle_bess_capex_eur,
        "lcoe_spread_eur_kwh": lcoe_spread,
        "capital_productivity_per_1k": cap_prod,
        "fixed_capex_share_15y_pct": fixed_share,
        "variable_opex_share_15y_pct": max(0.0, 100.0 - fixed_share),
    }


def compute_incremental_bwl_evaluation(
    snap_a: Optional[CombinedScenarioSnapshot] = None,
    snap_b: Optional[CombinedScenarioSnapshot] = None,
    scenarios: Optional[Sequence[CombinedScenarioSnapshot]] = None,
) -> Optional[Dict[str, Any]]:
    """
    Evaluates the BWL Incremental Investment Decision (`Differenzinvestitionsrechnung`)
    comparing the lower-CAPEX baseline candidate against the higher-CAPEX upgrade candidate.
    Returns `None` if fewer than 2 same-currency financial snapshots are available.
    """
    items = normalize_scenario_list(snap_a, snap_b, scenarios=scenarios)
    fin_snaps = [
        s for s in items
        if getattr(s.system_config, "enable_financials", False) and s.financial_kpis is not None
    ]
    if len(fin_snaps) < 2:
        return None

    currencies = {str(s.financial_config.currency_code or "EUR") for s in fin_snaps}
    if len(currencies) != 1:
        return None
    curr = next(iter(currencies))

    low_cap_snap = min(fin_snaps, key=lambda s: float(s.financial_kpis.total_capex_eur))
    remaining = [s for s in fin_snaps if s is not low_cap_snap]
    high_cap_snap = max(remaining, key=lambda s: float(s.financial_kpis.total_capex_eur))

    low_fk = low_cap_snap.financial_kpis
    high_fk = high_cap_snap.financial_kpis
    delta_capex = float(high_fk.total_capex_eur) - float(low_fk.total_capex_eur)
    delta_opex_savings = float(low_fk.total_annual_opex_eur) - float(high_fk.total_annual_opex_eur)
    delta_tco_savings = float(low_fk.tco_15y_combined_eur) - float(high_fk.tco_15y_combined_eur)
    delta_npv = float(high_fk.npv_15y_eur) - float(low_fk.npv_15y_eur)

    if delta_capex > 0.5 and delta_opex_savings > 1.0:
        inc_payback: Optional[float] = delta_capex / delta_opex_savings
    elif delta_capex <= 0.5 and delta_opex_savings > 0.0:
        inc_payback = 0.0
    else:
        inc_payback = None

    accretive = bool(delta_tco_savings > 0.0)
    never_pays_back = bool(delta_capex > 0.5 and delta_opex_savings <= 1.0)
    winner_name = high_cap_snap.name if accretive else low_cap_snap.name

    if delta_capex > 0.5 and delta_opex_savings <= 0.0:
        verdict_title = f"{low_cap_snap.name} wins on both CAPEX and annual savings"
        verdict_text = (
            f"Both options are profitable on their own, but in a direct comparison {low_cap_snap.name} "
            f"requires {format_currency_value(delta_capex, curr)} less CAPEX AND saves "
            f"{format_currency_value(abs(delta_opex_savings), curr)}/yr more than {high_cap_snap.name} "
            f"— finishing {format_currency_value(abs(delta_tco_savings), curr)} ahead over 15 years."
        )
    elif accretive and inc_payback is not None and inc_payback <= 15.0:
        verdict_title = f"{high_cap_snap.name} pays back its extra CAPEX in {fmt_num(inc_payback, 1)} years"
        verdict_text = (
            f"Investing an extra {format_currency_value(delta_capex, curr)} CAPEX for {high_cap_snap.name} "
            f"instead of {low_cap_snap.name} lowers annual OPEX &amp; electricity costs by "
            f"{format_currency_value(delta_opex_savings, curr)}/yr, "
            f"delivering {format_currency_value(delta_tco_savings, curr, signed=True)} higher net profit over 15 years."
        )
    elif delta_capex <= 0.5 and delta_tco_savings > 0.0:
        verdict_title = f"{high_cap_snap.name} wins on both CAPEX and 15-year profit"
        verdict_text = (
            f"{high_cap_snap.name} saves an extra {format_currency_value(delta_tco_savings, curr)} over 15 years "
            f"without higher CAPEX."
        )
    else:
        verdict_title = f"{low_cap_snap.name} is the better deal over 15 years"
        pb_txt = f"{fmt_num(inc_payback, 1)} years" if inc_payback is not None else "more than 15 years"
        verdict_text = (
            f"The extra {format_currency_value(delta_capex, curr)} CAPEX for {high_cap_snap.name} "
            f"only saves {format_currency_value(delta_opex_savings, curr)}/yr more than {low_cap_snap.name} "
            f"(incremental payback period: {pb_txt}), leaving {low_cap_snap.name} ahead by "
            f"{format_currency_value(abs(delta_tco_savings), curr)} over 15 years."
        )

    return {
        "currency_code": curr,
        "low_cap_name": low_cap_snap.name,
        "high_cap_name": high_cap_snap.name,
        "winner_name": winner_name,
        "never_pays_back": never_pays_back,
        "low_capex_eur": float(low_fk.total_capex_eur),
        "high_capex_eur": float(high_fk.total_capex_eur),
        "delta_capex_eur": delta_capex,
        "low_opex_y1_eur": float(low_fk.total_annual_opex_eur),
        "high_opex_y1_eur": float(high_fk.total_annual_opex_eur),
        "delta_annual_opex_savings_eur": delta_opex_savings,
        "incremental_payback_years": inc_payback,
        "delta_tco_15y_savings_eur": delta_tco_savings,
        "delta_npv_15y_eur": delta_npv,
        "is_upgrade_value_accretive": accretive,
        "verdict_title": verdict_title,
        "verdict_text": verdict_text,
    }
