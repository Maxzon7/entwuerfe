"""
Self-Contained Scenario Bundle & Library Persistence Engine
(`ui_sandbox/Combined_sandbox/engine/scenario_bundle_io.py`).

Pure-Python (zero Streamlit imports) ZIP-compressed `.dracscen` archive builder and loader.
Bundles all configurations, 35,040-step load/solar/dispatch NumPy arrays, pre-computed
sizing & financial caches, Scenario A/B snapshots, and pre-built Plotly figure JSONs so
uploaded or library-loaded scenarios start immediately with zero recomputation.
"""

from __future__ import annotations

from dataclasses import fields, is_dataclass
from datetime import datetime
import io
import json
import os
import re
from typing import Any, Dict, List, Optional, Tuple
import zipfile
import numpy as np
import pandas as pd

try:
    from current_model.models.load_component import SimpleConsumer, consumers_from_drac, consumers_to_drac
    from current_model.ui_sandbox.Currentsituation_sandbox.engine.config_and_models import LoadSeries2025
    from current_model.ui_sandbox.Currentsituation_sandbox.engine.consumption_pipeline import (
        classify_liander_tou_window,
        create_reference_2025_timestamps,
    )
except ImportError:
    from models.load_component import SimpleConsumer, consumers_from_drac, consumers_to_drac
    from ui_sandbox.Currentsituation_sandbox.engine.config_and_models import LoadSeries2025
    from ui_sandbox.Currentsituation_sandbox.engine.consumption_pipeline import (
        classify_liander_tou_window,
        create_reference_2025_timestamps,
    )

from .bess_coverage_tradeoff import (
    COVERAGE_CURVE_SCHEMA,
    BatteryCoverageCurveResult,
    compute_battery_coverage_curve,
)
from .financial_engine import evaluate_combined_financials
from .models_and_presets import (
    ENGINE_VERSION,
    CombinedFinancialConfig,
    CombinedFinancialKPIs,
    CombinedScenarioSnapshot,
    CombinedSimulationResult,
    CombinedSystemConfig,
    CombinedTechnicalKPIs,
    DualBatterySizingResult,
    DualGeneratorSizingResult,
    InteractionRulesConfig,
    SolarDerivationInfo,
    SystemUtilizationDiagnostics,
)
from .scenario_bundle_serializers import (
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
    _snapshot_from_dict,
    _snapshot_to_dict,
    delete_bundle_from_library,
    list_library_scenarios,
    load_bundle_from_library,
    sanitize_scenario_filename,
    save_bundle_to_library,
)
from . import solar_and_sizing as _solar_sizing_mod
from .scenario_comparison_engine import (
    build_load_fingerprint_from_series,
    build_restore_widget_sync_payload,
)
from .solar_and_sizing import (
    compute_dual_battery_sizing,
    compute_dual_generator_sizing,
    get_unit_solar_generation_profile,
    slice_unit_solar_to_timestamps,
)


# ======================================================================================
# 1. Deterministic Fingerprint Helpers (1:1 parity with Combined Sandbox Views)
# ======================================================================================

def build_bundle_rules_tuple(rules_cfg: InteractionRulesConfig) -> Tuple:
    """Returns the canonical immutable tuple for `InteractionRulesConfig`."""
    return (
        rules_cfg.rule1_peak_priority,
        rules_cfg.rule2_battery_strategy,
        round(float(rules_cfg.peak_reserve_soc_pct), 2),
        rules_cfg.rule3_charging_sources,
    )


def build_bundle_physical_sys_tuple(sys_cfg: CombinedSystemConfig) -> Tuple:
    """Returns the canonical immutable tuple of all physical system parameters."""
    return (
        ENGINE_VERSION,
        bool(sys_cfg.enable_grid),
        round(float(sys_cfg.grid_limit_kw), 2),
        bool(sys_cfg.enable_solar),
        round(float(sys_cfg.latitude), 4),
        round(float(sys_cfg.longitude), 4),
        round(float(sys_cfg.tilt_deg), 2),
        round(float(sys_cfg.azimuth_deg), 2),
        sys_cfg.solar_sizing_method,
        round(float(sys_cfg.solar_kwp), 2),
        int(getattr(sys_cfg, "solar_panel_count", 333)),
        round(float(sys_cfg.panel_wp), 1),
        str(getattr(sys_cfg, "solar_technology", "TOPCon")),
        round(float(getattr(sys_cfg, "solar_temp_coeff_pct_c", -0.29)), 3),
        round(float(getattr(sys_cfg, "solar_annual_deg_pct", 0.40)), 3),
        round(float(sys_cfg.dc_ac_ratio), 3),
        round(float(sys_cfg.target_consumption_share_pct), 2),
        round(float(sys_cfg.inverter_ac_limit_kw), 2),
        bool(getattr(sys_cfg, "disable_solar_inverter_limit", False)),
        round(float(sys_cfg.inverter_efficiency_pct), 2),
        str(getattr(sys_cfg, "solar_weather_mode", "single_year")),
        int(getattr(sys_cfg, "solar_weather_year", 2025)),
        bool(sys_cfg.enable_battery),
        str(getattr(sys_cfg, "battery_technology", "LFP (Lithium Iron Phosphate)")),
        round(float(sys_cfg.battery_capacity_kwh), 2),
        round(float(sys_cfg.battery_power_kw), 2),
        round(float(sys_cfg.min_soc_pct), 2),
        round(float(sys_cfg.max_soc_pct), 2),
        round(float(sys_cfg.round_trip_efficiency_pct), 2),
        round(float(getattr(sys_cfg, "battery_annual_deg_pct", 1.5)), 3),
        bool(sys_cfg.enable_generator),
        round(float(sys_cfg.generator_rated_kw), 2),
        round(float(sys_cfg.generator_min_load_pct), 2),
        str(sys_cfg.fuel_type),
        round(float(sys_cfg.gen_min_runtime_minutes), 1),
    )


def build_bundle_bess_sizing_fp(
    load_series: LoadSeries2025,
    sys_cfg: CombinedSystemConfig,
    rules_cfg: InteractionRulesConfig,
) -> Tuple:
    """Matches `subtab3_battery.py` `bess_sizing_fp` 1:1."""
    return (
        ENGINE_VERSION,
        build_load_fingerprint_from_series(load_series),
        bool(sys_cfg.enable_grid),
        round(float(sys_cfg.grid_limit_kw), 2),
        bool(sys_cfg.enable_solar),
        round(float(sys_cfg.latitude), 4),
        round(float(sys_cfg.longitude), 4),
        sys_cfg.solar_sizing_method,
        round(float(sys_cfg.solar_kwp), 2),
        int(getattr(sys_cfg, "solar_panel_count", 333)),
        round(float(sys_cfg.panel_wp), 1),
        str(getattr(sys_cfg, "solar_technology", "TOPCon")),
        round(float(getattr(sys_cfg, "solar_temp_coeff_pct_c", -0.29)), 3),
        round(float(sys_cfg.target_consumption_share_pct), 2),
        round(float(sys_cfg.inverter_ac_limit_kw), 2),
        bool(getattr(sys_cfg, "disable_solar_inverter_limit", False)),
        round(float(sys_cfg.inverter_efficiency_pct), 2),
        str(getattr(sys_cfg, "solar_weather_mode", "single_year")),
        int(getattr(sys_cfg, "solar_weather_year", 2025)),
        bool(sys_cfg.enable_generator),
        round(float(sys_cfg.generator_rated_kw), 2),
        round(float(sys_cfg.generator_min_load_pct), 2),
        round(float(sys_cfg.min_soc_pct), 2),
        round(float(sys_cfg.max_soc_pct), 2),
        round(float(sys_cfg.round_trip_efficiency_pct), 2),
        build_bundle_rules_tuple(rules_cfg),
    )


def build_bundle_bess_cov_fp(
    bess_sizing_fp: Tuple,
    is_sa: bool,
    include_gen: bool,
    req_power: float,
    req_gross: float,
) -> Tuple:
    """Matches `subtab3_battery.py` `cov_fp` 1:1."""
    return (
        COVERAGE_CURVE_SCHEMA,
        bess_sizing_fp,
        bool(is_sa),
        bool(include_gen),
        round(float(req_power), 1),
        round(float(req_gross), 1),
    )


def build_bundle_gen_sizing_fp(
    load_series: LoadSeries2025,
    sys_cfg: CombinedSystemConfig,
    rules_cfg: InteractionRulesConfig,
) -> Tuple:
    """Matches `subtab4_generator.py` `gen_sizing_fp` 1:1."""
    return (
        ENGINE_VERSION,
        build_load_fingerprint_from_series(load_series),
        bool(sys_cfg.enable_grid),
        round(float(sys_cfg.grid_limit_kw), 2),
        bool(sys_cfg.enable_solar),
        round(float(sys_cfg.latitude), 4),
        round(float(sys_cfg.longitude), 4),
        sys_cfg.solar_sizing_method,
        round(float(sys_cfg.solar_kwp), 2),
        int(getattr(sys_cfg, "solar_panel_count", 333)),
        round(float(sys_cfg.panel_wp), 1),
        str(getattr(sys_cfg, "solar_technology", "TOPCon")),
        round(float(getattr(sys_cfg, "solar_temp_coeff_pct_c", -0.29)), 3),
        round(float(sys_cfg.target_consumption_share_pct), 2),
        round(float(sys_cfg.inverter_ac_limit_kw), 2),
        bool(getattr(sys_cfg, "disable_solar_inverter_limit", False)),
        round(float(sys_cfg.inverter_efficiency_pct), 2),
        str(getattr(sys_cfg, "solar_weather_mode", "single_year")),
        int(getattr(sys_cfg, "solar_weather_year", 2025)),
        bool(sys_cfg.enable_battery),
        round(float(sys_cfg.battery_capacity_kwh), 2),
        round(float(sys_cfg.battery_power_kw), 2),
        round(float(sys_cfg.min_soc_pct), 2),
        round(float(sys_cfg.max_soc_pct), 2),
        round(float(sys_cfg.round_trip_efficiency_pct), 2),
        build_bundle_rules_tuple(rules_cfg),
    )


# ======================================================================================
# 2. Solar Profile Cache Injection (Offline-Ready Live Editing)
# ======================================================================================

def inject_unit_solar_cache_entry(
    latitude: float,
    longitude: float,
    tilt_deg: float,
    azimuth_deg: float,
    dc_ac_ratio: float,
    weather_mode: str,
    selected_year: int,
    unit_profile: np.ndarray,
    spec_yield: float,
    source_label: str,
    technology_preset: str = "TOPCon",
    temp_coefficient_pct_c: float = -0.29,
) -> None:
    """
    Populates `solar_and_sizing._UNIT_SOLAR_CACHE` with restored 15-min unit solar profile
    so subsequent interactive adjustments after bundle upload require zero network calls.
    """
    ratio = max(1.0, min(2.0, float(dc_ac_ratio)))
    w_mode = "single_year" if str(weather_mode) == "single_year" else "TMY"
    w_year = int(selected_year) if w_mode == "single_year" else 0
    arr = np.asarray(unit_profile, dtype=float).copy()
    val = (arr, round(float(spec_yield), 1), str(source_label))
    tech_key = str(technology_preset or "TOPCon")
    temp_c = round(float(temp_coefficient_pct_c), 3)

    hemisphere_az = 180.0 if float(latitude) >= 0.0 else 0.0
    for az in {round(float(azimuth_deg), 1), round(hemisphere_az, 1)}:
        key = (
            round(float(latitude), 3),
            round(float(longitude), 3),
            round(float(tilt_deg), 1),
            az,
            round(ratio, 2),
            w_mode,
            w_year,
            tech_key,
            temp_c,
        )
        _solar_sizing_mod._UNIT_SOLAR_CACHE[key] = val


# ======================================================================================
# 4. Bundle Build & Load (`.dracscen`)
# ======================================================================================

_SIM_F32_ARRAYS: Tuple[str, ...] = (
    "load_kw",
    "solar_gen_kw",
    "solar_direct_kw",
    "solar_surplus_kw",
    "solar_export_kw",
    "bess_charge_solar_kw",
    "bess_charge_grid_kw",
    "bess_charge_gen_kw",
    "bess_discharge_kw",
    "bess_soc_pct",
    "bess_energy_kwh",
    "gen_output_kw",
    "gen_to_load_kw",
    "gen_to_bess_kw",
    "gen_fuel_step",
    "grid_import_kw",
    "unmet_overload_kw",
    "solar_potential_kw",
)

_SIM_DATAFRAMES: Tuple[str, ...] = (
    "summary_table_df",
    "monthly_balance_df",
    "bess_bottleneck_df",
    "financial_table_df",
    "monthly_cost_df",
    "cashflow_15y_df",
    "dso_monthly_df",
    "supplier_monthly_df",
    "tax_monthly_df",
    "solar_fin_monthly_df",
    "battery_fin_monthly_df",
    "generator_fin_monthly_df",
)


def build_scenario_bundle_bytes(
    scenario_name: str,
    load_series: LoadSeries2025,
    load_label: str,
    system_cfg: CombinedSystemConfig,
    rules_cfg: InteractionRulesConfig,
    financial_cfg: CombinedFinancialConfig,
    sim_res: CombinedSimulationResult,
    *,
    dual_bess_pair: Optional[Tuple[DualBatterySizingResult, DualBatterySizingResult]] = None,
    bess_cov_curve: Optional[BatteryCoverageCurveResult] = None,
    dual_gen: Optional[DualGeneratorSizingResult] = None,
    saved_scenarios: Optional[Dict[str, CombinedScenarioSnapshot]] = None,
    figure_cache: Optional[Dict[str, Any]] = None,
    tab1_active_source: str = "csv",
    active_csv_df: Optional[pd.DataFrame] = None,
    active_csv_filename: Optional[str] = None,
    synthetic_consumers: Optional[List[SimpleConsumer]] = None,
    synthetic_holidays_df: Optional[pd.DataFrame] = None,
    powerflow_colors: Optional[Dict[str, str]] = None,
    bess_include_gen: bool = False,
    bess_ref_mode: str = "With Your Active Solar & Rules (Without Generator)",
    gen_ref_mode: str = "Mode B – Coupled (With active Solar / Battery & Rules)",
    bess_lock_05c: bool = False,
    bess_cov_slider: float = 90.0,
    fin_chart_gallery_sel: str = "15-Year Cumulative TCO & Break-Even Trajectory",
    merge_pauses: bool = False,
    include_figures: bool = True,
    include_heavy_timeseries_figures: bool = False,
) -> bytes:
    """
    Serializes the complete active Combined Sandbox scenario (configs, load series,
    unit solar profile, full 35,040-step simulation, Dual BESS/Gen + Coverage caches,
    4-Pillar financials, Scenario A/B snapshots, and pre-built Plotly figures) into
    a compressed `.dracscen` ZIP byte buffer.
    """
    clean_name = (scenario_name or "").strip() or "Combined Scenario"

    # Ensure financial results are populated when financials are active
    if bool(system_cfg.enable_financials) and (
        getattr(sim_res, "financial_kpis", None) is None
        or getattr(sim_res, "monthly_cost_df", None) is None
        or sim_res.monthly_cost_df.empty
    ):
        evaluate_combined_financials(sim_res, financial_cfg)

    # Ensure Dual BESS pair is warm so Tab 3 opens instantaneously on reload
    b_s, b_e = getattr(load_series, "active_slice_bounds", (0, len(load_series.power_kw)))
    act_load_kw = np.asarray(load_series.power_kw[b_s:b_e], dtype=float)
    act_ts_idx = load_series.timestamps[b_s:b_e]
    raw_gap = getattr(load_series, "is_gap", None)
    act_gap_arr = (
        np.asarray(raw_gap[b_s:b_e], dtype=bool)
        if raw_gap is not None and len(raw_gap) == len(load_series.power_kw)
        else np.zeros(len(act_load_kw), dtype=bool)
    )
    if dual_bess_pair is None:
        d_no = compute_dual_battery_sizing(
            load_kw=act_load_kw,
            system_cfg=system_cfg,
            rules_cfg=rules_cfg,
            is_gap=act_gap_arr,
            include_generator_in_coupled=False,
            timestamps=act_ts_idx,
        )
        if system_cfg.enable_generator and system_cfg.generator_rated_kw > 0.0:
            d_with = compute_dual_battery_sizing(
                load_kw=act_load_kw,
                system_cfg=system_cfg,
                rules_cfg=rules_cfg,
                is_gap=act_gap_arr,
                include_generator_in_coupled=True,
                timestamps=act_ts_idx,
            )
        else:
            d_with = d_no
        dual_bess_pair = (d_no, d_with)

    dual_bess_active = dual_bess_pair[1] if bess_include_gen else dual_bess_pair[0]
    is_sa = str(bess_ref_mode).startswith("Mode A") or str(bess_ref_mode).startswith("Battery Alone")
    req_power = dual_bess_active.standalone_100_kw if is_sa else dual_bess_active.coupled_100_kw
    req_gross = dual_bess_active.standalone_100_kwh if is_sa else dual_bess_active.coupled_100_kwh
    bess_sizing_fp = build_bundle_bess_sizing_fp(load_series, system_cfg, rules_cfg)
    bess_cov_fp = build_bundle_bess_cov_fp(bess_sizing_fp, is_sa, bess_include_gen, req_power, req_gross)

    if bess_cov_curve is None:
        bess_cov_curve = compute_battery_coverage_curve(
            load_kw=act_load_kw,
            timestamps=act_ts_idx,
            system_cfg=system_cfg,
            rules_cfg=rules_cfg,
            fixed_power_kw=req_power,
            full_100_gross_kwh=req_gross,
            standalone_mode=is_sa,
            include_generator=bess_include_gen,
            is_gap=act_gap_arr,
        )

    if dual_gen is None:
        dual_gen = compute_dual_generator_sizing(
            load_kw=act_load_kw,
            timestamps=act_ts_idx,
            system_cfg=system_cfg,
            rules_cfg=rules_cfg,
            is_gap=act_gap_arr,
        )

    # Retrieve (or warm) 1 kWp unit solar profile for offline live editing
    eff_az = 180.0 if float(system_cfg.latitude) >= 0.0 else 0.0
    unit_sol_prof, unit_spec_yield, unit_sol_label = get_unit_solar_generation_profile(
        latitude=float(system_cfg.latitude),
        longitude=float(system_cfg.longitude),
        tilt_deg=float(system_cfg.tilt_deg),
        azimuth_deg=eff_az,
        dc_ac_ratio=float(system_cfg.dc_ac_ratio),
        weather_mode=str(getattr(system_cfg, "solar_weather_mode", "single_year")),
        selected_year=int(getattr(system_cfg, "solar_weather_year", 2025)),
        technology_preset=str(getattr(system_cfg, "solar_technology", "TOPCon") or "TOPCon"),
        temp_coefficient_pct_c=getattr(system_cfg, "solar_temp_coeff_pct_c", None),
    )

    dispatch_fp = (
        build_load_fingerprint_from_series(load_series),
        build_bundle_physical_sys_tuple(system_cfg),
        build_bundle_rules_tuple(rules_cfg),
    )

    # Pre-build and serialize Plotly figures (lazy import avoids engine<->charts cycle)
    figure_json_map: Dict[str, str] = {}
    if include_figures:
        from ..charts.figure_cache import (
            prebuild_scenario_figures,
            serialize_figure_cache_to_json_map,
        )

        populated_figs = prebuild_scenario_figures(
            sim_res=sim_res,
            dispatch_fp=dispatch_fp,
            color_overrides=powerflow_colors,
            merge_pauses=merge_pauses,
            cov_res=bess_cov_curve,
            bess_cov_fp=bess_cov_fp,
            selected_cov=float(bess_cov_slider),
            active_csv_df=active_csv_df,
            active_csv_filename=active_csv_filename,
            saved_scenarios=saved_scenarios,
            existing_cache=figure_cache,
            include_heavy_timeseries_figures=include_heavy_timeseries_figures,
        )
        figure_json_map = serialize_figure_cache_to_json_map(populated_figs)

    # Assemble compact NPZ arrays (omit canonical 2025 grid & all-zero arrays)
    ts_idx = pd.DatetimeIndex(load_series.timestamps)
    ref_2025_ts = create_reference_2025_timestamps()
    canonical_2025_ts = bool(
        len(ts_idx) == len(ref_2025_ts)
        and ts_idx.equals(ref_2025_ts)
        and np.array_equal(np.asarray(load_series.month_indices, dtype=np.intp), ref_2025_ts.month.to_numpy(dtype=np.intp))
        and np.array_equal(np.asarray(load_series.is_peak_tou, dtype=bool), classify_liander_tou_window(ref_2025_ts))
    )

    npz_arrays: Dict[str, np.ndarray] = {
        "load_power_kw": np.asarray(load_series.power_kw, dtype=np.float64),
        "unit_solar_profile": np.round(np.asarray(unit_sol_prof, dtype=np.float32), 4),
    }
    if not canonical_2025_ts:
        npz_arrays["load_timestamps_ns"] = ts_idx.asi8.astype(np.int64)
        npz_arrays["load_month_indices"] = np.asarray(load_series.month_indices, dtype=np.int16)
        npz_arrays["load_is_peak_tou"] = np.asarray(load_series.is_peak_tou, dtype=bool)

    load_gap_arr = np.asarray(
        load_series.is_gap if load_series.is_gap is not None else np.zeros(len(load_series.power_kw), dtype=bool),
        dtype=bool,
    )
    if np.any(load_gap_arr):
        npz_arrays["load_is_gap"] = load_gap_arr
    sim_gap_arr = np.asarray(sim_res.is_gap, dtype=bool)
    if np.any(sim_gap_arr) and not np.array_equal(sim_gap_arr, load_gap_arr):
        npz_arrays["sim_is_gap"] = sim_gap_arr
    elif np.any(sim_gap_arr):
        npz_arrays["sim_is_gap"] = sim_gap_arr

    sim_gen_mask = np.asarray(sim_res.gen_running_mask, dtype=bool)
    if np.any(sim_gen_mask):
        npz_arrays["sim_gen_running_mask"] = sim_gen_mask

    if load_series.tou_window_codes is not None:
        npz_arrays["load_tou_window_codes"] = np.asarray(load_series.tou_window_codes, dtype=np.int8)
    if (raw_prov := getattr(load_series, "provenance_mask", None)) is not None:
        npz_arrays["load_provenance_mask"] = np.asarray(raw_prov, dtype=np.uint8)

    zero_sim_arrays: List[str] = []
    for arr_name in _SIM_F32_ARRAYS:
        if arr_name == "load_kw":
            continue
        val = getattr(sim_res, arr_name, None)
        if val is not None:
            arr_q = np.round(np.asarray(val, dtype=np.float32), 2)
            if np.any(arr_q != 0.0):
                npz_arrays[f"sim_{arr_name}"] = arr_q
            else:
                zero_sim_arrays.append(arr_name)

    # Optional CSV DataFrame (deduplicate when identical to load_series)
    csv_meta: Optional[Dict[str, Any]] = None
    if active_csv_df is not None and isinstance(active_csv_df, pd.DataFrame) and not active_csv_df.empty:
        csv_cols = [str(c) for c in active_csv_df.columns]
        matches_load = bool(
            csv_cols == ["timestamp", "Total_Demand_kW"]
            and len(active_csv_df) == len(ts_idx)
            and pd.DatetimeIndex(pd.to_datetime(active_csv_df["timestamp"], errors="coerce")).equals(ts_idx)
            and np.allclose(
                pd.to_numeric(active_csv_df["Total_Demand_kW"], errors="coerce").fillna(0.0).to_numpy(dtype=np.float64),
                load_series.power_kw,
                atol=1e-4,
            )
        )
        csv_num_cols: List[str] = []
        if not matches_load:
            for idx_c, col in enumerate(active_csv_df.columns):
                if col == "timestamp":
                    npz_arrays["csv_timestamp_ns"] = pd.to_datetime(active_csv_df[col], errors="coerce").astype("int64").to_numpy()
                elif pd.api.types.is_numeric_dtype(active_csv_df[col]):
                    npz_arrays[f"csv_col_{idx_c}"] = np.round(
                        pd.to_numeric(active_csv_df[col], errors="coerce").fillna(0.0).to_numpy(dtype=np.float32),
                        2,
                    )
                    csv_num_cols.append(str(col))
        else:
            csv_num_cols = ["Total_Demand_kW"]
        csv_meta = {
            "filename": str(active_csv_filename or "Restored_Meter_Data.csv"),
            "columns": csv_cols,
            "numeric_cols": csv_num_cols,
            "matches_load_series": matches_load,
        }

    saved_snaps_payload: Dict[str, Any] = {}
    if isinstance(saved_scenarios, dict):
        for slot_k, snap_obj in saved_scenarios.items():
            if isinstance(snap_obj, CombinedScenarioSnapshot):
                saved_snaps_payload[str(slot_k)] = _snapshot_to_dict(snap_obj, npz_arrays)

    synthetic_payload: Optional[Dict[str, Any]] = None
    if synthetic_consumers:
        synthetic_payload = {
            "drac_json": consumers_to_drac(synthetic_consumers, profile_name=clean_name),
            "holidays_df": _df_to_payload(synthetic_holidays_df),
        }

    act_s_ts = getattr(load_series, "active_start_ts", None)
    act_e_ts = getattr(load_series, "active_end_ts", None)
    manifest = {
        "format": SCENARIO_BUNDLE_FORMAT,
        "version": SCENARIO_BUNDLE_VERSION,
        "engine_version": ENGINE_VERSION,
        "scenario_name": clean_name,
        "created_at": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "load_label": str(load_label or "Active Load Profile"),
        "tab1_active_source": str(tab1_active_source or "csv"),
        "canonical_2025_ts": canonical_2025_ts,
        "load_series_meta": {
            "active_start_ts": act_s_ts.isoformat() if act_s_ts is not None else None,
            "active_end_ts": act_e_ts.isoformat() if act_e_ts is not None else None,
            "recorded_days": float(getattr(load_series, "recorded_days", 365.0) or 365.0),
            "active_months": [int(m) for m in (getattr(load_series, "active_months", None) or range(1, 13))],
            "is_full_year": bool(getattr(load_series, "is_full_year", True)),
            "source_duration_days": float(getattr(load_series, "source_duration_days", 365.0) or 365.0),
            "load_repair_metadata": getattr(load_series, "repair_metadata", None),
        },
        "unit_solar_meta": {
            "spec_yield": float(unit_spec_yield),
            "source_label": str(unit_sol_label),
            "azimuth_deg": float(eff_az),
        },
        "ui_state": {
            "powerflow_colors": dict(powerflow_colors) if isinstance(powerflow_colors, dict) else None,
            "bess_include_gen": bool(bess_include_gen),
            "bess_ref_mode": str(bess_ref_mode),
            "gen_ref_mode": str(gen_ref_mode),
            "bess_lock_05c": bool(bess_lock_05c),
            "bess_cov_slider": float(bess_cov_slider),
            "fin_chart_gallery_sel": str(fin_chart_gallery_sel),
            "merge_pauses": bool(merge_pauses),
        },
        "figure_keys": list(figure_json_map.keys()),
    }

    configs = {
        "system_config": _dataclass_to_dict(system_cfg),
        "rules_config": _dataclass_to_dict(rules_cfg),
        "financial_config": _dataclass_to_dict(financial_cfg),
    }

    caches_and_tables = {
        "solar_derivation": _dataclass_to_dict(sim_res.solar_derivation),
        "kpis": _dataclass_to_dict(sim_res.kpis),
        "financial_kpis": _dataclass_to_dict(sim_res.financial_kpis) if sim_res.financial_kpis is not None else None,
        "sim_dataframes": {name: _df_to_payload(getattr(sim_res, name, None)) for name in _SIM_DATAFRAMES},
        "dual_bess_no_gen": _dual_bess_to_dict(dual_bess_pair[0]),
        "dual_bess_with_gen": _dual_bess_to_dict(dual_bess_pair[1]),
        "bess_cov_curve": _cov_curve_to_dict(bess_cov_curve),
        "dual_gen": _dataclass_to_dict(dual_gen),
        "saved_scenarios": saved_snaps_payload,
        "csv_meta": csv_meta,
        "synthetic": synthetic_payload,
        "zero_sim_arrays": zero_sim_arrays,
    }

    npz_buf = io.BytesIO()
    np.savez_compressed(npz_buf, **npz_arrays)

    out_buf = io.BytesIO()
    with zipfile.ZipFile(out_buf, mode="w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
        zf.writestr("manifest.json", json.dumps(manifest, indent=2))
        zf.writestr("configs.json", json.dumps(configs, indent=2))
        zf.writestr("caches_and_tables.json", json.dumps(caches_and_tables))
        zf.writestr("arrays.npz", npz_buf.getvalue(), compress_type=zipfile.ZIP_STORED)
        for fig_key, fig_json in figure_json_map.items():
            zf.writestr(f"figures/{fig_key}.plotly.json", fig_json)

    return out_buf.getvalue()


def load_scenario_bundle_bytes(raw_bytes: bytes) -> Dict[str, Any]:
    """
    Loads and validates a `.dracscen` ZIP archive, restoring configs, 35,040-step
    arrays, `_UNIT_SOLAR_CACHE`, pre-computed sizing/simulation/financial caches,
    Scenario A/B snapshots, pre-built Plotly figures, and widget sync payloads.
    """
    try:
        zf_ctx = zipfile.ZipFile(io.BytesIO(raw_bytes), mode="r")
    except zipfile.BadZipFile as exc:
        raise ValueError("Selected file is not a valid .dracscen archive.") from exc

    with zf_ctx as zf:
        names = set(zf.namelist())
        for req_member in ("manifest.json", "configs.json", "caches_and_tables.json", "arrays.npz"):
            if req_member not in names:
                raise ValueError(f"Invalid .dracscen bundle: missing '{req_member}'.")

        manifest = json.loads(zf.read("manifest.json").decode("utf-8"))
        if manifest.get("format") != SCENARIO_BUNDLE_FORMAT:
            raise ValueError("Unsupported scenario bundle format.")

        configs = json.loads(zf.read("configs.json").decode("utf-8"))
        caches = json.loads(zf.read("caches_and_tables.json").decode("utf-8"))
        npz_bytes = zf.read("arrays.npz")

        fig_json_map: Dict[str, str] = {}
        for member in names:
            if member.startswith("figures/") and member.endswith(".plotly.json"):
                fig_key = member[len("figures/") : -len(".plotly.json")]
                fig_json_map[fig_key] = zf.read(member).decode("utf-8")

    with np.load(io.BytesIO(npz_bytes), allow_pickle=False) as npz:
        npz_files = set(npz.files)
        load_power_kw = np.asarray(npz["load_power_kw"], dtype=np.float64).copy()
        n_steps = len(load_power_kw)
        if manifest.get("canonical_2025_ts") and "load_timestamps_ns" not in npz_files:
            ts_idx = create_reference_2025_timestamps()
            month_indices = ts_idx.month.to_numpy(dtype=np.intp)
            is_peak_tou = classify_liander_tou_window(ts_idx)
        else:
            ts_idx = pd.DatetimeIndex(pd.to_datetime(npz["load_timestamps_ns"], unit="ns"))
            month_indices = np.asarray(npz["load_month_indices"], dtype=np.intp).copy()
            is_peak_tou = np.asarray(npz["load_is_peak_tou"], dtype=bool).copy()

        load_is_gap = (
            np.asarray(npz["load_is_gap"], dtype=bool).copy()
            if "load_is_gap" in npz_files
            else np.zeros(n_steps, dtype=bool)
        )
        ls_meta = manifest.get("load_series_meta") or {}
        act_s_raw = ls_meta.get("active_start_ts")
        act_e_raw = ls_meta.get("active_end_ts")
        load_provenance = np.asarray(npz["load_provenance_mask"], dtype=np.uint8).copy() if "load_provenance_mask" in npz_files else None
        load_repair_meta = ls_meta.get("load_repair_metadata")
        load_series = LoadSeries2025(
            timestamps=ts_idx,
            power_kw=load_power_kw,
            energy_kwh=load_power_kw * 0.25,
            month_indices=month_indices,
            is_peak_tou=is_peak_tou,
            tou_window_codes=(
                np.asarray(npz["load_tou_window_codes"], dtype=int).copy()
                if "load_tou_window_codes" in npz_files
                else None
            ),
            is_gap=load_is_gap,
            active_start_ts=pd.Timestamp(act_s_raw) if act_s_raw else None,
            active_end_ts=pd.Timestamp(act_e_raw) if act_e_raw else None,
            recorded_days=float(ls_meta.get("recorded_days", 365.0) or 365.0),
            active_months=[int(m) for m in ls_meta.get("active_months", list(range(1, 13)))],
            is_full_year=bool(ls_meta.get("is_full_year", True)),
            source_duration_days=float(ls_meta.get("source_duration_days", 365.0) or 365.0),
            provenance_mask=load_provenance,
            repair_metadata=load_repair_meta if isinstance(load_repair_meta, dict) else None,
        )
        b_s, b_e = load_series.active_slice_bounds
        sim_ts_idx = ts_idx[b_s:b_e]
        sim_load_default = load_power_kw[b_s:b_e].copy()
        sim_gap_default = load_is_gap[b_s:b_e].copy()
        sim_n_steps = len(sim_ts_idx)

        system_cfg = _dataclass_from_dict(CombinedSystemConfig, configs.get("system_config"))
        rules_cfg = _dataclass_from_dict(InteractionRulesConfig, configs.get("rules_config"))
        financial_cfg = _dataclass_from_dict(CombinedFinancialConfig, configs.get("financial_config"))

        # Inject cached 1 kWp unit solar profile immediately
        unit_meta = manifest.get("unit_solar_meta", {})
        if "unit_solar_profile" in npz_files:
            inject_unit_solar_cache_entry(
                latitude=float(system_cfg.latitude),
                longitude=float(system_cfg.longitude),
                tilt_deg=float(system_cfg.tilt_deg),
                azimuth_deg=float(unit_meta.get("azimuth_deg", system_cfg.azimuth_deg)),
                dc_ac_ratio=float(system_cfg.dc_ac_ratio),
                weather_mode=str(getattr(system_cfg, "solar_weather_mode", "single_year")),
                selected_year=int(getattr(system_cfg, "solar_weather_year", 2025)),
                unit_profile=np.asarray(npz["unit_solar_profile"], dtype=float),
                spec_yield=float(unit_meta.get("spec_yield", 950.0)),
                source_label=str(unit_meta.get("source_label", "Restored Cached Solar Data")),
                technology_preset=str(getattr(system_cfg, "solar_technology", "TOPCon") or "TOPCon"),
                temp_coefficient_pct_c=float(getattr(system_cfg, "solar_temp_coeff_pct_c", -0.29)),
            )

        zero_sim_set = set(caches.get("zero_sim_arrays", []))

        def _get_sim_arr(name: str, default_dtype: Any = np.float64) -> Optional[np.ndarray]:
            k = f"sim_{name}"
            if k in npz_files:
                return np.asarray(npz[k], dtype=default_dtype).copy()
            if name in zero_sim_set:
                return np.zeros(sim_n_steps, dtype=default_dtype)
            return None

        dfs = {name: _df_from_payload(caches.get("sim_dataframes", {}).get(name)) for name in _SIM_DATAFRAMES}
        fin_kpis_raw = caches.get("financial_kpis")
        fin_kpis = _dataclass_from_dict(CombinedFinancialKPIs, fin_kpis_raw) if isinstance(fin_kpis_raw, dict) else None
        solar_deriv = _dataclass_from_dict(SolarDerivationInfo, caches.get("solar_derivation"))
        tech_kpis = _dataclass_from_dict(CombinedTechnicalKPIs, caches.get("kpis"))

        sim_res = CombinedSimulationResult(
            system_config=system_cfg,
            rules_config=rules_cfg,
            solar_derivation=solar_deriv,
            kpis=tech_kpis,
            timestamps=sim_ts_idx,
            load_kw=_get_sim_arr("load_kw") if _get_sim_arr("load_kw") is not None else sim_load_default,
            solar_gen_kw=_get_sim_arr("solar_gen_kw"),
            solar_direct_kw=_get_sim_arr("solar_direct_kw"),
            solar_surplus_kw=_get_sim_arr("solar_surplus_kw"),
            solar_export_kw=_get_sim_arr("solar_export_kw"),
            bess_charge_solar_kw=_get_sim_arr("bess_charge_solar_kw"),
            bess_charge_grid_kw=_get_sim_arr("bess_charge_grid_kw"),
            bess_charge_gen_kw=_get_sim_arr("bess_charge_gen_kw"),
            bess_discharge_kw=_get_sim_arr("bess_discharge_kw"),
            bess_soc_pct=_get_sim_arr("bess_soc_pct"),
            bess_energy_kwh=_get_sim_arr("bess_energy_kwh"),
            gen_output_kw=_get_sim_arr("gen_output_kw"),
            gen_to_load_kw=_get_sim_arr("gen_to_load_kw"),
            gen_to_bess_kw=_get_sim_arr("gen_to_bess_kw"),
            gen_fuel_step=_get_sim_arr("gen_fuel_step"),
            gen_running_mask=(
                np.asarray(npz["sim_gen_running_mask"], dtype=bool).copy()
                if "sim_gen_running_mask" in npz_files
                else np.zeros(sim_n_steps, dtype=bool)
            ),
            grid_import_kw=_get_sim_arr("grid_import_kw"),
            unmet_overload_kw=_get_sim_arr("unmet_overload_kw"),
            is_gap=(
                np.asarray(npz["sim_is_gap"], dtype=bool).copy()
                if "sim_is_gap" in npz_files
                else sim_gap_default
            ),
            solar_potential_kw=_get_sim_arr("solar_potential_kw"),
            recorded_days=float(load_series.recorded_days),
            is_full_year=bool(load_series.is_full_year),
            active_months=list(load_series.active_months or range(1, 13)),
            provenance_mask=(load_provenance[b_s:b_e].copy() if load_provenance is not None and len(load_provenance) == len(load_power_kw) else None),
            load_quality_summary=load_repair_meta if isinstance(load_repair_meta, dict) else None,
            summary_table_df=dfs["summary_table_df"],
            monthly_balance_df=dfs["monthly_balance_df"],
            bess_bottleneck_df=dfs["bess_bottleneck_df"],
            financial_config=financial_cfg if fin_kpis is not None else None,
            financial_kpis=fin_kpis,
            financial_table_df=dfs["financial_table_df"],
            monthly_cost_df=dfs["monthly_cost_df"],
            cashflow_15y_df=dfs["cashflow_15y_df"],
            dso_monthly_df=dfs["dso_monthly_df"],
            supplier_monthly_df=dfs["supplier_monthly_df"],
            tax_monthly_df=dfs["tax_monthly_df"],
            solar_fin_monthly_df=dfs["solar_fin_monthly_df"],
            battery_fin_monthly_df=dfs["battery_fin_monthly_df"],
            generator_fin_monthly_df=dfs["generator_fin_monthly_df"],
        )

        # Restore optional Sub-Tab 1 CSV DataFrame
        csv_df: Optional[pd.DataFrame] = None
        csv_filename: Optional[str] = None
        csv_meta = caches.get("csv_meta")
        if isinstance(csv_meta, dict) and csv_meta.get("columns"):
            csv_filename = str(csv_meta.get("filename") or "Restored_Meter_Data.csv")
            if csv_meta.get("matches_load_series"):
                csv_df = pd.DataFrame({
                    "timestamp": ts_idx,
                    "Total_Demand_kW": load_power_kw.copy(),
                })
            else:
                col_dict: Dict[str, Any] = {}
                for idx_c, col_name in enumerate(csv_meta["columns"]):
                    if col_name == "timestamp" and "csv_timestamp_ns" in npz_files:
                        col_dict["timestamp"] = pd.to_datetime(npz["csv_timestamp_ns"], unit="ns")
                    elif f"csv_col_{idx_c}" in npz_files:
                        col_dict[str(col_name)] = np.asarray(npz[f"csv_col_{idx_c}"], dtype=float)
                if col_dict:
                    csv_df = pd.DataFrame(col_dict)

        # Restore optional Synthetic consumers + holidays
        syn_consumers: Optional[List[SimpleConsumer]] = None
        syn_holidays_df: Optional[pd.DataFrame] = None
        syn_payload = caches.get("synthetic")
        if isinstance(syn_payload, dict) and syn_payload.get("drac_json"):
            syn_consumers = consumers_from_drac(syn_payload["drac_json"])
            syn_holidays_df = _df_from_payload(syn_payload.get("holidays_df"))

        # Restore Scenario A/B snapshots
        saved_scenarios: Dict[str, CombinedScenarioSnapshot] = {}
        for slot_k, snap_dict in (caches.get("saved_scenarios") or {}).items():
            if isinstance(snap_dict, dict):
                saved_scenarios[str(slot_k)] = _snapshot_from_dict(snap_dict, npz)

    dual_no_gen = _dual_bess_from_dict(caches.get("dual_bess_no_gen"))
    dual_with_gen = _dual_bess_from_dict(caches.get("dual_bess_with_gen"))
    cov_curve = _cov_curve_from_dict(caches.get("bess_cov_curve"))
    dual_gen = _dataclass_from_dict(DualGeneratorSizingResult, caches.get("dual_gen")) if caches.get("dual_gen") else None

    ui_state = manifest.get("ui_state", {})
    bess_include_gen = bool(ui_state.get("bess_include_gen", False))
    bess_ref_mode = str(ui_state.get("bess_ref_mode", "With Your Active Solar & Rules (Without Generator)"))
    is_sa = bess_ref_mode.startswith("Mode A") or bess_ref_mode.startswith("Battery Alone")
    dual_bess_active = dual_with_gen if bess_include_gen else dual_no_gen

    load_fp = build_load_fingerprint_from_series(load_series)
    dispatch_fp = (
        load_fp,
        build_bundle_physical_sys_tuple(system_cfg),
        build_bundle_rules_tuple(rules_cfg),
    )
    bess_sizing_fp = build_bundle_bess_sizing_fp(load_series, system_cfg, rules_cfg)
    gen_sizing_fp = build_bundle_gen_sizing_fp(load_series, system_cfg, rules_cfg)
    bess_cov_fp = None
    if dual_bess_active is not None:
        req_p = dual_bess_active.standalone_100_kw if is_sa else dual_bess_active.coupled_100_kw
        req_g = dual_bess_active.standalone_100_kwh if is_sa else dual_bess_active.coupled_100_kwh
        bess_cov_fp = build_bundle_bess_cov_fp(bess_sizing_fp, is_sa, bess_include_gen, req_p, req_g)

    from ..charts.figure_cache import deserialize_figure_cache_from_json_map

    figure_cache = deserialize_figure_cache_from_json_map(fig_json_map)

    # Reuse snapshot widget-sync payload builder so every Level 1 & Sub-Tab 2-6 widget syncs cleanly
    dummy_snap = CombinedScenarioSnapshot(
        slot_id="BUNDLE",
        name=str(manifest.get("scenario_name", "Restored Scenario")),
        created_at=str(manifest.get("created_at", "")),
        load_fingerprint=load_fp,
        baseline_tariff_fingerprint=(),
        physical_fingerprint=dispatch_fp[1],
        system_config=system_cfg,
        rules_config=rules_cfg,
        financial_config=financial_cfg,
        solar_derivation=solar_deriv,
        kpis=tech_kpis,
        financial_kpis=fin_kpis if fin_kpis is not None else CombinedFinancialKPIs(),
        utilization_diagnostics=SystemUtilizationDiagnostics(
            annual_consumption_kwh=0.0, grid_direct_kwh=0.0, grid_direct_pct=0.0,
            solar_direct_kwh=0.0, solar_direct_pct=0.0, battery_discharge_kwh=0.0,
            battery_discharge_pct=0.0, solar_via_battery_kwh=0.0, grid_or_gen_via_battery_kwh=0.0,
            generator_direct_kwh=0.0, generator_direct_pct=0.0, unmet_overload_kwh=0.0,
            grid_peak_shaved_kw=0.0, solar_peak_contribution_kw=0.0, bess_peak_discharged_kw=0.0,
            gen_peak_used_kw=0.0, bess_enabled=False, bess_installed_kwh=0.0, bess_usable_window_kwh=0.0,
            bess_min_soc_reached_pct=0.0, bess_max_soc_reached_pct=0.0, bess_max_depth_used_kwh=0.0,
            bess_unused_usable_kwh=0.0, bess_capacity_utilization_pct=0.0, bess_right_sized_kwh=0.0,
            bess_cycles_per_yr=0.0, bess_installed_kw=0.0, bess_peak_charged_kw=0.0,
            bess_power_utilization_pct=0.0, solar_enabled=False, solar_installed_kwp=0.0,
            solar_total_potential_kwh=0.0, solar_used_direct_kwh=0.0, solar_used_via_battery_kwh=0.0,
            solar_exported_unused_kwh=0.0, solar_utilization_pct=0.0, gen_enabled=False,
            gen_rated_kw=0.0, gen_power_utilization_pct=0.0, gen_runtime_hours=0.0,
            gen_starts_count=0, gen_energy_kwh=0.0, grid_limit_kw=0.0, grid_peak_import_kw=0.0,
            grid_utilization_pct=0.0,
        ),
    )
    widget_sync = build_restore_widget_sync_payload(dummy_snap)

    return {
        "manifest": manifest,
        "scenario_name": str(manifest.get("scenario_name", "Restored Scenario")),
        "load_series": load_series,
        "load_label": str(manifest.get("load_label", "Restored Load Profile")),
        "tab1_active_source": str(manifest.get("tab1_active_source", "csv")),
        "system_config": system_cfg,
        "rules_config": rules_cfg,
        "financial_config": financial_cfg,
        "sim_res": sim_res,
        "dual_bess_pair": (dual_no_gen, dual_with_gen) if (dual_no_gen and dual_with_gen) else None,
        "bess_cov_curve": cov_curve,
        "dual_gen": dual_gen,
        "saved_scenarios": saved_scenarios,
        "active_csv_df": csv_df,
        "active_csv_filename": csv_filename,
        "synthetic_consumers": syn_consumers,
        "synthetic_holidays_df": syn_holidays_df,
        "figure_cache": figure_cache,
        "ui_state": ui_state,
        "fingerprints": {
            "load_fp": load_fp,
            "dispatch_fp": dispatch_fp,
            "bess_sizing_fp": bess_sizing_fp,
            "bess_cov_fp": bess_cov_fp,
            "gen_sizing_fp": gen_sizing_fp,
        },
        "widget_sync": widget_sync,
    }
