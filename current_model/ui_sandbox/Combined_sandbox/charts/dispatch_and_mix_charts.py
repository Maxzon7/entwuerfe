"""
Backward-compatibility shim for `charts/dispatch_and_mix_charts.py`.
Canonical implementations live in `dispatch_main.py`, `mix_and_utilization.py`,
`solar_production.py`, `overlay_geometry.py`, and `load_repair_charts.py`.
"""

from .dispatch_main import (
    compute_focus_range_for_timestamps,
    create_combined_dispatch_soc_figure,
)
from .load_repair_charts import (
    _resolve_window_slice,
    create_consumption_baseline_figure,
    create_load_repair_preview_figure,
)
from .mix_and_utilization import (
    create_component_utilization_bars_figure,
    create_supply_mix_pie_figure,
)
from .overlay_geometry import DEFAULT_POWERFLOW_COLORS, _mask_gap_for_webgl_fill
from .solar_production import create_solar_production_figure
