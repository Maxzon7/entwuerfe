# :material/bolt: DRACBV Energy Simulator Repository (`entwuerfe`)

This repository contains both the **isolated Stable Work Edition** and the **active Development Workbench** for the DRACBV 15-minute (35,040-interval/year) Grid + Solar PV + Battery Storage (BESS) + Peaking Generator simulator.

---

## :material/account_tree: Branch & Streamlit Cloud Separation

| Branch | Purpose | Streamlit Cloud Main File Path | Root `.streamlit/config.toml` Theme |
| :--- | :--- | :--- | :--- |
| **`stable`** | Isolated DRAC-branded production/demo releases | `DRACBV_Energy_Simulator_Stable/app.py` | DRAC green theme (`primaryColor = "#7a9f48"`) |
| **`revert-to-v9.1`** | Active development workbench | `current_model/ui_sandbox/Combined_sandbox/app.py` | Standard Streamlit default theme |

Both branches share Python 3.11-compatible dependencies in [`requirements.txt`](requirements.txt) (`streamlit>=1.46.0,<2.0.0`, `pandas>=2.2.0,<3.0.0`, `numpy>=1.26.0,<2.0.0`, `pyarrow>=17.0.0,<19.0.0`) and ignore `__pycache__/` and `*.py[cod]` via [`.gitignore`](.gitignore).

---

## :material/folder_open: Repository Structure

```text
entwuerfe/
├── .gitignore                                  # Excludes __pycache__, *.py[cod], .venv, .pytest_cache
├── .devcontainer/devcontainer.json             # Python 3.11 devcontainer specification
├── .streamlit/config.toml                      # Repo-root Streamlit Cloud runtime & theme config
├── requirements.txt                            # Consolidated Python 3.11 dependencies
├── README.md                                   # Repository overview & deployment guide
│
├── DRACBV_Energy_Simulator_Stable/             # Isolated Stable Work Edition (`stable` branch target)
│   ├── app.py                                  # Standalone root entrypoint
│   ├── _bootstrap.py                           # Path & package isolation
│   ├── .streamlit/config.toml                  # Local DRAC green theme (`#7a9f48`)
│   ├── requirements.txt                        # Synchronized dependency spec
│   ├── README.md                               # Full Stable module & architecture docs
│   ├── core/                                   # Pruned numerical & parsing engines
│   ├── models/                                 # Core domain dataclasses
│   ├── ui/common/                              # KPI cards & DRAC CSS styles
│   ├── ui_sandbox/
│   │   ├── Combined_sandbox/                   # 3-Level Clean Screen orchestrator (engine, charts, views, pdf_report)
│   │   └── Currentsituation_sandbox/           # Status Quo load & 4-pillar billing modules
│   ├── sample_data/market_prices/              # EPEX Spot NL 2025 reference dataset
│   └── tests/                                  # Standalone unit & isolation tests
│
├── current_model/                              # Active Development Workbench (`revert-to-v9.1` branch target)
│   ├── app.py                                  # Multi-scenario development entrypoint
│   ├── README.md                               # Full Development module & architecture docs
│   ├── requirements.txt                        # Synchronized dependency spec
│   ├── core/                                   # Simulation & parsing engines
│   ├── models/                                 # Domain models & presets
│   ├── ui/                                     # Multi-scenario tabs & common styles
│   ├── ui_sandbox/Combined_sandbox/            # Combined System workbench under active development
│   └── tests/                                  # Automated test suite
│
└── old_stuff/                                  # Archived legacy prototypes
```
