"""
Backward-compatibility shim for `pdf_report/chart_snapshots.py`.
Canonical implementations live in `export/pdf/chart_snapshots.py` and `peak_week_chart.py`.
"""

from ..export.pdf.chart_snapshots import (
    _LIGHT_COLORS_TO_DARKEN,
    _darken_color_if_light,
    apply_print_light_theme,
    collect_report_chart_data_uris,
    render_plotly_png_data_uri,
)
from ..export.pdf.peak_week_chart import create_peak_week_dispatch_print_figure
