"""
Backward-compatibility shim for `engine/scenario_bundle_io.py`.
Canonical implementations live in `ui_sandbox/Combined_sandbox/scenarios/`.
"""

from ..scenarios import (
    DEFAULT_SAVED_SCENARIOS_DIR,
    SCENARIO_BUNDLE_FORMAT,
    SCENARIO_BUNDLE_VERSION,
    SCENARIO_FILE_EXT,
    _SIM_DATAFRAMES,
    _SIM_F32_ARRAYS,
    build_bundle_bess_cov_fp,
    build_bundle_bess_sizing_fp,
    build_bundle_gen_sizing_fp,
    build_bundle_physical_sys_tuple,
    build_bundle_rules_tuple,
    build_scenario_bundle_bytes,
    delete_bundle_from_library,
    inject_unit_solar_cache_entry,
    list_library_scenarios,
    load_bundle_from_library,
    load_scenario_bundle_bytes,
    sanitize_scenario_filename,
    save_bundle_to_library,
)
