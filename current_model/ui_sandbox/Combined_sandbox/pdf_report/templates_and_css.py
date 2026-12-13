"""
Backward-compatibility shim for `pdf_report/templates_and_css.py`.
Canonical implementation lives in `ui_sandbox/Combined_sandbox/export/pdf/html_components.py`.
"""

from ..export.pdf.html_components import (
    DRACBV_GREEN,
    DRACBV_GREEN_DARK,
    DRACBV_GREEN_SOFT,
    _ASSETS_DIR,
    _load_asset_data_uri,
    build_print_stylesheet,
    esc,
    get_dracbv_brand_assets,
    render_data_table,
    render_kpi_grid,
    wrap_html_document,
)
