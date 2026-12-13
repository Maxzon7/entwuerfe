"""
Scenario-bundle chart pre-builder for instant zero-recompute reload
(`ui_sandbox/Combined_sandbox/charts/cache_prebuild.py`).
"""

from typing import Any, Callable, Dict, Optional, Tuple
import plotly.graph_objects as go

from ..domain.models import CombinedScenarioSnapshot, CombinedSimulationResult
from ..simulation.analysis.utilization import compute_system_utilization_diagnostics
from ..simulation.solar.standalone import compute_standalone_solar_production_summary
from .bess_coverage_charts import create_battery_coverage_figure
from .cache_core import (
    build_financial_chart_fp,
    build_snapshot_chart_sig,
    make_figure_cache_key,
)
from .dispatch_main import create_combined_dispatch_soc_figure
from .financial_annual import (
    create_financial_cost_comparison_figure,
    create_financial_waterfall_bridge_figure,
)
from .financial_monthly import (
    create_financial_monthly_cashflow_figure,
    create_monthly_grid_bill_progression_figure,
)
from .financial_tco import create_financial_tco_trajectory_figure
from .mix_and_utilization import (
    create_component_utilization_bars_figure,
    create_supply_mix_pie_figure,
)
from .overlay_geometry import DEFAULT_POWERFLOW_COLORS
from .scenario_financial import create_ab_15y_tco_comparison_figure
from .solar_production import create_solar_production_figure


def prebuild_scenario_figures(
    sim_res: CombinedSimulationResult,
    dispatch_fp: Tuple,
    color_overrides: Optional[Dict[str, str]] = None,
    merge_pauses: bool = False,
    cov_res: Any = None,
    bess_cov_fp: Any = None,
    selected_cov: float = 90.0,
    active_csv_df: Any = None,
    active_csv_filename: Optional[str] = None,
    saved_scenarios: Optional[Dict[str, CombinedScenarioSnapshot]] = None,
    existing_cache: Optional[Dict[str, go.Figure]] = None,
    include_heavy_timeseries_figures: bool = False,
) -> Dict[str, go.Figure]:
    """
    Pre-builds ONLY the current scenario's active figures into an isolated export dict
    (never leaking stale historical session figures). By default, omits the 3 massive
    35,040-point timeseries JSON blobs (`include_heavy_timeseries_figures=False`) while
    caching all lightweight summary, financial, coverage, and comparison charts (~25 KB).
    """
    export_cache: Dict[str, go.Figure] = {}
    colors = dict(color_overrides or DEFAULT_POWERFLOW_COLORS)
    colors_fp = tuple(sorted(colors.items()))
    cfg = sim_res.system_config

    def _put(chart_id: str, fp_parts: Any, builder_fn: Callable[[], go.Figure]) -> None:
        key = make_figure_cache_key(chart_id, fp_parts)
        if isinstance(existing_cache, dict) and key in existing_cache:
            hit = existing_cache[key]
            if isinstance(hit, go.Figure):
                export_cache[key] = hit
                return
        export_cache[key] = builder_fn()

    if include_heavy_timeseries_figures:
        # 1. Level 3 Master Dispatch & Battery SoC
        _put(
            "master_dispatch_soc",
            (dispatch_fp, colors_fp, bool(merge_pauses), None),
            lambda: create_combined_dispatch_soc_figure(
                sim_res=sim_res,
                initial_range=None,
                color_overrides=colors,
                merge_phase_gap_steps=2 if merge_pauses else 0,
                merge_excess_gap_steps=2 if merge_pauses else 0,
                focus_event=None,
            ),
        )

        # 2. Sub-Tab 2 Standalone Solar Production (if Solar active)
        if bool(getattr(cfg, "enable_solar", False)):
            n_steps = len(sim_res.timestamps) if sim_res.timestamps is not None and len(sim_res.timestamps) > 0 else 35040
            prod_summary = compute_standalone_solar_production_summary(
                system_cfg=cfg,
                solar_derivation=sim_res.solar_derivation,
                n_steps=n_steps,
            )
            _put(
                "subtab2_solar_production",
                (dispatch_fp, colors_fp),
                lambda: create_solar_production_figure(
                    timestamps=sim_res.timestamps,
                    solar_production_kw=prod_summary["solar_production_kw"],
                    solar_potential_kw=prod_summary["solar_potential_kw"],
                    inverter_ac_kw=float(prod_summary["inverter_ac_kw"]),
                    color_overrides=colors,
                ),
            )

        # 6. Sub-Tab 1 Restored CSV Load Profile Figure (when CSV DataFrame is available)
        if active_csv_df is not None and hasattr(active_csv_df, "empty") and not active_csv_df.empty:
            fname = str(active_csv_filename or "Restored_Meter_Data.csv")
            total_col = "Total_Demand_kW"
            if total_col in active_csv_df.columns and "timestamp" in active_csv_df.columns:
                try:
                    from ui_sandbox.Currentsituation_sandbox.consumption.csv_inspector.charts import (
                        create_csv_inspector_figure,
                    )
                except ImportError:
                    from current_model.ui_sandbox.Currentsituation_sandbox.consumption.csv_inspector.charts import (
                        create_csv_inspector_figure,
                    )
                other_cols = [c for c in active_csv_df.columns if c not in ("timestamp", total_col)]
                plot_cols = other_cols if other_cols else [total_col]
                peak_kw = float(active_csv_df[total_col].max())
                csv_fp = (fname, len(active_csv_df), tuple(active_csv_df.columns), None)
                _put(
                    "subtab1_csv_restored",
                    csv_fp,
                    lambda: create_csv_inspector_figure(
                        df_clean=active_csv_df,
                        file_name=fname,
                        selected_power_cols=plot_cols,
                        total_col=total_col,
                        peak_kw=peak_kw,
                        grid_limit_kw=None,
                    ),
                )

    # 3. Sub-Tab 3 Smart Battery Coverage Tradeoff Curve (if exceedance exists)
    if cov_res is not None and getattr(cov_res, "has_exceedance", False) and bess_cov_fp is not None:
        cov_val = float(selected_cov)
        _put(
            "subtab3_bess_coverage",
            (bess_cov_fp, round(cov_val, 1)),
            lambda: create_battery_coverage_figure(cov_res, selected_coverage_pct=cov_val),
        )

    # 4. Sub-Tab 5 (and 6.3) Supply Mix Donut & Component Utilization Bars
    diag = compute_system_utilization_diagnostics(sim_res)
    _put(
        "supply_mix_pie",
        (dispatch_fp, 340),
        lambda: create_supply_mix_pie_figure(diag, height=340),
    )
    _put(
        "component_util_bars",
        (dispatch_fp, 340),
        lambda: create_component_utilization_bars_figure(diag, height=340),
    )

    # 5. Sub-Tab 6 Financial Overview & Monthly Bill Progression (if Financials active)
    if bool(getattr(cfg, "enable_financials", False)) and getattr(sim_res, "financial_kpis", None) is not None:
        fin_fp = build_financial_chart_fp(sim_res)
        _put("fin_tco_15y", fin_fp, lambda: create_financial_tco_trajectory_figure(sim_res))
        _put("fin_waterfall", fin_fp, lambda: create_financial_waterfall_bridge_figure(sim_res))
        _put("fin_cost_comp", fin_fp, lambda: create_financial_cost_comparison_figure(sim_res))
        _put("fin_monthly_cf", fin_fp, lambda: create_financial_monthly_cashflow_figure(sim_res))
        _put(
            "fin_grid_bill_prog",
            (fin_fp, "Combined System Bill"),
            lambda: create_monthly_grid_bill_progression_figure(sim_res, view_mode="Combined System Bill"),
        )

    # 7. Sub-Tab 7 Scenario Comparison Charts (if Slot A / B saved)
    if isinstance(saved_scenarios, dict) and (saved_scenarios.get("A") is not None or saved_scenarios.get("B") is not None):
        snap_a = saved_scenarios.get("A")
        snap_b = saved_scenarios.get("B")
        sig_a = build_snapshot_chart_sig(snap_a)
        sig_b = build_snapshot_chart_sig(snap_b)
        if any(
            bool(getattr(getattr(s, "system_config", None), "enable_financials", False) and getattr(s, "financial_kpis", None) is not None)
            for s in (snap_a, snap_b)
            if s is not None
        ):
            _put(
                "ab_tco_15y",
                (sig_a, sig_b, 390),
                lambda: create_ab_15y_tco_comparison_figure(snap_a, snap_b, height=390),
            )
        for slot_id, snap_obj, slot_sig in (("A", snap_a, sig_a), ("B", snap_b, sig_b)):
            if snap_obj is None:
                continue
            _put(
                f"ab_pie_{slot_id}",
                (slot_sig, 320),
                lambda s=snap_obj: create_supply_mix_pie_figure(s.utilization_diagnostics, height=320),
            )
            _put(
                f"ab_util_{slot_id}",
                (slot_sig, 310),
                lambda s=snap_obj: create_component_utilization_bars_figure(s.utilization_diagnostics, height=310),
            )

    return export_cache
