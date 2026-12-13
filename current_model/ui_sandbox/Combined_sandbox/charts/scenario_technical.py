"""
Technical Scenario Comparison Plotly figures (`1..N` scenarios):
  - Supply Mix & Asset Utilization Comparison
  - Monthly Grid Peak Shaving & Residual Grid Import
  - Annual Energy Flow & Solar Allocation Balance
(`ui_sandbox/Combined_sandbox/charts/scenario_technical.py`)
"""

from typing import List, Optional, Sequence
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from ..domain.models import CombinedScenarioSnapshot
from ..scenarios.snapshots import normalize_scenario_list
from .scenario_common import (
    BASELINE_LINE_COLOR,
    _apply_comparison_layout,
    _empty_comparison_figure,
    _palette_style,
    _short_slot_label,
)


def create_ab_supply_and_utilization_figure(
    snap_a: Optional[CombinedScenarioSnapshot] = None,
    snap_b: Optional[CombinedScenarioSnapshot] = None,
    height: int = 420,
    scenarios: Optional[Sequence[CombinedScenarioSnapshot]] = None,
) -> go.Figure:
    """
    2-Panel technical comparison figure (`1..N` scenarios):
      - Left: 100% stacked bar chart of Annual Electricity Supply Mix (%)
      - Right: Grouped bar chart of Grid Peak vs. Limit (%) and Component Utilization (%)
    """
    items = normalize_scenario_list(snap_a, snap_b, scenarios=scenarios)
    if not items:
        return _empty_comparison_figure("Electricity Supply Mix & Asset Utilization Comparison", height=height)
    ref = items[0]

    fig = make_subplots(
        rows=1,
        cols=2,
        column_widths=[0.46, 0.54],
        horizontal_spacing=0.11,
        subplot_titles=(
            "1. Annual Electricity Supply Split (%)",
            "2. Grid Peak vs. Limit & Asset Utilization (%)",
        ),
    )

    x_mix: List[str] = ["Current Situation"]
    g_pcts: List[float] = [100.0]
    s_pcts: List[float] = [0.0]
    b_pcts: List[float] = [0.0]
    gen_pcts: List[float] = [0.0]

    for idx_s, snap in enumerate(items):
        u = snap.utilization_diagnostics
        slot_id = snap.slot_id or str(idx_s + 1)
        x_mix.append(_short_slot_label(slot_id, snap.name, max_len=20))
        g_pcts.append(round(float(u.grid_direct_pct), 1))
        s_pcts.append(round(float(u.solar_direct_pct), 1))
        b_pcts.append(round(float(u.battery_discharge_pct), 1))
        gen_pcts.append(round(float(u.generator_direct_pct), 1))

    for name, vals, color in [
        ("Grid Import (%)", g_pcts, "#60A5FA"),
        ("Solar Direct (%)", s_pcts, "#FACC15"),
        ("Battery Discharge (%)", b_pcts, "#22C55E"),
        ("Generator (%)", gen_pcts, "#F97316"),
    ]:
        fig.add_trace(
            go.Bar(
                name=name,
                x=x_mix,
                y=vals,
                marker_color=color,
                offsetgroup="mix",
                legendgroup="mix",
                hovertemplate=f"%{{x}}<br>{name}: %{{y:.1f}}%<extra></extra>",
            ),
            row=1,
            col=1,
        )

    util_metrics = [
        "Grid Peak (% of Limit)",
        "Solar Yield Used (%)",
        "BESS Capacity Used (%)",
        "Generator Power Used (%)",
    ]
    ref_grid_lim = max(1.0, float(ref.system_config.grid_limit_kw))
    cur_peak_pct = round((float(ref.kpis.original_peak_kw) / ref_grid_lim) * 100.0, 1)
    fig.add_trace(
        go.Bar(
            name="Current Situation",
            x=util_metrics,
            y=[cur_peak_pct, 0.0, 0.0, 0.0],
            marker_color=BASELINE_LINE_COLOR,
            offsetgroup="util_cur",
            legendgroup="util",
            hovertemplate="Current Situation<br>%{x}: %{y:.1f}%<extra></extra>",
        ),
        row=1,
        col=2,
    )

    for idx_s, snap in enumerate(items):
        color, _ = _palette_style(idx_s)
        slot_id = snap.slot_id or str(idx_s + 1)
        u = snap.utilization_diagnostics
        lbl = _short_slot_label(slot_id, snap.name, max_len=24)
        y_util = [
            round(float(u.grid_utilization_pct), 1),
            round(float(u.solar_utilization_pct) if u.solar_enabled else 0.0, 1),
            round(float(u.bess_capacity_utilization_pct) if u.bess_enabled else 0.0, 1),
            round(float(u.gen_power_utilization_pct) if u.gen_enabled else 0.0, 1),
        ]
        fig.add_trace(
            go.Bar(
                name=lbl,
                x=util_metrics,
                y=y_util,
                marker_color=color,
                offsetgroup=f"util_{idx_s}",
                legendgroup="util",
                hovertemplate=f"{lbl}<br>%{{x}}: %{{y:.1f}}%<extra></extra>",
            ),
            row=1,
            col=2,
        )

    fig.add_hline(
        y=100.0,
        row=1,
        col=2,
        line_dash="dash",
        line_color="#EF4444",
        line_width=1.4,
        annotation_text="100% Grid Limit / Capacity",
        annotation_position="top right",
        annotation_font_color="#FCA5A5",
    )

    fig.update_yaxes(title_text="Share of Annual Consumption (%)", range=[0, 105], gridcolor="rgba(148, 163, 184, 0.12)", row=1, col=1)
    fig.update_yaxes(title_text="Utilization / Peak Ratio (%)", rangemode="tozero", gridcolor="rgba(148, 163, 184, 0.12)", row=1, col=2)
    _apply_comparison_layout(
        fig,
        "Electricity Supply Mix & Component Utilization Comparison",
        height,
        barmode="relative",
        margin_l=55,
    )
    return fig


def create_ab_monthly_peak_and_grid_import_figure(
    snap_a: Optional[CombinedScenarioSnapshot] = None,
    snap_b: Optional[CombinedScenarioSnapshot] = None,
    height: int = 460,
    scenarios: Optional[Sequence[CombinedScenarioSnapshot]] = None,
) -> go.Figure:
    """
    2-Row seasonal comparison (`1..N` scenarios):
      - Top: Monthly Grid Peak Demand (kW) vs. Grid Connection Limit
      - Bottom: Monthly Residual Grid Energy Imported (MWh/mo)
    """
    items = normalize_scenario_list(snap_a, snap_b, scenarios=scenarios)
    ref = next(
        (s for s in items if s.monthly_balance_df is not None and not s.monthly_balance_df.empty),
        None,
    )
    if ref is None:
        return _empty_comparison_figure("Monthly Grid Peak Shaving & Residual Grid Import", height=height)

    base_df = ref.monthly_balance_df
    months = base_df["Month"].tolist()
    base_peaks = base_df["Current situation Peak (kW)"].tolist()
    base_import_mwh = [float(v) / 1000.0 for v in base_df["Consumption (kWh)"].tolist()]
    grid_limit_kw = float(ref.system_config.grid_limit_kw)

    fig = make_subplots(
        rows=2,
        cols=1,
        shared_xaxes=True,
        vertical_spacing=0.12,
        row_heights=[0.52, 0.48],
        subplot_titles=(
            "1. Monthly Peak Grid Demand vs. Connection Limit (kW)",
            "2. Monthly Residual Grid Energy Imported (MWh/month)",
        ),
    )

    fig.add_trace(
        go.Scatter(
            x=months,
            y=base_peaks,
            mode="lines+markers",
            name="Current Situation Peak",
            line=dict(color=BASELINE_LINE_COLOR, width=2.2, dash="dash"),
            marker=dict(size=5, color=BASELINE_LINE_COLOR),
            legendgroup="cur",
            hovertemplate="%{x}<br>Current Peak: %{y:,.1f} kW<extra></extra>",
        ),
        row=1,
        col=1,
    )
    fig.add_trace(
        go.Bar(
            x=months,
            y=base_import_mwh,
            name="Current Grid Import (MWh)",
            marker_color="rgba(248, 113, 113, 0.45)",
            legendgroup="cur",
            hovertemplate="%{x}<br>Current Import: %{y:,.1f} MWh<extra></extra>",
        ),
        row=2,
        col=1,
    )

    for idx_s, snap in enumerate(items):
        if snap.monthly_balance_df is None or snap.monthly_balance_df.empty:
            continue
        color, marker_sym = _palette_style(idx_s)
        slot_id = snap.slot_id or str(idx_s + 1)
        lbl = _short_slot_label(slot_id, snap.name, max_len=24)
        df_s = snap.monthly_balance_df
        m_s = df_s["Month"].tolist()
        peaks_s = df_s["Combined Grid Peak (kW)"].tolist()
        imp_mwh_s = [float(v) / 1000.0 for v in df_s["Combined Grid Import (kWh)"].tolist()]

        fig.add_trace(
            go.Scatter(
                x=m_s,
                y=peaks_s,
                mode="lines+markers",
                name=f"{lbl} Peak",
                line=dict(color=color, width=2.6),
                marker=dict(size=6, symbol=marker_sym, color=color),
                legendgroup=f"sc_{idx_s}",
                hovertemplate=f"{lbl} %{{x}}<br>Peak: %{{y:,.1f}} kW<extra></extra>",
            ),
            row=1,
            col=1,
        )
        fig.add_trace(
            go.Bar(
                x=m_s,
                y=imp_mwh_s,
                name=f"{lbl} Import",
                marker_color=color,
                legendgroup=f"sc_{idx_s}",
                hovertemplate=f"{lbl} %{{x}}<br>Grid Import: %{{y:,.1f}} MWh<extra></extra>",
            ),
            row=2,
            col=1,
        )

    fig.add_hline(
        y=grid_limit_kw,
        row=1,
        col=1,
        line_dash="dot",
        line_color="#FACC15",
        line_width=1.6,
        annotation_text=f"Grid Limit ({grid_limit_kw:,.0f} kW)",
        annotation_position="top right",
        annotation_font_color="#FDE047",
    )

    fig.update_yaxes(title_text="Monthly Peak (kW)", rangemode="tozero", gridcolor="rgba(148, 163, 184, 0.12)", row=1, col=1)
    fig.update_yaxes(title_text="Grid Import (MWh)", rangemode="tozero", gridcolor="rgba(148, 163, 184, 0.12)", row=2, col=1)
    fig.update_xaxes(gridcolor="rgba(148, 163, 184, 0.08)", row=2, col=1)
    _apply_comparison_layout(
        fig,
        "Monthly Grid Peak Shaving & Residual Grid Import Comparison",
        height,
        barmode="group",
        legend_y=1.05,
        hovermode="x unified",
    )
    return fig


def create_ab_energy_flow_balance_figure(
    snap_a: Optional[CombinedScenarioSnapshot] = None,
    snap_b: Optional[CombinedScenarioSnapshot] = None,
    height: int = 430,
    scenarios: Optional[Sequence[CombinedScenarioSnapshot]] = None,
) -> go.Figure:
    """
    2-Panel absolute annual energy comparison (`1..N` scenarios, MWh/yr):
      - Left: Stacked Demand Coverage (`Grid Direct + Solar Direct + Battery Discharge + Generator`)
      - Right: Grouped Energy Volume Comparison (`Total Grid Import vs. Solar On-Site vs. Export vs. BESS Discharged`)
    """
    items = normalize_scenario_list(snap_a, snap_b, scenarios=scenarios)
    if not items:
        return _empty_comparison_figure("Annual Energy Flow & Solar Utilization Balance", height=height)
    ref = items[0]
    cons_mwh = float(ref.kpis.annual_consumption_kwh) / 1000.0

    fig = make_subplots(
        rows=1,
        cols=2,
        column_widths=[0.46, 0.54],
        horizontal_spacing=0.11,
        subplot_titles=(
            "1. Annual Load Coverage Breakdown (MWh/yr)",
            "2. Grid Import vs. Solar Allocation & BESS Flow (MWh/yr)",
        ),
    )

    x_cov: List[str] = ["Current Situation"]
    g_cov: List[float] = [round(cons_mwh, 1)]
    s_cov: List[float] = [0.0]
    b_cov: List[float] = [0.0]
    gen_cov: List[float] = [0.0]

    for idx_s, snap in enumerate(items):
        slot_id = snap.slot_id or str(idx_s + 1)
        x_cov.append(_short_slot_label(slot_id, snap.name, max_len=20))
        u = snap.utilization_diagnostics
        c_s_mwh = float(snap.kpis.annual_consumption_kwh) / 1000.0
        g_cov.append(round((float(u.grid_direct_pct) / 100.0) * c_s_mwh, 1))
        s_cov.append(round((float(u.solar_direct_pct) / 100.0) * c_s_mwh, 1))
        b_cov.append(round((float(u.battery_discharge_pct) / 100.0) * c_s_mwh, 1))
        gen_cov.append(round((float(u.generator_direct_pct) / 100.0) * c_s_mwh, 1))

    for name, vals, color in [
        ("Grid Direct to Load (MWh)", g_cov, "#60A5FA"),
        ("Solar Direct to Load (MWh)", s_cov, "#FACC15"),
        ("Battery Discharge to Load (MWh)", b_cov, "#22C55E"),
        ("Generator to Load (MWh)", gen_cov, "#F97316"),
    ]:
        fig.add_trace(
            go.Bar(
                name=name,
                x=x_cov,
                y=vals,
                marker_color=color,
                offsetgroup="cov",
                legendgroup="cov",
                hovertemplate=f"%{{x}}<br>{name}: %{{y:,.1f}} MWh/yr<extra></extra>",
            ),
            row=1,
            col=1,
        )

    flow_metrics = [
        "Total Grid Import",
        "Solar On-Site (Dir + BESS)",
        "Solar Export Surplus",
        "Total BESS Discharge",
    ]
    fig.add_trace(
        go.Bar(
            name="Current Situation",
            x=flow_metrics,
            y=[round(cons_mwh, 1), 0.0, 0.0, 0.0],
            marker_color=BASELINE_LINE_COLOR,
            offsetgroup="flow_cur",
            legendgroup="flow",
            hovertemplate="Current Situation<br>%{x}: %{y:,.1f} MWh/yr<extra></extra>",
        ),
        row=1,
        col=2,
    )

    for idx_s, snap in enumerate(items):
        color, _ = _palette_style(idx_s)
        slot_id = snap.slot_id or str(idx_s + 1)
        lbl = _short_slot_label(slot_id, snap.name, max_len=24)
        k = snap.kpis
        y_flow = [
            round(float(k.grid_import_total_kwh) / 1000.0, 1),
            round((float(k.solar_direct_kwh) + float(k.solar_via_battery_kwh)) / 1000.0, 1),
            round(float(k.solar_export_kwh) / 1000.0, 1),
            round(float(k.battery_total_discharged_kwh) / 1000.0, 1),
        ]
        fig.add_trace(
            go.Bar(
                name=lbl,
                x=flow_metrics,
                y=y_flow,
                marker_color=color,
                offsetgroup=f"flow_{idx_s}",
                legendgroup="flow",
                hovertemplate=f"{lbl}<br>%{{x}}: %{{y:,.1f}} MWh/yr<extra></extra>",
            ),
            row=1,
            col=2,
        )

    fig.update_yaxes(title_text="Annual Energy (MWh/yr)", rangemode="tozero", gridcolor="rgba(148, 163, 184, 0.12)", row=1, col=1)
    fig.update_yaxes(title_text="Energy Volume (MWh/yr)", rangemode="tozero", gridcolor="rgba(148, 163, 184, 0.12)", row=1, col=2)
    _apply_comparison_layout(
        fig,
        "Annual Energy Flow & Solar Allocation Balance (MWh/yr)",
        height,
        barmode="relative",
        margin_l=55,
    )
    return fig
