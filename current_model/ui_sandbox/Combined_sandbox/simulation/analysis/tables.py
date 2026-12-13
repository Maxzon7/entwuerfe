"""
Physical component summary and 12-month technical balance table builders.
"""

import numpy as np
import pandas as pd

from ...domain.constants import MONTH_NAMES_SHORT
from ...domain.models import (
    CombinedSystemConfig,
    CombinedTechnicalKPIs,
    SolarDerivationInfo,
)


def build_component_summary_table(
    system_cfg: CombinedSystemConfig,
    solar_derivation: SolarDerivationInfo,
    kpis: CombinedTechnicalKPIs,
    solar_gen_kw: np.ndarray,
    bess_discharge_kw: np.ndarray,
    gen_output_kw: np.ndarray,
) -> pd.DataFrame:
    """
    Builds the physical/technical Component & Scenario Summary Table.
    Rows: Grid, Solar, Battery, Generator, Combined system, Current situation.
    """
    denom = max(1.0, kpis.annual_consumption_kwh)
    grid_direct_share = (kpis.grid_supplied_to_load_kwh / denom) * 100.0
    solar_direct_share = (kpis.solar_direct_kwh / denom) * 100.0
    bess_dis_share = (kpis.battery_total_discharged_kwh / denom) * 100.0
    gen_load_share = (kpis.generator_to_load_kwh / denom) * 100.0

    rows = [
        {
            "Component": "Grid",
            "Status": "Active",
            "Installed Size": f"{kpis.grid_limit_kw:,.0f} kW limit",
            "Energy Supplied (kWh/year)": f"{kpis.grid_supplied_to_load_kwh:,.0f} kWh (Total Import: {kpis.grid_import_total_kwh:,.0f} kWh)",
            "Share of Consumption (%)": f"{grid_direct_share:.1f}%",
            "Peak Power (kW)": f"{kpis.new_grid_peak_kw:,.1f} kW",
            "Technical Operation": (
                f"Limit Met ({kpis.remaining_overload_hours:.1f} hrs overload)"
                if kpis.grid_limit_met
                else f"Overload: {kpis.remaining_overload_hours:.1f} hrs ({kpis.remaining_overload_kwh:,.0f} kWh)"
            ),
        },
        {
            "Component": "Solar",
            "Status": "Active" if system_cfg.enable_solar else "Disabled",
            "Installed Size": f"{solar_derivation.installed_kwp:,.1f} kWp ({solar_derivation.panel_count:,} panels)" if system_cfg.enable_solar else "0.0 kWp",
            "Energy Supplied (kWh/year)": (
                f"{kpis.solar_direct_kwh:,.0f} kWh direct (+ {kpis.solar_via_battery_kwh:,.0f} kWh via Battery)"
                if system_cfg.enable_solar
                else "0 kWh"
            ),
            "Share of Consumption (%)": f"{solar_direct_share:.1f}% direct ({kpis.solar_supply_share_pct:.1f}% total)" if system_cfg.enable_solar else "0.0%",
            "Peak Power (kW)": f"{float(np.max(solar_gen_kw)):,.1f} kW" if (system_cfg.enable_solar and len(solar_gen_kw) > 0) else "0.0 kW",
            "Technical Operation": (
                f"Total Gen: {kpis.solar_total_generation_kwh:,.0f} kWh | Export: {kpis.solar_export_kwh:,.0f} kWh"
                if system_cfg.enable_solar
                else "Disabled"
            ),
        },
        {
            "Component": "Battery",
            "Status": "Active" if system_cfg.enable_battery else "Disabled",
            "Installed Size": f"{system_cfg.battery_capacity_kwh:,.0f} kWh / {system_cfg.battery_power_kw:,.0f} kW" if system_cfg.enable_battery else "0 kWh / 0 kW",
            "Energy Supplied (kWh/year)": f"{kpis.battery_total_discharged_kwh:,.0f} kWh discharged" if system_cfg.enable_battery else "0 kWh",
            "Share of Consumption (%)": f"{bess_dis_share:.1f}%" if system_cfg.enable_battery else "0.0%",
            "Peak Power (kW)": f"{float(np.max(bess_discharge_kw)):,.1f} kW" if (system_cfg.enable_battery and len(bess_discharge_kw) > 0) else "0.0 kW",
            "Technical Operation": (
                f"{kpis.battery_equivalent_cycles:.1f} cycles/yr | Chg (Solar: {kpis.battery_charged_from_solar_kwh:,.0f}, Grid: {kpis.battery_charged_from_grid_kwh:,.0f}, Gen: {kpis.battery_charged_from_gen_kwh:,.0f} kWh)"
                if system_cfg.enable_battery
                else "Disabled"
            ),
        },
        {
            "Component": "Generator",
            "Status": "Active" if system_cfg.enable_generator else "Disabled",
            "Installed Size": f"{system_cfg.generator_rated_kw:,.0f} kW ({system_cfg.fuel_type}, Min {system_cfg.generator_min_load_pct:.0f}%)" if system_cfg.enable_generator else "0 kW",
            "Energy Supplied (kWh/year)": f"{kpis.generator_to_load_kwh:,.0f} kWh (+ {kpis.generator_to_battery_kwh:,.0f} kWh to Battery)" if system_cfg.enable_generator else "0 kWh",
            "Share of Consumption (%)": f"{gen_load_share:.1f}%" if system_cfg.enable_generator else "0.0%",
            "Peak Power (kW)": f"{float(np.max(gen_output_kw)):,.1f} kW" if (system_cfg.enable_generator and len(gen_output_kw) > 0) else "0.0 kW",
            "Technical Operation": (
                f"{kpis.generator_runtime_hours:,.1f} hrs/yr ({kpis.generator_starts_count} starts) | Fuel: {kpis.generator_fuel_total:,.0f} {kpis.generator_fuel_unit}"
                if system_cfg.enable_generator
                else "Disabled"
            ),
        },
        {
            "Component": "Combined system",
            "Status": "Active",
            "Installed Size": (
                f"Grid {kpis.grid_limit_kw:,.0f} kW + "
                f"Solar {solar_derivation.installed_kwp if system_cfg.enable_solar else 0.0:,.1f} kWp + "
                f"Battery {system_cfg.battery_capacity_kwh if system_cfg.enable_battery else 0.0:,.0f} kWh / "
                f"{system_cfg.battery_power_kw if system_cfg.enable_battery else 0.0:,.0f} kW + "
                f"Generator {system_cfg.generator_rated_kw if system_cfg.enable_generator else 0.0:,.0f} kW"
            ),
            "Energy Supplied (kWh/year)": f"{kpis.annual_consumption_kwh:,.0f} kWh",
            "Share of Consumption (%)": "100.0%",
            "Peak Power (kW)": f"Grid Peak: {kpis.new_grid_peak_kw:,.1f} kW (-{kpis.peak_reduction_kw:,.1f} kW)",
            "Technical Operation": (
                f"Remaining Overload: {kpis.remaining_overload_hours:.1f} hrs ({kpis.remaining_overload_kwh:,.0f} kWh) | "
                f"Eliminated: {kpis.overload_eliminated_pct:.1f}%"
            ),
        },
        {
            "Component": "Current situation",
            "Status": "Baseline",
            "Installed Size": f"Grid Limit {kpis.grid_limit_kw:,.0f} kW (Grid only)",
            "Energy Supplied (kWh/year)": f"{kpis.annual_consumption_kwh:,.0f} kWh (100% Grid)",
            "Share of Consumption (%)": "100.0%",
            "Peak Power (kW)": f"Grid Peak: {kpis.original_peak_kw:,.1f} kW",
            "Technical Operation": (
                f"Baseline Overload: {kpis.baseline_overload_hours:.1f} hrs ({kpis.baseline_overload_kwh:,.0f} kWh)"
            ),
        },
    ]

    return pd.DataFrame(rows)


def build_monthly_balance_table(
    timestamps: pd.DatetimeIndex,
    load_kw: np.ndarray,
    grid_limit_kw: float,
    solar_gen_kw: np.ndarray,
    solar_direct_kw: np.ndarray,
    solar_export_kw: np.ndarray,
    bess_discharge_kw: np.ndarray,
    gen_output_kw: np.ndarray,
    gen_running_mask: np.ndarray,
    gen_fuel_step: np.ndarray,
    grid_import_kw: np.ndarray,
    unmet_overload_kw: np.ndarray,
    step_hours: float = 0.25,
) -> pd.DataFrame:
    """Builds the 12-month technical energy & peak balance table via vectorized np.bincount & np.maximum.at."""
    if len(load_kw) == 0:
        return pd.DataFrame()

    m_idx = timestamps.month.to_numpy(dtype=np.intp) - 1
    counts = np.bincount(m_idx, minlength=12)

    cons_m = np.bincount(m_idx, weights=load_kw, minlength=12) * step_hours
    s_gen_m = np.bincount(m_idx, weights=solar_gen_kw, minlength=12) * step_hours
    s_dir_m = np.bincount(m_idx, weights=solar_direct_kw, minlength=12) * step_hours
    s_exp_m = np.bincount(m_idx, weights=solar_export_kw, minlength=12) * step_hours
    b_dis_m = np.bincount(m_idx, weights=bess_discharge_kw, minlength=12) * step_hours
    g_out_m = np.bincount(m_idx, weights=gen_output_kw, minlength=12) * step_hours
    g_run_m = np.bincount(m_idx, weights=gen_running_mask, minlength=12) * step_hours
    g_fuel_m = np.bincount(m_idx, weights=gen_fuel_step, minlength=12)
    grid_imp_m = np.bincount(m_idx, weights=grid_import_kw, minlength=12) * step_hours
    over_hrs_m = np.bincount(m_idx, weights=(unmet_overload_kw > 0.05), minlength=12) * step_hours
    over_kwh_m = np.bincount(m_idx, weights=unmet_overload_kw, minlength=12) * step_hours

    base_peak_m = np.zeros(12, dtype=float)
    np.maximum.at(base_peak_m, m_idx, load_kw)
    comb_peak_m = np.zeros(12, dtype=float)
    np.maximum.at(comb_peak_m, m_idx, grid_import_kw)
    over_comb_peak_m = np.zeros(12, dtype=float)
    np.maximum.at(over_comb_peak_m, m_idx, unmet_overload_kw)

    rows = []
    for m in range(12):
        if counts[m] == 0:
            continue
        b_peak = float(base_peak_m[m])
        rows.append({
            "Month": MONTH_NAMES_SHORT[m],
            "Consumption (kWh)": round(float(cons_m[m]), 1),
            "Current situation Peak (kW)": round(b_peak, 1),
            "Current situation Overload (kW)": round(max(0.0, b_peak - grid_limit_kw), 1),
            "Solar Generation (kWh)": round(float(s_gen_m[m]), 1),
            "Solar Direct (kWh)": round(float(s_dir_m[m]), 1),
            "Solar Export (kWh)": round(float(s_exp_m[m]), 1),
            "Battery Discharge (kWh)": round(float(b_dis_m[m]), 1),
            "Generator Output (kWh)": round(float(g_out_m[m]), 1),
            "Generator Runtime (hrs)": round(float(g_run_m[m]), 1),
            "Generator Fuel": round(float(g_fuel_m[m]), 1),
            "Combined Grid Import (kWh)": round(float(grid_imp_m[m]), 1),
            "Combined Grid Peak (kW)": round(float(comb_peak_m[m]), 1),
            "Remaining Overload (kW)": round(float(over_comb_peak_m[m]), 1),
            "Remaining Overload (hrs)": round(float(over_hrs_m[m]), 2),
            "Remaining Overload (kWh)": round(float(over_kwh_m[m]), 1),
        })
    return pd.DataFrame(rows)


__all__ = ["build_component_summary_table", "build_monthly_balance_table"]
