"""
Backward-compatibility facade for `ui_sandbox/Combined_sandbox/views/state_and_helpers.py`.
Canonical state logic lives in `ui_sandbox/Combined_sandbox/state/`.
"""

import copy
import importlib
import math
import os
import sys
import zlib
from typing import Tuple, List, Optional
import numpy as np
import pandas as pd
import streamlit as st

try:
    import folium
    from streamlit_folium import st_folium
    _HAS_FOLIUM = True
except ImportError:
    folium = None  # type: ignore
    st_folium = None  # type: ignore
    _HAS_FOLIUM = False

_VIEWS_DIR = os.path.abspath(os.path.dirname(__file__))
_CURRENT_DIR = os.path.abspath(os.path.join(_VIEWS_DIR, ".."))
_UI_SANDBOX_DIR = os.path.abspath(os.path.join(_CURRENT_DIR, ".."))
_PROJECT_ROOT = os.path.abspath(os.path.join(_UI_SANDBOX_DIR, ".."))
_WORKSPACE_DIR = os.path.abspath(os.path.join(_PROJECT_ROOT, ".."))

_norm_cur = os.path.normcase(_CURRENT_DIR)
_priority_paths = (_PROJECT_ROOT, _WORKSPACE_DIR, _UI_SANDBOX_DIR)
_priority_norms = {os.path.normcase(p) for p in _priority_paths}
_cleaned_sys_path = [
    p for p in sys.path
    if os.path.normcase(os.path.abspath(p or ".")) not in (_norm_cur, *_priority_norms)
]
sys.path[:] = list(_priority_paths) + _cleaned_sys_path

_loaded_ui = sys.modules.get("ui")
if _loaded_ui is not None:
    _ui_loc = os.path.normcase(os.path.abspath(
        getattr(_loaded_ui, "__file__", "")
        or next(iter(getattr(_loaded_ui, "__path__", [])), "")
        or ""
    ))
    if _ui_loc.startswith(_norm_cur):
        for _mod_name in [m for m in list(sys.modules.keys()) if m == "ui" or m.startswith("ui.")]:
            del sys.modules[_mod_name]

try:
    from ui.common.styles import apply_custom_styles
    from ui.common.cards import render_kpi_card
    from core.csv_parser import read_raw_content, parse_csv_content, detect_suggested_columns
    from core.metrics_engine import compute_load_profile_kpis
    from core.solar_engine import search_locations_open_meteo
    from ui.common.session_utils import detect_load_profile_gaps
except ImportError:
    from current_model.ui.common.styles import apply_custom_styles
    from current_model.ui.common.cards import render_kpi_card
    from current_model.core.csv_parser import read_raw_content, parse_csv_content, detect_suggested_columns
    from current_model.core.metrics_engine import compute_load_profile_kpis
    from current_model.core.solar_engine import search_locations_open_meteo
    from current_model.ui.common.session_utils import detect_load_profile_gaps

try:
    from ui_sandbox.Currentsituation_sandbox.engine.config_and_models import LoadSeries2025
    from ui_sandbox.Currentsituation_sandbox.engine.consumption_pipeline import (
        normalize_load_profile_2025,
        synthesize_benchmark_load_profile_2025,
        synthesize_edemsa_salentein_load_profile_2025,
    )
    from ui_sandbox.Currentsituation_sandbox.consumption.view import render_tab1_consumption
except ImportError:
    from current_model.ui_sandbox.Currentsituation_sandbox.engine.config_and_models import LoadSeries2025
    from current_model.ui_sandbox.Currentsituation_sandbox.engine.consumption_pipeline import (
        normalize_load_profile_2025,
        synthesize_benchmark_load_profile_2025,
        synthesize_edemsa_salentein_load_profile_2025,
    )
    from current_model.ui_sandbox.Currentsituation_sandbox.consumption.view import render_tab1_consumption

from .. import combined_sandbox_engine as _engine_mod
if getattr(_engine_mod, "ENGINE_VERSION", None) != "13.9":
    for _m in list(sys.modules.keys()):
        if "Combined_sandbox.engine" in _m or "Combined_sandbox.combined_sandbox_engine" in _m:
            del sys.modules[_m]
from ..combined_sandbox_engine import (
    USE_EU_NUMBER_FORMAT,
    PLOTLY_NUMBER_SEPARATORS,
    get_plotly_separators,
    curr_prefix,
    fmt_num,
    fmt_curr,
    ENGINE_VERSION,
    SOLAR_SITE_PRESETS,
    FUEL_SPECS,
    RULE1_OPTIONS,
    RULE2_OPTIONS,
    RULE3_OPTIONS,
    MIX_STRATEGY_OPTIONS,
    CombinedSystemConfig,
    InteractionRulesConfig,
    CombinedFinancialConfig,
    CombinedSimulationResult,
    DualBatterySizingResult,
    DualGeneratorSizingResult,
    CoordinatedMixRecommendation,
    SystemUtilizationDiagnostics,
    CombinedScenarioSnapshot,
    get_unit_solar_generation_profile,
    slice_unit_solar_to_timestamps,
    derive_solar_sizing_and_formula,
    compute_standalone_solar_production_summary,
    determine_smart_modular_units,
    compute_dual_battery_sizing,
    BatteryCoveragePoint,
    BatteryCoverageCurveResult,
    compute_battery_coverage_curve,
    evaluate_bess_recharge_power_check,
    refresh_bottleneck_table_configured_status,
    compute_dual_generator_sizing,
    compute_coordinated_mix_sizing,
    simulate_combined_system_dispatch,
    compute_system_utilization_diagnostics,
    extract_bess_phase_events,
    summarize_bess_window_energy,
    STANDALONE_SOLAR_15MIN_COLUMNS,
    build_standalone_solar_15min_df,
    extract_combined_solar_phase_events,
    extract_standalone_solar_phase_events,
    summarize_solar_window_energy,
    GridExcessPhaseEventsResult,
    extract_grid_excess_phase_events,
    summarize_grid_excess_window_energy,
    SORT_OPTIONS,
    UnifiedPhaseOverviewResult,
    build_phase_summary_table,
    build_unified_phase_overview,
    filter_and_sort_unified_phases,
    compute_event_chart_focus_window,
    evaluate_combined_financials,
    get_dso_preset_options,
    get_supplier_preset_options,
    get_metering_preset_options,
    apply_utility_tariff_presets,
    sync_financial_config_from_status_quo,
    scale_eur_hardware_defaults_to_currency,
    format_currency_value,
    build_baseline_tariff_fingerprint,
    capture_scenario_snapshot,
    recalculate_snapshot_on_active_load,
    generate_quick_ab_preset_snapshots,
    build_restore_widget_sync_payload,
    build_ab_comparison_matrix_df,
    SCENARIO_COMPARISON_PALETTE,
    normalize_scenario_list,
    build_multi_scenario_leaderboard_df,
    compute_snapshot_bwl_extensions,
    compute_incremental_bwl_evaluation,
    build_segmented_comparison_tables,
    snapshot_to_sim_view,
    SCENARIO_FILE_EXT,
    build_scenario_bundle_bytes,
    load_scenario_bundle_bytes,
    sanitize_scenario_filename,
    list_library_scenarios,
    save_bundle_to_library,
    load_bundle_from_library,
    delete_bundle_from_library,
    CUSTOM_TECH_KEY,
    SOLAR_TECHNOLOGY_SPECS,
    BATTERY_TECHNOLOGY_SPECS,
    get_solar_technology_options,
    get_solar_technology_spec,
    get_battery_technology_options,
    get_battery_technology_spec,
    build_solar_technology_comparison_df,
    build_battery_technology_comparison_df,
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
from ..combined_charts import (
    DEFAULT_POWERFLOW_COLORS,
    make_figure_cache_key,
    get_or_build_figure,
    build_financial_chart_fp,
    build_snapshot_chart_sig,
    create_consumption_baseline_figure,
    create_load_repair_preview_figure,
    create_combined_dispatch_soc_figure,
    create_phase_focus_preview_figure,
    create_battery_coverage_figure,
    create_solar_production_figure,
    create_financial_cost_comparison_figure,
    create_financial_tco_trajectory_figure,
    create_financial_waterfall_bridge_figure,
    create_financial_monthly_cashflow_figure,
    create_monthly_grid_bill_progression_figure,
    create_dso_isolated_breakdown_figure,
    create_supplier_isolated_breakdown_figure,
    create_tax_isolated_breakdown_figure,
    create_solar_isolated_financial_figure,
    create_battery_isolated_financial_figure,
    create_generator_isolated_financial_figure,
    create_supply_mix_pie_figure,
    create_component_utilization_bars_figure,
    create_ab_15y_tco_comparison_figure,
    create_ab_annual_cost_stack_figure,
    create_ab_supply_and_utilization_figure,
    create_ab_monthly_peak_and_grid_import_figure,
    create_ab_energy_flow_balance_figure,
    create_ab_capex_vs_opex_shift_figure,
    create_ab_load_profile_overlay_figure,
    sync_side_by_side_yaxis,
)
from ..combined_excel_exporter import (
    build_combined_verification_excel_bytes,
)
from ..pdf_report import (
    PdfReportOptions,
    build_combined_system_pdf_bytes,
)
from ..state import (
    _activate_module_callback,
    _apply_bess_quick_size,
    _apply_gen_quick_size,
    _apply_solar_quick_share,
    _create_empty_load_series_2025,
    _extract_active_simulation_arrays,
    _get_active_load_series,
    _get_raw_load_series,
    _init_session_defaults,
    _load_fingerprint,
    _physical_sys_tuple,
    _rules_tuple,
    _sync_shared_load_series,
    compute_synced_solar_pair,
    compute_synced_solar_triple,
    normalize_date_range_input,
)
