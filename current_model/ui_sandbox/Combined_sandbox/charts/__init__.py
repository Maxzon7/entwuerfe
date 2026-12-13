"""
Modular Charts Subpackage for Combined System Sandbox (`ui_sandbox/Combined_sandbox/charts/`).
"""

from .bess_coverage_charts import create_battery_coverage_figure
from .cache_core import (
    FIGURE_CACHE_MAX_ENTRIES,
    build_financial_chart_fp,
    build_snapshot_chart_sig,
    deserialize_figure_cache_from_json_map,
    get_or_build_figure,
    make_figure_cache_key,
    serialize_figure_cache_to_json_map,
)
from .cache_prebuild import prebuild_scenario_figures
from .dispatch_main import (
    compute_focus_range_for_timestamps,
    create_combined_dispatch_soc_figure,
)
from .financial_annual import (
    create_financial_cost_comparison_figure,
    create_financial_waterfall_bridge_figure,
)
from .financial_isolated_grid import (
    create_dso_isolated_breakdown_figure,
    create_supplier_isolated_breakdown_figure,
    create_tax_isolated_breakdown_figure,
)
from .financial_isolated_hw import (
    create_battery_isolated_financial_figure,
    create_generator_isolated_financial_figure,
    create_solar_isolated_financial_figure,
)
from .financial_monthly import (
    create_financial_monthly_cashflow_figure,
    create_monthly_grid_bill_progression_figure,
)
from .financial_tco import create_financial_tco_trajectory_figure
from .load_repair_charts import (
    _resolve_window_slice,
    create_consumption_baseline_figure,
    create_load_repair_preview_figure,
)
from .mix_and_utilization import (
    create_component_utilization_bars_figure,
    create_supply_mix_pie_figure,
)
from .overlay_geometry import DEFAULT_POWERFLOW_COLORS, _mask_gap_for_webgl_fill
from .overlay_labels import (
    build_bess_phase_label_traces,
    build_grid_excess_label_traces,
    build_solar_direct_label_traces,
    build_solar_production_label_traces,
)
from .phase_focus_charts import (
    apply_phase_focus_highlight,
    create_phase_focus_preview_figure,
)
from .scenario_financial import (
    create_ab_15y_tco_comparison_figure,
    create_ab_annual_cost_stack_figure,
    create_ab_capex_vs_opex_shift_figure,
)
from .scenario_profile_charts import (
    create_ab_load_profile_overlay_figure,
    sync_side_by_side_yaxis,
)
from .scenario_technical import (
    create_ab_energy_flow_balance_figure,
    create_ab_monthly_peak_and_grid_import_figure,
    create_ab_supply_and_utilization_figure,
)
from .solar_production import create_solar_production_figure

__all__ = [
    "DEFAULT_POWERFLOW_COLORS",
    "FIGURE_CACHE_MAX_ENTRIES",
    "create_consumption_baseline_figure",
    "create_load_repair_preview_figure",
    "compute_focus_range_for_timestamps",
    "create_combined_dispatch_soc_figure",
    "create_solar_production_figure",
    "create_supply_mix_pie_figure",
    "create_component_utilization_bars_figure",
    "build_bess_phase_label_traces",
    "build_solar_direct_label_traces",
    "build_solar_production_label_traces",
    "build_grid_excess_label_traces",
    "apply_phase_focus_highlight",
    "create_phase_focus_preview_figure",
    "create_battery_coverage_figure",
    "create_financial_cost_comparison_figure",
    "create_financial_tco_trajectory_figure",
    "create_financial_waterfall_bridge_figure",
    "create_financial_monthly_cashflow_figure",
    "create_monthly_grid_bill_progression_figure",
    "create_dso_isolated_breakdown_figure",
    "create_supplier_isolated_breakdown_figure",
    "create_solar_isolated_financial_figure",
    "create_battery_isolated_financial_figure",
    "create_generator_isolated_financial_figure",
    "create_tax_isolated_breakdown_figure",
    "create_ab_15y_tco_comparison_figure",
    "create_ab_annual_cost_stack_figure",
    "create_ab_supply_and_utilization_figure",
    "create_ab_monthly_peak_and_grid_import_figure",
    "create_ab_energy_flow_balance_figure",
    "create_ab_capex_vs_opex_shift_figure",
    "create_ab_load_profile_overlay_figure",
    "sync_side_by_side_yaxis",
    "make_figure_cache_key",
    "get_or_build_figure",
    "build_financial_chart_fp",
    "build_snapshot_chart_sig",
    "serialize_figure_cache_to_json_map",
    "deserialize_figure_cache_from_json_map",
    "prebuild_scenario_figures",
]
