"""
Row 1 (power dispatch) and Row 2 (Battery SoC & generator activity) Plotly trace builders
for the synchronized master dispatch chart (`ui_sandbox/Combined_sandbox/charts/dispatch_traces.py`).
"""

from typing import Any, Dict, List, Optional
import numpy as np
import plotly.graph_objects as go

from ..domain.models import CombinedSimulationResult, CombinedSystemConfig, InteractionRulesConfig
from ..simulation.events import (
    BessPhaseEventsResult,
    GridExcessPhaseEventsResult,
    SolarPhaseEventsResult,
)
from .overlay_geometry import _hex_to_rgba, slice_hover_text
from .overlay_labels import (
    build_bess_phase_label_traces,
    build_grid_excess_label_traces,
    build_solar_direct_label_traces,
)


def _add_dispatch_power_traces(
    fig: go.Figure,
    *,
    ts: Any,
    compacted: Dict[str, np.ndarray],
    keep_idx: Optional[np.ndarray],
    cfg: CombinedSystemConfig,
    c: Dict[str, str],
    sim_res: CombinedSimulationResult,
    has_grid_excess: bool,
    x_poly: List[Any],
    y_poly: List[Optional[float]],
    grid_imp_hover_suffix: List[str],
    sol_phase: Optional[SolarPhaseEventsResult],
    phase_res: Optional[BessPhaseEventsResult],
    exc_phase: Optional[GridExcessPhaseEventsResult],
    show_phase_labels: bool,
) -> None:
    """Appends all Row 1 (15-Minute Power Dispatch) traces and threshold lines."""
    p_load = compacted["p_load"]
    p_grid_imp = compacted["p_grid_imp"]
    p_solar_dir = compacted["p_solar_dir"]
    p_solar_prod = compacted["p_solar_prod"]
    p_solar_pot = compacted["p_solar_pot"]
    p_bess_dis = compacted["p_bess_dis"]
    p_bess_chg = compacted["p_bess_chg"]
    p_gen_out = compacted["p_gen_out"]
    p_unmet = compacted["p_unmet"]

    # 1. Facility Load
    fig.add_trace(
        go.Scattergl(
            x=ts,
            y=p_load,
            mode="lines",
            name="Consumption (kW)",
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


def _add_dispatch_soc_traces(
    fig: go.Figure,
    *,
    ts: Any,
    compacted: Dict[str, np.ndarray],
    cfg: CombinedSystemConfig,
    rules: InteractionRulesConfig,
    c: Dict[str, str],
) -> None:
    """Appends Row 2 (Battery SoC %, stored kWh & Generator active shading) traces."""
    gen_active_pct = compacted["gen_active_pct"]
    soc_pct = compacted["soc_pct"]
    soc_kwh = compacted["soc_kwh"]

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
