"""
Backward-compatibility shim for `engine/solar_and_sizing.py`.
Canonical definitions now live in `ui_sandbox/Combined_sandbox/simulation/{solar,battery,generator}/`.
"""

from ..simulation.solar.profile import (  # noqa: F401
    _UNIT_SOLAR_CACHE,
    get_unit_solar_generation_profile,
    slice_unit_solar_to_timestamps,
)
from ..simulation.solar.sizing import derive_solar_sizing_and_formula  # noqa: F401
from ..simulation.battery.overload import (  # noqa: F401
    determine_smart_modular_units,
    _longest_true_run_steps,
    compute_overload_reference,
    _cluster_deficit_kernel,
    _evaluate_bess_criteria_for_profile,
)
from ..simulation.battery.bottlenecks import (  # noqa: F401
    build_bess_bottleneck_table_df,
    refresh_bottleneck_table_configured_status,
)
from ..simulation.battery.sizing import compute_dual_battery_sizing  # noqa: F401
from ..simulation.generator.sizing import (  # noqa: F401
    compute_dual_generator_sizing,
    derive_quick_sizing,
)
