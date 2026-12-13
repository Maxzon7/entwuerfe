"""
Scenarios & persistence package (`ui_sandbox/Combined_sandbox/scenarios/`):
fingerprints, snapshots, restore payloads, comparison matrices, BWL metrics,
sim_view adapter, `.dracscen` serialization, and local library persistence.
"""

from .bundle_reader import load_scenario_bundle_bytes
from .bundle_writer import _SIM_DATAFRAMES, _SIM_F32_ARRAYS, build_scenario_bundle_bytes
from .bwl_metrics import (
    _curr_prefix,
    compute_incremental_bwl_evaluation,
    compute_snapshot_bwl_extensions,
)
from .comparison_tables import _short_hw_signature, build_segmented_comparison_tables
from .fingerprints import (
    _BASELINE_TARIFF_FIELDS,
    build_baseline_tariff_fingerprint,
    build_bundle_bess_cov_fp,
    build_bundle_bess_sizing_fp,
    build_bundle_gen_sizing_fp,
    build_bundle_physical_sys_tuple,
    build_bundle_rules_tuple,
    build_load_fingerprint_from_series,
    build_physical_snapshot_fingerprint,
    inject_unit_solar_cache_entry,
    sync_baseline_tariff_fields,
)
from .library_io import (
    DEFAULT_SAVED_SCENARIOS_DIR,
    SCENARIO_BUNDLE_FORMAT,
    SCENARIO_BUNDLE_VERSION,
    SCENARIO_FILE_EXT,
    delete_bundle_from_library,
    list_library_scenarios,
    load_bundle_from_library,
    sanitize_scenario_filename,
    save_bundle_to_library,
)
from .matrices import (
    _describe_hardware_bess,
    _describe_hardware_gen,
    _describe_hardware_solar,
    _describe_rules,
    build_ab_comparison_matrix_df,
    build_multi_scenario_leaderboard_df,
)
from .restore_sync import (
    _bill_mode_label_for_fin_cfg,
    _resolve_solar_site_labels,
    build_restore_widget_sync_payload,
)
from .serializers import (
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
)
from .sim_view import snapshot_to_sim_view
from .schema_adapter import (
    flatten_financial_config_dict,
    flatten_system_config_dict,
    nest_financial_config_dict,
    nest_system_config_dict,
)
from .snapshots import (
    SCENARIO_COMPARISON_PALETTE,
    _curr_sym,
    capture_scenario_snapshot,
    format_currency_value,
    generate_quick_ab_preset_snapshots,
    normalize_scenario_list,
    recalculate_snapshot_on_active_load,
)

__all__ = [
    "SCENARIO_COMPARISON_PALETTE",
    "SCENARIO_BUNDLE_FORMAT",
    "SCENARIO_BUNDLE_VERSION",
    "SCENARIO_FILE_EXT",
    "DEFAULT_SAVED_SCENARIOS_DIR",
    "normalize_scenario_list",
    "format_currency_value",
    "build_load_fingerprint_from_series",
    "build_baseline_tariff_fingerprint",
    "build_physical_snapshot_fingerprint",
    "sync_baseline_tariff_fields",
    "capture_scenario_snapshot",
    "recalculate_snapshot_on_active_load",
    "generate_quick_ab_preset_snapshots",
    "build_restore_widget_sync_payload",
    "build_ab_comparison_matrix_df",
    "build_multi_scenario_leaderboard_df",
    "compute_snapshot_bwl_extensions",
    "compute_incremental_bwl_evaluation",
    "build_segmented_comparison_tables",
    "snapshot_to_sim_view",
    "build_bundle_rules_tuple",
    "build_bundle_physical_sys_tuple",
    "build_bundle_bess_sizing_fp",
    "build_bundle_bess_cov_fp",
    "build_bundle_gen_sizing_fp",
    "inject_unit_solar_cache_entry",
    "sanitize_scenario_filename",
    "list_library_scenarios",
    "save_bundle_to_library",
    "load_bundle_from_library",
    "delete_bundle_from_library",
    "build_scenario_bundle_bytes",
    "load_scenario_bundle_bytes",
    "nest_system_config_dict",
    "flatten_system_config_dict",
    "nest_financial_config_dict",
    "flatten_financial_config_dict",
]
