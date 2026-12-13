"""
Backward-compatibility shim for `views/level3_master_output.py`.
Canonical implementations live in `ui/layout/master_output.py` and `master_dispatch_chart.py`.
"""

from ..ui.layout.master_dispatch_chart import (
    _render_excel_export_fragment,
    _render_master_dispatch_chart_fragment,
)
from ..ui.layout.master_output import (
    _render_interaction_rules_expander,
    render_level3_permanent_master_output,
)
