"""
Backward-compatibility shim for `views/scenario_persistence_bar.py`.
Canonical implementations live in `ui/layout/persistence_header.py` and `persistence_restore.py`.
"""

from ..ui.layout.persistence_header import render_scenario_persistence_header
from ..ui.layout.persistence_restore import (
    _ensure_sim_res_for_bundle,
    apply_restored_scenario_bundle_to_session,
)
