"""
JIT-compiled / low-overhead 35,040-step stateful 4-source dispatch kernel.
"""

from typing import Tuple
import numpy as np

from ...domain.constants import _opt_njit


@_opt_njit
def _fast_combined_dispatch_kernel(
    rem_load_after_solar_kw: np.ndarray,
    solar_surplus_kw: np.ndarray,
    grid_limit_kw: float,
    enable_bess: bool,
    bess_p_max_kw: float,
    e_min_kwh: float,
    e_max_kwh: float,
    e_reserve_kwh: float,
    eta_chg: float,
    eta_dis: float,
    enable_gen: bool,
    gen_rated_kw: float,
    gen_min_kw: float,
    min_run_steps: int,
    rule1_battery_first: bool,
    effective_rule2_self_cons: bool,
    allow_grid_chg: bool,
    allow_gen_chg: bool,
    target_grid_e_kwh: float,
    init_e_kwh: float,
    init_solar_e_kwh: float,
    dt: float,
    is_gap: np.ndarray,
) -> Tuple[
    np.ndarray,
    np.ndarray,
    np.ndarray,
    np.ndarray,
    np.ndarray,
    np.ndarray,
    np.ndarray,
    np.ndarray,
    np.ndarray,
    float,
]:
    """
    JIT-compiled / low-overhead 35,040-step stateful dispatch kernel.
    Eliminates Python object/attribute lookups and method call overhead inside the 15-min loop.
    """
    n_steps = len(rem_load_after_solar_kw)
    solar_export_kw = np.zeros(n_steps, dtype=np.float64)
    bess_charge_solar_kw = np.zeros(n_steps, dtype=np.float64)
    bess_charge_grid_kw = np.zeros(n_steps, dtype=np.float64)
    bess_charge_gen_kw = np.zeros(n_steps, dtype=np.float64)
    bess_discharge_kw = np.zeros(n_steps, dtype=np.float64)
    bess_energy_kwh = np.zeros(n_steps, dtype=np.float64)
    gen_output_kw = np.zeros(n_steps, dtype=np.float64)
    gen_to_load_kw = np.zeros(n_steps, dtype=np.float64)
    gen_to_bess_kw = np.zeros(n_steps, dtype=np.float64)

    cur_e_kwh = init_e_kwh
    solar_energy_in_bess_kwh = init_solar_e_kwh
    bess_discharge_from_solar_kwh_acc = 0.0
    gen_forced_steps_remaining = 0

    inv_dt_eta_chg = 1.0 / (dt * eta_chg)
    dt_eta_chg = dt * eta_chg
    eta_dis_over_dt = eta_dis / dt
    dt_over_eta_dis = dt / eta_dis
    gen_min_clamped = gen_rated_kw if gen_rated_kw < gen_min_kw else gen_min_kw

    for i in range(n_steps):
        if is_gap[i]:
            bess_energy_kwh[i] = cur_e_kwh
            solar_export_kw[i] = 0.0
            continue

        p_rem = rem_load_after_solar_kw[i]
        p_surplus = solar_surplus_kw[i]

        step_bess_chg_solar = 0.0
        step_bess_chg_grid = 0.0
        step_bess_chg_gen = 0.0
        step_bess_dis = 0.0
        step_gen_out = 0.0
        step_gen_to_load = 0.0
        step_gen_to_bess = 0.0

        # A. Charge Battery from Solar Surplus (if available)
        if p_surplus > 0.0 and enable_bess and cur_e_kwh < e_max_kwh:
            room_ac_kw = (e_max_kwh - cur_e_kwh) * inv_dt_eta_chg
            step_bess_chg_solar = p_surplus
            if bess_p_max_kw < step_bess_chg_solar:
                step_bess_chg_solar = bess_p_max_kw
            if room_ac_kw < step_bess_chg_solar:
                step_bess_chg_solar = room_ac_kw
            added_e = step_bess_chg_solar * dt_eta_chg
            cur_e_kwh += added_e
            solar_energy_in_bess_kwh += added_e
            if solar_energy_in_bess_kwh > cur_e_kwh:
                solar_energy_in_bess_kwh = cur_e_kwh
            exp_kw = p_surplus - step_bess_chg_solar
            solar_export_kw[i] = exp_kw if exp_kw > 0.0 else 0.0
        else:
            solar_export_kw[i] = p_surplus

        rem_bess_chg_power_kw = bess_p_max_kw - step_bess_chg_solar
        if rem_bess_chg_power_kw < 0.0:
            rem_bess_chg_power_kw = 0.0

        # B. Handle Residual Demand
        if p_rem > grid_limit_kw:
            # --- ABOVE GRID LIMIT (Peak Shaving Region) ---
            overload_kw = p_rem - grid_limit_kw

            if rule1_battery_first:
                # 1. Battery discharges first down to e_min_kwh
                if enable_bess and step_bess_chg_solar == 0.0 and cur_e_kwh > e_min_kwh:
                    avail_dis_ac_kw = (cur_e_kwh - e_min_kwh) * eta_dis_over_dt
                    step_bess_dis = overload_kw
                    if bess_p_max_kw < step_bess_dis:
                        step_bess_dis = bess_p_max_kw
                    if avail_dis_ac_kw < step_bess_dis:
                        step_bess_dis = avail_dis_ac_kw
                    removed_e = step_bess_dis * dt_over_eta_dis
                    solar_share = (solar_energy_in_bess_kwh / cur_e_kwh) if cur_e_kwh > 0.0 else 0.0
                    bess_discharge_from_solar_kwh_acc += (step_bess_dis * dt) * solar_share
                    cur_e_kwh -= removed_e
                    if cur_e_kwh < e_min_kwh:
                        cur_e_kwh = e_min_kwh
                    solar_energy_in_bess_kwh -= removed_e * solar_share
                    if solar_energy_in_bess_kwh < 0.0:
                        solar_energy_in_bess_kwh = 0.0

                rem_overload_kw = overload_kw - step_bess_dis
                if rem_overload_kw < 0.0:
                    rem_overload_kw = 0.0

                # 2. Generator covers remaining overload second (or continues if forced by min runtime)
                if (rem_overload_kw > 0.001 or gen_forced_steps_remaining > 0) and enable_gen:
                    if rem_overload_kw > 0.001 and gen_forced_steps_remaining == 0:
                        gen_forced_steps_remaining = min_run_steps
                    req_gen_kw = rem_overload_kw if rem_overload_kw < gen_rated_kw else gen_rated_kw
                    actual_gen_kw = req_gen_kw if req_gen_kw > gen_min_clamped else gen_min_clamped
                    step_gen_out = actual_gen_kw
                    step_gen_to_load = actual_gen_kw if actual_gen_kw < rem_overload_kw else rem_overload_kw

                    gen_excess_kw = actual_gen_kw - step_gen_to_load
                    if gen_excess_kw > 0.0:
                        if allow_gen_chg and enable_bess and step_bess_dis == 0.0 and cur_e_kwh < e_max_kwh:
                            room_ac_kw = (e_max_kwh - cur_e_kwh) * inv_dt_eta_chg
                            step_bess_chg_gen = gen_excess_kw
                            if rem_bess_chg_power_kw < step_bess_chg_gen:
                                step_bess_chg_gen = rem_bess_chg_power_kw
                            if room_ac_kw < step_bess_chg_gen:
                                step_bess_chg_gen = room_ac_kw
                            cur_e_kwh += step_bess_chg_gen * dt_eta_chg
                            gen_excess_after_bess = gen_excess_kw - step_bess_chg_gen
                        else:
                            gen_excess_after_bess = gen_excess_kw
                        rem_p = p_rem - step_bess_dis - step_gen_to_load
                        if rem_p > 0.0:
                            extra_to_load = gen_excess_after_bess if gen_excess_after_bess < rem_p else rem_p
                            step_gen_to_load += extra_to_load
                    step_gen_to_bess = step_bess_chg_gen
                    gen_forced_steps_remaining -= 1
                    if gen_forced_steps_remaining < 0:
                        gen_forced_steps_remaining = 0

            else:
                # --- "generator_first": Generator first, Battery for fast/small peaks ---
                avail_bess_dis_kw = (
                    (cur_e_kwh - e_min_kwh) * eta_dis_over_dt
                    if (enable_bess and step_bess_chg_solar == 0.0 and cur_e_kwh > e_min_kwh)
                    else 0.0
                )
                if bess_p_max_kw < avail_bess_dis_kw:
                    avail_bess_dis_kw = bess_p_max_kw

                if (
                    enable_gen
                    and gen_forced_steps_remaining == 0
                    and (overload_kw < gen_min_kw)
                    and enable_bess
                    and (avail_bess_dis_kw >= overload_kw)
                ):
                    step_bess_dis = overload_kw
                    removed_e = step_bess_dis * dt_over_eta_dis
                    solar_share = (solar_energy_in_bess_kwh / cur_e_kwh) if cur_e_kwh > 0.0 else 0.0
                    bess_discharge_from_solar_kwh_acc += (step_bess_dis * dt) * solar_share
                    cur_e_kwh -= removed_e
                    if cur_e_kwh < e_min_kwh:
                        cur_e_kwh = e_min_kwh
                    solar_energy_in_bess_kwh -= removed_e * solar_share
                    if solar_energy_in_bess_kwh < 0.0:
                        solar_energy_in_bess_kwh = 0.0
                else:
                    if enable_gen:
                        if gen_forced_steps_remaining == 0:
                            gen_forced_steps_remaining = min_run_steps
                        req_gen_kw = overload_kw if overload_kw < gen_rated_kw else gen_rated_kw
                        actual_gen_kw = req_gen_kw if req_gen_kw > gen_min_clamped else gen_min_clamped
                        step_gen_out = actual_gen_kw
                        step_gen_to_load = actual_gen_kw if actual_gen_kw < overload_kw else overload_kw

                        gen_excess_kw = actual_gen_kw - step_gen_to_load
                        if gen_excess_kw > 0.0:
                            if allow_gen_chg and enable_bess and cur_e_kwh < e_max_kwh:
                                room_ac_kw = (e_max_kwh - cur_e_kwh) * inv_dt_eta_chg
                                step_bess_chg_gen = gen_excess_kw
                                if rem_bess_chg_power_kw < step_bess_chg_gen:
                                    step_bess_chg_gen = rem_bess_chg_power_kw
                                if room_ac_kw < step_bess_chg_gen:
                                    step_bess_chg_gen = room_ac_kw
                                cur_e_kwh += step_bess_chg_gen * dt_eta_chg
                                gen_excess_after_bess = gen_excess_kw - step_bess_chg_gen
                            else:
                                gen_excess_after_bess = gen_excess_kw
                            rem_p = p_rem - step_gen_to_load
                            if rem_p > 0.0:
                                extra_to_load = gen_excess_after_bess if gen_excess_after_bess < rem_p else rem_p
                                step_gen_to_load += extra_to_load
                        step_gen_to_bess = step_bess_chg_gen
                        gen_forced_steps_remaining -= 1
                        if gen_forced_steps_remaining < 0:
                            gen_forced_steps_remaining = 0

                    rem_overload_kw = overload_kw - step_gen_to_load
                    if rem_overload_kw < 0.0:
                        rem_overload_kw = 0.0

                    if (
                        rem_overload_kw > 0.001
                        and enable_bess
                        and step_bess_chg_solar == 0.0
                        and step_bess_chg_gen == 0.0
                        and cur_e_kwh > e_min_kwh
                    ):
                        avail_dis_ac_kw = (cur_e_kwh - e_min_kwh) * eta_dis_over_dt
                        step_bess_dis = rem_overload_kw
                        if bess_p_max_kw < step_bess_dis:
                            step_bess_dis = bess_p_max_kw
                        if avail_dis_ac_kw < step_bess_dis:
                            step_bess_dis = avail_dis_ac_kw
                        removed_e = step_bess_dis * dt_over_eta_dis
                        solar_share = (solar_energy_in_bess_kwh / cur_e_kwh) if cur_e_kwh > 0.0 else 0.0
                        bess_discharge_from_solar_kwh_acc += (step_bess_dis * dt) * solar_share
                        cur_e_kwh -= removed_e
                        if cur_e_kwh < e_min_kwh:
                            cur_e_kwh = e_min_kwh
                        solar_energy_in_bess_kwh -= removed_e * solar_share
                        if solar_energy_in_bess_kwh < 0.0:
                            solar_energy_in_bess_kwh = 0.0

        else:
            # --- BELOW OR AT GRID LIMIT (Normal Load Region) ---
            if gen_forced_steps_remaining > 0 and enable_gen:
                actual_gen_kw = gen_min_clamped
                step_gen_out = actual_gen_kw
                if allow_gen_chg and enable_bess and cur_e_kwh < e_max_kwh:
                    room_ac_kw = (e_max_kwh - cur_e_kwh) * inv_dt_eta_chg
                    step_bess_chg_gen = actual_gen_kw
                    if rem_bess_chg_power_kw < step_bess_chg_gen:
                        step_bess_chg_gen = rem_bess_chg_power_kw
                    if room_ac_kw < step_bess_chg_gen:
                        step_bess_chg_gen = room_ac_kw
                    cur_e_kwh += step_bess_chg_gen * dt_eta_chg
                    rem_gen = actual_gen_kw - step_bess_chg_gen
                else:
                    rem_gen = actual_gen_kw
                step_gen_to_load = rem_gen if rem_gen < p_rem else p_rem
                step_gen_to_bess = step_bess_chg_gen
                gen_forced_steps_remaining -= 1
                if gen_forced_steps_remaining < 0:
                    gen_forced_steps_remaining = 0

            rem_load_for_bess = p_rem - step_gen_to_load
            if rem_load_for_bess < 0.0:
                rem_load_for_bess = 0.0

            # Rule 2: Self-Consumption + Peak Reserve allows discharging stored solar down to e_reserve_kwh
            if (
                effective_rule2_self_cons
                and enable_bess
                and step_bess_chg_solar == 0.0
                and step_bess_chg_gen == 0.0
                and rem_load_for_bess > 0.0
                and cur_e_kwh > e_reserve_kwh
                and solar_energy_in_bess_kwh > 0.0
            ):
                avail_e = cur_e_kwh - e_reserve_kwh
                if solar_energy_in_bess_kwh < avail_e:
                    avail_e = solar_energy_in_bess_kwh
                avail_dis_ac_kw = avail_e * eta_dis_over_dt
                step_bess_dis = rem_load_for_bess
                if bess_p_max_kw < step_bess_dis:
                    step_bess_dis = bess_p_max_kw
                if avail_dis_ac_kw < step_bess_dis:
                    step_bess_dis = avail_dis_ac_kw
                removed_e = step_bess_dis * dt_over_eta_dis
                bess_discharge_from_solar_kwh_acc += step_bess_dis * dt
                cur_e_kwh -= removed_e
                if cur_e_kwh < e_reserve_kwh:
                    cur_e_kwh = e_reserve_kwh
                solar_energy_in_bess_kwh -= removed_e
                if solar_energy_in_bess_kwh < 0.0:
                    solar_energy_in_bess_kwh = 0.0

            # Rule 3: Battery Grid Recharging within Grid Limit
            if (
                allow_grid_chg
                and enable_bess
                and step_bess_dis == 0.0
                and step_bess_chg_gen == 0.0
                and rem_bess_chg_power_kw > 0.0
                and cur_e_kwh < target_grid_e_kwh
            ):
                headroom_kw = grid_limit_kw - (p_rem - step_gen_to_load - step_bess_dis)
                if headroom_kw > 0.0:
                    room_ac_kw = (target_grid_e_kwh - cur_e_kwh) * inv_dt_eta_chg
                    step_bess_chg_grid = headroom_kw
                    if rem_bess_chg_power_kw < step_bess_chg_grid:
                        step_bess_chg_grid = rem_bess_chg_power_kw
                    if room_ac_kw < step_bess_chg_grid:
                        step_bess_chg_grid = room_ac_kw
                    cur_e_kwh += step_bess_chg_grid * dt_eta_chg

        # C. Record Step States
        bess_charge_solar_kw[i] = step_bess_chg_solar
        bess_charge_grid_kw[i] = step_bess_chg_grid
        bess_charge_gen_kw[i] = step_bess_chg_gen
        bess_discharge_kw[i] = step_bess_dis
        bess_energy_kwh[i] = cur_e_kwh
        gen_output_kw[i] = step_gen_out
        gen_to_load_kw[i] = step_gen_to_load
        gen_to_bess_kw[i] = step_gen_to_bess

    return (
        solar_export_kw,
        bess_charge_solar_kw,
        bess_charge_grid_kw,
        bess_charge_gen_kw,
        bess_discharge_kw,
        bess_energy_kwh,
        gen_output_kw,
        gen_to_load_kw,
        gen_to_bess_kw,
        bess_discharge_from_solar_kwh_acc,
    )


__all__ = ["_fast_combined_dispatch_kernel"]
