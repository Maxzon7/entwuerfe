"""
========================================================================================
CSV Load Profile Inspector View (current_model/ui/tab1_consumption/csv_inspector/view.py)
========================================================================================

Description:
------------
Orchestrates the CSV Load Profile Inspector component:
  - Multi-file uploader and demo data generator
  - Preview expander with skiprows control
  - Auto-column mapping form and date-format toggle
  - KPI calculation and metric cards
  - Compact grid capacity limit setting
  - Interactive Plotly chart with rangeslider and grid limit line
  - Overload peak, duration, and energy violation analysis
"""

import io
import os
import zipfile
import re
import datetime
from typing import List, Tuple, Any, Optional
import streamlit as st
import pandas as pd
import numpy as np

try:
    from current_model.core.csv_parser import read_raw_content, parse_csv_content, parse_csv_preview, detect_suggested_columns, generate_sample_demo_csv
    from current_model.core.load_processor import process_load_profile_data
    from current_model.core.metrics_engine import compute_load_profile_kpis
    from current_model.ui.common.cards import render_kpi_card
    from current_model.ui.common.session_utils import detect_load_profile_gaps
except ImportError:
    from core.csv_parser import read_raw_content, parse_csv_content, parse_csv_preview, detect_suggested_columns, generate_sample_demo_csv
    from core.load_processor import process_load_profile_data
    from core.metrics_engine import compute_load_profile_kpis
    from ui.common.cards import render_kpi_card
    from ui.common.session_utils import detect_load_profile_gaps

try:
    from ui_sandbox.Currentsituation_sandbox.consumption.csv_inspector.charts import (
        create_csv_inspector_figure,
        create_monthly_load_breakdown_figure,
        create_365d_baseline_figure,
    )
    from ui_sandbox.Currentsituation_sandbox.consumption.csv_inspector.forms import render_csv_uploader_section
except ImportError:
    try:
        from current_model.ui_sandbox.Currentsituation_sandbox.consumption.csv_inspector.charts import (
            create_csv_inspector_figure,
            create_monthly_load_breakdown_figure,
            create_365d_baseline_figure,
        )
        from current_model.ui_sandbox.Currentsituation_sandbox.consumption.csv_inspector.forms import render_csv_uploader_section
    except ImportError:
        try:
            from consumption.csv_inspector.charts import (
                create_csv_inspector_figure,
                create_monthly_load_breakdown_figure,
                create_365d_baseline_figure,
            )
            from consumption.csv_inspector.forms import render_csv_uploader_section
        except ImportError:
            from current_model.ui.tab1_consumption.csv_inspector.charts import (
                create_csv_inspector_figure,
                create_monthly_load_breakdown_figure,
                create_365d_baseline_figure,
            )
            from current_model.ui.tab1_consumption.csv_inspector.forms import render_csv_uploader_section


def compute_one_year_trim_dates(
    min_date: datetime.date,
    max_date: datetime.date,
) -> Tuple[datetime.date, datetime.date]:
    """Returns an exact 365-day `(start_date, end_date)` window anchored at the dataset end date."""
    if max_date < min_date:
        return min_date, min_date
    return max(min_date, max_date - datetime.timedelta(days=364)), max_date


def _get_parsed_raw_csv_cached(
    key_prefix: str,
    file_name: str,
    raw_csv_text: str,
    skip_rows: int,
) -> dict:
    """Caches lightweight CSV preview parsing, column auto-detection, and min/max date bounds."""
    cache_key = f"{key_prefix}_parsed_raw_{file_name}"
    text_sig = (len(raw_csv_text), raw_csv_text[:128], raw_csv_text[-128:])
    cached = st.session_state.get(cache_key)
    if (
        isinstance(cached, dict)
        and cached.get("skip_rows") == int(skip_rows)
        and cached.get("text_sig") == text_sig
    ):
        return cached

    df_preview, df_last, approx_rows = parse_csv_preview(raw_csv_text, skiprows=int(skip_rows), preview_rows=50)
    cols = list(df_preview.columns)
    suggested_time, suggested_power, suggested_unit = detect_suggested_columns(df_preview)

    sample_raw_str = ""
    default_dayfirst = True
    if suggested_time:
        time_cols_present = [c for c in suggested_time if c in cols]
        if len(time_cols_present) == 1:
            non_na = df_preview[time_cols_present[0]].dropna()
            sample_raw_str = str(non_na.iloc[0]) if not non_na.empty else ""
        elif len(time_cols_present) > 1:
            sample_raw_str = " ".join(
                [str(df_preview[c].dropna().iloc[0]) for c in time_cols_present if not df_preview[c].dropna().empty]
            )
        starts_with_year = bool(re.match(r"^\s*\d{4}[./-]", sample_raw_str))
        default_dayfirst = not starts_with_year

    preview_min_date = None
    preview_max_date = None
    if suggested_time and suggested_power:
        try:
            init_t_cols = [c for c in suggested_time if c in cols]
            init_p_cols = [c for c in suggested_power if c in cols]
            if init_t_cols and init_p_cols:
                df_bounds_src = (
                    pd.concat([df_preview, df_last], ignore_index=True)
                    if df_last is not None and not df_last.empty
                    else df_preview
                )
                df_bounds = process_load_profile_data(
                    df_raw=df_bounds_src,
                    selected_time_cols=init_t_cols,
                    selected_power_cols=init_p_cols,
                    selected_unit=suggested_unit,
                    max_rows=len(df_bounds_src),
                    dayfirst=default_dayfirst,
                )
                if not df_bounds.empty and "timestamp" in df_bounds.columns:
                    preview_min_date = df_bounds["timestamp"].min().date()
                    preview_max_date = df_bounds["timestamp"].max().date()
        except Exception:
            pass

    bundle = {
        "skip_rows": int(skip_rows),
        "text_sig": text_sig,
        "df_raw": df_preview,
        "approx_rows": int(approx_rows),
        "cols": cols,
        "suggested_time": suggested_time,
        "suggested_power": suggested_power,
        "suggested_unit": suggested_unit,
        "sample_raw_str": sample_raw_str,
        "default_dayfirst": default_dayfirst,
        "preview_min_date": preview_min_date,
        "preview_max_date": preview_max_date,
    }
    st.session_state[cache_key] = bundle
    return bundle


@st.fragment
def _render_csv_header_preview_fragment(key_prefix: str, file_name: str, raw_csv_text: str) -> None:
    """Isolates CSV header preview & skip-row changes inside a fragment."""
    with st.expander(":material/search: **Raw File Preview**", expanded=False):
        skip_key = f"{key_prefix}_skip_{file_name}"
        prev_skip_key = f"{key_prefix}_prev_skip_{file_name}"
        if prev_skip_key not in st.session_state:
            st.session_state[prev_skip_key] = int(st.session_state.get(skip_key, 0))

        skip_header_rows = st.number_input(
            "Skip Header Rows:",
            min_value=0,
            max_value=50,
            value=int(st.session_state.get(skip_key, 0)),
            step=1,
            key=skip_key,
        )
        bundle = _get_parsed_raw_csv_cached(
            key_prefix=key_prefix,
            file_name=file_name,
            raw_csv_text=raw_csv_text,
            skip_rows=int(skip_header_rows),
        )
        df_raw = bundle["df_raw"]
        approx_rows = int(bundle.get("approx_rows", len(df_raw)))
        st.markdown(f"**Rows:** `~{approx_rows:,}` | **Columns:** `{len(df_raw.columns)}`")
        st.dataframe(df_raw.head(15), use_container_width=True, height=200)

        if int(skip_header_rows) != int(st.session_state.get(prev_skip_key, 0)):
            st.session_state[prev_skip_key] = int(skip_header_rows)
            st.rerun(scope="app")


def _resolve_preview_grid_limit_controls(
    kpis: Any,
    toggle_key: str,
    limit_key: str,
) -> Tuple[bool, Optional[float]]:
    """
    Renders the Grid Capacity Limit toggle and resolves the active limit (kW):
      - When running inside Combined_sandbox (`comb_system_cfg` in session_state), reuses the
        top-level Overview Bar `grid_limit_kw` directly without rendering a duplicate input.
      - Otherwise (standalone Currentsituation_sandbox), falls back to a local number input.
    """
    comb_sys = st.session_state.get("comb_system_cfg")
    has_top_limit = comb_sys is not None and hasattr(comb_sys, "grid_limit_kw")

    g_col1, g_col2 = st.columns([1, 1])
    with g_col1:
        enable_grid_limit = st.toggle(
            "Enable Grid Capacity Limit",
            value=False,
            help=(
                "Analyze overload violations against the Grid Limit (kW) configured in the top Overview Bar."
                if has_top_limit
                else "Define a maximum grid connection capacity limit and analyze overload violations."
            ),
            key=toggle_key,
        )
    with g_col2:
        if enable_grid_limit and has_top_limit:
            grid_limit_kw: Optional[float] = float(comb_sys.grid_limit_kw)
            st.caption(f":material/bolt: Using Overview Bar Grid Limit: **{grid_limit_kw:,.1f} kW**")
        elif enable_grid_limit:
            grid_limit_kw = st.number_input(
                "Max Grid Capacity Limit (kW):",
                min_value=5.0,
                max_value=5000.0,
                value=float(np.round(kpis.peak_kw * 0.8, 0)),
                step=5.0,
                key=limit_key,
            )
        else:
            grid_limit_kw = None
    return enable_grid_limit, grid_limit_kw


@st.fragment
def _render_csv_preview_and_limit_fragment(
    key_prefix: str,
    file_name: str,
    df_clean: pd.DataFrame,
    kpis: Any,
    selected_power_cols: List[str],
) -> None:
    """Isolates preview grid-limit toggles, visible Load Profile chart, and collapsible references in a fragment."""
    enable_grid_limit, grid_limit_kw = _resolve_preview_grid_limit_controls(
        kpis=kpis,
        toggle_key=f"{key_prefix}_grid_toggle_{file_name}",
        limit_key=f"{key_prefix}_limit_val_{file_name}",
    )

    plot_pwr_cols = [c for c in selected_power_cols if c in df_clean.columns and c != "Total_Demand_kW"]
    if not plot_pwr_cols:
        plot_pwr_cols = ["Total_Demand_kW"]

    st.subheader("4. Load Profile Chart")
    fig_cache_key = f"{key_prefix}_preview_fig_cache_{file_name}"
    fig_sig = (
        file_name,
        len(df_clean),
        tuple(plot_pwr_cols),
        grid_limit_kw,
        round(float(kpis.peak_kw), 2),
        round(float(kpis.total_kwh), 2),
    )
    cached_fig_entry = st.session_state.get(fig_cache_key)
    if isinstance(cached_fig_entry, tuple) and len(cached_fig_entry) == 2 and cached_fig_entry[0] == fig_sig:
        fig = cached_fig_entry[1]
    else:
        fig = create_csv_inspector_figure(
            df_clean=df_clean,
            file_name=file_name,
            selected_power_cols=plot_pwr_cols,
            total_col="Total_Demand_kW",
            peak_kw=kpis.peak_kw,
            grid_limit_kw=grid_limit_kw,
        )
        st.session_state[fig_cache_key] = (fig_sig, fig)
    st.plotly_chart(
        fig,
        use_container_width=True,
        config={"scrollZoom": False, "displayModeBar": "hover", "responsive": True},
    )

    if enable_grid_limit and grid_limit_kw:
        series = df_clean["Total_Demand_kW"]
        overload_diff = (series - grid_limit_kw).clip(lower=0.0)
        overload_peak_kw = float(overload_diff.max())
        overload_hours = float((series > grid_limit_kw).sum() * 0.25)
        overload_kwh = float(overload_diff.sum() * 0.25)
        has_violation = overload_peak_kw > 0.0

        st.markdown("#### :material/warning: Grid Limit Exceedances")
        o_col1, o_col2, o_col3 = st.columns(3)

        with o_col1:
            status_style = "alert" if has_violation else "ok"
            status_title = "Grid Overload Peak" if has_violation else "Grid Status"
            val_str = f"+{overload_peak_kw:.1f} kW" if has_violation else "Within Limit"
            render_kpi_card(status_title, val_str, f"Max Limit: {grid_limit_kw:.1f} kW", status=status_style)

        with o_col2:
            render_kpi_card("Overload Duration", f"{overload_hours:.2f} hrs", f"{int(overload_hours * 4)} intervals (15-min)")

        with o_col3:
            render_kpi_card("Overload Energy", f"{overload_kwh:.1f} kWh", "Excess Energy over Limit")

    _render_annual_calculation_profile_section(
        df_clean=df_clean,
        total_col="Total_Demand_kW",
        kpis=kpis,
        file_name=file_name,
        key_prefix=key_prefix,
    )

    with st.expander(":material/table_chart: Data Table", expanded=False):
        if st.checkbox("Display Full Data Table", value=False, key=f"{key_prefix}_show_tbl_{file_name}"):
            st.dataframe(df_clean, use_container_width=True, height=220)


def render_csv_inspector(key_prefix: str = "csv_inspector") -> None:
    """
    Renders the interactive CSV Load Profile Inspector component.
    """
    uploaded_files, is_demo = render_csv_uploader_section(key_prefix=key_prefix)

    files_to_process: List[Tuple[str, str]] = []
    if uploaded_files:
        st.session_state[f"{key_prefix}_demo_loaded"] = False
        upload_sig = tuple(
            (
                getattr(f, "name", "file.csv"),
                getattr(f, "size", 0),
                getattr(f, "file_id", None),
            )
            for f in uploaded_files
        )
        cached_sig = st.session_state.get(f"{key_prefix}_upload_sig")
        cached_files = st.session_state.get(f"{key_prefix}_cached_files")
        if cached_sig == upload_sig and isinstance(cached_files, list) and cached_files:
            files_to_process = cached_files
        else:
            for f in uploaded_files:
                fname = getattr(f, "name", "file.csv")
                if fname.lower().endswith(".zip"):
                    try:
                        with zipfile.ZipFile(io.BytesIO(f.getvalue())) as z:
                            for member in z.namelist():
                                if member.lower().endswith((".csv", ".txt")) and not member.startswith("__MACOSX"):
                                    try:
                                        raw_bytes = z.read(member)
                                        # Decode using common encodings
                                        content = None
                                        for enc in ["utf-8", "utf-8-sig", "latin1", "cp1252"]:
                                            try:
                                                content = raw_bytes.decode(enc)
                                                break
                                            except Exception:
                                                continue
                                        if content:
                                            base_member = os.path.basename(member)
                                            files_to_process.append((base_member or member, content))
                                    except Exception:
                                        continue
                    except Exception as e:
                        st.error(f"Error extracting ZIP archive {fname}: {e}")
                else:
                    try:
                        content = read_raw_content(f)
                        files_to_process.append((fname, content))
                    except Exception as e:
                        st.error(f"Error reading {fname}: {e}")
            if files_to_process:
                st.session_state[f"{key_prefix}_cached_files"] = files_to_process
                st.session_state[f"{key_prefix}_upload_sig"] = upload_sig
    elif is_demo:
        demo_name, demo_content = generate_sample_demo_csv(days=365)
        files_to_process = [(demo_name, demo_content)]
        st.session_state[f"{key_prefix}_cached_files"] = files_to_process
    elif f"{key_prefix}_cached_files" in st.session_state and st.session_state[f"{key_prefix}_cached_files"]:
        files_to_process = st.session_state[f"{key_prefix}_cached_files"]

    if not files_to_process:
        if (
            "active_csv_df" in st.session_state
            and isinstance(st.session_state["active_csv_df"], pd.DataFrame)
            and not st.session_state["active_csv_df"].empty
        ):
            _render_restored_csv_inspector(key_prefix=key_prefix)
            return

        st.info("Upload a CSV file above or click **'Load 15-Min Demo CSV'** to begin inspecting meter data.")
        return

    # Inform user if dataset was restored from active session
    if not uploaded_files and not is_demo and files_to_process:
        fnames = ", ".join([f[0] for f in files_to_process])
        st.caption(f":material/check_circle: Active Dataset: **{fnames}** (Retained from active session)")

    needs_app_rerun = False
    for file_name, raw_csv_text in files_to_process:
        pending_dates = st.session_state.pop(f"{key_prefix}_pending_dates_{file_name}", None)
        if isinstance(pending_dates, dict):
            for dk, dv in pending_dates.items():
                st.session_state[dk] = dv
        st.caption(f"Active Dataset: **{file_name}**")

        _render_csv_header_preview_fragment(
            key_prefix=key_prefix,
            file_name=file_name,
            raw_csv_text=raw_csv_text,
        )

        current_skip = int(st.session_state.get(f"{key_prefix}_skip_{file_name}", 0))
        raw_bundle = _get_parsed_raw_csv_cached(
            key_prefix=key_prefix,
            file_name=file_name,
            raw_csv_text=raw_csv_text,
            skip_rows=current_skip,
        )
        df_raw = raw_bundle["df_raw"]
        cols = raw_bundle["cols"]
        suggested_time = raw_bundle["suggested_time"]
        suggested_power = raw_bundle["suggested_power"]
        suggested_unit = raw_bundle["suggested_unit"]
        sample_raw_str = raw_bundle["sample_raw_str"]
        default_dayfirst = raw_bundle["default_dayfirst"]

        # Check if full raw parsed data exists in session state
        raw_cache_key = f"{key_prefix}_raw_df_{file_name}"
        raw_meta_key = f"{key_prefix}_raw_df_meta_{file_name}"
        calc_cache_key = f"{key_prefix}_calc_data_{file_name}"
        force_recalc_key = f"{key_prefix}_force_recalc_{file_name}"
        cur_raw_sig = (current_skip, raw_bundle.get("text_sig"))

        initial_min_date = raw_bundle.get("preview_min_date")
        initial_max_date = raw_bundle.get("preview_max_date")

        if raw_cache_key in st.session_state and isinstance(st.session_state[raw_cache_key], pd.DataFrame):
            df_cached_full = st.session_state[raw_cache_key]
            if not df_cached_full.empty and "timestamp" in df_cached_full.columns:
                initial_min_date = df_cached_full["timestamp"].min().date()
                initial_max_date = df_cached_full["timestamp"].max().date()

        if initial_min_date is None or initial_max_date is None:
            initial_min_date = datetime.date(2025, 1, 1)
            approx_rows = int(raw_bundle.get("approx_rows", len(df_raw)))
            default_span_sec = max(0, (approx_rows - 1) * 900)
            initial_max_date = (
                datetime.datetime.combine(initial_min_date, datetime.time(0, 0))
                + datetime.timedelta(seconds=default_span_sec)
            ).date()


        with st.form(key=f"{key_prefix}_form_{file_name}"):
            st.subheader("2. Select Columns & Units")
            map_col1, map_col2, map_col3 = st.columns([4, 4, 3])

            with map_col1:
                selected_time_cols = st.multiselect(
                    ":material/calendar_today: Timestamp Column(s):",
                    options=cols,
                    default=[c for c in suggested_time if c in cols],
                    key=f"{key_prefix}_time_{file_name}"
                )

            with map_col2:
                selected_power_cols = st.multiselect(
                    ":material/bolt: Power / Meter Column(s):",
                    options=cols,
                    default=[c for c in suggested_power if c in cols],
                    key=f"{key_prefix}_pwr_{file_name}"
                )

            with map_col3:
                unit_options = [
                    "kWh (15-min interval) → kW",
                    "kW (Active Power - Direct)",
                    "W (Watt) → kW",
                    "kWh (Hourly interval) → kW"
                ]
                unit_idx = unit_options.index(suggested_unit) if suggested_unit in unit_options else 0
                selected_unit = st.selectbox(
                    ":material/tune: Unit Conversion:",
                    options=unit_options,
                    index=unit_idx,
                    key=f"{key_prefix}_unit_{file_name}"
                )

            date_opt_col1, date_opt_col2 = st.columns([5, 6])
            with date_opt_col1:
                dayfirst_choice = st.toggle(
                    ":material/sync: **Day-First Date Format (DD.MM)**",
                    value=default_dayfirst,
                    key=f"{key_prefix}_dayfirst_{file_name}"
                )

            with date_opt_col2:
                if sample_raw_str:
                    try:
                        parsed_sample = pd.to_datetime(sample_raw_str, dayfirst=dayfirst_choice, errors="coerce")
                        if pd.notnull(parsed_sample):
                            st.caption(f":material/event: Preview: `{sample_raw_str}` -> **{parsed_sample.strftime('%d %b %Y %H:%M')}**")
                    except Exception:
                        pass

            st.subheader("3. Date Filter")
            st.caption("Optionally limit the uploaded data to a specific date range.")
            
            f_col1, f_col2 = st.columns(2)
            with f_col1:
                start_date = st.date_input(
                    ":material/calendar_today: Start Date (inclusive):",
                    value=initial_min_date,
                    format="DD.MM.YYYY",
                    key=f"{key_prefix}_start_date_{file_name}"
                )
            with f_col2:
                end_date = st.date_input(
                    ":material/calendar_today: End Date (inclusive):",
                    value=initial_max_date,
                    format="DD.MM.YYYY",
                    key=f"{key_prefix}_end_date_{file_name}"
                )

            submit_calc = st.form_submit_button("Calculate Load Profile & Metrics", icon=":material/calculate:", type="primary", use_container_width=True)

        is_demo_active = bool(is_demo or st.session_state.get(f"{key_prefix}_demo_loaded"))
        force_recalc = bool(st.session_state.pop(force_recalc_key, False))
        if submit_calc or force_recalc or (is_demo_active and calc_cache_key not in st.session_state):
            if not selected_power_cols:
                st.warning("Please select at least one power column.")
                continue

            if start_date and end_date and start_date > end_date:
                st.error("Start date cannot be after end date. Please adjust the selected dates.")
                continue

            try:
                has_explicit_time = bool(selected_time_cols)
                if has_explicit_time:
                    req_meta = (
                        cur_raw_sig,
                        tuple(selected_time_cols),
                        tuple(selected_power_cols),
                        selected_unit,
                        bool(dayfirst_choice),
                    )
                    if (
                        st.session_state.get(raw_meta_key) == req_meta
                        and isinstance(st.session_state.get(raw_cache_key), pd.DataFrame)
                        and not st.session_state[raw_cache_key].empty
                    ):
                        df_full = st.session_state[raw_cache_key]
                    else:
                        needed_cols = list(dict.fromkeys(list(selected_time_cols) + list(selected_power_cols)))
                        df_full_raw = parse_csv_content(
                            raw_csv_text,
                            skiprows=current_skip,
                            usecols=needed_cols if needed_cols else None,
                        )
                        df_full = process_load_profile_data(
                            df_raw=df_full_raw,
                            selected_time_cols=selected_time_cols,
                            selected_power_cols=selected_power_cols,
                            selected_unit=selected_unit,
                            max_rows=len(df_full_raw),
                            dayfirst=dayfirst_choice
                        )
                        st.session_state[raw_cache_key] = df_full
                        st.session_state[raw_meta_key] = req_meta
                    min_full = df_full["timestamp"].min().date()
                    max_full = df_full["timestamp"].max().date()
                    if start_date and end_date:
                        mask = (df_full["timestamp"].dt.date >= start_date) & (df_full["timestamp"].dt.date <= end_date)
                        df_clean = df_full.loc[mask].reset_index(drop=True)
                    else:
                        df_clean = df_full
                else:
                    df_synth = parse_csv_content(
                        raw_csv_text,
                        skiprows=current_skip,
                        usecols=list(dict.fromkeys(list(selected_power_cols))) if selected_power_cols else None,
                    )
                    eff_start = start_date or datetime.date(2025, 1, 1)
                    n_rows_s = len(df_synth)
                    default_end = (
                        datetime.datetime.combine(eff_start, datetime.time(0, 0))
                        + datetime.timedelta(seconds=max(0, n_rows_s - 1) * 900)
                    ).date()
                    if end_date and end_date != default_end and n_rows_s > 1:
                        ts_synth = pd.date_range(
                            start=pd.Timestamp(eff_start),
                            end=pd.Timestamp(datetime.datetime.combine(end_date, datetime.time(23, 45))),
                            periods=n_rows_s,
                        )
                    else:
                        ts_synth = pd.date_range(start=pd.Timestamp(eff_start), periods=n_rows_s, freq="15min")
                    df_synth["_synth_timestamp"] = ts_synth
                    df_full = process_load_profile_data(
                        df_raw=df_synth,
                        selected_time_cols=["_synth_timestamp"],
                        selected_power_cols=selected_power_cols,
                        selected_unit=selected_unit,
                        max_rows=n_rows_s,
                        dayfirst=False,
                    )
                    st.session_state[raw_cache_key] = df_full
                    min_full = df_full["timestamp"].min().date()
                    max_full = df_full["timestamp"].max().date()
                    df_clean = df_full

                if df_clean.empty:
                    st.warning(f"No data points found for the selected date range ({start_date.strftime('%d.%m.%Y')} - {end_date.strftime('%d.%m.%Y')}).")
                    continue

                kpis = compute_load_profile_kpis(df_clean, power_col="Total_Demand_kW")
                detected_gaps = detect_load_profile_gaps(df_clean, max_gap_hours=max(1.0, kpis.hours_per_step * 3))
                is_filtered = (start_date > min_full) or (end_date < max_full) if start_date and end_date else False

                # Explicitly register current active CSV dataset for downstream tabs
                st.session_state["active_csv_df"] = df_clean
                range_suffix = f" [{start_date.strftime('%d.%m.%Y')} - {end_date.strftime('%d.%m.%Y')}]" if is_filtered else ""
                st.session_state["active_csv_filename"] = f"{file_name}{range_suffix}"
                st.session_state["tab1_active_source"] = "csv"

                # Automatically normalize for 2025 Status Quo Accounting Pipeline & Combined Sandbox
                prev_ls = st.session_state.get("active_load_series_2025")
                prev_fp = (
                    (
                        len(prev_ls.power_kw),
                        round(float(prev_ls.total_energy_kwh), 2),
                        round(float(prev_ls.peak_demand_kw), 2),
                    )
                    if prev_ls is not None and hasattr(prev_ls, "power_kw")
                    else None
                )
                load_2025 = None
                try:
                    try:
                        from ui_sandbox.Currentsituation_sandbox.engine.consumption_pipeline import normalize_load_profile_2025
                    except ImportError:
                        try:
                            from engine.consumption_pipeline import normalize_load_profile_2025
                        except ImportError:
                            try:
                                from current_model.ui_sandbox.Currentsituation_sandbox.engine.consumption_pipeline import normalize_load_profile_2025
                            except ImportError:
                                from ui_sandbox.status_quo_2025.consumption_pipeline import normalize_load_profile_2025
                    p_col = "Total_Demand_kW" if "Total_Demand_kW" in df_clean.columns else (selected_power_cols[0] if selected_power_cols else df_clean.columns[1])
                    t_col = "timestamp" if "timestamp" in df_clean.columns else None
                    load_2025, _ = normalize_load_profile_2025(
                        raw_df=df_clean,
                        power_col=p_col,
                        time_col=t_col if has_explicit_time else None,
                        override_start_date=start_date,
                        override_end_date=end_date,
                    )
                    st.session_state["active_load_series_2025"] = load_2025
                    st.session_state["comb_active_load_series"] = load_2025
                    new_fp = (
                        len(load_2025.power_kw),
                        round(float(load_2025.total_energy_kwh), 2),
                        round(float(load_2025.peak_demand_kw), 2),
                    )
                    if submit_calc or new_fp != prev_fp:
                        needs_app_rerun = True
                except Exception:
                    if submit_calc:
                        needs_app_rerun = True

                st.session_state[calc_cache_key] = {
                    "df_clean": df_clean,
                    "df_full": df_full,
                    "kpis": kpis,
                    "detected_gaps": detected_gaps,
                    "selected_power_cols": selected_power_cols,
                    "start_date": start_date,
                    "end_date": end_date,
                    "is_filtered": is_filtered,
                    "min_full": min_full,
                    "max_full": max_full,
                    "load_series_2025": load_2025,
                }

                if "project_container" in st.session_state and getattr(st.session_state["project_container"], "base_scenario", None):
                    st.session_state["project_container"].base_scenario.load_source_type = "csv"
                    st.session_state["project_container"].base_scenario.csv_filename = f"{file_name}{range_suffix}"
            except Exception as err:
                st.error(f"Timestamp / Data Processing Error: {err}")
                continue

        cached = st.session_state.get(calc_cache_key)
        if not cached:
            st.info(
                ":material/tune: Confirm your **Timestamp Column(s)**, **Power / Meter Column(s)**, **Unit Conversion**, "
                "and **Date Filter** above, then click **Calculate Load Profile & Metrics** to load and analyze the dataset."
            )
            continue
        if cached:
            df_clean = cached["df_clean"]
            df_full = cached.get("df_full", df_clean)
            kpis = cached["kpis"]
            selected_power_cols = cached["selected_power_cols"]
            is_filtered = cached.get("is_filtered", False)
            c_start = cached.get("start_date")
            c_end = cached.get("end_date")
            min_full = cached.get("min_full")
            max_full = cached.get("max_full")

            # Ensure active dataset pointer is always synced with currently rendered file
            st.session_state["active_csv_df"] = df_clean
            range_suffix = f" [{c_start.strftime('%d.%m.%Y')} - {c_end.strftime('%d.%m.%Y')}]" if is_filtered and c_start and c_end else ""
            st.session_state["active_csv_filename"] = f"{file_name}{range_suffix}"
            st.session_state["tab1_active_source"] = "csv"
            cached_ls = cached.get("load_series_2025")
            if cached_ls is not None and hasattr(cached_ls, "power_kw"):
                cur_ls = st.session_state.get("active_load_series_2025")
                cur_fp = (
                    (len(cur_ls.power_kw), round(float(cur_ls.total_energy_kwh), 2), round(float(cur_ls.peak_demand_kw), 2))
                    if cur_ls is not None and hasattr(cur_ls, "power_kw")
                    else None
                )
                cached_fp = (
                    len(cached_ls.power_kw),
                    round(float(cached_ls.total_energy_kwh), 2),
                    round(float(cached_ls.peak_demand_kw), 2),
                )
                if cur_fp != cached_fp or st.session_state.get("comb_active_load_series") is not cached_ls:
                    st.session_state["active_load_series_2025"] = cached_ls
                    st.session_state["comb_active_load_series"] = cached_ls
                    if cur_fp != cached_fp:
                        needs_app_rerun = True
            if "project_container" in st.session_state and getattr(st.session_state["project_container"], "base_scenario", None):
                st.session_state["project_container"].base_scenario.load_source_type = "csv"
                st.session_state["project_container"].base_scenario.csv_filename = f"{file_name}{range_suffix}"

            # Status Badges and Data Integrity Warnings
            if is_filtered and c_start and c_end:
                st.info(
                    f":material/filter_alt: **Active Filter Applied:** {c_start.strftime('%d.%m.%Y')} to {c_end.strftime('%d.%m.%Y')} "
                    f"| **{len(df_clean):,}** of {len(df_full):,} data points active "
                    f"({(len(df_clean)/len(df_full)*100.0):.1f}% of total data, {kpis.duration_days:.0f} days)"
                )
            elif min_full and max_full:
                st.caption(
                    f":material/date_range: **Full Dataset Range:** {min_full.strftime('%d.%m.%Y')} to {max_full.strftime('%d.%m.%Y')} "
                    f"| **{len(df_clean):,} Data Points** ({kpis.duration_days:.0f} days)"
                )

            # 1. Multi-Year Duration & Wrapping Notice (> 365 Days)
            cal_days = float(getattr(kpis, "duration_days", 0.0) or 0.0)
            if min_full and max_full:
                actual_cal_span = (c_end - c_start).days if (c_start and c_end) else (max_full - min_full).days
            else:
                actual_cal_span = int(cal_days)

            if actual_cal_span > 366:
                c_my_info, c_my_btn = st.columns([3.0, 1.3])
                with c_my_info:
                    st.info(
                        f":material/history: **Multi-Year Timeseries Detected ({actual_cal_span} calendar days):** "
                        f"You can evaluate the full span or trim cleanly to a single 365-day year for standard 15-year financial modeling.",
                        icon=":material/info:"
                    )
                with c_my_btn:
                    st.write("")
                    if min_full and max_full and st.button(
                        "Switch to 1 Full Year (365 Days)",
                        icon=":material/event_repeat:",
                        type="primary",
                        use_container_width=True,
                        key=f"{key_prefix}_trim_1y_btn_{file_name}",
                    ):
                        trim_s, trim_e = compute_one_year_trim_dates(min_full, max_full)
                        st.session_state[f"{key_prefix}_pending_dates_{file_name}"] = {
                            f"{key_prefix}_start_date_{file_name}": trim_s,
                            f"{key_prefix}_end_date_{file_name}": trim_e,
                        }
                        st.session_state[force_recalc_key] = True
                        st.session_state.pop(calc_cache_key, None)
                        st.rerun()

            # 2. Data Discontinuity / Gap Detection Warning (Cached)
            detected_gaps = cached.get("detected_gaps")
            if detected_gaps is None:
                detected_gaps = detect_load_profile_gaps(df_clean, max_gap_hours=max(1.0, kpis.hours_per_step * 3))
                cached["detected_gaps"] = detected_gaps
            if detected_gaps:
                gap_desc = ", ".join([f"{g['start_str']} to {g['end_str']} ({g['duration_days']:.1f} days)" for g in detected_gaps[:3]])
                if len(detected_gaps) > 3:
                    gap_desc += f" and {len(detected_gaps) - 3} further intervals"
                st.warning(
                    f":material/warning: **Data Gaps Detected:** {len(detected_gaps)} measurement interruption(s) found "
                    f"({gap_desc}). Missing intervals are displayed as breaks in the time series chart without artificial interpolation. "
                    f"BESS and coupled dispatch engines will automatically neutralise these periods to protect simulation integrity.",
                    icon=":material/warning:"
                )


            st.subheader("3. Energy Summary")
            k1, k2, k3, k4 = st.columns(4)
            with k1:
                render_kpi_card("Peak Demand (P_max)", f"{kpis.peak_kw:,.1f} kW", "Maximum measured power")
            with k2:
                render_kpi_card("Total Energy", f"{kpis.total_kwh:,.0f} kWh", f"Across {kpis.duration_days:.0f} days")
            with k3:
                render_kpi_card("Average Power", f"{kpis.avg_kw:,.1f} kW", "Average continuous load")
            with k4:
                render_kpi_card("Data Points", f"{kpis.data_points_count:,}", f"Interval: {kpis.hours_per_step*60:.0f} min")

            _render_csv_preview_and_limit_fragment(
                key_prefix=key_prefix,
                file_name=file_name,
                df_clean=df_clean,
                kpis=kpis,
                selected_power_cols=selected_power_cols,
            )

    if needs_app_rerun:
        st.rerun()


@st.fragment
def _render_restored_inspection_controls_fragment(
    df_clean: pd.DataFrame,
    file_name: str,
    total_col: str,
    kpis: Any,
    key_prefix: str,
) -> None:
    """Isolates restored profile Grid Capacity Limit controls, visible Load Profile chart, and compact references."""
    enable_grid_limit, grid_limit_kw = _resolve_preview_grid_limit_controls(
        kpis=kpis,
        toggle_key=f"{key_prefix}_restored_grid_toggle",
        limit_key=f"{key_prefix}_restored_limit_val",
    )

    other_cols = [c for c in df_clean.columns if c not in ["timestamp", total_col] and pd.api.types.is_numeric_dtype(df_clean[c])]
    plot_pwr_cols = other_cols if other_cols else [total_col]

    st.subheader("3. Load Profile Chart")
    fig_sig = (file_name, len(df_clean), tuple(df_clean.columns), grid_limit_kw)
    restored_fig_cache = st.session_state.get("comb_tab1_restored_fig_cache")
    if isinstance(restored_fig_cache, tuple) and len(restored_fig_cache) == 2 and restored_fig_cache[0] == fig_sig:
        fig = restored_fig_cache[1]
    else:
        fig = create_csv_inspector_figure(
            df_clean=df_clean,
            file_name=file_name,
            selected_power_cols=plot_pwr_cols,
            total_col=total_col,
            peak_kw=kpis.peak_kw,
            grid_limit_kw=grid_limit_kw,
        )
    st.plotly_chart(
        fig,
        use_container_width=True,
        config={"scrollZoom": False, "displayModeBar": "hover", "responsive": True},
    )

    if enable_grid_limit and grid_limit_kw:
        series = df_clean[total_col]
        overload_diff = (series - grid_limit_kw).clip(lower=0.0)
        overload_peak_kw = float(overload_diff.max())
        overload_hours = float((series > grid_limit_kw).sum() * 0.25)
        overload_kwh = float(overload_diff.sum() * 0.25)
        has_violation = overload_peak_kw > 0.0

        st.markdown("#### :material/warning: Grid Limit Exceedances")
        o_col1, o_col2, o_col3 = st.columns(3)
        with o_col1:
            status_style = "alert" if has_violation else "ok"
            status_title = "Grid Overload Peak" if has_violation else "Grid Status"
            val_str = f"+{overload_peak_kw:.1f} kW" if has_violation else "Within Limit"
            render_kpi_card(status_title, val_str, f"Max Limit: {grid_limit_kw:.1f} kW", status=status_style)
        with o_col2:
            render_kpi_card("Overload Duration", f"{overload_hours:.2f} hrs", f"{int(overload_hours * 4)} intervals (15-min)")
        with o_col3:
            render_kpi_card("Overload Energy", f"{overload_kwh:.1f} kWh", "Excess Energy over Limit")

    _render_annual_calculation_profile_section(
        df_clean=df_clean,
        total_col=total_col,
        kpis=kpis,
        file_name=file_name,
        key_prefix=key_prefix,
    )

    with st.expander(":material/table_chart: Data Table", expanded=False):
        if st.checkbox("Display Full Data Table", value=False, key=f"{key_prefix}_restored_show_tbl"):
            st.dataframe(df_clean, use_container_width=True, height=220)


def _render_restored_csv_inspector(key_prefix: str = "csv_inspector") -> None:
    """
    Renders the CSV Inspector view when an active CSV dataset has been restored from a project
    snapshot (.dracproj), without requiring the original raw CSV file to be uploaded again.
    """
    df_raw_active = st.session_state["active_csv_df"]
    file_name = st.session_state.get("active_csv_filename") or "Restored_Meter_Data.csv"
    total_col = "Total_Demand_kW"

    restored_sig = (file_name, len(df_raw_active), tuple(df_raw_active.columns))
    restored_cache_key = f"{key_prefix}_restored_cache"
    restored_cached = st.session_state.get(restored_cache_key)

    if isinstance(restored_cached, dict) and restored_cached.get("sig") == restored_sig:
        df_clean = restored_cached["df_clean"]
        kpis = restored_cached["kpis"]
        detected_gaps = restored_cached["detected_gaps"]
        min_date = restored_cached["min_date"]
        max_date = restored_cached["max_date"]
    else:
        df_clean = df_raw_active.copy()
        if "timestamp" in df_clean.columns and not pd.api.types.is_datetime64_any_dtype(df_clean["timestamp"]):
            df_clean["timestamp"] = pd.to_datetime(df_clean["timestamp"], errors="coerce")

        if total_col not in df_clean.columns:
            num_cols = [c for c in df_clean.columns if c != "timestamp" and pd.api.types.is_numeric_dtype(df_clean[c])]
            if num_cols:
                df_clean[total_col] = df_clean[num_cols[0]]
            else:
                st.error("Restored dataset does not contain numeric load profile data.")
                return

        df_clean[total_col] = pd.to_numeric(df_clean[total_col], errors="coerce").fillna(0.0)
        kpis = compute_load_profile_kpis(df_clean, power_col=total_col)
        detected_gaps = detect_load_profile_gaps(df_clean, max_gap_hours=max(1.0, kpis.hours_per_step * 3))
        min_date = df_clean["timestamp"].min().date() if "timestamp" in df_clean.columns and not df_clean["timestamp"].dropna().empty else None
        max_date = df_clean["timestamp"].max().date() if "timestamp" in df_clean.columns and not df_clean["timestamp"].dropna().empty else None
        st.session_state[restored_cache_key] = {
            "sig": restored_sig,
            "df_clean": df_clean,
            "kpis": kpis,
            "detected_gaps": detected_gaps,
            "min_date": min_date,
            "max_date": max_date,
        }

    # Informative Banner indicating restored baseline profile
    st.info(
        f":material/info: **Active Baseline Load Profile:** `{file_name}` *(Restored from Project Snapshot)*\n\n"
        f"The interactive load profile diagram and baseline metrics below are rendered directly from the project's saved time series data.\n\n"
        f"*(Note: The original raw CSV file was not stored in the project snapshot to keep the file size compact. To re-process columns or change raw units, upload the original CSV file above.)*",
        icon=":material/analytics:"
    )

    if min_date and max_date:
        st.caption(
            f":material/date_range: **Full Dataset Range:** {min_date.strftime('%d.%m.%Y')} to {max_date.strftime('%d.%m.%Y')} "
            f"| **{len(df_clean):,} Data Points** ({kpis.duration_days:.0f} days)"
        )

    # 1. Multi-Year Duration Notice (> 366 Days)
    cal_days = float(getattr(kpis, "duration_days", 0.0) or 0.0)
    if cal_days > 366:
        st.info(
            f":material/history: **Multi-Year Timeseries Detected ({cal_days:.0f} calendar days):** "
            f"Full period is utilized for high-resolution historical baseline evaluation. "
            f"For subsequent multi-year project horizons and life-cycle simulations, an annualized 365-day base profile "
            f"is established to project forward while preserving authentic load dynamics.",
            icon=":material/info:"
        )

    # 2. Gap Detection Warning
    if detected_gaps:
        gap_desc = ", ".join([f"{g['start_str']} to {g['end_str']} ({g['duration_days']:.1f} days)" for g in detected_gaps[:3]])
        if len(detected_gaps) > 3:
            gap_desc += f" and {len(detected_gaps) - 3} further intervals"
        st.warning(
            f":material/warning: **Data Gaps Detected:** {len(detected_gaps)} measurement interruption(s) found "
            f"({gap_desc}). Missing intervals are displayed as breaks in the time series chart without artificial interpolation. "
            f"BESS and coupled dispatch engines will automatically neutralise these periods to protect simulation integrity.",
            icon=":material/warning:"
        )

    # 3. Energy Metrics & Key Performance Indicators
    st.subheader("2. Energy Summary")
    k1, k2, k3, k4 = st.columns(4)
    with k1:
        render_kpi_card("Peak Demand (P_max)", f"{kpis.peak_kw:,.1f} kW", "Maximum measured power")
    with k2:
        render_kpi_card("Total Energy", f"{kpis.total_kwh:,.0f} kWh", f"Across {kpis.duration_days:.0f} days")
    with k3:
        render_kpi_card("Average Power", f"{kpis.avg_kw:,.1f} kW", "Average continuous load")
    with k4:
        render_kpi_card("Data Points", f"{kpis.data_points_count:,}", f"Interval: {kpis.hours_per_step*60:.0f} min")

    _render_restored_inspection_controls_fragment(
        df_clean=df_clean,
        file_name=file_name,
        total_col=total_col,
        kpis=kpis,
        key_prefix=key_prefix,
    )


@st.fragment
def _render_annual_calculation_profile_section(
    df_clean: pd.DataFrame,
    total_col: str,
    kpis: Any,
    file_name: str,
    key_prefix: str
) -> None:
    """
    Renders the standardized 365-day annual baseline reference profile inside a compact,
    fragment-isolated collapsed expander with lazy on-demand rendering.
    """
    with st.expander(":material/calendar_month: Full-Year Reference Profile (365-Day Chart & Monthly Table)", expanded=False):
        st.caption(
            "All downstream calculations use a standardized 365-day year profile derived from your selected columns."
        )
        if not st.checkbox(
            "Load 365-Day Curve & 12-Month Breakdown",
            value=False,
            key=f"{key_prefix}_load_365_ref_{file_name}",
        ):
            return

        # 1. Compute 365-Day baseline statistics and 12-month calendar aggregation
        duration_days = float(getattr(kpis, "duration_days", 365.0) or 365.0)
        total_energy_kwh = float(getattr(kpis, "total_kwh", 0.0) or 0.0)
        peak_demand_kw = float(getattr(kpis, "peak_kw", 0.0) or 0.0)
        step_hours = float(getattr(kpis, "hours_per_step", 0.25) or 0.25)

        if duration_days > 0:
            annual_scale = (365.0 / duration_days) if duration_days != 365.0 else 1.0
            annualized_energy_kwh = total_energy_kwh * annual_scale
        else:
            annualized_energy_kwh = total_energy_kwh

        # 2. Extract 365-Day slice for full 15-min timeseries visualization
        if "timestamp" in df_clean.columns and pd.api.types.is_datetime64_any_dtype(df_clean["timestamp"]):
            min_ts = df_clean["timestamp"].min()
            end_365_ts = min_ts + pd.Timedelta(days=365)
            df_365 = df_clean[(df_clean["timestamp"] >= min_ts) & (df_clean["timestamp"] < end_365_ts)].copy()
            if len(df_365) < 96:
                df_365 = df_clean.copy()
        else:
            df_365 = df_clean.iloc[:min(len(df_clean), 35040)].copy()

        insp_tab1, insp_tab2 = st.tabs([
            ":material/timeline: 15-Minute Annual Curve (35,040 Intervals)",
            ":material/calendar_month: 12-Month Calendar Schedule & Table"
        ])

        with insp_tab1:
            fig_365_ts = create_365d_baseline_figure(
                df_365=df_365,
                total_col=total_col,
                peak_kw=peak_demand_kw
            )
            st.plotly_chart(fig_365_ts, use_container_width=True)

        with insp_tab2:
            # Build 12-month calendar aggregation
            month_names = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
            calendar_days = [31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]

            monthly_rows = []
            if "timestamp" in df_clean.columns and pd.api.types.is_datetime64_any_dtype(df_clean["timestamp"]):
                df_ts = df_clean.copy()
                df_ts["month_num"] = df_ts["timestamp"].dt.month
                for m_i in range(1, 13):
                    m_sub = df_ts[df_ts["month_num"] == m_i]
                    m_days = calendar_days[m_i - 1]
                    if not m_sub.empty:
                        m_p = m_sub[total_col].to_numpy(dtype=float)
                        m_p_clean = np.nan_to_num(m_p, nan=0.0)
                        m_kwh = float(m_p_clean.sum() * step_hours)
                        m_peak = float(m_p_clean.max()) if len(m_p_clean) > 0 else 0.0
                        m_avg = float(m_p_clean.mean()) if len(m_p_clean) > 0 else 0.0
                        m_coverage = min(100.0, (len(m_sub) / max(1.0, m_days * 24.0 / step_hours)) * 100.0)
                    else:
                        daily_est_kwh = annualized_energy_kwh / 365.0
                        m_kwh = daily_est_kwh * m_days
                        m_peak = peak_demand_kw
                        m_avg = m_kwh / (m_days * 24.0)
                        m_coverage = 100.0

                    monthly_rows.append({
                        "Month": month_names[m_i - 1],
                        "Days": m_days,
                        "Energy_kWh": round(m_kwh, 1),
                        "Energy_MWh": round(m_kwh / 1000.0, 2),
                        "Peak_Demand_kW": round(m_peak, 1),
                        "Avg_Load_kW": round(m_avg, 1),
                        "Data_Coverage": f"{m_coverage:.0f}%"
                    })
            else:
                daily_est_kwh = annualized_energy_kwh / 365.0
                for m_i in range(1, 13):
                    m_days = calendar_days[m_i - 1]
                    m_kwh = daily_est_kwh * m_days
                    monthly_rows.append({
                        "Month": month_names[m_i - 1],
                        "Days": m_days,
                        "Energy_kWh": round(m_kwh, 1),
                        "Energy_MWh": round(m_kwh / 1000.0, 2),
                        "Peak_Demand_kW": round(peak_demand_kw, 1),
                        "Avg_Load_kW": round(m_kwh / (m_days * 24.0), 1),
                        "Data_Coverage": "100%"
                    })

            df_monthly = pd.DataFrame(monthly_rows)

            fig_monthly = create_monthly_load_breakdown_figure(df_monthly)
            st.plotly_chart(fig_monthly, use_container_width=True)

            st.markdown("**12-Month Calendar Schedule & Consumption Breakdown:**")
            st.dataframe(
                df_monthly[["Month", "Days", "Energy_MWh", "Energy_kWh", "Peak_Demand_kW", "Avg_Load_kW", "Data_Coverage"]],
                use_container_width=True,
                hide_index=True
            )
