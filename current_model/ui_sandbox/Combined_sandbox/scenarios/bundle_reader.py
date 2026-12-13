"""
`.dracscen` ZIP archive loader & state restorer
(`ui_sandbox/Combined_sandbox/scenarios/bundle_reader.py`).
"""

from __future__ import annotations

import io
import json
from typing import Any, Dict, List, Optional
import zipfile
import numpy as np
import pandas as pd

try:
    from current_model.models.load_component import SimpleConsumer, consumers_from_drac
    from current_model.ui_sandbox.Currentsituation_sandbox.engine.config_and_models import LoadSeries2025
    from current_model.ui_sandbox.Currentsituation_sandbox.engine.consumption_pipeline import (
        classify_liander_tou_window,
        create_reference_2025_timestamps,
    )
except ImportError:
    from models.load_component import SimpleConsumer, consumers_from_drac
    from ui_sandbox.Currentsituation_sandbox.engine.config_and_models import LoadSeries2025
    from ui_sandbox.Currentsituation_sandbox.engine.consumption_pipeline import (
        classify_liander_tou_window,
        create_reference_2025_timestamps,
    )

from ..domain.models import (
    CombinedFinancialConfig,
    CombinedFinancialKPIs,
    CombinedScenarioSnapshot,
    CombinedSimulationResult,
    CombinedSystemConfig,
    CombinedTechnicalKPIs,
    DualGeneratorSizingResult,
    InteractionRulesConfig,
    SolarDerivationInfo,
    SystemUtilizationDiagnostics,
)
from .bundle_writer import _SIM_DATAFRAMES
from .fingerprints import (
    build_bundle_bess_cov_fp,
    build_bundle_bess_sizing_fp,
    build_bundle_gen_sizing_fp,
    build_bundle_physical_sys_tuple,
    build_bundle_rules_tuple,
    build_load_fingerprint_from_series,
    inject_unit_solar_cache_entry,
)
from .library_io import SCENARIO_BUNDLE_FORMAT
from .restore_sync import build_restore_widget_sync_payload
from .serializers import (
    _cov_curve_from_dict,
    _dataclass_from_dict,
    _df_from_payload,
    _dual_bess_from_dict,
    _snapshot_from_dict,
)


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
