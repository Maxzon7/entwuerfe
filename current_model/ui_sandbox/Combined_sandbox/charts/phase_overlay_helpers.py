"""
Backward-compatibility shim for `charts/phase_overlay_helpers.py`.
Canonical implementations live in `overlay_geometry.py` and `overlay_labels.py`.
"""

from .overlay_geometry import (
    DEFAULT_POWERFLOW_COLORS,
    _hex_to_rgba,
    _mask_gap_for_webgl_fill,
    _resolve_colors,
    build_grid_excess_above_limit_band,
    build_grid_import_excess_hover_suffix,
    compact_dispatch_arrays_for_chart,
    resolve_dispatch_focus_window,
    slice_hover_text,
    trim_and_compact_gap_series,
)
from .overlay_labels import (
    _make_phase_text_trace,
    build_bess_phase_label_traces,
    build_grid_excess_label_traces,
    build_solar_direct_label_traces,
    build_solar_production_label_traces,
)
