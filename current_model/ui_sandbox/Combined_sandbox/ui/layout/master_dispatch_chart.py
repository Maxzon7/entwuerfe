"""
Level 3 synchronized 15-minute master dispatch chart and Excel export fragments
(`ui_sandbox/Combined_sandbox/ui/layout/master_dispatch_chart.py`).
"""

from typing import Optional
import numpy as np
import streamlit as st

from ...charts.cache_core import get_or_build_figure
from ...charts.dispatch_main import create_combined_dispatch_soc_figure
from ...charts.overlay_geometry import DEFAULT_POWERFLOW_COLORS
from ...domain.formatting import fmt_num
from ...export.excel_exporter import build_combined_verification_excel_bytes


@st.fragment
def _render_excel_export_fragment(sim_res) -> None:
    """Renders the on-demand Excel export button without blocking normal simulation reruns."""
    saved_scenarios = st.session_state.get("comb_saved_scenarios")
    scen_sig = (
        tuple(
            (k, getattr(v, "name", ""), getattr(v, "created_at", ""), getattr(v, "physical_fingerprint", ()))
            for k, v in sorted(saved_scenarios.items())
            if v is not None
        )
        if isinstance(saved_scenarios, dict)
        else ()
    )
    if st.session_state.get("comb_cached_excel_scen_sig") != scen_sig:
        st.session_state.pop("comb_cached_excel_bytes", None)
        st.session_state["comb_cached_excel_scen_sig"] = scen_sig

    if "comb_cached_excel_bytes" not in st.session_state:
        if st.button(
            "Prepare Excel (.xlsx)",
            icon=":material/table_view:",
            use_container_width=True,
            key="comb_btn_prep_excel",
        ):
            try:
                st.session_state["comb_cached_excel_bytes"] = build_combined_verification_excel_bytes(
                    sim_res,
                    saved_scenarios=saved_scenarios if isinstance(saved_scenarios, dict) and saved_scenarios else None,
                )
            except (ImportError, OSError, RuntimeError) as exc:
                st.error(f"Excel export unavailable: {exc}")

    if "comb_cached_excel_bytes" in st.session_state:
        st.download_button(
            label="Download Excel (.xlsx)",
            data=st.session_state["comb_cached_excel_bytes"],
            file_name="Combined_System_Verification.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            icon=":material/download:",
            use_container_width=True,
            type="primary",
            key="comb_btn_dl_excel",
        )


@st.fragment
def _render_master_dispatch_chart_fragment(sim_res) -> None:
    """Renders the 15-minute dispatch chart matching the BESS Sandbox standard."""
    kpis = getattr(sim_res, "kpis", None)
    if kpis is not None:
        unmet_kwh = float(getattr(kpis, "remaining_overload_kwh", 0.0))
        unmet_hours = float(getattr(kpis, "remaining_overload_hours", 0.0))
    elif hasattr(sim_res, "unmet_overload_kw") and sim_res.unmet_overload_kw is not None:
        unmet_kwh = float(np.sum(sim_res.unmet_overload_kw) * 0.25)
        unmet_hours = float(np.sum(sim_res.unmet_overload_kw > 0.05) * 0.25)
    else:
        unmet_kwh = 0.0
        unmet_hours = 0.0

    has_unmet = (unmet_kwh > 0.05 or unmet_hours > 0.05)
    cfg = getattr(sim_res, "system_config", None)
    has_active_system = (
        cfg is not None
        and (cfg.enable_solar or cfg.enable_battery or cfg.enable_generator)
    )

    live_min_soc: Optional[float] = None
    if cfg is not None and cfg.enable_battery and getattr(sim_res, "bess_soc_pct", None) is not None:
        gaps = getattr(sim_res, "is_gap", None)
        soc_arr = np.asarray(sim_res.bess_soc_pct, dtype=float)
        valid_soc = (
            soc_arr[~np.asarray(gaps, dtype=bool)]
            if gaps is not None and len(gaps) == len(soc_arr)
            else soc_arr
        )
        if valid_soc.size > 0:
            live_min_soc = float(np.min(valid_soc))

    if has_active_system and not has_unmet:
        gen_hrs = float(getattr(kpis, "generator_runtime_hours", 0.0)) if kpis is not None else 0.0
        gen_fuel = float(getattr(kpis, "generator_fuel_total", 0.0)) if kpis is not None else 0.0
        gen_unit = str(getattr(kpis, "generator_fuel_unit", "L")) if kpis is not None else "L"
        if (
            cfg is not None
            and cfg.enable_battery
            and cfg.enable_generator
            and gen_hrs > 0.0
            and live_min_soc is not None
            and live_min_soc <= float(cfg.min_soc_pct) + 1.0
        ):
            success_body = (
                "Your combined system covers all demand peaks above the Grid Limit. "
                f"Battery reached SoC Min ({cfg.min_soc_pct:.0f}%) during multi-peak clusters and the "
                f"Generator stepped in as backup for **{gen_hrs:,.1f} hrs/yr** ({gen_fuel:,.0f} {gen_unit})."
            )
        else:
            success_body = "Your system covers all demand peaks above the Grid Limit."
        st.success(
            "**:material/check_circle: Grid Limit Met (Zero Overload)**\n\n"
            f"{success_body}"
        )
        if (
            cfg is not None
            and cfg.enable_battery
            and live_min_soc is not None
            and live_min_soc > max(50.0, float(cfg.min_soc_pct) + 35.0)
        ):
            cycles_yr = float(getattr(kpis, "battery_equivalent_cycles", 0.0)) if kpis is not None else 0.0
            st.info(
                f"**:material/compress: Battery Utilization Notice (Min SoC {live_min_soc:.1f}% | {cycles_yr:.1f} cyc/yr)**\n\n"
                "Your battery stays above 50% SoC all year. Visit **5. System Overview** to test a compact "
                "Battery + Generator mix for higher storage utilization."
            )
    elif has_active_system and has_unmet:
        reason_hint = "Some peaks still exceed the Grid Limit. Increase battery or generator size if needed."
        dual_bess_cached = st.session_state.get("comb_cached_dual_bess")
        if cfg is not None and cfg.enable_battery:
            req_kw_hint = (
                float(dual_bess_cached.coupled_100_kw)
                if dual_bess_cached is not None
                else float(getattr(kpis, "baseline_overload_kw", 0.0)) if kpis is not None else 0.0
            )
            if (
                req_kw_hint > float(cfg.battery_power_kw) + 0.5
                and live_min_soc is not None
                and live_min_soc > float(cfg.min_soc_pct) + 10.0
            ):
                reason_hint = (
                    f"**Inverter Power Bottleneck (`kW`):** Battery inverter is limited to "
                    f"**{cfg.battery_power_kw:,.1f} kW** while up to **{req_kw_hint:,.1f} kW** is needed "
                    f"(Min SoC remained {live_min_soc:.1f}%). Increase Inverter Power (`kW`) in **3. Battery**."
                )
            elif live_min_soc is not None and live_min_soc <= float(cfg.min_soc_pct) + 2.0:
                reason_hint = (
                    f"**Storage Capacity Depleted (`kWh`):** Battery emptied to SoC Min ({cfg.min_soc_pct:.0f}%) "
                    "during multi-hour / multi-day clusters. Increase Battery `kWh` or add a Generator in **5. System Overview**."
                )
        st.warning(
            f"**:material/warning: Remaining Overload ({unmet_kwh:,.0f} kWh across {unmet_hours:,.1f} hrs)**\n\n"
            f"{reason_hint}"
        )

    with st.container(border=True):
        hdr1, hdr2 = st.columns([3.5, 1.3])
        with hdr1:
            st.markdown("#### :material/monitoring: Power Flow & Battery Level")
            st.caption("Zoom, select a timeframe, or click dimmed legend entries (e.g. Grid Excess (kW)) to toggle optional layers.")
        with hdr2:
            st.write("")
            _render_excel_export_fragment(sim_res)

        color_overrides = dict(st.session_state.get("comb_powerflow_colors") or DEFAULT_POWERFLOW_COLORS)
        merge_pauses = bool(st.session_state.get("comb_po_merge_pauses", False))
        cur_fp = st.session_state.get("comb_dispatch_fp")
        focus_ev = st.session_state.get("comb_master_focus_event")
        if isinstance(focus_ev, dict) and focus_ev.get("fp") != cur_fp:
            st.session_state.pop("comb_master_focus_event", None)
            focus_ev = None

        if isinstance(focus_ev, dict):
            fc1, fc2 = st.columns([3.5, 1.1])
            with fc1:
                st.info(
                    f":material/zoom_in: **Focused on Event `{focus_ev.get('phase_id', '')}` ({focus_ev.get('type', '')}):** "
                    f"{focus_ev.get('start', '')} to {focus_ev.get('end', '')} | "
                    f"**{fmt_num(float(focus_ev.get('energy_kwh', 0.0)), 1)} kWh** ({fmt_num(float(focus_ev.get('duration_h', 0.0)), 2)} h)"
                )
            with fc2:
                st.write("")
                if st.button("Reset Chart Zoom", icon=":material/zoom_out_map:", use_container_width=True, key="comb_master_reset_zoom_btn"):
                    st.session_state.pop("comb_master_focus_event", None)
                    st.rerun(scope="fragment")

        focus_sig = (
            (
                str(focus_ev.get("phase_id", "")),
                str(focus_ev.get("start", "")),
                str(focus_ev.get("end", "")),
                tuple(focus_ev.get("initial_range") or ()),
            )
            if isinstance(focus_ev, dict)
            else None
        )
        fig_cache = st.session_state.setdefault("comb_figure_cache", {})
        fig_master = get_or_build_figure(
            fig_cache,
            "master_dispatch_soc",
            (cur_fp, tuple(sorted(color_overrides.items())), bool(merge_pauses), focus_sig),
            lambda: create_combined_dispatch_soc_figure(
                sim_res=sim_res,
                initial_range=focus_ev.get("initial_range") if isinstance(focus_ev, dict) else None,
                color_overrides=color_overrides,
                merge_phase_gap_steps=2 if merge_pauses else 0,
                merge_excess_gap_steps=2 if merge_pauses else 0,
                focus_event=focus_ev if isinstance(focus_ev, dict) else None,
            ),
        )
        st.plotly_chart(
            fig_master,
            use_container_width=True,
            config={
                "scrollZoom": False,
                "displayModeBar": "hover",
                "responsive": True,
            },
            key="comb_master_dispatch_chart",
        )

        with st.expander("Customize Chart Colors", expanded=False, icon=":material/palette:"):
            st.caption("Adjust the line and fill colors of each component in the Power Flow chart.")
            cc1, cc2, cc3, cc4 = st.columns(4)
            updated_colors = dict(color_overrides)
            with cc1:
                st.markdown("**Load & Grid**")
                updated_colors["facility_load"] = st.color_picker("Consumption", color_overrides["facility_load"], key="comb_clr_facility_load")
                updated_colors["grid_import"] = st.color_picker("Grid Import", color_overrides["grid_import"], key="comb_clr_grid_import")
                updated_colors["grid_limit"] = st.color_picker("Grid Limit", color_overrides["grid_limit"], key="comb_clr_grid_limit")
                updated_colors["grid_excess"] = st.color_picker("Grid Excess", color_overrides["grid_excess"], key="comb_clr_grid_excess")
            with cc2:
                st.markdown("**Solar**")
                updated_colors["solar_direct"] = st.color_picker("Solar Direct", color_overrides["solar_direct"], key="comb_clr_solar_direct")
                updated_colors["solar_production"] = st.color_picker("Solar Production", color_overrides["solar_production"], key="comb_clr_solar_production")
                updated_colors["solar_potential"] = st.color_picker("Solar Potential", color_overrides["solar_potential"], key="comb_clr_solar_potential")
                updated_colors["inverter_limit"] = st.color_picker("Inverter Limit", color_overrides["inverter_limit"], key="comb_clr_inverter_limit")
            with cc3:
                st.markdown("**Battery**")
                updated_colors["bess_discharge"] = st.color_picker("BESS Discharge", color_overrides["bess_discharge"], key="comb_clr_bess_discharge")
                updated_colors["bess_charge"] = st.color_picker("BESS Charge", color_overrides["bess_charge"], key="comb_clr_bess_charge")
                updated_colors["bess_soc"] = st.color_picker("Battery SoC (%)", color_overrides["bess_soc"], key="comb_clr_bess_soc")
            with cc4:
                st.markdown("**Generator & Reset**")
                updated_colors["generator_output"] = st.color_picker("Generator Output", color_overrides["generator_output"], key="comb_clr_generator_output")
                st.write("")
                if st.button("Reset Default Colors", icon=":material/restart_alt:", use_container_width=True, key="comb_clr_reset_btn"):
                    st.session_state["comb_powerflow_colors"] = dict(DEFAULT_POWERFLOW_COLORS)
                    for ck, cv in DEFAULT_POWERFLOW_COLORS.items():
                        st.session_state[f"comb_clr_{ck}"] = cv
                    st.rerun(scope="fragment")
            prev_colors = st.session_state.setdefault("comb_powerflow_colors", dict(color_overrides))
            if updated_colors != prev_colors:
                st.session_state["comb_powerflow_colors"] = updated_colors
                st.rerun(scope="fragment")
