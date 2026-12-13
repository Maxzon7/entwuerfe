"""
Synchronized 2-in-1 15-minute Power Dispatch & Battery SoC WebGL chart orchestrator
(`ui_sandbox/Combined_sandbox/charts/dispatch_main.py`).
"""

from typing import Any, Dict, List, Optional
import numpy as np
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from ..domain.formatting import get_plotly_separators
from ..domain.models import CombinedSimulationResult
from ..simulation.events import (
    extract_bess_phase_events,
    extract_combined_solar_phase_events,
    extract_grid_excess_phase_events,
)
from .dispatch_traces import _add_dispatch_power_traces, _add_dispatch_soc_traces
from .overlay_geometry import (
    _resolve_colors,
    build_grid_excess_above_limit_band,
    build_grid_import_excess_hover_suffix,
    compact_dispatch_arrays_for_chart,
    resolve_dispatch_focus_window,
    slice_hover_text,
)
from .phase_focus_charts import apply_phase_focus_highlight


def compute_focus_range_for_timestamps(
    timestamps: pd.DatetimeIndex,
    load_kw: np.ndarray,
    days: float = 7.0,
    soc_pct: Optional[np.ndarray] = None,
    enable_battery: bool = False,
    max_soc_pct: float = 95.0,
) -> Optional[List[str]]:
    """Initial x-range centered on deepest battery SoC dip (when BESS discharges) or peak load."""
    return resolve_dispatch_focus_window(
        timestamps=timestamps, load_kw=load_kw, days=days,
        soc_pct=soc_pct, enable_battery=enable_battery, max_soc_pct=max_soc_pct,
    )


def create_combined_dispatch_soc_figure(
    sim_res: CombinedSimulationResult,
    initial_range: Optional[List[Any]] = None,
    timeframe: Optional[str] = None,
    height: int = 780,
    color_overrides: Optional[Dict[str, str]] = None,
    show_phase_labels: bool = False,
    merge_phase_gap_steps: int = 0,
    merge_excess_gap_steps: int = 0,
    focus_event: Optional[Dict[str, Any]] = None,
) -> go.Figure:
    """
    Creates the Synchronized 2-in-1 15-Minute Master Chart matching BESS Sandbox Standard:
      - Upper Subplot (15-Minute Power Dispatch in kW)
      - Lower Subplot (Battery State of Charge % & stored kWh + Generator active phases)
      - Interactive 60 FPS GPU WebGL traces, native rangeselector, and synchronized rangeslider.
    """
    ts = sim_res.timestamps
    p_load = np.asarray(sim_res.load_kw, dtype=np.float32)
    raw_solar_pot = (
        sim_res.solar_potential_kw
        if getattr(sim_res, "solar_potential_kw", None) is not None
        else sim_res.solar_gen_kw
    )
    p_solar_prod = np.asarray(sim_res.solar_gen_kw, dtype=np.float32)
    p_solar_pot = np.asarray(raw_solar_pot, dtype=np.float32)
    p_solar_dir = np.asarray(sim_res.solar_direct_kw, dtype=np.float32)
    p_bess_dis = np.asarray(sim_res.bess_discharge_kw, dtype=np.float32)
    p_bess_chg = np.asarray(
        sim_res.bess_charge_solar_kw
        + sim_res.bess_charge_grid_kw
        + sim_res.bess_charge_gen_kw,
        dtype=np.float32,
    )
    p_unmet_raw = np.asarray(sim_res.unmet_overload_kw, dtype=np.float32)
    p_gen_out = np.asarray(sim_res.gen_output_kw, dtype=np.float32)
    p_grid_imp_raw = np.asarray(sim_res.grid_import_kw, dtype=np.float32)
    soc_pct = np.asarray(sim_res.bess_soc_pct, dtype=np.float32)
    soc_kwh = np.asarray(sim_res.bess_energy_kwh, dtype=np.float32)
    gen_active_pct = np.where(sim_res.gen_running_mask, np.float32(100.0), np.float32(0.0))

    cfg, rules = sim_res.system_config, sim_res.rules_config
    c = _resolve_colors(color_overrides)
    is_gap = getattr(sim_res, "is_gap", None)
    gap_b: Optional[np.ndarray] = np.asarray(is_gap, dtype=bool) if is_gap is not None and np.any(is_gap) else None

    has_grid_excess = p_unmet_raw.size > 0 and float(np.nanmax(np.nan_to_num(p_unmet_raw, nan=0.0))) > 0.05
    exc_phase = extract_grid_excess_phase_events(sim_res, merge_gap_steps=merge_excess_gap_steps) if has_grid_excess else None
    grid_imp_hover_suffix = (
        build_grid_import_excess_hover_suffix(p_unmet_raw, exc_phase.excess_hover_suffix)
        if exc_phase is not None
        else [""] * len(ts)
    )
    sol_phase = extract_combined_solar_phase_events(sim_res) if cfg.enable_solar else None
    phase_res = extract_bess_phase_events(sim_res, merge_gap_steps=merge_phase_gap_steps) if cfg.enable_battery else None
    x_poly, y_poly = (
        build_grid_excess_above_limit_band(
            timestamps=ts, grid_import_kw=p_grid_imp_raw,
            unmet_overload_kw=p_unmet_raw, grid_limit_kw=float(cfg.grid_limit_kw), gap_mask=gap_b,
        )
        if has_grid_excess
        else ([], [])
    )

    ts, compacted, gap_b, keep_idx = compact_dispatch_arrays_for_chart(
        ts,
        {
            "p_load": p_load, "p_solar_prod": p_solar_prod, "p_solar_pot": p_solar_pot,
            "p_solar_dir": p_solar_dir, "p_bess_dis": p_bess_dis, "p_bess_chg": p_bess_chg,
            "p_unmet": p_unmet_raw, "p_gen_out": p_gen_out, "p_grid_imp": p_grid_imp_raw,
            "soc_pct": soc_pct, "soc_kwh": soc_kwh, "gen_active_pct": gen_active_pct,
        },
        line_keys=("p_load", "p_solar_prod", "p_solar_pot", "p_grid_imp", "soc_pct", "soc_kwh"),
        webgl_fill_keys=("p_solar_dir", "p_bess_dis", "p_bess_chg", "p_unmet", "p_gen_out", "gen_active_pct"),
        gap_mask=gap_b,
    )
    grid_imp_hover_suffix = slice_hover_text(grid_imp_hover_suffix, keep_idx)

    fig = make_subplots(
        rows=2,
        cols=1,
        shared_xaxes=True,
        vertical_spacing=0.07,
        row_heights=[0.62, 0.38],
        specs=[[{"secondary_y": False}], [{"secondary_y": True}]],
        subplot_titles=(
            "15-Minute Power Dispatch (kW)",
            "Battery State of Charge (% and stored kWh)",
        ),
    )

    _add_dispatch_power_traces(
        fig,
        ts=ts,
        compacted=compacted,
        keep_idx=keep_idx,
        cfg=cfg,
        c=c,
        sim_res=sim_res,
        has_grid_excess=has_grid_excess,
        x_poly=x_poly,
        y_poly=y_poly,
        grid_imp_hover_suffix=grid_imp_hover_suffix,
        sol_phase=sol_phase,
        phase_res=phase_res,
        exc_phase=exc_phase,
        show_phase_labels=show_phase_labels,
    )
    _add_dispatch_soc_traces(
        fig,
        ts=ts,
        compacted=compacted,
        cfg=cfg,
        rules=rules,
        c=c,
    )

    cap_val = max(float(cfg.battery_capacity_kwh), 1.0) if cfg.enable_battery else 100.0
    fig.update_yaxes(title_text="Power (kW)", gridcolor="rgba(148, 163, 184, 0.12)", row=1, col=1)
    fig.update_yaxes(
        title_text="SoC (%)",
        gridcolor="rgba(148, 163, 184, 0.12)",
        range=[0, 105],
        row=2,
        col=1,
        secondary_y=False,
    )
    fig.update_yaxes(
        title_text="Stored (kWh)",
        gridcolor="rgba(148, 163, 184, 0.05)",
        range=[0, cap_val * 1.05],
        showgrid=False,
        row=2,
        col=1,
        secondary_y=True,
    )

    is_full_year = bool(getattr(sim_res, "is_full_year", True))
    recorded_days = float(getattr(sim_res, "recorded_days", 365.0) or 365.0)
    rs_buttons = [
        dict(count=1, label="1 Day", step="day", stepmode="backward"),
        dict(count=7, label="1 Week", step="day", stepmode="backward"),
    ]
    if recorded_days >= 14.0:
        rs_buttons.append(dict(count=14, label="2 Weeks", step="day", stepmode="backward"))
    if recorded_days >= 28.0:
        rs_buttons.append(dict(count=1, label="1 Month", step="month", stepmode="backward"))
    rs_buttons.append(dict(step="all", label="Full Year" if is_full_year else "Full Period"))

    fig.update_xaxes(
        gridcolor="rgba(148, 163, 184, 0.12)",
        rangeselector=dict(
            buttons=rs_buttons,
            bgcolor="rgba(30, 41, 59, 0.85)",
            activecolor="#3B82F6",
            font=dict(color="#E2E8F0"),
            y=1.06,
        ),
        row=1,
        col=1,
    )
    fig.update_xaxes(
        title_text="Time (15-min intervals)",
        gridcolor="rgba(148, 163, 184, 0.12)",
        rangeslider=dict(visible=True, thickness=0.05),
        row=2,
        col=1,
    )

    p_load_c = compacted["p_load"]
    soc_pct_c = compacted["soc_pct"]
    eff_initial_range = initial_range
    if eff_initial_range is None:
        if timeframe in ("All", "Full Year"):
            eff_initial_range = None
        elif timeframe in ("1M", "3M", "7D", "Peak Week"):
            days_map = {"7D": 7.0, "Peak Week": 7.0, "1M": 30.0, "3M": 90.0}
            eff_initial_range = compute_focus_range_for_timestamps(
                timestamps=ts, load_kw=p_load_c, days=days_map.get(timeframe, 7.0),
                soc_pct=soc_pct_c, enable_battery=cfg.enable_battery, max_soc_pct=cfg.max_soc_pct,
            )
        else:
            span_days = (pd.Timestamp(ts[-1]) - pd.Timestamp(ts[0])).total_seconds() / 86400.0 if len(ts) > 1 else 0.0
            eff_initial_range = (
                None
                if span_days <= 31.0
                else compute_focus_range_for_timestamps(
                    timestamps=ts, load_kw=p_load_c, days=7.0,
                    soc_pct=soc_pct_c, enable_battery=cfg.enable_battery, max_soc_pct=cfg.max_soc_pct,
                )
            )

    if eff_initial_range:
        fig.update_xaxes(range=eff_initial_range)
    if focus_event:
        apply_phase_focus_highlight(fig, focus_event, color_overrides=c)

    fig.update_layout(
        template="plotly_dark", separators=get_plotly_separators(),
        height=height,
        hovermode="x unified",
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        margin=dict(l=60, r=60, t=90, b=40),
        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=1.10,
            xanchor="left",
            x=0.0,
            bgcolor="rgba(0,0,0,0)",
            font=dict(size=11),
        ),
    )

    return fig
