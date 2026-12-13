"""
Centralized Streamlit session-state layer (`ui_sandbox/Combined_sandbox/state/`):
defaults, load-series accessors, fingerprints, and module quick-sizing callbacks.
"""

from .defaults import _init_session_defaults
from .fingerprints import _load_fingerprint, _physical_sys_tuple, _rules_tuple
from .load_state import (
    _create_empty_load_series_2025,
    _extract_active_simulation_arrays,
    _get_active_load_series,
    _get_raw_load_series,
    _sync_shared_load_series,
    normalize_date_range_input,
)
from .quick_actions import (
    _activate_module_callback,
    _apply_bess_quick_size,
    _apply_gen_quick_size,
    _apply_solar_quick_share,
    compute_synced_solar_pair,
    compute_synced_solar_triple,
)

__all__ = [
    "compute_synced_solar_triple",
    "compute_synced_solar_pair",
    "normalize_date_range_input",
]
