"""
Backward-compatibility shim for `engine/models_and_presets.py`.
Canonical definitions now live in `ui_sandbox/Combined_sandbox/domain/`.
"""

from dataclasses import replace  # noqa: F401
from ..domain.constants import (  # noqa: F401
    _opt_njit,
    ENGINE_VERSION,
    FULL_YEAR_MIN_DAYS,
    MONTH_NAMES_SHORT,
    RULE1_OPTIONS,
    RULE2_OPTIONS,
    RULE3_OPTIONS,
    QUICK_PRESET_OPTIONS,
    MIX_STRATEGY_OPTIONS,
)
from ..domain.models import (  # noqa: F401
    CombinedSystemConfig,
    InteractionRulesConfig,
    SolarDerivationInfo,
    CombinedFinancialConfig,
    CombinedFinancialKPIs,
    CombinedTechnicalKPIs,
    CombinedSimulationResult,
    SystemUtilizationDiagnostics,
    QuickSizingResult,
    DualBatterySizingResult,
    DualGeneratorSizingResult,
    CoordinatedMixRecommendation,
    CombinedScenarioSnapshot,
)
from ..domain.presets.sites import SOLAR_SITE_PRESETS  # noqa: F401
from ..domain.presets.fuels import (  # noqa: F401
    FUEL_SPECS,
    resolve_generator_fuel_curve,
)
