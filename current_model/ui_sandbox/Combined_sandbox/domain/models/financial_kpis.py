"""
Financial KPIs result dataclass for Combined System Sandbox.
"""

from dataclasses import dataclass
from typing import Optional


@dataclass
class CombinedFinancialKPIs:
    """Key financial results evaluated in Sub-Tab 6 (vs. Current situation)."""
    # CAPEX
    solar_capex_eur: float = 0.0
    battery_capex_eur: float = 0.0
    battery_augmentation_eur: float = 0.0
    generator_capex_eur: float = 0.0
    gross_capex_eur: float = 0.0
    subsidy_credit_eur: float = 0.0
    avoided_grid_upgrade_capex_eur: float = 0.0
    total_capex_eur: float = 0.0
    pv_inverter_replacement_eur: float = 0.0
    residual_value_eur: float = 0.0
    analysis_horizon_years: int = 15

    # Baseline (Current situation) 4-Pillar Annual Costs
    baseline_pillar1_supply_eur: float = 0.0
    baseline_pillar2_dso_eur: float = 0.0
    baseline_pillar3_metering_eur: float = 0.0
    baseline_pillar4_taxes_eur: float = 0.0
    baseline_energy_cost_eur: float = 0.0
    baseline_capacity_cost_eur: float = 0.0
    baseline_fixed_cost_eur: float = 0.0
    baseline_penalty_cost_eur: float = 0.0
    baseline_total_opex_eur: float = 0.0

    # Combined System 4-Pillar + Component Annual OPEX
    combined_pillar1_supply_eur: float = 0.0
    combined_pillar2_dso_eur: float = 0.0
    combined_pillar3_metering_eur: float = 0.0
    combined_pillar4_taxes_eur: float = 0.0
    combined_grid_energy_cost_eur: float = 0.0
    combined_grid_capacity_cost_eur: float = 0.0
    combined_grid_fixed_cost_eur: float = 0.0
    combined_grid_penalty_cost_eur: float = 0.0
    combined_grid_total_eur: float = 0.0
    solar_om_eur: float = 0.0
    battery_om_eur: float = 0.0
    generator_fuel_cost_eur: float = 0.0
    generator_maintenance_cost_eur: float = 0.0
    generator_rental_cost_eur: float = 0.0
    generator_total_opex_eur: float = 0.0
    total_annual_opex_eur: float = 0.0

    # Savings, Payback & 15Y NPV
    annual_savings_eur: float = 0.0
    payback_years: Optional[float] = None
    npv_15y_eur: float = 0.0

    # Extended Year-1 & 15-Year Metrics (v13.7)
    solar_export_revenue_eur: float = 0.0
    gross_bill_savings_y1_eur: float = 0.0
    system_om_and_fuel_y1_eur: float = 0.0
    discounted_payback_years: Optional[float] = None
    irr_15y_pct: Optional[float] = None
    tco_15y_baseline_eur: float = 0.0
    tco_15y_combined_eur: float = 0.0
    tco_15y_savings_eur: float = 0.0
    effective_blended_grid_rate_eur_kwh: float = 0.0
    system_lcoe_eur_kwh: float = 0.0
    annualized_cost_per_shaved_kw_eur: float = 0.0

    # Granular Sub-Ledger Itemization (for 3-Zone Financial Workbench)
    baseline_supply_energy_eur: float = 0.0
    combined_supply_energy_eur: float = 0.0
    baseline_supply_fixed_eur: float = 0.0
    combined_supply_fixed_eur: float = 0.0
    baseline_dso_fixed_eur: float = 0.0
    combined_dso_fixed_eur: float = 0.0
    baseline_dso_capacity_eur: float = 0.0
    combined_dso_capacity_eur: float = 0.0
    baseline_dso_peak_eur: float = 0.0
    combined_dso_peak_eur: float = 0.0
    baseline_dso_transport_eur: float = 0.0
    combined_dso_transport_eur: float = 0.0
    baseline_dso_transformer_rent_eur: float = 0.0
    combined_dso_transformer_rent_eur: float = 0.0
    baseline_energy_tax_eur: float = 0.0
    combined_energy_tax_eur: float = 0.0
    baseline_tax_surcharge_eur: float = 0.0
    combined_tax_surcharge_eur: float = 0.0

    # Hardware CAPEX Sub-Itemization & Component Impact Attribution
    solar_modules_capex_eur: float = 0.0
    solar_inverter_capex_eur: float = 0.0
    solar_mounting_capex_eur: float = 0.0
    battery_rack_capex_eur: float = 0.0
    battery_inverter_capex_eur: float = 0.0
    battery_bop_capex_eur: float = 0.0
    variable_grid_rate_eur_kwh: float = 0.0
    grid_volume_savings_y1_eur: float = 0.0
    grid_peak_and_penalty_savings_y1_eur: float = 0.0
    solar_direct_value_y1_eur: float = 0.0
    solar_stored_value_y1_eur: float = 0.0

    # Classic Bill Breakdown Extensions (TOU HT/NT, GvO, DSO Split, Tax Credit & VAT)
    baseline_supply_peak_ht_eur: float = 0.0
    combined_supply_peak_ht_eur: float = 0.0
    baseline_supply_offpeak_nt_eur: float = 0.0
    combined_supply_offpeak_nt_eur: float = 0.0
    baseline_supply_gvo_eur: float = 0.0
    combined_supply_gvo_eur: float = 0.0
    baseline_dso_connection_eur: float = 0.0
    combined_dso_connection_eur: float = 0.0
    baseline_dso_transport_fixed_eur: float = 0.0
    combined_dso_transport_fixed_eur: float = 0.0
    baseline_dso_breach_months: int = 0
    combined_dso_breach_months: int = 0
    baseline_energy_tax_gross_eur: float = 0.0
    combined_energy_tax_gross_eur: float = 0.0
    baseline_tax_credit_eur: float = 0.0
    combined_tax_credit_eur: float = 0.0
    baseline_vat_eur: float = 0.0
    combined_grid_vat_eur: float = 0.0
    baseline_total_gross_eur: float = 0.0
    combined_grid_gross_eur: float = 0.0

    # Grid Congestion Mode & Isolated Actor Indicators
    grid_congestion_compliant: bool = True
    grid_congestion_breach_kw: float = 0.0
    grid_congestion_breach_months: int = 0
    dso_savings_eur: float = 0.0
    dso_savings_pct: float = 0.0
    supplier_savings_eur: float = 0.0
    supplier_savings_pct: float = 0.0
    tax_and_metering_savings_eur: float = 0.0
    benefit_cost_ratio_15y: float = 0.0

    # Isolated Component Economics
    solar_gross_value_y1_eur: float = 0.0
    solar_net_value_y1_eur: float = 0.0
    solar_isolated_payback_years: Optional[float] = None
    solar_isolated_lcoe_eur_kwh: float = 0.0
    battery_peak_savings_y1_eur: float = 0.0
    battery_grid_charge_cost_y1_eur: float = 0.0
    battery_gross_value_y1_eur: float = 0.0
    battery_net_value_y1_eur: float = 0.0
    battery_isolated_payback_years: Optional[float] = None
    battery_cost_per_discharged_kwh: float = 0.0
    generator_peak_savings_y1_eur: float = 0.0
    generator_net_value_y1_eur: float = 0.0
    generator_isolated_payback_years: Optional[float] = None
    generator_cost_per_kwh: float = 0.0

    # Active Currency & Detailed DSO Window / Regulatory Sub-Ledger Attribution
    currency_code: str = "EUR"
    baseline_dso_vol_peak_eur: float = 0.0
    combined_dso_vol_peak_eur: float = 0.0
    baseline_dso_vol_offpeak_eur: float = 0.0
    combined_dso_vol_offpeak_eur: float = 0.0
    baseline_dso_vol_shoulder_eur: float = 0.0
    combined_dso_vol_shoulder_eur: float = 0.0
    baseline_dso_peak_tou_kwh: float = 0.0
    combined_dso_peak_tou_kwh: float = 0.0
    baseline_dso_offpeak_tou_kwh: float = 0.0
    combined_dso_offpeak_tou_kwh: float = 0.0
    baseline_dso_shoulder_tou_kwh: float = 0.0
    combined_dso_shoulder_tou_kwh: float = 0.0
    baseline_dso_regulatory_adj_eur: float = 0.0
    combined_dso_regulatory_adj_eur: float = 0.0
    baseline_dso_billed_peak_avg_kw: float = 0.0
    combined_dso_billed_peak_avg_kw: float = 0.0
    baseline_dso_billed_cap_avg_kw: float = 0.0
    combined_dso_billed_cap_avg_kw: float = 0.0

    # Hardware Pricing Mode & Implied Unit Benchmark Transparency
    solar_pricing_mode: str = "Turnkey Unit Rate"
    solar_opex_pricing_mode: str = "% of CAPEX"
    solar_implied_eur_kwp: float = 0.0
    battery_pricing_mode: str = "Unit Rates"
    battery_opex_pricing_mode: str = "% of CAPEX"
    battery_repowering_mode: str = "% of Racks"
    battery_implied_eur_kwh: float = 0.0
    battery_implied_eur_kw: float = 0.0
    generator_pricing_mode: str = "Purchase (CAPEX)"
    generator_opex_pricing_mode: str = "Runtime & Fuel"
    generator_implied_eur_kw: float = 0.0

    # Period Coverage & 350-Day Extrapolation Metadata
    recorded_days: float = 365.0
    is_full_year: bool = True
    projection_15y_available: bool = True
    is_extrapolated_15y: bool = False
    extrapolation_factor: float = 1.0
    billed_months_count: int = 12


__all__ = ["CombinedFinancialKPIs"]
