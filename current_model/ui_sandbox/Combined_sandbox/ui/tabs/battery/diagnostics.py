"""
Battery System Limit Check & Simultaneous Bottleneck Audit (Block 3 of Subtab 3).
"""

from typing import List, Optional
import numpy as np
import streamlit as st

from ....domain.models import CombinedSystemConfig, DualBatterySizingResult, InteractionRulesConfig
from ....simulation.battery import (
    evaluate_bess_recharge_power_check,
    refresh_bottleneck_table_configured_status,
)
from .recommended_size import _sync_bess_include_gen_from_b3


def render_battery_bottleneck_audit(
    cur_sys: CombinedSystemConfig,
    cur_rules: InteractionRulesConfig,
    dual_bess: DualBatterySizingResult,
    is_active: bool,
    include_gen: bool,
    act_load: np.ndarray,
    act_gap: Optional[np.ndarray],
) -> None:
    """Renders Block 3: Simultaneous Bottleneck Audit, physical limit cards, and comparison table."""
    with st.container(border=True):
        cfg_kw = float(cur_sys.battery_power_kw) if is_active else 0.0
        cfg_kwh = float(cur_sys.battery_capacity_kwh) if is_active else 0.0
        req_kw = dual_bess.coupled_100_kw
        req_kwh = dual_bess.coupled_100_kwh

        pass_power = cfg_kw >= (req_kw - 0.1)
        pass_capacity = cfg_kwh >= (req_kwh - 0.5)
        pass_recharge = dual_bess.controlling_driver_coupled != "Available Recharge Headroom"

        # Live utilization insights when prior simulation matches current physical sizing
        sim_cached = st.session_state.get("comb_sandbox_result")
        live_min_soc_pct: Optional[float] = None
        live_cycles: Optional[float] = None
        if (
            sim_cached is not None
            and is_active
            and getattr(sim_cached, "bess_soc_pct", None) is not None
            and abs(float(sim_cached.system_config.battery_capacity_kwh) - cfg_kwh) < 1.0
            and abs(float(sim_cached.system_config.battery_power_kw) - cfg_kw) < 0.5
        ):
            gaps = getattr(sim_cached, "is_gap", None)
            soc_arr = np.asarray(sim_cached.bess_soc_pct, dtype=float)
            valid_soc = soc_arr[~np.asarray(gaps, dtype=bool)] if gaps is not None and len(gaps) == len(soc_arr) else soc_arr
            if valid_soc.size > 0:
                live_min_soc_pct = float(np.min(valid_soc))
            live_cycles = float(sim_cached.kpis.battery_equivalent_cycles)

        if is_active and req_kw > 0.05:
            if (
                cur_sys.enable_solar
                and sim_cached is not None
                and len(getattr(sim_cached, "load_kw", [])) == len(act_load)
            ):
                p_for_rech = np.maximum(0.0, act_load - np.asarray(sim_cached.solar_direct_kw, dtype=float))
                extra_rech = np.asarray(sim_cached.solar_surplus_kw, dtype=float)
            else:
                p_for_rech = act_load
                extra_rech = None
            allow_grid_rech_b3 = (
                cur_rules.rule3_charging_sources in ("solar_and_grid", "all_sources")
                or not cur_sys.enable_solar
            )
            pass_rech_inv, req_rech_p = evaluate_bess_recharge_power_check(
                net_load_kw=p_for_rech,
                grid_limit_kw=float(cur_sys.grid_limit_kw) if cur_sys.enable_grid else 0.0,
                configured_kwh=cfg_kwh,
                configured_charge_kw=cfg_kw,
                required_ideal_gross_kwh=req_kwh,
                min_soc_pct=float(cur_sys.min_soc_pct),
                max_soc_pct=float(cur_sys.max_soc_pct),
                round_trip_efficiency_pct=float(cur_sys.round_trip_efficiency_pct),
                extra_recharge_kw=extra_rech,
                allow_grid_recharge=allow_grid_rech_b3,
                is_gap=act_gap,
            )
        else:
            pass_rech_inv = True
            req_rech_p = 0.0

        pass_all = pass_power and pass_capacity and pass_rech_inv and pass_recharge and is_active

        hdr_c1, hdr_c2 = st.columns([2.4, 1.4])
        with hdr_c1:
            st.markdown("##### :material/fact_check: 3. System Limit Check")
            st.caption("Checks whether inverter discharge power, storage capacity, and recharge power cover every peak.")
        with hdr_c2:
            st.write("")
            if "comb_bess_include_gen_toggle_b3" not in st.session_state:
                st.session_state["comb_bess_include_gen_toggle_b3"] = include_gen
            st.toggle(
                "Include Generator Backup in Limit Check",
                key="comb_bess_include_gen_toggle_b3",
                on_change=_sync_bess_include_gen_from_b3,
                help=(
                    "Default OFF: Checks whether the Battery (+ Solar) covers all peaks without Generator backup. "
                    "Turn ON to include the active Generator when checking residual battery limits."
                ),
            )

        if pass_all:
            limit_ok_msg = (
                "Your Battery + active Generator cover every peak above the Grid Limit."
                if (include_gen and cur_sys.enable_generator and cur_sys.generator_rated_kw > 0)
                else "Your battery covers every peak above the Grid Limit."
            )
            st.success(
                f":material/check_circle: **Grid Limit Met (Zero Overload)**  \n{limit_ok_msg}"
            )
            if live_min_soc_pct is not None and live_min_soc_pct > max(50.0, float(cur_sys.min_soc_pct) + 35.0):
                st.info(
                    f":material/compress: **Battery Oversized (Min SoC {live_min_soc_pct:.1f}% | "
                    f"{live_cycles or 0.0:.1f} cyc/yr)**  \n"
                    f"Over {live_min_soc_pct - float(cur_sys.min_soc_pct):.0f}% of usable capacity stayed untouched all year "
                    "(usually sized around a rare multi-day winter cluster). Visit **5. System Mix & Rules** "
                    "to pair a compact 2h/4h Battery with Generator backup.",
                )
        elif not is_active:
            st.info("Battery is inactive. Activate to check limits.")
        else:
            diag_reasons: List[str] = []
            if not pass_power:
                diag_reasons.append(
                    f"**Inverter Power Bottleneck (`kW`):** Configured **{cfg_kw:,.1f} kW** is below required "
                    f"**{req_kw:,.1f} kW**. Discharge power clips during steep peaks even while battery energy (SoC%) remains."
                )
            if not pass_capacity:
                diag_reasons.append(
                    f"**Energy Capacity Bottleneck (`kWh`):** Configured **{cfg_kwh:,.1f} kWh** is below required "
                    f"**{req_kwh:,.1f} kWh**. Storage depletes down to SoC Min ({cur_sys.min_soc_pct:.0f}%) during sustained peak clusters."
                )
            if not pass_rech_inv:
                diag_reasons.append(
                    f"**Recharge Power Bottleneck (`kW`):** Configured **{cfg_kw:,.1f} kW** charge power is below required "
                    f"**{req_rech_p:,.1f} kW** needed to refill the battery between consecutive peak clusters."
                )
            if not pass_recharge:
                diag_reasons.append(
                    "**Recharge Headroom Deficit:** Available below-limit periods cannot refill all consecutive peaks cleanly without Solar or Generator support."
                )
            reason_body = "  \n".join(diag_reasons) if diag_reasons else "Check the 3 items below."
            if not include_gen and cur_sys.enable_generator and cur_sys.generator_rated_kw > 0:
                st.warning(
                    f":material/warning: **Battery Alone Insufficient for All Peaks (Without Generator)**  \n{reason_body}"
                )
                st.info(
                    f":material/electric_bolt: **Generator Backup Active in Combined Simulation ({cur_sys.generator_rated_kw:,.0f} kW):** "
                    "Your active Generator covers the remaining multi-day peaks once the Battery reaches SoC Min. "
                    "Turn ON **Include Generator Backup in Limit Check** above to check combined Battery + Generator compliance."
                )
            else:
                st.warning(
                    f":material/warning: **Remaining Overload Expected**  \n{reason_body}"
                )

        # 3 Diagnostic Check Cards (Inverter Discharge, Storage Capacity, Recharge Power)
        chk_col1, chk_col2, chk_col3 = st.columns(3)
        with chk_col1:
            icon_p = ":material/check_circle:" if pass_power else ":material/error:"
            delta_kw = cfg_kw - req_kw
            delta_kw_str = f"+{delta_kw:,.1f} kW" if delta_kw >= 0 else f"{delta_kw:,.1f} kW"
            st.markdown(f"**{icon_p} Inverter Discharge Power**")
            st.metric(
                label="Configured vs. Required",
                value=f"{cfg_kw:,.1f} kW",
                delta=f"Req: {req_kw:,.1f} kW ({delta_kw_str})",
                delta_color="normal" if pass_power else "inverse",
                help="Continuous inverter discharge power required to shave the highest peak overload down to the grid limit.",
            )
        with chk_col2:
            icon_c = ":material/check_circle:" if pass_capacity else ":material/error:"
            delta_kwh = cfg_kwh - req_kwh
            delta_kwh_str = f"+{delta_kwh:,.1f} kWh" if delta_kwh >= 0 else f"{delta_kwh:,.1f} kWh"
            st.markdown(f"**{icon_c} Storage Capacity (Multi-Peak Clusters)**")
            st.metric(
                label="Configured vs. Required",
                value=f"{cfg_kwh:,.1f} kWh",
                delta=f"Req: {req_kwh:,.1f} kWh ({delta_kwh_str})",
                delta_color="normal" if pass_capacity else "inverse",
                help="Minimum nameplate storage capacity required across consecutive peak days without sufficient recharge time.",
            )
            if live_min_soc_pct is not None:
                st.caption(
                    f"Observed Min SoC: **{live_min_soc_pct:.1f}%** "
                    f"(Limit: {cur_sys.min_soc_pct:.0f}%–{cur_sys.max_soc_pct:.0f}%)"
                )
        with chk_col3:
            icon_r = ":material/check_circle:" if pass_rech_inv else ":material/error:"
            delta_rech = cfg_kw - req_rech_p
            delta_rech_str = f"+{delta_rech:,.1f} kW" if delta_rech >= 0 else f"{delta_rech:,.1f} kW"
            st.markdown(f"**{icon_r} Recharge Inverter Power**")
            st.metric(
                label="Configured vs. Required",
                value=f"{cfg_kw:,.1f} kW",
                delta=f"Req: {req_rech_p:,.1f} kW ({delta_rech_str})",
                delta_color="normal" if pass_rech_inv else "inverse",
                help="Inverter recharge power capability to replenish the battery buffer during off-peak periods.",
            )

        with st.expander(":material/table_chart: Sizing Comparison Table", expanded=False):
            bottleneck_df = refresh_bottleneck_table_configured_status(
                dual_bess=dual_bess,
                configured_kwh=cur_sys.battery_capacity_kwh,
                configured_kw=cur_sys.battery_power_kw,
                enable_battery=is_active,
            )
            st.dataframe(bottleneck_df, use_container_width=True, hide_index=True)
