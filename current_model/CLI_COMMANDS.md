# Streamlit CLI Cheat Sheet & Run Commands

This file contains all commands to run the main application and every standalone sandbox directly from the project root (`current_model/`).

---

## 1. Prerequisites & Environment Activation

Ensure your virtual environment is activated and dependencies are installed before running any command:

```bash
# Windows PowerShell
.\.venv\Scripts\Activate.ps1

# Windows Command Prompt (cmd)
.\.venv\Scripts\activate.bat
```

---

## 2. Main Application

Runs the complete multi-tab integrated energy modeling platform:

```bash
python -m streamlit run app.py
```
*(Alternative syntax: `streamlit run app.py`)*

---

## 3. Standalone UI Sandboxes (`ui_sandbox/`)

Each sandbox runs independently in its own isolated Streamlit session, bypassing the rest of the application.

### A. Current Situation Sandbox (Scenario 1)
Evaluates facility consumption profiles and DSO electricity contracts:
```bash
python -m streamlit run ui_sandbox/Currentsituation_sandbox/app.py
```

### B. New Contract Sandbox (Scenario 2)
Analyzes new tariff contracts, capacity limit adjustments, and DSO fee comparisons:
```bash
python -m streamlit run ui_sandbox/NewContract_sandbox/app.py
```

### C. Solar PV Sandbox (Scenario 3)
Standalone sizing, PVGIS weather data, physical generation, and facility load coupling:
```bash
python -m streamlit run ui_sandbox/Solar_sandbox/app.py
```

### D. Generator & Grid Congestion Sandbox (Scenario 6)
Peaking generator sizing, Willans fuel curve, overload hours mitigation, and capacity sweep:
```bash
python -m streamlit run ui_sandbox/Generator_sandbox/app.py
```

### E. Battery Energy Storage (BESS) Sandbox
Arbitrage, peak shaving, and battery storage simulation:
```bash
python -m streamlit run ui_sandbox/BESS_sandbox/app.py
```

### F. Combined Solar + BESS Sandbox
Coupled PV generation and battery storage dispatch:
```bash
python -m streamlit run ui_sandbox/SolarBESS_sandbox/app.py
```

### G. Combined System Sandbox — Development (`Grid + Solar + Battery + Generator`, Port `8502`)
Clean Screen Policy 2-Tab workbench uniting Grid, Solar, Battery, and Generator via Operating Rules 1–3:
```bash
python -m streamlit run ui_sandbox/Combined_sandbox/app.py --server.port 8502
```
*(1-Click Windows Launch: double-click [`Start_Combined_System.bat`](Start_Combined_System.bat) or `Start Combined System.lnk` to start the Development instance on port `8502`.)*

### H. Isolated Stable Work App (`../DRACBV_Energy_Simulator_Stable/`, Port `8501`)
Self-contained, repository-ready 1:1 Stable copy of `Combined_sandbox` completely isolated from Development edits:
```bash
# 1. Build or promote latest verified Development -> Stable (preserves .git/, .venv/, saved_scenarios/)
python scripts/build_combined_standalone_export.py

# 2. Verify strict import isolation & tests inside Stable
cd ../DRACBV_Energy_Simulator_Stable
python run_tests.py

# 3. Launch Stable Work App (Port 8501 — runs alongside Dev on 8502)
python -m streamlit run app.py --server.port 8501

# 4. Optional: Initialize Stable folder as its own standalone Git repository
git init
git add .
git commit -m "Initial stable release"
```
*(1-Click Windows Launch: double-click Desktop shortcut `DRACBV Energy Simulator (Stable).lnk` or `../DRACBV_Energy_Simulator_Stable/Start_DRACBV_Energy_Simulator.bat`.)*

### I. DRAC Design System Blueprint Sandbox
White & DRAC Green (`#7a9f48`) UI design blueprint reusing live `Combined_sandbox` simulations and light-mode Plotly charts:
```bash
python -m streamlit run ui_sandbox/Design_sandbox/app.py --theme.base light --theme.primaryColor "#7a9f48"
```

---

## 4. Test Suite Execution

Run unit and integration tests across all modules and sandboxes:

```bash
# Run all tests
pytest

# Run tests with detailed console output
pytest -v

# Run UI Sandbox AST validation tests
pytest tests/test_ui_sandbox.py -v
```

---

## 5. Helpful Streamlit CLI Flags

```bash
# Specify a custom port (e.g., 8502 if 8501 is occupied)
python -m streamlit run app.py --server.port 8502

# Run without automatically opening a browser tab
python -m streamlit run app.py --server.headless true

# Set max upload size (e.g., 200 MB for large CSV files)
python -m streamlit run app.py --server.maxUploadSize 200
```

