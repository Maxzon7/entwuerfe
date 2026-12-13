"""
Load profile provenance codes, repair options, and quality/repair dataclasses.
"""

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional
import numpy as np
import pandas as pd

try:
    from ui_sandbox.Currentsituation_sandbox.engine.config_and_models import LoadSeries2025
except ImportError:
    from current_model.ui_sandbox.Currentsituation_sandbox.engine.config_and_models import LoadSeries2025


# Provenance codes stored in uint8 array of length 35,040
PROV_MEASURED: int = 0
PROV_GAP_UNFILLED: int = 1
PROV_LINEAR_IMPUTED: int = 2
PROV_STITCHED: int = 3
PROV_EXTRAPOLATED_TILED: int = 4
PROV_EXTRAPOLATED_BILL_CALIBRATED: int = 5

STEPS_PER_DAY: int = 96
STEPS_PER_WEEK: int = 672
STEP_HOURS: float = 0.25

GAP_METHOD_OPTIONS: Dict[str, str] = {
    "ignore": "Ignore Gaps (Default)",
    "linear_micro": "Linear Micro-Gaps (<= 2 h)",
    "stitch": "Pre/Post Calendar Stitching (<= 21 d)",
    "auto_hybrid": "Auto-Hybrid (Linear <= 2 h + Stitching <= 21 d)",
}

EXTENSION_METHOD_OPTIONS: Dict[str, str] = {
    "none": "Keep Measured Period Only (No Extension)",
    "weekly_tiling": "Extend to Full Year (Repeat Typical Week)",
}


@dataclass
class GapInterval:
    """Represents a contiguous gap or suspicious zero-drop interval in the load profile."""

    start_idx: int
    end_idx: int
    start_ts: pd.Timestamp
    end_ts: pd.Timestamp
    duration_hours: float
    category: str  # "micro" | "medium" | "long"
    is_probable_dst: bool = False
    source: str = "gap"  # "gap" | "zero_drop"


@dataclass
class LoadQualityDiagnosis:
    """Diagnostic summary of a 2025 15-minute load profile."""

    total_steps: int
    recorded_days: float
    is_full_year: bool
    measured_pct: float
    interior_gaps: List[GapInterval] = field(default_factory=list)
    suspicious_zero_drops: List[GapInterval] = field(default_factory=list)
    total_gap_hours: float = 0.0
    dst_gap_count: int = 0
    complete_weeks: int = 0
    cv_week_pct: Optional[float] = None
    has_strong_drift: bool = False
    extension_eligible: bool = False
    recommended_gap_method: str = "ignore"
    warnings: List[str] = field(default_factory=list)


@dataclass
class LoadRepairConfig:
    """User-selected repair and extension configuration."""

    gap_method: str = "ignore"
    treat_zero_drops_as_gaps: bool = False
    allow_long_gaps: bool = False
    extension_method: str = "none"
    monthly_bill_kwh: Optional[Dict[int, float]] = None


@dataclass
class LoadRepairResult:
    """Result of applying gap imputation and/or year extension to a LoadSeries2025."""

    repaired_series: LoadSeries2025
    provenance_mask: np.ndarray
    summary: Dict[str, Any]
    energy_delta_kwh: float
    energy_delta_pct: float
    peak_delta_kw: float
    synthetic_share_pct: float
    warnings: List[str] = field(default_factory=list)


__all__ = [
    "PROV_MEASURED",
    "PROV_GAP_UNFILLED",
    "PROV_LINEAR_IMPUTED",
    "PROV_STITCHED",
    "PROV_EXTRAPOLATED_TILED",
    "PROV_EXTRAPOLATED_BILL_CALIBRATED",
    "STEPS_PER_DAY",
    "STEPS_PER_WEEK",
    "STEP_HOURS",
    "GAP_METHOD_OPTIONS",
    "EXTENSION_METHOD_OPTIONS",
    "GapInterval",
    "LoadQualityDiagnosis",
    "LoadRepairConfig",
    "LoadRepairResult",
]
