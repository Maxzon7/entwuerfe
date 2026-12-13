"""
Backward-compatibility shim for `engine/scenario_comparison_engine.py`.
Canonical implementations live in `ui_sandbox/Combined_sandbox/scenarios/`.
"""

from ..scenarios import (
    SCENARIO_COMPARISON_PALETTE,
    _BASELINE_TARIFF_FIELDS,
    _bill_mode_label_for_fin_cfg,
    _curr_sym,
    _describe_hardware_bess,
    _describe_hardware_gen,
    _describe_hardware_solar,
    _describe_rules,
    _resolve_solar_site_labels,
    build_ab_comparison_matrix_df,
    build_baseline_tariff_fingerprint,
    build_load_fingerprint_from_series,
    build_multi_scenario_leaderboard_df,
    build_physical_snapshot_fingerprint,
    build_restore_widget_sync_payload,
    capture_scenario_snapshot,
    format_currency_value,
    generate_quick_ab_preset_snapshots,
    normalize_scenario_list,
    recalculate_snapshot_on_active_load,
    sync_baseline_tariff_fields,
)
