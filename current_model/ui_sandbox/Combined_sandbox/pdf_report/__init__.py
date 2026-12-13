"""
Backward-compatibility shim for `ui_sandbox/Combined_sandbox/pdf_report/`.
Canonical implementation lives in `ui_sandbox/Combined_sandbox/export/pdf/`.
"""

from ..export.pdf import PdfReportOptions, build_combined_system_pdf_bytes

__all__ = [
    "PdfReportOptions",
    "build_combined_system_pdf_bytes",
]
