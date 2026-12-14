"""
Generic & Extensible Solar & Battery Technology Registry (`domain/presets/technologies.py`).

Pure-Python (zero Streamlit imports) data-driven technology registry fulfilling
Section 7.3 (Solar Parameters), Section 7.4 (BESS Parameters), and Section 10.1
("easily adaptable for new technologies").

To add a new Solar panel technology or Battery chemistry in the future, simply add
a new entry to `SOLAR_TECHNOLOGY_SPECS` or `BATTERY_TECHNOLOGY_SPECS` — no `if/elif`
branching is required anywhere in the simulation or UI.
"""

from dataclasses import dataclass
from typing import Dict, List
import pandas as pd


CUSTOM_TECH_KEY = "Custom"


@dataclass(frozen=True)
class SolarTechnologySpec:
    """Technical specification for a Solar PV module technology preset."""

    key: str
    display_name: str
    panel_wp: float
    temp_coeff_pct_c: float
    first_year_deg_pct: float
    annual_deg_pct: float
    lifespan_years: int
    description: str


@dataclass(frozen=True)
class BatteryTechnologySpec:
    """Technical specification for a Battery Energy Storage System (BESS) chemistry preset."""

    key: str
    display_name: str
    round_trip_efficiency_pct: float
    min_soc_pct: float
    max_soc_pct: float
    annual_deg_pct: float
    recommended_c_rate: float
    replacement_year: int
    lifespan_years: int
    description: str


SOLAR_TECHNOLOGY_SPECS: Dict[str, SolarTechnologySpec] = {
    "TOPCon": SolarTechnologySpec(
        key="TOPCon",
        display_name="TOPCon (N-Type)",
        panel_wp=450.0,
        temp_coeff_pct_c=-0.29,
        first_year_deg_pct=1.50,
        annual_deg_pct=0.40,
        lifespan_years=25,
        description="Modern N-Type cell architecture with low thermal loss and low linear aging.",
    ),
    "PERC": SolarTechnologySpec(
        key="PERC",
        display_name="PERC (P-Type)",
        panel_wp=410.0,
        temp_coeff_pct_c=-0.35,
        first_year_deg_pct=2.00,
        annual_deg_pct=0.55,
        lifespan_years=25,
        description="Proven monocrystalline P-Type standard with slightly higher temperature sensitivity.",
    ),
    "Backcontact": SolarTechnologySpec(
        key="Backcontact",
        display_name="Backcontact / IBC",
        panel_wp=470.0,
        temp_coeff_pct_c=-0.26,
        first_year_deg_pct=1.00,
        annual_deg_pct=0.35,
        lifespan_years=30,
        description="High-efficiency rear-contact cells with minimal shading, lowest thermal derating, and long lifetime.",
    ),
    CUSTOM_TECH_KEY: SolarTechnologySpec(
        key=CUSTOM_TECH_KEY,
        display_name="Custom",
        panel_wp=450.0,
        temp_coeff_pct_c=-0.25,
        first_year_deg_pct=1.50,
        annual_deg_pct=0.40,
        lifespan_years=25,
        description="User-defined panel power, temperature coefficient, and aging parameters.",
    ),
}


BATTERY_TECHNOLOGY_SPECS: Dict[str, BatteryTechnologySpec] = {
    "LFP (Lithium Iron Phosphate)": BatteryTechnologySpec(
        key="LFP (Lithium Iron Phosphate)",
        display_name="LFP (Lithium Iron Phosphate)",
        round_trip_efficiency_pct=90.0,
        min_soc_pct=10.0,
        max_soc_pct=95.0,
        annual_deg_pct=1.5,
        recommended_c_rate=0.5,
        replacement_year=11,
        lifespan_years=15,
        description="Standard stationary C&I chemistry with high cycle life, thermal safety, and 85% usable DoD.",
    ),
    "NMC (Nickel Manganese Cobalt)": BatteryTechnologySpec(
        key="NMC (Nickel Manganese Cobalt)",
        display_name="NMC (Nickel Manganese Cobalt)",
        round_trip_efficiency_pct=92.0,
        min_soc_pct=15.0,
        max_soc_pct=90.0,
        annual_deg_pct=2.2,
        recommended_c_rate=1.0,
        replacement_year=9,
        lifespan_years=12,
        description="High energy density and higher C-rate capability with narrower recommended SoC window (75% DoD).",
    ),
    "Vanadium Redox Flow": BatteryTechnologySpec(
        key="Vanadium Redox Flow",
        display_name="Vanadium Redox Flow",
        round_trip_efficiency_pct=75.0,
        min_soc_pct=5.0,
        max_soc_pct=95.0,
        annual_deg_pct=0.5,
        recommended_c_rate=0.25,
        replacement_year=20,
        lifespan_years=20,
        description="Long-duration flow battery with deep 90% DoD and minimal cyclic aging at lower round-trip efficiency.",
    ),
    "Sodium-Ion (Na-Ion)": BatteryTechnologySpec(
        key="Sodium-Ion (Na-Ion)",
        display_name="Sodium-Ion (Na-Ion)",
        round_trip_efficiency_pct=88.0,
        min_soc_pct=10.0,
        max_soc_pct=95.0,
        annual_deg_pct=1.6,
        recommended_c_rate=0.5,
        replacement_year=11,
        lifespan_years=15,
        description="Emerging lithium-free chemistry with strong cold-temperature tolerance and wide usable SoC range.",
    ),
    CUSTOM_TECH_KEY: BatteryTechnologySpec(
        key=CUSTOM_TECH_KEY,
        display_name="Custom",
        round_trip_efficiency_pct=90.0,
        min_soc_pct=10.0,
        max_soc_pct=95.0,
        annual_deg_pct=1.5,
        recommended_c_rate=0.5,
        replacement_year=11,
        lifespan_years=15,
        description="User-defined round-trip efficiency, SoC boundaries, and lifecycle parameters.",
    ),
}


def get_solar_technology_options() -> List[str]:
    """Returns ordered Solar panel technology keys."""
    return list(SOLAR_TECHNOLOGY_SPECS.keys())


def get_solar_technology_spec(tech_key: str) -> SolarTechnologySpec:
    """Returns the matching `SolarTechnologySpec`, falling back to `TOPCon`."""
    if tech_key in SOLAR_TECHNOLOGY_SPECS:
        return SOLAR_TECHNOLOGY_SPECS[tech_key]
    return SOLAR_TECHNOLOGY_SPECS["TOPCon"]


def get_battery_technology_options() -> List[str]:
    """Returns ordered Battery technology keys."""
    return list(BATTERY_TECHNOLOGY_SPECS.keys())


def get_battery_technology_spec(tech_key: str) -> BatteryTechnologySpec:
    """Returns the matching `BatteryTechnologySpec`, falling back to `LFP`."""
    if tech_key in BATTERY_TECHNOLOGY_SPECS:
        return BATTERY_TECHNOLOGY_SPECS[tech_key]
    return BATTERY_TECHNOLOGY_SPECS["LFP (Lithium Iron Phosphate)"]


def build_solar_technology_comparison_df() -> pd.DataFrame:
    """Builds a concise comparison table across all registered Solar panel presets."""
    rows = []
    for key, spec in SOLAR_TECHNOLOGY_SPECS.items():
        if key == CUSTOM_TECH_KEY:
            continue
        rows.append(
            {
                "Panel Type": str(spec.display_name),
                "Panel Power (Wp)": f"{spec.panel_wp:.0f} Wp",
                "Temp. Coeff (%/°C)": f"{spec.temp_coeff_pct_c:+.2f}%/°C",
                "Annual Aging (%/yr)": f"{spec.annual_deg_pct:.2f}%/yr",
                "Ref. Lifespan": f"{spec.lifespan_years} yrs",
            }
        )
    df = pd.DataFrame(rows)
    return df.astype(str) if not df.empty else df


def build_battery_technology_comparison_df() -> pd.DataFrame:
    """Builds a concise comparison table across all registered Battery chemistry presets."""
    rows = []
    for key, spec in BATTERY_TECHNOLOGY_SPECS.items():
        if key == CUSTOM_TECH_KEY:
            continue
        dod = max(0.0, spec.max_soc_pct - spec.min_soc_pct)
        rows.append(
            {
                "Battery Type": str(spec.display_name),
                "RTE (%)": f"{spec.round_trip_efficiency_pct:.0f}%",
                "SoC Window": f"{spec.min_soc_pct:.0f}%–{spec.max_soc_pct:.0f}% ({dod:.0f}% DoD)",
                "Rec. C-Rate": f"{spec.recommended_c_rate:.2f} C",
                "Ref. Lifespan": f"{spec.lifespan_years} yrs",
            }
        )
    df = pd.DataFrame(rows)
    return df.astype(str) if not df.empty else df


__all__ = [
    "CUSTOM_TECH_KEY",
    "SolarTechnologySpec",
    "BatteryTechnologySpec",
    "SOLAR_TECHNOLOGY_SPECS",
    "BATTERY_TECHNOLOGY_SPECS",
    "get_solar_technology_options",
    "get_solar_technology_spec",
    "get_battery_technology_options",
    "get_battery_technology_spec",
    "build_solar_technology_comparison_df",
    "build_battery_technology_comparison_df",
]
