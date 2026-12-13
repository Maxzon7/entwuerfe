"""
System, interaction rules, and solar derivation configuration dataclasses.
Provides both backward-compatible flat attributes on `CombinedSystemConfig`
and nested domain views (`cfg.grid`, `cfg.solar`, `cfg.battery`, `cfg.generator`).
"""

from dataclasses import asdict, dataclass
from typing import Any, Dict, Optional


@dataclass
class GridConfig:
    """Grid connection and export/import limit configuration."""

    enabled: bool = True
    limit_kw: float = 180.0


@dataclass
class SolarConfig:
    """Solar PV array, location, sizing, weather, and inverter configuration."""

    enabled: bool = True
    site_preset: str = "Amsterdam (Default GPS)"
    latitude: float = 52.3676
    longitude: float = 4.9041
    elevation_m: float = 2.0
    tilt_deg: float = 30.0
    azimuth_deg: float = 180.0
    sizing_method: str = "target_share_pct"
    kwp: float = 150.0
    panel_count: int = 333
    panel_wp: float = 450.0
    technology: str = "TOPCon"
    temp_coeff_pct_c: float = -0.29
    annual_deg_pct: float = 0.40
    dc_ac_ratio: float = 1.18
    target_consumption_share_pct: float = 60.0
    inverter_ac_limit_kw: float = 0.0
    disable_inverter_limit: bool = False
    inverter_efficiency_pct: float = 98.0
    weather_mode: str = "single_year"
    weather_year: int = 2025


@dataclass
class BatteryConfig:
    """Battery Energy Storage System (BESS) capacity, power, SoC, and aging parameters."""

    enabled: bool = True
    technology: str = "LFP (Lithium Iron Phosphate)"
    capacity_kwh: float = 300.0
    power_kw: float = 150.0
    min_soc_pct: float = 10.0
    max_soc_pct: float = 95.0
    round_trip_efficiency_pct: float = 90.0
    annual_deg_pct: float = 1.5


@dataclass
class GeneratorConfig:
    """Peaking backup generator rated power, fuel curve, and operating limits."""

    enabled: bool = True
    rated_kw: float = 100.0
    min_load_pct: float = 25.0
    fuel_type: str = "Diesel"
    slope_per_kwh: float = 0.24
    intercept_per_kw_rated: float = 0.04
    min_runtime_minutes: int = 30
    annual_deg_pct: float = 0.0


@dataclass
class CombinedSystemConfig:
    """Physical/technical configuration for Grid, Solar, Battery, Generator, and Financials flag."""

    # Overview / Grid
    enable_grid: bool = True
    grid_limit_kw: float = 180.0
    enable_financials: bool = False

    # Sub-Tab 2: Solar (Default GPS: Amsterdam 52.3676, 4.9041)
    enable_solar: bool = True
    site_preset: str = "Amsterdam (Default GPS)"
    latitude: float = 52.3676
    longitude: float = 4.9041
    elevation_m: float = 2.0
    tilt_deg: float = 30.0
    azimuth_deg: float = 180.0
    solar_sizing_method: str = "target_share_pct"  # "direct_kwp", "target_share_pct", or "panel_count"
    solar_kwp: float = 150.0
    solar_panel_count: int = 333
    panel_wp: float = 450.0
    solar_technology: str = "TOPCon"               # Registry key in SOLAR_TECHNOLOGY_SPECS
    solar_temp_coeff_pct_c: float = -0.29          # Power temperature coefficient (%/degC above 25 degC)
    solar_annual_deg_pct: float = 0.40             # Linear annual PV degradation (%/year)
    dc_ac_ratio: float = 1.18
    target_consumption_share_pct: float = 60.0
    inverter_ac_limit_kw: float = 0.0              # 0.0 = auto from installed_kwp / dc_ac_ratio; >0 = explicit AC limit
    disable_solar_inverter_limit: bool = False     # True = no AC clipping limit (100% unclipped output)
    inverter_efficiency_pct: float = 98.0
    solar_weather_mode: str = "single_year"        # "single_year" (concrete year e.g. 2025) | "TMY"
    solar_weather_year: int = 2025                 # Reference year when solar_weather_mode == "single_year"

    # Sub-Tab 3: Battery
    enable_battery: bool = True
    battery_technology: str = "LFP (Lithium Iron Phosphate)"  # Registry key in BATTERY_TECHNOLOGY_SPECS
    battery_capacity_kwh: float = 300.0
    battery_power_kw: float = 150.0
    min_soc_pct: float = 10.0
    max_soc_pct: float = 95.0
    round_trip_efficiency_pct: float = 90.0
    battery_annual_deg_pct: float = 1.5

    # Sub-Tab 4: Generator
    enable_generator: bool = True
    generator_rated_kw: float = 100.0
    generator_min_load_pct: float = 25.0
    fuel_type: str = "Diesel"
    gen_slope_per_kwh: float = 0.24
    gen_intercept_per_kw_rated: float = 0.04
    gen_min_runtime_minutes: int = 30
    generator_annual_deg_pct: float = 0.0          # Annual fuel-rate drift (%/year, default 0%)

    @property
    def grid(self) -> GridConfig:
        """Structured grid connection sub-model view."""
        return GridConfig(enabled=self.enable_grid, limit_kw=self.grid_limit_kw)

    @grid.setter
    def grid(self, value: GridConfig) -> None:
        self.enable_grid = bool(value.enabled)
        self.grid_limit_kw = float(value.limit_kw)

    @property
    def solar(self) -> SolarConfig:
        """Structured Solar PV sub-model view."""
        return SolarConfig(
            enabled=self.enable_solar,
            site_preset=self.site_preset,
            latitude=self.latitude,
            longitude=self.longitude,
            elevation_m=self.elevation_m,
            tilt_deg=self.tilt_deg,
            azimuth_deg=self.azimuth_deg,
            sizing_method=self.solar_sizing_method,
            kwp=self.solar_kwp,
            panel_count=self.solar_panel_count,
            panel_wp=self.panel_wp,
            technology=self.solar_technology,
            temp_coeff_pct_c=self.solar_temp_coeff_pct_c,
            annual_deg_pct=self.solar_annual_deg_pct,
            dc_ac_ratio=self.dc_ac_ratio,
            target_consumption_share_pct=self.target_consumption_share_pct,
            inverter_ac_limit_kw=self.inverter_ac_limit_kw,
            disable_inverter_limit=self.disable_solar_inverter_limit,
            inverter_efficiency_pct=self.inverter_efficiency_pct,
            weather_mode=self.solar_weather_mode,
            weather_year=self.solar_weather_year,
        )

    @solar.setter
    def solar(self, value: SolarConfig) -> None:
        self.enable_solar = bool(value.enabled)
        self.site_preset = str(value.site_preset)
        self.latitude = float(value.latitude)
        self.longitude = float(value.longitude)
        self.elevation_m = float(value.elevation_m)
        self.tilt_deg = float(value.tilt_deg)
        self.azimuth_deg = float(value.azimuth_deg)
        self.solar_sizing_method = str(value.sizing_method)
        self.solar_kwp = float(value.kwp)
        self.solar_panel_count = int(value.panel_count)
        self.panel_wp = float(value.panel_wp)
        self.solar_technology = str(value.technology)
        self.solar_temp_coeff_pct_c = float(value.temp_coeff_pct_c)
        self.solar_annual_deg_pct = float(value.annual_deg_pct)
        self.dc_ac_ratio = float(value.dc_ac_ratio)
        self.target_consumption_share_pct = float(value.target_consumption_share_pct)
        self.inverter_ac_limit_kw = float(value.inverter_ac_limit_kw)
        self.disable_solar_inverter_limit = bool(value.disable_inverter_limit)
        self.inverter_efficiency_pct = float(value.inverter_efficiency_pct)
        self.solar_weather_mode = str(value.weather_mode)
        self.solar_weather_year = int(value.weather_year)

    @property
    def battery(self) -> BatteryConfig:
        """Structured Battery Storage (BESS) sub-model view."""
        return BatteryConfig(
            enabled=self.enable_battery,
            technology=self.battery_technology,
            capacity_kwh=self.battery_capacity_kwh,
            power_kw=self.battery_power_kw,
            min_soc_pct=self.min_soc_pct,
            max_soc_pct=self.max_soc_pct,
            round_trip_efficiency_pct=self.round_trip_efficiency_pct,
            annual_deg_pct=self.battery_annual_deg_pct,
        )

    @battery.setter
    def battery(self, value: BatteryConfig) -> None:
        self.enable_battery = bool(value.enabled)
        self.battery_technology = str(value.technology)
        self.battery_capacity_kwh = float(value.capacity_kwh)
        self.battery_power_kw = float(value.power_kw)
        self.min_soc_pct = float(value.min_soc_pct)
        self.max_soc_pct = float(value.max_soc_pct)
        self.round_trip_efficiency_pct = float(value.round_trip_efficiency_pct)
        self.battery_annual_deg_pct = float(value.annual_deg_pct)

    @property
    def generator(self) -> GeneratorConfig:
        """Structured Generator Backup sub-model view."""
        return GeneratorConfig(
            enabled=self.enable_generator,
            rated_kw=self.generator_rated_kw,
            min_load_pct=self.generator_min_load_pct,
            fuel_type=self.fuel_type,
            slope_per_kwh=self.gen_slope_per_kwh,
            intercept_per_kw_rated=self.gen_intercept_per_kw_rated,
            min_runtime_minutes=self.gen_min_runtime_minutes,
            annual_deg_pct=self.generator_annual_deg_pct,
        )

    @generator.setter
    def generator(self, value: GeneratorConfig) -> None:
        self.enable_generator = bool(value.enabled)
        self.generator_rated_kw = float(value.rated_kw)
        self.generator_min_load_pct = float(value.min_load_pct)
        self.fuel_type = str(value.fuel_type)
        self.gen_slope_per_kwh = float(value.slope_per_kwh)
        self.gen_intercept_per_kw_rated = float(value.intercept_per_kw_rated)
        self.gen_min_runtime_minutes = int(value.min_runtime_minutes)
        self.generator_annual_deg_pct = float(value.annual_deg_pct)

    @classmethod
    def from_nested(
        cls,
        grid: Optional[GridConfig] = None,
        solar: Optional[SolarConfig] = None,
        battery: Optional[BatteryConfig] = None,
        generator: Optional[GeneratorConfig] = None,
        enable_financials: bool = False,
    ) -> "CombinedSystemConfig":
        """Constructs a `CombinedSystemConfig` from optional nested domain sub-configs."""
        cfg = cls(enable_financials=bool(enable_financials))
        if grid is not None:
            cfg.grid = grid
        if solar is not None:
            cfg.solar = solar
        if battery is not None:
            cfg.battery = battery
        if generator is not None:
            cfg.generator = generator
        return cfg

    def to_nested_dict(self) -> Dict[str, Any]:
        """Returns a nested JSON-friendly dictionary grouped by domain component."""
        return {
            "enable_financials": bool(self.enable_financials),
            "grid": asdict(self.grid),
            "solar": asdict(self.solar),
            "battery": asdict(self.battery),
            "generator": asdict(self.generator),
        }


SystemConfig = CombinedSystemConfig


@dataclass
class InteractionRulesConfig:
    """Operating rules governing the 15-minute interaction between Grid, Solar, Battery, and Generator."""

    rule1_peak_priority: str = "battery_first"                # "battery_first" | "generator_first"
    rule2_battery_strategy: str = "peak_shaving_only"         # "peak_shaving_only" | "self_consumption_reserve"
    peak_reserve_soc_pct: float = 30.0                        # Reserved SoC (%) for peaks when rule2 == "self_consumption_reserve"
    rule3_charging_sources: str = "solar_and_grid"            # "solar_only" | "solar_and_grid" | "solar_and_generator" | "all_sources"


@dataclass
class SolarDerivationInfo:
    """Transparent Solar sizing and weather source derivation data."""

    data_source_label: str
    specific_yield_kwh_per_kwp: float
    annual_consumption_kwh: float
    sizing_method: str
    target_share_pct: float
    effective_share_pct: float
    installed_kwp: float
    panel_count: int
    panel_wp: float
    inverter_ac_kw: float
    inverter_efficiency_pct: float
    expected_annual_yield_kwh: float
    formula_text: str
    source_info_text: str


__all__ = [
    "GridConfig",
    "SolarConfig",
    "BatteryConfig",
    "GeneratorConfig",
    "CombinedSystemConfig",
    "SystemConfig",
    "InteractionRulesConfig",
    "SolarDerivationInfo",
]
