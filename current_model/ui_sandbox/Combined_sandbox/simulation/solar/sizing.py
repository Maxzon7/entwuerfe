"""
Transparent Solar PV sizing and formula derivation helpers.
"""

from typing import Optional
import numpy as np

from ...domain.models import SolarDerivationInfo


def derive_solar_sizing_and_formula(
    annual_consumption_kwh: float,
    specific_yield_kwh_per_kwp: float,
    sizing_method: str,
    direct_kwp: float,
    target_share_pct: float,
    panel_wp: float = 450.0,
    dc_ac_ratio: float = 1.18,
    enable_solar: bool = True,
    inverter_ac_limit_kw: float = 0.0,
    inverter_efficiency_pct: float = 98.0,
    data_source_label: str = "EU PVGIS (ERA5 TMY, 15-min resolution)",
    disable_inverter_limit: bool = False,
    panel_count_direct: Optional[int] = None,
) -> SolarDerivationInfo:
    """
    Computes the installed Solar kWp, panel count, expected annual yield, inverter AC limit,
    and the single-line live calculation formula.
    """
    spec_yield = max(100.0, float(specific_yield_kwh_per_kwp))
    p_wp = max(100.0, float(panel_wp))
    ann_load = max(0.0, float(annual_consumption_kwh))
    ratio = max(1.0, float(dc_ac_ratio))
    inv_eff = float(np.clip(inverter_efficiency_pct, 80.0, 100.0))

    source_info_text = (
        f"Data source: {data_source_label} | "
        f"Specific Yield: {spec_yield:,.0f} kWh/kWp/year"
    )

    if not enable_solar:
        return SolarDerivationInfo(
            data_source_label=data_source_label,
            specific_yield_kwh_per_kwp=spec_yield,
            annual_consumption_kwh=ann_load,
            sizing_method=sizing_method,
            target_share_pct=0.0,
            effective_share_pct=0.0,
            installed_kwp=0.0,
            panel_count=0,
            panel_wp=p_wp,
            inverter_ac_kw=0.0,
            inverter_efficiency_pct=inv_eff,
            expected_annual_yield_kwh=0.0,
            formula_text="Solar disabled (0.0 kWp)",
            source_info_text=source_info_text,
        )

    if sizing_method == "target_share_pct":
        share_pct = max(0.0, float(target_share_pct))
        raw_kwp = (ann_load * (share_pct / 100.0)) / spec_yield if ann_load > 0 else float(direct_kwp)
        installed_kwp = round(max(0.0, raw_kwp), 1)
        panel_count = int(round((installed_kwp * 1000.0) / p_wp))
        expected_yield_kwh = round(installed_kwp * spec_yield * (inv_eff / 98.0), 0)
        eff_share_pct = (expected_yield_kwh / ann_load * 100.0) if ann_load > 0 else share_pct
        formula_text = (
            f"Calculation: ({ann_load:,.0f} kWh × {share_pct:.0f}%) / "
            f"{spec_yield:,.0f} kWh/kWp = {installed_kwp:,.1f} kWp "
            f"({panel_count:,} panels @ {p_wp:.0f} Wp)"
        )
    elif sizing_method == "panel_count":
        panel_count = max(1, int(round(panel_count_direct if panel_count_direct is not None else (float(direct_kwp) * 1000.0 / p_wp))))
        installed_kwp = round((panel_count * p_wp) / 1000.0, 1)
        expected_yield_kwh = round(installed_kwp * spec_yield * (inv_eff / 98.0), 0)
        eff_share_pct = (expected_yield_kwh / ann_load * 100.0) if ann_load > 0 else 0.0
        formula_text = (
            f"Calculation: {panel_count:,} panels × {p_wp:.0f} Wp = {installed_kwp:,.1f} kWp × "
            f"{spec_yield:,.0f} kWh/kWp = {expected_yield_kwh:,.0f} kWh/year "
            f"({eff_share_pct:.1f}% of consumption)"
        )
    else:
        installed_kwp = round(max(0.0, float(direct_kwp)), 1)
        panel_count = int(round((installed_kwp * 1000.0) / p_wp))
        expected_yield_kwh = round(installed_kwp * spec_yield * (inv_eff / 98.0), 0)
        eff_share_pct = (expected_yield_kwh / ann_load * 100.0) if ann_load > 0 else 0.0
        formula_text = (
            f"Calculation: {installed_kwp:,.1f} kWp ({panel_count:,} panels @ {p_wp:.0f} Wp) × "
            f"{spec_yield:,.0f} kWh/kWp = {expected_yield_kwh:,.0f} kWh/year "
            f"({eff_share_pct:.1f}% of consumption)"
        )

    if disable_inverter_limit:
        inv_ac_kw = 0.0
    elif inverter_ac_limit_kw and float(inverter_ac_limit_kw) > 0.0:
        inv_ac_kw = round(float(inverter_ac_limit_kw), 1)
    else:
        inv_ac_kw = round(installed_kwp / ratio, 1)

    return SolarDerivationInfo(
        data_source_label=data_source_label,
        specific_yield_kwh_per_kwp=spec_yield,
        annual_consumption_kwh=ann_load,
        sizing_method=sizing_method,
        target_share_pct=float(target_share_pct),
        effective_share_pct=round(eff_share_pct, 1),
        installed_kwp=installed_kwp,
        panel_count=panel_count,
        panel_wp=p_wp,
        inverter_ac_kw=inv_ac_kw,
        inverter_efficiency_pct=inv_eff,
        expected_annual_yield_kwh=expected_yield_kwh,
        formula_text=formula_text,
        source_info_text=source_info_text,
    )


__all__ = ["derive_solar_sizing_and_formula"]
