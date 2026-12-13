"""
`.dracscen` ZIP archive builder (`ui_sandbox/Combined_sandbox/scenarios/bundle_writer.py`).
"""

from __future__ import annotations

from datetime import datetime
import io
import json
from typing import Any, Dict, List, Optional, Tuple
import zipfile
import numpy as np
import pandas as pd

try:
    from current_model.models.load_component import SimpleConsumer, consumers_to_drac
    from current_model.ui_sandbox.Currentsituation_sandbox.engine.config_and_models import LoadSeries2025
    from current_model.ui_sandbox.Currentsituation_sandbox.engine.consumption_pipeline import (
        classify_liander_tou_window,
        create_reference_2025_timestamps,
    )
except ImportError:
    from models.load_component import SimpleConsumer, consumers_to_drac
    from ui_sandbox.Currentsituation_sandbox.engine.config_and_models import LoadSeries2025
    from ui_sandbox.Currentsituation_sandbox.engine.consumption_pipeline import (
        classify_liander_tou_window,
        create_reference_2025_timestamps,
    )

from ..domain.constants import ENGINE_VERSION
from ..domain.models import (
    CombinedFinancialConfig,
    CombinedScenarioSnapshot,
    CombinedSimulationResult,
    CombinedSystemConfig,
    DualBatterySizingResult,
    DualGeneratorSizingResult,
    InteractionRulesConfig,
)
from ..simulation.battery.coverage_helpers import BatteryCoverageCurveResult
from ..simulation.battery.coverage_tradeoff import compute_battery_coverage_curve
from ..simulation.battery.sizing import compute_dual_battery_sizing
from ..simulation.finance.evaluator import evaluate_combined_financials
from ..simulation.generator.sizing import compute_dual_generator_sizing
from ..simulation.solar.profile import get_unit_solar_generation_profile
from .fingerprints import (
    build_bundle_bess_cov_fp,
    build_bundle_bess_sizing_fp,
    build_bundle_physical_sys_tuple,
    build_bundle_rules_tuple,
    build_load_fingerprint_from_series,
)
from .library_io import SCENARIO_BUNDLE_FORMAT, SCENARIO_BUNDLE_VERSION
from .serializers import (
    _cov_curve_to_dict,
    _dataclass_to_dict,
    _df_to_payload,
    _dual_bess_to_dict,
    _snapshot_to_dict,
)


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

    # Pre-build and serialize Plotly figures (lazy import avoids scenarios<->charts cycle)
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
