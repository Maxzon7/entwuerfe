"""
Backward-compatibility shim for `engine/scenario_bundle_serializers.py`.
Canonical implementations live in `ui_sandbox/Combined_sandbox/scenarios/`.
"""

from ..scenarios import (
    DEFAULT_SAVED_SCENARIOS_DIR,
    SCENARIO_BUNDLE_FORMAT,
    SCENARIO_BUNDLE_VERSION,
    SCENARIO_FILE_EXT,
    _cov_curve_from_dict,
    _cov_curve_to_dict,
    _dataclass_from_dict,
    _dataclass_to_dict,
    _df_from_payload,
    _df_to_payload,
    _dual_bess_from_dict,
    _dual_bess_to_dict,
    _json_safe,
    _snapshot_from_dict,
    _snapshot_to_dict,
    delete_bundle_from_library,
    list_library_scenarios,
    load_bundle_from_library,
    sanitize_scenario_filename,
    save_bundle_to_library,
)
