"""
Financial configuration dataclass for Combined System Sandbox (Sub-Tab 6).
Provides both backward-compatible flat attributes on `CombinedFinancialConfig`
and nested domain views (`cfg.market`, `cfg.tariffs`, `cfg.hardware`, `cfg.lifecycle`).
"""

from dataclasses import asdict, dataclass, fields
from typing import Any, Dict, Optional

from .financial_submodels import (
    HardwareCostConfig,
    LifecycleConfig,
    MarketAndPillarsConfig,
    TariffConfig,
)


def _opt_float(val: Any) -> Optional[float]:
    return None if val is None else float(val)


@dataclass
class CombinedFinancialConfig:
    """
    Financial parameters configured in Sub-Tab 6 (Financials).
    Block A always uses the 4-Pillar Tariff structure:
      - Pillar 1: Energy Supply (Supplier)
      - Pillar 2: Grid Network (DSO)
      - Pillar 3: Metering
      - Pillar 4: Taxes & Levies
    Also supports legacy flat tariff fields for backward compatibility.
    """

    # Market Structure, Currency & Pillar Toggles (Aligned with Currentsituation_sandbox)
    currency_code: str = "EUR"                       # "EUR", "ARS", "USD"
    market_mode: str = "unbundled_4_pillar"          # "unbundled_4_pillar" | "single_utility" | "custom"
    enable_pillar_1_supplier: bool = True
    enable_pillar_2_dso: bool = True
    enable_pillar_3_metering: bool = True
    enable_pillar_4_taxes: bool = True

    # Pillar 1: Energy Supply (Supplier)
    supplier_energy_price_eur_kwh: float = 0.15
    supplier_fixed_fee_eur_month: float = 50.0
    supplier_pricing_mode: str = "single"            # "single" (Flat Rate) or "dual_tou" (Peak HT / Off-Peak NT)
    supplier_peak_ht_eur_kwh: float = 0.134          # Peak / High Tariff (Mon-Fri 07:00-23:00)
    supplier_offpeak_nt_eur_kwh: float = 0.118       # Off-Peak / Low Tariff (Nights & Weekends)
    supplier_gvo_surcharge_eur_kwh: float = 0.0      # Green Certificate & Procurement Surcharge (per kWh)

    # Pillar 2: Grid Network (DSO / Single-Utility Bundled Network)
    dso_capacity_fee_eur_kw_month: float = 2.50
    dso_peak_demand_fee_eur_kw_month: float = 6.00
    dso_connection_fee_eur_month: float = 0.0        # Fixed Connection Fee (/month)
    dso_fixed_fee_eur_month: float = 100.0           # Fixed Transport Fee (/month)
    dso_transport_eur_kwh: float = 0.025
    dso_enable_three_window_tou: bool = False        # True = 3-Window TOU (Pico / Valle / Resto)
    dso_transport_peak_eur_kwh: Optional[float] = None
    dso_transport_offpeak_eur_kwh: Optional[float] = None
    dso_transport_shoulder_eur_kwh: float = 0.0
    grid_overload_penalty_eur_kw: float = 15.00
    dso_enable_excess_capacity_penalty: bool = True
    dso_adjust_capacity_on_breach: bool = False      # Bill contracted capacity on max(limit, monthly peak) in breach months
    dso_bill_peak_on_pico_only: bool = False         # EDEMSA T2 Rule: Bill Pos 2.3 Peak Demand on Peak/Pico 18-23h window only
    dso_regulatory_adjustments_eur_month: float = 0.0  # Monthly regulatory/seasonal pass-through adjustments
    strict_grid_congestion_mode: bool = False        # Strict Grid Congestion Lock (No Grid Upgrade or Contract Breach Allowed)

    # Avoided Grid Upgrade CAPEX & Avoided Transformer Rent OPEX
    avoided_grid_upgrade_capex_eur: float = 0.0
    avoided_transformer_rent_eur_month: float = 0.0

    # Pillar 3: Metering
    metering_fixed_fee_eur_month: float = 45.0

    # Pillar 4: Taxes & Levies
    energy_tax_eur_kwh: float = 0.05
    tax_surcharge_pct: float = 0.0
    annual_tax_reduction_credit_eur: float = 0.0     # Annual Energy Tax Credit (/year)
    vat_rate_pct: float = 21.0                       # Value Added Tax (VAT %)
    vat_applies_to_levies: bool = True               # True = VAT on P1..P4 (NL); False = VAT on Electric Concepts P1..P3 only (AR)

    # Legacy / Aggregate Tariff Aliases (if set explicitly by tests, used as overrides)
    grid_energy_price_eur_kwh: Optional[float] = None
    grid_capacity_fee_eur_kw_month: Optional[float] = None
    grid_fixed_fee_eur_month: Optional[float] = None

    # Block B: Solar Turnkey Costs & Overrides
    solar_modules_eur_wp: float = 0.45
    solar_inverter_eur_w: float = 0.12
    solar_mounting_eur_wp: float = 0.28
    solar_turnkey_eur_kwp: float = 850.0
    solar_use_detailed_breakdown: bool = False
    solar_capex_eur_kwp: Optional[float] = None
    solar_lump_sum_capex_eur: float = 0.0
    solar_om_pct_of_capex: float = 1.5
    solar_lump_sum_om_eur_year: float = 0.0

    # Block C: Battery Turnkey Costs, O&M, Overrides & Mid-Life Augmentation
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

    # Block D: Generator Purchase vs. Rental, Fuel OPEX & Overrides
    generator_cost_model: str = "Purchase (CAPEX)"  # "Purchase (CAPEX)" or "Monthly Rental (OPEX)"
    generator_capex_eur: float = 22000.0
    generator_lump_sum_capex_eur: float = 0.0
    generator_rental_eur_month: float = 1200.0
    generator_rental_active_months_only: bool = False
    fuel_price_eur_per_unit: float = 1.45
    generator_maintenance_eur_per_hour: float = 4.50
    generator_lump_sum_service_opex_eur_year: float = 0.0

    # Block B: Solar Pricing Mode UI (None = legacy >0 auto-detect)
    solar_pricing_mode_ui: Optional[str] = None    # None | "turnkey" | "detailed" | "lump_sum"
    battery_pricing_mode_ui: Optional[str] = None  # None | "unit_rates" | "lump_sum"
    generator_pricing_mode_ui: Optional[str] = None  # None | "purchase" | "rental" | "lump_sum"

    # Lifecycle Discount Rate & Flexible Horizon
    discount_rate_pct: float = 6.0
    analysis_horizon_years: int = 15               # 5 to 30 years (default 15)
    enable_pv_inverter_replacement: bool = False
    pv_inverter_replacement_year: int = 12
    pv_inverter_replacement_pct: float = 12.0

    # Long-Term Escalation, Degradation & Feed-in Assumptions
    unified_inflation_mode: bool = True
    general_inflation_pct_pa: float = 2.0
    tariff_escalation_pct_pa: float = 2.5
    om_inflation_pct_pa: float = 2.0
    solar_export_feed_in_eur_kwh: float = 0.05
    system_degradation_pct_pa: float = 0.4
    allow_partial_year_15y_extrapolation: bool = False

    # Subsidies / Tax Incentives (e.g. EIA / KIA / ISDE) & Residual Value
    subsidy_mode: str = "none"                     # "none" | "pct_of_capex" | "fixed_amount"
    subsidy_pct: float = 0.0
    subsidy_fixed_eur: float = 0.0
    include_residual_value: bool = False
    solar_lifetime_years: int = 25
    battery_lifetime_years: int = 12
    generator_lifetime_years: int = 15

    @property
    def effective_solar_capex_eur_kwp(self) -> float:
        if self.solar_capex_eur_kwp is not None:
            return float(self.solar_capex_eur_kwp)
        if self.solar_use_detailed_breakdown:
            return float((self.solar_modules_eur_wp + self.solar_inverter_eur_w + self.solar_mounting_eur_wp) * 1000.0)
        return float(self.solar_turnkey_eur_kwp)

    @property
    def market(self) -> MarketAndPillarsConfig:
        """Structured currency, market mode, and 4-pillar toggle view."""
        return MarketAndPillarsConfig(
            currency_code=self.currency_code,
            market_mode=self.market_mode,
            enable_supplier=self.enable_pillar_1_supplier,
            enable_dso=self.enable_pillar_2_dso,
            enable_metering=self.enable_pillar_3_metering,
            enable_taxes=self.enable_pillar_4_taxes,
        )

    @market.setter
    def market(self, value: MarketAndPillarsConfig) -> None:
        self.currency_code = str(value.currency_code)
        self.market_mode = str(value.market_mode)
        self.enable_pillar_1_supplier = bool(value.enable_supplier)
        self.enable_pillar_2_dso = bool(value.enable_dso)
        self.enable_pillar_3_metering = bool(value.enable_metering)
        self.enable_pillar_4_taxes = bool(value.enable_taxes)

    @property
    def tariffs(self) -> TariffConfig:
        """Structured 4-pillar electricity bill and feed-in tariff view."""
        kwargs = {f.name: getattr(self, f.name) for f in fields(TariffConfig)}
        return TariffConfig(**kwargs)

    @tariffs.setter
    def tariffs(self, value: TariffConfig) -> None:
        for f in fields(TariffConfig):
            setattr(self, f.name, getattr(value, f.name))

    @property
    def hardware(self) -> HardwareCostConfig:
        """Structured Solar/Battery/Generator CAPEX, OPEX, and override quote view."""
        kwargs = {f.name: getattr(self, f.name) for f in fields(HardwareCostConfig)}
        return HardwareCostConfig(**kwargs)

    @hardware.setter
    def hardware(self, value: HardwareCostConfig) -> None:
        for f in fields(HardwareCostConfig):
            setattr(self, f.name, getattr(value, f.name))

    @property
    def lifecycle(self) -> LifecycleConfig:
        """Structured lifecycle, inflation, subsidy, and lifetime view."""
        kwargs = {f.name: getattr(self, f.name) for f in fields(LifecycleConfig)}
        return LifecycleConfig(**kwargs)

    @lifecycle.setter
    def lifecycle(self, value: LifecycleConfig) -> None:
        for f in fields(LifecycleConfig):
            setattr(self, f.name, getattr(value, f.name))

    @classmethod
    def from_nested(
        cls,
        market: Optional[MarketAndPillarsConfig] = None,
        tariffs: Optional[TariffConfig] = None,
        hardware: Optional[HardwareCostConfig] = None,
        lifecycle: Optional[LifecycleConfig] = None,
    ) -> "CombinedFinancialConfig":
        """Constructs a `CombinedFinancialConfig` from optional nested domain sub-configs."""
        cfg = cls()
        if market is not None:
            cfg.market = market
        if tariffs is not None:
            cfg.tariffs = tariffs
        if hardware is not None:
            cfg.hardware = hardware
        if lifecycle is not None:
            cfg.lifecycle = lifecycle
        return cfg

    def to_nested_dict(self) -> Dict[str, Any]:
        """Returns a nested JSON-friendly dictionary grouped by financial domain."""
        return {
            "market": asdict(self.market),
            "tariffs": asdict(self.tariffs),
            "hardware": asdict(self.hardware),
            "lifecycle": asdict(self.lifecycle),
        }


FinancialConfig = CombinedFinancialConfig

__all__ = [
    "MarketAndPillarsConfig",
    "TariffConfig",
    "HardwareCostConfig",
    "LifecycleConfig",
    "CombinedFinancialConfig",
    "FinancialConfig",
]
