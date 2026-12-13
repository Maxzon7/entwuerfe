"""
Backward-compatibility shim for `pdf_report/report_builder.py`.
Canonical implementations live in `ui_sandbox/Combined_sandbox/export/pdf/`.
"""

from ..export.pdf.chart_snapshots import collect_report_chart_data_uris
from ..export.pdf.html_components import (
    esc,
    render_data_table,
    render_kpi_grid,
    wrap_html_document,
)
from ..export.pdf.report_builder import PdfReportOptions, build_combined_system_pdf_bytes
from ..export.pdf.sections_financial import (
    _build_financial_ledger_and_cashflow_section,
    _build_scenario_comparison_appendix,
)
from ..export.pdf.sections_summary import (
    _build_cover_and_config_section,
    _build_kpi_and_status_section,
    _build_visual_section,
)
