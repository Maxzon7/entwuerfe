# :material/bolt: Combined System Sandbox (`ui_sandbox/Combined_sandbox`)

A modular, Clean-Screen-Policy Streamlit workbench coupling **Grid Connection**, **Solar PV**, **Battery Storage (BESS)**, **Peaking Generator**, **4-Pillar Commercial Electricity Billing**, **5–30 Year Lifecycle Economics**, and **A/B Scenario Comparison** at **15-minute (35,040-interval/year)** resolution.

> [!NOTE]
> All modules, UI labels, comments, and documentation follow the repository guidelines: English only, Streamlit `:material/<name>:` icons only (no emojis), and compact single-responsibility files (`<= 450` lines across canonical packages, enforced by automated tests).

---

## :material/rocket_launch: Quick Start

### Launch Locally
From `current_model/`:
```powershell
python -m streamlit run ui_sandbox/Combined_sandbox/app.py --server.port 8502
```
Or double-click [`Start_Combined_System.bat`](file:///c:/Users/mwien/Documents/One%20drive2/OneDrive/Desktop/Arbeit%20prog/Web%20Development/entwuerfe/current_model/Start_Combined_System.bat).

> [!IMPORTANT]
> `Combined_sandbox` contains a local `ui/` package for Streamlit layout and tabs. The startup bootstrap in [`app.py`](file:///c:/Users/mwien/Documents/One%20drive2/OneDrive/Desktop/Arbeit%20prog/Web%20Development/entwuerfe/current_model/ui_sandbox/Combined_sandbox/app.py) keeps the repository root first on `sys.path` so top-level `from ui.common...` resolves to root `current_model/ui/` while internal modules import `Combined_sandbox/ui/` cleanly via relative imports.

### Run Automated Verification
From `current_model/` with parent workspace on `PYTHONPATH`:
```powershell
$env:PYTHONPATH = (Resolve-Path ..).Path
python -m unittest tests.test_combined_architecture tests.test_nested_domain_models tests.test_load_repair tests.test_combined_sandbox -v
```

---

## :material/account_tree: Layered Architecture

```mermaid
flowchart TD
    App["app.py (3-Level Streamlit Entrypoint)"] --> UI["ui/ (layout + 7 sub-tabs)"]
    App --> State["state/ (session defaults, load sync, fingerprints, quick actions)"]
    UI --> State
    UI --> Charts["charts/ (Plotly WebGL figures & figure cache)"]
    UI --> Scenarios["scenarios/ (.dracscen bundles, A/B snapshots, restore sync)"]
    UI --> Export["export/ (Excel .xlsx & DRACBV A4 PDF reports)"]
    Charts --> Sim["simulation/ (Streamlit-free physics, sizing, events, finance)"]
    Scenarios --> Sim
    Export --> Sim
    Sim --> Domain["domain/ (constants, formatting, presets, nested dataclasses)"]
```

### Layer Dependency Rules (AST-Enforced)
1. **`domain/`** is pure Python + NumPy/Pandas dataclasses, constants, presets, and formatting helpers — it must **never** import `streamlit`, `simulation`, `scenarios`, `state`, `ui`, `charts`, or `export`.
2. **`simulation/`** contains all numerical engines (`load`, `solar`, `battery`, `generator`, `dispatch`, `analysis`, `events`, `finance`) — it must **never** import `streamlit` or `ui`.
3. **`scenarios/`** handles `.dracscen` bundle serialization, compatibility schema adaptation, and A/B snapshot math — it must **never** import `streamlit` or `ui`.
4. **`state/`**, **`ui/`**, **`charts/`**, and **`export/`** orchestrate Streamlit session state, 3-level widgets, GPU WebGL charts, and Excel/PDF outputs on top of those lower layers.

---

## :material/folder_open: Complete Program & Directory Structure

| Layer / Directory | Responsibility | Modules / Subpackages |
| :--- | :--- | :--- |
| **Entrypoint** | 3-Level Clean Screen orchestrator & path guard | [`app.py`](file:///c:/Users/mwien/Documents/One%20drive2/OneDrive/Desktop/Arbeit%20prog/Web%20Development/entwuerfe/current_model/ui_sandbox/Combined_sandbox/app.py), [`__init__.py`](file:///c:/Users/mwien/Documents/One%20drive2/OneDrive/Desktop/Arbeit%20prog/Web%20Development/entwuerfe/current_model/ui_sandbox/Combined_sandbox/__init__.py) |
| **`domain/`** | Constants, EU/Anglo formatting, presets & models | `constants.py`, `formatting.py`, `presets/` (`fuels.py`, `sites.py`, `tariff_data.py`, `tariff_helpers.py`, `technologies.py`), `models/` (`system.py`, `financial_submodels.py`, `financial_config.py`, `financial_kpis.py`, `load.py`, `sizing.py`, `results.py`, `scenario.py`) |
| **`simulation/load/`** | Gap diagnosis, calendar-stitched repair & 365d extension | `diagnosis.py`, `repair.py`, `extension.py` |
| **`simulation/solar/`** | 1 kWp unit solar yield, panel sizing & standalone summary | `profile.py`, `sizing.py`, `standalone.py` |
| **`simulation/battery/`** | Overload cluster kernel, bottlenecks, Mode A/B sizing & 0–100% coverage | `overload.py`, `bottlenecks.py`, `sizing.py`, `coverage_helpers.py`, `coverage_tradeoff.py` |
| **`simulation/generator/`** | Dual generator peak shaving sizing | `sizing.py` |
| **`simulation/dispatch/`** | 35,040-step coupled dispatch kernel, calibration & orchestrator | `calibration.py`, `fast_kernel.py`, `orchestrator.py` |
| **`simulation/analysis/`** | Mix optimization, asset utilization & monthly/summary tables | `mix_sizing.py`, `utilization.py`, `tables.py` |
| **`simulation/events/`** | Contiguous BESS, Solar, Grid Excess & unified phase overview events | `battery_events.py`, `solar_core.py`, `solar_events.py`, `grid_excess_events.py`, `overview.py` |
| **`simulation/finance/`** | Hardware CAPEX/OPEX, 4-Pillar grid billing, isolated assets & 5–30Y lifecycle TCO | `hardware_costs.py`, `monthly_arrays.py`, `tariff_rates.py`, `grid_billing_pillars.py`, `grid_billing.py`, `isolated_economics.py`, `lifecycle.py`, `evaluator.py` |
| **`scenarios/`** | A/B comparison, `.dracscen` bundle I/O, schema adapter & library storage | `snapshots.py`, `bwl_metrics.py`, `matrices.py`, `comparison_tables.py`, `sim_view.py`, `schema_adapter.py`, `serializers.py`, `restore_sync.py`, `fingerprints.py`, `bundle_writer.py`, `bundle_reader.py`, `library_io.py` |
| **`state/`** | Streamlit session defaults, active load sync, fingerprints & mix quick-actions | `defaults.py`, `load_state.py`, `fingerprints.py`, `quick_actions.py` |
| **`ui/layout/`** | `.dracscen` persistence bar, Level 1 overview bar & Level 3 master/event views | `persistence_header.py`, `persistence_restore.py`, `overview_bar.py`, `master_dispatch_chart.py`, `master_output.py`, `phase_overview.py`, `phase_overview_helpers.py` |
| **`ui/tabs/consumption/`** | Sub-Tab 1: Example profiles, CSV/Synthetic source & Gap Repair fragment | `view.py`, `data_quality.py` |
| **`ui/tabs/solar/`** | Sub-Tab 2: Location/GPS map, PV sizing, unclipped export & Solar Production | `location_weather.py`, `technical_form.py`, `summary_and_help.py`, `production.py`, `view.py` |
| **`ui/tabs/battery/`** | Sub-Tab 3: Mode A/B recommended sizing, Smart Coverage curve & limit diagnostics | `recommended_size.py`, `coverage_tradeoff.py`, `diagnostics.py`, `view.py` |
| **`ui/tabs/generator/`** | Sub-Tab 4: Rated peak kW sizing, commercial models, fuel & min-load config | `recommended_size.py`, `view.py` |
| **`ui/tabs/system_overview/`** | Sub-Tab 5: Supply Mix donut, asset utilization & coordinated right-sizing presets | `mix_state_actions.py`, `utilization_overview.py`, `mix_planner.py`, `view.py` |
| **`ui/tabs/financials/`** | Sub-Tab 6: Bill structure, 4-Pillar tariffs, hardware CAPEX/OPEX, TCO & PDF | `tariff_state.py`, `bill_setup.py`, `grid_tariffs_form.py`, `grid_tariffs.py`, `hardware_costs_sections.py`, `hardware_costs.py`, `pillar_helpers.py`, `isolated_pillars.py`, `component_economics.py`, `pdf_and_charts.py`, `executive_overview.py`, `view.py` |
| **`ui/tabs/scenario_comparison/`** | Sub-Tab 7: Side-by-side Scenario A vs. Scenario B vs. Status Quo workbench | `scorecards.py`, `chart_gallery.py`, `ledger.py`, `view.py` |
| **`charts/`** | GPU WebGL dispatch/SoC, repair preview, mix, financial, A/B & cache builders | `dispatch_main.py`, `dispatch_traces.py`, `dispatch_and_mix_charts.py`, `mix_and_utilization.py`, `solar_production.py`, `load_repair_charts.py`, `bess_coverage_charts.py`, `phase_focus_charts.py`, `overlay_geometry.py`, `overlay_labels.py`, `phase_overlay_helpers.py`, `financial_*`, `scenario_*`, `cache_core.py`, `cache_prebuild.py`, `figure_cache.py` |
| **`export/`** | Multi-sheet `.xlsx` audit workbook & modular DRACBV A4 PDF report builder | `excel_exporter.py`, `pdf/` (`templates_and_css.py`, `html_components.py`, `chart_snapshots.py`, `peak_week_chart.py`, `sections_summary.py`, `sections_financial.py`, `report_builder.py`) |
| **Compatibility Shims** | Preserved import paths re-exporting from canonical packages | `combined_sandbox_engine.py`, `combined_charts.py`, `combined_excel_exporter.py`, `engine/`, `views/`, `pdf_report/` |

---

## :material/schema: Nested Domain Models & `.dracscen` Compatibility

To improve readability while keeping backward compatibility with flat fields and saved v1/v2 `.dracscen` bundles:

* **`CombinedSystemConfig` (`SystemConfig` alias)** provides live sub-model views:
  * `.grid` (`GridConfig`): connection toggle, contracted `grid_limit_kw`
  * `.solar` (`SolarConfig`): sizing mode, kWp/share, location, PVGIS weather mode/year, tilt, DC/AC ratio, tech
  * `.battery` (`BatteryConfig`): kWh/kW, chemistry preset, RTE, min/max SoC
  * `.generator` (`GeneratorConfig`): rated kW, fuel type, min load %
* **`CombinedFinancialConfig` (`FinancialConfig` alias)** provides live sub-model views:
  * `.market` (`MarketAndPillarsConfig`), `.tariffs` (`TariffConfig`), `.hardware` (`HardwareCostConfig`), `.lifecycle` (`LifecycleConfig`)
* **`CombinedSimulationResult` (`SimulationResult` alias)** provides:
  * `.timeseries` (`DispatchTimeSeries`) and `.financials` (`FinancialEvaluationResult`)
* **`scenarios/schema_adapter.py`** converts seamlessly between flat v1 dictionaries and nested v2 JSON structures when serializing or deserializing `.dracscen` archives.
