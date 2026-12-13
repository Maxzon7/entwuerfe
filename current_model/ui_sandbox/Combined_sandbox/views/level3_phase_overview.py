"""
Backward-compatibility shim for `views/level3_phase_overview.py`.
Canonical implementations live in `ui/layout/phase_overview.py` and `phase_overview_helpers.py`.
"""

from ..ui.layout.phase_overview import render_unified_phase_overview_fragment
from ..ui.layout.phase_overview_helpers import (
    TAB_KEYS,
    _filter_component_df_by_window,
    _render_selectable_phase_table,
    _row_to_focus_payload,
    resolve_active_tab_selection,
)
