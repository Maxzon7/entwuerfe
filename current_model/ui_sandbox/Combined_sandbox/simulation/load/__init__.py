"""
Load quality diagnosis, gap repair, and full-year extension subpackage.
"""

from .diagnosis import (
    _find_contiguous_runs,
    _classify_gap_category,
    _is_probable_dst_spring_gap,
    _compute_slot_medians,
    diagnose_load_profile,
)
from .repair import (
    _impute_linear_micro_gaps,
    _impute_bidirectional_stitching,
    _evaluate_repair_accuracy,
)
from .extension import (
    _rebuild_load_series_with_metadata,
    _extend_weekly_tiling,
    _calibrate_monthly_bill_energy,
    compute_tiled_monthly_kwh_defaults,
    apply_load_repair_and_extension,
    format_load_quality_summary_text,
)

__all__ = [
    "diagnose_load_profile",
    "compute_tiled_monthly_kwh_defaults",
    "apply_load_repair_and_extension",
    "format_load_quality_summary_text",
]
