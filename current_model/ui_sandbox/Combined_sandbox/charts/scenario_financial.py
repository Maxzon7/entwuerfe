"""
Financial Scenario Comparison Plotly figures (`1..N` scenarios):
  - 15-Year Cumulative TCO & Break-Even Comparison
  - Year-1 Annual Cost Structure Stack
  - CAPEX vs. 15-Year OPEX Shift & Value Created
(`ui_sandbox/Combined_sandbox/charts/scenario_financial.py`)
"""

from typing import List, Optional, Sequence
import numpy as np
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from ..domain.models import CombinedScenarioSnapshot
from .scenario_common import (
    BASELINE_LINE_COLOR,
    _apply_comparison_layout,
    _empty_comparison_figure,
    _fin_snapshots,
    _palette_style,
    _resolve_snapshot_currency,
    _short_slot_label,
)


def create_ab_15y_tco_comparison_figure(
    snap_a: Optional[CombinedScenarioSnapshot] = None,
    snap_b: Optional[CombinedScenarioSnapshot] = None,
    height: int = 440,
    scenarios: Optional[Sequence[CombinedScenarioSnapshot]] = None,
) -> go.Figure:
    """
    Plots cumulative 15-Year Total Cost of Ownership (TCO) trajectories comparing
    Current Situation (dashed red) vs. all active scenarios, including Break-Even
    crossover markers and Battery Repowering step markers.
    """
    fin_snaps = _fin_snapshots(snap_a, snap_b, scenarios=scenarios)
    ref = next(
        (s for s in fin_snaps if s.cashflow_15y_df is not None and not s.cashflow_15y_df.empty),
        None,
    )
    if ref is None:
        return _empty_comparison_figure(
            "15-Year Cumulative TCO Comparison (Financials Disabled)",
            height=height,
            message="Enable Financials on at least one scenario to render 15-year TCO curves.",
        )

    _, curr_sym, c_lbl = _resolve_snapshot_currency(scenarios=fin_snaps)
    base_df = ref.cashflow_15y_df
    years_base = base_df["Year"].tolist()
    tco_base = base_df["Cumulative TCO Current situation (€)"].tolist()

    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=years_base,
            y=tco_base,
            mode="lines+markers",
            name="Current Situation (Baseline)",
            line=dict(color=BASELINE_LINE_COLOR, width=2.4, dash="dash"),
            marker=dict(size=5, color=BASELINE_LINE_COLOR),
            hovertemplate=f"Year %{{x}}<br>Current TCO: {curr_sym}%{{y:,.0f}}<extra></extra>",
        )
    )

    for idx_s, snap in enumerate(fin_snaps):
        if snap.cashflow_15y_df is None or snap.cashflow_15y_df.empty:
            continue
        color, marker_sym = _palette_style(idx_s)
        slot_id = snap.slot_id or str(idx_s + 1)
        df_s = snap.cashflow_15y_df
        yrs_s = df_s["Year"].tolist()
        tco_s = df_s["Cumulative TCO Combined system (€)"].tolist()
        lbl = _short_slot_label(slot_id, snap.name, max_len=34)

        fig.add_trace(
            go.Scatter(
                x=yrs_s,
                y=tco_s,
                mode="lines+markers",
                name=lbl,
                line=dict(color=color, width=3.0),
                marker=dict(size=6, symbol=marker_sym, color=color),
                hovertemplate=f"{lbl}<br>Year %{{x}}<br>Cumulative TCO: {curr_sym}%{{y:,.0f}}<extra></extra>",
            )
        )

        fin_cfg = snap.financial_config
        fk = snap.financial_kpis
        if (
            snap.system_config.enable_battery
            and fin_cfg.enable_battery_augmentation
            and fk.battery_augmentation_eur > 0.0
        ):
            aug_yr = int(fin_cfg.battery_augmentation_year)
            if aug_yr in yrs_s:
                pos_idx = yrs_s.index(aug_yr)
                fig.add_trace(
                    go.Scatter(
                        x=[aug_yr],
                        y=[tco_s[pos_idx]],
                        mode="markers",
                        name=f"{slot_id} Repowering (Yr {aug_yr})",
                        marker=dict(
                            size=11,
                            symbol="triangle-up",
                            color="#F59E0B",
                            line=dict(color=color, width=1.5),
                        ),
                        hovertemplate=(
                            f"{slot_id} Battery Repowering (Yr {aug_yr})<br>"
                            f"Cost: +{curr_sym}{fk.battery_augmentation_eur:,.0f}<br>"
                            f"Cumulative TCO: {curr_sym}{tco_s[pos_idx]:,.0f}<extra></extra>"
                        ),
                    )
                )

        pb = fk.payback_years
        if pb is not None and 0.0 < float(pb) <= 15.0 and len(years_base) > 1:
            pb_f = float(pb)
            y_cross = float(np.interp(pb_f, years_base, tco_base))
            fig.add_trace(
                go.Scatter(
                    x=[pb_f],
                    y=[y_cross],
                    mode="markers+text",
                    name=f"Break-Even {slot_id} ({pb_f:.1f} yrs)",
                    text=[f"BE {slot_id}: {pb_f:.1f}y"],
                    textposition="top left" if idx_s % 2 == 0 else "bottom right",
                    textfont=dict(color=color, size=11),
                    marker=dict(size=11, symbol="star", color=color, line=dict(color="#FFFFFF", width=1.2)),
                    hovertemplate=f"Break-Even {slot_id}: {pb_f:.1f} yrs<br>TCO at Crossover: {curr_sym}{y_cross:,.0f}<extra></extra>",
                )
            )

    fig.update_xaxes(title_text="Project Year (Year 0 = Upfront Net CAPEX)", dtick=1, gridcolor="rgba(148, 163, 184, 0.12)")
    fig.update_yaxes(title_text=f"Cumulative Total Cost ({c_lbl})", gridcolor="rgba(148, 163, 184, 0.12)", rangemode="tozero")
    _apply_comparison_layout(
        fig,
        f"15-Year Cumulative TCO & Break-Even Comparison ({c_lbl})",
        height,
        margin_t=85,
        margin_l=60,
        legend_y=1.03,
        hovermode="x unified",
    )
    return fig


def create_ab_annual_cost_stack_figure(
    snap_a: Optional[CombinedScenarioSnapshot] = None,
    snap_b: Optional[CombinedScenarioSnapshot] = None,
    height: int = 440,
    scenarios: Optional[Sequence[CombinedScenarioSnapshot]] = None,
) -> go.Figure:
    """
    Creates a stacked Year-1 annual cost breakdown comparing Current Situation vs.
    all financial scenarios across the 4 Tariff Pillars, Overload Penalties,
    Solar/BESS O&M, Generator OPEX, and Solar Export Feed-in Credit.
    """
    fin_snaps = _fin_snapshots(snap_a, snap_b, scenarios=scenarios)
    if not fin_snaps:
        return _empty_comparison_figure(
            "Year-1 Annual Cost Structure Comparison (Financials Disabled)",
            height=height,
            message="Enable Financials on at least one scenario to inspect Year-1 cost stacks.",
        )

    ref = fin_snaps[0]
    _, curr_sym, c_lbl = _resolve_snapshot_currency(scenarios=fin_snaps)
    ref_fk = ref.financial_kpis

    x_labels: List[str] = ["Current Situation"]
    p1_vals: List[float] = [float(ref_fk.baseline_pillar1_supply_eur)]
    p2_dso_vals: List[float] = [max(0.0, float(ref_fk.baseline_pillar2_dso_eur) - float(ref_fk.baseline_penalty_cost_eur))]
    p2_pen_vals: List[float] = [float(ref_fk.baseline_penalty_cost_eur)]
    p34_vals: List[float] = [float(ref_fk.baseline_pillar3_metering_eur) + float(ref_fk.baseline_pillar4_taxes_eur)]
    om_sol_bat_vals: List[float] = [0.0]
    gen_opex_vals: List[float] = [0.0]
    export_credit_vals: List[float] = [0.0]
    net_total_vals: List[float] = [float(ref_fk.baseline_total_opex_eur)]

    for idx_s, snap in enumerate(fin_snaps):
        fk = snap.financial_kpis
        slot_id = snap.slot_id or str(idx_s + 1)
        x_labels.append(_short_slot_label(slot_id, snap.name, max_len=28))
        p1_vals.append(float(fk.combined_pillar1_supply_eur))
        p2_dso_vals.append(max(0.0, float(fk.combined_pillar2_dso_eur) - float(fk.combined_grid_penalty_cost_eur)))
        p2_pen_vals.append(float(fk.combined_grid_penalty_cost_eur))
        p34_vals.append(float(fk.combined_pillar3_metering_eur) + float(fk.combined_pillar4_taxes_eur))
        om_sol_bat_vals.append(float(fk.solar_om_eur) + float(fk.battery_om_eur))
        gen_opex_vals.append(float(fk.generator_total_opex_eur))
        export_credit_vals.append(-float(fk.solar_export_revenue_eur))
        net_total_vals.append(float(fk.total_annual_opex_eur))

    fig = go.Figure()
    bar_specs = [
        ("Pillar 1: Energy Supply", p1_vals, "#3B82F6"),
        ("Pillar 2: Grid Network (DSO)", p2_dso_vals, "#0EA5E9"),
        ("Pillar 2: Overload Penalties", p2_pen_vals, "#EF4444"),
        ("Pillar 3 & 4: Metering & Taxes", p34_vals, "#A855F7"),
        ("Solar & Battery O&M", om_sol_bat_vals, "#F59E0B"),
        ("Generator OPEX (Fuel/Maint/Rent)", gen_opex_vals, "#FB923C"),
        ("Solar Export Credit", export_credit_vals, "#10B981"),
    ]
    for name, vals, color in bar_specs:
        fig.add_trace(
            go.Bar(
                name=name,
                x=x_labels,
                y=vals,
                marker_color=color,
                hovertemplate=f"%{{x}}<br>{name}: {curr_sym}%{{y:,.0f}}/yr<extra></extra>",
            )
        )

    fig.add_trace(
        go.Scatter(
            name="Net Annual Operating Cost",
            x=x_labels,
            y=net_total_vals,
            mode="markers+text",
            text=[f"{curr_sym}{v:,.0f}" for v in net_total_vals],
            textposition="top center",
            textfont=dict(color="#F8FAFC", size=11),
            marker=dict(size=10, symbol="diamond", color="#FFFFFF", line=dict(color="#0F172A", width=1.5)),
            hovertemplate=f"%{{x}}<br>Net Annual Cost: {curr_sym}%{{y:,.0f}}/yr<extra></extra>",
        )
    )

    fig.update_yaxes(
        title_text=f"Annual Cost / Credit ({c_lbl}/yr)",
        gridcolor="rgba(148, 163, 184, 0.12)",
        zeroline=True,
        zerolinecolor="rgba(248, 250, 252, 0.35)",
    )
    _apply_comparison_layout(
        fig,
        f"Year-1 Annual Cost Structure: Current vs. Scenarios ({c_lbl}/yr)",
        height,
        barmode="relative",
        margin_t=90,
        margin_l=60,
        legend_y=1.03,
        hovermode="x unified",
    )
    return fig


def create_ab_capex_vs_opex_shift_figure(
    snap_a: Optional[CombinedScenarioSnapshot] = None,
    snap_b: Optional[CombinedScenarioSnapshot] = None,
    height: int = 440,
    scenarios: Optional[Sequence[CombinedScenarioSnapshot]] = None,
) -> go.Figure:
    """
    2-Panel investment & 15-Year value structure (`1..N` financial scenarios):
      - Left: Stacked 15-Year Cost Composition (Upfront Net CAPEX + Battery Repowering + 15-Yr Cumulative OPEX)
      - Right: Grouped Upfront Investment vs. Avoided Grid Upgrade & 15-Yr Net TCO Advantage
    """
    fin_snaps = _fin_snapshots(snap_a, snap_b, scenarios=scenarios)
    if not fin_snaps:
        return _empty_comparison_figure(
            "CAPEX vs. 15-Year OPEX Shift Comparison (Financials Disabled)",
            height=height,
            message="Enable Financials on at least one scenario to compare CAPEX vs. 15-year OPEX shifts.",
        )

    ref = fin_snaps[0]
    ref_fk = ref.financial_kpis
    _, curr_sym, c_lbl = _resolve_snapshot_currency(scenarios=fin_snaps)

    fig = make_subplots(
        rows=1,
        cols=2,
        column_widths=[0.48, 0.52],
        horizontal_spacing=0.11,
        subplot_titles=(
            f"1. 15-Year Cost Shift: CAPEX vs. OPEX ({c_lbl})",
            f"2. Investment vs. 15-Year Value Created ({c_lbl})",
        ),
    )

    x_shift: List[str] = ["Current Situation"]
    capex_vals: List[float] = [0.0]
    repower_vals: List[float] = [0.0]
    opex15_vals: List[float] = [float(ref_fk.tco_15y_baseline_eur)]
    tco_markers: List[float] = [float(ref_fk.tco_15y_baseline_eur)]

    for idx_s, snap in enumerate(fin_snaps):
        fk = snap.financial_kpis
        slot_id = snap.slot_id or str(idx_s + 1)
        x_shift.append(_short_slot_label(slot_id, snap.name, max_len=20))
        cap_v = float(fk.total_capex_eur)
        rep_v = float(fk.battery_augmentation_eur) if snap.system_config.enable_battery else 0.0
        tco_v = float(fk.tco_15y_combined_eur)
        capex_vals.append(cap_v)
        repower_vals.append(rep_v)
        opex15_vals.append(tco_v - cap_v - rep_v)
        tco_markers.append(tco_v)

    for name, vals, color in [
        ("Upfront Net CAPEX", capex_vals, "#38BDF8"),
        ("Battery Repowering (Yr 8-12)", repower_vals, "#F59E0B"),
        ("15-Yr Cumulative Net OPEX", opex15_vals, "#6366F1"),
    ]:
        fig.add_trace(
            go.Bar(
                name=name,
                x=x_shift,
                y=vals,
                marker_color=color,
                offsetgroup="tco_shift",
                legendgroup="tco_shift",
                hovertemplate=f"%{{x}}<br>{name}: {curr_sym}%{{y:,.0f}}<extra></extra>",
            ),
            row=1,
            col=1,
        )

    fig.add_trace(
        go.Scatter(
            name="15-Year Total TCO",
            x=x_shift,
            y=tco_markers,
            mode="markers+text",
            text=[f"{curr_sym}{v / 1000.0:,.0f}k" for v in tco_markers],
            textposition="top center",
            textfont=dict(color="#F8FAFC", size=10),
            marker=dict(size=9, symbol="diamond", color="#FFFFFF", line=dict(color="#0F172A", width=1.4)),
            legendgroup="tco_shift",
            hovertemplate=f"%{{x}}<br>15Y TCO: {curr_sym}%{{y:,.0f}}<extra></extra>",
        ),
        row=1,
        col=1,
    )

    val_metrics = [
        "Upfront Net CAPEX",
        "Avoided Grid Upgrade",
        "15Y Gross OPEX Saved",
        "15Y Net TCO Savings",
    ]
    for idx_s, snap in enumerate(fin_snaps):
        color, _ = _palette_style(idx_s)
        slot_id = snap.slot_id or str(idx_s + 1)
        lbl = _short_slot_label(slot_id, snap.name, max_len=24)
        fk = snap.financial_kpis
        rep_v = float(fk.battery_augmentation_eur) if snap.system_config.enable_battery else 0.0
        opex_15_s = float(fk.tco_15y_combined_eur) - float(fk.total_capex_eur) - rep_v
        y_val = [
            float(fk.total_capex_eur),
            float(fk.avoided_grid_upgrade_capex_eur),
            float(fk.tco_15y_baseline_eur) - opex_15_s,
            float(fk.tco_15y_baseline_eur) - float(fk.tco_15y_combined_eur),
        ]
        fig.add_trace(
            go.Bar(
                name=lbl,
                x=val_metrics,
                y=y_val,
                marker_color=color,
                offsetgroup=f"val_{idx_s}",
                legendgroup="val",
                hovertemplate=f"{lbl}<br>%{{x}}: {curr_sym}%{{y:,.0f}}<extra></extra>",
            ),
            row=1,
            col=2,
        )

    fig.update_yaxes(title_text=f"15-Year Cumulative Spend ({c_lbl})", rangemode="tozero", gridcolor="rgba(148, 163, 184, 0.12)", row=1, col=1)
    fig.update_yaxes(
        title_text=f"Capital / 15-Year Value ({c_lbl})",
        gridcolor="rgba(148, 163, 184, 0.12)",
        zeroline=True,
        zerolinecolor="rgba(248, 250, 252, 0.35)",
        row=1,
        col=2,
    )
    _apply_comparison_layout(
        fig,
        f"Capital Expenditure vs. 15-Year OPEX Shift & Value Created ({c_lbl})",
        height,
        barmode="relative",
        margin_l=60,
    )
    return fig
