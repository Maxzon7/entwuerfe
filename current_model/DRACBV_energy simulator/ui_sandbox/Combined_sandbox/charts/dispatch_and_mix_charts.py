"""
Interactive Plotly visualizations for baseline consumption, synchronized 15-minute
dispatch & battery SoC, supply mix donut, and component utilization bars.
"""

from typing import Any, Dict, List, Optional, Tuple
import numpy as np
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from ..combined_sandbox_engine import (
    CombinedSimulationResult,
    SystemUtilizationDiagnostics,
    extract_bess_phase_events,
    extract_combined_solar_phase_events,
    extract_grid_excess_phase_events,
    extract_standalone_solar_phase_events,
    fmt_num,
    get_plotly_separators,
)
from .phase_overlay_helpers import (
    DEFAULT_POWERFLOW_COLORS,
    _hex_to_rgba,
    _mask_gap_for_webgl_fill,
    _resolve_colors,
    build_bess_phase_label_traces,
    build_grid_excess_above_limit_band,
    build_grid_excess_label_traces,
    build_grid_import_excess_hover_suffix,
    build_solar_direct_label_traces,
    build_solar_production_label_traces,
    compact_dispatch_arrays_for_chart,
    resolve_dispatch_focus_window,
    slice_hover_text,
)
from .phase_focus_charts import apply_phase_focus_highlight

def _resolve_window_slice(
    timestamps: pd.DatetimeIndex,
    load_kw: np.ndarray,
    timeframe: str = "7D",
) -> Tuple[int, int]:
    """
    Determines the start and end index for a selected timeframe window:
      - "7D" or "Peak Week": 7-day window centered around the annual maximum peak demand
      - "1M": 30-day window centered around the annual maximum peak demand
      - "3M": 90-day window centered around the annual maximum peak demand
      - "All" or "Full Year": Full 35,040 steps
    """
    n = len(load_kw)
    if n == 0 or timeframe in ("All", "Full Year"):
        return 0, n

    peak_idx = int(np.argmax(load_kw))
    steps_per_day = 96

    if timeframe in ("7D", "Peak Week"):
        span = 7 * steps_per_day
    elif timeframe == "1M":
        span = 30 * steps_per_day
    elif timeframe == "3M":
        span = 90 * steps_per_day
    else:
        return 0, n

    half_w = span // 2
    start_i = max(0, peak_idx - half_w)
    end_i = min(n, start_i + span)
    start_i = max(0, end_i - span)
    return start_i, end_i


def create_consumption_baseline_figure(
    timestamps: pd.DatetimeIndex,
    load_kw: np.ndarray,
    timeframe: str = "All",
) -> go.Figure:
    """
    Creates the clean 15-minute Consumption Baseline chart with Range-Slider.
    """
    s_idx, e_idx = _resolve_window_slice(timestamps, load_kw, timeframe=timeframe)
    ts_slice = timestamps[s_idx:e_idx]
    load_slice = np.asarray(load_kw[s_idx:e_idx], dtype=np.float32)

    peak_kw = float(np.max(load_kw)) if len(load_kw) > 0 else 0.0
    avg_kw = float(np.mean(load_kw)) if len(load_kw) > 0 else 0.0

    fig = go.Figure()

    fig.add_trace(
        go.Scattergl(
            x=ts_slice,
            y=load_slice,
            mode="lines",
            name="Consumption (kW)",
            line=dict(color="#38BDF8", width=1.4),
            fill="tozeroy",
            fillcolor="rgba(56, 189, 248, 0.14)",
            hovertemplate="<b>%{x|%Y-%m-%d %H:%M}</b><br>Consumption: %{y:,.1f} kW<extra></extra>",
        )
    )

    fig.add_hline(
        y=peak_kw,
        line_dash="dot",
        line_color="#F87171",
        line_width=1.3,
        annotation_text=f"Peak Demand: {peak_kw:,.1f} kW",
        annotation_position="top right",
        annotation_font=dict(color="#F87171", size=11),
    )

    fig.add_hline(
        y=avg_kw,
        line_dash="dash",
        line_color="#94A3B8",
        line_width=1.1,
        annotation_text=f"Average Load: {fmt_num(avg_kw, 1)} kW",
        annotation_position="bottom right",
        annotation_font=dict(color="#94A3B8", size=11),
    )

    fig.update_layout(
        template="plotly_dark", separators=get_plotly_separators(),
        height=440,
        margin=dict(l=55, r=25, t=45, b=45),
        paper_bgcolor="rgba(15, 23, 42, 0.0)",
        plot_bgcolor="rgba(15, 23, 42, 0.45)",
        title=dict(
            text=f"Consumption Profile ({timeframe})",
            font=dict(size=15, color="#F8FAFC"),
            x=0.0,
        ),
        xaxis=dict(
            title="Time",
            gridcolor="rgba(148, 163, 184, 0.12)",
            showspikes=True,
            rangeslider=dict(visible=False),
        ),
        yaxis=dict(
            title="Power (kW)",
            gridcolor="rgba(148, 163, 184, 0.12)",
            rangemode="tozero",
        ),
        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=1.02,
            xanchor="right",
            x=1.0,
            bgcolor="rgba(0,0,0,0)",
        ),
        hovermode="x unified",
    )

    return fig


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
      - Upper Subplot (15-Minute Power Dispatch in kW):
          * Facility Load (kW) line (#94A3B8)
          * Grid Import (kW) line (#3B82F6) capped at Grid Limit
          * Solar Direct (kW) yellow area (#FACC15) when Solar enabled
          * Solar Production (kW) solid amber-gold line (#F59E0B), respecting Inverter Limit, hidden by default
          * Solar Total Potential (kW) dashed orchid line (#E879F9), unclipped max, hidden by default
          * BESS Discharge (kW) green area (#22C55E) when Battery enabled
          * BESS Charge (kW, shown negative) cyan dotted area (#06B6D4) when Battery enabled
          * Generator Output (kW) orange area (#F97316) when Generator enabled
          * Grid Excess (kW) red area (#EF4444) highlighting any unmet overload
          * Red dashed Grid Limit line (#F87171) with top-left annotation
      - Lower Subplot (Synchronized X-Axis):
          * Battery State of Charge (% and stored kWh)
          * Primary Y-axis: SoC (%) [0, 105%] with translucent purple gradient (#A78BFA)
          * Secondary Y-axis: Stored Energy (kWh) [0, capacity * 1.05] dotted curve (#C4B5FD)
          * Bounds: Labeled dashed lines for SoC Min and SoC Max
          * Generator Active operating phases shaded in orange
      - Interactivity:
          * Full 35,040 points loaded in GPU WebGL (go.Scattergl) for 60 FPS performance
          * Native Plotly rangeselector: [1 Day] [1 Week] [2 Weeks] [1 Month] [Full Year]
          * Native range-slider on lower panel driving both panels synchronously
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
    p_unmet = p_unmet_raw
    p_gen_out = np.asarray(sim_res.gen_output_kw, dtype=np.float32)
    p_grid_imp_raw = np.asarray(sim_res.grid_import_kw, dtype=np.float32)
    p_grid_imp = p_grid_imp_raw
    soc_pct = np.asarray(sim_res.bess_soc_pct, dtype=np.float32)
    soc_kwh = np.asarray(sim_res.bess_energy_kwh, dtype=np.float32)
    gen_active_pct = np.where(sim_res.gen_running_mask, np.float32(100.0), np.float32(0.0))

    cfg, rules = sim_res.system_config, sim_res.rules_config
    c = _resolve_colors(color_overrides)
    is_gap = getattr(sim_res, "is_gap", None)
    gap_b: Optional[np.ndarray] = np.asarray(is_gap, dtype=bool) if is_gap is not None and np.any(is_gap) else None

    has_grid_excess = p_unmet.size > 0 and float(np.nanmax(np.nan_to_num(p_unmet, nan=0.0))) > 0.05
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
            "p_unmet": p_unmet, "p_gen_out": p_gen_out, "p_grid_imp": p_grid_imp,
            "soc_pct": soc_pct, "soc_kwh": soc_kwh, "gen_active_pct": gen_active_pct,
        },
        line_keys=("p_load", "p_solar_prod", "p_solar_pot", "p_grid_imp", "soc_pct", "soc_kwh"),
        webgl_fill_keys=("p_solar_dir", "p_bess_dis", "p_bess_chg", "p_unmet", "p_gen_out", "gen_active_pct"),
        gap_mask=gap_b,
    )
    p_load, p_solar_prod = compacted["p_load"], compacted["p_solar_prod"]
    p_solar_pot, p_solar_dir = compacted["p_solar_pot"], compacted["p_solar_dir"]
    p_bess_dis, p_bess_chg = compacted["p_bess_dis"], compacted["p_bess_chg"]
    p_unmet, p_gen_out = compacted["p_unmet"], compacted["p_gen_out"]
    p_grid_imp, soc_pct = compacted["p_grid_imp"], compacted["soc_pct"]
    soc_kwh, gen_active_pct = compacted["soc_kwh"], compacted["gen_active_pct"]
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

    # --- ROW 1: Facility Load, Grid Import, Solar, BESS, Gen & Deficit (BESS Sandbox Standard) ---
    # 1. Facility Load
    fig.add_trace(
        go.Scattergl(
            x=ts,
            y=p_load,
            mode="lines",
            name="Facility Load (kW)",
            connectgaps=False,
            line=dict(color=c["facility_load"], width=1.0),
            hovertemplate="Load: <b>%{y:,.1f} kW</b><extra></extra>",
        ),
        row=1,
        col=1,
    )

    # 2a. Shaded Grid Excess Above Limit (default active SVG polygon fill directly under Grid Import)
    if has_grid_excess and x_poly:
        fig.add_trace(
            go.Scatter(
                x=x_poly, y=y_poly, mode="lines", name="Grid Excess (Above Limit)",
                connectgaps=False, line=dict(color="rgba(0,0,0,0)", width=0.0),
                fill="toself", fillcolor=_hex_to_rgba(c["grid_excess"], 0.45),
                hoverinfo="skip",
            ),
            row=1, col=1,
        )

    # 2b. Grid Import
    fig.add_trace(
        go.Scattergl(
            x=ts,
            y=p_grid_imp,
            text=grid_imp_hover_suffix,
            mode="lines",
            name="Grid Import (kW)",
            connectgaps=False,
            line=dict(color=c["grid_import"], width=1.4),
            hovertemplate="Grid: <b>%{y:,.1f} kW</b>%{text}<extra></extra>",
        ),
        row=1,
        col=1,
    )

    # 3. Solar Direct, Production & Total Potential (when enabled)
    if cfg.enable_solar and sol_phase is not None:
        fig.add_trace(
            go.Scattergl(
                x=ts, y=p_solar_dir, text=slice_hover_text(sol_phase.direct_hover_suffix, keep_idx), mode="lines",
                name="Solar Direct (kW)", connectgaps=False,
                line=dict(color=c["solar_direct"], width=1.0),
                fill="tozeroy", fillcolor=_hex_to_rgba(c["solar_direct"], 0.25),
                hovertemplate="Solar Direct: <b>%{y:,.1f} kW</b>%{text}<extra></extra>",
            ),
            row=1, col=1,
        )
        fig.add_trace(
            go.Scattergl(
                x=ts, y=p_solar_prod, text=slice_hover_text(sol_phase.prod_hover_suffix, keep_idx), mode="lines",
                name="Solar Production (kW)", connectgaps=False,
                line=dict(color=c["solar_production"], width=1.8), visible="legendonly",
                hovertemplate="Solar Production (AC, w/ Inverter Limit): <b>%{y:,.1f} kW</b>%{text}<extra></extra>",
            ),
            row=1, col=1,
        )
        fig.add_trace(
            go.Scattergl(
                x=ts, y=p_solar_pot, text=slice_hover_text(sol_phase.pot_hover_suffix, keep_idx), mode="lines",
                name="Solar Total Potential (kW)", connectgaps=False,
                line=dict(color=c["solar_potential"], width=1.5, dash="dash"), visible="legendonly",
                hovertemplate="Solar Total Potential (Unclipped): <b>%{y:,.1f} kW</b>%{text}<extra></extra>",
            ),
            row=1, col=1,
        )
        for lbl_tr in build_solar_direct_label_traces(sol_phase, show_phase_labels=show_phase_labels):
            fig.add_trace(lbl_tr, row=1, col=1)

    # 4. Battery Discharge & Recharge (when enabled)
    if cfg.enable_battery and phase_res is not None:
        fig.add_trace(
            go.Scattergl(
                x=ts,
                y=p_bess_dis,
                text=slice_hover_text(phase_res.dis_hover_suffix, keep_idx),
                mode="lines",
                name="BESS Discharge (kW)",
                connectgaps=False,
                line=dict(color=c["bess_discharge"], width=1.0),
                fill="tozeroy",
                fillcolor=_hex_to_rgba(c["bess_discharge"], 0.25),
                hovertemplate="Discharge: <b>%{y:,.1f} kW</b>%{text}<extra></extra>",
            ),
            row=1,
            col=1,
        )

        fig.add_trace(
            go.Scattergl(
                x=ts,
                y=-p_bess_chg,
                text=slice_hover_text(phase_res.chg_hover_suffix, keep_idx),
                mode="lines",
                name="BESS Charge (kW, shown negative)",
                connectgaps=False,
                line=dict(color=c["bess_charge"], width=1.0, dash="dot"),
                fill="tozeroy",
                fillcolor=_hex_to_rgba(c["bess_charge"], 0.18),
                hovertemplate="Charge: <b>%{y:,.1f} kW</b>%{text}<extra></extra>",
            ),
            row=1,
            col=1,
        )
        for lbl_tr in build_bess_phase_label_traces(phase_res, show_phase_labels=show_phase_labels):
            fig.add_trace(lbl_tr, row=1, col=1)

    # 5. Generator Output (when enabled)
    if cfg.enable_generator:
        fig.add_trace(
            go.Scattergl(
                x=ts,
                y=p_gen_out,
                mode="lines",
                name="Generator Output (kW)",
                connectgaps=False,
                line=dict(color=c["generator_output"], width=1.1),
                fill="tozeroy",
                fillcolor=_hex_to_rgba(c["generator_output"], 0.35),
                hovertemplate="Generator Output: <b>%{y:,.1f} kW</b><extra></extra>",
            ),
            row=1,
            col=1,
        )

    # 6. Separate Zero-Based Grid Excess Curve (hidden by default; click legend to show) & Peak Labels
    if exc_phase is not None:
        fig.add_trace(
            go.Scattergl(
                x=ts, y=p_unmet, text=slice_hover_text(exc_phase.excess_hover_suffix, keep_idx), mode="lines",
                name="Grid Excess (kW)", connectgaps=False, visible="legendonly",
                line=dict(color=c["grid_excess"], width=1.8), fill="tozeroy",
                fillcolor=_hex_to_rgba(c["grid_excess"], 0.45),
                hovertemplate="Grid Excess: <b>%{y:,.1f} kW</b>%{text}<extra></extra>",
            ),
            row=1, col=1,
        )
        for lbl_tr in build_grid_excess_label_traces(
            exc_phase,
            show_phase_labels=show_phase_labels,
            y_offset_kw=float(cfg.grid_limit_kw),
        ):
            fig.add_trace(lbl_tr, row=1, col=1)

    # 7. Red dashed Grid Limit horizontal line with top-left annotation (BESS Standard)
    fig.add_hline(
        y=cfg.grid_limit_kw,
        row=1,
        col=1,
        line=dict(color=c["grid_limit"], width=1.6, dash="dash"),
        annotation_text=f"Grid Limit {cfg.grid_limit_kw:,.0f} kW",
        annotation_position="top left",
        annotation_font_color=c["grid_limit"],
    )

    # 8. Yellow dashed Inverter AC Limit line (clickable in legend to show/hide)
    if (
        cfg.enable_solar
        and sim_res.solar_derivation is not None
        and float(getattr(sim_res.solar_derivation, "inverter_ac_kw", 0.0)) > 0.0
        and len(ts) > 0
    ):
        inv_kw = float(sim_res.solar_derivation.inverter_ac_kw)
        fig.add_trace(
            go.Scattergl(
                x=ts,
                y=np.full(len(ts), inv_kw, dtype=np.float32),
                mode="lines",
                name=f"Inverter Limit ({inv_kw:,.0f} kW)",
                line=dict(color=c["inverter_limit"], width=1.6, dash="dash"),
                hovertemplate="Inverter AC Limit: <b>%{y:,.1f} kW</b><extra></extra>",
            ),
            row=1,
            col=1,
        )

    # --- ROW 2: Battery SoC (% & kWh) & Generator Active Phases ---
    if cfg.enable_generator:
        fig.add_trace(
            go.Scattergl(
                x=ts,
                y=gen_active_pct,
                mode="lines",
                name="Generator Active",
                connectgaps=False,
                line=dict(width=0.0, color=_hex_to_rgba(c["generator_output"], 0.0)),
                fill="tozeroy",
                fillcolor=_hex_to_rgba(c["generator_output"], 0.22),
                hovertemplate="Generator Active: %{y:.0f}%<extra></extra>",
            ),
            row=2,
            col=1,
            secondary_y=False,
        )

    if cfg.enable_battery:
        # Primary axis: State of Charge (%)
        fig.add_trace(
            go.Scattergl(
                x=ts,
                y=soc_pct,
                mode="lines",
                name="SoC (%)",
                connectgaps=False,
                line=dict(color=c["bess_soc"], width=1.6),
                fill="tozeroy",
                fillcolor=_hex_to_rgba(c["bess_soc"], 0.15),
                hovertemplate="SoC: <b>%{y:.1f} %</b><extra></extra>",
            ),
            row=2,
            col=1,
            secondary_y=False,
        )

        # Secondary axis: Stored Energy (kWh)
        fig.add_trace(
            go.Scattergl(
                x=ts,
                y=soc_kwh,
                mode="lines",
                name="Stored Energy (kWh)",
                connectgaps=False,
                line=dict(color="#C4B5FD", width=0.8, dash="dot"),
                opacity=0.5,
                hovertemplate="Stored: <b>%{y:,.1f} kWh</b><extra></extra>",
            ),
            row=2,
            col=1,
            secondary_y=True,
        )

        # Min SoC line
        fig.add_hline(
            y=cfg.min_soc_pct,
            line_dash="dash",
            line_color="#F59E0B",
            line_width=1.2,
            annotation_text=f"SoC Min {cfg.min_soc_pct:.0f}%",
            annotation_position="bottom right",
            annotation_font_color="#F59E0B",
            row=2,
            col=1,
        )

        # Max SoC line
        fig.add_hline(
            y=cfg.max_soc_pct,
            line_dash="dash",
            line_color="#F59E0B",
            line_width=1.2,
            annotation_text=f"SoC Max {cfg.max_soc_pct:.0f}%",
            annotation_position="bottom right",
            annotation_font_color="#F59E0B",
            row=2,
            col=1,
        )

        # Peak Reserve SoC line if Self-Consumption + Peak Reserve is active AND Solar is enabled
        if cfg.enable_solar and rules.rule2_battery_strategy == "self_consumption_reserve":
            fig.add_hline(
                y=rules.peak_reserve_soc_pct,
                line_dash="dot",
                line_color="#38BDF8",
                line_width=1.2,
                annotation_text=f"Peak Reserve ({rules.peak_reserve_soc_pct:.0f}%)",
                annotation_position="top left",
                annotation_font_color="#38BDF8",
                row=2,
                col=1,
            )
    else:
        # Render a subtle zero-level baseline on row 2 when Battery is inactive
        fig.add_trace(
            go.Scattergl(
                x=ts,
                y=np.zeros(len(ts)),
                mode="lines",
                name="Battery Level (Inactive)",
                line=dict(color="#475569", width=1.0, dash="dot"),
                hovertemplate="Battery Inactive (0%)<extra></extra>",
            ),
            row=2,
            col=1,
            secondary_y=False,
        )

    cap_val = max(float(cfg.battery_capacity_kwh), 1.0) if cfg.enable_battery else 100.0

    fig.update_yaxes(
        title_text="Power (kW)",
        gridcolor="rgba(148, 163, 184, 0.12)",
        row=1,
        col=1,
    )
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

    # Shared range selector (top axis) + slider (bottom axis) matching BESS Sandbox Standard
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

    # Determine initial focus window (full recorded period for <= 31 days; else deepest SoC dip / peak load)
    eff_initial_range = initial_range
    if eff_initial_range is None:
        if timeframe in ("All", "Full Year"):
            eff_initial_range = None
        elif timeframe in ("1M", "3M", "7D", "Peak Week"):
            days_map = {"7D": 7.0, "Peak Week": 7.0, "1M": 30.0, "3M": 90.0}
            eff_initial_range = compute_focus_range_for_timestamps(
                timestamps=ts, load_kw=p_load, days=days_map.get(timeframe, 7.0),
                soc_pct=soc_pct, enable_battery=cfg.enable_battery, max_soc_pct=cfg.max_soc_pct,
            )
        else:
            span_days = (pd.Timestamp(ts[-1]) - pd.Timestamp(ts[0])).total_seconds() / 86400.0 if len(ts) > 1 else 0.0
            eff_initial_range = (
                None
                if span_days <= 31.0
                else compute_focus_range_for_timestamps(
                    timestamps=ts, load_kw=p_load, days=7.0,
                    soc_pct=soc_pct, enable_battery=cfg.enable_battery, max_soc_pct=cfg.max_soc_pct,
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
def create_supply_mix_pie_figure(
    diag: SystemUtilizationDiagnostics,
    height: int = 340,
) -> go.Figure:
    """
    Creates a Donut/Pie chart showing how annual facility electricity consumption (MWh & %)
    is supplied across Grid Direct, Solar Direct, Battery Discharge, and Generator Output.
    """
    raw_items = [
        ("Grid Direct", max(0.0, diag.grid_direct_kwh) / 1000.0, "#3B82F6"),
        ("Solar Direct", max(0.0, diag.solar_direct_kwh) / 1000.0, "#FACC15"),
        ("Battery Discharge", max(0.0, diag.battery_discharge_kwh) / 1000.0, "#22C55E"),
        ("Generator Output", max(0.0, diag.generator_direct_kwh) / 1000.0, "#F97316"),
    ]
    active_items = [(lbl, mwh, clr) for lbl, mwh, clr in raw_items if mwh > 0.001]
    if not active_items:
        active_items = [("Grid Direct", 1.0, "#3B82F6")]

    labels = [x[0] for x in active_items]
    values = [round(x[1], 2) for x in active_items]
    colors = [x[2] for x in active_items]

    fig = go.Figure(
        data=[
            go.Pie(
                labels=labels,
                values=values,
                hole=0.54,
                sort=False,
                direction="clockwise",
                marker=dict(colors=colors, line=dict(color="#0F172A", width=2)),
                textinfo="label+percent",
                textposition="inside",
                insidetextorientation="horizontal",
                hovertemplate="<b>%{label}</b><br>%{value:,.1f} MWh/yr (%{percent})<extra></extra>",
            )
        ]
    )

    ann_mwh = diag.annual_consumption_kwh / 1000.0
    fig.update_layout(
        template="plotly_dark", separators=get_plotly_separators(),
        height=height,
        margin=dict(l=15, r=15, t=42, b=15),
        paper_bgcolor="rgba(15, 23, 42, 0.0)",
        plot_bgcolor="rgba(15, 23, 42, 0.0)",
        title=dict(
            text="Annual Electricity Coverage by Source (%)",
            font=dict(size=14, color="#F8FAFC"),
            x=0.0,
        ),
        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=-0.12,
            xanchor="center",
            x=0.5,
            bgcolor="rgba(0,0,0,0)",
            font=dict(size=11),
        ),
        annotations=[
            dict(
                text=f"<b>{fmt_num(ann_mwh, 0)} MWh</b><br><span style='font-size:11px;color:#94A3B8;'>Annual Load</span>",
                x=0.5,
                y=0.5,
                font=dict(size=14, color="#F8FAFC"),
                showarrow=False,
            )
        ],
    )
    return fig


def create_component_utilization_bars_figure(
    diag: SystemUtilizationDiagnostics,
    height: int = 340,
) -> go.Figure:
    """
    Creates a 0-100% stacked horizontal bar chart showing how much of each installed
    asset's capability is actively used vs. sitting unused/idle across the full year.
    """
    rows: List[Tuple[str, float, float, str, str]] = []

    if diag.gen_enabled and diag.gen_rated_kw > 0:
        gen_used = min(100.0, max(0.0, diag.gen_power_utilization_pct))
        gen_idle = round(100.0 - gen_used, 1)
        gen_txt = f"{gen_used:.0f}% ({diag.gen_peak_used_kw:,.0f} / {diag.gen_rated_kw:,.0f} kW)"
        gen_idle_txt = f"Unused peak headroom: {max(0.0, diag.gen_rated_kw - diag.gen_peak_used_kw):,.0f} kW | {diag.gen_runtime_hours:,.1f} hrs/yr"
    else:
        gen_used, gen_idle = 0.0, 0.0
        gen_txt = "Inactive"
        gen_idle_txt = "Generator inactive"
    rows.append(("Generator Power (kW)", gen_used, gen_idle, gen_txt, gen_idle_txt))

    if diag.bess_enabled and diag.bess_usable_window_kwh > 0:
        bc_used = min(100.0, max(0.0, diag.bess_capacity_utilization_pct))
        bc_idle = round(100.0 - bc_used, 1)
        bc_txt = f"{bc_used:.0f}% ({diag.bess_max_depth_used_kwh:,.0f} / {diag.bess_usable_window_kwh:,.0f} kWh)"
        bc_idle_txt = f"Untouched usable capacity: {diag.bess_unused_usable_kwh:,.0f} kWh (Installed: {diag.bess_installed_kwh:,.0f} kWh)"
    else:
        bc_used, bc_idle = 0.0, 0.0
        bc_txt = "Inactive"
        bc_idle_txt = "Battery storage inactive"
    rows.append(("Battery Capacity (kWh)", bc_used, bc_idle, bc_txt, bc_idle_txt))

    if diag.solar_enabled and diag.solar_total_potential_kwh > 0:
        sol_used = min(100.0, max(0.0, diag.solar_utilization_pct))
        sol_idle = round(100.0 - sol_used, 1)
        sol_used_mwh = (diag.solar_used_direct_kwh + diag.solar_used_via_battery_kwh) / 1000.0
        sol_tot_mwh = diag.solar_total_potential_kwh / 1000.0
        sol_txt = f"{sol_used:.0f}% ({sol_used_mwh:,.0f} / {sol_tot_mwh:,.0f} MWh)"
        sol_idle_txt = f"Exported / unused surplus: {diag.solar_exported_unused_kwh / 1000.0:,.0f} MWh/yr"
    else:
        sol_used, sol_idle = 0.0, 0.0
        sol_txt = "Inactive"
        sol_idle_txt = "Solar array inactive"
    rows.append(("Solar Yield (MWh)", sol_used, sol_idle, sol_txt, sol_idle_txt))

    y_labels = [r[0] for r in rows]
    used_vals = [round(r[1], 1) for r in rows]
    idle_vals = [round(r[2], 1) for r in rows]
    used_texts = [r[3] for r in rows]
    idle_hovers = [r[4] for r in rows]

    fig = go.Figure()
    fig.add_trace(
        go.Bar(
            y=y_labels,
            x=used_vals,
            orientation="h",
            name="Actively Used (%)",
            marker_color="#22C55E",
            text=used_texts,
            textposition="auto",
            customdata=used_texts,
            hovertemplate="<b>%{y}</b><br>Used: %{customdata}<extra></extra>",
        )
    )
    fig.add_trace(
        go.Bar(
            y=y_labels,
            x=idle_vals,
            orientation="h",
            name="Unused / Idle Reserve (%)",
            marker_color="rgba(148, 163, 184, 0.25)",
            customdata=idle_hovers,
            hovertemplate="<b>%{y}</b><br>%{customdata} (%{x:.1f}%)<extra></extra>",
        )
    )

    fig.update_layout(
        barmode="stack",
        template="plotly_dark", separators=get_plotly_separators(),
        height=height,
        margin=dict(l=15, r=20, t=58, b=42),
        paper_bgcolor="rgba(15, 23, 42, 0.0)",
        plot_bgcolor="rgba(15, 23, 42, 0.45)",
        title=dict(
            text="Component Utilization (Used % vs. Unused Reserve)",
            font=dict(size=14, color="#F8FAFC"),
            x=0.0,
        ),
        xaxis=dict(
            range=[0, 100],
            title="Share of Installed / Usable Capacity (%)",
            gridcolor="rgba(148, 163, 184, 0.12)",
        ),
        yaxis=dict(
            gridcolor="rgba(148, 163, 184, 0.08)",
        ),
        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=1.02,
            xanchor="right",
            x=1.0,
            bgcolor="rgba(0,0,0,0)",
            font=dict(size=11),
        ),
    )
    return fig


def create_solar_production_figure(
    timestamps: pd.DatetimeIndex,
    solar_production_kw: np.ndarray,
    solar_potential_kw: np.ndarray,
    inverter_ac_kw: float = 0.0,
    initial_range: Optional[List[Any]] = None,
    height: int = 430,
    color_overrides: Optional[Dict[str, str]] = None,
    show_phase_labels: bool = False,
) -> go.Figure:
    """
    Standalone consumption-independent WebGL chart comparing Solar Production (kW),
    unclipped Solar Total Potential (kW), and optional Inverter Limit (kW).
    """
    ts = timestamps
    prod_arr = np.asarray(solar_production_kw, dtype=np.float32)
    pot_arr = np.asarray(solar_potential_kw, dtype=np.float32)
    c = _resolve_colors(color_overrides)
    sol_phase = extract_standalone_solar_phase_events(ts, prod_arr, pot_arr)

    fig = go.Figure()
    fig.add_trace(
        go.Scattergl(
            x=ts, y=prod_arr, text=sol_phase.prod_hover_suffix, mode="lines",
            name="Solar Production (kW)", line=dict(color=c["solar_production"], width=2.0),
            fill="tozeroy", fillcolor=_hex_to_rgba(c["solar_production"], 0.16),
            hovertemplate="Solar Production (Usable AC): <b>%{y:,.1f} kW</b>%{text}<extra></extra>",
        )
    )
    fig.add_trace(
        go.Scattergl(
            x=ts, y=pot_arr, text=sol_phase.pot_hover_suffix, mode="lines",
            name="Solar Total Potential (kW)", line=dict(color=c["solar_potential"], width=1.6, dash="dash"),
            hovertemplate="Solar Total Potential (Unclipped): <b>%{y:,.1f} kW</b>%{text}<extra></extra>",
        )
    )
    for lbl_tr in build_solar_production_label_traces(sol_phase, show_phase_labels=show_phase_labels):
        fig.add_trace(lbl_tr)
    inv_kw = float(inverter_ac_kw or 0.0)
    if inv_kw > 0.0 and len(ts) > 0:
        fig.add_trace(
            go.Scattergl(
                x=ts,
                y=np.full(len(ts), inv_kw, dtype=np.float32),
                mode="lines",
                name=f"Inverter Limit ({inv_kw:,.0f} kW)",
                line=dict(color=c["inverter_limit"], width=1.6, dash="dash"),
                hovertemplate="Inverter AC Limit: <b>%{y:,.1f} kW</b><extra></extra>",
            )
        )

    focus_range = initial_range or compute_focus_range_for_timestamps(ts, pot_arr if len(pot_arr) > 0 else prod_arr, days=7.0)
    fig.update_layout(
        template="plotly_dark", height=height, hovermode="x unified", separators=get_plotly_separators(),
        paper_bgcolor="rgba(15, 23, 42, 0.0)", plot_bgcolor="rgba(15, 23, 42, 0.45)",
        margin=dict(l=55, r=25, t=65, b=45),
        title=dict(text="Solar Production vs. Unclipped Solar Potential (kW)", font=dict(size=14, color="#F8FAFC"), x=0.0),
        xaxis=dict(
            title="Time (15-min intervals)", gridcolor="rgba(148, 163, 184, 0.12)", range=focus_range,
            rangeselector=dict(
                buttons=[
                    dict(count=1, label="1 Day", step="day", stepmode="backward"),
                    dict(count=7, label="1 Week", step="day", stepmode="backward"),
                    dict(count=14, label="2 Weeks", step="day", stepmode="backward"),
                    dict(count=1, label="1 Month", step="month", stepmode="backward"),
                    dict(step="all", label="Full Year"),
                ],
                bgcolor="rgba(30, 41, 59, 0.85)", activecolor="#F59E0B", font=dict(color="#E2E8F0"),
            ),
            rangeslider=dict(visible=True, thickness=0.06),
        ),
        yaxis=dict(title="Power (kW)", gridcolor="rgba(148, 163, 184, 0.12)", rangemode="tozero"),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1.0, bgcolor="rgba(0,0,0,0)"),
    )
    return fig
