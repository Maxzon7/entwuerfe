"""
Deterministic fingerprints & solar cache injection for scenario comparison and `.dracscen` bundles
(`ui_sandbox/Combined_sandbox/scenarios/fingerprints.py`).
"""

import copy
from typing import Any, List, Tuple
import numpy as np

from ..domain.constants import ENGINE_VERSION
from ..domain.models import (
    CombinedFinancialConfig,
    CombinedSystemConfig,
    InteractionRulesConfig,
)
from ..simulation.battery.coverage_helpers import COVERAGE_CURVE_SCHEMA
from ..simulation.solar import profile as _solar_profile_mod


_BASELINE_TARIFF_FIELDS: Tuple[str, ...] = (
    "currency_code", "market_mode", "enable_pillar_1_supplier", "enable_pillar_2_dso",
    "enable_pillar_3_metering", "enable_pillar_4_taxes", "supplier_energy_price_eur_kwh",
    "supplier_fixed_fee_eur_month", "supplier_pricing_mode", "supplier_peak_ht_eur_kwh",
    "supplier_offpeak_nt_eur_kwh", "supplier_gvo_surcharge_eur_kwh", "dso_capacity_fee_eur_kw_month",
    "dso_peak_demand_fee_eur_kw_month", "dso_connection_fee_eur_month", "dso_fixed_fee_eur_month",
    "dso_transport_eur_kwh", "dso_enable_three_window_tou", "dso_transport_peak_eur_kwh",
    "dso_transport_offpeak_eur_kwh", "dso_transport_shoulder_eur_kwh",
    "grid_overload_penalty_eur_kw",
    "dso_enable_excess_capacity_penalty",
    "dso_adjust_capacity_on_breach",
    "dso_bill_peak_on_pico_only",
    "dso_regulatory_adjustments_eur_month",
    "avoided_transformer_rent_eur_month",
    "metering_fixed_fee_eur_month",
    "energy_tax_eur_kwh",
    "tax_surcharge_pct",
    "annual_tax_reduction_credit_eur",
    "vat_rate_pct",
    "vat_applies_to_levies",
    "grid_energy_price_eur_kwh",
    "grid_capacity_fee_eur_kw_month",
    "grid_fixed_fee_eur_month",
    "solar_export_feed_in_eur_kwh",
    "discount_rate_pct",
    "tariff_escalation_pct_pa",
    "om_inflation_pct_pa",
    "system_degradation_pct_pa",
)


def build_load_fingerprint_from_series(load_series: Any) -> Tuple[int, float, float, float, int]:
    """Returns a fast O(1) tuple fingerprint of an active load series & recorded period."""
    power_kw = getattr(load_series, "power_kw", np.zeros(0, dtype=float))
    total_kwh = getattr(load_series, "total_energy_kwh", float(np.sum(power_kw) * 0.25))
    peak_kw = getattr(load_series, "peak_demand_kw", float(np.max(power_kw)) if len(power_kw) > 0 else 0.0)
    bounds = getattr(load_series, "active_slice_bounds", (0, len(power_kw)))
    rec_days = float(getattr(load_series, "recorded_days", 365.0) or 365.0)
    return (
        len(power_kw),
        round(float(total_kwh), 2),
        round(float(peak_kw), 2),
        round(rec_days, 2),
        int(bounds[0]),
    )


def build_baseline_tariff_fingerprint(fin_cfg: CombinedFinancialConfig) -> Tuple:
    """
    Returns an immutable tuple capturing currency, market mode, Pillar 1-4 tariff rates,
    and 15-year escalation/discount assumptions used as the shared comparison yardstick.
    """
    vals: List[Any] = []
    for fname in _BASELINE_TARIFF_FIELDS:
        v = getattr(fin_cfg, fname, None)
        if isinstance(v, float):
            vals.append(round(v, 6))
        else:
            vals.append(v)
    return tuple(vals)


def build_physical_snapshot_fingerprint(
    sys_cfg: CombinedSystemConfig,
    rules_cfg: InteractionRulesConfig,
) -> Tuple:
    """Returns a deterministic physical + rule fingerprint when no UI tuple is passed explicitly."""
    return (
        ENGINE_VERSION,
        bool(sys_cfg.enable_grid),
        round(float(sys_cfg.grid_limit_kw), 2),
        bool(sys_cfg.enable_solar),
        round(float(sys_cfg.latitude), 4),
        round(float(sys_cfg.longitude), 4),
        str(sys_cfg.solar_sizing_method),
        round(float(sys_cfg.solar_kwp), 2),
        round(float(sys_cfg.target_consumption_share_pct), 2),
        round(float(sys_cfg.inverter_ac_limit_kw), 2),
        bool(getattr(sys_cfg, "disable_solar_inverter_limit", False)),
        round(float(sys_cfg.inverter_efficiency_pct), 2),
        str(getattr(sys_cfg, "solar_weather_mode", "single_year")),
        int(getattr(sys_cfg, "solar_weather_year", 2025)),
        bool(sys_cfg.enable_battery),
        round(float(sys_cfg.battery_capacity_kwh), 2),
        round(float(sys_cfg.battery_power_kw), 2),
        round(float(sys_cfg.min_soc_pct), 2),
        round(float(sys_cfg.max_soc_pct), 2),
        round(float(sys_cfg.round_trip_efficiency_pct), 2),
        bool(sys_cfg.enable_generator),
        round(float(sys_cfg.generator_rated_kw), 2),
        round(float(sys_cfg.generator_min_load_pct), 2),
        str(sys_cfg.fuel_type),
        str(rules_cfg.rule1_peak_priority),
        str(rules_cfg.rule2_battery_strategy),
        round(float(rules_cfg.peak_reserve_soc_pct), 2),
        str(rules_cfg.rule3_charging_sources),
    )


def sync_baseline_tariff_fields(
    target_fin: CombinedFinancialConfig,
    source_fin: CombinedFinancialConfig,
) -> CombinedFinancialConfig:
    """
    Returns a copy of `target_fin` with currency, Pillar 1-4 tariff rates, and 15Y lifecycle
    yardsticks synchronized from `source_fin`, preserving scenario-specific hardware quotes.
    """
    updated = copy.deepcopy(target_fin)
    for fname in _BASELINE_TARIFF_FIELDS:
        setattr(updated, fname, copy.deepcopy(getattr(source_fin, fname, None)))
    return updated


def build_bundle_rules_tuple(rules_cfg: InteractionRulesConfig) -> Tuple:
    """Returns the canonical immutable tuple for `InteractionRulesConfig`."""
    return (
        rules_cfg.rule1_peak_priority,
        rules_cfg.rule2_battery_strategy,
        round(float(rules_cfg.peak_reserve_soc_pct), 2),
        rules_cfg.rule3_charging_sources,
    )


def build_bundle_physical_sys_tuple(sys_cfg: CombinedSystemConfig) -> Tuple:
    """Returns the canonical immutable tuple of all physical system parameters."""
    return (
        ENGINE_VERSION,
        bool(sys_cfg.enable_grid),
        round(float(sys_cfg.grid_limit_kw), 2),
        bool(sys_cfg.enable_solar),
        round(float(sys_cfg.latitude), 4),
        round(float(sys_cfg.longitude), 4),
        round(float(sys_cfg.tilt_deg), 2),
        round(float(sys_cfg.azimuth_deg), 2),
        sys_cfg.solar_sizing_method,
        round(float(sys_cfg.solar_kwp), 2),
        int(getattr(sys_cfg, "solar_panel_count", 333)),
        round(float(sys_cfg.panel_wp), 1),
        str(getattr(sys_cfg, "solar_technology", "TOPCon")),
        round(float(getattr(sys_cfg, "solar_temp_coeff_pct_c", -0.29)), 3),
        round(float(getattr(sys_cfg, "solar_annual_deg_pct", 0.40)), 3),
        round(float(sys_cfg.dc_ac_ratio), 3),
        round(float(sys_cfg.target_consumption_share_pct), 2),
        round(float(sys_cfg.inverter_ac_limit_kw), 2),
        bool(getattr(sys_cfg, "disable_solar_inverter_limit", False)),
        round(float(sys_cfg.inverter_efficiency_pct), 2),
        str(getattr(sys_cfg, "solar_weather_mode", "single_year")),
        int(getattr(sys_cfg, "solar_weather_year", 2025)),
        bool(sys_cfg.enable_battery),
        str(getattr(sys_cfg, "battery_technology", "LFP (Lithium Iron Phosphate)")),
        round(float(sys_cfg.battery_capacity_kwh), 2),
        round(float(sys_cfg.battery_power_kw), 2),
        round(float(sys_cfg.min_soc_pct), 2),
        round(float(sys_cfg.max_soc_pct), 2),
        round(float(sys_cfg.round_trip_efficiency_pct), 2),
        round(float(getattr(sys_cfg, "battery_annual_deg_pct", 1.5)), 3),
        bool(sys_cfg.enable_generator),
        round(float(sys_cfg.generator_rated_kw), 2),
        round(float(sys_cfg.generator_min_load_pct), 2),
        str(sys_cfg.fuel_type),
        round(float(sys_cfg.gen_min_runtime_minutes), 1),
    )


def build_bundle_bess_sizing_fp(
    load_series: Any,
    sys_cfg: CombinedSystemConfig,
    rules_cfg: InteractionRulesConfig,
) -> Tuple:
    """Matches `subtab3_battery.py` `bess_sizing_fp` 1:1."""
    return (
        ENGINE_VERSION,
        build_load_fingerprint_from_series(load_series),
        bool(sys_cfg.enable_grid),
        round(float(sys_cfg.grid_limit_kw), 2),
        bool(sys_cfg.enable_solar),
        round(float(sys_cfg.latitude), 4),
        round(float(sys_cfg.longitude), 4),
        sys_cfg.solar_sizing_method,
        round(float(sys_cfg.solar_kwp), 2),
        int(getattr(sys_cfg, "solar_panel_count", 333)),
        round(float(sys_cfg.panel_wp), 1),
        str(getattr(sys_cfg, "solar_technology", "TOPCon")),
        round(float(getattr(sys_cfg, "solar_temp_coeff_pct_c", -0.29)), 3),
        round(float(sys_cfg.target_consumption_share_pct), 2),
        round(float(sys_cfg.inverter_ac_limit_kw), 2),
        bool(getattr(sys_cfg, "disable_solar_inverter_limit", False)),
        round(float(sys_cfg.inverter_efficiency_pct), 2),
        str(getattr(sys_cfg, "solar_weather_mode", "single_year")),
        int(getattr(sys_cfg, "solar_weather_year", 2025)),
        bool(sys_cfg.enable_generator),
        round(float(sys_cfg.generator_rated_kw), 2),
        round(float(sys_cfg.generator_min_load_pct), 2),
        round(float(sys_cfg.min_soc_pct), 2),
        round(float(sys_cfg.max_soc_pct), 2),
        round(float(sys_cfg.round_trip_efficiency_pct), 2),
        build_bundle_rules_tuple(rules_cfg),
    )


def build_bundle_bess_cov_fp(
    bess_sizing_fp: Tuple,
    is_sa: bool,
    include_gen: bool,
    req_power: float,
    req_gross: float,
) -> Tuple:
    """Matches `subtab3_battery.py` `cov_fp` 1:1."""
    return (
        COVERAGE_CURVE_SCHEMA,
        bess_sizing_fp,
        bool(is_sa),
        bool(include_gen),
        round(float(req_power), 1),
        round(float(req_gross), 1),
    )


def build_bundle_gen_sizing_fp(
    load_series: Any,
    sys_cfg: CombinedSystemConfig,
    rules_cfg: InteractionRulesConfig,
) -> Tuple:
    """Matches `subtab4_generator.py` `gen_sizing_fp` 1:1."""
    return (
        ENGINE_VERSION,
        build_load_fingerprint_from_series(load_series),
        bool(sys_cfg.enable_grid),
        round(float(sys_cfg.grid_limit_kw), 2),
        bool(sys_cfg.enable_solar),
        round(float(sys_cfg.latitude), 4),
        round(float(sys_cfg.longitude), 4),
        sys_cfg.solar_sizing_method,
        round(float(sys_cfg.solar_kwp), 2),
        int(getattr(sys_cfg, "solar_panel_count", 333)),
        round(float(sys_cfg.panel_wp), 1),
        str(getattr(sys_cfg, "solar_technology", "TOPCon")),
        round(float(getattr(sys_cfg, "solar_temp_coeff_pct_c", -0.29)), 3),
        round(float(sys_cfg.target_consumption_share_pct), 2),
        round(float(sys_cfg.inverter_ac_limit_kw), 2),
        bool(getattr(sys_cfg, "disable_solar_inverter_limit", False)),
        round(float(sys_cfg.inverter_efficiency_pct), 2),
        str(getattr(sys_cfg, "solar_weather_mode", "single_year")),
        int(getattr(sys_cfg, "solar_weather_year", 2025)),
        bool(sys_cfg.enable_battery),
        round(float(sys_cfg.battery_capacity_kwh), 2),
        round(float(sys_cfg.battery_power_kw), 2),
        round(float(sys_cfg.min_soc_pct), 2),
        round(float(sys_cfg.max_soc_pct), 2),
        round(float(sys_cfg.round_trip_efficiency_pct), 2),
        build_bundle_rules_tuple(rules_cfg),
    )


def inject_unit_solar_cache_entry(
    latitude: float,
    longitude: float,
    tilt_deg: float,
    azimuth_deg: float,
    dc_ac_ratio: float,
    weather_mode: str,
    selected_year: int,
    unit_profile: np.ndarray,
    spec_yield: float,
    source_label: str,
    technology_preset: str = "TOPCon",
    temp_coefficient_pct_c: float = -0.29,
) -> None:
    """
    Populates `simulation.solar.profile._UNIT_SOLAR_CACHE` with restored 15-min unit solar
    profile so subsequent interactive adjustments after bundle upload require zero network calls.
    """
    ratio = max(1.0, min(2.0, float(dc_ac_ratio)))
    w_mode = "single_year" if str(weather_mode) == "single_year" else "TMY"
    w_year = int(selected_year) if w_mode == "single_year" else 0
    arr = np.asarray(unit_profile, dtype=float).copy()
    val = (arr, round(float(spec_yield), 1), str(source_label))
    tech_key = str(technology_preset or "TOPCon")
    temp_c = round(float(temp_coefficient_pct_c), 3)

    hemisphere_az = 180.0 if float(latitude) >= 0.0 else 0.0
    for az in {round(float(azimuth_deg), 1), round(hemisphere_az, 1)}:
        key = (
            round(float(latitude), 3),
            round(float(longitude), 3),
            round(float(tilt_deg), 1),
            az,
            round(ratio, 2),
            w_mode,
            w_year,
            tech_key,
            temp_c,
        )
        _solar_profile_mod._UNIT_SOLAR_CACHE[key] = val
