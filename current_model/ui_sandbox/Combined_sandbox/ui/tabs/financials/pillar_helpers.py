"""
Shared financial currency formatting and HTML sub-ledger helpers
(`ui_sandbox/Combined_sandbox/ui/tabs/financials/pillar_helpers.py`).
"""

from typing import List
import pandas as pd

from ....domain.formatting import curr_prefix, fmt_curr, fmt_num


def _get_curr_code(sim_res) -> str:
    """Returns active ISO currency code ('EUR', 'ARS', 'USD') from simulation result."""
    fk = getattr(sim_res, "financial_kpis", None)
    fc = getattr(sim_res, "financial_config", None)
    return str(
        getattr(fc, "currency_code", None)
        or getattr(fk, "currency_code", None)
        or "EUR"
    )


def _curr_prefix(currency_code: str, html: bool = False) -> str:
    """Delegates to central `domain.formatting.curr_prefix`."""
    return curr_prefix(currency_code, html=html)


def _fmt_curr(
    val: float,
    currency_code: str = "EUR",
    signed: bool = False,
    html: bool = False,
    decimals: int = 0,
) -> str:
    """Delegates to central `domain.formatting.fmt_curr`."""
    return fmt_curr(val, currency_code=currency_code, decimals=decimals, signed=signed, html=html)


def _rename_df_currency_cols(df: pd.DataFrame, currency_code: str) -> pd.DataFrame:
    """Returns a display copy of a financial DataFrame with `(€)` headers replaced by active currency."""
    c_lbl = "€" if currency_code == "EUR" else currency_code
    if c_lbl == "€" or df is None or df.empty:
        return df
    return df.rename(columns={col: str(col).replace("(€)", f"({c_lbl})") for col in df.columns})


def _render_master_cost_equation_bar(sim_res) -> str:
    """Renders the top Live Annual Cost & Savings Equation Bar using active currency."""
    fk = sim_res.financial_kpis
    if fk is None:
        return ""

    curr = _get_curr_code(sim_res)
    sav_color = "#22C55E" if fk.annual_savings_eur >= 0 else "#EF4444"
    sav_bg = "#06281e" if fk.annual_savings_eur >= 0 else "#2a0e12"
    pb_str = f"{fmt_num(fk.payback_years, 1)} yrs" if fk.payback_years is not None else "N/A"
    npv_color = "#22C55E" if fk.npv_15y_eur >= 0 else "#F87171"

    return (
        f'<div style="background-color:#0b1329; border:1.5px solid #334155; border-radius:10px; padding:12px 16px; margin-bottom:14px;">\n'
        f'<div style="font-size:0.74rem; font-weight:700; color:#94a3b8; text-transform:uppercase; letter-spacing:0.06em; margin-bottom:8px;">'
        f'Annual Cost &amp; Savings ({curr})'
        f'</div>\n'
        f'<div style="display:flex; flex-wrap:wrap; align-items:center; justify-content:space-between; gap:8px;">\n'
        f'<div style="background-color:#1e293b; border-left:4px solid #F87171; border-radius:6px; padding:7px 11px; flex:1; min-width:140px;">'
        f'<div style="font-size:0.72rem; color:#94a3b8; font-weight:600;">Current Situation Bill</div>'
        f'<div style="font-size:1.00rem; color:#f8fafc; font-weight:700;">{_fmt_curr(fk.baseline_total_opex_eur, curr, html=True)} / yr</div>'
        f'</div>\n'
        f'<div style="color:#64748b; font-weight:800; font-size:1.05rem;">&rarr;</div>\n'
        f'<div style="background-color:#1e293b; border-left:4px solid #38BDF8; border-radius:6px; padding:7px 11px; flex:1; min-width:140px;">'
        f'<div style="font-size:0.72rem; color:#94a3b8; font-weight:600;">New Grid Bill</div>'
        f'<div style="font-size:1.00rem; color:#f8fafc; font-weight:700;">{_fmt_curr(fk.combined_grid_total_eur, curr, html=True)} / yr</div>'
        f'</div>\n'
        f'<div style="color:#64748b; font-weight:800; font-size:1.05rem;">+</div>\n'
        f'<div style="background-color:#1e293b; border-left:4px solid #F59E0B; border-radius:6px; padding:7px 11px; flex:1; min-width:145px;">'
        f'<div style="font-size:0.72rem; color:#94a3b8; font-weight:600;">Hardware OPEX &amp; Fuel</div>'
        f'<div style="font-size:1.00rem; color:#f8fafc; font-weight:700;">{_fmt_curr(fk.system_om_and_fuel_y1_eur, curr, html=True)} / yr</div>'
        f'</div>\n'
        f'<div style="color:#64748b; font-weight:800; font-size:1.05rem;">&minus;</div>\n'
        f'<div style="background-color:#1e293b; border-left:4px solid #10B981; border-radius:6px; padding:7px 11px; flex:1; min-width:135px;">'
        f'<div style="font-size:0.72rem; color:#94a3b8; font-weight:600;">Solar Export Income</div>'
        f'<div style="font-size:1.00rem; color:#f8fafc; font-weight:700;">{_fmt_curr(fk.solar_export_revenue_eur, curr, html=True)} / yr</div>'
        f'</div>\n'
        f'<div style="color:#38BDF8; font-weight:800; font-size:1.10rem;">=</div>\n'
        f'<div style="background-color:#0f172a; border:1.5px solid #38BDF8; border-radius:6px; padding:7px 12px; flex:1.1; min-width:155px;">'
        f'<div style="font-size:0.72rem; color:#38BDF8; font-weight:700; text-transform:uppercase;">Combined Annual OPEX</div>'
        f'<div style="font-size:1.02rem; color:#ffffff; font-weight:800;">{_fmt_curr(fk.total_annual_opex_eur, curr, html=True)} / yr</div>'
        f'</div>\n'
        f'<div style="color:{sav_color}; font-weight:800; font-size:1.10rem;">&rarr;</div>\n'
        f'<div style="background-color:{sav_bg}; border:2px solid {sav_color}; border-radius:6px; padding:7px 12px; flex:1.2; min-width:170px;">'
        f'<div style="font-size:0.72rem; color:{sav_color}; font-weight:800; text-transform:uppercase;">Net Annual Savings</div>'
        f'<div style="font-size:1.06rem; color:#ffffff; font-weight:800;">{_fmt_curr(fk.annual_savings_eur, curr, signed=True, html=True)} / yr</div>'
        f'</div>\n'
        f'</div>\n'
        + (
            (
                f'<div style="margin-top:8px; padding:6px 10px; border-radius:6px; font-size:0.78rem; font-weight:700; '
                + (
                    'background-color:#06281e; border:1px solid #22C55E; color:#86EFAC;">'
                    'GRID CONGESTION LOCK ACTIVE: COMPLIANT (&le; Contracted Grid Limit, no grid expansion permitted)'
                    if fk.grid_congestion_compliant
                    else f'background-color:#2a0e12; border:1px solid #EF4444; color:#FCA5A5;">'
                         f'GRID CONGESTION LOCK VIOLATION: Exceeds contracted limit by +{fmt_num(fk.grid_congestion_breach_kw, 1)} kW '
                         f'across {fk.grid_congestion_breach_months} month(s) &mdash; grid upgrade not allowed'
                )
                + '</div>\n'
            )
            if bool(getattr(getattr(sim_res, "financial_config", None), "strict_grid_congestion_mode", False))
            else ""
        )
        + f'<div style="display:flex; flex-wrap:wrap; align-items:center; justify-content:space-between; gap:10px; margin-top:9px; padding-top:8px; border-top:1px solid #1e293b; font-size:0.80rem; color:#cbd5e1;">\n'
        f'<div><b>Net CAPEX:</b> Solar {_fmt_curr(fk.solar_capex_eur, curr, html=True)} + '
        f'Battery {_fmt_curr(fk.battery_capex_eur, curr, html=True)} + '
        f'Generator {_fmt_curr(fk.generator_capex_eur, curr, html=True)} &minus; '
        f'Avoided Grid Upgrade {_fmt_curr(fk.avoided_grid_upgrade_capex_eur, curr, html=True)} = '
        f'<b style="color:#ffffff;">{_fmt_curr(fk.total_capex_eur, curr, html=True)}</b></div>\n'
        f'<div><b>Payback Period:</b> <span style="color:#f8fafc; font-weight:700;">{pb_str}</span> &nbsp;|&nbsp; '
        f'<b>15-Year NPV:</b> <span style="color:{npv_color}; font-weight:700;">{_fmt_curr(fk.npv_15y_eur, curr, signed=True, html=True)}</span></div>\n'
        f'</div>\n'
        f'</div>'
    )


def _render_sub_ledger_html(
    header_title: str,
    columns: List[str],
    rows: List[dict],
    footer_cells: List[str],
    accent_color: str = "#38BDF8",
    is_enabled: bool = True,
    currency_code: str = "EUR",
    left_aligned_cols: int = 2,
) -> str:
    """
    Renders a dark-themed HTML Sub-Ledger table showing how bill items add up.
    """
    wrapper_style = (
        "border-radius:8px; border:1px solid #334155; overflow:hidden; margin-bottom:10px;"
        if is_enabled
        else "border-radius:8px; border:1px dashed #475569; overflow:hidden; margin-bottom:10px; opacity:0.48; filter:grayscale(100%);"
    )
    zero_lbl = _fmt_curr(0.0, currency_code, html=True)
    status_badge = "" if is_enabled else f" &mdash; [INACTIVE: {zero_lbl}]"

    hdr_cells_html = "".join(
        f'<th style="padding:7px 9px; text-align:{"left" if i < left_aligned_cols else "right"}; white-space:nowrap;">{col}</th>'
        for i, col in enumerate(columns)
    )

    body_rows_html: List[str] = []
    data_idx = 0
    for row in rows:
        if "group" in row:
            grp_style = (
                "color:#64748b;" if row.get("bypassed") else f"color:{accent_color};"
            )
            body_rows_html.append(
                f'<tr style="background-color:#0b1329; border-bottom:1px solid #334155;">'
                f'<td colspan="{len(columns)}" style="padding:6px 9px; {grp_style} font-size:0.75rem; font-weight:700; text-transform:uppercase; letter-spacing:0.04em;">{row["group"]}</td>'
                f'</tr>'
            )
            continue

        bg = "#1e293b" if data_idx % 2 == 0 else "#0f172a"
        data_idx += 1
        cells = row.get("cells", [])
        hl = row.get("highlight")
        dimmed = bool(row.get("bypassed"))
        row_td: List[str] = []
        for i, cell in enumerate(cells):
            if dimmed:
                align = "left" if i < left_aligned_cols else "right"
                style = f"padding:6px 9px; text-align:{align}; color:#64748b; font-size:0.80rem; font-style:italic;"
            elif i == 0:
                style = "padding:6px 9px; color:#f1f5f9; font-size:0.82rem; font-weight:500;"
            elif i < left_aligned_cols:
                style = "padding:6px 9px; color:#cbd5e1; font-size:0.78rem; font-family:monospace;"
            elif hl and i == len(cells) - 1:
                style = f"padding:6px 9px; text-align:right; color:{hl}; font-size:0.83rem; font-weight:700; white-space:nowrap;"
            elif i == len(cells) - 1:
                style = "padding:6px 9px; text-align:right; color:#f8fafc; font-size:0.83rem; font-weight:600; white-space:nowrap;"
            else:
                style = "padding:6px 9px; text-align:right; color:#e2e8f0; font-size:0.82rem; white-space:nowrap;"
            row_td.append(f'<td style="{style}">{cell}</td>')
        body_rows_html.append(f'<tr style="background-color:{bg}; border-bottom:1px solid #334155;">{"".join(row_td)}</tr>')

    ftr_cells_html: List[str] = []
    for i, cell in enumerate(footer_cells):
        align = "left" if i == 0 else "right"
        colspan_attr = f' colspan="{len(columns) - len(footer_cells) + 1}"' if (i == 0 and len(footer_cells) < len(columns)) else ""
        color = "#ffffff" if i == len(footer_cells) - 1 else accent_color
        ftr_cells_html.append(
            f'<td{colspan_attr} style="padding:8px 9px; text-align:{align}; color:{color}; font-size:0.86rem; white-space:nowrap;">{cell}</td>'
        )

    return (
        f'<div style="{wrapper_style}">\n'
        f'<div style="background-color:#0f172a; padding:8px 12px; border-bottom:2px solid {accent_color}; font-weight:700; color:#f8fafc; font-size:0.88rem;">'
        f'{header_title}{status_badge}'
        f'</div>\n'
        f'<table style="width:100%; border-collapse:collapse; font-family:-apple-system, BlinkMacSystemFont, sans-serif;">\n'
        f'<thead><tr style="background-color:#090d16; border-bottom:1px solid #475569; color:#94a3b8; font-size:0.72rem; text-transform:uppercase; letter-spacing:0.04em;">{hdr_cells_html}</tr></thead>\n'
        f'<tbody>{"".join(body_rows_html)}</tbody>\n'
        f'<tfoot><tr style="background-color:#0b1329; border-top:2px solid {accent_color}; font-weight:700;">{"".join(ftr_cells_html)}</tr></tfoot>\n'
        f'</table>\n'
        f'</div>'
    )
