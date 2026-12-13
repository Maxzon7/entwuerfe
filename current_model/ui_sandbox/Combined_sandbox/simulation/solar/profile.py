"""
PV unit generation profile cache and timestamp slicing for Combined Sandbox.
"""

import math
from typing import Dict, Optional, Tuple
import numpy as np
import pandas as pd

try:
    from current_model.models.solar import SolarLocation, SolarPVConfig
    from current_model.core.solar_engine import simulate_solar_pv_generation
except ImportError:
    from models.solar import SolarLocation, SolarPVConfig
    from core.solar_engine import simulate_solar_pv_generation

from ...domain.presets.technologies import get_solar_technology_spec

_UNIT_SOLAR_CACHE: Dict[
    Tuple[float, float, float, float, float, str, int, str, float],
    Tuple[np.ndarray, float, str],
] = {}


def get_unit_solar_generation_profile(
    latitude: float,
    longitude: float,
    tilt_deg: float = 30.0,
    azimuth_deg: float = 180.0,
    dc_ac_ratio: float = 1.18,
    weather_mode: str = "single_year",
    selected_year: int = 2025,
    technology_preset: str = "TOPCon",
    temp_coefficient_pct_c: Optional[float] = None,
) -> Tuple[np.ndarray, float, str]:
    """
    Computes (or retrieves from memory cache) a 35,040-step 15-minute AC generation profile
    for a reference 100 kWp array, normalized to 1.0 kWp (`unit_kw_per_kwp`).
    Supports both concrete calendar year data (`weather_mode="single_year"`, default 2025)
    and long-term Typical Meteorological Year (`weather_mode="TMY"`), parameterized by
    panel technology preset and temperature coefficient (%/degC).
    """
    ratio = max(1.0, min(2.0, float(dc_ac_ratio)))
    w_mode = "single_year" if str(weather_mode) == "single_year" else "TMY"
    w_year = int(selected_year) if w_mode == "single_year" else 0
    tech_key = str(technology_preset or "TOPCon")
    tech_spec = get_solar_technology_spec(tech_key)
    temp_coeff = (
        float(temp_coefficient_pct_c)
        if temp_coefficient_pct_c is not None
        else float(tech_spec.temp_coeff_pct_c)
    )
    key = (
        round(float(latitude), 3),
        round(float(longitude), 3),
        round(float(tilt_deg), 1),
        round(float(azimuth_deg), 1),
        round(ratio, 2),
        w_mode,
        w_year,
        tech_key,
        round(temp_coeff, 3),
    )
    if key in _UNIT_SOLAR_CACHE:
        return _UNIT_SOLAR_CACHE[key]

    ref_loc = SolarLocation(
        name="Reference Site",
        latitude=float(latitude),
        longitude=float(longitude),
        elevation_m=50.0,
    )
    inv_kw = round(100.0 / ratio, 1)
    ref_cfg = SolarPVConfig(
        module_count=200,
        module_power_wp=500.0,
        technology_preset=tech_key,
        module_technology=tech_spec.display_name,
        temp_coefficient_pct_c=temp_coeff,
        dc_capacity_kwp=100.0,
        inverter_capacity_kw=inv_kw,
        tilt_deg=float(tilt_deg),
        azimuth_deg=float(azimuth_deg),
        weather_mode=w_mode,
        selected_weather_year=int(selected_year),
    )
    sim_res = simulate_solar_pv_generation(config=ref_cfg, location=ref_loc)
    p_ac_100 = sim_res.df_timeseries["P_AC_kW"].to_numpy(dtype=float)
    if len(p_ac_100) < 35040:
        reps = int(math.ceil(35040 / max(1, len(p_ac_100))))
        p_ac_100 = np.tile(p_ac_100, reps)[:35040]
    elif len(p_ac_100) > 35040:
        p_ac_100 = p_ac_100[:35040]

    unit_profile = np.maximum(0.0, p_ac_100 / 100.0)
    spec_yield = float(np.sum(unit_profile) * 0.25)
    fallback_lbl = (
        f"Solar Data {int(selected_year)} (Historical 15-min)"
        if w_mode == "single_year"
        else "EU PVGIS (ERA5 TMY, 15-min resolution)"
    )
    source_label = str(getattr(sim_res.kpis, "weather_data_source", "") or fallback_lbl)

    _UNIT_SOLAR_CACHE[key] = (unit_profile, round(spec_yield, 1), source_label)
    return _UNIT_SOLAR_CACHE[key]


def slice_unit_solar_to_timestamps(
    unit_profile: np.ndarray, timestamps: Optional[pd.DatetimeIndex], n_steps: int
) -> np.ndarray:
    """Aligns a 35,040-step annual unit solar profile to exact calendar intervals for sub-year datasets."""
    if n_steps <= 0:
        return np.zeros(0, dtype=float)
    if timestamps is not None and len(timestamps) == n_steps and len(unit_profile) == 35040:
        if n_steps == 35040 and int(timestamps[0].month) == 1 and int(timestamps[0].day) == 1:
            return unit_profile
        doy = np.minimum(365, timestamps.dayofyear.to_numpy(dtype=np.intp))
        slot = (doy - 1) * 96 + timestamps.hour.to_numpy(dtype=np.intp) * 4 + (timestamps.minute.to_numpy(dtype=np.intp) // 15)
        return unit_profile[np.clip(slot, 0, 35039)]
    if len(unit_profile) != n_steps:
        return np.tile(unit_profile, int(math.ceil(n_steps / max(1, len(unit_profile)))))[:n_steps]
    return unit_profile


__all__ = [
    "_UNIT_SOLAR_CACHE",
    "get_unit_solar_generation_profile",
    "slice_unit_solar_to_timestamps",
]
