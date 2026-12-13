"""
Scenario snapshot capture, recalculation on updated load, and quick A/B preset builders
(`ui_sandbox/Combined_sandbox/scenarios/snapshots.py`).
"""

import copy
from datetime import datetime
from typing import Any, List, Optional, Sequence, Tuple
import numpy as np
import pandas as pd

from ..domain.formatting import curr_prefix, fmt_curr
from ..domain.models import (
    CombinedFinancialConfig,
    CombinedScenarioSnapshot,
    CombinedSimulationResult,
    CombinedSystemConfig,
    InteractionRulesConfig,
)
from ..simulation.analysis.mix_sizing import compute_coordinated_mix_sizing
from ..simulation.analysis.utilization import compute_system_utilization_diagnostics
from ..simulation.dispatch.orchestrator import simulate_combined_system_dispatch
from ..simulation.finance.evaluator import evaluate_combined_financials
from ..simulation.solar.profile import get_unit_solar_generation_profile
from .fingerprints import (
    build_baseline_tariff_fingerprint,
    build_load_fingerprint_from_series,
    build_physical_snapshot_fingerprint,
    sync_baseline_tariff_fields,
)


SCENARIO_COMPARISON_PALETTE: Tuple[str, ...] = (
    "#38BDF8",
    "#10B981",
    "#F59E0B",
    "#A855F7",
    "#EC4899",
    "#06B6D4",
)


def _curr_sym(currency_code: str = "EUR") -> str:
    """Returns compact currency symbol for unit-rate formatting (€, $, or ISO code)."""
    return curr_prefix(currency_code)


def normalize_scenario_list(
    snap_a: Optional[CombinedScenarioSnapshot] = None,
    snap_b: Optional[CombinedScenarioSnapshot] = None,
    scenarios: Optional[Sequence[CombinedScenarioSnapshot]] = None,
) -> List[CombinedScenarioSnapshot]:
    """
    Normalizes either pairwise `(snap_a, snap_b)` or an arbitrary `1..N` sequence
    of `CombinedScenarioSnapshot` objects into a clean ordered list for charts/tables.
    """
    if scenarios is not None:
        return [s for s in scenarios if s is not None]
    return [s for s in (snap_a, snap_b) if s is not None]


def format_currency_value(
    val: float,
    currency_code: str = "EUR",
    signed: bool = False,
    decimals: int = 0,
) -> str:
    """Formats a monetary value with currency prefix for plain text, DataFrames, and Excel cells."""
    return fmt_curr(val, currency_code=currency_code, decimals=decimals, signed=signed)


def capture_scenario_snapshot(
    sim_res: CombinedSimulationResult,
    fin_cfg: CombinedFinancialConfig,
    slot_id: str,
    custom_name: str,
    load_fp: Tuple[int, float, float],
    physical_fp: Optional[Tuple] = None,
) -> CombinedScenarioSnapshot:
    """
    Captures a lightweight (< 50 KB) snapshot from `sim_res` and `fin_cfg`.

    Guarantees Lazy-Financials evaluation on a shallow copy of `sim_res` if `financial_kpis`
    is None or stale, without mutating the caller's live `sim_res` or duplicating 35,040-step arrays.
    """
    sys_copy = copy.deepcopy(sim_res.system_config)
    rules_copy = copy.deepcopy(sim_res.rules_config)
    fin_copy = copy.deepcopy(fin_cfg)
    for k, v in CombinedFinancialConfig().__dict__.items():
        if not hasattr(fin_copy, k):
            setattr(fin_copy, k, v)

    needs_fin_eval = (
        sim_res.financial_kpis is None
        or sim_res.financial_config is None
        or sim_res.financial_config != fin_copy
        or sim_res.monthly_cost_df is None
        or sim_res.monthly_cost_df.empty
        or sim_res.cashflow_15y_df is None
        or sim_res.cashflow_15y_df.empty
    )

    sim_eval = copy.copy(sim_res)
    if needs_fin_eval:
        sim_eval.system_config = sys_copy
        sim_eval.rules_config = rules_copy
        evaluate_combined_financials(sim_eval, fin_copy)

    util_diag = compute_system_utilization_diagnostics(sim_eval)
    eff_name = (custom_name or "").strip() or f"Scenario {slot_id}"
    eff_phys_fp = (
        physical_fp
        if physical_fp is not None
        else build_physical_snapshot_fingerprint(sys_copy, rules_copy)
    )

    return CombinedScenarioSnapshot(
        slot_id=str(slot_id),
        name=eff_name,
        created_at=datetime.now().strftime("%Y-%m-%d %H:%M"),
        load_fingerprint=tuple(load_fp),
        baseline_tariff_fingerprint=build_baseline_tariff_fingerprint(fin_copy),
        physical_fingerprint=eff_phys_fp,
        system_config=sys_copy,
        rules_config=rules_copy,
        financial_config=fin_copy,
        solar_derivation=copy.deepcopy(sim_eval.solar_derivation),
        kpis=copy.deepcopy(sim_eval.kpis),
        financial_kpis=copy.deepcopy(sim_eval.financial_kpis),
        utilization_diagnostics=copy.deepcopy(util_diag),
        monthly_balance_df=(
            sim_eval.monthly_balance_df.copy()
            if sim_eval.monthly_balance_df is not None
            else pd.DataFrame()
        ),
        monthly_cost_df=(
            sim_eval.monthly_cost_df.copy()
            if sim_eval.monthly_cost_df is not None
            else pd.DataFrame()
        ),
        cashflow_15y_df=(
            sim_eval.cashflow_15y_df.copy()
            if sim_eval.cashflow_15y_df is not None
            else pd.DataFrame()
        ),
        grid_import_kw_f32=np.asarray(sim_eval.grid_import_kw, dtype=np.float32).copy() if getattr(sim_eval, "grid_import_kw", None) is not None else None,
        bess_soc_pct_f32=np.asarray(sim_eval.bess_soc_pct, dtype=np.float32).copy() if getattr(sim_eval, "bess_soc_pct", None) is not None else None,
        unmet_overload_kw_f32=np.asarray(sim_eval.unmet_overload_kw, dtype=np.float32).copy() if getattr(sim_eval, "unmet_overload_kw", None) is not None else None,
        dispatch_f32_dict={
            k_arr: np.asarray(val_arr, dtype=np.float32).copy()
            for k_arr, val_arr in (
                ("solar_gen_kw", getattr(sim_eval, "solar_gen_kw", None)),
                ("solar_direct_kw", getattr(sim_eval, "solar_direct_kw", None)),
                ("solar_potential_kw", getattr(sim_eval, "solar_potential_kw", None)),
                ("bess_discharge_kw", getattr(sim_eval, "bess_discharge_kw", None)),
                ("gen_output_kw", getattr(sim_eval, "gen_output_kw", None)),
                (
                    "bess_charge_total_kw",
                    (np.asarray(sim_eval.bess_charge_solar_kw, dtype=np.float32) + np.asarray(sim_eval.bess_charge_grid_kw, dtype=np.float32) + np.asarray(sim_eval.bess_charge_gen_kw, dtype=np.float32))
                    if getattr(sim_eval, "bess_charge_solar_kw", None) is not None else None,
                ),
            )
            if val_arr is not None
        },
    )


def recalculate_snapshot_on_active_load(
    snapshot: CombinedScenarioSnapshot,
    load_series: Any,
    active_fin_cfg: Optional[CombinedFinancialConfig] = None,
) -> CombinedScenarioSnapshot:
    """
    Re-simulates an existing snapshot on an updated 35,040-step load profile and optionally
    synchronizes the baseline electricity tariff & currency from `active_fin_cfg`.
    """
    sys_cfg = copy.deepcopy(snapshot.system_config)
    rules_cfg = copy.deepcopy(snapshot.rules_config)
    fin_cfg = (
        sync_baseline_tariff_fields(snapshot.financial_config, active_fin_cfg)
        if active_fin_cfg is not None
        else copy.deepcopy(snapshot.financial_config)
    )

    sim_res = simulate_combined_system_dispatch(
        load_kw=load_series.power_kw,
        timestamps=load_series.timestamps,
        system_cfg=sys_cfg,
        rules_cfg=rules_cfg,
        is_gap=getattr(load_series, "is_gap", None),
    )
    load_fp = build_load_fingerprint_from_series(load_series)
    return capture_scenario_snapshot(
        sim_res=sim_res,
        fin_cfg=fin_cfg,
        slot_id=snapshot.slot_id,
        custom_name=snapshot.name,
        load_fp=load_fp,
        physical_fp=build_physical_snapshot_fingerprint(sys_cfg, rules_cfg),
    )


def generate_quick_ab_preset_snapshots(
    load_series: Any,
    base_sys_cfg: CombinedSystemConfig,
    base_rules_cfg: InteractionRulesConfig,
    fin_cfg: CombinedFinancialConfig,
) -> Tuple[CombinedScenarioSnapshot, CombinedScenarioSnapshot]:
    """
    Automatically sizes, simulates, and snapshots a turnkey A/B comparison pair on the
    active load profile, grid limit, rules, and solar configuration:
      - Slot A: `pure_battery_100` (100% Battery - Zero Overload)
      - Slot B: `hybrid_2h` (Compact 2h Battery + Generator Backup)
    """
    load_fp = build_load_fingerprint_from_series(load_series)
    ann_kwh = float(getattr(load_series, "total_energy_kwh", 0.0))

    solar_enabled = bool(base_sys_cfg.enable_solar)
    if solar_enabled:
        if base_sys_cfg.solar_sizing_method == "target_share_pct":
            solar_share_pct = float(base_sys_cfg.target_consumption_share_pct)
        else:
            azim = 180.0 if float(base_sys_cfg.latitude) >= 0.0 else 0.0
            _, spec_y, _ = get_unit_solar_generation_profile(
                latitude=float(base_sys_cfg.latitude),
                longitude=float(base_sys_cfg.longitude),
                tilt_deg=float(base_sys_cfg.tilt_deg),
                azimuth_deg=azim,
                dc_ac_ratio=float(base_sys_cfg.dc_ac_ratio),
                weather_mode=str(getattr(base_sys_cfg, "solar_weather_mode", "single_year")),
                selected_year=int(getattr(base_sys_cfg, "solar_weather_year", 2025)),
                technology_preset=str(getattr(base_sys_cfg, "solar_technology", "TOPCon") or "TOPCon"),
                temp_coefficient_pct_c=getattr(base_sys_cfg, "solar_temp_coeff_pct_c", None),
            )
            eff_factor = float(np.clip(base_sys_cfg.inverter_efficiency_pct, 80.0, 100.0)) / 98.0
            eff_kwp = (
                (max(1, int(getattr(base_sys_cfg, "solar_panel_count", 333))) * float(base_sys_cfg.panel_wp) / 1000.0)
                if base_sys_cfg.solar_sizing_method == "panel_count"
                else float(base_sys_cfg.solar_kwp)
            )
            solar_share_pct = (
                (eff_kwp * max(100.0, spec_y) * eff_factor / max(1.0, ann_kwh)) * 100.0
                if ann_kwh > 0.0
                else float(base_sys_cfg.target_consumption_share_pct)
            )
    else:
        solar_share_pct = 0.0

    def _build_slot(slot_id: str, strategy_key: str, slot_name: str, gen_cover: bool) -> CombinedScenarioSnapshot:
        rec = compute_coordinated_mix_sizing(
            load_kw=load_series.power_kw,
            system_cfg=base_sys_cfg,
            rules_cfg=base_rules_cfg,
            strategy_key=strategy_key,
            target_grid_limit_kw=float(base_sys_cfg.grid_limit_kw),
            solar_share_pct=solar_share_pct,
            solar_enabled=solar_enabled,
            bess_duration_hours=2.0,
            gen_cover_remaining_peaks=gen_cover,
            is_gap=getattr(load_series, "is_gap", None),
        )
        cfg = copy.deepcopy(base_sys_cfg)
        cfg.enable_grid = True
        cfg.grid_limit_kw = float(rec.grid_limit_kw)
        cfg.enable_solar = bool(rec.solar_enabled)
        if cfg.enable_solar and base_sys_cfg.solar_sizing_method == "direct_kwp":
            cfg.solar_sizing_method = "direct_kwp"
            cfg.solar_kwp = float(base_sys_cfg.solar_kwp)
        elif cfg.enable_solar:
            cfg.solar_sizing_method = "target_share_pct"
            cfg.target_consumption_share_pct = float(rec.solar_share_pct)
            cfg.solar_kwp = float(rec.solar_kwp)
        cfg.enable_battery = bool(rec.battery_enabled)
        cfg.battery_capacity_kwh = float(rec.battery_capacity_kwh) if rec.battery_enabled else 0.0
        cfg.battery_power_kw = float(rec.battery_power_kw) if rec.battery_enabled else 0.0
        cfg.enable_generator = bool(rec.generator_enabled)
        cfg.generator_rated_kw = float(rec.generator_rated_kw) if rec.generator_enabled else 0.0

        rules_copy = copy.deepcopy(base_rules_cfg)
        sim_out = simulate_combined_system_dispatch(
            load_kw=load_series.power_kw,
            timestamps=load_series.timestamps,
            system_cfg=cfg,
            rules_cfg=rules_copy,
            is_gap=getattr(load_series, "is_gap", None),
        )
        return capture_scenario_snapshot(
            sim_res=sim_out,
            fin_cfg=fin_cfg,
            slot_id=slot_id,
            custom_name=slot_name,
            load_fp=load_fp,
            physical_fp=build_physical_snapshot_fingerprint(cfg, rules_copy),
        )

    snap_a = _build_slot(
        slot_id="A",
        strategy_key="pure_battery_100",
        slot_name="Scenario A: 100% Battery (Zero Overload)",
        gen_cover=False,
    )
    snap_b = _build_slot(
        slot_id="B",
        strategy_key="hybrid_2h",
        slot_name="Scenario B: Compact 2h Battery + Generator",
        gen_cover=True,
    )
    return snap_a, snap_b
