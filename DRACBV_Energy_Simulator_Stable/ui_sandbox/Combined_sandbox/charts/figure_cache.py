"""
Fingerprint-keyed Plotly figure cache and JSON serialization helpers for
Combined System Sandbox (`ui_sandbox/Combined_sandbox/charts/figure_cache.py`).

Includes cross-version Plotly 5.x <-> 6.x `bdata` normalization so figures cached
locally on Plotly 6.x never render as `0..N-1` index ramps on Plotly 5.x cloud
deployments, and separates lightweight summary figures (~25 KB total) from heavy
35,040-point timeseries figures to keep cloud RAM & `.dracscen` bundles small.
"""

import base64
from datetime import date, datetime
import hashlib
import json
import math
from typing import Any, Callable, Dict, Optional, Tuple
import numpy as np
import pandas as pd
import plotly.graph_objects as go
import plotly.io as pio

from ..combined_sandbox_engine import (
    CombinedScenarioSnapshot,
    CombinedSimulationResult,
    compute_standalone_solar_production_summary,
    compute_system_utilization_diagnostics,
)
from .bess_coverage_charts import create_battery_coverage_figure
from .dispatch_and_mix_charts import (
    DEFAULT_POWERFLOW_COLORS,
    create_combined_dispatch_soc_figure,
    create_component_utilization_bars_figure,
    create_solar_production_figure,
    create_supply_mix_pie_figure,
)
from .financial_overview_charts import (
    create_financial_cost_comparison_figure,
    create_financial_monthly_cashflow_figure,
    create_financial_tco_trajectory_figure,
    create_financial_waterfall_bridge_figure,
    create_monthly_grid_bill_progression_figure,
)
from .scenario_comparison_charts import create_ab_15y_tco_comparison_figure


FIGURE_CACHE_MAX_ENTRIES = 16

_BDATA_DTYPE_MAP: Dict[str, Any] = {
    "f4": "<f4",
    "f8": "<f8",
    "i1": "i1",
    "i2": "<i2",
    "i4": "<i4",
    "i8": "<i8",
    "u1": "u1",
    "u2": "<u2",
    "u4": "<u4",
    "u8": "<u8",
}


def _decode_bdata_obj(obj: Dict[str, Any]) -> Optional[list]:
    """Decodes a Plotly 6 binary-encoded `{dtype, bdata}` array dict into a plain Python list."""
    dtype_code = str(obj.get("dtype", ""))
    bdata_str = obj.get("bdata")
    np_dt = _BDATA_DTYPE_MAP.get(dtype_code)
    if np_dt is None or not isinstance(bdata_str, str):
        return None
    raw_bytes = base64.b64decode(bdata_str)
    arr = np.frombuffer(raw_bytes, dtype=np_dt)
    shape_str = obj.get("shape")
    if isinstance(shape_str, str) and shape_str.strip():
        try:
            dims = tuple(int(s.strip()) for s in shape_str.split(",") if s.strip())
            if dims:
                arr = arr.reshape(dims)
        except Exception:
            pass
    if np.issubdtype(arr.dtype, np.floating) and not np.all(np.isfinite(arr)):
        return [None if (isinstance(x, float) and not math.isfinite(x)) else x for x in arr.tolist()]
    return arr.tolist()


def _normalize_plotly_json_tree(obj: Any) -> Any:
    """
    Recursively converts Plotly 6 `bdata` dicts, NumPy arrays, and Pandas timestamps
    into plain JSON-safe lists/scalars compatible with both Plotly 5.x and 6.x.
    """
    if obj is None or isinstance(obj, (bool, int, str)):
        return obj
    if isinstance(obj, float):
        return None if not math.isfinite(obj) else obj
    if isinstance(obj, dict):
        if "bdata" in obj and "dtype" in obj:
            decoded = _decode_bdata_obj(obj)
            if decoded is not None:
                return _normalize_plotly_json_tree(decoded)
        return {str(k): _normalize_plotly_json_tree(v) for k, v in obj.items()}
    if isinstance(obj, np.ndarray):
        if np.issubdtype(obj.dtype, np.datetime64):
            return [ts.isoformat() if pd.notna(ts) else None for ts in pd.to_datetime(obj)]
        if np.issubdtype(obj.dtype, np.floating) and not np.all(np.isfinite(obj)):
            return [
                _normalize_plotly_json_tree(x)
                for x in obj.tolist()
            ]
        return obj.tolist()
    if isinstance(obj, pd.DatetimeIndex):
        return [ts.isoformat() if pd.notna(ts) else None for ts in obj]
    if isinstance(obj, (pd.Timestamp, datetime, date)):
        return obj.isoformat()
    if isinstance(obj, np.generic):
        py_val = obj.item()
        if isinstance(py_val, float) and not math.isfinite(py_val):
            return None
        return py_val
    if isinstance(obj, (list, tuple)):
        return [_normalize_plotly_json_tree(x) for x in obj]
    return obj


def _canonicalize_fp(obj: Any) -> Any:
    """Converts nested Python/NumPy values into deterministic JSON-serializable structures."""
    if obj is None or isinstance(obj, (bool, int, str)):
        return obj
    if isinstance(obj, float):
        return round(obj, 4)
    if isinstance(obj, dict):
        return [[str(k), _canonicalize_fp(v)] for k, v in sorted(obj.items(), key=lambda item: str(item[0]))]
    if isinstance(obj, (list, tuple)):
        return [_canonicalize_fp(x) for x in obj]
    if hasattr(obj, "item") and callable(getattr(obj, "item")):
        try:
            return _canonicalize_fp(obj.item())
        except Exception:
            pass
    return str(obj)


def make_figure_cache_key(chart_id: str, fp_parts: Any) -> str:
    """Builds a short, filename-safe deterministic cache key for `(chart_id, fp_parts)`."""
    payload = json.dumps(_canonicalize_fp(fp_parts), separators=(",", ":"), sort_keys=True)
    digest = hashlib.sha1(payload.encode("utf-8")).hexdigest()[:16]
    safe_id = "".join(ch if (ch.isalnum() or ch in ("_", "-")) else "_" for ch in str(chart_id))
    return f"{safe_id}__{digest}"


def get_or_build_figure(
    cache_dict: Optional[Dict[str, go.Figure]],
    chart_id: str,
    fp_parts: Any,
    builder_fn: Callable[[], go.Figure],
) -> go.Figure:
    """
    Returns a cached Plotly `go.Figure` matching `(chart_id, fp_parts)`, or builds,
    caches (with bounded FIFO eviction), and returns it on a cache miss.
    """
    key = make_figure_cache_key(chart_id, fp_parts)
    if isinstance(cache_dict, dict) and key in cache_dict:
        fig = cache_dict[key]
        if isinstance(fig, go.Figure):
            return fig

    fig = builder_fn()
    if isinstance(cache_dict, dict):
        if len(cache_dict) >= FIGURE_CACHE_MAX_ENTRIES and key not in cache_dict:
            oldest_key = next(iter(cache_dict))
            cache_dict.pop(oldest_key, None)
        cache_dict[key] = fig
    return fig


def build_financial_chart_fp(sim_res: CombinedSimulationResult) -> Tuple:
    """Returns a lightweight deterministic fingerprint for Sub-Tab 6 financial charts."""
    fk = getattr(sim_res, "financial_kpis", None)
    fc = getattr(sim_res, "financial_config", None)
    cfg = getattr(sim_res, "system_config", None)
    kpis = getattr(sim_res, "kpis", None)
    if fk is None:
        return ("no_fin",)
    return (
        round(float(getattr(kpis, "annual_consumption_kwh", 0.0)), 1),
        round(float(getattr(kpis, "new_grid_peak_kw", 0.0)), 2),
        round(float(getattr(cfg, "grid_limit_kw", 0.0)), 2),
        bool(getattr(cfg, "enable_solar", False)),
        bool(getattr(cfg, "enable_battery", False)),
        bool(getattr(cfg, "enable_generator", False)),
        str(getattr(fc, "currency_code", "EUR") or "EUR"),
        round(float(getattr(fk, "total_capex_eur", 0.0)), 2),
        round(float(getattr(fk, "baseline_total_opex_eur", 0.0)), 2),
        round(float(getattr(fk, "total_annual_opex_eur", 0.0)), 2),
        round(float(getattr(fk, "annual_savings_eur", 0.0)), 2),
        round(float(getattr(fk, "tco_15y_combined_eur", 0.0)), 2),
        round(float(getattr(fk, "npv_15y_eur", 0.0)), 2),
        round(float(getattr(fk, "solar_export_revenue_eur", 0.0)), 2),
    )


def build_snapshot_chart_sig(snap: Optional[CombinedScenarioSnapshot]) -> Optional[Tuple]:
    """Returns a compact fingerprint for a saved A/B scenario snapshot."""
    if snap is None:
        return None
    fk = getattr(snap, "financial_kpis", None)
    return (
        str(getattr(snap, "slot_id", "")),
        str(getattr(snap, "name", "")),
        str(getattr(snap, "created_at", "")),
        getattr(snap, "physical_fingerprint", ()),
        bool(getattr(getattr(snap, "system_config", None), "enable_financials", False)),
        round(float(getattr(fk, "tco_15y_combined_eur", 0.0)), 2) if fk is not None else None,
    )


def serialize_figure_cache_to_json_map(cache_dict: Dict[str, go.Figure]) -> Dict[str, str]:
    """
    Serializes cached Plotly `go.Figure` instances into `{cache_key: json_str}` using
    plain JSON arrays (never Plotly 6 `bdata` dicts) for Plotly 5.x/6.x portability.
    """
    out: Dict[str, str] = {}
    if not isinstance(cache_dict, dict):
        return out
    for key, fig in cache_dict.items():
        if isinstance(fig, go.Figure):
            try:
                clean_dict = _normalize_plotly_json_tree(fig.to_plotly_json())
                out[str(key)] = json.dumps(clean_dict, separators=(",", ":"))
            except Exception:
                continue
    return out


def deserialize_figure_cache_from_json_map(json_map: Dict[str, str]) -> Dict[str, go.Figure]:
    """
    Reconstructs `{cache_key: go.Figure}` from JSON strings stored in a scenario bundle,
    decoding any legacy Plotly 6 `bdata` payloads cleanly for Plotly 5.x environments.
    """
    restored: Dict[str, go.Figure] = {}
    if not isinstance(json_map, dict):
        return restored
    for key, raw_json in json_map.items():
        if not isinstance(raw_json, str) or not raw_json:
            continue
        try:
            raw_dict = json.loads(raw_json)
            clean_dict = _normalize_plotly_json_tree(raw_dict)
            fig = pio.from_json(json.dumps(clean_dict, separators=(",", ":")), skip_invalid=True)
            if isinstance(fig, go.Figure):
                restored[str(key)] = fig
        except Exception:
            continue
    return restored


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
