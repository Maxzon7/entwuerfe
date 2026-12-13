"""
Financial Chart Gallery, N-Year Cashflow Table expander, and DRACBV PDF Export fragments
(`ui_sandbox/Combined_sandbox/ui/tabs/financials/pdf_and_charts.py`).
"""

import streamlit as st

from ....charts import (
    build_financial_chart_fp,
    create_financial_cost_comparison_figure,
    create_financial_monthly_cashflow_figure,
    create_financial_tco_trajectory_figure,
    create_financial_waterfall_bridge_figure,
    get_or_build_figure,
)
from ....export.pdf import PdfReportOptions, build_combined_system_pdf_bytes
from .pillar_helpers import _get_curr_code, _rename_df_currency_cols


@st.fragment
def _render_financial_chart_gallery_fragment(sim_res) -> None:
    """Isolates financial chart perspective switching inside a lightweight fragment."""
    fk_gal = getattr(sim_res, "financial_kpis", None)
    h_gal = int(getattr(fk_gal, "analysis_horizon_years", 15) or 15)
    tco_lbl = f"{h_gal}-Year Cumulative TCO & Break-Even Trajectory"
    with st.container(border=True):
        st.markdown("##### :material/analytics: Financial Charts")
        gallery_choice = st.radio(
            "Visualization Perspective",
            options=[
                tco_lbl,
                "Annual Cost Bridge (Waterfall)",
                "4-Pillar Annual Cost Comparison",
                "12-Month Seasonal Cashflow",
            ],
            index=0,
            horizontal=True,
            key="comb_fin_chart_gallery_sel",
            label_visibility="collapsed",
        )

        fig_cache = st.session_state.setdefault("comb_figure_cache", {})
        fin_fp = (build_financial_chart_fp(sim_res), h_gal)
        if gallery_choice == tco_lbl:
            fig_fin = get_or_build_figure(fig_cache, "fin_tco_15y", fin_fp, lambda: create_financial_tco_trajectory_figure(sim_res))
        elif gallery_choice == "Annual Cost Bridge (Waterfall)":
            fig_fin = get_or_build_figure(fig_cache, "fin_waterfall", fin_fp, lambda: create_financial_waterfall_bridge_figure(sim_res))
        elif gallery_choice == "4-Pillar Annual Cost Comparison":
            fig_fin = get_or_build_figure(fig_cache, "fin_cost_comp", fin_fp, lambda: create_financial_cost_comparison_figure(sim_res))
        else:
            fig_fin = get_or_build_figure(fig_cache, "fin_monthly_cf", fin_fp, lambda: create_financial_monthly_cashflow_figure(sim_res))

        st.plotly_chart(
            fig_fin,
            use_container_width=True,
            config={
                "scrollZoom": False,
                "displayModeBar": "hover",
                "responsive": True,
            },
            key=f"comb_fin_gallery_{gallery_choice.replace(' ', '_').replace('(', '').replace(')', '').replace('-', '_').lower()}",
        )


@st.fragment
def _render_cashflow_table_expander_fragment(sim_res) -> None:
    """Isolates the N-year cashflow table behind a lazy expander + toggle to avoid unnecessary renders."""
    fk_cf = getattr(sim_res, "financial_kpis", None)
    h_cf = int(getattr(fk_cf, "analysis_horizon_years", 15) or 15)
    with st.expander(f":material/table_chart: {h_cf}-Year Cashflow Table", expanded=False):
        show_cf_tbl = st.checkbox(
            f"Show {h_cf}-Year Table",
            value=True,
            key="comb_fin_show_15y_ledger_chk",
        )
        if show_cf_tbl and sim_res.cashflow_15y_df is not None and not sim_res.cashflow_15y_df.empty:
            st.dataframe(
                _rename_df_currency_cols(sim_res.cashflow_15y_df, _get_curr_code(sim_res)),
                use_container_width=True,
                hide_index=True,
            )


@st.fragment
def _render_pdf_export_fragment(sim_res) -> None:
    """Renders an on-demand DRACBV Feasibility Study PDF export inside a lightweight fragment."""
    fk = getattr(sim_res, "financial_kpis", None)
    cfg = sim_res.system_config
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
    site_default = str(st.session_state.get("comb_active_load_label") or "Commercial Energy Facility")

    with st.container(border=True):
        st.markdown("##### :material/picture_as_pdf: Feasibility Study PDF Export (DRACBV)")
        st.caption(
            "Generates a DRACBV-branded A4 Feasibility Study PDF with executive KPIs, light-mode charts, "
            "cost breakdown, 15-year cashflow, and any saved Scenario A/B comparison."
        )
        c_site, c_opt, c_btn = st.columns([1.8, 1.4, 1.2])
        with c_site:
            site_name = st.text_input(
                "Project / Facility Name",
                value=st.session_state.get("comb_pdf_site_name", site_default),
                key="comb_pdf_site_name",
            )
        with c_opt:
            include_charts = st.checkbox(
                "Include Chart Snapshots",
                value=True,
                key="comb_pdf_include_charts",
            )
            include_ab = st.checkbox(
                "Include Saved A/B Appendix",
                value=bool(scen_sig),
                disabled=not bool(scen_sig),
                key="comb_pdf_include_ab",
            )

        pdf_sig = (
            round(float(sim_res.kpis.annual_consumption_kwh), 1),
            round(float(sim_res.kpis.new_grid_peak_kw), 2),
            round(float(cfg.grid_limit_kw), 2),
            bool(cfg.enable_solar),
            bool(cfg.enable_battery),
            bool(cfg.enable_generator),
            round(float(getattr(fk, "total_capex_eur", 0.0)), 2) if fk is not None else None,
            round(float(getattr(fk, "annual_savings_eur", 0.0)), 2) if fk is not None else None,
            round(float(getattr(fk, "tco_15y_savings_eur", 0.0)), 2) if fk is not None else None,
            getattr(fk, "currency_code", None) if fk is not None else None,
            scen_sig if include_ab else (),
            site_name.strip(),
            bool(include_charts),
        )
        if st.session_state.get("comb_cached_pdf_sig") != pdf_sig:
            st.session_state.pop("comb_cached_pdf_bytes", None)
            st.session_state["comb_cached_pdf_sig"] = pdf_sig

        with c_btn:
            st.write("")
            if "comb_cached_pdf_bytes" not in st.session_state:
                if st.button(
                    "Prepare Feasibility PDF",
                    icon=":material/picture_as_pdf:",
                    use_container_width=True,
                    key="comb_btn_prep_pdf",
                ):
                    try:
                        with st.spinner("Rendering DRACBV Feasibility PDF..."):
                            opts = PdfReportOptions(
                                site_name=(site_name or site_default).strip(),
                                include_charts=bool(include_charts),
                                include_15y_cashflow=True,
                                include_scenario_comparison=bool(include_ab),
                            )
                            st.session_state["comb_cached_pdf_bytes"] = build_combined_system_pdf_bytes(
                                sim_res=sim_res,
                                saved_scenarios=saved_scenarios if isinstance(saved_scenarios, dict) else None,
                                options=opts,
                            )
                    except (ImportError, OSError, RuntimeError) as exc:
                        st.error(f"PDF export unavailable: {exc}")
            if "comb_cached_pdf_bytes" in st.session_state:
                st.download_button(
                    label="Download Feasibility PDF",
                    data=st.session_state["comb_cached_pdf_bytes"],
                    file_name="DRACBV_Feasibility_Study.pdf",
                    mime="application/pdf",
                    icon=":material/download:",
                    use_container_width=True,
                    type="primary",
                    key="comb_btn_dl_pdf",
                )
