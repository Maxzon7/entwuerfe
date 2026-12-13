"""
Backward-compatibility shim for `engine/load_repair_and_extension.py`.
Canonical models live in `domain/models/load.py` and logic in `simulation/load/`.
"""

from ..domain.models.load import (
    EXTENSION_METHOD_OPTIONS,
    GAP_METHOD_OPTIONS,
    PROV_EXTRAPOLATED_BILL_CALIBRATED,
    PROV_EXTRAPOLATED_TILED,
    PROV_GAP_UNFILLED,
    PROV_LINEAR_IMPUTED,
    PROV_MEASURED,
    PROV_STITCHED,
    STEP_HOURS,
    STEPS_PER_DAY,
    STEPS_PER_WEEK,
    GapInterval,
    LoadQualityDiagnosis,
    LoadRepairConfig,
    LoadRepairResult,
)
from ..simulation.load import (
    _calibrate_monthly_bill_energy,
    _classify_gap_category,
    _compute_slot_medians,
    _evaluate_repair_accuracy,
    _extend_weekly_tiling,
    _find_contiguous_runs,
    _impute_bidirectional_stitching,
    _impute_linear_micro_gaps,
    _is_probable_dst_spring_gap,
    _rebuild_load_series_with_metadata,
    apply_load_repair_and_extension,
    compute_tiled_monthly_kwh_defaults,
    diagnose_load_profile,
    format_load_quality_summary_text,
)
