"""
Scenario snapshot dataclass for lightweight comparison and .dracscen persistence.
"""

from dataclasses import dataclass, field
from typing import Dict, Optional, Tuple
import numpy as np
import pandas as pd

from .system import CombinedSystemConfig, InteractionRulesConfig, SolarDerivationInfo
from .financial_config import CombinedFinancialConfig
from .financial_kpis import CombinedFinancialKPIs
from .results import CombinedTechnicalKPIs, SystemUtilizationDiagnostics


@dataclass
class CombinedScenarioSnapshot:
    """
    Lightweight (< 50 KB) scenario snapshot storing configs, KPIs, and summary tables
    without duplicating 35,040-step NumPy dispatch arrays in RAM.
    """
    slot_id: str
    name: str
    created_at: str
    load_fingerprint: Tuple[int, float, float]
    baseline_tariff_fingerprint: Tuple
    physical_fingerprint: Tuple
    system_config: CombinedSystemConfig
    rules_config: InteractionRulesConfig
    financial_config: CombinedFinancialConfig
    solar_derivation: SolarDerivationInfo
    kpis: CombinedTechnicalKPIs
    financial_kpis: CombinedFinancialKPIs
    utilization_diagnostics: SystemUtilizationDiagnostics
    monthly_balance_df: pd.DataFrame = field(default_factory=pd.DataFrame)
    monthly_cost_df: pd.DataFrame = field(default_factory=pd.DataFrame)
    cashflow_15y_df: pd.DataFrame = field(default_factory=pd.DataFrame)
    grid_import_kw_f32: Optional[np.ndarray] = None
    bess_soc_pct_f32: Optional[np.ndarray] = None
    unmet_overload_kw_f32: Optional[np.ndarray] = None
    dispatch_f32_dict: Optional[Dict[str, np.ndarray]] = None


__all__ = ["CombinedScenarioSnapshot"]
