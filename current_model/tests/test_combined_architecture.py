"""
Architecture, layering, line-count guardrail, compatibility-shim, and scenario
persistence tests for `ui_sandbox/Combined_sandbox/`.
"""

import ast
import os
import sys
import unittest
from typing import Dict, List, Set, Tuple

_TESTS_DIR = os.path.abspath(os.path.dirname(__file__))
_PROJECT_ROOT = os.path.abspath(os.path.join(_TESTS_DIR, ".."))
_WORKSPACE_DIR = os.path.abspath(os.path.join(_PROJECT_ROOT, ".."))
_COMBINED_ROOT = os.path.join(_PROJECT_ROOT, "ui_sandbox", "Combined_sandbox")

for _p in (_PROJECT_ROOT, _WORKSPACE_DIR):
    if _p not in sys.path:
        sys.path.insert(0, _p)


_CANONICAL_PACKAGES: Tuple[str, ...] = (
    "domain",
    "simulation",
    "scenarios",
    "state",
    "ui",
    "charts",
    "export",
)

_MAX_CANONICAL_LINES = 450


def _iter_package_py_files(package_name: str) -> List[str]:
    pkg_dir = os.path.join(_COMBINED_ROOT, package_name)
    files: List[str] = []
    for dirpath, _dirnames, filenames in os.walk(pkg_dir):
        for fname in filenames:
            if fname.endswith(".py"):
                files.append(os.path.join(dirpath, fname))
    files.sort()
    return files


def _resolve_relative_package(file_path: str, level: int, module: str | None) -> str:
    """Resolves a relative import inside `Combined_sandbox` to its top-level layer name."""
    rel_dir = os.path.relpath(os.path.dirname(file_path), _COMBINED_ROOT)
    parts = [] if rel_dir == "." else rel_dir.replace("\\", "/").split("/")
    steps_up = max(0, int(level) - 1)
    if steps_up > len(parts):
        return "__beyond_combined_root__"
    base_parts = parts[: len(parts) - steps_up]
    if module:
        mod_parts = module.split(".")
        combined = base_parts + mod_parts
    else:
        combined = base_parts
    return combined[0] if combined else ""


def _imported_layers_and_roots(file_path: str) -> Set[str]:
    """Returns referenced top-level external packages and Combined_sandbox layers."""
    with open(file_path, "r", encoding="utf-8") as handle:
        tree = ast.parse(handle.read(), filename=file_path)

    targets: Set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                targets.add(alias.name.split(".")[0])
                if ".Combined_sandbox." in alias.name:
                    tail = alias.name.split(".Combined_sandbox.", 1)[1]
                    targets.add(tail.split(".")[0])
        elif isinstance(node, ast.ImportFrom):
            if node.level == 0:
                if node.module:
                    targets.add(node.module.split(".")[0])
                    if ".Combined_sandbox." in node.module:
                        tail = node.module.split(".Combined_sandbox.", 1)[1]
                        targets.add(tail.split(".")[0])
            else:
                rel_layer = _resolve_relative_package(file_path, node.level, node.module)
                if rel_layer:
                    targets.add(rel_layer)
                if node.level == 1 and not node.module:
                    for alias in node.names:
                        targets.add(alias.name.split(".")[0])
    return targets


class TestCombinedSandboxArchitecture(unittest.TestCase):
    """Enforces clean modular layering, compact file sizes, and legacy shim parity."""

    def test_layer_dependency_boundaries(self) -> None:
        forbidden_by_layer: Dict[str, Set[str]] = {
            "domain": {"streamlit", "simulation", "scenarios", "state", "ui", "charts", "export"},
            "simulation": {"streamlit", "ui"},
            "scenarios": {"streamlit", "ui"},
        }
        violations: List[str] = []
        for layer, forbidden in forbidden_by_layer.items():
            for fp in _iter_package_py_files(layer):
                refs = _imported_layers_and_roots(fp)
                bad = sorted(refs & forbidden)
                if bad:
                    rel = os.path.relpath(fp, _COMBINED_ROOT).replace("\\", "/")
                    violations.append(f"{rel} imports forbidden {bad}")

        self.assertEqual(
            violations,
            [],
            "Layer dependency boundary violation(s):\n" + "\n".join(violations),
        )

    def test_canonical_modules_within_line_budget(self) -> None:
        oversized: List[str] = []
        total_files = 0
        for pkg in _CANONICAL_PACKAGES:
            for fp in _iter_package_py_files(pkg):
                total_files += 1
                with open(fp, "r", encoding="utf-8") as handle:
                    line_count = sum(1 for _ in handle)
                if line_count > _MAX_CANONICAL_LINES:
                    rel = os.path.relpath(fp, _COMBINED_ROOT).replace("\\", "/")
                    oversized.append(f"{rel}: {line_count} lines (limit {_MAX_CANONICAL_LINES})")

        self.assertGreater(total_files, 100)
        self.assertEqual(
            oversized,
            [],
            "Canonical module(s) exceed line budget:\n" + "\n".join(oversized),
        )

    def test_compatibility_shims_import_cleanly(self) -> None:
        import ui_sandbox.Combined_sandbox.combined_charts as combined_charts
        import ui_sandbox.Combined_sandbox.combined_excel_exporter as combined_excel_exporter
        import ui_sandbox.Combined_sandbox.combined_sandbox_engine as combined_sandbox_engine
        import ui_sandbox.Combined_sandbox.engine.models_and_presets as models_and_presets
        import ui_sandbox.Combined_sandbox.pdf_report.report_builder as report_builder
        import ui_sandbox.Combined_sandbox.views.level1_overview_bar as level1_overview_bar
        import ui_sandbox.Combined_sandbox.views.state_and_helpers as state_and_helpers
        import ui_sandbox.Combined_sandbox.views.subtab7_scenario_comparison as subtab7

        self.assertTrue(hasattr(combined_sandbox_engine, "ENGINE_VERSION"))
        self.assertTrue(hasattr(models_and_presets, "CombinedSystemConfig"))
        self.assertTrue(hasattr(combined_charts, "create_combined_dispatch_soc_figure"))
        self.assertTrue(hasattr(combined_excel_exporter, "build_combined_verification_excel_bytes"))
        self.assertTrue(hasattr(report_builder, "build_combined_system_pdf_bytes"))
        self.assertTrue(hasattr(state_and_helpers, "_init_session_defaults"))
        self.assertTrue(hasattr(level1_overview_bar, "render_level1_overview_bar"))
        self.assertTrue(hasattr(subtab7, "render_subtab7_scenario_comparison"))

    def test_dracscen_grid_limit_roundtrip_and_widget_sync(self) -> None:
        from ui_sandbox.Combined_sandbox.domain.models import (
            CombinedFinancialConfig,
            CombinedSystemConfig,
            InteractionRulesConfig,
        )
        from ui_sandbox.Combined_sandbox.scenarios.bundle_reader import load_scenario_bundle_bytes
        from ui_sandbox.Combined_sandbox.scenarios.bundle_writer import build_scenario_bundle_bytes
        from ui_sandbox.Combined_sandbox.simulation.dispatch import simulate_combined_system_dispatch
        from ui_sandbox.Currentsituation_sandbox.engine.consumption_pipeline import (
            synthesize_benchmark_load_profile_2025,
        )

        load_series = synthesize_benchmark_load_profile_2025(nominal_peak_kw=500.0)
        sys_cfg = CombinedSystemConfig(
            enable_grid=True,
            grid_limit_kw=430.0,
            enable_battery=True,
            battery_capacity_kwh=200.0,
            battery_power_kw=100.0,
        )
        rules_cfg = InteractionRulesConfig()
        fin_cfg = CombinedFinancialConfig()
        sim_res = simulate_combined_system_dispatch(
            load_kw=load_series.power_kw,
            timestamps=load_series.timestamps,
            system_cfg=sys_cfg,
            rules_cfg=rules_cfg,
        )

        bundle_bytes = build_scenario_bundle_bytes(
            scenario_name="GridLimitRoundtripCheck",
            load_series=load_series,
            load_label="Benchmark 500 kW",
            system_cfg=sys_cfg,
            rules_cfg=rules_cfg,
            financial_cfg=fin_cfg,
            sim_res=sim_res,
            include_figures=False,
        )
        restored = load_scenario_bundle_bytes(bundle_bytes)
        self.assertAlmostEqual(float(restored["system_config"].grid_limit_kw), 430.0, places=6)
        mix_sync = restored["widget_sync"]["comb_pending_mix_widget_sync"]
        self.assertAlmostEqual(float(mix_sync["comb_grid_limit_input"]), 430.0, places=6)
        self.assertAlmostEqual(float(mix_sync["comb_mix_grid_limit_num"]), 430.0, places=6)


if __name__ == "__main__":
    unittest.main()
