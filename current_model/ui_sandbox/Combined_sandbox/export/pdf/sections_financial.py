"""
Financial ledger, 15-year cashflow schedule, and Scenario A/B appendix HTML section
builders for PDF export (`ui_sandbox/Combined_sandbox/export/pdf/sections_financial.py`).
"""

from typing import Dict, Optional

from ...domain.models import CombinedScenarioSnapshot, CombinedSimulationResult
from ...scenarios.bwl_metrics import compute_incremental_bwl_evaluation
from ...scenarios.comparison_tables import build_segmented_comparison_tables
from ...scenarios.snapshots import format_currency_value
from .html_components import esc, render_data_table


def _build_financial_ledger_and_cashflow_section(
    sim_res: CombinedSimulationResult,
    include_15y_cashflow: bool,
) -> str:
    """Builds the 4-Pillar & Hardware Cost Breakdown and 15-Year Cashflow tables."""
    fk = sim_res.financial_kpis
    if not sim_res.system_config.enable_financials or fk is None:
        return ""

    curr = str(getattr(fk, "currency_code", "EUR") or "EUR")
    cost_rows = [
        [
            "Pillar 1: Energy Supply (Retailer)",
            format_currency_value(0.0, curr),
            format_currency_value(fk.baseline_pillar1_supply_eur, curr),
            format_currency_value(fk.combined_pillar1_supply_eur, curr),
            format_currency_value(fk.baseline_pillar1_supply_eur - fk.combined_pillar1_supply_eur, curr, signed=True),
        ],
        [
            "Pillar 2: Grid Network (DSO & Peaks)",
            format_currency_value(-fk.avoided_grid_upgrade_capex_eur, curr, signed=True) if fk.avoided_grid_upgrade_capex_eur > 0 else format_currency_value(0.0, curr),
            format_currency_value(fk.baseline_pillar2_dso_eur, curr),
            format_currency_value(fk.combined_pillar2_dso_eur, curr),
            format_currency_value(fk.baseline_pillar2_dso_eur - fk.combined_pillar2_dso_eur, curr, signed=True),
        ],
        [
            "Pillars 3 & 4: Metering & Taxes",
            format_currency_value(0.0, curr),
            format_currency_value(fk.baseline_pillar3_metering_eur + fk.baseline_pillar4_taxes_eur, curr),
            format_currency_value(fk.combined_pillar3_metering_eur + fk.combined_pillar4_taxes_eur, curr),
            format_currency_value((fk.baseline_pillar3_metering_eur + fk.baseline_pillar4_taxes_eur) - (fk.combined_pillar3_metering_eur + fk.combined_pillar4_taxes_eur), curr, signed=True),
        ],
        [
            "Solar PV System (CAPEX & OPEX)",
            format_currency_value(fk.solar_capex_eur, curr),
            format_currency_value(0.0, curr),
            format_currency_value(fk.solar_om_eur, curr),
            format_currency_value(-fk.solar_om_eur, curr, signed=True),
        ],
        [
            "Battery Storage BESS (CAPEX & OPEX)",
            format_currency_value(fk.battery_capex_eur, curr),
            format_currency_value(0.0, curr),
            format_currency_value(fk.battery_om_eur, curr),
            format_currency_value(-fk.battery_om_eur, curr, signed=True),
        ],
        [
            "Peaking Generator (Fuel & Service OPEX)",
            format_currency_value(fk.generator_capex_eur, curr),
            format_currency_value(0.0, curr),
            format_currency_value(fk.generator_total_opex_eur, curr),
            format_currency_value(-fk.generator_total_opex_eur, curr, signed=True),
        ],
        [
            "Solar Export Feed-in Revenue",
            format_currency_value(0.0, curr),
            format_currency_value(0.0, curr),
            format_currency_value(-fk.solar_export_revenue_eur, curr, signed=True),
            format_currency_value(fk.solar_export_revenue_eur, curr, signed=True),
        ],
        [
            "TOTAL COMBINED SYSTEM (NET)",
            format_currency_value(fk.total_capex_eur, curr),
            format_currency_value(fk.baseline_total_opex_eur, curr),
            format_currency_value(fk.total_annual_opex_eur, curr),
            format_currency_value(fk.annual_savings_eur, curr, signed=True),
        ],
    ]

    html_parts = [
        '<div class="section page-break">',
        f'<h2 class="section-heading">4. Annual Cost Structure &amp; Component Economics ({esc(curr)})</h2>',
        render_data_table(
            ["Cost Component", "CAPEX", "Current Situation (/yr)", "With System (/yr)", "Annual Impact (/yr)"],
            cost_rows,
            numeric_cols=(1, 2, 3, 4),
            summary_last_row=True,
        ),
    ]

    if include_15y_cashflow and sim_res.cashflow_15y_df is not None and not sim_res.cashflow_15y_df.empty:
        cf_df = sim_res.cashflow_15y_df
        cf_rows = []
        for rec in cf_df.to_dict(orient="records"):
            cf_rows.append([
                int(rec["Year"]),
                format_currency_value(float(rec["Current situation Bill (€)"]), curr),
                format_currency_value(float(rec["Combined System OPEX (€)"]), curr),
                format_currency_value(float(rec.get("Investment & Augmentation (€)", 0.0)), curr),
                format_currency_value(float(rec["Net Cashflow (€)"]), curr, signed=True),
                format_currency_value(float(rec["Cumulative Cashflow (€)"]), curr, signed=True),
            ])
        html_parts.append(
            f'<h2 class="section-heading">5. 15-Year Lifecycle Cashflow Schedule ({esc(curr)})</h2>'
            + render_data_table(
                ["Year", "Current Bill", "System OPEX", "CAPEX / Repower", "Net Cashflow", "Cumulative CF"],
                cf_rows,
                numeric_cols=(0, 1, 2, 3, 4, 5),
                summary_last_row=False,
            )
        )

    html_parts.append("</div>")
    return "".join(html_parts)


def _build_scenario_comparison_appendix(
    saved_scenarios: Optional[Dict[str, CombinedScenarioSnapshot]],
    chart_uris: Dict[str, str],
) -> str:
    """Builds an optional Scenario A vs. B comparison section when snapshots exist."""
    if not isinstance(saved_scenarios, dict):
        return ""
    snap_a = saved_scenarios.get("A")
    snap_b = saved_scenarios.get("B")
    if snap_a is None and snap_b is None:
        return ""

    tables = build_segmented_comparison_tables(snap_a, snap_b)
    if not tables:
        return ""

    parts = [
        '<div class="section page-break">',
        '<h2 class="section-heading">Appendix: Saved Scenario A vs. Scenario B Comparison</h2>',
    ]

    inc = compute_incremental_bwl_evaluation(snap_a, snap_b)
    if inc is not None:
        parts.append(
            '<div class="status-banner info">'
            f'<strong>Head-to-Head Verdict ({esc(inc["high_cap_name"])} vs. {esc(inc["low_cap_name"])}):</strong> '
            f'{esc(inc["verdict_title"])} — {esc(inc["verdict_text"])}'
            "</div>"
        )

    if "ab_tco_comparison" in chart_uris:
        parts.append(
            '<div class="chart-card">'
            '<div class="chart-title">15-Year Cumulative Net Cost Trajectory (Scenario A vs. Scenario B)</div>'
            f'<img src="{chart_uris["ab_tco_comparison"]}" alt="Scenario A vs B TCO">'
            "</div>"
        )

    for t_key in ("sizing_rules", "grid_balance", "capex_y1_pnl", "bwl_15y_metrics"):
        spec = tables.get(t_key)
        if spec is None:
            continue
        df = spec["df"]
        rows = [
            [
                rec["Metric / KPI"],
                rec["Current Situation"],
                rec["Scenario A"],
                rec["Scenario B"],
                rec["Delta (B vs. A)"],
            ]
            for rec in df.to_dict(orient="records")
        ]
        clean_hdr = str(spec["header_title"]).replace("&amp;", "&")
        parts.append(f'<p class="chart-title">{esc(clean_hdr)}</p>')
        parts.append(
            render_data_table(
                ["Metric / KPI", "Current Situation", "Scenario A", "Scenario B", "Delta (B vs. A)"],
                rows,
                numeric_cols=(1, 2, 3, 4),
            )
        )

    parts.append("</div>")
    return "".join(parts)
