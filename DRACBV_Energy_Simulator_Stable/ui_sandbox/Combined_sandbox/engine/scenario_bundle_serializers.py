"""
Pure-Python JSON, DataFrame, Dataclass, and Snapshot Serializers
for `.dracscen` Scenario Bundles (`engine/scenario_bundle_serializers.py`).

Strictly Streamlit-free and pickle-free.
"""

from __future__ import annotations

from dataclasses import fields, is_dataclass
from datetime import datetime
import json
import os
import re
from typing import Any, Dict, List, Optional
import zipfile
import numpy as np
import pandas as pd

from .bess_coverage_tradeoff import (
    BatteryCoverageCurveResult,
    BatteryCoveragePoint,
)
from .models_and_presets import (
    CombinedFinancialConfig,
    CombinedFinancialKPIs,
    CombinedScenarioSnapshot,
    CombinedSystemConfig,
    CombinedTechnicalKPIs,
    DualBatterySizingResult,
    InteractionRulesConfig,
    SolarDerivationInfo,
    SystemUtilizationDiagnostics,
)


def _json_safe(val: Any) -> Any:
    """Recursively converts NumPy/Pandas scalars into pure JSON-serializable Python types."""
    if val is None or isinstance(val, (bool, str, int)):
        return val
    if isinstance(val, float):
        return None if (np.isnan(val) or np.isinf(val)) else val
    if isinstance(val, np.bool_):
        return bool(val)
    if isinstance(val, np.integer):
        return int(val)
    if isinstance(val, np.floating):
        f_val = float(val)
        return None if (np.isnan(f_val) or np.isinf(f_val)) else f_val
    if isinstance(val, (pd.Timestamp, datetime)):
        return val.isoformat()
    if isinstance(val, np.ndarray):
        return [_json_safe(x) for x in val.tolist()]
    if isinstance(val, (list, tuple)):
        return [_json_safe(x) for x in val]
    if isinstance(val, dict):
        return {str(k): _json_safe(v) for k, v in val.items()}
    return str(val)


def _dataclass_to_dict(obj: Any) -> Dict[str, Any]:
    """Serializes a dataclass instance cleanly without including DataFrames or arrays."""
    if obj is None or not is_dataclass(obj):
        return {}
    out: Dict[str, Any] = {}
    for f in fields(obj):
        v = getattr(obj, f.name)
        if isinstance(v, (pd.DataFrame, np.ndarray, pd.DatetimeIndex)):
            continue
        out[f.name] = _json_safe(v)
    return out


def _dataclass_from_dict(cls: Any, data: Optional[Dict[str, Any]]) -> Any:
    """Reconstructs a dataclass from a dict, tolerating missing or extra keys."""
    if not isinstance(data, dict):
        return cls()
    valid_names = {f.name for f in fields(cls)}
    kwargs = {k: v for k, v in data.items() if k in valid_names}
    return cls(**kwargs)


def _df_to_payload(df: Optional[pd.DataFrame]) -> Dict[str, Any]:
    """Serializes a DataFrame to a compact JSON-safe dict preserving columns and timestamps."""
    if df is None or not isinstance(df, pd.DataFrame) or df.empty:
        return {"columns": list(df.columns) if isinstance(df, pd.DataFrame) else [], "rows": [], "ts_cols": []}
    ts_cols = [c for c in df.columns if pd.api.types.is_datetime64_any_dtype(df[c])]
    rows = []
    for rec in df.to_dict(orient="records"):
        rows.append([_json_safe(rec[c]) for c in df.columns])
    return {
        "columns": [str(c) for c in df.columns],
        "rows": rows,
        "ts_cols": [str(c) for c in ts_cols],
    }


def _df_from_payload(payload: Optional[Dict[str, Any]]) -> pd.DataFrame:
    """Restores a DataFrame serialized by `_df_to_payload`."""
    if not isinstance(payload, dict):
        return pd.DataFrame()
    cols = payload.get("columns", [])
    rows = payload.get("rows", [])
    ts_cols = set(payload.get("ts_cols", []))
    df = pd.DataFrame(rows, columns=cols)
    for tc in ts_cols:
        if tc in df.columns:
            df[tc] = pd.to_datetime(df[tc], errors="coerce")
    return df


def _dual_bess_to_dict(res: Optional[DualBatterySizingResult]) -> Optional[Dict[str, Any]]:
    if res is None:
        return None
    d = _dataclass_to_dict(res)
    d["bottleneck_table_df"] = _df_to_payload(res.bottleneck_table_df)
    return d


def _dual_bess_from_dict(data: Optional[Dict[str, Any]]) -> Optional[DualBatterySizingResult]:
    if not isinstance(data, dict):
        return None
    d = dict(data)
    df_p = d.pop("bottleneck_table_df", None)
    obj = _dataclass_from_dict(DualBatterySizingResult, d)
    obj.bottleneck_table_df = _df_from_payload(df_p)
    return obj


def _cov_curve_to_dict(res: Optional[BatteryCoverageCurveResult]) -> Optional[Dict[str, Any]]:
    if res is None:
        return None
    return {
        "has_exceedance": bool(res.has_exceedance),
        "mode_label": str(res.mode_label),
        "fixed_power_kw": float(res.fixed_power_kw),
        "full_100_gross_kwh": float(res.full_100_gross_kwh),
        "total_overload_kwh": float(res.total_overload_kwh),
        "total_overload_hours": float(res.total_overload_hours),
        "sweet_spot_coverage_pct": float(res.sweet_spot_coverage_pct),
        "points": [_dataclass_to_dict(pt) for pt in (res.points or [])],
        "summary_table_df": _df_to_payload(res.summary_table_df),
    }


def _cov_curve_from_dict(data: Optional[Dict[str, Any]]) -> Optional[BatteryCoverageCurveResult]:
    if not isinstance(data, dict):
        return None
    pts = [_dataclass_from_dict(BatteryCoveragePoint, p) for p in data.get("points", [])]
    return BatteryCoverageCurveResult(
        has_exceedance=bool(data.get("has_exceedance", False)),
        mode_label=str(data.get("mode_label", "")),
        fixed_power_kw=float(data.get("fixed_power_kw", 0.0)),
        full_100_gross_kwh=float(data.get("full_100_gross_kwh", 0.0)),
        total_overload_kwh=float(data.get("total_overload_kwh", 0.0)),
        total_overload_hours=float(data.get("total_overload_hours", 0.0)),
        sweet_spot_coverage_pct=float(data.get("sweet_spot_coverage_pct", 90.0)),
        points=pts,
        summary_table_df=_df_from_payload(data.get("summary_table_df")),
    )


def _snapshot_to_dict(
    snap: CombinedScenarioSnapshot,
    npz_arrays: Dict[str, np.ndarray],
) -> Dict[str, Any]:
    """Serializes `CombinedScenarioSnapshot`, storing quantized non-zero float32 vectors in `npz_arrays`."""
    sid = str(snap.slot_id)
    prefix = f"snap_{sid}_"
    zero_vec_keys: List[str] = []
    n_steps = 35040
    for attr_name in ("grid_import_kw_f32", "bess_soc_pct_f32", "unmet_overload_kw_f32"):
        vec = getattr(snap, attr_name, None)
        if vec is not None:
            arr = np.round(np.asarray(vec, dtype=np.float32), 2)
            n_steps = len(arr)
            if np.any(arr != 0.0):
                npz_arrays[prefix + attr_name] = arr
            else:
                zero_vec_keys.append(attr_name)

    dispatch_keys: List[str] = []
    zero_dispatch_keys: List[str] = []
    if isinstance(snap.dispatch_f32_dict, dict):
        for dk, dv in snap.dispatch_f32_dict.items():
            if dv is not None:
                arr = np.round(np.asarray(dv, dtype=np.float32), 2)
                n_steps = len(arr)
                if np.any(arr != 0.0):
                    npz_arrays[prefix + "disp_" + dk] = arr
                    dispatch_keys.append(str(dk))
                else:
                    zero_dispatch_keys.append(str(dk))

    return {
        "slot_id": sid,
        "name": str(snap.name),
        "created_at": str(snap.created_at),
        "n_steps": int(n_steps),
        "load_fingerprint": list(snap.load_fingerprint),
        "baseline_tariff_fingerprint": _json_safe(list(snap.baseline_tariff_fingerprint)),
        "physical_fingerprint": _json_safe(list(snap.physical_fingerprint)),
        "system_config": _dataclass_to_dict(snap.system_config),
        "rules_config": _dataclass_to_dict(snap.rules_config),
        "financial_config": _dataclass_to_dict(snap.financial_config),
        "solar_derivation": _dataclass_to_dict(snap.solar_derivation),
        "kpis": _dataclass_to_dict(snap.kpis),
        "financial_kpis": _dataclass_to_dict(snap.financial_kpis),
        "utilization_diagnostics": _dataclass_to_dict(snap.utilization_diagnostics),
        "monthly_balance_df": _df_to_payload(snap.monthly_balance_df),
        "monthly_cost_df": _df_to_payload(snap.monthly_cost_df),
        "cashflow_15y_df": _df_to_payload(snap.cashflow_15y_df),
        "dispatch_keys": dispatch_keys,
        "zero_dispatch_keys": zero_dispatch_keys,
        "zero_vec_keys": zero_vec_keys,
    }


def _snapshot_from_dict(
    data: Dict[str, Any],
    npz_data: Any,
) -> CombinedScenarioSnapshot:
    """Reconstructs `CombinedScenarioSnapshot` from JSON payload and NPZ arrays."""
    sid = str(data.get("slot_id", "A"))
    prefix = f"snap_{sid}_"
    npz_files = set(getattr(npz_data, "files", []))
    n_steps = int(data.get("n_steps", 35040) or 35040)
    zero_vecs = set(data.get("zero_vec_keys", []))

    def _get_f32(suffix: str) -> Optional[np.ndarray]:
        k = prefix + suffix
        if k in npz_files:
            return np.asarray(npz_data[k], dtype=np.float32).copy()
        if suffix in zero_vecs:
            return np.zeros(n_steps, dtype=np.float32)
        return None

    disp_dict: Dict[str, np.ndarray] = {}
    for dk in data.get("dispatch_keys", []):
        k = prefix + "disp_" + str(dk)
        if k in npz_files:
            disp_dict[str(dk)] = np.asarray(npz_data[k], dtype=np.float32).copy()
    for zdk in data.get("zero_dispatch_keys", []):
        disp_dict[str(zdk)] = np.zeros(n_steps, dtype=np.float32)

    return CombinedScenarioSnapshot(
        slot_id=sid,
        name=str(data.get("name", f"Scenario {sid}")),
        created_at=str(data.get("created_at", "")),
        load_fingerprint=tuple(data.get("load_fingerprint", ())),
        baseline_tariff_fingerprint=tuple(data.get("baseline_tariff_fingerprint", ())),
        physical_fingerprint=tuple(data.get("physical_fingerprint", ())),
        system_config=_dataclass_from_dict(CombinedSystemConfig, data.get("system_config")),
        rules_config=_dataclass_from_dict(InteractionRulesConfig, data.get("rules_config")),
        financial_config=_dataclass_from_dict(CombinedFinancialConfig, data.get("financial_config")),
        solar_derivation=_dataclass_from_dict(SolarDerivationInfo, data.get("solar_derivation")),
        kpis=_dataclass_from_dict(CombinedTechnicalKPIs, data.get("kpis")),
        financial_kpis=_dataclass_from_dict(CombinedFinancialKPIs, data.get("financial_kpis")),
        utilization_diagnostics=_dataclass_from_dict(SystemUtilizationDiagnostics, data.get("utilization_diagnostics")),
        monthly_balance_df=_df_from_payload(data.get("monthly_balance_df")),
        monthly_cost_df=_df_from_payload(data.get("monthly_cost_df")),
        cashflow_15y_df=_df_from_payload(data.get("cashflow_15y_df")),
        grid_import_kw_f32=_get_f32("grid_import_kw_f32"),
        bess_soc_pct_f32=_get_f32("bess_soc_pct_f32"),
        unmet_overload_kw_f32=_get_f32("unmet_overload_kw_f32"),
        dispatch_f32_dict=disp_dict if disp_dict else None,
    )


SCENARIO_BUNDLE_FORMAT = "drac_combined_scenario_bundle"
SCENARIO_BUNDLE_VERSION = "1.0"
SCENARIO_FILE_EXT = ".dracscen"
DEFAULT_SAVED_SCENARIOS_DIR = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "saved_scenarios",
)


def sanitize_scenario_filename(name: str) -> str:
    """Converts a human scenario name into a safe `.dracscen` filename."""
    clean = re.sub(r"[^a-zA-Z0-9._-]+", "_", (name or "").strip()).strip("._-")
    if not clean:
        clean = "combined_scenario"
    if not clean.lower().endswith(SCENARIO_FILE_EXT):
        clean += SCENARIO_FILE_EXT
    return clean


def list_library_scenarios(library_dir: Optional[str] = None) -> List[Dict[str, Any]]:
    """Lists saved `.dracscen` files by reading only `manifest.json` from each archive."""
    target_dir = library_dir or DEFAULT_SAVED_SCENARIOS_DIR
    if not os.path.isdir(target_dir):
        return []
    entries: List[Dict[str, Any]] = []
    for fname in os.listdir(target_dir):
        if not fname.lower().endswith(SCENARIO_FILE_EXT):
            continue
        fpath = os.path.join(target_dir, fname)
        if not os.path.isfile(fpath):
            continue
        meta: Dict[str, Any] = {}
        try:
            with zipfile.ZipFile(fpath, mode="r") as zf:
                if "manifest.json" in zf.namelist():
                    meta = json.loads(zf.read("manifest.json").decode("utf-8"))
        except Exception:
            continue
        entries.append(
            {
                "filename": fname,
                "path": fpath,
                "name": str(meta.get("scenario_name") or os.path.splitext(fname)[0]),
                "created_at": str(meta.get("created_at") or ""),
                "load_label": str(meta.get("load_label") or ""),
                "size_kb": round(os.path.getsize(fpath) / 1024.0, 1),
                "mtime": os.path.getmtime(fpath),
            }
        )
    entries.sort(key=lambda item: (item["created_at"], item["mtime"]), reverse=True)
    return entries


def save_bundle_to_library(
    bundle_bytes: bytes,
    scenario_name: str,
    library_dir: Optional[str] = None,
) -> str:
    """Writes `.dracscen` bundle bytes into `library_dir` and returns the saved filename."""
    target_dir = library_dir or DEFAULT_SAVED_SCENARIOS_DIR
    os.makedirs(target_dir, exist_ok=True)
    fname = sanitize_scenario_filename(scenario_name)
    fpath = os.path.join(target_dir, fname)
    with open(fpath, "wb") as handle:
        handle.write(bundle_bytes)
    return fname


def load_bundle_from_library(filename: str, library_dir: Optional[str] = None) -> bytes:
    """Reads `.dracscen` bytes for `filename` safely from `library_dir`."""
    target_dir = os.path.abspath(library_dir or DEFAULT_SAVED_SCENARIOS_DIR)
    safe_name = os.path.basename(filename)
    fpath = os.path.abspath(os.path.join(target_dir, safe_name))
    if os.path.commonpath([target_dir, fpath]) != target_dir or not os.path.isfile(fpath):
        raise FileNotFoundError(f"Saved scenario not found: {safe_name}")
    with open(fpath, "rb") as handle:
        return handle.read()


def delete_bundle_from_library(filename: str, library_dir: Optional[str] = None) -> bool:
    """Deletes `filename` from `library_dir`; returns True if deleted."""
    target_dir = os.path.abspath(library_dir or DEFAULT_SAVED_SCENARIOS_DIR)
    safe_name = os.path.basename(filename)
    fpath = os.path.abspath(os.path.join(target_dir, safe_name))
    if os.path.commonpath([target_dir, fpath]) == target_dir and os.path.isfile(fpath):
        os.remove(fpath)
        return True
    return False
