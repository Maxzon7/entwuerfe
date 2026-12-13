"""
Solar summary table, Solar Production expander, and technology/weather help section
(`ui_sandbox/Combined_sandbox/ui/tabs/solar/summary_and_help.py`).
"""

import streamlit as st

from ....domain.formatting import fmt_num
from ....domain.models import CombinedSystemConfig
from ....domain.presets import build_solar_technology_comparison_df
from ....state import _load_fingerprint, _physical_sys_tuple, _rules_tuple
from .production import _render_solar_production_fragment


def _render_solar_summary_and_help(
    *,
    load_series,
    act_sol_ts,
    cur_sys: CombinedSystemConfig,
    solar_deriv,
    is_active: bool,
    ann_kwh: float,
    spec_yield: float,
    site_disp: str,
    solar_src_label: str,
    eff_sol_tech: str,
    eff_sol_tc: float,
    eff_w_mode: str,
    eff_w_year: int,
    eff_lat: float,
    eff_lon: float,
) -> None:
    """Renders the At-a-Glance summary table, Solar Production expander, and Help expander."""
    with st.expander("Your Solar System at a Glance", expanded=True, icon=":material/calculate:"):
        dc_ac_actual = (
            (solar_deriv.installed_kwp / solar_deriv.inverter_ac_kw)
            if solar_deriv.inverter_ac_kw > 0.0
            else float(cur_sys.dc_ac_ratio)
        )
        w_mode_short = (
            f"Solar Data {eff_w_year}"
            if eff_w_mode == "single_year"
            else "PVGIS TMY (Multi-Year Typical)"
        )
        summary_rows_html = "".join(
            f'<tr style="border-bottom:1px solid #1e293b;">'
            f'<td style="padding:8px 12px; color:#cbd5e1; font-weight:600;">{item}</td>'
            f'<td style="padding:8px 12px; color:#f8fafc; font-weight:700; text-align:right;">{val}</td>'
            f'<td style="padding:8px 12px; color:#94a3b8; font-size:0.86rem;">{note}</td>'
            f'</tr>'
            for item, val, note in [
                (
                    "Weather Data Source",
                    w_mode_short,
                    solar_src_label,
                ),
                (
                    "System Size",
                    f"{fmt_num(solar_deriv.installed_kwp, 1)} kWp",
                    f"{fmt_num(solar_deriv.panel_count, 0)} panels ({fmt_num(solar_deriv.panel_wp, 0)} Wp, {eff_sol_tech}, {eff_sol_tc:+.2f}%/°C)",
                ),
                (
                    "Sun at Your Location",
                    f"{fmt_num(solar_deriv.specific_yield_kwh_per_kwp, 0)} kWh / kWp / yr",
                    f"Expected yearly output per installed kWp in {site_disp}",
                ),
                (
                    "Expected Yearly Production",
                    f"{fmt_num(solar_deriv.expected_annual_yield_kwh, 0)} kWh / yr",
                    f"{fmt_num(solar_deriv.installed_kwp, 1)} kWp &times; {fmt_num(solar_deriv.specific_yield_kwh_per_kwp, 0)} kWh/kWp (at {fmt_num(solar_deriv.inverter_efficiency_pct, 0)}% inverter efficiency)",
                ),
                (
                    "Annual Production vs. Demand",
                    f"{fmt_num(solar_deriv.effective_share_pct, 1)}%",
                    (
                        f"Yearly PV production equals {fmt_num(solar_deriv.effective_share_pct, 1)}% of your {fmt_num(ann_kwh, 0)} kWh/yr annual demand (total yearly ratio, not direct coverage &mdash; midday surplus is exported unless stored)."
                        if ann_kwh > 0.0
                        else "Upload or select a consumption profile to compare yearly PV production against annual demand."
                    ),
                ),
                (
                    "Inverter Size",
                    (
                        f"{fmt_num(solar_deriv.inverter_ac_kw, 1)} kW AC"
                        if solar_deriv.inverter_ac_kw > 0.0
                        else "No AC Limit (Unclipped)"
                    ),
                    (
                        f"DC/AC ratio {fmt_num(dc_ac_actual, 2)} &middot; {fmt_num(solar_deriv.inverter_efficiency_pct, 0)}% efficiency"
                        if solar_deriv.inverter_ac_kw > 0.0
                        else f"100% of solar potential usable (AC clipping disabled) &middot; {fmt_num(solar_deriv.inverter_efficiency_pct, 0)}% efficiency"
                    ),
                ),
            ]
        )
        table_html = (
            '<div style="border-radius:8px; border:1px solid #334155; overflow:hidden; margin-bottom:10px;">'
            '<table style="width:100%; border-collapse:collapse; font-family:-apple-system, BlinkMacSystemFont, sans-serif;">'
            '<thead><tr style="background-color:#090d16; border-bottom:1px solid #475569; color:#94a3b8; font-size:0.72rem; text-transform:uppercase; letter-spacing:0.04em;">'
            '<th style="padding:8px 12px; text-align:left;">Setting / Result</th>'
            '<th style="padding:8px 12px; text-align:right;">Value</th>'
            '<th style="padding:8px 12px; text-align:left;">What This Means</th>'
            '</tr></thead>'
            f'<tbody style="background-color:#0f172a;">{summary_rows_html}</tbody>'
            '</table>'
            '</div>'
        )
        st.markdown(table_html, unsafe_allow_html=True)

        st.caption(
            "Yearly production is not the same as power used directly on site — sunny midday surplus is fed into the grid "
            "unless a battery stores it. Inspect pure PV output in **Solar Production** below or compare against load in the **Power Flow** chart."
        )

        if ann_kwh > 0.0 and solar_deriv.effective_share_pct > 100.0:
            st.warning(
                "This system produces more energy over the year than your site consumes. "
                "Extra midday energy will mostly be fed into the grid unless stored.",
                icon=":material/info:",
            )
        if solar_deriv.installed_kwp > 0.0 and solar_deriv.inverter_ac_kw < solar_deriv.installed_kwp * 0.5:
            st.warning(
                "The inverter limit is less than half of the panel size, so sunny midday peaks will be cut back.",
                icon=":material/warning:",
            )

    with st.expander("Solar Production", expanded=False, icon=":material/solar_power:"):
        if st.checkbox(
            "Load Solar Production Chart & Daily Log",
            value=False,
            key="comb_solar_load_prod_chart_chk",
        ):
            cur_dispatch_fp = (
                _load_fingerprint(load_series),
                _physical_sys_tuple(cur_sys),
                _rules_tuple(st.session_state["comb_rules_cfg"]),
            )
            _render_solar_production_fragment(
                timestamps=act_sol_ts,
                cur_sys=cur_sys,
                solar_deriv=solar_deriv,
                is_active=is_active,
                dispatch_fp=cur_dispatch_fp,
            )
        else:
            st.caption(
                "Enable this option to generate the PV yield summary, production chart, and daily log."
            )

    with st.expander("How Solar Sizing, Panel Technology & Weather Data Work", expanded=False, icon=":material/help_outline:"):
        st.markdown(
            f"""
**1. Sizing Modes (`% of Annual Consumption` vs. `Direct Size (kWp)` vs. `Panel Count (#)`)**  
- **% of Annual Consumption:** Scales the array so expected yearly production matches that share of annual demand (`{ann_kwh:,.0f} kWh/yr`): `Required kWp = (Annual kWh × Target Share %) / Specific Yield ({spec_yield:,.0f} kWh/kWp/yr)`.  
- **Direct Size (kWp):** Sets total DC capacity directly and computes the matching panel count and annual consumption share.  
- **Panel Count (#):** Sizes directly from module count and panel wattage: `Installed kWp = (Number of Panels × Panel Power Wp) / 1,000`.

**2. How Panel Technology Affects the Simulation (`{eff_sol_tech}`)**  
Every 15-minute step computes cell temperature from ambient air temperature and tilted plane-of-array irradiance (`T_cell = T_amb + G_POA × (NMOT - 20) / 800`), then applies thermal derating above 25°C using the selected panel's temperature coefficient (`{eff_sol_tc:+.2f}%/°C`):  
`f_temp = 1.0 - max(0, T_cell - 25°C) × |γ| / 100` (assignment baseline `-0.25%/°C`, customizable via **Custom**).  
The technology registry is modular — new module types can be added as single entries without changing simulation logic.

**3. Why 100% Annual Solar Does Not Mean 100% Direct Self-Consumption**  
Solar irradiance peaks around midday and in summer, whereas site demand also occurs at night and in winter. Excess daytime PV exports to the grid unless stored in a battery.

**4. Weather Data Basis (Specific Year vs. Typical Meteorological Year — TMY)**  
Switch between historical **Open-Meteo** calendar years (`{eff_w_year}`) or multi-year **EU PVGIS (ERA5) TMY** for your GPS pin (`{eff_lat:.4f}°N, {eff_lon:.4f}°E`).
            """.strip()
        )
        st.dataframe(build_solar_technology_comparison_df(), use_container_width=True, hide_index=True)
