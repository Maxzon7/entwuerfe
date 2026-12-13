"""
Backward-compatibility shim for `engine/scenario_tables_and_profiles.py`.
Canonical implementations live in `ui_sandbox/Combined_sandbox/scenarios/`.
"""

from ..scenarios import (
    _curr_prefix,
    _short_hw_signature,
    build_segmented_comparison_tables,
    compute_incremental_bwl_evaluation,
    compute_snapshot_bwl_extensions,
    snapshot_to_sim_view,
)
