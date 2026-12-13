"""
Fingerprint-keyed Plotly figure cache core, bounded FIFO cache, and Plotly 5.x/6.x JSON
portability normalizers (`ui_sandbox/Combined_sandbox/charts/cache_core.py`).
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

from ..domain.models import CombinedScenarioSnapshot, CombinedSimulationResult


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
