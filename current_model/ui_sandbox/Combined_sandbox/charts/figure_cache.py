"""
Backward-compatibility shim for `charts/figure_cache.py`.
Canonical implementations live in `cache_core.py` and `cache_prebuild.py`.
"""

from .cache_core import (
    FIGURE_CACHE_MAX_ENTRIES,
    _BDATA_DTYPE_MAP,
    _canonicalize_fp,
    _decode_bdata_obj,
    _normalize_plotly_json_tree,
    build_financial_chart_fp,
    build_snapshot_chart_sig,
    deserialize_figure_cache_from_json_map,
    get_or_build_figure,
    make_figure_cache_key,
    serialize_figure_cache_to_json_map,
)
from .cache_prebuild import prebuild_scenario_figures
