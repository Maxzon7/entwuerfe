"""
Nested financial domain sub-models for Combined System Sandbox
(`ui_sandbox/Combined_sandbox/domain/models/financial_submodels.py`).
"""

from dataclasses import dataclass
from typing import Optional


@dataclass
class MarketAndPillarsConfig:
    """Currency, utility bill structure mode, and 4-pillar enablement toggles."""

    currency_code: str = "EUR"
    market_mode: str = "unbundled_4_pillar"
    enable_supplier: bool = True
    enable_dso: bool = True
    enable_metering: bool = True
    enable_taxes: bool = True


@dataclass
class TariffConfig:
    """4-Pillar electricity bill, DSO network, solar feed-in, metering, and tax parameters."""

    # Pillar 1: Energy Supply (Supplier)
    supplier_energy_price_eur_kwh: float = 0.15
    supplier_fixed_fee_eur_month: float = 50.0
    supplier_pricing_mode: str = "single"
    supplier_peak_ht_eur_kwh: float = 0.134
    supplier_offpeak_nt_eur_kwh: float = 0.118
    supplier_gvo_surcharge_eur_kwh: float = 0.0

    # Pillar 2: Grid Network (DSO / Single-Utility Bundled Network)
    dso_capacity_fee_eur_kw_month: float = 2.50
    dso_peak_demand_fee_eur_kw_month: float = 6.00
    dso_connection_fee_eur_month: float = 0.0
    dso_fixed_fee_eur_month: float = 100.0
    dso_transport_eur_kwh: float = 0.025
    dso_enable_three_window_tou: bool = False
    dso_transport_peak_eur_kwh: Optional[float] = None
    dso_transport_offpeak_eur_kwh: Optional[float] = None
    dso_transport_shoulder_eur_kwh: float = 0.0
    grid_overload_penalty_eur_kw: float = 15.00
    dso_enable_excess_capacity_penalty: bool = True
    dso_adjust_capacity_on_breach: bool = False
    dso_bill_peak_on_pico_only: bool = False
    dso_regulatory_adjustments_eur_month: float = 0.0
    strict_grid_congestion_mode: bool = False

    # Avoided Grid Upgrade & Transformer Credits
    avoided_grid_upgrade_capex_eur: float = 0.0
    avoided_transformer_rent_eur_month: float = 0.0

    # Pillar 3: Metering
    metering_fixed_fee_eur_month: float = 45.0

    # Pillar 4: Taxes & VAT
    energy_tax_eur_kwh: float = 0.05
    tax_surcharge_pct: float = 0.0
    annual_tax_reduction_credit_eur: float = 0.0
    vat_rate_pct: float = 21.0
    vat_applies_to_levies: bool = True

    # Feed-in Tariff
    solar_export_feed_in_eur_kwh: float = 0.05

    # Legacy Aggregate Tariff Aliases
    grid_energy_price_eur_kwh: Optional[float] = None
    grid_capacity_fee_eur_kw_month: Optional[float] = None
    grid_fixed_fee_eur_month: Optional[float] = None


@dataclass
class HardwareCostConfig:
    """Solar PV, Battery Storage, and Generator CAPEX, O&M, rental, fuel, and override quotes."""

    # Solar PV CAPEX & OPEX
    solar_modules_eur_wp: float = 0.45
    solar_inverter_eur_w: float = 0.12
    solar_mounting_eur_wp: float = 0.28
    solar_turnkey_eur_kwp: float = 850.0
    solar_use_detailed_breakdown: bool = False
    solar_capex_eur_kwp: Optional[float] = None
    solar_lump_sum_capex_eur: float = 0.0
    solar_om_pct_of_capex: float = 1.5
    solar_lump_sum_om_eur_year: float = 0.0
    solar_pricing_mode_ui: Optional[str] = None

    # Battery Storage CAPEX, O&M & Repowering
    battery_capex_eur_kwh: float = 280.0
    battery_capex_eur_kw: float = 150.0
    battery_fixed_bop_eur: float = 15000.0
    battery_lump_sum_capex_eur: float = 0.0
    battery_om_pct_of_capex: float = 1.5
    battery_lump_sum_om_eur_year: float = 0.0
    enable_battery_augmentation: bool = True
    battery_augmentation_year: int = 11
    battery_augmentation_pct_of_racks: float = 60.0
    battery_augmentation_lump_sum_eur: float = 0.0
    battery_pricing_mode_ui: Optional[str] = None

    # Peaking Generator CAPEX, Rental, Fuel & Maintenance
    generator_cost_model: str = "Purchase (CAPEX)"
    generator_capex_eur: float = 22000.0
    generator_lump_sum_capex_eur: float = 0.0
    generator_rental_eur_month: float = 1200.0
    generator_rental_active_months_only: bool = False
    fuel_price_eur_per_unit: float = 1.45
    generator_maintenance_eur_per_hour: float = 4.50
    generator_lump_sum_service_opex_eur_year: float = 0.0
    generator_pricing_mode_ui: Optional[str] = None


@dataclass
class LifecycleConfig:
    """Discount rate, evaluation horizon, inflation, subsidies, and component lifetimes."""

    discount_rate_pct: float = 6.0
    analysis_horizon_years: int = 15
    enable_pv_inverter_replacement: bool = False
    pv_inverter_replacement_year: int = 12
    pv_inverter_replacement_pct: float = 12.0
    unified_inflation_mode: bool = True
    general_inflation_pct_pa: float = 2.0
    tariff_escalation_pct_pa: float = 2.5
    om_inflation_pct_pa: float = 2.0
    system_degradation_pct_pa: float = 0.4
    allow_partial_year_15y_extrapolation: bool = False
    subsidy_mode: str = "none"
    subsidy_pct: float = 0.0
    subsidy_fixed_eur: float = 0.0
    include_residual_value: bool = False
    solar_lifetime_years: int = 25
    battery_lifetime_years: int = 12
    generator_lifetime_years: int = 15


__all__ = [
    "MarketAndPillarsConfig",
    "TariffConfig",
    "HardwareCostConfig",
    "LifecycleConfig",
]
