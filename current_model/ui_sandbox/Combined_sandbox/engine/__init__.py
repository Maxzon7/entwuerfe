"""
Modular Engine Subpackage for Combined System Sandbox (`ui_sandbox/Combined_sandbox/engine/`).
"""

from .formatting import (
    USE_EU_NUMBER_FORMAT,
    PLOTLY_NUMBER_SEPARATORS,
    get_plotly_separators,
    curr_prefix,
    fmt_num,
    fmt_curr,
)
from .models_and_presets import (
    ENGINE_VERSION,
    FULL_YEAR_MIN_DAYS,
    MONTH_NAMES_SHORT,
    SOLAR_SITE_PRESETS,
    FUEL_SPECS,
    resolve_generator_fuel_curve,
    RULE1_OPTIONS,
    RULE2_OPTIONS,
    RULE3_OPTIONS,
    QUICK_PRESET_OPTIONS,
    MIX_STRATEGY_OPTIONS,
    CombinedSystemConfig,
    InteractionRulesConfig,
    CombinedFinancialConfig,
    CombinedFinancialKPIs,
    SolarDerivationInfo,
    CombinedTechnicalKPIs,
    CombinedSimulationResult,
    QuickSizingResult,
    DualBatterySizingResult,
    DualGeneratorSizingResult,
    CoordinatedMixRecommendation,
    SystemUtilizationDiagnostics,
    CombinedScenarioSnapshot,
)
from .technology_registry import (
    CUSTOM_TECH_KEY,
    SolarTechnologySpec,
    BatteryTechnologySpec,
    SOLAR_TECHNOLOGY_SPECS,
    BATTERY_TECHNOLOGY_SPECS,
    get_solar_technology_options,
    get_solar_technology_spec,
    get_battery_technology_options,
    get_battery_technology_spec,
    build_solar_technology_comparison_df,
    build_battery_technology_comparison_df,
)
from .solar_and_sizing import (
    get_unit_solar_generation_profile,
    slice_unit_solar_to_timestamps,
    derive_solar_sizing_and_formula,
    determine_smart_modular_units,
    _longest_true_run_steps,
    compute_overload_reference,
    _cluster_deficit_kernel,
    _evaluate_bess_criteria_for_profile,
    build_bess_bottleneck_table_df,
    refresh_bottleneck_table_configured_status,
    compute_dual_battery_sizing,
    compute_dual_generator_sizing,
    derive_quick_sizing,
)
from .bess_coverage_tradeoff import (
    COVERAGE_TRADEOFF_SUMMARY_COLUMNS,
    BatteryCoveragePoint,
    BatteryCoverageCurveResult,
    compute_battery_coverage_curve,
    evaluate_bess_recharge_power_check,
)
from .dispatch_simulation import (
    _fast_combined_dispatch_kernel,
    _execute_coupled_dispatch_arrays,
    _calibrate_coupled_bess_capacity_kwh,
    simulate_combined_system_dispatch,
)
from .utilization_and_tables import (
    compute_coordinated_mix_sizing,
    compute_system_utilization_diagnostics,
    build_component_summary_table,
    build_monthly_balance_table,
    compute_standalone_solar_production_summary,
)
from .bess_phase_events import (
    BessPhaseEventsResult,
    extract_bess_phase_events,
    summarize_bess_window_energy,
)
from .solar_phase_events import (
    STANDALONE_SOLAR_15MIN_COLUMNS,
    SolarPhaseEventsResult,
    build_standalone_solar_15min_df,
    extract_combined_solar_phase_events,
    extract_standalone_solar_phase_events,
    summarize_solar_window_energy,
)
from .grid_excess_phase_events import (
    GridExcessPhaseEventsResult,
    extract_grid_excess_phase_events,
    summarize_grid_excess_window_energy,
    compute_preliminary_single_phase_sizing,
)
from .phase_overview_engine import (
    PHASE_SUMMARY_COLUMNS,
    UNIFIED_PHASE_COLUMNS,
    SORT_OPTIONS,
    UnifiedPhaseOverviewResult,
    build_phase_summary_table,
    build_unified_phase_overview,
    filter_and_sort_unified_phases,
    compute_event_chart_focus_window,
)
from .financial_engine import (
    _calculate_irr,
    evaluate_combined_financials,
)
from .tariff_presets import (
    UTILITY_DSO_PRESETS,
    UTILITY_SUPPLIER_PRESETS,
    UTILITY_METERING_PRESETS,
    get_dso_preset_options,
    get_supplier_preset_options,
    get_metering_preset_options,
    apply_utility_tariff_presets,
    sync_financial_config_from_status_quo,
    scale_eur_hardware_defaults_to_currency,
)
from .scenario_comparison_engine import (
    SCENARIO_COMPARISON_PALETTE,
    normalize_scenario_list,
    format_currency_value,
    build_load_fingerprint_from_series,
    build_baseline_tariff_fingerprint,
    build_physical_snapshot_fingerprint,
    sync_baseline_tariff_fields,
    capture_scenario_snapshot,
    recalculate_snapshot_on_active_load,
    generate_quick_ab_preset_snapshots,
    build_restore_widget_sync_payload,
    build_ab_comparison_matrix_df,
    build_multi_scenario_leaderboard_df,
)
from .scenario_tables_and_profiles import (
    compute_snapshot_bwl_extensions,
    compute_incremental_bwl_evaluation,
    build_segmented_comparison_tables,
    snapshot_to_sim_view,
)
from .scenario_bundle_io import (
    SCENARIO_BUNDLE_FORMAT,
    SCENARIO_BUNDLE_VERSION,
    SCENARIO_FILE_EXT,
    DEFAULT_SAVED_SCENARIOS_DIR,
    build_bundle_rules_tuple,
    build_bundle_physical_sys_tuple,
    build_bundle_bess_sizing_fp,
    build_bundle_bess_cov_fp,
    build_bundle_gen_sizing_fp,
    inject_unit_solar_cache_entry,
    build_scenario_bundle_bytes,
    load_scenario_bundle_bytes,
    sanitize_scenario_filename,
    list_library_scenarios,
    save_bundle_to_library,
    load_bundle_from_library,
    delete_bundle_from_library,
)
from .load_repair_and_extension import (
    PROV_MEASURED,
    PROV_GAP_UNFILLED,
    PROV_LINEAR_IMPUTED,
    PROV_STITCHED,
    PROV_EXTRAPOLATED_TILED,
    PROV_EXTRAPOLATED_BILL_CALIBRATED,
    GAP_METHOD_OPTIONS,
    EXTENSION_METHOD_OPTIONS,
    GapInterval,
    LoadQualityDiagnosis,
    LoadRepairConfig,
    LoadRepairResult,
    diagnose_load_profile,
    apply_load_repair_and_extension,
    compute_tiled_monthly_kwh_defaults,
    format_load_quality_summary_text,
)
