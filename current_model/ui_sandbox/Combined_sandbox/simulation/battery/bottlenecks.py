"""
O(1) 4-Criterion BESS Bottleneck Diagnostic Table builders.
"""

import pandas as pd

from ...domain.models import DualBatterySizingResult


def build_bess_bottleneck_table_df(
    sa_100_kw: float,
    cp_100_kw: float,
    sa_single_kwh: float,
    cp_single_kwh: float,
    sa_100_kwh: float,
    cp_100_kwh: float,
    sa_rech_kw: float,
    sa_rech_kwh: float,
    cp_rech_kw: float,
    cp_rech_kwh: float,
    cp_driver: str,
    cfg_kw: float,
    cfg_kwh: float,
) -> pd.DataFrame:
    """
    Constructs the 4-Criterion Bottleneck Diagnostic Table in O(1) time without running
    any 35,040-step loops.
    """
    rows = [
        {
            "Criterion": "1. Peak Discharge Power (kW)",
            "What It Checks": "Highest power spike above the Grid Limit",
            "Standalone Required": f"{sa_100_kw:,.1f} kW",
            "Coupled Required": f"{cp_100_kw:,.1f} kW",
            "Configured Battery": f"{cfg_kw:,.1f} kW",
            "Status": "Pass" if cfg_kw >= cp_100_kw - 0.1 else f"Bottleneck (-{max(0.0, cp_100_kw - cfg_kw):,.1f} kW)",
        },
        {
            "Criterion": "2. Single Peak Event Energy (kWh)",
            "What It Checks": "Largest single continuous overload event",
            "Standalone Required": f"{sa_single_kwh:,.1f} kWh",
            "Coupled Required": f"{cp_single_kwh:,.1f} kWh",
            "Configured Battery": f"{cfg_kwh:,.1f} kWh",
            "Status": "Pass" if cfg_kwh >= cp_single_kwh - 0.5 else f"Bottleneck (-{max(0.0, cp_single_kwh - cfg_kwh):,.1f} kWh)",
        },
        {
            "Criterion": "3. Multi-Day Cluster Energy (kWh)",
            "What It Checks": "Consecutive peak days without enough time to recharge in between",
            "Standalone Required": f"{sa_100_kwh:,.1f} kWh",
            "Coupled Required": f"{cp_100_kwh:,.1f} kWh",
            "Configured Battery": f"{cfg_kwh:,.1f} kWh",
            "Status": "Pass" if cfg_kwh >= cp_100_kwh - 0.5 else f"Bottleneck (-{max(0.0, cp_100_kwh - cfg_kwh):,.1f} kWh)",
        },
        {
            "Criterion": "4. Available Recharge Headroom",
            "What It Checks": "Charging room available below Grid Limit & from Solar surplus",
            "Standalone Required": f"{sa_rech_kw:,.0f} kW max ({sa_rech_kwh:,.0f} kWh/yr)",
            "Coupled Required": f"{cp_rech_kw:,.0f} kW max ({cp_rech_kwh:,.0f} kWh/yr)",
            "Configured Battery": f"{cfg_kw:,.1f} kW charge limit",
            "Status": "Pass" if cp_driver != "Available Recharge Headroom" else "Bottleneck (Low Recharge Room)",
        },
    ]
    return pd.DataFrame(rows)


def refresh_bottleneck_table_configured_status(
    dual_bess: DualBatterySizingResult,
    configured_kwh: float,
    configured_kw: float,
    enable_battery: bool = True,
) -> pd.DataFrame:
    """
    Updates only the 'Configured Battery' and 'Status' columns of an existing
    DualBatterySizingResult in O(1) time without re-running the 35,040-step sizing loop.
    """
    cfg_kw = float(configured_kw) if enable_battery else 0.0
    cfg_kwh = float(configured_kwh) if enable_battery else 0.0
    df = build_bess_bottleneck_table_df(
        sa_100_kw=dual_bess.standalone_100_kw,
        cp_100_kw=dual_bess.coupled_100_kw,
        sa_single_kwh=dual_bess.standalone_single_event_kwh,
        cp_single_kwh=dual_bess.coupled_single_event_kwh,
        sa_100_kwh=dual_bess.standalone_100_kwh,
        cp_100_kwh=dual_bess.coupled_100_kwh,
        sa_rech_kw=dual_bess.standalone_recharge_headroom_kw,
        sa_rech_kwh=dual_bess.standalone_recharge_headroom_kwh,
        cp_rech_kw=dual_bess.coupled_recharge_headroom_kw,
        cp_rech_kwh=dual_bess.coupled_recharge_headroom_kwh,
        cp_driver=dual_bess.controlling_driver_coupled,
        cfg_kw=cfg_kw,
        cfg_kwh=cfg_kwh,
    )
    dual_bess.bottleneck_table_df = df
    return df


__all__ = [
    "build_bess_bottleneck_table_df",
    "refresh_bottleneck_table_configured_status",
]
