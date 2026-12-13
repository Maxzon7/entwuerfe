"""
Simulation result, technical KPIs, utilization diagnostics, and nested result views.
Provides both backward-compatible flat attributes on `CombinedSimulationResult`
and nested structured views (`res.timeseries`, `res.financials`).
"""

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional
import numpy as np
import pandas as pd

from .system import CombinedSystemConfig, InteractionRulesConfig, SolarDerivationInfo
from .financial_config import CombinedFinancialConfig
from .financial_kpis import CombinedFinancialKPIs


@dataclass
class DispatchTimeSeries:
    """Structured view of all 15-minute simulation timestamps and dispatch series (kW / SoC %)."""

    timestamps: pd.DatetimeIndex
    load_kw: np.ndarray
    solar_gen_kw: np.ndarray
    solar_direct_kw: np.ndarray
    solar_surplus_kw: np.ndarray
    solar_export_kw: np.ndarray
    bess_charge_solar_kw: np.ndarray
    bess_charge_grid_kw: np.ndarray
    bess_charge_gen_kw: np.ndarray
    bess_discharge_kw: np.ndarray
    bess_soc_pct: np.ndarray
    bess_energy_kwh: np.ndarray
    gen_output_kw: np.ndarray
    gen_to_load_kw: np.ndarray
    gen_to_bess_kw: np.ndarray
    gen_fuel_step: np.ndarray
    gen_running_mask: np.ndarray
    grid_import_kw: np.ndarray
    unmet_overload_kw: np.ndarray
    is_gap: np.ndarray
    solar_potential_kw: Optional[np.ndarray] = None
    provenance_mask: Optional[np.ndarray] = None


@dataclass
class FinancialEvaluationResult:
    """Structured view of financial configuration, KPIs, and monthly/lifecycle ledgers."""

    config: Optional[CombinedFinancialConfig] = None
    kpis: Optional[CombinedFinancialKPIs] = None
    financial_table_df: pd.DataFrame = field(default_factory=pd.DataFrame)
    monthly_cost_df: pd.DataFrame = field(default_factory=pd.DataFrame)
    cashflow_15y_df: pd.DataFrame = field(default_factory=pd.DataFrame)
    dso_monthly_df: pd.DataFrame = field(default_factory=pd.DataFrame)
    supplier_monthly_df: pd.DataFrame = field(default_factory=pd.DataFrame)
    tax_monthly_df: pd.DataFrame = field(default_factory=pd.DataFrame)
    solar_fin_monthly_df: pd.DataFrame = field(default_factory=pd.DataFrame)
    battery_fin_monthly_df: pd.DataFrame = field(default_factory=pd.DataFrame)
    generator_fin_monthly_df: pd.DataFrame = field(default_factory=pd.DataFrame)


@dataclass
class CombinedTechnicalKPIs:
    """Key technical results for the Combined System vs. Current situation."""

    # Consumption Baseline (Current situation)
    annual_consumption_kwh: float = 0.0
    original_peak_kw: float = 0.0
    average_load_kw: float = 0.0
    grid_limit_kw: float = 0.0
    baseline_overload_kw: float = 0.0
    baseline_overload_hours: float = 0.0
    baseline_overload_kwh: float = 0.0

    # KPI 1: Grid Peak Demand (Before vs. After)
    new_grid_peak_kw: float = 0.0
    peak_reduction_kw: float = 0.0
    grid_limit_met: bool = True
    remaining_overload_kw: float = 0.0

    # KPI 2: Remaining Unmet Overload (hrs / kWh)
    remaining_overload_hours: float = 0.0
    remaining_overload_kwh: float = 0.0
    overload_eliminated_pct: float = 100.0

    # KPI 3: Energy Supply Split (kWh & % of Consumption)
    grid_supplied_to_load_kwh: float = 0.0
    grid_import_total_kwh: float = 0.0
    solar_total_generation_kwh: float = 0.0
    solar_direct_kwh: float = 0.0
    solar_via_battery_kwh: float = 0.0
    solar_total_supplied_kwh: float = 0.0
    solar_export_kwh: float = 0.0
    battery_total_discharged_kwh: float = 0.0
    battery_charged_from_solar_kwh: float = 0.0
    battery_charged_from_grid_kwh: float = 0.0
    battery_charged_from_gen_kwh: float = 0.0
    battery_losses_kwh: float = 0.0
    battery_equivalent_cycles: float = 0.0
    generator_total_generation_kwh: float = 0.0
    generator_to_load_kwh: float = 0.0
    generator_to_battery_kwh: float = 0.0
    generator_curtailed_kwh: float = 0.0

    grid_supply_share_pct: float = 100.0
    solar_supply_share_pct: float = 0.0
    solar_direct_share_pct: float = 0.0
    battery_discharge_share_pct: float = 0.0
    generator_supply_share_pct: float = 0.0

    # KPI 4: Generator Runtime & Fuel
    generator_runtime_hours: float = 0.0
    generator_starts_count: int = 0
    generator_fuel_total: float = 0.0
    generator_fuel_unit: str = "L"

    # Period Coverage Metadata
    recorded_days: float = 365.0
    is_full_year: bool = True
    period_label: str = "Full Year (365 days)"


@dataclass
class CombinedSimulationResult:
    """Complete 35,040-step simulation output for the Combined System."""

    system_config: CombinedSystemConfig
    rules_config: InteractionRulesConfig
    solar_derivation: SolarDerivationInfo
    kpis: CombinedTechnicalKPIs
    timestamps: pd.DatetimeIndex

    # 35,040-step 15-minute power series (kW)
    load_kw: np.ndarray
    solar_gen_kw: np.ndarray
    solar_direct_kw: np.ndarray
    solar_surplus_kw: np.ndarray
    solar_export_kw: np.ndarray
    bess_charge_solar_kw: np.ndarray
    bess_charge_grid_kw: np.ndarray
    bess_charge_gen_kw: np.ndarray
    bess_discharge_kw: np.ndarray
    bess_soc_pct: np.ndarray
    bess_energy_kwh: np.ndarray
    gen_output_kw: np.ndarray
    gen_to_load_kw: np.ndarray
    gen_to_bess_kw: np.ndarray
    gen_fuel_step: np.ndarray
    gen_running_mask: np.ndarray
    grid_import_kw: np.ndarray
    unmet_overload_kw: np.ndarray
    is_gap: np.ndarray = field(default_factory=lambda: np.zeros(35040, dtype=bool))
    solar_potential_kw: Optional[np.ndarray] = None
    recorded_days: float = 365.0
    is_full_year: bool = True
    active_months: List[int] = field(default_factory=lambda: list(range(1, 13)))
    provenance_mask: Optional[np.ndarray] = None
    load_quality_summary: Optional[Dict[str, Any]] = None

    # Tables
    summary_table_df: pd.DataFrame = field(default_factory=pd.DataFrame)
    monthly_balance_df: pd.DataFrame = field(default_factory=pd.DataFrame)
    bess_bottleneck_df: pd.DataFrame = field(default_factory=pd.DataFrame)

    # Financial Evaluation (populated lazily via `evaluate_combined_financials`)
    financial_config: Optional[CombinedFinancialConfig] = None
    financial_kpis: Optional[CombinedFinancialKPIs] = None
    financial_table_df: pd.DataFrame = field(default_factory=pd.DataFrame)
    monthly_cost_df: pd.DataFrame = field(default_factory=pd.DataFrame)
    cashflow_15y_df: pd.DataFrame = field(default_factory=pd.DataFrame)
    dso_monthly_df: pd.DataFrame = field(default_factory=pd.DataFrame)
    supplier_monthly_df: pd.DataFrame = field(default_factory=pd.DataFrame)
    tax_monthly_df: pd.DataFrame = field(default_factory=pd.DataFrame)
    solar_fin_monthly_df: pd.DataFrame = field(default_factory=pd.DataFrame)
    battery_fin_monthly_df: pd.DataFrame = field(default_factory=pd.DataFrame)
    generator_fin_monthly_df: pd.DataFrame = field(default_factory=pd.DataFrame)

    @property
    def timeseries(self) -> DispatchTimeSeries:
        """Read-only structured view of all 15-minute dispatch arrays and masks."""
        return DispatchTimeSeries(
            timestamps=self.timestamps,
            load_kw=self.load_kw,
            solar_gen_kw=self.solar_gen_kw,
            solar_direct_kw=self.solar_direct_kw,
            solar_surplus_kw=self.solar_surplus_kw,
            solar_export_kw=self.solar_export_kw,
            bess_charge_solar_kw=self.bess_charge_solar_kw,
            bess_charge_grid_kw=self.bess_charge_grid_kw,
            bess_charge_gen_kw=self.bess_charge_gen_kw,
            bess_discharge_kw=self.bess_discharge_kw,
            bess_soc_pct=self.bess_soc_pct,
            bess_energy_kwh=self.bess_energy_kwh,
            gen_output_kw=self.gen_output_kw,
            gen_to_load_kw=self.gen_to_load_kw,
            gen_to_bess_kw=self.gen_to_bess_kw,
            gen_fuel_step=self.gen_fuel_step,
            gen_running_mask=self.gen_running_mask,
            grid_import_kw=self.grid_import_kw,
            unmet_overload_kw=self.unmet_overload_kw,
            is_gap=self.is_gap,
            solar_potential_kw=self.solar_potential_kw,
            provenance_mask=self.provenance_mask,
        )

    @property
    def financials(self) -> FinancialEvaluationResult:
        """Read-only structured view of financial config, KPIs, and ledgers."""
        return FinancialEvaluationResult(
            config=self.financial_config,
            kpis=self.financial_kpis,
            financial_table_df=self.financial_table_df,
            monthly_cost_df=self.monthly_cost_df,
            cashflow_15y_df=self.cashflow_15y_df,
            dso_monthly_df=self.dso_monthly_df,
            supplier_monthly_df=self.supplier_monthly_df,
            tax_monthly_df=self.tax_monthly_df,
            solar_fin_monthly_df=self.solar_fin_monthly_df,
            battery_fin_monthly_df=self.battery_fin_monthly_df,
            generator_fin_monthly_df=self.generator_fin_monthly_df,
        )


SimulationResult = CombinedSimulationResult


@dataclass
class SystemUtilizationDiagnostics:
    """Reusable physical supply-mix and component utilization summary (Technical & Financials)."""

    # Supply Mix Breakdown (summing to Annual Consumption)
    annual_consumption_kwh: float
    grid_direct_kwh: float
    grid_direct_pct: float
    solar_direct_kwh: float
    solar_direct_pct: float
    battery_discharge_kwh: float
    battery_discharge_pct: float
    solar_via_battery_kwh: float
    grid_or_gen_via_battery_kwh: float
    generator_direct_kwh: float
    generator_direct_pct: float
    unmet_overload_kwh: float
    grid_peak_shaved_kw: float
    solar_peak_contribution_kw: float
    bess_peak_discharged_kw: float
    gen_peak_used_kw: float

    # Battery Storage Utilization (kWh)
    bess_enabled: bool
    bess_installed_kwh: float
    bess_usable_window_kwh: float
    bess_min_soc_reached_pct: float
    bess_max_soc_reached_pct: float
    bess_max_depth_used_kwh: float
    bess_unused_usable_kwh: float
    bess_capacity_utilization_pct: float
    bess_right_sized_kwh: float
    bess_cycles_per_yr: float

    # Battery Inverter Utilization (kW)
    bess_installed_kw: float
    bess_peak_charged_kw: float
    bess_power_utilization_pct: float

    # Solar Yield Utilization
    solar_enabled: bool
    solar_installed_kwp: float
    solar_total_potential_kwh: float
    solar_used_direct_kwh: float
    solar_used_via_battery_kwh: float
    solar_exported_unused_kwh: float
    solar_utilization_pct: float

    # Generator Utilization
    gen_enabled: bool
    gen_rated_kw: float
    gen_power_utilization_pct: float
    gen_runtime_hours: float
    gen_starts_count: int
    gen_energy_kwh: float

    # Grid Connection Utilization
    grid_limit_kw: float
    grid_peak_import_kw: float
    grid_utilization_pct: float


__all__ = [
    "DispatchTimeSeries",
    "FinancialEvaluationResult",
    "CombinedTechnicalKPIs",
    "CombinedSimulationResult",
    "SimulationResult",
    "SystemUtilizationDiagnostics",
]
