"""
Widget synchronization payload builders for restoring scenarios & `.dracscen` bundles
(`ui_sandbox/Combined_sandbox/scenarios/restore_sync.py`).
"""

import copy
from typing import Any, Dict, Tuple
import numpy as np

from ..domain.models import (
    CombinedFinancialConfig,
    CombinedScenarioSnapshot,
    CombinedSystemConfig,
)
from ..domain.presets import SOLAR_SITE_PRESETS
from ..simulation.battery.overload import determine_smart_modular_units


def _resolve_solar_site_labels(sys_cfg: CombinedSystemConfig) -> Tuple[str, str]:
    """Resolves `(preset_choice, site_display_name)` matching Sub-Tab 2 location selectors."""
    if sys_cfg.site_preset in SOLAR_SITE_PRESETS:
        p = SOLAR_SITE_PRESETS[sys_cfg.site_preset]
        if (
            abs(float(p["latitude"]) - float(sys_cfg.latitude)) < 1e-3
            and abs(float(p["longitude"]) - float(sys_cfg.longitude)) < 1e-3
        ):
            return str(sys_cfg.site_preset), str(p["name"])
    for p_key, p_data in SOLAR_SITE_PRESETS.items():
        if (
            abs(float(p_data["latitude"]) - float(sys_cfg.latitude)) < 1e-3
            and abs(float(p_data["longitude"]) - float(sys_cfg.longitude)) < 1e-3
        ):
            return str(p_key), str(p_data["name"])
    return (
        "Custom GPS Coordinates",
        f"Custom ({float(sys_cfg.latitude):.4f}°N, {float(sys_cfg.longitude):.4f}°E)",
    )


def _bill_mode_label_for_fin_cfg(fin_cfg: CombinedFinancialConfig) -> str:
    """Maps `market_mode` to Sub-Tab 6.1 Bill Structure selector label."""
    mode = str(getattr(fin_cfg, "market_mode", "unbundled_4_pillar")).lower()
    if "single" in mode:
        return "Single Utility Company (1 Combined Bill — Argentina EDEMSA)"
    if "custom" in mode:
        return "Custom Bill Parts"
    return "Separate Suppliers (4-Part Bill — NL / EU)"


def build_restore_widget_sync_payload(
    snapshot: CombinedScenarioSnapshot,
    current_dso_tou_v: int = 0,
) -> Dict[str, Any]:
    """
    Produces complete deep-copied configuration objects plus staged widget sync dictionaries
    (`comb_pending_mix_widget_sync`, `comb_pending_solar_widget_sync`, `comb_pending_fin_widget_sync`)
    so restoring a snapshot updates Level 1 and Sub-Tabs 2-6 safely prior to widget instantiation.
    """
    sys_cfg = copy.deepcopy(snapshot.system_config)
    rules_cfg = copy.deepcopy(snapshot.rules_config)
    fin_cfg = copy.deepcopy(snapshot.financial_config)
    for k, v in CombinedFinancialConfig().__dict__.items():
        if not hasattr(fin_cfg, k):
            setattr(fin_cfg, k, v)

    if sys_cfg.enable_battery and sys_cfg.battery_capacity_kwh > 0.0:
        units, unit_kwh = determine_smart_modular_units(float(sys_cfg.battery_capacity_kwh))
    else:
        units, unit_kwh = (2, 50.0)

    eff_sol_share = (
        float(sys_cfg.target_consumption_share_pct)
        if sys_cfg.solar_sizing_method == "target_share_pct"
        else float(getattr(snapshot.solar_derivation, "effective_share_pct", sys_cfg.target_consumption_share_pct))
    )
    sol_slider_val = int(round(np.clip(eff_sol_share if sys_cfg.enable_solar else 0.0, 0.0, 150.0)))

    preset_choice, site_name = _resolve_solar_site_labels(sys_cfg)
    default_inv_ac = float(max(0.0, float(sys_cfg.inverter_ac_limit_kw)))

    mix_widget_sync: Dict[str, Any] = {
        # Level 1 Overview Bar
        "comb_grid_limit_input": float(max(10.0, sys_cfg.grid_limit_kw)),
        "comb_enable_solar_toggle": bool(sys_cfg.enable_solar),
        "comb_enable_battery_toggle": bool(sys_cfg.enable_battery),
        "comb_enable_generator_toggle": bool(sys_cfg.enable_generator),
        "comb_enable_financials_toggle": bool(sys_cfg.enable_financials),
        # Sub-Tab 3 Battery
        "comb_bess_lock_05c": False,
        "comb_bess_lock_05c_box": False,
        "comb_bess_unit_count": int(units),
        "comb_bess_unit_kwh": float(unit_kwh),
        "comb_bess_unit_count_num": int(units),
        "comb_bess_unit_kwh_num": float(unit_kwh),
        "comb_battery_power_kw_num": float(max(1.0, sys_cfg.battery_power_kw)),
        "comb_battery_tech_select": str(getattr(sys_cfg, "battery_technology", "LFP (Lithium Iron Phosphate)")),
        "comb_battery_rte_slider": int(round(np.clip(sys_cfg.round_trip_efficiency_pct, 70.0, 98.0))),
        "comb_battery_min_soc_slider": int(round(np.clip(sys_cfg.min_soc_pct, 0.0, 40.0))),
        "comb_battery_max_soc_slider": int(round(np.clip(sys_cfg.max_soc_pct, 60.0, 100.0))),
        "comb_bess_user_configured": True,
        # Sub-Tab 4 Generator
        "comb_generator_rated_kw_num": float(max(10.0, sys_cfg.generator_rated_kw)),
        "comb_generator_fuel_type_select": str(sys_cfg.fuel_type),
        "comb_generator_min_load_num": int(round(np.clip(sys_cfg.generator_min_load_pct, 15.0, 50.0))),
        # Sub-Tab 5 System Mix & Rules
        "comb_mix_grid_limit_num": float(max(10.0, sys_cfg.grid_limit_kw)),
        "comb_mix_solar_share_slider": sol_slider_val,
        "comb_mix_bess_kwh_num": float(sys_cfg.battery_capacity_kwh if sys_cfg.enable_battery else 0.0),
        "comb_mix_bess_kw_num": float(sys_cfg.battery_power_kw if sys_cfg.enable_battery else 0.0),
        "comb_mix_gen_kw_num": float(sys_cfg.generator_rated_kw if sys_cfg.enable_generator else 0.0),
        "comb_rule1_select": str(rules_cfg.rule1_peak_priority),
        "comb_rule2_select": str(rules_cfg.rule2_battery_strategy),
        "comb_rule2_reserve_slider": int(round(np.clip(rules_cfg.peak_reserve_soc_pct, 10.0, 90.0))),
        "comb_rule3_select": str(rules_cfg.rule3_charging_sources),
    }

    solar_widget_sync: Dict[str, Any] = {
        "comb_solar_lat": float(sys_cfg.latitude),
        "comb_solar_lon": float(sys_cfg.longitude),
        "comb_solar_site_name": site_name,
        "comb_solar_preset_choice": preset_choice,
        "comb_solar_preset_select": preset_choice,
        "comb_solar_weather_mode_sel": (
            "Specific Year (Solar Data)"
            if str(getattr(sys_cfg, "solar_weather_mode", "single_year")) == "single_year"
            else "Typical Year (PVGIS TMY)"
        ),
        "comb_solar_weather_year_sel": int(getattr(sys_cfg, "solar_weather_year", 2025)),
        "comb_solar_sizing_radio": (
            "% of Annual Consumption"
            if sys_cfg.solar_sizing_method == "target_share_pct"
            else ("Panel Count (#)" if sys_cfg.solar_sizing_method == "panel_count" else "Direct Size (kWp)")
        ),
        "comb_solar_target_share_num": float(np.clip(sys_cfg.target_consumption_share_pct, 0.1, 1000.0)),
        "comb_solar_direct_kwp_num": float(max(0.1, sys_cfg.solar_kwp)),
        "comb_solar_panel_count_num": int(max(1, int(getattr(sys_cfg, "solar_panel_count", 333)))),
        "comb_solar_tech_select": str(getattr(sys_cfg, "solar_technology", "TOPCon")),
        "comb_solar_panel_wp_num": float(np.clip(float(sys_cfg.panel_wp), 100.0, 1000.0)),
        "comb_solar_temp_coeff_num": float(np.clip(float(getattr(sys_cfg, "solar_temp_coeff_pct_c", -0.29)), -0.80, 0.0)),
        "comb_solar_disable_inv_limit_chk": bool(getattr(sys_cfg, "disable_solar_inverter_limit", False)),
        "comb_solar_inv_ac_limit_num": float(max(0.0, default_inv_ac)),
        "comb_solar_inv_eff_num": int(round(np.clip(sys_cfg.inverter_efficiency_pct, 85.0, 100.0))),
    }

    fin_widget_sync: Dict[str, Any] = {
        "comb_strict_congestion_toggle": bool(fin_cfg.strict_grid_congestion_mode),
        "comb_fin_bill_mode_sel": _bill_mode_label_for_fin_cfg(fin_cfg),
        "comb_fin_curr_sel": str(getattr(fin_cfg, "currency_code", "EUR") or "EUR"),
        "comb_fin_en_p1_chk": bool(fin_cfg.enable_pillar_1_supplier),
        "comb_fin_en_p2_chk": bool(fin_cfg.enable_pillar_2_dso),
        "comb_fin_en_p3_chk": bool(fin_cfg.enable_pillar_3_metering),
        "comb_fin_en_p4_chk": bool(fin_cfg.enable_pillar_4_taxes),
        "comb_fin_supp_mode": (
            "Dual TOU Rate (Peak HT / Off-Peak NT)"
            if fin_cfg.supplier_pricing_mode == "dual_tou"
            else "Single Flat Rate"
        ),
        "comb_fin_supp_kwh": float(fin_cfg.supplier_energy_price_eur_kwh),
        "comb_fin_supp_ht": float(fin_cfg.supplier_peak_ht_eur_kwh),
        "comb_fin_supp_nt": float(fin_cfg.supplier_offpeak_nt_eur_kwh),
        "comb_fin_supp_gvo": float(fin_cfg.supplier_gvo_surcharge_eur_kwh),
        "comb_fin_supp_fix": float(fin_cfg.supplier_fixed_fee_eur_month),
        "comb_fin_solar_fi": float(fin_cfg.solar_export_feed_in_eur_kwh),
        "comb_fin_dso_conn": float(fin_cfg.dso_connection_fee_eur_month),
        "comb_fin_dso_fix": float(fin_cfg.dso_fixed_fee_eur_month),
        "comb_fin_dso_cap": float(fin_cfg.dso_capacity_fee_eur_kw_month),
        "comb_fin_dso_peak": float(fin_cfg.dso_peak_demand_fee_eur_kw_month),
        "comb_fin_dso_vol": float(fin_cfg.dso_transport_eur_kwh),
        "comb_fin_dso_3win_chk": bool(fin_cfg.dso_enable_three_window_tou),
        "comb_fin_dso_pen": float(fin_cfg.grid_overload_penalty_eur_kw),
        "comb_fin_dso_pen_chk": bool(fin_cfg.dso_enable_excess_capacity_penalty),
        "comb_fin_dso_breach_adj": bool(fin_cfg.dso_adjust_capacity_on_breach),
        "comb_fin_dso_pico_only": bool(fin_cfg.dso_bill_peak_on_pico_only),
        "comb_fin_dso_reg_adj": float(fin_cfg.dso_regulatory_adjustments_eur_month),
        "comb_fin_avoided_trafo": float(fin_cfg.avoided_transformer_rent_eur_month),
        "comb_fin_meter_fix": float(fin_cfg.metering_fixed_fee_eur_month),
        "comb_fin_tax_kwh": float(fin_cfg.energy_tax_eur_kwh),
        "comb_fin_tax_pct": float(fin_cfg.tax_surcharge_pct),
        "comb_fin_tax_credit": float(fin_cfg.annual_tax_reduction_credit_eur),
        "comb_fin_vat_pct": float(fin_cfg.vat_rate_pct),
        "comb_fin_vat_levies_chk": bool(fin_cfg.vat_applies_to_levies),
        # Hardware CAPEX & OPEX (Sub-Tab 6.2)
        "comb_fin_sol_turnkey": float(fin_cfg.solar_turnkey_eur_kwp),
        "comb_fin_sol_om": float(fin_cfg.solar_om_pct_of_capex),
        "comb_fin_sol_use_detail": bool(fin_cfg.solar_use_detailed_breakdown),
        "comb_fin_sol_mod": float(fin_cfg.solar_modules_eur_wp),
        "comb_fin_sol_inv": float(fin_cfg.solar_inverter_eur_w),
        "comb_fin_sol_mnt": float(fin_cfg.solar_mounting_eur_wp),
        "comb_fin_sol_lump_capex": float(fin_cfg.solar_lump_sum_capex_eur),
        "comb_fin_sol_lump_om": float(fin_cfg.solar_lump_sum_om_eur_year),
        "comb_fin_bat_rack": float(fin_cfg.battery_capex_eur_kwh),
        "comb_fin_bat_inv": float(fin_cfg.battery_capex_eur_kw),
        "comb_fin_bat_bop": float(fin_cfg.battery_fixed_bop_eur),
        "comb_fin_bat_om": float(fin_cfg.battery_om_pct_of_capex),
        "comb_fin_bat_aug_chk": bool(fin_cfg.enable_battery_augmentation),
        "comb_fin_bat_aug_yr": int(fin_cfg.battery_augmentation_year),
        "comb_fin_bat_aug_pct": float(fin_cfg.battery_augmentation_pct_of_racks),
        "comb_fin_bat_aug_lump": float(fin_cfg.battery_augmentation_lump_sum_eur),
        "comb_fin_bat_lump_capex": float(fin_cfg.battery_lump_sum_capex_eur),
        "comb_fin_bat_lump_om": float(fin_cfg.battery_lump_sum_om_eur_year),
        "comb_fin_gen_model": str(fin_cfg.generator_cost_model),
        "comb_fin_gen_capex": float(fin_cfg.generator_capex_eur),
        "comb_fin_gen_rent": float(fin_cfg.generator_rental_eur_month),
        "comb_fin_gen_rent_active_only": bool(fin_cfg.generator_rental_active_months_only),
        "comb_fin_gen_fuel": float(fin_cfg.fuel_price_eur_per_unit),
        "comb_fin_gen_maint": float(fin_cfg.generator_maintenance_eur_per_hour),
        "comb_fin_gen_lump_capex": float(fin_cfg.generator_lump_sum_capex_eur),
        "comb_fin_gen_lump_svc": float(fin_cfg.generator_lump_sum_service_opex_eur_year),
        "comb_fin_avoided_upgrade": (
            0.0 if fin_cfg.strict_grid_congestion_mode else float(fin_cfg.avoided_grid_upgrade_capex_eur)
        ),
        # Long-Term Projection (Sub-Tab 6.3)
        "comb_fin_tariff_esc": float(fin_cfg.tariff_escalation_pct_pa),
        "comb_fin_om_inf": float(fin_cfg.om_inflation_pct_pa),
        "comb_fin_sys_deg": float(fin_cfg.system_degradation_pct_pa),
        "comb_fin_disc_rate": float(fin_cfg.discount_rate_pct),
        "comb_fin_dso_tou_v": int(current_dso_tou_v) + 1,
    }

    return {
        "system_config": sys_cfg,
        "rules_config": rules_cfg,
        "financial_config": fin_cfg,
        "comb_pending_mix_widget_sync": mix_widget_sync,
        "comb_pending_solar_widget_sync": solar_widget_sync,
        "comb_pending_fin_widget_sync": fin_widget_sync,
    }
