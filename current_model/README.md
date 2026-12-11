# Energy Simulator & Multi-Scenario Decision Platform — `current_model` Architecture

A modular, enterprise-grade simulation and analytics platform for electrical load profiling, real meter ingestion, electricity supply contract modeling, Solar PV generation analysis, Battery Energy Storage System (BESS) peak shaving, on-site generator peaking, and multi-scenario lifecycle investment assessment.

---

## :material/palette: UI Iconography & Visual Presentation Policy (Mandatory Guidelines)

> [!IMPORTANT]
> **1. Iconography Standard (Piktogramme & UI Icons):**
> To maintain a clean, professional, and subtle aesthetic, **exclusively Streamlit's native Google Material Symbols (`:material/<icon_name>:`)** must be used across all application tabs, sub-tabs, buttons, expanders, input controls, and headings.
> 
> * **Prohibited:** Colorful cartoon emojis must **never** be used in user-facing controls, tables, presets, or documentation.
> * **Native Streamlit Material Icons:** Use the `:material/<icon_name>:` syntax directly in widgets (e.g. `icon=":material/rocket_launch:"`, `icon=":material/restart_alt:"`, `icon=":material/download:"`, `st.tabs([":material/analytics: Consumption", ...])`).
> * **Country Flags:** Use vector Flag Icons (`fi fi-<country_code>`) or text labels where country indicators are required.
> 
> **2. Charts & Diagrams Standard (Diagramme & Visualisierungen):**
> * **Interactive Application Charts:** Use **Plotly** (`plotly.graph_objects.Figure`) exclusively for all analytical plots, timeseries, heatmaps, stacked area charts, balance bars, waterfalls, and Sankey diagrams. Static raster images (matplotlib/seaborn PNGs) are strictly prohibited.
> * **System Architecture & Flows:** Use **Mermaid** diagrams (`flowchart TD`, `sequenceDiagram`) directly in Markdown documentation.

The stylesheets and helper icons are globally injected via [`ui/common/styles.py`](file:///c:/Users/mwien/Documents/One%20drive2/OneDrive/Desktop/Arbeit%20prog/Web%20Development/entwuerfe/current_model/ui/common/styles.py).

---

## :material/map: Quick-Lookup Directory Map (1:1 Visual-to-Code Mapping)

The application follows a strictly modular architecture where every UI tab, core engine, data model, and testing suite is isolated into dedicated files:

| Layer / Component | Description & Responsibility | File Path |
| :--- | :--- | :--- |
| **CLI Run Commands** | Quick terminal cheat sheet for launching app & sandboxes | [`CLI_COMMANDS.md`](file:///c:/Users/mwien/Documents/One%20drive2/OneDrive/Desktop/Arbeit%20prog/Web%20Development/entwuerfe/current_model/CLI_COMMANDS.md) |
| **1-Click Windows Launcher (Dev & Stable)** | Dev batch launcher (`Start_Combined_System.bat`, Port `8502`), clickable shortcuts (`Start Combined System.lnk`), bundled icon (`assets/combined_system.ico`), and isolated Stable Work App export builder (`scripts/build_combined_standalone_export.py` -> `../DRACBV_Energy_Simulator_Stable/`, Port `8501`) | [`Start_Combined_System.bat`](file:///c:/Users/mwien/Documents/One%20drive2/OneDrive/Desktop/Arbeit%20prog/Web%20Development/entwuerfe/current_model/Start_Combined_System.bat) |
| **Main Application Entry** | Dynamic top-level orchestrator & scenario tab builder | [`app.py`](file:///c:/Users/mwien/Documents/One%20drive2/OneDrive/Desktop/Arbeit%20prog/Web%20Development/entwuerfe/current_model/app.py) |
| **Sidebar Scenario Controller** | Multi-scenario tree manager, branch switcher & `.dracproj` project I/O | [`ui/common/sidebar_scenario_view.py`](file:///c:/Users/mwien/Documents/One%20drive2/OneDrive/Desktop/Arbeit%20prog/Web%20Development/entwuerfe/current_model/ui/common/sidebar_scenario_view.py) |
| **Global Theme & Styles** | Dark mode CSS design tokens, card classes, and icon CDNs | [`ui/common/styles.py`](file:///c:/Users/mwien/Documents/One%20drive2/OneDrive/Desktop/Arbeit%20prog/Web%20Development/entwuerfe/current_model/ui/common/styles.py) |
| **Shared KPI Components** | Metric cards (`render_kpi_card`) & active scenario banner | [`ui/common/cards.py`](file:///c:/Users/mwien/Documents/One%20drive2/OneDrive/Desktop/Arbeit%20prog/Web%20Development/entwuerfe/current_model/ui/common/cards.py) |
| **Cross-Tab Session Utils** | Active load dataset, contract discovery & summary helpers | [`ui/common/session_utils.py`](file:///c:/Users/mwien/Documents/One%20drive2/OneDrive/Desktop/Arbeit%20prog/Web%20Development/entwuerfe/current_model/ui/common/session_utils.py) |
| **Tab 1: Scenario Management** | Master multi-scenario comparison dashboard & decision matrix | [`ui/tab_comparison/view.py`](file:///c:/Users/mwien/Documents/One%20drive2/OneDrive/Desktop/Arbeit%20prog/Web%20Development/entwuerfe/current_model/ui/tab_comparison/view.py) |
| **Tab 1: Comparison Charts** | Cumulative 15-year TCO curves, CAPEX/OPEX shifts, energy balances | [`ui/tab_comparison/charts.py`](file:///c:/Users/mwien/Documents/One%20drive2/OneDrive/Desktop/Arbeit%20prog/Web%20Development/entwuerfe/current_model/ui/tab_comparison/charts.py) |
| **Tab 2: Consumption Baseline** | Switcher between Synthetic Load Simulator and CSV Real Meter Ingestion | [`ui/tab1_consumption/view.py`](file:///c:/Users/mwien/Documents/One%20drive2/OneDrive/Desktop/Arbeit%20prog/Web%20Development/entwuerfe/current_model/ui/tab1_consumption/view.py) |
| **Tab 2: Synthetic View** | 24h & 365d simulation orchestrator, KPIs, and `.drac` toolbar | [`ui/tab1_consumption/synthetic/view.py`](file:///c:/Users/mwien/Documents/One%20drive2/OneDrive/Desktop/Arbeit%20prog/Web%20Development/entwuerfe/current_model/ui/tab1_consumption/synthetic/view.py) |
| **Tab 2: Synthetic Forms** | Consumer asset configuration, operating windows, weekly schedules | [`ui/tab1_consumption/synthetic/forms.py`](file:///c:/Users/mwien/Documents/One%20drive2/OneDrive/Desktop/Arbeit%20prog/Web%20Development/entwuerfe/current_model/ui/tab1_consumption/synthetic/forms.py) |
| **Tab 2: Synthetic Charts** | Plotly 24h stacked area, 365d timeseries & 2D annual load heatmap | [`ui/tab1_consumption/synthetic/charts.py`](file:///c:/Users/mwien/Documents/One%20drive2/OneDrive/Desktop/Arbeit%20prog/Web%20Development/entwuerfe/current_model/ui/tab1_consumption/synthetic/charts.py) |
| **Tab 2: CSV Inspector View** | Staged CSV ingestion (fast preview + column/date selection before `usecols` parsing), multi-meter viewer, WebGL preview cache, and overload analyzer | [`ui/tab1_consumption/csv_inspector/view.py`](file:///c:/Users/mwien/Documents/One%20drive2/OneDrive/Desktop/Arbeit%20prog/Web%20Development/entwuerfe/current_model/ui/tab1_consumption/csv_inspector/view.py) |
| **Tab 2: CSV Forms** | File upload widget, delimiter sniffer, and column mapping | [`ui/tab1_consumption/csv_inspector/forms.py`](file:///c:/Users/mwien/Documents/One%20drive2/OneDrive/Desktop/Arbeit%20prog/Web%20Development/entwuerfe/current_model/ui/tab1_consumption/csv_inspector/forms.py) |
| **Tab 2: CSV Charts** | High-performance interactive multi-channel timeseries chart | [`ui/tab1_consumption/csv_inspector/charts.py`](file:///c:/Users/mwien/Documents/One%20drive2/OneDrive/Desktop/Arbeit%20prog/Web%20Development/entwuerfe/current_model/ui/tab1_consumption/csv_inspector/charts.py) |
| **Tab 3: Current Contract** | Status Quo electricity supply contract configuration and monthly bill | [`ui/tab2_contract/view.py`](file:///c:/Users/mwien/Documents/One%20drive2/OneDrive/Desktop/Arbeit%20prog/Web%20Development/entwuerfe/current_model/ui/tab2_contract/view.py) |
| **Tab 3: Contract Form** | Electricity tariff input form, TOU rates, taxes & `.drac` transfer bar | [`ui/tab2_contract/form.py`](file:///c:/Users/mwien/Documents/One%20drive2/OneDrive/Desktop/Arbeit%20prog/Web%20Development/entwuerfe/current_model/ui/tab2_contract/form.py) |
| **Tab 3: Financial Charts** | Cost distribution donut chart and monthly payment schedule series | [`ui/tab2_contract/charts.py`](file:///c:/Users/mwien/Documents/One%20drive2/OneDrive/Desktop/Arbeit%20prog/Web%20Development/entwuerfe/current_model/ui/tab2_contract/charts.py) |
| **Tab 3: Tariff Switch** | Dynamic sub-scenario tab for evaluating alternative supply contracts | [`ui/tab2_contract/view.py`](file:///c:/Users/mwien/Documents/One%20drive2/OneDrive/Desktop/Arbeit%20prog/Web%20Development/entwuerfe/current_model/ui/tab2_contract/view.py) |
| **Tab 4: Solar + BESS (Beta)** | Standalone isolated Solar PV + BESS hybrid dispatch simulator (Beta) | [`ui/tab_hybrid_beta/view.py`](file:///c:/Users/mwien/Documents/One%20drive2/OneDrive/Desktop/Arbeit%20prog/Web%20Development/entwuerfe/current_model/ui/tab_hybrid_beta/view.py) |
| **Tab 4: Hybrid Charts** | 15-min hybrid dispatch curve, stacked BESS SoC profile, monthly balance & tables | [`ui/tab_hybrid_beta/charts.py`](file:///c:/Users/mwien/Documents/One%20drive2/OneDrive/Desktop/Arbeit%20prog/Web%20Development/entwuerfe/current_model/ui/tab_hybrid_beta/charts.py) |
| **Dynamic Tab: Solar PV** | Standalone physical generation simulator & load coupling integration | [`ui/tab3_solar/view.py`](file:///c:/Users/mwien/Documents/One%20drive2/OneDrive/Desktop/Arbeit%20prog/Web%20Development/entwuerfe/current_model/ui/tab3_solar/view.py) |
| **Solar Forms & Physics** | Module sizing, tilt/azimuth, GPS coordinates & Perez loss factors | [`ui/tab3_solar/forms.py`](file:///c:/Users/mwien/Documents/One%20drive2/OneDrive/Desktop/Arbeit%20prog/Web%20Development/entwuerfe/current_model/ui/tab3_solar/forms.py) |
| **Solar Standalone Charts** | 15-min generation curve, monthly yields, loss waterfall & tech matrix | [`ui/tab3_solar/charts.py`](file:///c:/Users/mwien/Documents/One%20drive2/OneDrive/Desktop/Arbeit%20prog/Web%20Development/entwuerfe/current_model/ui/tab3_solar/charts.py) |
| **Solar Integration View** | Solar-load coupling, auto-sizing (40-100%), SCR & Autarky KPIs | [`ui/tab3_solar/integration_view.py`](file:///c:/Users/mwien/Documents/One%20drive2/OneDrive/Desktop/Arbeit%20prog/Web%20Development/entwuerfe/current_model/ui/tab3_solar/integration_view.py) |
| **Solar Integration Charts**| 15-min dispatch timeseries, monthly balance, seasonal & Sankey | [`ui/tab3_solar/integration_charts.py`](file:///c:/Users/mwien/Documents/One%20drive2/OneDrive/Desktop/Arbeit%20prog/Web%20Development/entwuerfe/current_model/ui/tab3_solar/integration_charts.py) |
| **Dynamic Tab: BESS** | Battery peak shaving dispatch & financial viability assessment | [`ui/tab4_bess/view.py`](file:///c:/Users/mwien/Documents/One%20drive2/OneDrive/Desktop/Arbeit%20prog/Web%20Development/entwuerfe/current_model/ui/tab4_bess/view.py) |
| **BESS Physical Charts** | 15-min battery dispatch, SoC envelope, representative week profile | [`ui/tab4_bess/charts.py`](file:///c:/Users/mwien/Documents/One%20drive2/OneDrive/Desktop/Arbeit%20prog/Web%20Development/entwuerfe/current_model/ui/tab4_bess/charts.py) |
| **BESS Financial View** | Turnkey CAPEX breakdown, demand charge savings, NPV, IRR, Payback | [`ui/tab4_bess/financial_view.py`](file:///c:/Users/mwien/Documents/One%20drive2/OneDrive/Desktop/Arbeit%20prog/Web%20Development/entwuerfe/current_model/ui/tab4_bess/financial_view.py) |
| **BESS Financial Charts** | CAPEX donut chart, cash flow waterfall, sensitivity matrix | [`ui/tab4_bess/financial_charts.py`](file:///c:/Users/mwien/Documents/One%20drive2/OneDrive/Desktop/Arbeit%20prog/Web%20Development/entwuerfe/current_model/ui/tab4_bess/financial_charts.py) |
| **Dynamic Tab: Generator / Genset** | Peaking & residual backup generator dispatch view | [`ui/tab_generator/view.py`](file:///c:/Users/mwien/Documents/One%20drive2/OneDrive/Desktop/Arbeit%20prog/Web%20Development/entwuerfe/current_model/ui/tab_generator/view.py) |
| **Generator Charts** | Multi-layer hybrid dispatch curve & cumulative payment schedule | [`ui/tab_generator/charts.py`](file:///c:/Users/mwien/Documents/One%20drive2/OneDrive/Desktop/Arbeit%20prog/Web%20Development/entwuerfe/current_model/ui/tab_generator/charts.py) |
| **Project & Scenario I/O** | Snapshot engine for `.dracproj` projects & `.drac` modular assets | [`core/project_io.py`](file:///c:/Users/mwien/Documents/One%20drive2/OneDrive/Desktop/Arbeit%20prog/Web%20Development/entwuerfe/current_model/core/project_io.py) |
| **Synthetic Load Engine** | Vectorized 24h & 365-day annual load simulation with seasonal shifts | [`core/synthetic_engine.py`](file:///c:/Users/mwien/Documents/One%20drive2/OneDrive/Desktop/Arbeit%20prog/Web%20Development/entwuerfe/current_model/core/synthetic_engine.py) |
| **CSV Parser & Cleanser** | C-engine fast CSV reader (`engine="c"`, `usecols` column projection + Python fallback), lightweight `parse_csv_preview` (first 50 + last row date bounds), auto-delimiter sniffer, sample-based numeric detection | [`core/csv_parser.py`](file:///c:/Users/mwien/Documents/One%20drive2/OneDrive/Desktop/Arbeit%20prog/Web%20Development/entwuerfe/current_model/core/csv_parser.py) |
| **Load Processor Engine** | Vectorized timestamp format inference & short-circuiting, compiled regex fallback, unit conversion (kW/kWh) | [`core/load_processor.py`](file:///c:/Users/mwien/Documents/One%20drive2/OneDrive/Desktop/Arbeit%20prog/Web%20Development/entwuerfe/current_model/core/load_processor.py) |
| **Metrics Engine** | Peak demand, load factor, base load, duration curve analytics | [`core/metrics_engine.py`](file:///c:/Users/mwien/Documents/One%20drive2/OneDrive/Desktop/Arbeit%20prog/Web%20Development/entwuerfe/current_model/core/metrics_engine.py) |
| **Contract Billing Engine** | TOU matching, capacity penalties, dynamic taxes, invoice schedules | [`core/financial_engine.py`](file:///c:/Users/mwien/Documents/One%20drive2/OneDrive/Desktop/Arbeit%20prog/Web%20Development/entwuerfe/current_model/core/financial_engine.py) |
| **Market Price Engine** | Wholesale Day-Ahead spot price ingestion, 15-min forward-fill & load profile coupling | [`core/market_price_engine.py`](file:///c:/Users/mwien/Documents/One%20drive2/OneDrive/Desktop/Arbeit%20prog/Web%20Development/entwuerfe/current_model/core/market_price_engine.py) |
| **Market Price Datasets** | Historical reference spot market timeseries repository (EPEX Spot NL 2025) | [`sample_data/market_prices/`](file:///c:/Users/mwien/Documents/One%20drive2/OneDrive/Desktop/Arbeit%20prog/Web%20Development/entwuerfe/current_model/sample_data/market_prices/) |
| **Solar Physics Engine** | Vectorized NumPy solar geometry, Perez transposition, cell temperature, clipping, diurnal calendar alignment | [`core/solar_engine.py`](file:///c:/Users/mwien/Documents/One%20drive2/OneDrive/Desktop/Arbeit%20prog/Web%20Development/entwuerfe/current_model/core/solar_engine.py) |
| **Solar Financial Engine** | Solar LCOE, NPV, IRR, amortisation payback, 15-year cashflows | [`core/solar_financial_engine.py`](file:///c:/Users/mwien/Documents/One%20drive2/OneDrive/Desktop/Arbeit%20prog/Web%20Development/entwuerfe/current_model/core/solar_financial_engine.py) |
| **BESS Dispatch Engine** | 15-min interval battery dispatch, SoC boundaries, grid peak shaving | [`core/bess_engine.py`](file:///c:/Users/mwien/Documents/One%20drive2/OneDrive/Desktop/Arbeit%20prog/Web%20Development/entwuerfe/current_model/core/bess_engine.py) |
| **BESS Financial Engine** | BESS investment economics, demand charge savings, sensitivity | [`core/bess_financial_engine.py`](file:///c:/Users/mwien/Documents/One%20drive2/OneDrive/Desktop/Arbeit%20prog/Web%20Development/entwuerfe/current_model/core/bess_financial_engine.py) |
| **Solar + BESS Hybrid Engine** | 15-min joint dispatch: PV direct -> BESS charge -> grid export -> BESS peak shave (with diurnal calendar alignment) | [`core/solar_bess_engine.py`](file:///c:/Users/mwien/Documents/One%20drive2/OneDrive/Desktop/Arbeit%20prog/Web%20Development/entwuerfe/current_model/core/solar_bess_engine.py) |
| **DRACBV Peaking Engine** | Generator peaking simulation, fuel consumption, rental/purchase OPEX | [`core/dracbv_engine.py`](file:///c:/Users/mwien/Documents/One%20drive2/OneDrive/Desktop/Arbeit%20prog/Web%20Development/entwuerfe/current_model/core/dracbv_engine.py) |
| **Scenario Domain Models** | `BaseScenario`, `SubScenario`, `ProjectContainer` domain structures | [`models/scenario.py`](file:///c:/Users/mwien/Documents/One%20drive2/OneDrive/Desktop/Arbeit%20prog/Web%20Development/entwuerfe/current_model/models/scenario.py) |
| **Contract Domain Model** | `Contract`, TOU rate windows, taxes, capacity charges | [`models/contract.py`](file:///c:/Users/mwien/Documents/One%20drive2/OneDrive/Desktop/Arbeit%20prog/Web%20Development/entwuerfe/current_model/models/contract.py) |
| **Solar Domain Models** | `SolarPVConfig`, `SolarLocation`, `SolarKPIs`, `SolarSimulationResult` | [`models/solar.py`](file:///c:/Users/mwien/Documents/One%20drive2/OneDrive/Desktop/Arbeit%20prog/Web%20Development/entwuerfe/current_model/models/solar.py) |
| **BESS Domain Models** | `BESSConfig` (power/chemistry properties), `BESSKPIs`, modular sizing, chemistry presets | [`models/bess.py`](file:///c:/Users/mwien/Documents/One%20drive2/OneDrive/Desktop/Arbeit%20prog/Web%20Development/entwuerfe/current_model/models/bess.py) |
| **Generator Domain Models** | `GeneratorConfig`, `GeneratorKPIs`, fuel types, rental vs purchase | [`models/generator.py`](file:///c:/Users/mwien/Documents/One%20drive2/OneDrive/Desktop/Arbeit%20prog/Web%20Development/entwuerfe/current_model/models/generator.py) |
| **DRACBV Domain Models** | Multi-path classification & parameters for grid constraint problems | [`models/dracbv.py`](file:///c:/Users/mwien/Documents/One%20drive2/OneDrive/Desktop/Arbeit%20prog/Web%20Development/entwuerfe/current_model/models/dracbv.py) |
| **Load Component Models** | `SimpleConsumer`, `TimeWindow`, `LoadComponent` data classes | [`models/load_component.py`](file:///c:/Users/mwien/Documents/One%20drive2/OneDrive/Desktop/Arbeit%20prog/Web%20Development/entwuerfe/current_model/models/load_component.py) |
| **Grid Limit & Overload** | `GridLimitConfig`, `OverloadAnalysisResult` definitions | [`models/grid_limit.py`](file:///c:/Users/mwien/Documents/One%20drive2/OneDrive/Desktop/Arbeit%20prog/Web%20Development/entwuerfe/current_model/models/grid_limit.py) |
| **Financial Cost Models** | `CostLineItem`, `MonthlyPaymentRecord`, `FinancialCostBreakdown` | [`models/financial.py`](file:///c:/Users/mwien/Documents/One%20drive2/OneDrive/Desktop/Arbeit%20prog/Web%20Development/entwuerfe/current_model/models/financial.py) |
| **Calendar Models** | `CalendarConfig`, holiday calendars, weekend off-peak logic | [`models/calendar_config.py`](file:///c:/Users/mwien/Documents/One%20drive2/OneDrive/Desktop/Arbeit%20prog/Web%20Development/entwuerfe/current_model/models/calendar_config.py) |
| **Preset Templates** | Industry, Office, EV-Hub load consumers and contract presets | [`models/presets.py`](file:///c:/Users/mwien/Documents/One%20drive2/OneDrive/Desktop/Arbeit%20prog/Web%20Development/entwuerfe/current_model/models/presets.py) |
| **Currentsituation Sandbox** | Self-contained Current Situation Workbench (Tab 1 CSV/Synthetic load profiling & Tab 2 4-Pillar commercial electricity contract billing with Market Role Toggles) | [`ui_sandbox/Currentsituation_sandbox/`](file:///c:/Users/mwien/Documents/One%20drive2/OneDrive/Desktop/Arbeit%20prog/Web%20Development/entwuerfe/current_model/ui_sandbox/Currentsituation_sandbox/) |
| **Currentsituation App** | Standalone Streamlit entrypoint for Current Situation Sandbox | [`ui_sandbox/Currentsituation_sandbox/app.py`](file:///c:/Users/mwien/Documents/One%20drive2/OneDrive/Desktop/Arbeit%20prog/Web%20Development/entwuerfe/current_model/ui_sandbox/Currentsituation_sandbox/app.py) |
| **Contract Orchestrator** | Separated General Market Structure & Currency panel + Reference Benchmark Quick-Loader, Master Bill Equation Bar & 5-tab coordinator | [`ui_sandbox/Currentsituation_sandbox/contract/view.py`](file:///c:/Users/mwien/Documents/One%20drive2/OneDrive/Desktop/Arbeit%20prog/Web%20Development/entwuerfe/current_model/ui_sandbox/Currentsituation_sandbox/contract/view.py) |
| **Assumptions Register Banner** | Explicit Simulation Assumptions Register (Load & Period, Grid & Tariff, Battery Physics) | [`ui_sandbox/Currentsituation_sandbox/contract/assumptions_banner.py`](file:///c:/Users/mwien/Documents/One%20drive2/OneDrive/Desktop/Arbeit%20prog/Web%20Development/entwuerfe/current_model/ui_sandbox/Currentsituation_sandbox/contract/assumptions_banner.py) |
| **Multi-Period PDF Exporter** | Pure-Python A4 PDF 1.4 invoice & BESS comparison report generator (74pt 5-line Master Data header with calendar date range) | [`ui_sandbox/Currentsituation_sandbox/contract/invoice_pdf_exporter.py`](file:///c:/Users/mwien/Documents/One%20drive2/OneDrive/Desktop/Arbeit%20prog/Web%20Development/entwuerfe/current_model/ui_sandbox/Currentsituation_sandbox/contract/invoice_pdf_exporter.py) |
| **Sub-Tab 1: Grid Network (DSO)** | 3-Zone layout for Pillar 2 regulated DSO: Zone A inputs (capacity breach, excess penalty & pass-through adjustments directly visible), Zone B sub-ledger, Zone C side-by-side DSO cost stacked bar chart & 12-month statement table + detailed diagnostics expander (DSO cost share donut & peak vs. capacity chart) | [`ui_sandbox/Currentsituation_sandbox/contract/tab_dso.py`](file:///c:/Users/mwien/Documents/One%20drive2/OneDrive/Desktop/Arbeit%20prog/Web%20Development/entwuerfe/current_model/ui_sandbox/Currentsituation_sandbox/contract/tab_dso.py) |
| **Sub-Tab 2: Energy Supply** | 3-Zone layout for Pillar 1 retailer commodity, TOU & EPEX Spot pricing (supports Single-Utility gray-out) | [`ui_sandbox/Currentsituation_sandbox/contract/tab_supplier.py`](file:///c:/Users/mwien/Documents/One%20drive2/OneDrive/Desktop/Arbeit%20prog/Web%20Development/entwuerfe/current_model/ui_sandbox/Currentsituation_sandbox/contract/tab_supplier.py) |
| **Sub-Tab 3: Metering & Taxes** | 3-Zone layout for Pillar 3 telemetry & Pillar 4 statutory taxes/VAT with live percentage levy calculation in Zone B sub-ledger & Single-Utility English bundling labels | [`ui_sandbox/Currentsituation_sandbox/contract/tab_metering.py`](file:///c:/Users/mwien/Documents/One%20drive2/OneDrive/Desktop/Arbeit%20prog/Web%20Development/entwuerfe/current_model/ui_sandbox/Currentsituation_sandbox/contract/tab_metering.py) |
| **Sub-Tab 4: Executive Overview** | 4-Pillar Executive Cost Summary Table, payment schedule & 15-Year TCO | [`ui_sandbox/Currentsituation_sandbox/contract/tab_overview.py`](file:///c:/Users/mwien/Documents/One%20drive2/OneDrive/Desktop/Arbeit%20prog/Web%20Development/entwuerfe/current_model/ui_sandbox/Currentsituation_sandbox/contract/tab_overview.py) |
| **Sub-Tab 5: Classic Invoice View** | Commercial utility bill replica with cent-exact 4-Pillar reconciliation & Multi-Period PDF Exporter | [`ui_sandbox/Currentsituation_sandbox/contract/tab_invoice_experimental.py`](file:///c:/Users/mwien/Documents/One%20drive2/OneDrive/Desktop/Arbeit%20prog/Web%20Development/entwuerfe/current_model/ui_sandbox/Currentsituation_sandbox/contract/tab_invoice_experimental.py) |
| **Sandbox Financial & DSO Charts** | Plotly charts with non-overlapping top margins (`t=90`), DSO monthly cost stacked bar & DSO cost share donut | [`ui_sandbox/Currentsituation_sandbox/contract/charts.py`](file:///c:/Users/mwien/Documents/One%20drive2/OneDrive/Desktop/Arbeit%20prog/Web%20Development/entwuerfe/current_model/ui_sandbox/Currentsituation_sandbox/contract/charts.py) |
| **Contract Switch Sandbox** | Self-contained Twin-Contract Workbench & Cost Comparison (Contract 1, Contract 2 auto-cloned, 4-Pillar Delta Analytics) | [`ui_sandbox/NewContract_sandbox/`](file:///c:/Users/mwien/Documents/One%20drive2/OneDrive/Desktop/Arbeit%20prog/Web%20Development/entwuerfe/current_model/ui_sandbox/NewContract_sandbox/) |
| **Contract Switch App** | Standalone Streamlit entrypoint for Contract Switch Sandbox (3 tabs: Contract 1, Contract 2, Cost Comparison with state cloning & Streamlit widget policy compliance) | [`ui_sandbox/NewContract_sandbox/app.py`](file:///c:/Users/mwien/Documents/One%20drive2/OneDrive/Desktop/Arbeit%20prog/Web%20Development/entwuerfe/current_model/ui_sandbox/NewContract_sandbox/app.py) |
| **Contract Switch Engine** | 4-Pillar Delta KPIs, stacked bar comparison, 12-month grouped bill series, audit table & 15Y TCO | [`ui_sandbox/NewContract_sandbox/contract_comparison_engine.py`](file:///c:/Users/mwien/Documents/One%20drive2/OneDrive/Desktop/Arbeit%20prog/Web%20Development/entwuerfe/current_model/ui_sandbox/NewContract_sandbox/contract_comparison_engine.py) |
| **BESS Sandbox** | Self-contained Battery Energy Storage System (BESS) peak shaving, 4-Pillar bill comparison & 15Y TCO laboratory | [`ui_sandbox/BESS_sandbox/`](file:///c:/Users/mwien/Documents/One%20drive2/OneDrive/Desktop/Arbeit%20prog/Web%20Development/entwuerfe/current_model/ui_sandbox/BESS_sandbox/) |
| **BESS Sandbox App** | Standalone Streamlit entrypoint for BESS Peak Shaving, Bill Comparison & 15Y TCO Sandbox (4 tabs) | [`ui_sandbox/BESS_sandbox/app.py`](file:///c:/Users/mwien/Documents/One%20drive2/OneDrive/Desktop/Arbeit%20prog/Web%20Development/entwuerfe/current_model/ui_sandbox/BESS_sandbox/app.py) |
| **BESS Sandbox Engine** | Multi-peak cluster sizing, simultaneous 4-criterion bottleneck audit & Pareto tradeoff engine | [`ui_sandbox/BESS_sandbox/sandbox_bess_engine.py`](file:///c:/Users/mwien/Documents/One%20drive2/OneDrive/Desktop/Arbeit%20prog/Web%20Development/entwuerfe/current_model/ui_sandbox/BESS_sandbox/sandbox_bess_engine.py) |
| **BESS Sandbox Charts** | Synchronized 2-in-1 dispatch/SoC subplots (shared x-axes) & interactive Pareto tradeoff curves | [`ui_sandbox/BESS_sandbox/sandbox_charts.py`](file:///c:/Users/mwien/Documents/One%20drive2/OneDrive/Desktop/Arbeit%20prog/Web%20Development/entwuerfe/current_model/ui_sandbox/BESS_sandbox/sandbox_charts.py) |
| **BESS Benchmark Presets** | Rotterdam Stedin WKO (110 kW), EDEMSA Mendoza T2 RMT (430 kW), Liander AC4b & Enexis MS-D presets | [`ui_sandbox/BESS_sandbox/baseline_presets.py`](file:///c:/Users/mwien/Documents/One%20drive2/OneDrive/Desktop/Arbeit%20prog/Web%20Development/entwuerfe/current_model/ui_sandbox/BESS_sandbox/baseline_presets.py) |
| **BESS Problem View** | Tab 1: Current situation facility load diagnostics, 1:1 CSV load ingestion & validation pipeline & grid limit preview | [`ui_sandbox/BESS_sandbox/view_problem.py`](file:///c:/Users/mwien/Documents/One%20drive2/OneDrive/Desktop/Arbeit%20prog/Web%20Development/entwuerfe/current_model/ui_sandbox/BESS_sandbox/view_problem.py) |
| **BESS Solution View** | Tab 2: 100% zero-deficit reference, manual 0.5C form, Pareto curve, 4 bottlenecks & synced 2-in-1 chart | [`ui_sandbox/BESS_sandbox/view_technical.py`](file:///c:/Users/mwien/Documents/One%20drive2/OneDrive/Desktop/Arbeit%20prog/Web%20Development/entwuerfe/current_model/ui_sandbox/BESS_sandbox/view_technical.py) |
| **BESS Bill Comparison View** | Tab 3: Side-by-Side Baseline vs. With-BESS 4-Pillar Electricity Bill & Profile Comparison + PDF Report Export | [`ui_sandbox/BESS_sandbox/view_bill_comparison.py`](file:///c:/Users/mwien/Documents/One%20drive2/OneDrive/Desktop/Arbeit%20prog/Web%20Development/entwuerfe/current_model/ui_sandbox/BESS_sandbox/view_bill_comparison.py) |
| **BESS Financial View** | Tab 4: Avoided grid upgrade CAPEX & transformer rent vs. BESS 15Y TCO | [`ui_sandbox/BESS_sandbox/view_financial.py`](file:///c:/Users/mwien/Documents/One%20drive2/OneDrive/Desktop/Arbeit%20prog/Web%20Development/entwuerfe/current_model/ui_sandbox/BESS_sandbox/view_financial.py) |
| **Solar Sandbox** | Self-contained Solar PV simulation, Hockey-Stick auto-sizing & pure plant economics (LCOE) workbench | [`ui_sandbox/Solar_sandbox/`](file:///c:/Users/mwien/Documents/One%20drive2/OneDrive/Desktop/Arbeit%20prog/Web%20Development/entwuerfe/current_model/ui_sandbox/Solar_sandbox/) |
| **Solar Sandbox App** | Standalone Streamlit entrypoint for Solar PV Workbench (Tab 1: Load Profile Ingestion, Tab 2: Standalone Solar PV & Financials 1:1 with main app, Tab 3: Load Coupling & Hockey-Stick Sizing) | [`ui_sandbox/Solar_sandbox/app.py`](file:///c:/Users/mwien/Documents/One%20drive2/OneDrive/Desktop/Arbeit%20prog/Web%20Development/entwuerfe/current_model/ui_sandbox/Solar_sandbox/app.py) |
| **Solar Sandbox Engine** | 35,040-step PV yield, direct self-consumption, Hockey-Stick Pareto tradeoff curve & pure plant economics | [`ui_sandbox/Solar_sandbox/solar_sandbox_engine.py`](file:///c:/Users/mwien/Documents/One%20drive2/OneDrive/Desktop/Arbeit%20prog/Web%20Development/entwuerfe/current_model/ui_sandbox/Solar_sandbox/solar_sandbox_engine.py) |
| **Hybrid Solar+BESS Sandbox** | Standalone 4-Tab Hybrid Solar PV + BESS Workbench (Load Profile, Solar Site & Hockey-Stick, 3-Tier BESS Sizing & Coupled Dispatch, Combined Plant Economics & Contract) | [`ui_sandbox/SolarBESS_sandbox/`](file:///c:/Users/mwien/Documents/One%20drive2/OneDrive/Desktop/Arbeit%20prog/Web%20Development/entwuerfe/current_model/ui_sandbox/SolarBESS_sandbox/) |
| **Hybrid Sandbox App** | Standalone Streamlit entrypoint for Hybrid Solar PV + BESS Workbench (4 tabs) | [`ui_sandbox/SolarBESS_sandbox/app.py`](file:///c:/Users/mwien/Documents/One%20drive2/OneDrive/Desktop/Arbeit%20prog/Web%20Development/entwuerfe/current_model/ui_sandbox/SolarBESS_sandbox/app.py) |
| **Hybrid Sandbox Engine** | 35,040-step coupled PV+BESS dispatch, 3-tier BESS pre-dimensioning, dual-strategy comparison, synergy benchmark & 15Y combined plant LCOE | [`ui_sandbox/SolarBESS_sandbox/solar_bess_sandbox_engine.py`](file:///c:/Users/mwien/Documents/One%20drive2/OneDrive/Desktop/Arbeit%20prog/Web%20Development/entwuerfe/current_model/ui_sandbox/SolarBESS_sandbox/solar_bess_sandbox_engine.py) |
| **Generator Sandbox** | Standalone Peaking Generator & Grid Congestion Workbench (The Perfect Generator, Fuel Economics & Master Integration) | [`ui_sandbox/Generator_sandbox/`](file:///c:/Users/mwien/Documents/One%20drive2/OneDrive/Desktop/Arbeit%20prog/Web%20Development/entwuerfe/current_model/ui_sandbox/Generator_sandbox/) |
| **Generator Sandbox App** | Standalone Streamlit entrypoint for Generator Sandbox (Tab 1: Load Baseline, Tab 2: Sizing, Ideal Peaker & Visual Dispatch Suite, Tab 3: Parametric Capacity Sweep & Master Integration) | [`ui_sandbox/Generator_sandbox/app.py`](file:///c:/Users/mwien/Documents/One%20drive2/OneDrive/Desktop/Arbeit%20prog/Web%20Development/entwuerfe/current_model/ui_sandbox/Generator_sandbox/app.py) |
| **Generator Sandbox Engine** | 35,040-step Willans fuel model, Ideal Generator dimensioning diagnostic, parametric capacity sweep & interactive Plotly figures | [`ui_sandbox/Generator_sandbox/generator_sandbox_engine.py`](file:///c:/Users/mwien/Documents/One%20drive2/OneDrive/Desktop/Arbeit%20prog/Web%20Development/entwuerfe/current_model/ui_sandbox/Generator_sandbox/generator_sandbox_engine.py) |
| **Combined System Sandbox** | Clean Screen Policy reference workbench uniting Grid, Solar, Battery, Generator, and Lazy Financials in a modularized 3-Level layout (`engine/`, `charts/`, `views/` subpackages behind lean facades, all files <= 950 lines) | [`ui_sandbox/Combined_sandbox/`](file:///c:/Users/mwien/Documents/One%20drive2/OneDrive/Desktop/Arbeit%20prog/Web%20Development/entwuerfe/current_model/ui_sandbox/Combined_sandbox/) |
| **Combined Sandbox App** | Lean Streamlit entrypoint wiring Top `Save / Load Scenario` persistence header, Level 1 Overview Bar, Level 2 7 Modular Sub-Tabs (incl. `7. Scenario Comparison`), and Level 3 Permanent Master Output plus 15-minute simulation fingerprint caching (with colocated [`requirements.txt`](file:///c:/Users/mwien/Documents/One%20drive2/OneDrive/Desktop/Arbeit%20prog/Web%20Development/entwuerfe/current_model/ui_sandbox/Combined_sandbox/requirements.txt) for Streamlit Cloud subfolder deployments) | [`ui_sandbox/Combined_sandbox/app.py`](file:///c:/Users/mwien/Documents/One%20drive2/OneDrive/Desktop/Arbeit%20prog/Web%20Development/entwuerfe/current_model/ui_sandbox/Combined_sandbox/app.py) |
| **Combined Sandbox Views** | Modular UI subpackage (`state_and_helpers.py`, `scenario_persistence_bar.py`, `level1_overview_bar.py`, `subtab1_consumption.py` .. `subtab6_isolated_pillars.py`, `subtab6_financials_bill_and_hardware.py`, `subtab6_hardware_costs.py`, `subtab6_financials_overview.py`, `subtab7_scenario_comparison.py`, `level3_master_output.py`, `level3_phase_overview.py`) with Top-Header `Save / Load Scenario` `.dracscen` popover (download/upload + 1-click `saved_scenarios/` library), 1-Click activation, unified `CAPEX`/`OPEX`/`Current Situation`/`Payback Period` display terminology & European number formatting, selectable Solar weather data source (`Specific Year` default `2025` vs. `PVGIS TMY`), bidirectional Solar `kWp <-> %` sizing sync & clarified `Your Solar System at a Glance` (`Annual Production vs. Demand`), optional `Disable Inverter AC Limit (100% Unclipped Output)` toggle, consumption-independent `Solar Production` expander (4 clipping/yield KPIs, dedicated WebGL chart with hover phase energies & `Daily Solar Production Log`), Level 3 `Customize Chart Colors`, collapsible Level 3 `Dispatch & Interaction Rules` expander (Rules 1–3 with live summary directly above the Power Flow chart, leaving Sub-Tab `5. System Overview` focused on Supply Mix, Utilization & Coordinated Right-Sizing), & unified `@st.fragment` `Event Overview & Explorer` (`level3_phase_overview.py`: 4-row At-a-Glance summary, `st.form` filters by `Event Types`, 4 tabs across Grid Excess, Solar & Battery, inline `Show Selected Event in Overview` chart, and explicit `Zoom Main Chart to Selected Event` / `Reset Main Chart Zoom`), plain-language Battery `1. Recommended Battery Size` summary table + coverage-driven Quick Apply (`100% Zero-Overload`, `Sweet Spot`, and `Preliminary` single-phase Excel verification preset referencing both gross nameplate kWh and raw net single-phase kWh) + collapsible `@st.fragment` `Smart Battery Sizing (Coverage vs. Capacity Tradeoff)` expander (fixed 100% max peak inverter power across `0–100%` overload coverage) + `0.5 C Lock` / Quick-Size widget synchronization, `Without Generator (Default) / With Generator` BESS sizing & limit-check switch, `st.form` isolation, Single-Utility / 4-Part Bill mode & `Currentsituation_sandbox` sync, Sub-Tab `6` lazy segmented views (`st.segmented_control`), per-component non-destructive pricing mode switchers (Turnkey / Detailed / Lump-Sum), Subsidies / Tax Incentives (EIA/KIA/ISDE), flexible `5–30`-year horizon with cyclic BESS repowering, optional PV inverter replacement & residual value, unified default `Inflation (% p.a.)` (with optional split escalation toggle), nominal/real plausibility check, Sub-Tab `6.2` Technical Profiles, optional active-months-only Generator Rental, component-wise EUR-to-ARS default scaling, `> 0` Lump-Sum CAPEX/OPEX Overrides & Pure-Cost Sub-Ledgers inside `@st.fragment`, and Sub-Tab `7` (`@st.fragment` Scenario A vs. Scenario B vs. Current Situation snapshot manager, 1-Click Quick-Generate A/B Preset Pair, Consistency Guard & 1-Click Live Editor restore) | [`ui_sandbox/Combined_sandbox/views/`](file:///c:/Users/mwien/Documents/One%20drive2/OneDrive/Desktop/Arbeit%20prog/Web%20Development/entwuerfe/current_model/ui_sandbox/Combined_sandbox/views/) |
| **Combined Sandbox Engine** | Backward-compatible facade (`combined_sandbox_engine.py`) re-exporting all dataclasses (`CombinedScenarioSnapshot` incl. compact `np.float32` 15-min dispatch vectors `dispatch_f32_dict`, `BatteryCoveragePoint`, `BatteryCoverageCurveResult`), presets (incl. `resolve_generator_fuel_curve` from `FUEL_SPECS`), centralized pure-Python European formatting & 1-line rollback toggle (`engine/formatting.py`: `USE_EU_NUMBER_FORMAT`, `fmt_num`, `fmt_curr`, `get_plotly_separators`), 35,040-step coupled dispatch, sizing (with `Without/With Generator` coupled BESS evaluation, Smart Coverage fixed-peak sizing `compute_battery_coverage_curve`, & `TMY`/`Single Year` weather forwarding), utilization (incl. consumption-independent `compute_standalone_solar_production_summary`), vectorized BESS, Solar, Grid Excess & unified phase overview segmentation (`extract_bess_phase_events`, `summarize_bess_window_energy`, `extract_combined_solar_phase_events`, `extract_standalone_solar_phase_events`, `summarize_solar_window_energy`, `extract_grid_excess_phase_events`, `summarize_grid_excess_window_energy`, `build_unified_phase_overview`, `build_phase_summary_table`, `filter_and_sort_unified_phases`, `compute_event_chart_focus_window`), tariff & financial functions, lightweight `1..N`-ready Scenario A/B snapshot/comparison logic (`SCENARIO_COMPARISON_PALETTE`, `normalize_scenario_list`, `build_ab_comparison_matrix_df`, `build_multi_scenario_leaderboard_df`, `compute_incremental_bwl_evaluation`, `compute_snapshot_bwl_extensions`, `build_segmented_comparison_tables`, and `snapshot_to_sim_view`), and instant `.dracscen` bundle & library persistence (`scenario_bundle_io.py`: `build_scenario_bundle_bytes`, `load_scenario_bundle_bytes`, `list_library_scenarios`, `save_bundle_to_library`, `load_bundle_from_library`, `delete_bundle_from_library`, `_UNIT_SOLAR_CACHE` pre-warming) from `engine/` (`models_and_presets.py`, `technology_registry.py`, `formatting.py`, `solar_and_sizing.py`, `bess_coverage_tradeoff.py`, `dispatch_simulation.py`, `utilization_and_tables.py`, `bess_phase_events.py`, `solar_phase_events.py`, `grid_excess_phase_events.py`, `phase_overview_engine.py`, `tariff_presets.py`, `cashflow_lifecycle.py` incl. per-component Solar/BESS/Generator degradation with cyclic repowering SoH reset, flexible `5–30`-year horizon, PV inverter replacement, residual value & non-double-counted System LCOE, `financial_engine.py` incl. subsidy credits, period-scaled isolated O&M & compliance-gated transformer rent savings, `scenario_comparison_engine.py`, `scenario_tables_and_profiles.py`, `scenario_bundle_io.py`, `scenario_bundle_serializers.py`) | [`ui_sandbox/Combined_sandbox/engine/`](file:///c:/Users/mwien/Documents/One%20drive2/OneDrive/Desktop/Arbeit%20prog/Web%20Development/entwuerfe/current_model/ui_sandbox/Combined_sandbox/engine/) |
| **Combined Sandbox Charts** | Backward-compatible facade (`combined_charts.py`) re-exporting all WebGL 15-min dispatch/SoC & dedicated `Solar Production` vs. `Solar Total Potential` charts (with Tab-1-aligned leading/trailing gap trimming & interior gap compaction via `trim_and_compact_gap_series`, full-period default view for `<= 31`-day profiles and deepest-SoC-dip focus for longer battery profiles, default red above-limit `Grid Excess (Above Limit)` fill along `Grid Import`, optional `visible="legendonly"` zero-based `Grid Excess (kW)` toggle, active BESS, Solar & Grid Excess phase energy hover enrichment, above-limit-aligned `kWh` peak labels via `phase_overlay_helpers.py`, phase focus highlight & inline preview via `phase_focus_charts.py`, interactive BESS coverage trade-off curve via `bess_coverage_charts.py`, and `separators=get_plotly_separators()`), Supply Mix Donut & Utilization Bars, 2-panel 15Y Amortization & Annual Cashflow Comparison / Waterfall / Cashflow, 6 isolated breakdown charts, `1..N`-ready Scenario Comparison & Y-axis sync utilities, and fingerprint-keyed Plotly figure caching & JSON pre-builder (`figure_cache.py`: `get_or_build_figure`, `prebuild_scenario_figures`, `serialize_figure_cache_to_json_map`, `deserialize_figure_cache_from_json_map`) from `charts/` (`dispatch_and_mix_charts.py`, `phase_overlay_helpers.py`, `phase_focus_charts.py`, `bess_coverage_charts.py`, `financial_overview_charts.py`, `financial_isolated_charts.py`, `scenario_comparison_charts.py`, `scenario_profile_charts.py`, `figure_cache.py`) | [`ui_sandbox/Combined_sandbox/charts/`](file:///c:/Users/mwien/Documents/One%20drive2/OneDrive/Desktop/Arbeit%20prog/Web%20Development/entwuerfe/current_model/ui_sandbox/Combined_sandbox/charts/) |
| **Combined Excel Exporter** | 4-Sheet (or 5-Sheet with optional `Scenario Comparison` tab when snapshots are saved) `.xlsx` verification workbook generator (`Summary & KPIs` incl. Hardware Cost Basis, Implied Unit Benchmarks & 4-Bottleneck Table, `15-Min Dispatch`, `Monthly Balance`, `Cost & Tariffs` incl. 15-Year Cashflow Table with strict Lazy-Financials guard, and `Scenario Comparison`) with lazy on-demand `openpyxl` import | [`ui_sandbox/Combined_sandbox/combined_excel_exporter.py`](file:///c:/Users/mwien/Documents/One%20drive2/OneDrive/Desktop/Arbeit%20prog/Web%20Development/entwuerfe/current_model/ui_sandbox/Combined_sandbox/combined_excel_exporter.py) |
| **Combined PDF Feasibility Exporter** | Modular DRACBV-branded A4 Feasibility Study PDF generator (`pdf_report/report_builder.py`, `chart_snapshots.py`, `templates_and_css.py`) with lazy on-demand `weasyprint` import, graceful `kaleido` PNG fallback, and DRACBV letterhead assets (`assets/`), triggered inside Sub-Tab 6.3 `@st.fragment` | [`ui_sandbox/Combined_sandbox/pdf_report/`](file:///c:/Users/mwien/Documents/One%20drive2/OneDrive/Desktop/Arbeit%20prog/Web%20Development/entwuerfe/current_model/ui_sandbox/Combined_sandbox/pdf_report/) |
| **Combined Sandbox Views** | Modular UI subpackage (`state_and_helpers.py`, `scenario_persistence_bar.py`, `level1_overview_bar.py`, `subtab1_consumption.py` .. `subtab6_isolated_pillars.py`, `subtab6_financials_bill_and_hardware.py`, `subtab6_hardware_costs.py`, `subtab6_financials_overview.py`, `subtab7_scenario_comparison.py`, `level3_master_output.py`, `level3_phase_overview.py`) with Top-Header `Save / Load Scenario` `.dracscen` popover (download/upload + 1-click `saved_scenarios/` library), lazy-evaluation early exits on inactive Solar/Battery/Generator/Financials subtabs (plus Solar pre-activation Location & Weather configuration form, opt-in Solar Production Chart & Daily Log, opt-in Folium map, and opt-in Level 3 `Event Overview & Explorer`), Subtab 1 streamlined 2-card neutral KPI header (`Peak Demand` & `Overload above Grid Limit`) + `@st.fragment` `Data Quality, Gap Repair & Year Extension` workbench (`comb_repaired_load_series` non-destructive state isolation, DST & suspicious 0-kW drop detection, Linear Micro-Gap / Pre-Post Calendar Stitching / Auto-Hybrid imputation, opt-in `allow_long_gaps` (`> 21 days`) stitching inside a bordered settings panel, neutral 2-card diagnostic + 3-card preview KPI strips (`Measured Data`, `Detected Gaps`, `Resulting Peak Demand`, `Repaired Data Share`, `Annual Energy Uncertainty` with `Shape/Peak Confidence`) with zero stacked warning banners, `"How Gap Repair, Year Extension & Accuracy Work"` plain-language formula explainer with live calculation breakdown, simplified 2-option `Full-Year Extension (365 Days)` (`Keep Measured Period Only` vs. `Extend to Full Year (Repeat Typical Week)`, E3 removed from UI), live downsampled preview & explicit `Apply to Simulation` / `Reset to Raw`), 1-Click activation, unified `CAPEX`/`OPEX`/`Current Situation`/`Payback Period` display terminology & European number formatting, selectable Solar weather data source (`Specific Year` default `2025` vs. `PVGIS TMY`), bidirectional Solar `kWp <-> %` sizing sync & clarified `Your Solar System at a Glance` (`Annual Production vs. Demand`), optional `Disable Inverter AC Limit (100% Unclipped Output)` toggle, consumption-independent `Solar Production` expander (4 clipping/yield KPIs, dedicated WebGL chart with hover phase energies & `Daily Solar Production Log`), Level 3 `Customize Chart Colors`, collapsible Level 3 `Dispatch & Interaction Rules` expander (Rules 1–3 with live summary directly above the Power Flow chart, leaving Sub-Tab `5. System Overview` focused on Supply Mix, Utilization & Coordinated Right-Sizing), & unified `@st.fragment` `Event Overview & Explorer` (`level3_phase_overview.py`: 4-row At-a-Glance summary, `st.form` filters by `Event Types`, 4 tabs across Grid Excess, Solar & Battery, inline `Show Selected Event in Overview` chart, and explicit `Zoom Main Chart to Selected Event` / `Reset Main Chart Zoom`), immediate Battery `1. Recommended Battery Size` summary & Quick Apply (`100% Zero-Overload` and `Preliminary` single-phase Excel verification preset referencing both gross nameplate kWh and raw net single-phase kWh) + lazy opt-in `Smart Battery Sizing (Coverage vs. Capacity Tradeoff)` 16-point curve & Sweet Spot quick-apply (fixed 100% max peak inverter power across `0–100%` overload coverage) + `0.5 C Lock` / Quick-Size widget synchronization, `Without Generator (Default) / With Generator` BESS sizing & limit-check switch, `st.form` isolation, Single-Utility / 4-Part Bill mode & `Currentsituation_sandbox` sync, Sub-Tab `6` lazy segmented views (`st.segmented_control`), per-component non-destructive pricing mode switchers (Turnkey / Detailed / Lump-Sum), Subsidies / Tax Incentives (EIA/KIA/ISDE), flexible `5–30`-year horizon with cyclic BESS repowering, optional PV inverter replacement & residual value, unified default `Inflation (% p.a.)` (with optional split escalation toggle), nominal/real plausibility check, Sub-Tab `6.2` Technical Profiles, optional active-months-only Generator Rental, component-wise EUR-to-ARS default scaling, `> 0` Lump-Sum CAPEX/OPEX Overrides & Pure-Cost Sub-Ledgers inside `@st.fragment`, and Sub-Tab `7` (`@st.fragment` Scenario A vs. Scenario B vs. Current Situation snapshot manager, 1-Click Quick-Generate A/B Preset Pair, Consistency Guard & 1-Click Live Editor restore) | [`ui_sandbox/Combined_sandbox/views/`](file:///c:/Users/mwien/Documents/One%20drive2/OneDrive/Desktop/Arbeit%20prog/Web%20Development/entwuerfe/current_model/ui_sandbox/Combined_sandbox/views/) |
| **Combined Sandbox Engine** | Backward-compatible facade (`combined_sandbox_engine.py`) re-exporting all dataclasses (`CombinedScenarioSnapshot` incl. compact `np.float32` 15-min dispatch vectors `dispatch_f32_dict`, `BatteryCoveragePoint`, `BatteryCoverageCurveResult`, `LoadQualityDiagnosis`, `LoadRepairConfig`, `LoadRepairResult`), presets (incl. `resolve_generator_fuel_curve` from `FUEL_SPECS`), centralized pure-Python European formatting & 1-line rollback toggle (`engine/formatting.py`: `USE_EU_NUMBER_FORMAT`, `fmt_num`, `fmt_curr`, `get_plotly_separators`), pure-NumPy load quality diagnosis with vectorized `groupby` slot medians, gap imputation (`linear_micro`, `stitch`, `auto_hybrid`, optional `allow_long_gaps > 21d`), mathematical accuracy/uncertainty evaluation (`accuracy_assessment`), and short-profile year extension (`weekly_tiling`, `monthly_bill_energy`) with `uint8` `provenance_mask` & full metadata recomputation (`load_repair_and_extension.py`), 35,040-step coupled dispatch with NumPy fast-path when BESS & Generator are inactive (`dispatch_simulation.py`), sizing (with `Without/With Generator` coupled BESS evaluation, Smart Coverage fixed-peak sizing `compute_battery_coverage_curve`, & `TMY`/`Single Year` weather forwarding), utilization (incl. consumption-independent `compute_standalone_solar_production_summary`), vectorized BESS, Solar, Grid Excess & unified phase overview segmentation (`extract_bess_phase_events`, `summarize_bess_window_energy`, `extract_combined_solar_phase_events`, `extract_standalone_solar_phase_events`, `summarize_solar_window_energy`, `extract_grid_excess_phase_events`, `summarize_grid_excess_window_energy`, `build_unified_phase_overview`, `build_phase_summary_table`, `filter_and_sort_unified_phases`, `compute_event_chart_focus_window`), tariff & financial functions, lightweight `1..N`-ready Scenario A/B snapshot/comparison logic (`SCENARIO_COMPARISON_PALETTE`, `normalize_scenario_list`, `build_ab_comparison_matrix_df`, `build_multi_scenario_leaderboard_df`, `compute_incremental_bwl_evaluation`, `compute_snapshot_bwl_extensions`, `build_segmented_comparison_tables`, and `snapshot_to_sim_view`), and instant `.dracscen` bundle & library persistence (`scenario_bundle_io.py`: `build_scenario_bundle_bytes`, `load_scenario_bundle_bytes`, `list_library_scenarios`, `save_bundle_to_library`, `load_bundle_from_library`, `delete_bundle_from_library`, `_UNIT_SOLAR_CACHE` pre-warming, backward-compatible `load_provenance_mask` & `load_repair_metadata`) from `engine/` (`models_and_presets.py`, `technology_registry.py`, `formatting.py`, `load_repair_and_extension.py`, `solar_and_sizing.py`, `bess_coverage_tradeoff.py`, `dispatch_simulation.py`, `utilization_and_tables.py`, `bess_phase_events.py`, `solar_phase_events.py`, `grid_excess_phase_events.py`, `phase_overview_engine.py`, `tariff_presets.py`, `cashflow_lifecycle.py` incl. per-component Solar/BESS/Generator degradation with cyclic repowering SoH reset, flexible `5–30`-year horizon, PV inverter replacement, residual value & non-double-counted System LCOE, `financial_engine.py` incl. subsidy credits, period-scaled isolated O&M & compliance-gated transformer rent savings, `scenario_comparison_engine.py`, `scenario_tables_and_profiles.py`, `scenario_bundle_io.py`, `scenario_bundle_serializers.py`) | [`ui_sandbox/Combined_sandbox/engine/`](file:///c:/Users/mwien/Documents/One%20drive2/OneDrive/Desktop/Arbeit%20prog/Web%20Development/entwuerfe/current_model/ui_sandbox/Combined_sandbox/engine/) |
| **Combined Sandbox Charts** | Backward-compatible facade (`combined_charts.py`) re-exporting all WebGL 15-min dispatch/SoC & dedicated `Solar Production` vs. `Solar Total Potential` charts (with Tab-1-aligned leading/trailing gap trimming & interior gap compaction via `trim_and_compact_gap_series`, gap-masked `create_consumption_baseline_figure` with `connectgaps=False` & `create_load_repair_preview_figure` min-max preview, full-period default view for `<= 31`-day profiles and deepest-SoC-dip focus for longer battery profiles, default red above-limit `Grid Excess (Above Limit)` fill along `Grid Import`, optional `visible="legendonly"` zero-based `Grid Excess (kW)` toggle, active BESS, Solar & Grid Excess phase energy hover enrichment, above-limit-aligned `kWh` peak labels via `phase_overlay_helpers.py`, phase focus highlight & inline preview via `phase_focus_charts.py`, interactive BESS coverage trade-off curve via `bess_coverage_charts.py`, and `separators=get_plotly_separators()`), Supply Mix Donut & Utilization Bars, 2-panel 15Y Amortization & Annual Cashflow Comparison / Waterfall / Cashflow, 6 isolated breakdown charts, `1..N`-ready Scenario Comparison & Y-axis sync utilities, and fingerprint-keyed Plotly figure caching & JSON pre-builder (`figure_cache.py`: `get_or_build_figure`, `prebuild_scenario_figures`, `serialize_figure_cache_to_json_map`, `deserialize_figure_cache_from_json_map`) from `charts/` (`dispatch_and_mix_charts.py`, `phase_overlay_helpers.py`, `phase_focus_charts.py`, `bess_coverage_charts.py`, `financial_overview_charts.py`, `financial_isolated_charts.py`, `scenario_comparison_charts.py`, `scenario_profile_charts.py`, `figure_cache.py`) | [`ui_sandbox/Combined_sandbox/charts/`](file:///c:/Users/mwien/Documents/One%20drive2/OneDrive/Desktop/Arbeit%20prog/Web%20Development/entwuerfe/current_model/ui_sandbox/Combined_sandbox/charts/) |
| **Combined Excel Exporter** | 4-Sheet (or 5-Sheet with optional `Scenario Comparison` tab when snapshots are saved) `.xlsx` verification workbook generator (`Summary & KPIs` incl. Load Data Quality & Provenance, Hardware Cost Basis, Implied Unit Benchmarks & 4-Bottleneck Table, `15-Min Dispatch`, `Monthly Balance`, `Cost & Tariffs` incl. 15-Year Cashflow Table with strict Lazy-Financials guard, and `Scenario Comparison`) with lazy on-demand `openpyxl` import | [`ui_sandbox/Combined_sandbox/combined_excel_exporter.py`](file:///c:/Users/mwien/Documents/One%20drive2/OneDrive/Desktop/Arbeit%20prog/Web%20Development/entwuerfe/current_model/ui_sandbox/Combined_sandbox/combined_excel_exporter.py) |
| **Combined PDF Feasibility Exporter** | Modular DRACBV-branded A4 Feasibility Study PDF generator (`pdf_report/report_builder.py`, `chart_snapshots.py`, `templates_and_css.py`) with lazy on-demand `weasyprint` import, graceful `kaleido` PNG fallback, Load Data Quality & Provenance table row, and DRACBV letterhead assets (`assets/`), triggered inside Sub-Tab 6.3 `@st.fragment` | [`ui_sandbox/Combined_sandbox/pdf_report/`](file:///c:/Users/mwien/Documents/One%20drive2/OneDrive/Desktop/Arbeit%20prog/Web%20Development/entwuerfe/current_model/ui_sandbox/Combined_sandbox/pdf_report/) |
| **DRAC Design Blueprint Sandbox** | Isolated White & DRAC Green (`#7a9f48`) visual design-language blueprint (`app.py`, `theme.py`, `i18n.py` with `EN` default + `NL` / `ES` switcher, transparent `assets/drac_logo.png`) inspired by the DRACBV PDF Feasibility template, reusing live `Combined_sandbox` simulations and light-themed Plotly charts | [`ui_sandbox/Design_sandbox/`](file:///c:/Users/mwien/Documents/One%20drive2/OneDrive/Desktop/Arbeit%20prog/Web%20Development/entwuerfe/current_model/ui_sandbox/Design_sandbox/) |
| **Combined Sandbox Tests** | Unit tests verifying all 8 enable/disable combinations, Rules 1–3 (incl. Option D), Dual-Sizing (`Without Generator` default vs. `With Generator`), handoff tolerance, multi-peak cluster duration & usable kWh, generator diagnostic metrics, utility presets, avoided CAPEX offset, `> 0` lump-sum CAPEX/OPEX overrides, repowering override, split 15Y degradation, 4-Bottleneck BESS Table, 4-Pillar Lazy Financials, 15Y Cashflow, 4-sheet Excel export, sub-meter aggregation, Grid Excess phase segmentation / hover explainers / `@st.fragment` log, single-source CSV & Solar summary updates, standalone continuous grid recharge, and BESS-standard WebGL synced chart layout | [`tests/test_combined_sandbox.py`](file:///c:/Users/mwien/Documents/One%20drive2/OneDrive/Desktop/Arbeit%20prog/Web%20Development/entwuerfe/current_model/tests/test_combined_sandbox.py) |
| **Load Repair & Extension Tests** | Unit tests & artificial gap-masking benchmark verifying `diagnose_load_profile` (micro/medium/long gaps, DST spring-forward, suspicious 0-kW drops), `linear_micro`/`stitch`/`auto_hybrid` imputation, E1 weekly tiling, E3 monthly-bill energy calibration, metadata recomputation (no financial double-extrapolation), `CRC32` fingerprints, and `.dracscen` provenance round-trip | [`tests/test_load_repair.py`](file:///c:/Users/mwien/Documents/One%20drive2/OneDrive/Desktop/Arbeit%20prog/Web%20Development/entwuerfe/current_model/tests/test_load_repair.py) |
| **Standalone Export Builder** | Reproducible non-destructive bundler exporting a pruned, path-isolated standalone copy of `Combined_sandbox` (with `_bootstrap.py`, root `app.py`, `Start_DRACBV_Energy_Simulator.bat`, `requirements.txt`, `run_tests.py`, and developer `README.md`) into `DRACBV_energy simulator/` | [`scripts/build_combined_standalone_export.py`](file:///c:/Users/mwien/Documents/One%20drive2/OneDrive/Desktop/Arbeit%20prog/Web%20Development/entwuerfe/current_model/scripts/build_combined_standalone_export.py) |
| **Export-Ready Standalone Simulator** | Clean, portable copy of the Combined System Sandbox ready to hand over, zip, or run independently without modifying the active `current_model` workspace | [`DRACBV_energy simulator/`](file:///c:/Users/mwien/Documents/One%20drive2/OneDrive/Desktop/Arbeit%20prog/Web%20Development/entwuerfe/current_model/DRACBV_energy%20simulator/) |
| **Status Quo 2025 Accounting Engine** | 5-Layer 2025 commercial electricity accounting engine & 14-criteria audit battery | [`ui_sandbox/Currentsituation_sandbox/engine/`](file:///c:/Users/mwien/Documents/One%20drive2/OneDrive/Desktop/Arbeit%20prog/Web%20Development/entwuerfe/current_model/ui_sandbox/Currentsituation_sandbox/engine/) |
| **Status Quo 2025 Tests** | Unit test suite validating 14 audit criteria, dual TOU commodity & AST isolation | [`tests/test_status_quo_2025.py`](file:///c:/Users/mwien/Documents/One%20drive2/OneDrive/Desktop/Arbeit%20prog/Web%20Development/entwuerfe/current_model/tests/test_status_quo_2025.py) |
| **Sandbox Architecture Doc** | Sandbox isolation rules, one-way dependency boundary & quick-start guide | [`ui_sandbox/README.md`](file:///c:/Users/mwien/Documents/One%20drive2/OneDrive/Desktop/Arbeit%20prog/Web%20Development/entwuerfe/current_model/ui_sandbox/README.md) |
| **Not In Use Archive** | Dedicated repository archive storing all inactive, superseded, or experimental labs, scripts, and shims | [`not in Use/`](file:///c:/Users/mwien/Documents/One%20drive2/OneDrive/Desktop/Arbeit%20prog/Web%20Development/entwuerfe/current_model/not%20in%20Use/) |
| **Archive Documentation** | Policy and inventory for retired modules (`monthly_baseline_lab`, `three_party_contract_lab`, `status_quo_2025` lab, shims) | [`not in Use/README.md`](file:///c:/Users/mwien/Documents/One%20drive2/OneDrive/Desktop/Arbeit%20prog/Web%20Development/entwuerfe/current_model/not%20in%20Use/README.md) |
| **Monthly Contract Tests** | Unit tests for monthly contract validity periods, resolution & billing | [`tests/test_monthly_contracts.py`](file:///c:/Users/mwien/Documents/One%20drive2/OneDrive/Desktop/Arbeit%20prog/Web%20Development/entwuerfe/current_model/tests/test_monthly_contracts.py) |
| **Dynamic Contract Tests** | Unit tests for dual-tier contract architecture, day-ahead spot pricing, and Enexis network tariffs | [`tests/test_dynamic_contract.py`](file:///c:/Users/mwien/Documents/One%20drive2/OneDrive/Desktop/Arbeit%20prog/Web%20Development/entwuerfe/current_model/tests/test_dynamic_contract.py) |
| **Sandbox Isolation Tests** | AST syntax guards & BESS sandbox physics test battery (exceedance, bottlenecks, Pareto, synced charts) | [`tests/test_ui_sandbox.py`](file:///c:/Users/mwien/Documents/One%20drive2/OneDrive/Desktop/Arbeit%20prog/Web%20Development/entwuerfe/current_model/tests/test_ui_sandbox.py) |
| **CSV Performance & Equivalence Tests** | Unit tests verifying fast CSV/timestamp parsing, staged preview & `usecols` filtering, NumPy dispatch fast-path equivalence, vectorized slot medians, solar POA transposition, and opt-in long-gap (`> 21d`) stitching with mathematical accuracy assessment | [`tests/test_csv_performance_and_equivalence.py`](file:///c:/Users/mwien/Documents/One%20drive2/OneDrive/Desktop/Arbeit%20prog/Web%20Development/entwuerfe/current_model/tests/test_csv_performance_and_equivalence.py) |
| **Automated Test Runner** | Regression & health-check runner (automated unit tests across all active modules) | [`run_tests.py`](file:///c:/Users/mwien/Documents/One%20drive2/OneDrive/Desktop/Arbeit%20prog/Web%20Development/entwuerfe/current_model/run_tests.py) |



---

## :material/account_tree: System Architecture & Workflow

The platform operates on a **1-to-N Scenario Paradigm**:
* **Base Scenario (`BaseScenario`):** Represents the immutable **Status Quo** benchmark (the facility's baseline load profile and current utility supply contract).
* **Sub-Scenarios (`SubScenario`):** Independent proposed intervention branches where users can activate any combination of hardware and commercial options:
  * Solar Photovoltaic Generation (`include_solar`)
  * Battery Energy Storage System (`include_bess`)
  * Alternative Grid Supply Tariff (`use_custom_grid_tariff`)
  * On-Site Peaking Generator (`include_generator`)
* **Project Container (`ProjectContainer`):** Multi-scenario workspace that serializes the complete state into `.dracproj` JSON bundles.

```mermaid
flowchart TD
    subgraph UI ["User Interface Layer (Streamlit)"]
        Sidebar["Sidebar: Scenario Controller & .dracproj I/O"]
        Tab1["Tab 1: Scenario Management & Decision Matrix"]
        Tab2["Tab 2: Consumption Baseline (Synthetic & CSV)"]
        Tab3["Tab 3: Current Contract (Status Quo)"]
        Tab4["Tab 4: DRACBV Peaking Simulator (Beta)"]
        
        subgraph DynamicTabs ["Dynamic Active Solution Tabs"]
            TabSolar["Solar PV Generation (if include_solar)"]
            TabBESS["Battery Storage BESS (if include_bess)"]
            TabTariff["Tariff Switch (if use_custom_grid_tariff)"]
            TabGen["Generator / Genset (if include_generator)"]
        end
    end

    subgraph Persistence ["Persistence Layer (.dracproj & .drac)"]
        ProjIO["Project I/O Engine (project_io.py)"]
        FileProj[".dracproj (Full Multi-Scenario Workspace)"]
        FileContract[".drac (Contract Schema)"]
        FileProfile[".drac (Profile Schema)"]
    end

    subgraph CoreEngines ["Core Calculation Engines"]
        SyntheticEngine["Synthetic Load Engine (24h / 365d)"]
        CSVEngine["CSV Parser & Time Processor"]
        BillingEngine["Contract Billing & Financial Engine"]
        SolarEngine["Solar Physics Engine (Perez Model)"]
        SolarFinEngine["Solar Financial Engine (LCOE/NPV)"]
        BESSEngine["BESS Dispatch Engine (15-min Shaving)"]
        BESSFinEngine["BESS Financial Engine (Capex & Savings)"]
        DRACBVEngine["DRACBV Peaking Engine (Genset Dispatch)"]
    end

    subgraph DataModels ["Domain Data Models"]
        ModelProj["ProjectContainer & SubScenario"]
        ModelLoad["SimpleConsumer & TimeWindow"]
        ModelContract["Contract (TOU & Taxes)"]
        ModelSolar["SolarPVConfig & SimulationResult"]
        ModelBESS["BESSConfig & BESSKPIs"]
        ModelGen["GeneratorConfig & GeneratorKPIs"]
    end

    Sidebar <--> ProjIO
    ProjIO <--> FileProj
    FileContract <--> Tab3
    FileProfile <--> Tab2

    Tab1 <--> CoreEngines
    Tab2 <--> SyntheticEngine
    Tab2 <--> CSVEngine
    Tab3 <--> BillingEngine
    TabSolar <--> SolarEngine
    TabSolar <--> SolarFinEngine
    TabBESS <--> BESSEngine
    TabBESS <--> BESSFinEngine
    Tab4 <--> DRACBVEngine
    TabGen <--> DRACBVEngine

    ProjIO --> ModelProj
    SyntheticEngine --> ModelLoad
    BillingEngine --> ModelContract
    SolarEngine --> ModelSolar
    BESSEngine --> ModelBESS
    DRACBVEngine --> ModelGen

    Tab2 -.->|Active Baseline Load| Tab1
    Tab3 -.->|Status Quo Rates| Tab1
    TabSolar -.->|Solar Generation| Tab1
    TabBESS -.->|BESS Dispatch| Tab1
    TabGen -.->|Generator Generation & Costs| Tab1
```

---

## :material/widgets: Dynamic Tab Navigation Architecture

The main entry point [`app.py`](file:///c:/Users/mwien/Documents/One%20drive2/OneDrive/Desktop/Arbeit%20prog/Web%20Development/entwuerfe/current_model/app.py) organizes navigation dynamically:

1. **Base Navigation Tabs (Always Rendered):**
   * **1. Scenario Management:** Central leaderboard, 15-year TCO curves, energy balances, and comparative analytics.
   * **2. Consumption (Baseline):** Profile definition via bottom-up synthetic simulation or real smart meter CSV ingestion.
   * **3. Current Contract (Status Quo):** Baseline electricity contract, TOU rates, capacity fees, and bill decomposition.
   * **4. Solar + BESS (Beta):** Standalone isolated Solar PV + BESS hybrid dispatch simulator.

2. **Dynamic Solution Module Tabs (Appended Based on Active Sub-Scenario):**
   * If `active_sub.include_solar == True`: **Solar PV Generation** tab appears.
   * If `active_sub.include_bess == True`: **Battery Storage (BESS)** tab appears.
   * If `active_sub.use_custom_grid_tariff == True`: **Tariff Switch / Alternative Contract** tab appears.
   * If `active_sub.include_generator == True`: **Generator / Genset** tab appears (Standalone Peaker or Hybrid Residual Backup).

If the active scenario is set to **Status Quo (Base Scenario)**, the application displays an active Status Quo banner and provides one-click branch buttons to switch to or create sub-scenario branches.

---

## :material/view_compact: Detailed Module Breakdown

### 1. Tab 1: Scenario Management & Executive Decision Matrix
* **Multi-Scenario Comparison View ([`ui/tab_comparison/view.py`](file:///c:/Users/mwien/Documents/One%20drive2/OneDrive/Desktop/Arbeit%20prog/Web%20Development/entwuerfe/current_model/ui/tab_comparison/view.py))**:
  * **Active Scenario Cards**: Instant visual switching between Status Quo and all configured sub-scenarios.
  * **Sub-Tab 1.1 Financial Benchmarks & Amortisation**:
    * Executive KPI Summary: Lowest Total Cost of Ownership (TCO), Highest 15-Year Savings, Fastest Payback, Maximum Autarky.
    * Parameter Delta Matrix: Direct comparison of hardware capacities (kWp PV, kWh BESS, kW Generator) and contract terms.
    * Scenario Ranking Leaderboard: Evaluates net present value (NPV), internal rate of return (IRR), and capital expenditure (CAPEX).
    * Scope-Adaptive 15-Year Cumulative Cost Curves: Switches between *Full Facility TCO* (including grid bills) and *Standalone Intervention Investment* views.
    * CAPEX vs. OPEX Capital Shift: Stacked bar chart contrasting operational utility spend against amortized capital investments.
    * Autarky & Payback Trade-off: Scatter plot identifying the economic sweet spot.
  * **Sub-Tab 1.2 Electrical Energy & Power Balance**:
    * Energy balance KPIs: Baseline demand, on-site solar generation, direct self-consumption, residual grid draw, surplus export.
    * Peak demand shaving ($\Delta kW$) and annual carbon emission reductions ($t\text{CO}_2/a$).
    * Annual energy balance bars and residual grid load duration comparison curves.

---

### 2. Tab 2: Consumption Baseline Modeling & Smart Meter Ingestion
* **Bottom-Up Synthetic Simulation ([`core/synthetic_engine.py`](file:///c:/Users/mwien/Documents/One%20drive2/OneDrive/Desktop/Arbeit%20prog/Web%20Development/entwuerfe/current_model/core/synthetic_engine.py), [`ui/tab1_consumption/synthetic/view.py`](file:///c:/Users/mwien/Documents/One%20drive2/OneDrive/Desktop/Arbeit%20prog/Web%20Development/entwuerfe/current_model/ui/tab1_consumption/synthetic/view.py))**:
  * **24-Hour Profile**: Generates 96 fifteen-minute power intervals ($kW$) for daily operational cycles.
  * **Full Year (365 Days / 35,040 Steps)**: Vectorized simulation applying day-of-week masks (Monday to Sunday), inrush startup spikes, monthly seasonal scaling factors (summer/winter variations), and system-wide custom holidays (automatically treated as Sunday schedules).
  * **Fingerprint-Cached Simulation & `@st.fragment` Isolation**: Caches `aggregate_synthetic_24h` and `aggregate_synthetic_year` results per consumer/holiday signature (`_compute_synthetic_baseline_cached`), while isolating `.drac` profile export naming (`_render_synthetic_export_fragment`) and horizon/grid-limit/chart rendering (`_render_synthetic_inspection_and_charts_fragment`) inside `@st.fragment` decorators so UI toggles never trigger full-page reruns or redundant 35,040-step aggregations.
* **Smart Meter CSV Parser & Pipeline ([`core/csv_parser.py`](file:///c:/Users/mwien/Documents/One%20drive2/OneDrive/Desktop/Arbeit%20prog/Web%20Development/entwuerfe/current_model/core/csv_parser.py), [`core/load_processor.py`](file:///c:/Users/mwien/Documents/One%20drive2/OneDrive/Desktop/Arbeit%20prog/Web%20Development/entwuerfe/current_model/core/load_processor.py), [`ui/tab1_consumption/csv_inspector/view.py`](file:///c:/Users/mwien/Documents/One%20drive2/OneDrive/Desktop/Arbeit%20prog/Web%20Development/entwuerfe/current_model/ui/tab1_consumption/csv_inspector/view.py))**:
  * Auto-detects delimiters (`,`, `;`, `\t`), European comma decimals (`1.234,56`), and multi-language timestamp formats (Spanish, English, German).
  * Automatically converts energy intervals into active power demand ($15\text{-min-kWh} \times 4 \to \text{kW}$).
  * Resamples and filters arbitrary date ranges with session-cached raw CSV parsing (`_get_parsed_raw_csv_cached`), cached gap detection (`detect_load_profile_gaps`), single-source column mapping in `st.form` (directly computing `Total_Demand_kW` without a secondary confirmation step), `@st.fragment`-isolated preview & grid-limit controls (`_render_csv_preview_and_limit_fragment`) keeping the Load Profile chart directly visible, and a compact lazy `@st.fragment` expander for the `Full-Year Reference Profile` (`_render_annual_calculation_profile_section`).
* **Grid Capacity Overload Analysis ([`models/grid_limit.py`](file:///c:/Users/mwien/Documents/One%20drive2/OneDrive/Desktop/Arbeit%20prog/Web%20Development/entwuerfe/current_model/models/grid_limit.py))**:
  * Evaluates load against contracted physical capacity limits, quantifying peak overload ($kW$), duration ($hours$), and excess energy ($kWh$).

---

### 3. Tab 3: Electricity Contract & Billing Engine
* **Two-Tier Contract Architecture (Regulated Grid vs. Energy Supply)**:
  * **Regulated Grid Operator Level (Infrastruktur / Netzkosten)**:
    * Fixed base charge (`base_monthly_fee`, $/month)
    * Contracted active capacity charge (`monthly_capacity_tariff`, $/kW/month for booked $GTV$)
    * Measured monthly peak demand charge (`demand_capacity_tariff`, $/kW/month)
    * Network volume tariff (`network_volume_tariff`, $/kWh, e.g. Enexis MS-D: 0.0250 €/kWh) levied on every imported kWh
    * Peak overload penalty rate (`peak_penalty_rate`, $/kW)
  * **Competitive Energy Supplier Level (Energiebezug / Markt)**:
    * Pricing model switch (`pricing_model`):
      * `"time_of_use"`: Fixed Time-of-Use intervals (*Peak/Pico*, *Shoulder/Resto*, *Off-Peak/Valle*) with overnight support.
      * `"day_ahead_dynamic"`: Direct coupling to wholesale spot market auction timeseries (EPEX Spot €/MWh).
    * Supplier margin / Opslag (`supplier_margin`, $/kWh, e.g. 0.0050 – 0.0100 €/kWh).
    * Linked market profile (`market_price_profile_id`, e.g. `"epex_nl_2025"`).
    * Fallback energy rate (`default_energy_rate`, $/kWh) in case timestamps lack market spot values.
* **Wholesale Spot Market Engine ([`core/market_price_engine.py`](file:///c:/Users/mwien/Documents/One%20drive2/OneDrive/Desktop/Arbeit%20prog/Web%20Development/entwuerfe/current_model/core/market_price_engine.py))**:
  * Ingests reference wholesale datasets from [`sample_data/market_prices/`](file:///c:/Users/mwien/Documents/One%20drive2/OneDrive/Desktop/Arbeit%20prog/Web%20Development/entwuerfe/current_model/sample_data/market_prices/).
  * Harmonizes 60-minute auction prices and 15-minute intraday auction prices into a seamless 15-minute timeseries ($35,040\text{ intervals/year}$) with forward-filling.
  * Dynamically aligns market curves to any facility load profile (calendar-matched or year-agnostic month/day/time alignment).
* **Financial Billing & Calculation Engine ([`core/financial_engine.py`](file:///c:/Users/mwien/Documents/One%20drive2/OneDrive/Desktop/Arbeit%20prog/Web%20Development/entwuerfe/current_model/core/financial_engine.py))**:
  * Interval-by-interval cost multiplication for dynamic tariffs:
    $$\text{Cost}(t) = \text{Load}_{\text{kWh}}(t) \times \Big( P_{\text{Spot}}(t) + \text{Supplier Margin} + \text{Network Volume Tariff} + \text{Taxes} \Big)$$
  * Dedicated `"Network (Volume)"` item in monthly cost breakdown and payment series chart.
  * Preserves full backward compatibility with TOU, capacity charges, reactive power penalties, and dynamic taxes.
* **UI Testing Sandbox Lab ([`ui_sandbox/minimal_contract_system.py`](file:///c:/Users/mwien/Documents/One%20drive2/OneDrive/Desktop/Arbeit%20prog/Web%20Development/entwuerfe/current_model/ui_sandbox/minimal_contract_system.py))**:
  * Dual-mode UI switch between Fixed TOU and Dynamic Spot Market (Day-Ahead NL 2025).
  * Simplified, professional terminology (*Reserved Power Limit*, *Fee per Reserved Power*, *Grid Transport Volume Fee*, *Supplier Margin / Opslag*).
  * Direct display of wholesale price statistics (mean, min, max, negative price hours).

---

### 4. Tab 4: DRACBV Generator Peaking Simulator (Beta)
* **Generator Peaking Engine ([`core/dracbv_engine.py`](file:///c:/Users/mwien/Documents/One%20drive2/OneDrive/Desktop/Arbeit%20prog/Web%20Development/entwuerfe/current_model/core/dracbv_engine.py), [`models/generator.py`](file:///c:/Users/mwien/Documents/One%20drive2/OneDrive/Desktop/Arbeit%20prog/Web%20Development/entwuerfe/current_model/models/generator.py))**:
  * Simulates 15-minute generator dispatch to bridge facility peak demand exceeding contracted grid limits.
  * Models fuel consumption curves for Diesel, Natural Gas, and HVO/Biofuel.
  * Evaluates rental mode (monthly leasing fee) vs. capital purchase mode (turnkey CAPEX).
  * Computes operating hours, fuel OPEX, maintenance service fees per running hour, and cumulative payment schedules.

---

### 5. Tab 5: Solar PV + BESS Hybrid Simulator (Beta - Physical Dispatch)
* **Hybrid Simulation Engine ([`core/solar_bess_engine.py`](file:///c:/Users/mwien/Documents/One%20drive2/OneDrive/Desktop/Arbeit%20prog/Web%20Development/entwuerfe/current_model/core/solar_bess_engine.py))**:
  * **Isolated Architecture**: Operates as a self-contained exploratory tab reading active facility load and contracted grid limit in read-only mode without financial overhead or sub-scenario state mutations.
  * **Priority Energy Flow Ladder**:
    1. *Solar Direct Supply*: $P_{\text{Direct}}(t) = \min(P_{\text{Load}}(t), P_{\text{Solar}}(t))$.
    2. *Solar Surplus to BESS*: Excess solar charges the battery ($P_{\text{BESS,chg,PV}}$) up to $P_{\text{chg,max}}$ and $\text{SoC}_{\max}$.
    3. *Grid Feed-in / Export*: Any remaining solar surplus after battery full charge is exported to the grid ($P_{\text{Grid,Export}}$).
    4. *BESS Peak Shaving Discharge*: When residual load exceeds the target limit ($P_{\text{Residual}} > P_{\text{Target}}$), the battery discharges ($P_{\text{BESS,dis}}$) to shave the peak down to $P_{\text{Target}}$.
    5. *Utility Grid Recharging*: When solar power is unavailable/insufficient and residual load is below target limit ($P_{\text{Residual}} < P_{\text{Target}}$), the battery recharges from available grid headroom ($P_{\text{BESS,chg,Grid}} = \min(P_{\text{Target}} - P_{\text{Residual}}, P_{\text{chg,max}}, P_{\text{room}})$) when `allow_grid_charging` is enabled.
    6. *Residual Grid Import*: Net grid import covers remaining unmet facility demand plus any battery grid recharging.
  * **Physical KPIs**: Solar generation, autarky / solar fraction (%), combined self-consumption (direct + battery stored), avoided grid import, peak demand shaved ($\Delta kW$), full equivalent battery cycles, grid recharge throughput, and grid overload violations eliminated.
  * **Interactive Visualizations ([`ui/tab_hybrid_beta/charts.py`](file:///c:/Users/mwien/Documents/One%20drive2/OneDrive/Desktop/Arbeit%20prog/Web%20Development/entwuerfe/current_model/ui/tab_hybrid_beta/charts.py))**: 15-minute multi-layer dispatch curve with stacked synchronous State of Charge (SoC %) and Stored Energy (kWh) envelope, monthly energy balance bars, and monthly summary metrics with solar vs grid charge breakdowns.

---

### 6. Dynamic Tab: Solar PV Generation & Facility Integration
* **Sub-Tab 6.1 Standalone Solar PV Physics ([`core/solar_engine.py`](file:///c:/Users/mwien/Documents/One%20drive2/OneDrive/Desktop/Arbeit%20prog/Web%20Development/entwuerfe/current_model/core/solar_engine.py))**:
  * Solar geometry: solar zenith, solar elevation, tilt, and azimuth angles.
  * Perez anisotropic sky model for transposition of Direct Normal (DNI), Diffuse Horizontal (DHI), and Global Horizontal (GHI) irradiance onto tilted planes.
  * Dynamic cell temperature modeling: $T_{\text{cell}} = T_{\text{amb}} + G_{\text{POA}} \times \frac{\text{NMOT} - 20}{800}$.
  * Thermal derating: $\eta_{\text{temp}} = 1.0 - \max(0, T_{\text{cell}} - 25^\circ\text{C}) \times \frac{|\gamma|}{100}$.
  * Inverter AC clipping and conversion threshold.
  * Multi-technology degradation matrix (PERC, TOPCon, Backcontact) over 15-year life cycles.
  * 10-year climatological risk analysis (P50, P90 debt-financing threshold, P95).
* **Sub-Tab 6.2 Facility Load Coupling & Dispatch ([`ui/tab3_solar/integration_view.py`](file:///c:/Users/mwien/Documents/One%20drive2/OneDrive/Desktop/Arbeit%20prog/Web%20Development/entwuerfe/current_model/ui/tab3_solar/integration_view.py))**:
  * Automated load coupling with active Tab 2 consumption profile.
  * Target net coverage auto-sizing (40%, 60%, 80%, 100% Net Zero annual demand).
  * Interval-by-interval electrical balance ($dt = 0.25h$): Direct self-consumption, surplus export, residual grid load.
  * Key performance metrics: Self-Consumption Rate (SCR), Solar Fraction / Autarky (SF), peak shaving ($\Delta kW$).
  * Avoided cost calculation using active Tab 3 contract tariff rates.

---

### 7. Dynamic Tab: Battery Energy Storage System (BESS)
* **Sub-Tab 7.1 Technical Peak Shaving & Simulation ([`core/bess_engine.py`](file:///c:/Users/mwien/Documents/One%20drive2/OneDrive/Desktop/Arbeit%20prog/Web%20Development/entwuerfe/current_model/core/bess_engine.py), [`models/bess.py`](file:///c:/Users/mwien/Documents/One%20drive2/OneDrive/Desktop/Arbeit%20prog/Web%20Development/entwuerfe/current_model/models/bess.py))**:
  * Modular battery sizing ($Units \times kWh = Nominal\ Capacity$).
  * Chemistry selection: Lithium Iron Phosphate (LFP), Nickel Manganese Cobalt (NMC), Vanadium Redox Flow, and Solid-State.
  * Technical constraints: Charge/discharge limits, live C-Rate validation, round-trip efficiency, and safe State-of-Charge envelope ($SoC_{\min} \le SoC(t) \le SoC_{\max}$).
  * Interval-by-interval peak shaving dispatch against a target grid cap ($kW$).
  * Automated off-peak recharge scheduling.
  * Grid violation diagnostics: Peak overload reduction, elimination percentage, annual throughput ($MWh$), and Equivalent Full Cycles (EFC).
  * Representative 7-day average week dispatch profiling.
* **Sub-Tab 7.2 Financial & Commercial Viability ([`core/bess_financial_engine.py`](file:///c:/Users/mwien/Documents/One%20drive2/OneDrive/Desktop/Arbeit%20prog/Web%20Development/entwuerfe/current_model/core/bess_financial_engine.py), [`ui/tab4_bess/financial_view.py`](file:///c:/Users/mwien/Documents/One%20drive2/OneDrive/Desktop/Arbeit%20prog/Web%20Development/entwuerfe/current_model/ui/tab4_bess/financial_view.py))**:
  * Itemized turnkey CAPEX breakdown: Battery packs, PCS inverter, balance of plant (BOP), installation, and commissioning.
  * Annual financial savings from grid capacity charge reduction and demand fee avoidance.
  * Full lifecycle cashflow schedule: Simple payback, discounted payback, Net Present Value (NPV), and Internal Rate of Return (IRR).
  * 2D Sensitivity Matrix: Variations in battery CAPEX ($/kWh$) versus grid demand charges ($/kW/month$).

---

### 8. Dynamic Tab: Generator / Genset (Peaking & Residual Backup Dispatch)
* **Context-Aware Multi-Mode Architecture ([`ui/tab_generator/view.py`](file:///c:/Users/mwien/Documents/One%20drive2/OneDrive/Desktop/Arbeit%20prog/Web%20Development/entwuerfe/current_model/ui/tab_generator/view.py))**:
  * **Standalone Peaking Mode**: Operates when the sub-scenario includes a generator without Solar or BESS. The generator covers baseline demand directly or shaves facility peak demand exceeding the contracted grid capacity limit.
  * **Hybrid Residual Backup Mode**: Automatically activates when Solar PV and/or BESS are co-enabled in the same sub-scenario. The generator operates downstream as a residual backup, covering unmet net demand left after Solar direct self-consumption and Battery discharge.
* **Dispatch Physics & Engine Pipeline ([`core/dracbv_engine.py`](file:///c:/Users/mwien/Documents/One%20drive2/OneDrive/Desktop/Arbeit%20prog/Web%20Development/entwuerfe/current_model/core/dracbv_engine.py))**:
  * **Sequential Multi-Asset Dispatch (`simulate_hybrid_scenario_dispatch`)**:
    1. *Solar Direct*: Load is first met by available instantaneous PV generation ($P_{\text{Direct}} = \min(P_{\text{Load}}, P_{\text{Solar}})$).
    2. *Solar Surplus to BESS*: Excess PV energy charges the battery up to maximum charge power and SoC limits.
    3. *BESS Discharge*: Battery discharges to cover evening deficits or shave peaks above target grid limit.
    4. *Generator Dispatch*: Generator activates to cover remaining residual demand or peak deficits according to `backup_coverage_pct`.
    5. *Residual Grid Import*: Net remaining load is supplied by the utility grid.
  * **Engine Sizing & Fuel Economics**:
    * Sizing: Rated electrical capacity ($kW$), minimum operating threshold ($kW$).
    * Fuel types: Diesel ($0.27\,\text{l/kWh}$), Natural Gas ($0.28\,\text{m}^3\text{/kWh}$), and Biofuel/HVO ($0.29\,\text{l/kWh}$).
    * Quadratic and linear fuel consumption curves factoring no-load baseline consumption and electrical efficiency.
    * Commercial options: Turnkey CAPEX purchase ($/kW$) vs. Rental leasing ($/month$), operating maintenance fee ($/\text{operating hour}$).
    * Startup cycles: Tracking of ignition events and generator starts count.
* **Interactive Visualizations & Financial Schedules ([`ui/tab_generator/charts.py`](file:///c:/Users/mwien/Documents/One%20drive2/OneDrive/Desktop/Arbeit%20prog/Web%20Development/entwuerfe/current_model/ui/tab_generator/charts.py))**:
  * Interactive Plotly 15-minute dispatch timeseries showing Solar direct, BESS discharge, Genset generation, and residual grid draw.
  * Monthly metrics table with operating hours, fuel volume, fuel OPEX, maintenance cost, and cumulative lifecycle payment schedule.
* **Tab 1 Leaderboard Integration ([`ui/tab_comparison/view.py`](file:///c:/Users/mwien/Documents/One%20drive2/OneDrive/Desktop/Arbeit%20prog/Web%20Development/entwuerfe/current_model/ui/tab_comparison/view.py))**:
  * Fully integrates generator CAPEX/rental, fuel OPEX, and maintenance spend into 15-year TCO curves, cashflow schedules, and electrical balance sheets.

---

## :material/save: Project Persistence & File Format Standards

The platform supports two persistence formats:

### 1. Full Multi-Scenario Project Container (`.dracproj`)
Serializes the entire project workspace into an atomic JSON snapshot:
* Project metadata (name, description, author, creation timestamp, active currency).
* Complete `BaseScenario` (baseline consumption consumers, CSV data records, status quo contract, location).
* All configured `SubScenario` instances with their modular opt-in flags, solar configs, BESS configs, generator configs, and alternative contracts.
* Active sub-scenario pointer.

```json
{
  "format": "drac_project",
  "version": "1.0",
  "name": "Winery Energy Optimization",
  "currency": "EUR",
  "base_scenario": {
    "name": "Status Quo (Base Scenario)",
    "load_source_type": "synthetic",
    "consumers": [ ... ],
    "base_contract": { ... }
  },
  "sub_scenarios": [
    {
      "id": "a1b2c3d4",
      "name": "Option 1: Solar + BESS",
      "include_solar": true,
      "include_bess": true,
      "solar_config": { ... },
      "bess_config": { ... }
    }
  ],
  "active_sub_scenario_id": "a1b2c3d4"
}
```

### 2. Modular Asset Files (`.drac`)
Used for exporting and importing individual components between projects:
* **Contract Schema (`format: "drac_contract"`):** Base charges, TOU rate intervals, power factor thresholds, dynamic taxes.
* **Load Profile Schema (`format: "drac_load_profile"`):** Consumer inventory, power ratings, daily operating windows, and peak inrush events.

### 3. Self-Contained Combined Sandbox Instant Bundles (`.dracscen`)
Used by [`Combined_sandbox`](file:///c:/Users/mwien/Documents/One%20drive2/OneDrive/Desktop/Arbeit%20prog/Web%20Development/entwuerfe/current_model/ui_sandbox/Combined_sandbox/) (`Save / Load Scenario` header popover & `saved_scenarios/` library) for zero-recomputation download/upload and 1-click library loading:
* **Compact Compressed ZIP Archive (`format: "drac_combined_scenario_bundle"`):** Contains `manifest.json`, `configs.json`, compact `arrays.npz` (deduplicated canonical 2025 grid, zero-array omission, 0.01 kW quantized dispatch & Scenario A/B `float32` vectors, `_UNIT_SOLAR_CACHE` unit PV profile), `caches_and_tables.json` (KPIs, Dual BESS/Gen sizing caches, Smart Coverage curve, financial tables, and Scenario A/B snapshots), and `figures/*.plotly.json` (cross-version Plotly 5.x/6.x normalized summary, financial, coverage, and comparison charts restored into `comb_figure_cache`, with zero `bdata` encoding).

---

## :material/science: Isolated UI Testing Sandbox (`ui_sandbox`)

The repository includes a dedicated, completely isolated UI testing environment in [`ui_sandbox/`](file:///c:/Users/mwien/Documents/One%20drive2/OneDrive/Desktop/Arbeit%20prog/Web%20Development/entwuerfe/current_model/ui_sandbox/README.md) with two active standalone workbenches:

1. **Current Situation Sandbox (`ui_sandbox/Currentsituation_sandbox/`):**
   - High-precision 15-minute load profile visualizer, real CSV meter ingestion, and unbundled European 3-Party electricity supply contract billing engine.
   - Run command: `streamlit run ui_sandbox/Currentsituation_sandbox/app.py`

2. **BESS Peak Shaving & 15-Year TCO Sandbox (`ui_sandbox/BESS_sandbox/`):**
   - 15-minute interval battery dispatch simulation, gross nameplate sizing recommendations, 100% overload elimination verification, avoided grid upgrade CAPEX & transformer rental economics, dynamic multi-year degradation, NPV, IRR, and parametric sensitivity sweeps.
   - Run command: `streamlit run ui_sandbox/BESS_sandbox/app.py`

### Key Characteristics & Architectural Boundary:
* **Standalone UI Prototyping:** Allows rapid experimentation with Streamlit widgets, layout designs, and Plotly charts **without starting the main `app.py`**.
* **Strict One-Way Dependency Isolation:**
  * :material/arrow_forward: **Allowed:** `ui_sandbox` can import and test components, models, and calculation engines from `core/`, `models/`, and `ui/`.
  * :material/block: **Prohibited:** The production application (`app.py`, `core/`, `models/`, `ui/`) must **NEVER** import or depend on anything inside `ui_sandbox/`.
* **Zero Production Risk:** Modifying, testing, or creating experimental features in `ui_sandbox/` cannot break or corrupt the production application workflow.

---

## :material/science: Automated Testing Suite & Health Checks

The repository features an automated test suite comprising **222 unit and integration tests** across 29 test modules.

To execute the test runner:

```bash
python run_tests.py
```

### Test Coverage Summary:

| Test Module | Tests | Verified Functionality |
| :--- | :--- | :--- |
| [`test_annual_simulation.py`](file:///c:/Users/mwien/Documents/One%20drive2/OneDrive/Desktop/Arbeit%20prog/Web%20Development/entwuerfe/current_model/tests/test_annual_simulation.py) | 4 | 365-day vectorized load aggregation, weekday masks, seasonal factors, holiday handling |
| [`test_backward_compatibility.py`](file:///c:/Users/mwien/Documents/One%20drive2/OneDrive/Desktop/Arbeit%20prog/Web%20Development/entwuerfe/current_model/tests/test_backward_compatibility.py) | 3 | Deserialization and migration of legacy format dictionaries for BESS, consumers, and contracts |
| [`test_bess_financial.py`](file:///c:/Users/mwien/Documents/One%20drive2/OneDrive/Desktop/Arbeit%20prog/Web%20Development/entwuerfe/current_model/tests/test_bess_financial.py) | 5 | Itemized CAPEX breakdown, NPV/IRR/payback, scenario comparison records, sensitivity matrix, Plotly charts |
| [`test_bess_model.py`](file:///c:/Users/mwien/Documents/One%20drive2/OneDrive/Desktop/Arbeit%20prog/Web%20Development/entwuerfe/current_model/tests/test_bess_model.py) | 4 | BESSConfig defaults, modular sizing, battery chemistries, serialization round-trip |
| [`test_bess_simulation.py`](file:///c:/Users/mwien/Documents/One%20drive2/OneDrive/Desktop/Arbeit%20prog/Web%20Development/entwuerfe/current_model/tests/test_bess_simulation.py) | 5 | 15-min interval dispatch, SoC tracking, grid violation diagnostics, representative week profiling |
| [`test_contract_comparison.py`](file:///c:/Users/mwien/Documents/One%20drive2/OneDrive/Desktop/Arbeit%20prog/Web%20Development/entwuerfe/current_model/tests/test_contract_comparison.py) | 2 | Multi-contract financial ranking and comparison chart generation |
| [`test_contract_presets_loading.py`](file:///c:/Users/mwien/Documents/One%20drive2/OneDrive/Desktop/Arbeit%20prog/Web%20Development/entwuerfe/current_model/tests/test_contract_presets_loading.py) | 3 | Preset contract validation, dynamic preset switching, session state synchronization |
| [`test_core_engines.py`](file:///c:/Users/mwien/Documents/One%20drive2/OneDrive/Desktop/Arbeit%20prog/Web%20Development/entwuerfe/current_model/tests/test_core_engines.py) | 8 | CSV parser, date filtering, European delimiters, load processor units, metrics engine KPIs |
| [`test_csv_persistence.py`](file:///c:/Users/mwien/Documents/One%20drive2/OneDrive/Desktop/Arbeit%20prog/Web%20Development/entwuerfe/current_model/tests/test_csv_persistence.py) | 4 | Project container CSV snapshotting, data restoration, CSV inspector figure reconstruction |
| [`test_dracbv_beta.py`](file:///c:/Users/mwien/Documents/One%20drive2/OneDrive/Desktop/Arbeit%20prog/Web%20Development/entwuerfe/current_model/tests/test_dracbv_beta.py) | 5 | Generator peaking simulation, fuel calculation, rental vs purchase, cumulative payment schedules |
| [`test_dynamic_contract.py`](file:///c:/Users/mwien/Documents/One%20drive2/OneDrive/Desktop/Arbeit%20prog/Web%20Development/entwuerfe/current_model/tests/test_dynamic_contract.py) | 7 | Dual-tier contract architecture, EPEX Spot NL 2025 dataset loader, dynamic interval billing, Enexis MS-D plausibility |
| [`test_example1_scenario.py`](file:///c:/Users/mwien/Documents/One%20drive2/OneDrive/Desktop/Arbeit%20prog/Web%20Development/entwuerfe/current_model/tests/test_example1_scenario.py) | 3 | End-to-end integration and dispatch consistency on real-world reference datasets |
| [`test_financial.py`](file:///c:/Users/mwien/Documents/One%20drive2/OneDrive/Desktop/Arbeit%20prog/Web%20Development/entwuerfe/current_model/tests/test_financial.py) | 8 | TOU tariff intervals, peak demand fees, reactive power penalties, dynamic tax computation |
| [`test_generator_model.py`](file:///c:/Users/mwien/Documents/One%20drive2/OneDrive/Desktop/Arbeit%20prog/Web%20Development/entwuerfe/current_model/tests/test_generator_model.py) | 5 | GeneratorConfig properties, presets, fuel parameters, residual backup mode, serialization |
| [`test_generator_subscenario_integration.py`](file:///c:/Users/mwien/Documents/One%20drive2/OneDrive/Desktop/Arbeit%20prog/Web%20Development/entwuerfe/current_model/tests/test_generator_subscenario_integration.py) | 3 | Standalone peaker dispatch, tri-hybrid (Solar+BESS+Genset) dispatch, and Tab 1 leaderboard evaluation |
| [`test_load_simulation.py`](file:///c:/Users/mwien/Documents/One%20drive2/OneDrive/Desktop/Arbeit%20prog/Web%20Development/entwuerfe/current_model/tests/test_load_simulation.py) | 6 | SimpleConsumer modeling, operational time windows, peak duration events, daily power profiles |
| [`test_models.py`](file:///c:/Users/mwien/Documents/One%20drive2/OneDrive/Desktop/Arbeit%20prog/Web%20Development/entwuerfe/current_model/tests/test_models.py) | 8 | Dataclass validation, dictionary serialization, round-trip fidelity across all models |
| [`test_monthly_contracts.py`](file:///c:/Users/mwien/Documents/One%20drive2/OneDrive/Desktop/Arbeit%20prog/Web%20Development/entwuerfe/current_model/tests/test_monthly_contracts.py) | 8 | Multi-contract monthly portfolios, applicable months resolution, 12-month calendar aggregation |
| [`test_multi_upload.py`](file:///c:/Users/mwien/Documents/One%20drive2/OneDrive/Desktop/Arbeit%20prog/Web%20Development/entwuerfe/current_model/tests/test_multi_upload.py) | 3 | Multi-channel CSV ingestion, channel alignment, and aggregate power curve generation |
| [`test_project_io.py`](file:///c:/Users/mwien/Documents/One%20drive2/OneDrive/Desktop/Arbeit%20prog/Web%20Development/entwuerfe/current_model/tests/test_project_io.py) | 7 | ProjectContainer serialization, `.dracproj` and `.drac` schema validation, session sync |
| [`test_scenario_component_deletion.py`](file:///c:/Users/mwien/Documents/One%20drive2/OneDrive/Desktop/Arbeit%20prog/Web%20Development/entwuerfe/current_model/tests/test_scenario_component_deletion.py) | 5 | Dynamic opt-in/opt-out toggling and removal of hardware components from sub-scenarios |
| [`test_scenario_models.py`](file:///c:/Users/mwien/Documents/One%20drive2/OneDrive/Desktop/Arbeit%20prog/Web%20Development/entwuerfe/current_model/tests/test_scenario_models.py) | 8 | BaseScenario, SubScenario, ProjectContainer cloning, active pointers, and JSON exports |
| [`test_solar_engine.py`](file:///c:/Users/mwien/Documents/One%20drive2/OneDrive/Desktop/Arbeit%20prog/Web%20Development/entwuerfe/current_model/tests/test_solar_engine.py) | 7 | Solar geometry, Perez transposition, cell temperature, NMOT, thermal derate, inverter clipping |
| [`test_solar_financial.py`](file:///c:/Users/mwien/Documents/One%20drive2/OneDrive/Desktop/Arbeit%20prog/Web%20Development/entwuerfe/current_model/tests/test_solar_financial.py) | 5 | Solar LCOE, NPV, IRR, simple & discounted payback, 15-year cashflow schedule |
| [`test_solar_integration.py`](file:///c:/Users/mwien/Documents/One%20drive2/OneDrive/Desktop/Arbeit%20prog/Web%20Development/entwuerfe/current_model/tests/test_solar_integration.py) | 5 | Interval-by-interval dispatch physics, electrical conservation of energy, self-consumption |
| [`test_solar_integration_tab.py`](file:///c:/Users/mwien/Documents/One%20drive2/OneDrive/Desktop/Arbeit%20prog/Web%20Development/entwuerfe/current_model/tests/test_solar_integration_tab.py) | 4 | Fast coupled dispatch, auto-sizing coverage targets (40-100%), UI figure generators |
| [`test_syntax_compilation.py`](file:///c:/Users/mwien/Documents/One%20drive2/OneDrive/Desktop/Arbeit%20prog/Web%20Development/entwuerfe/current_model/tests/test_syntax_compilation.py) | 1 | AST parsing and bytecode compilation verification across all Python source files in the project |
| [`test_status_quo_2025.py`](file:///c:/Users/mwien/Documents/One%20drive2/OneDrive/Desktop/Arbeit%20prog/Web%20Development/entwuerfe/current_model/tests/test_status_quo_2025.py) | 8 | Unbundled 5-layer 2025 accounting, Liander breach, Spot pricing, dual TOU commodity accounting, monthly breakdown adapter, 14-criteria audit battery & AST isolation |
| [`test_ui_sandbox.py`](file:///c:/Users/mwien/Documents/One%20drive2/OneDrive/Desktop/Arbeit%20prog/Web%20Development/entwuerfe/current_model/tests/test_ui_sandbox.py) | 9 | AST isolation guards & BESS sandbox physics test battery (exceedance, bottlenecks, Pareto, synced charts) |
| [`test_monthly_baseline_lab.py`](file:///c:/Users/mwien/Documents/One%20drive2/OneDrive/Desktop/Arbeit%20prog/Web%20Development/entwuerfe/current_model/tests/test_monthly_baseline_lab.py) | 4 | Dynamic N-tier TOU windows, peak penalties, and Pozo 600 cent-precise verification |
| [`test_combined_sandbox.py`](file:///c:/Users/mwien/Documents/One%20drive2/OneDrive/Desktop/Arbeit%20prog/Web%20Development/entwuerfe/current_model/tests/test_combined_sandbox.py) | 49 | Amsterdam GPS default & manual Lat/Lon inputs + Folium map pin sync, Solar `Total Potential (kW)` trace, clarified `Annual Production vs. Demand` & plain-language explainer, 8 coupled on/off combinations, Rules 1-3 (`Rule 3 = solar_and_grid` default), Dual-Sizing (Standalone vs. Coupled calibration via `_calibrate_coupled_bess_capacity_kwh`, 80%/50% Quick-Size preserving 100% peak power kW), `SystemUtilizationDiagnostics` & `compute_system_utilization_diagnostics` (Supply Mix Donut + Component Utilization Bars), Coordinated System Mix Workbench (`compute_coordinated_mix_sizing`), bottleneck & oversizing diagnostics (`Min SoC > 50%`), scale-aware modular battery sizing, crash-proof dynamic widget bounds, standalone battery grid recharge physics, BESS-aligned 2-in-1 master chart with `np.float32` WebGL traces, gap-boundary fill masking (`_mask_gap_for_webgl_fill`), vectorized BESS, Solar & Grid Excess phase segmentation (`grid_excess_phase_events.py`) + unified `Phase Overview & Event Explorer` (`phase_overview_engine.py`, `phase_focus_charts.py`, `level3_phase_overview.py` with inline preview & explicit main-chart focus), vectorized `np.bincount` monthly table, `@_opt_njit` dispatch & deficit kernels (`ENGINE_VERSION` 13.9, 1:1 `BESS_sandbox`/Excel parity for 95% SoC Max, 90% RTE, exact 0.1 kWh unbuffered sizing, Criterion 4 recharge inverter check, usable-capacity EFC, native sub-year simulation with calendar-aligned solar slicing, 350-day 15-year financial projection gate + manual override, timestamp-less CSV period mapping, and 1-click 1-year multi-year trimming), 15-year financial evaluation, Dual TOU HT/NT & GvO billing, DSO connection/transport split & breach step-up, Annual Tax Credit & VAT, Strict Grid Congestion Lock, Isolated Pillar & Component Financial Deep-Dives, Clean Screen Policy terminology & English UI guard, Data Gap Neutralization Architecture, Scenario A/B Lazy-Financials snapshots (`CombinedScenarioSnapshot`), zero-simulation-overhead comparison matrix & Plotly charts, round-trip Live Editor restore sync, and optional 5th Excel sheet (`Scenario Comparison`) |
| **Total Test Suite** | **222** | **100% Passed (Zero Failures, Zero Errors)** |


---

## :material/science: UI Sandbox Laboratories (`ui_sandbox`)

For focused testing and baseline validation without loading downstream hardware dispatch models (PV, BESS, genset), the sandbox suite provides isolated environments:

| Laboratory Module | Location | Purpose & Capabilities |
| :--- | :--- | :--- |
| **Shared Sandbox Foundation (`common`)** | [`ui_sandbox/common/`](file:///c:/Users/mwien/Documents/One%20drive2/OneDrive/Desktop/Arbeit%20prog/Web%20Development/entwuerfe/current_model/ui_sandbox/common/) | Shared 3-Building-Block foundation across all 6 scenario sandboxes: `build_residual_load_series_2025`, `evaluate_scenario_4pillar_bill_comparison`, `render_shared_4pillar_bill_comparison_ui`, `ScenarioEvaluationOutput`, and `render_standalone_baseline_control_bar`. |
| **1. Current Situation (Status Quo) Sandbox** | [`ui_sandbox/Currentsituation_sandbox/`](file:///c:/Users/mwien/Documents/One%20drive2/OneDrive/Desktop/Arbeit%20prog/Web%20Development/entwuerfe/current_model/ui_sandbox/Currentsituation_sandbox/) | Advanced 4-Pillar commercial electricity bill workbench supporting both **Unbundled 4-Pillar Markets (NL / EU)** and **Integrated Single-Utility Bills (Argentina EDEMSA)** plus portable `.json` Baseline Snapshot export. |
| **2. New Contract & Capacity Optimization Sandbox** | [`ui_sandbox/NewContract_sandbox/`](file:///c:/Users/mwien/Documents/One%20drive2/OneDrive/Desktop/Arbeit%20prog/Web%20Development/entwuerfe/current_model/ui_sandbox/NewContract_sandbox/) | Standalone 4-tab contract optimization workbench (`app.py`). Features an interactive **Contracted Capacity ($P_{\text{contract}}$) Optimization Sweep Curve**, retail commodity pricing model switcher (Fixed Single, Fixed Dual TOU, Dynamic Spot), side-by-side 4-Pillar bill comparison + PDF export, and 15-Year TCO evaluation. |
| **3. Standalone Solar PV & Hockey-Stick Sandbox** | [`ui_sandbox/Solar_sandbox/`](file:///c:/Users/mwien/Documents/One%20drive2/OneDrive/Desktop/Arbeit%20prog/Web%20Development/entwuerfe/current_model/ui_sandbox/Solar_sandbox/) | Standalone 4-tab Solar PV workbench (`app.py`, `solar_sandbox_engine.py`). Features the interactive **Solar Auto-Sizing Hockey-Stick Curve** (Required $\text{kWp}$ vs. Daylight Load Coverage % & Direct Self-Consumption Rate %), multi-sizing sub-scenario table (40%, 60%, 80%, 100% demand), TOU window kWh coincidence analysis, side-by-side 4-Pillar bill comparison + PDF, and 15-Year TCO. |
| **4. Standalone BESS Peak-Shaving Sandbox** | [`ui_sandbox/BESS_sandbox/`](file:///c:/Users/mwien/Documents/One%20drive2/OneDrive/Desktop/Arbeit%20prog/Web%20Development/entwuerfe/current_model/ui_sandbox/BESS_sandbox/) | Dedicated 4-tab physics & commercial bill comparison decision laboratory (`app.py`). Features **Tab 1: Current Situation & CSV Ingestion**, **Tab 2: BESS Pareto Sizing & Bottlenecks**, **Tab 3: Baseline vs. BESS 4-Pillar Bill Comparison + PDF**, and **Tab 4: 15-Year Lifecycle TCO & `ScenarioEvaluationOutput`**. |
| **5. Hybrid Solar PV + BESS Sandbox** | [`ui_sandbox/SolarBESS_sandbox/`](file:///c:/Users/mwien/Documents/One%20drive2/OneDrive/Desktop/Arbeit%20prog/Web%20Development/entwuerfe/current_model/ui_sandbox/SolarBESS_sandbox/) | Standalone 4-tab Hybrid Solar PV + BESS workbench (`app.py`, `solar_bess_sandbox_engine.py`) uniting **Tab 1: Load Ingestion**, **Tab 2: Full Solar PV Site, Hockey-Stick Sizing & Surplus Pool**, **Tab 3: 3-Tier BESS Pre-Dimensioning, Strategy 1 vs. Strategy 2 Comparison & 4 Visual Dispatch Sub-Tabs (2-in-1 Synced Dispatch/SoC, Monthly Balance, Sankey, 4-Stage Synergy)**, and **Tab 4: Combined Plant Economics (CAPEX/OPEX/LCOE) & Master Contract**. |
| **6. Peaking Generator & Congestion Sandbox** | [`ui_sandbox/Generator_sandbox/`](file:///c:/Users/mwien/Documents/One%20drive2/OneDrive/Desktop/Arbeit%20prog/Web%20Development/entwuerfe/current_model/ui_sandbox/Generator_sandbox/) | Standalone 4-tab peaking generator laboratory (`app.py`). Models minimum loading physics, Willans fuel consumption curves (Diesel, HVO100, Natural Gas), 4-Pillar DSO penalty savings vs. fuel OPEX, and a 15-Year TCO comparison of **Option A: Generator Purchase (CAPEX)** vs. **Option B: Generator Rental/Leasing (OPEX)**. |
| **7. Combined System Sandbox (`Grid + Solar + Battery + Generator`)** | [`ui_sandbox/Combined_sandbox/`](file:///c:/Users/mwien/Documents/One%20drive2/OneDrive/Desktop/Arbeit%20prog/Web%20Development/entwuerfe/current_model/ui_sandbox/Combined_sandbox/) | Clean Screen Policy reference workbench (`app.py`, `combined_sandbox_engine.py`, `combined_charts.py`, `combined_excel_exporter.py`). Features a 3-Level modular architecture with v13.9 high-speed vectorization with native sub-year simulation (`active_slice_bounds`, calendar-aligned PVGIS solar slicing via `slice_unit_solar_to_timestamps`, active-month billing & 350-day `FULL_YEAR_MIN_DAYS` threshold for 15-year financial projections with manual extrapolation override, timestamp-less CSV Start/End Date support, and 1-click 365-day trimming for multi-year datasets) plus 1:1 `BESS_sandbox` / Excel BESS parity (`95%` SoC Max, `90%` RTE, exact `0.1 kWh` unbuffered cluster sizing, Criterion 4 recharge inverter power check via `evaluate_bess_recharge_power_check`, and usable-capacity EFC), Data Gap Neutralization Architecture (`is_gap` mask, 0 kW neutralization, SoC state freezing, and WebGL gap boundary zeroing without diagonal fill polygons), and Investment-Grade Financial Decision Engine (`@_opt_njit` kernels, `np.bincount` monthly aggregations, `np.float32` WebGL arrays, and on-demand Excel export): **Level 1 (Top System Overview Bar)** with Grid Limit (kW), measured Peak Demand, and global switches for Solar, Battery, Generator, and Financials (starting deactivated); **Level 2 (7 Modular Sub-Tabs with 1-Click Activation)**: `1. Consumption` (1-Click Reference Scenarios + CSV/Synthetic ingestion with `st.form` single-source column mapping, session-cached CSV & baseline pipelines, Data Gap Detection, directly visible Load Profile chart in `@st.fragment`, and compact lazy `@st.fragment` `Full-Year Reference Profile`), `2. Solar` (City Search, Presets, Manual `Latitude (°N)` / `Longitude (°E)` GPS inputs, `@st.fragment` interactive Folium map pin selection `Location Map & Pin Selection`, EU PVGIS ERA5 TMY & Open-Meteo historical weather selector, 3-column `1. Array Sizing` / `2. Panel Technology` / `3. Inverter & Apply` form supporting `% of Annual Consumption`, `Direct Size (kWp)`, and `Panel Count (#)` 3-way sync plus generic `Panel Type` presets from `technology_registry.py`, clarified `Annual Production vs. Demand` summary table in `Your Solar System at a Glance`, and `How Solar Sizing, Panel Technology & Weather Data Work` explainer with comparison table), `3. Battery` (Mode A/B reference box in `@st.fragment` defaulting `Rule 3 = solar_and_grid`, calibrated Mode B sizing via `_calibrate_coupled_bess_capacity_kwh`, Quick Apply buttons for `100% Zero-Overload`, `Sweet Spot`, and `Preliminary` single-phase Excel verification sizing via `compute_preliminary_single_phase_sizing` using max single Grid Excess phase kWh + max peak kW with raw ideal net reference, collapsible `Smart Battery Sizing` coverage tradeoff curve, active coupling assumptions banner, 3-column hardware form with generic `Battery Type` chemistry presets and `How Battery Technology & Operating Limits Work` explainer, and 3-card `System Limit Check` (`Inverter Discharge Power`, `Storage Capacity`, `Recharge Inverter Power`) with Simultaneous Bottleneck & Oversizing Diagnostics distinguishing Inverter Power Bottleneck vs Energy Capacity Depletion vs Oversized `Min SoC > 50%`), `4. Generator` (4 diagnostic reference cards in `@st.fragment`, 1-Click commercial model presets, and 3-column hardware form), `5. System Mix & Rules` (3-section Supply Mix, Asset Utilization & Right-Sizing cockpit featuring the reusable `@st.fragment` `render_supply_mix_and_utilization_overview` helper with `create_supply_mix_pie_figure` Donut chart, 4-row `MWh/yr` + `%` + peak contribution table, `create_component_utilization_bars_figure` 0–100% Used vs. Unused Reserve bars across Solar Yield (MWh), Battery Capacity (kWh), and Generator Power (kW) via `SystemUtilizationDiagnostics`, 4 direct 1-click right-sizing presets including `Trim Unused Battery Capacity`, 4-column `st.form("comb_system_mix_form")` with Current vs. Proposed Mix preview table, and Dispatch Rules 1-3 in `st.form("comb_rules_form")`), `6. Financials` (`@st.fragment`-isolated 3-Sub-Tab workbench: `1. Electricity Bill` with Strict Grid Congestion Lock toggle, English Utility Presets, Dual TOU HT/NT & GvO surcharge, DSO Connection vs. Transport split & breach step-up, Annual Tax Credit, Net/VAT Gross summary, and collapsible `@st.fragment` Isolated Contract Pillar Deep-Dive with charts + 12-month tables for DSO, Supplier, and Metering/Taxes; `2. Hardware & Running Costs` with Congestion-aware Grid Upgrade toggle and `@st.fragment` Isolated Component Economics for Solar, Battery, and Generator with charts + 12-month tables; and `3. 15-Year Overview` with 4 clear headline KPI cards (`Total Investment`, `Annual Savings (Year 1)`, `Payback Period`, `15-Year Net Profit`), `System Cost Summary`, collapsible `Additional Financial & Contract Indicators` expander (NPV, IRR, BCR, LCOE, DSO/Supplier savings, Congestion Compliance), and collapsible Supply Mix vs. Financial Cost Share table), and `7. Scenario Comparison` (`@st.fragment` Scenario A vs. Scenario B vs. Current Situation workbench storing compact `np.float32` 15-min dispatch vectors `dispatch_f32_dict` without `float64` duplication, Technical-Only vs. Financial mode awareness, 1-Click `Quick-Generate A/B Preset Pair`, load & baseline tariff Consistency Guard, 1-Click `Load into Live Editor` restore, direct side-by-side Sub-Tab 6.3 + Level 3 headline KPI scorecards, side-by-side single-scenario visual comparison inside `st.tabs` (0 ms switching across Sub-Tab 5 Donut/Usage charts and 4 inner Sub-Tab 6.3 Financial tabs with synchronized Y-axes via `sync_side_by_side_yaxis`, plus an isolated `@st.fragment` lazy-toggle tab for 35,040-step Level 3 `Power Flow & Battery Level` / `Direct Grid Load & SoC Overlay` via `snapshot_to_sim_view`), plus the plain-language *"Is the Higher Upfront Cost Worth It?"* card and 5 collapsible expander tables starting collapsed); and **Level 3 (`Simulation Results`, always visible below sub-tabs)** (4 Master KPIs, `Power Flow & Battery Level` WebGL GPU chart with phase energy hover explainers across Solar, BESS & `Grid Excess`, legend-toggleable `Solar Direct Phase (kWh)` / `BESS Phase Energy (kWh)` / `Grid Excess Phase (kWh)` peak labels, dashed amber `Solar Total Potential (kW)` trace, gap-boundary fill masking via `_mask_gap_for_webgl_fill`, dual `%` and `kWh` Y-axes, 5-button native rangeselector, range-slider, diagnostic overload/utilization banners, collapsible `@st.fragment` phase event log expanders incl. `Grid Excess Phases`, `@st.fragment` 4/5-sheet Excel Export `.xlsx`, and `System Comparison` Table (with `Battery kWh / kW` in the `Combined system` row)). |
| **8. DRAC Design Blueprint Sandbox** | [`ui_sandbox/Design_sandbox/`](file:///c:/Users/mwien/Documents/One%20drive2/OneDrive/Desktop/Arbeit%20prog/Web%20Development/entwuerfe/current_model/ui_sandbox/Design_sandbox/) | Standalone White & DRAC Green (`#7a9f48`) visual design-system blueprint (`app.py`, `theme.py`, `i18n.py`, `assets/drac_logo.png`) inspired by the DRACBV PDF Feasibility template. Reuses live `Combined_sandbox` simulations and light-mode Plotly charts across 4 showcase tabs (`Executive Overview`, `System Configuration`, `Financials & 15-Year TCO`, `Design System Specimen`) with an `EN` (default) / `NL` / `ES` UI language switcher and interactive sidebar style variants (masthead style, layout density, table header tone, brand watermark). |

---

## :material/play_arrow: Getting Started & Local Execution

### Prerequisites:
* Python 3.10+
* Dependencies:
  ```bash
  pip install -r requirements.txt
  ```

### Launching the Production Application:
Run the main Streamlit application from the project root:

```bash
python -m streamlit run current_model/app.py
```

### Launching the Current Situation (Status Quo) Sandbox:
Run the standalone Current Situation lab directly:

```bash
python -m streamlit run current_model/ui_sandbox/Currentsituation_sandbox/app.py
```

### Launching the UI Sandbox Hub:
Run the full sandbox suite to switch between all laboratory modules:

```bash
python -m streamlit run current_model/ui_sandbox/sandbox_app.py
```

### Building, Promoting & Launching the Isolated Stable Work App (`../DRACBV_Energy_Simulator_Stable/`):
The Combined System Sandbox (`ENGINE_VERSION = 13.9`) is mirrored 1:1 into a completely isolated, repository-ready Stable folder outside `current_model/` (`../DRACBV_Energy_Simulator_Stable/`), allowing **Stable (Port `8501`)** and **Development (Port `8502`)** to run side by side without interference. Re-running the builder preserves `.git/`, `.venv/`, and user `.dracscen` files inside `ui_sandbox/Combined_sandbox/saved_scenarios/`:

```bash
# Promote verified Development changes -> Stable Work App
python scripts/build_combined_standalone_export.py

# Verify strict path isolation and unit tests inside Stable
cd ../DRACBV_Energy_Simulator_Stable
python run_tests.py

# Launch Stable Work App (Port 8501) and Dev Workbench (Port 8502) side by side
python -m streamlit run app.py --server.port 8501
```
*(1-Click Windows Launch: use the Desktop shortcut `DRACBV Energy Simulator (Stable).lnk` or `../DRACBV_Energy_Simulator_Stable/Start_DRACBV_Energy_Simulator.bat` for Stable on `8501`, and `Start_Combined_System.bat` for Development on `8502`. The Stable folder also includes `.gitignore`, `.streamlit/config.toml`, and `RELEASE_INFO.json` so it can be initialized directly as its own Git repository via `git init`.)*
