"""
Sizing and coordinated mix recommendation dataclasses.
"""

from dataclasses import dataclass, field
import pandas as pd


@dataclass
class QuickSizingResult:
    """Sizes derived from percentage shares (Solar of Consumption, Battery/Generator of overload)."""
    solar_share_pct: float
    battery_share_pct: float
    generator_share_pct: float
    max_overload_kw: float
    largest_overload_event_kwh: float
    solar_kwp: float
    battery_power_kw: float
    battery_capacity_kwh: float
    generator_rated_kw: float


@dataclass
class DualBatterySizingResult:
    """
    Dual Battery Sizing Result comparing:
      - Mode A (Standalone: Battery only)
      - Mode B (Coupled: With active Solar / Generator & Interaction Rules)
    Plus the 4 physical sizing criteria for both modes.
    """
    # Mode A: Standalone (Battery only)
    standalone_100_kw: float
    standalone_100_kwh: float
    standalone_80_kw: float
    standalone_80_kwh: float
    standalone_50_kw: float
    standalone_50_kwh: float
    standalone_usable_kwh: float
    standalone_cluster_duration_hrs: float

    # Mode B: Coupled (With active Solar / Generator & Rules)
    coupled_100_kw: float
    coupled_100_kwh: float
    coupled_80_kw: float
    coupled_80_kwh: float
    coupled_50_kw: float
    coupled_50_kwh: float
    coupled_usable_kwh: float
    coupled_cluster_duration_hrs: float

    # 4 Physical Criteria (Standalone vs. Coupled)
    standalone_peak_discharge_kw: float
    coupled_peak_discharge_kw: float

    standalone_single_event_kwh: float
    coupled_single_event_kwh: float

    standalone_multiday_cluster_kwh: float
    coupled_multiday_cluster_kwh: float

    standalone_recharge_headroom_kw: float
    standalone_recharge_headroom_kwh: float
    coupled_recharge_headroom_kw: float
    coupled_recharge_headroom_kwh: float

    controlling_driver_standalone: str
    controlling_driver_coupled: str
    bottleneck_table_df: pd.DataFrame = field(default_factory=pd.DataFrame)
    standalone_required_recharge_kwh: float = 0.0
    coupled_required_recharge_kwh: float = 0.0
    standalone_single_event_net_kwh: float = 0.0
    coupled_single_event_net_kwh: float = 0.0
    standalone_preliminary_kwh: float = 0.0
    coupled_preliminary_kwh: float = 0.0


@dataclass
class DualGeneratorSizingResult:
    """
    Dual Generator Sizing Result comparing:
      - Mode A (Standalone: Generator only, sized to full unmitigated peak above Grid Limit)
      - Mode B (Coupled: Sized to residual peak remaining after active Solar & Battery)
    """
    standalone_100_kw: float
    standalone_80_kw: float
    standalone_50_kw: float

    coupled_100_kw: float
    coupled_80_kw: float
    coupled_50_kw: float

    # Diagnostic Metrics (Mode A Standalone vs Mode B Coupled)
    standalone_energy_mwh: float = 0.0
    standalone_runtime_hours: float = 0.0
    standalone_longest_run_hours: float = 0.0
    standalone_fuel_tank_liters: float = 0.0

    coupled_energy_mwh: float = 0.0
    coupled_runtime_hours: float = 0.0
    coupled_longest_run_hours: float = 0.0
    coupled_fuel_tank_liters: float = 0.0


@dataclass
class CoordinatedMixRecommendation:
    """Coordinated 4-source physical sizing plan across Grid, Solar, Battery, and Generator."""
    strategy_key: str
    strategy_label: str
    grid_limit_kw: float
    solar_enabled: bool
    solar_share_pct: float
    solar_kwp: float
    battery_enabled: bool
    battery_capacity_kwh: float
    battery_power_kw: float
    generator_enabled: bool
    generator_rated_kw: float
    est_battery_min_soc_pct: float
    est_battery_cycles: float
    est_generator_runtime_hrs: float
    est_generator_energy_mwh: float
    est_unmet_overload_hrs: float
    rationale_text: str


__all__ = [
    "QuickSizingResult",
    "DualBatterySizingResult",
    "DualGeneratorSizingResult",
    "CoordinatedMixRecommendation",
]
