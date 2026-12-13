"""
Backward-compatibility shim for `engine/tariff_presets.py`.
Canonical definitions now live in `ui_sandbox/Combined_sandbox/domain/presets/`.
"""

from ..domain.presets.tariff_data import (  # noqa: F401
    UTILITY_DSO_PRESETS,
    UTILITY_SUPPLIER_PRESETS,
    UTILITY_METERING_PRESETS,
    _PRESET_KEY_ALIASES,
)
from ..domain.presets.tariff_helpers import (  # noqa: F401
    get_dso_preset_options,
    get_supplier_preset_options,
    get_metering_preset_options,
    scale_eur_hardware_defaults_to_currency,
    apply_utility_tariff_presets,
    sync_financial_config_from_status_quo,
    build_financial_summary_table_df,
)
