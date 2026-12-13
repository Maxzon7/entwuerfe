"""
DRACBV Combined System Feasibility Study PDF Report Builder
(`ui_sandbox/Combined_sandbox/export/pdf/report_builder.py`).

Collects active simulation KPIs, light-mode chart snapshots, 4-Pillar financial ledgers,
15-year cashflows, and optional Scenario A vs. B comparison findings into a structured,
DRACBV-branded A4 PDF compiled via WeasyPrint.
"""

from dataclasses import dataclass
from typing import Dict, Optional

from ...domain.models import (
    CombinedFinancialConfig,
    CombinedScenarioSnapshot,
    CombinedSimulationResult,
)
from ...simulation.finance.evaluator import evaluate_combined_financials
from .chart_snapshots import collect_report_chart_data_uris
from .html_components import wrap_html_document
from .sections_financial import (
    _build_financial_ledger_and_cashflow_section,
    _build_scenario_comparison_appendix,
)
from .sections_summary import (
    _build_cover_and_config_section,
    _build_kpi_and_status_section,
    _build_visual_section,
)


@dataclass
class PdfReportOptions:
    """Configuration options controlling optional sections of the PDF Feasibility Study."""

    site_name: str = "Commercial Energy Facility"
    include_charts: bool = True
    include_15y_cashflow: bool = True
    include_scenario_comparison: bool = True


def build_combined_system_pdf_bytes(
    sim_res: CombinedSimulationResult,
    saved_scenarios: Optional[Dict[str, CombinedScenarioSnapshot]] = None,
    options: Optional[PdfReportOptions] = None,
) -> bytes:
    """
    Generates a DRACBV-branded A4 Feasibility Study PDF report in memory and returns raw PDF bytes.
    Respects Lazy Financials: evaluates financials only when `sim_res.system_config.enable_financials` is True.
    """
    try:
        import weasyprint
    except (ImportError, OSError) as exc:
        raise RuntimeError(
            "PDF export requires 'weasyprint' and its system rendering libraries (Pango/Cairo)."
        ) from exc

    opts = options or PdfReportOptions()
    cfg = sim_res.system_config
    if cfg.enable_financials and (sim_res.financial_kpis is None or sim_res.financial_config is None):
        evaluate_combined_financials(sim_res, CombinedFinancialConfig())

    chart_uris = (
        collect_report_chart_data_uris(
            sim_res=sim_res,
            saved_scenarios=saved_scenarios if opts.include_scenario_comparison else None,
        )
        if opts.include_charts
        else {}
    )

    body_sections = [
        _build_cover_and_config_section(sim_res, opts),
        _build_kpi_and_status_section(sim_res),
        _build_visual_section(chart_uris),
        _build_financial_ledger_and_cashflow_section(sim_res, include_15y_cashflow=opts.include_15y_cashflow),
    ]
    if opts.include_scenario_comparison:
        body_sections.append(_build_scenario_comparison_appendix(saved_scenarios, chart_uris))

    full_html = wrap_html_document(
        title=f"DRACBV Feasibility Study - {opts.site_name}",
        body_html="".join(body_sections),
    )
    return weasyprint.HTML(string=full_html).write_pdf()
