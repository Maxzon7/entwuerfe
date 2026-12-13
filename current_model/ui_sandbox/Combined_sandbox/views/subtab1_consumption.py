"""
Backward-compatibility shim for `views/subtab1_consumption.py`.
Canonical implementations live in `ui/tabs/consumption/`.
"""

from ..ui.tabs.consumption.data_quality import (
    _MONTH_LABELS_SHORT,
    _cached_diagnose_load_profile,
    _render_load_quality_and_repair_fragment,
)
from ..ui.tabs.consumption.view import (
    REFERENCE_SCENARIOS,
    render_subtab1_consumption,
)
