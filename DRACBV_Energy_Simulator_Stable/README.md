# :material/bolt: DRACBV Energy Simulator — Stable Work Edition (`v13.9`)

A clean, self-contained, repository-ready Streamlit application modeling coupled commercial **Grid + Solar PV + Battery Storage (BESS) + Peaking Generator** microgrids at **15-minute (35,040-interval/year)** resolution, including **Data Quality & Gap Repair**, automated **4-Pillar Electricity Billing (DSO, Supplier, Metering, Statutory Levies)**, **5-30 Year Financial Evaluation**, **Side-by-Side Scenario Comparison**, **Excel (.xlsx)** verification export, and **DRACBV-Branded A4 PDF Feasibility Studies**.

This folder is completely isolated from the development workspace (`current_model/`): it can be initialized directly as its own Git repository, moved, renamed, or zipped without any external code dependencies.

---

## :material/rocket_launch: Quick Start & Local Execution

### 1. Prerequisites
* **Python 3.10+** (tested on Python 3.11 / 3.12 on Windows)
* *(Windows PDF Note)* The optional A4 PDF generator (`weasyprint`) relies on GTK/Pango runtime DLLs on Windows; all Streamlit views, physics simulations, charts, and Excel exports run out-of-the-box without GTK.

### 2. Install Dependencies
```bash
pip install -r requirements.txt
```

### 3. Launch the Stable Application (Port `8501`)
* **Option A (Windows 1-Click):** Double-click `Start_DRACBV_Energy_Simulator.bat` (or the Desktop shortcut).
* **Option B (Terminal from this folder):**
  ```bash
  python -m streamlit run app.py --server.port 8501
  ```
*(The Development workbench runs separately on port `8502`, so both instances can run side by side without conflicts.)*

### 4. Run Standalone Verification Tests
```bash
python run_tests.py
```
`run_tests.py` verifies strict standalone path isolation (guaranteeing zero accidental imports from any surrounding folder) and runs all unit tests in `tests/test_combined_sandbox.py` and `tests/test_load_repair.py`.

### 5. Initialize as a Standalone Git Repository
This folder already includes a tailored `.gitignore` and `RELEASE_INFO.json`. To track it in its own Git repository:
```bash
git init
git add .
git commit -m "Initial stable release v13.9"
```
*(Future Dev-to-Stable syncs via `build_combined_standalone_export.py` automatically preserve `.git/`, `.venv/`, and `ui_sandbox/Combined_sandbox/saved_scenarios/`.)*

---

## :material/folder_open: Complete Folder & Module Structure

```text
DRACBV_Energy_Simulator_Stable/
├── app.py                                      # Standalone root Streamlit entrypoint
├── _bootstrap.py                               # Path & `current_model` package alias isolation
├── __init__.py                                 # Package marker
├── .gitignore                                  # Repository ignore rules (.venv, __pycache__, caches)
├── .streamlit/config.toml                      # Streamlit runtime & minimal DRAC theme (`#7a9f48`)
├── RELEASE_INFO.json                           # Build metadata (engine_version, timestamp, port)
├── Start_DRACBV_Energy_Simulator.bat           # Windows 1-click launcher (Port 8501)
├── requirements.txt                            # Exact Python dependencies
├── run_tests.py                                # Isolation check + automated test runner
├── README.md                                   # Complete system & developer handover guide
│
├── ui_sandbox/
│   ├── __init__.py                             # Minimal sandbox package initializer
│   ├── Combined_sandbox/                       # Main application workbench (v13.9)
│   │   ├── app.py                              # 3-Level Clean Screen orchestrator
│   │   ├── __init__.py                         # Package exports
│   │   ├── requirements.txt                    # Component dependency spec
│   │   ├── combined_sandbox_engine.py          # Public facade re-exporting `engine/*`
│   │   ├── combined_charts.py                  # Public facade re-exporting `charts/*`
│   │   ├── combined_excel_exporter.py          # On-demand 4/5-sheet .xlsx workbook exporter
│   │   ├── assets/                             # App icon (`combined_system.ico`) & DRACBV PDF images
│   │   ├── saved_scenarios/                    # Preserved `.dracscen` work scenario library
│   │   │
│   │   ├── engine/                             # Physics, sizing, utilization, financials & formatting
│   │   │   ├── __init__.py                     # Engine exports
│   │   │   ├── models_and_presets.py           # `ENGINE_VERSION` ("13.9"), presets & dataclasses
│   │   │   ├── technology_registry.py          # Generic Solar & Battery chemistry/panel presets
│   │   │   ├── formatting.py                   # EU/Anglo formatting (`USE_EU_NUMBER_FORMAT` toggle)
│   │   │   ├── load_repair_and_extension.py    # Gap diagnosis, calendar stitching & 365d extension
│   │   │   ├── solar_and_sizing.py             # PVGIS/year yield, cluster kernel, Dual BESS & Gen sizing
│   │   │   ├── bess_coverage_tradeoff.py       # 0-100% Smart BESS coverage tradeoff & recharge check
│   │   │   ├── dispatch_simulation.py          # `@_opt_njit` 35,040-step coupled dispatch & SoC kernel
│   │   │   ├── utilization_and_tables.py       # Coordinated Mix optimizer, asset usage & tables
│   │   │   ├── bess_phase_events.py            # Battery charge/discharge contiguous event extractor
│   │   │   ├── solar_phase_events.py           # Solar direct/export contiguous event extractor
│   │   │   ├── grid_excess_phase_events.py     # Grid excess event segmentation & summaries
│   │   │   ├── phase_overview_engine.py        # Unified phase overview filtering, sorting & focus
│   │   │   ├── tariff_presets.py               # Utility presets, Currentsituation sync & summaries
│   │   │   ├── cashflow_lifecycle.py           # Monthly TOU aggregation, cyclic repowering & 5-30Y TCO
│   │   │   ├── financial_engine.py             # 4-Pillar & Single-Utility bills & congestion lock
│   │   │   ├── scenario_comparison_engine.py   # Compact `float32` A/B snapshots & restore sync
│   │   │   ├── scenario_tables_and_profiles.py # 5 scenario comparison ledger tables & adapters
│   │   │   ├── scenario_bundle_io.py           # `.dracscen` instant bundle & library I/O
│   │   │   └── scenario_bundle_serializers.py  # Pure-Python JSON/DataFrame/Snapshot serializers
│   │   │
│   │   ├── charts/                             # Plotly WebGL & SVG chart builders
│   │   │   ├── __init__.py
│   │   │   ├── load_repair_charts.py           # Baseline & gap-repair preview WebGL figures
│   │   │   ├── dispatch_and_mix_charts.py      # GPU WebGL (`Scattergl`) Dispatch+SoC & Mix charts
│   │   │   ├── phase_overlay_helpers.py        # Hover tooltips & phase event callout layers
│   │   │   ├── phase_focus_charts.py           # Phase focus highlight & inline event preview figures
│   │   │   ├── bess_coverage_charts.py         # Interactive BESS coverage vs. capacity tradeoff chart
│   │   │   ├── financial_overview_charts.py    # Lifecycle TCO, waterfall bridge & monthly cashflow
│   │   │   ├── financial_isolated_charts.py    # DSO, Supplier, Tax, Solar, BESS & Gen sub-charts
│   │   │   ├── scenario_comparison_charts.py   # Multi-scenario bar/trajectory comparison figures
│   │   │   ├── scenario_profile_charts.py      # WebGL profile overlay & `sync_side_by_side_yaxis`
│   │   │   └── figure_cache.py                 # Fingerprint-keyed Plotly figure cache & pre-builder
│   │   │
│   │   ├── views/                              # 3-Level Streamlit UI panels & `@st.fragment` blocks
│   │   │   ├── __init__.py
│   │   │   ├── state_and_helpers.py            # Session state schema, cache keys & widget sync
│   │   │   ├── scenario_persistence_bar.py     # Top-header DRAC Energy Simulator (v1.0), What's New & .dracscen Save/Load
│   │   │   ├── level1_overview_bar.py          # Top bar: Grid Limit (kW), Peak Load & switches
│   │   │   ├── subtab1_consumption.py          # 1-Click scenarios, CSV/Synthetic load & gap repair
│   │   │   ├── subtab2_solar.py                # GPS search, Folium map, PV sizing & Solar Production
│   │   │   ├── subtab3_battery.py              # Mode A/B sizing, Smart Curve & 3-card limit check
│   │   │   ├── subtab4_generator.py            # Commercial generator models, fuel & min-load
│   │   │   ├── subtab5_mix_and_rules.py        # Supply mix donut, utilization & right-sizing presets
│   │   │   ├── subtab6_isolated_pillars.py     # Shared bill HTML ledgers & isolated pillar views
│   │   │   ├── subtab6_financials_bill_and_hardware.py # Sub-tab 6.1: Tariff form & Utility presets
│   │   │   ├── subtab6_hardware_costs.py       # Sub-tab 6.2: CAPEX/OPEX inputs & asset economics
│   │   │   ├── subtab6_financials_overview.py  # Sub-tab 6 orchestrator & 6.3 TCO + PDF button
│   │   │   ├── subtab7_scenario_comparison.py  # Sub-tab 7: Side-by-side A/B/Baseline workbench
│   │   │   ├── level3_master_output.py         # Always-visible dispatch chart, KPIs, Rules & Excel
│   │   │   └── level3_phase_overview.py        # Unified `@st.fragment` Event Overview & Explorer
│   │   │
│   │   └── pdf_report/                         # Modular DRACBV A4 PDF Feasibility Study engine
│   │       ├── __init__.py
│   │       ├── templates_and_css.py            # Letterhead, watermark & print CSS pagination
│   │       ├── chart_snapshots.py              # Light-mode Kaleido PNG rasterizer for PDF charts
│   │       └── report_builder.py               # Structured multi-page A4 PDF report assembler
│   │
│   └── Currentsituation_sandbox/               # Reused Status Quo load & billing modules (pruned)
│       ├── __init__.py
│       ├── consumption/                        # CSV Inspector & Synthetic Load Simulator UI
│       └── engine/                             # 4-Pillar DSO, Supplier, Metering & Levy accounting
│
├── core/                                       # Pruned shared numerical & parsing engines
│   ├── bess_engine.py                          # Overload & violation cluster helpers
│   ├── csv_parser.py                           # Robust multi-encoding CSV load parser
│   ├── demo_scenario.py                        # Built-in reference consumer builders
│   ├── load_processor.py                       # 15-minute timestamp alignment & gap detection
│   ├── market_price_engine.py                  # EPEX Spot NL 2025 wholesale price loader
│   ├── metrics_engine.py                       # Load KPIs & duration metrics
│   ├── solar_engine.py                         # Open-Meteo geocoding & PVGIS/historical simulator
│   └── synthetic_engine.py                     # 24h & 365-day synthetic load aggregation
│
├── models/                                     # Pruned core domain dataclasses
│   ├── bess.py
│   ├── calendar_config.py
│   ├── contract.py
│   ├── financial.py
│   ├── load_component.py
│   ├── presets.py
│   └── solar.py
│
├── ui/common/                                  # Pruned Streamlit KPI cards, gap helpers & CSS
│   ├── cards.py
│   ├── session_utils.py
│   └── styles.py                               # Minimal DRAC green (`#7a9f48`) theme & dark-mode card CSS
│
├── sample_data/market_prices/                  # EPEX Spot NL 2025 dataset (for Dynamic Spot mode)
└── tests/
    ├── test_combined_sandbox.py                # Automated verification tests (dispatch, finance, export)
    └── test_load_repair.py                     # Gap repair & year-extension verification tests
```

---

## :material/account_tree: How the Program Works

### Architecture Diagram
```mermaid
flowchart TD
    Entry["app.py & _bootstrap.py (Path Isolation)"] --> L1["Level 1: Overview Bar (Grid Limit & Feature Toggles)"]
    L1 --> L2["Level 2: 7 Modular Configuration Sub-Tabs"]
    L2 --> ST1["1. Consumption (CSV / Synthetic + Gap Repair)"]
    L2 --> ST2["2. Solar (PVGIS TMY / Historical & Folium GPS Map)"]
    L2 --> ST3["3. Battery (Dual Sizing, Coverage Curve & Limit Check)"]
    L2 --> ST4["4. Generator (Fuel Curve & Wet-Stacking Min Load)"]
    L2 --> ST5["5. System Mix & Rules (Supply Mix Donut & Utilization)"]
    L2 --> ST6["6. Financials (4-Pillar Bill, CAPEX/OPEX, TCO & PDF)"]
    L2 --> ST7["7. Scenario Comparison (Compact float32 A vs. B Workbench)"]

    ST1 --> Kernel["Dispatch Simulator (`simulate_combined_system_dispatch`)"]
    ST2 --> Kernel
    ST3 --> Kernel
    ST4 --> Kernel
    ST5 --> Kernel

    Kernel --> L3["Level 3: Simulation Results (WebGL Dispatch & SoC, Rules, Event Explorer, Excel)"]
    Kernel --> ST6
    ST6 --> PDF["DRACBV A4 PDF Feasibility Study"]
    Kernel --> ST7
```

### Data & Simulation Lifecycle
1. **Isolated Bootstrap (`_bootstrap.py`):** Before importing application modules, `bootstrap_standalone_root()` cleans parent directories off `sys.path` and maps `current_model` directly to this folder so imports work consistently anywhere.
2. **Baseline Load Profile & Gap Repair (`Sub-Tab 1`):** Users pick a benchmark load profile, build a synthetic facility profile, or upload custom CSV/XLSX interval data. `LoadSeries2025` tracks canonical 15-minute intervals plus `is_gap` and provenance masks, with non-destructive linear/calendar-stitched gap repair and optional 365-day extension.
3. **Coupled 15-Minute Dispatch (`engine/dispatch_simulation.py`):** Given the active Grid Limit (kW) and component switches (Solar, Battery, Generator), `_execute_coupled_dispatch_arrays` (accelerated via Numba `@_opt_njit` when available) evaluates all intervals under **Rules 1-3**:
   * **Rule 1:** Grid Limit peak shaving priority (protect physical fuse / contracted capacity).
   * **Rule 2:** Daily battery optimization (`Peak Reserve SoC (%)` reservation for overload safety).
   * **Rule 3:** Battery charging sources (`Solar Only`, `Solar + Grid Recharge`, etc.).
4. **4-Pillar Financials & Lifecycle TCO (`engine/financial_engine.py`, `engine/cashflow_lifecycle.py`):** Evaluates baseline (`Current Situation`) vs. upgraded grid imports across DSO (regulated transport + peak demand + breach step-up), Energy Supplier (Flat / HT-NT Dual TOU / Spot), Certified Metering, and Statutory Levies, combining hardware CAPEX, subsidies, OPEX, cyclic BESS repowering, fuel costs, avoided grid upgrade credit, escalation, and discounting (NPV, IRR, Payback Period).
5. **High-Speed Visuals & Exports (`charts/`, `views/level3_phase_overview.py`, `combined_excel_exporter.py`, `pdf_report/`):** Renders GPU WebGL (`go.Scattergl`) 2-panel time-series in `np.float32` buffers, unified phase event exploration across Grid Excess, Solar & Battery, on-demand multi-sheet `.xlsx` audit workbooks, and multi-page DRACBV A4 PDF feasibility studies.

---

## :material/code: Developer Handover & Configuration Notes

### 1. Number Formatting Toggle (`USE_EU_NUMBER_FORMAT`)
All rendered tables, KPI cards, HTML ledgers, Plotly charts, and PDF exports default to European number grouping (`1.234,56`) via [`ui_sandbox/Combined_sandbox/engine/formatting.py`](ui_sandbox/Combined_sandbox/engine/formatting.py).
* **1-Line Switch Back to US/Anglo Formatting (`1,234.56`):** Set `USE_EU_NUMBER_FORMAT: bool = False` in `ui_sandbox/Combined_sandbox/engine/formatting.py`.
* Raw floats inside `openpyxl` `.xlsx` cells and Streamlit `st.number_input` widgets intentionally stay numeric so spreadsheets calculate reliably.

### 2. Extending & Promoting Releases
* **Do not develop directly inside this Stable folder if you also maintain `current_model/`:** Develop and test changes inside `current_model/`, then promote verified releases here via `python scripts/build_combined_standalone_export.py`.
* **Preserved state across promotions:** `.git/`, `.venv/`, and `ui_sandbox/Combined_sandbox/saved_scenarios/` are preserved automatically whenever the export builder refreshes this folder.
* **Validate changes:** Always run `python run_tests.py` after any update.

### 3. Streamlit Cloud Deployment (`stable` branch)
* **Main file path:** `DRACBV_Energy_Simulator_Stable/app.py`
* **Repo-root config:** Streamlit Cloud reads `.streamlit/config.toml` and `requirements.txt` from the repository root, so both are kept synchronized with `DRACBV_Energy_Simulator_Stable/.streamlit/config.toml` and `DRACBV_Energy_Simulator_Stable/requirements.txt` on the `stable` branch.
