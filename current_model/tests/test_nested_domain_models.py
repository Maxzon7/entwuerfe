"""
Unit tests for Phase 5 nested domain sub-models (`SystemConfig`, `FinancialConfig`,
`SimulationResult`) and the `.dracscen` legacy/nested schema adapter.
"""

from dataclasses import asdict
import os
import sys
import unittest
import numpy as np
import pandas as pd

_REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
_WORKSPACE_ROOT = os.path.abspath(os.path.join(_REPO_ROOT, ".."))
for _p in (_WORKSPACE_ROOT, _REPO_ROOT):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from current_model.ui_sandbox.Combined_sandbox.domain.models import (
    BatteryConfig,
    CombinedFinancialConfig,
    CombinedSystemConfig,
    FinancialConfig,
    GeneratorConfig,
    GridConfig,
    HardwareCostConfig,
    InteractionRulesConfig,
    LifecycleConfig,
    MarketAndPillarsConfig,
    SimulationResult,
    SolarConfig,
    SystemConfig,
    TariffConfig,
)
from current_model.ui_sandbox.Combined_sandbox.scenarios import (
    flatten_financial_config_dict,
    flatten_system_config_dict,
    nest_financial_config_dict,
    nest_system_config_dict,
)
from current_model.ui_sandbox.Combined_sandbox.scenarios.serializers import _dataclass_from_dict
from current_model.ui_sandbox.Combined_sandbox.simulation.dispatch import (
    simulate_combined_system_dispatch,
)
from current_model.ui_sandbox.Combined_sandbox.simulation.finance import (
    evaluate_combined_financials,
)


class TestNestedDomainModels(unittest.TestCase):
    """Verifies flat/nested equivalence, roundtrips, and simulation result views."""

    def test_system_config_nested_getters_setters_and_roundtrip(self):
        self.assertIs(SystemConfig, CombinedSystemConfig)
        grid = GridConfig(enabled=True, limit_kw=250.0)
        solar = SolarConfig(
            enabled=True,
            site_preset="Custom GPS",
            latitude=-32.89,
            longitude=-68.84,
            elevation_m=750.0,
            tilt_deg=28.0,
            azimuth_deg=0.0,
            sizing_method="direct_kwp",
            kwp=320.0,
            panel_count=580,
            panel_wp=550.0,
            technology="HJT",
            temp_coeff_pct_c=-0.24,
            annual_deg_pct=0.35,
            dc_ac_ratio=1.22,
            target_consumption_share_pct=45.0,
            inverter_ac_limit_kw=260.0,
            disable_inverter_limit=False,
            inverter_efficiency_pct=98.5,
            weather_mode="TMY",
            weather_year=2024,
        )
        battery = BatteryConfig(
            enabled=True,
            technology="NMC",
            capacity_kwh=600.0,
            power_kw=300.0,
            min_soc_pct=15.0,
            max_soc_pct=90.0,
            round_trip_efficiency_pct=88.0,
            annual_deg_pct=1.8,
        )
        generator = GeneratorConfig(
            enabled=True,
            rated_kw=220.0,
            min_load_pct=30.0,
            fuel_type="Natural Gas",
            slope_per_kwh=0.28,
            intercept_per_kw_rated=0.03,
            min_runtime_minutes=45,
            annual_deg_pct=0.2,
        )

        cfg = SystemConfig.from_nested(
            grid=grid,
            solar=solar,
            battery=battery,
            generator=generator,
            enable_financials=True,
        )
        self.assertEqual(cfg.grid, grid)
        self.assertEqual(cfg.solar, solar)
        self.assertEqual(cfg.battery, battery)
        self.assertEqual(cfg.generator, generator)
        self.assertTrue(cfg.enable_financials)
        self.assertEqual(cfg.grid_limit_kw, 250.0)
        self.assertEqual(cfg.solar_kwp, 320.0)
        self.assertEqual(cfg.battery_capacity_kwh, 600.0)
        self.assertEqual(cfg.generator_rated_kw, 220.0)

        nested_dict = cfg.to_nested_dict()
        rebuilt = _dataclass_from_dict(CombinedSystemConfig, nested_dict)
        self.assertEqual(asdict(rebuilt), asdict(cfg))

    def test_financial_config_nested_getters_setters_and_roundtrip(self):
        self.assertIs(FinancialConfig, CombinedFinancialConfig)
        market = MarketAndPillarsConfig(
            currency_code="ARS",
            market_mode="single_utility",
            enable_supplier=False,
            enable_dso=True,
            enable_metering=False,
            enable_taxes=True,
        )
        tariffs = TariffConfig(
            dso_capacity_fee_eur_kw_month=4500.0,
            dso_peak_demand_fee_eur_kw_month=9200.0,
            dso_enable_three_window_tou=True,
            dso_transport_peak_eur_kwh=125.0,
            dso_transport_offpeak_eur_kwh=85.0,
            dso_transport_shoulder_eur_kwh=102.0,
            dso_bill_peak_on_pico_only=True,
            strict_grid_congestion_mode=True,
            vat_rate_pct=27.0,
            vat_applies_to_levies=False,
            grid_energy_price_eur_kwh=None,
        )
        hardware = HardwareCostConfig(
            solar_lump_sum_capex_eur=250000000.0,
            solar_pricing_mode_ui="lump_sum",
            battery_capex_eur_kwh=310000.0,
            enable_battery_augmentation=False,
            generator_cost_model="Monthly Rental (OPEX)",
            generator_rental_active_months_only=True,
            generator_pricing_mode_ui="rental",
        )
        lifecycle = LifecycleConfig(
            discount_rate_pct=11.0,
            analysis_horizon_years=20,
            unified_inflation_mode=False,
            tariff_escalation_pct_pa=4.0,
            om_inflation_pct_pa=3.0,
            subsidy_mode="pct_of_capex",
            subsidy_pct=15.0,
            include_residual_value=True,
        )

        fin = FinancialConfig.from_nested(
            market=market,
            tariffs=tariffs,
            hardware=hardware,
            lifecycle=lifecycle,
        )
        self.assertEqual(fin.market, market)
        self.assertEqual(fin.tariffs, tariffs)
        self.assertEqual(fin.hardware, hardware)
        self.assertEqual(fin.lifecycle, lifecycle)
        self.assertFalse(fin.enable_pillar_1_supplier)
        self.assertIsNone(fin.grid_energy_price_eur_kwh)
        self.assertEqual(fin.analysis_horizon_years, 20)

        nested_dict = fin.to_nested_dict()
        rebuilt = _dataclass_from_dict(CombinedFinancialConfig, nested_dict)
        self.assertEqual(asdict(rebuilt), asdict(fin))

    def test_schema_adapter_legacy_flat_and_nested_roundtrip(self):
        sys_cfg = CombinedSystemConfig(
            grid_limit_kw=140.0,
            solar_kwp=210.0,
            battery_capacity_kwh=280.0,
            generator_rated_kw=95.0,
            enable_financials=True,
        )
        flat_sys = asdict(sys_cfg)
        nested_sys = nest_system_config_dict(sys_cfg)
        self.assertEqual(
            _dataclass_from_dict(CombinedSystemConfig, flat_sys),
            sys_cfg,
        )
        self.assertEqual(
            flatten_system_config_dict(nested_sys),
            flat_sys,
        )

        fin_cfg = CombinedFinancialConfig(
            currency_code="USD",
            supplier_pricing_mode="dual_tou",
            battery_lump_sum_capex_eur=125000.0,
            subsidy_mode="fixed_amount",
            subsidy_fixed_eur=18000.0,
        )
        flat_fin = asdict(fin_cfg)
        nested_fin = nest_financial_config_dict(fin_cfg)
        self.assertEqual(
            _dataclass_from_dict(CombinedFinancialConfig, flat_fin),
            fin_cfg,
        )
        self.assertEqual(
            flatten_financial_config_dict(nested_fin),
            flat_fin,
        )

    def test_simulation_result_nested_timeseries_and_financials_views(self):
        ts = pd.date_range("2025-01-01 00:00", periods=96 * 7, freq="15min")
        load_kw = np.full(len(ts), 120.0, dtype=float)
        load_kw[32:48] = 240.0
        sys_cfg = SystemConfig(
            grid_limit_kw=180.0,
            enable_solar=True,
            solar_sizing_method="direct_kwp",
            solar_kwp=50.0,
            enable_battery=True,
            battery_capacity_kwh=100.0,
            battery_power_kw=70.0,
            enable_generator=False,
            enable_financials=True,
        )
        fin_cfg = FinancialConfig()
        sim_res = simulate_combined_system_dispatch(
            load_kw=load_kw,
            timestamps=ts,
            system_cfg=sys_cfg,
            rules_cfg=InteractionRulesConfig(),
        )
        self.assertIsInstance(sim_res, SimulationResult)
        evaluate_combined_financials(sim_res, fin_cfg)

        ts_view = sim_res.timeseries
        fin_view = sim_res.financials
        self.assertIs(ts_view.timestamps, sim_res.timestamps)
        self.assertIs(ts_view.grid_import_kw, sim_res.grid_import_kw)
        self.assertIs(ts_view.bess_soc_pct, sim_res.bess_soc_pct)
        self.assertIs(fin_view.config, sim_res.financial_config)
        self.assertIs(fin_view.kpis, sim_res.financial_kpis)
        self.assertIs(fin_view.monthly_cost_df, sim_res.monthly_cost_df)


if __name__ == "__main__":
    unittest.main()
