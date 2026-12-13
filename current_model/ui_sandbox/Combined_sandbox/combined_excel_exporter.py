"""
Backward-compatibility facade for `ui_sandbox/Combined_sandbox/combined_excel_exporter.py`.
Canonical implementation lives in `export/excel_exporter.py`.
"""

from .export.excel_exporter import (
    _append_df_to_ws,
    build_combined_verification_excel_bytes,
)

__all__ = ["build_combined_verification_excel_bytes"]
