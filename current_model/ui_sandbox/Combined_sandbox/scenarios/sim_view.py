"""
Zero-simulation `snapshot_to_sim_view` adapter for reusing single-scenario charts
(`ui_sandbox/Combined_sandbox/scenarios/sim_view.py`).
"""

from typing import Any, Optional
import numpy as np
import pandas as pd

from ..domain.models import CombinedScenarioSnapshot, CombinedSimulationResult


def snapshot_to_sim_view(
    snap: CombinedScenarioSnapshot,
    load_series: Optional[Any] = None,
) -> CombinedSimulationResult:
    """
    Reconstructs a lightweight `CombinedSimulationResult` view in O(1) directly from
    a stored `CombinedScenarioSnapshot` and active `load_series`, allowing all single-scenario
    charts (Supply Mix, Utilization, 15Y Cashflow, Waterfall, Power Flow) to render with zero dispatch re-run.
    """
    grid_imp = (
        np.asarray(snap.grid_import_kw_f32, dtype=np.float32)
        if getattr(snap, "grid_import_kw_f32", None) is not None and len(snap.grid_import_kw_f32) > 0
        else np.zeros(35040, dtype=np.float32)
    )
    n = len(grid_imp)
    d = getattr(snap, "dispatch_f32_dict", None) or {}

    def _vec(arr: Optional[np.ndarray], fallback_val: float = 0.0) -> np.ndarray:
        if arr is not None and len(arr) == n:
            return np.asarray(arr, dtype=np.float32)
        return np.full(n, fallback_val, dtype=np.float32)

    raw_load = getattr(load_series, "power_kw", None)
    load_arr = _vec(raw_load) if raw_load is not None else grid_imp.copy()

    raw_ts = getattr(load_series, "timestamps", None)
    if raw_ts is not None and len(raw_ts) == n:
        ts_idx = raw_ts
    else:
        ts_idx = pd.date_range("2025-01-01 00:00:00", periods=n, freq="15min")

    raw_gap = getattr(load_series, "is_gap", None)
    is_gap_arr = np.asarray(raw_gap, dtype=bool) if (raw_gap is not None and len(raw_gap) == n) else np.zeros(n, dtype=bool)

    soc_arr = _vec(getattr(snap, "bess_soc_pct_f32", None))
    unmet_arr = _vec(getattr(snap, "unmet_overload_kw_f32", None))
    sol_gen = _vec(d.get("solar_gen_kw"))
    sol_dir = _vec(d.get("solar_direct_kw"))
    sol_pot = np.asarray(d["solar_potential_kw"], dtype=np.float32) if ("solar_potential_kw" in d and len(d["solar_potential_kw"]) == n) else sol_gen
    bess_dis = _vec(d.get("bess_discharge_kw"))
    bess_chg = _vec(d.get("bess_charge_total_kw"))
    gen_out = _vec(d.get("gen_output_kw"))
    zeros = np.zeros(n, dtype=np.float32)

    cap_kwh = float(getattr(snap.system_config, "battery_capacity_kwh", 0.0) or 0.0)
    bess_kwh = (soc_arr / np.float32(100.0)) * np.float32(cap_kwh)

    return CombinedSimulationResult(
        system_config=snap.system_config,
        rules_config=snap.rules_config,
        solar_derivation=snap.solar_derivation,
        kpis=snap.kpis,
        timestamps=ts_idx,
        load_kw=load_arr,
        solar_gen_kw=sol_gen,
        solar_direct_kw=sol_dir,
        solar_surplus_kw=np.maximum(np.float32(0.0), sol_gen - sol_dir),
        solar_export_kw=zeros,
        bess_charge_solar_kw=bess_chg,
        bess_charge_grid_kw=zeros,
        bess_charge_gen_kw=zeros,
        bess_discharge_kw=bess_dis,
        bess_soc_pct=soc_arr,
        bess_energy_kwh=bess_kwh,
        gen_output_kw=gen_out,
        gen_to_load_kw=gen_out,
        gen_to_bess_kw=zeros,
        gen_fuel_step=zeros,
        gen_running_mask=(gen_out > 0.05),
        grid_import_kw=grid_imp,
        unmet_overload_kw=unmet_arr,
        is_gap=is_gap_arr,
        solar_potential_kw=sol_pot,
        monthly_balance_df=snap.monthly_balance_df,
        financial_config=snap.financial_config,
        financial_kpis=snap.financial_kpis,
        monthly_cost_df=snap.monthly_cost_df,
        cashflow_15y_df=snap.cashflow_15y_df,
    )
