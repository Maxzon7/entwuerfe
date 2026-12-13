"""
Domain model dataclasses for Combined System Sandbox.
"""

from .system import (
    BatteryConfig,
    CombinedSystemConfig,
    GeneratorConfig,
    GridConfig,
    InteractionRulesConfig,
    SolarConfig,
    SolarDerivationInfo,
    SystemConfig,
)
from .financial_config import (
    CombinedFinancialConfig,
    FinancialConfig,
    HardwareCostConfig,
    LifecycleConfig,
    MarketAndPillarsConfig,
    TariffConfig,
)
from .financial_kpis import CombinedFinancialKPIs
from .results import (
    CombinedSimulationResult,
    CombinedTechnicalKPIs,
    DispatchTimeSeries,
    FinancialEvaluationResult,
    SimulationResult,
    SystemUtilizationDiagnostics,
)
from .sizing import (
    QuickSizingResult,
    DualBatterySizingResult,
    DualGeneratorSizingResult,
    CoordinatedMixRecommendation,
)
from .scenario import CombinedScenarioSnapshot
from .load import (
    PROV_MEASURED,
    PROV_GAP_UNFILLED,
    PROV_LINEAR_IMPUTED,
    PROV_STITCHED,
    PROV_EXTRAPOLATED_TILED,
    PROV_EXTRAPOLATED_BILL_CALIBRATED,
    GAP_METHOD_OPTIONS,
    EXTENSION_METHOD_OPTIONS,
    GapInterval,
    LoadQualityDiagnosis,
    LoadRepairConfig,
    LoadRepairResult,
)

__all__ = [
    "GridConfig",
    "SolarConfig",
    "BatteryConfig",
    "GeneratorConfig",
    "CombinedSystemConfig",
    "SystemConfig",
    "InteractionRulesConfig",
    "SolarDerivationInfo",
    "MarketAndPillarsConfig",
    "TariffConfig",
    "HardwareCostConfig",
    "LifecycleConfig",
    "CombinedFinancialConfig",
    "FinancialConfig",
    "CombinedFinancialKPIs",
    "DispatchTimeSeries",
    "FinancialEvaluationResult",
    "CombinedTechnicalKPIs",
    "CombinedSimulationResult",
    "SimulationResult",
    "SystemUtilizationDiagnostics",
    "QuickSizingResult",
    "DualBatterySizingResult",
    "DualGeneratorSizingResult",
    "CoordinatedMixRecommendation",
    "CombinedScenarioSnapshot",
    "PROV_MEASURED",
    "PROV_GAP_UNFILLED",
    "PROV_LINEAR_IMPUTED",
    "PROV_STITCHED",
    "PROV_EXTRAPOLATED_TILED",
    "PROV_EXTRAPOLATED_BILL_CALIBRATED",
    "GAP_METHOD_OPTIONS",
    "EXTENSION_METHOD_OPTIONS",
    "GapInterval",
    "LoadQualityDiagnosis",
    "LoadRepairConfig",
    "LoadRepairResult",
]
