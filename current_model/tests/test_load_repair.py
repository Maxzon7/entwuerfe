"""
========================================================================================
Unit Tests & Artificial Gap-Masking Benchmark for Load Repair & Extension
(`tests/test_load_repair.py`)
========================================================================================
"""

import io
import zipfile
import unittest
import numpy as np
import pandas as pd

try:
    import openpyxl
except ImportError:
    openpyxl = None  # type: ignore

from current_model.ui_sandbox.Currentsituation_sandbox.engine.config_and_models import LoadSeries2025
from current_model.ui_sandbox.Currentsituation_sandbox.engine.consumption_pipeline import (
    classify_liander_tou_window,
    create_reference_2025_timestamps,
)
from current_model.ui_sandbox.Combined_sandbox.combined_sandbox_engine import (
    PROV_MEASURED,
    PROV_GAP_UNFILLED,
    PROV_LINEAR_IMPUTED,
    PROV_STITCHED,
    PROV_EXTRAPOLATED_TILED,
    PROV_EXTRAPOLATED_BILL_CALIBRATED,
    CombinedSystemConfig,
    InteractionRulesConfig,
    CombinedFinancialConfig,
    LoadRepairConfig,
    diagnose_load_profile,
    apply_load_repair_and_extension,
    simulate_combined_system_dispatch,
    evaluate_combined_financials,
    format_load_quality_summary_text,
    build_scenario_bundle_bytes,
    load_scenario_bundle_bytes,
)
from current_model.ui_sandbox.Combined_sandbox.combined_excel_exporter import (
    build_combined_verification_excel_bytes,
)
from current_model.ui_sandbox.Combined_sandbox.views.state_and_helpers import _load_fingerprint


def _make_commercial_2025_series(seed: int = 7) -> LoadSeries2025:
    """Builds a realistic 35,040-step commercial load profile with weekday/weekend cycles and peaks."""
    rng = np.random.default_rng(seed)
    ts = create_reference_2025_timestamps()
    dow = ts.dayofweek.to_numpy(dtype=float)
    hr = ts.hour.to_numpy(dtype=float) + ts.minute.to_numpy(dtype=float) / 60.0
    month = ts.month.to_numpy(dtype=float)

    is_wd = (dow < 5).astype(float)
    day_shape = np.where((hr >= 7.0) & (hr < 18.0), 1.0, 0.25)
    seasonal = 1.0 + 0.20 * np.cos((month - 1.0) * 2.0 * np.pi / 12.0)
    base_kw = (60.0 + 180.0 * is_wd * day_shape) * seasonal
    noise = rng.normal(0.0, 8.0, size=len(ts))
    power_kw = np.clip(base_kw + noise, 15.0, None)

    # Inject sharp deterministic 15-min peaks on workdays
    peak_mask = (dow < 5) & (hr == 10.5)
    power_kw[peak_mask] += 95.0

    return LoadSeries2025(
        timestamps=ts,
        power_kw=power_kw,
        energy_kwh=power_kw * 0.25,
        month_indices=ts.month.to_numpy(dtype=np.intp),
        is_peak_tou=classify_liander_tou_window(ts),
    )


class TestLoadRepairPhase2(unittest.TestCase):
    def test_diagnosis_detects_gaps_dst_and_suspicious_zero_drops(self) -> None:
        base = _make_commercial_2025_series()
        p = base.power_kw.copy()
        is_gap = np.zeros(len(p), dtype=bool)

        # 1) Probable DST gap: last Sunday of March 2025 (2025-03-30 02:00..02:45) -> 4 steps
        dst_mask = (
            (base.timestamps >= pd.Timestamp("2025-03-30 02:00:00"))
            & (base.timestamps <= pd.Timestamp("2025-03-30 02:45:00"))
        )
        is_gap[dst_mask] = True
        p[dst_mask] = 0.0

        # 2) Medium 5-day gap in August
        aug_mask = (
            (base.timestamps >= pd.Timestamp("2025-08-11 00:00:00"))
            & (base.timestamps < pd.Timestamp("2025-08-16 00:00:00"))
        )
        is_gap[aug_mask] = True
        p[aug_mask] = 0.0

        # 3) Suspicious 0-kW logger drop during Wednesday midday (8 steps = 2 hours)
        drop_mask = (
            (base.timestamps >= pd.Timestamp("2025-05-14 10:00:00"))
            & (base.timestamps < pd.Timestamp("2025-05-14 12:00:00"))
        )
        p[drop_mask] = 0.0

        gapped = LoadSeries2025(
            timestamps=base.timestamps,
            power_kw=p,
            energy_kwh=p * 0.25,
            month_indices=base.month_indices,
            is_peak_tou=base.is_peak_tou,
            is_gap=is_gap,
            recorded_days=359.9,
            is_full_year=True,
        )

        diag = diagnose_load_profile(gapped)
        self.assertEqual(len(diag.interior_gaps), 2)
        self.assertEqual(diag.dst_gap_count, 1)
        self.assertTrue(any(g.is_probable_dst for g in diag.interior_gaps))
        self.assertEqual(len(diag.suspicious_zero_drops), 1)
        self.assertEqual(diag.recommended_gap_method, "auto_hybrid")

        # Suspicious 0-kW drops must NOT be auto-filled unless user opts in
        res_default = apply_load_repair_and_extension(
            gapped, LoadRepairConfig(gap_method="auto_hybrid", treat_zero_drops_as_gaps=False), diag
        )
        self.assertTrue(np.allclose(res_default.repaired_series.power_kw[drop_mask], 0.0))

        res_opt_in = apply_load_repair_and_extension(
            gapped, LoadRepairConfig(gap_method="auto_hybrid", treat_zero_drops_as_gaps=True), diag
        )
        self.assertTrue(np.all(res_opt_in.repaired_series.power_kw[drop_mask] > 50.0))

    def test_crc32_fingerprint_distinguishes_similar_energy_repairs(self) -> None:
        base = _make_commercial_2025_series()
        p1 = base.power_kw.copy()
        p2 = base.power_kw.copy()
        # Swap two steps so total_energy_kwh and peak_demand_kw are 100% identical
        p2[100], p2[101] = p2[101] + 5.0, p2[100] - 5.0
        s1 = LoadSeries2025(
            timestamps=base.timestamps,
            power_kw=p1,
            energy_kwh=p1 * 0.25,
            month_indices=base.month_indices,
            is_peak_tou=base.is_peak_tou,
        )
        s2 = LoadSeries2025(
            timestamps=base.timestamps,
            power_kw=p2,
            energy_kwh=p2 * 0.25,
            month_indices=base.month_indices,
            is_peak_tou=base.is_peak_tou,
        )
        self.assertNotEqual(_load_fingerprint(s1), _load_fingerprint(s2))

    def test_metadata_recomputation_prevents_financial_double_extrapolation(self) -> None:
        base = _make_commercial_2025_series()
        # Simulate a profile with 30 days of interior gap -> recorded_days = 335 (< 350 -> is_full_year=False)
        p = base.power_kw.copy()
        is_gap = np.zeros(len(p), dtype=bool)
        gap_mask = (
            (base.timestamps >= pd.Timestamp("2025-07-01 00:00:00"))
            & (base.timestamps < pd.Timestamp("2025-07-20 00:00:00"))
        )
        is_gap[gap_mask] = True
        p[gap_mask] = 0.0
        partial = LoadSeries2025(
            timestamps=base.timestamps,
            power_kw=p,
            energy_kwh=p * 0.25,
            month_indices=base.month_indices,
            is_peak_tou=base.is_peak_tou,
            is_gap=is_gap,
            recorded_days=346.0,
            is_full_year=False,
        )
        res = apply_load_repair_and_extension(
            partial, LoadRepairConfig(gap_method="auto_hybrid")
        )
        rep = res.repaired_series
        self.assertTrue(rep.is_full_year)
        self.assertEqual(rep.recorded_days, 365.0)
        self.assertFalse(np.any(rep.is_gap))

        sim_res = simulate_combined_system_dispatch(
            load_kw=rep.power_kw,
            timestamps=rep.timestamps,
            system_cfg=CombinedSystemConfig(enable_grid=True, grid_limit_kw=250.0, enable_financials=True),
            rules_cfg=InteractionRulesConfig(),
            is_gap=rep.is_gap,
        )
        fin_res = evaluate_combined_financials(sim_res, CombinedFinancialConfig(allow_partial_year_15y_extrapolation=True))
        self.assertIsNotNone(fin_res.financial_kpis)
        self.assertFalse(fin_res.financial_kpis.is_extrapolated_15y)
        self.assertEqual(fin_res.financial_kpis.extrapolation_factor, 1.0)

    def test_artificial_gap_masking_benchmark(self) -> None:
        """
        Masks 1.5-hour micro-gaps and a 14-day August block gap from a ground-truth 2025 profile
        and verifies energy accuracy & 15-min peak preservation across repair strategies.
        """
        truth = _make_commercial_2025_series(seed=42)
        p_gapped = truth.power_kw.copy()
        gap_mask = np.zeros(len(p_gapped), dtype=bool)

        # Micro-gaps (6 steps = 1.5 h each)
        micro_slices = [
            (truth.timestamps >= pd.Timestamp("2025-02-12 09:00:00")) & (truth.timestamps < pd.Timestamp("2025-02-12 10:30:00")),
            (truth.timestamps >= pd.Timestamp("2025-04-16 14:00:00")) & (truth.timestamps < pd.Timestamp("2025-04-16 15:30:00")),
        ]
        for m in micro_slices:
            gap_mask |= m
        # 14-day block gap in August
        block_mask = (
            (truth.timestamps >= pd.Timestamp("2025-08-18 00:00:00"))
            & (truth.timestamps < pd.Timestamp("2025-09-01 00:00:00"))
        )
        gap_mask |= block_mask
        p_gapped[gap_mask] = 0.0

        gapped_series = LoadSeries2025(
            timestamps=truth.timestamps,
            power_kw=p_gapped,
            energy_kwh=p_gapped * 0.25,
            month_indices=truth.month_indices,
            is_peak_tou=truth.is_peak_tou,
            is_gap=gap_mask,
            recorded_days=round(float(np.sum(~gap_mask)) * 0.25 / 24.0, 2),
            is_full_year=True,
        )

        res_ignore = apply_load_repair_and_extension(gapped_series, LoadRepairConfig(gap_method="ignore"))
        res_linear = apply_load_repair_and_extension(gapped_series, LoadRepairConfig(gap_method="linear_micro"))
        res_stitch = apply_load_repair_and_extension(gapped_series, LoadRepairConfig(gap_method="stitch"))
        res_hybrid = apply_load_repair_and_extension(gapped_series, LoadRepairConfig(gap_method="auto_hybrid"))

        truth_kwh = truth.total_energy_kwh
        err_ignore = abs(res_ignore.repaired_series.total_energy_kwh - truth_kwh) / truth_kwh
        err_hybrid = abs(res_hybrid.repaired_series.total_energy_kwh - truth_kwh) / truth_kwh
        err_stitch = abs(res_stitch.repaired_series.total_energy_kwh - truth_kwh) / truth_kwh

        # Hybrid and Stitch must dramatically outperform Ignore on total annual energy
        self.assertLess(err_hybrid, 0.01)
        self.assertLess(err_stitch, 0.01)
        self.assertGreater(err_ignore, 0.025)

        # Linear micro must close micro-gaps without touching the 14-day block gap
        for m in micro_slices:
            self.assertFalse(np.any(res_linear.repaired_series.is_gap[m]))
            self.assertTrue(np.all(res_linear.provenance_mask[m] == PROV_LINEAR_IMPUTED))
        self.assertTrue(np.all(res_linear.repaired_series.is_gap[block_mask]))

        # Hybrid must preserve 15-min peak magnitude within the 14-day block gap closely
        truth_block_peak = float(np.max(truth.power_kw[block_mask]))
        hybrid_block_peak = float(np.max(res_hybrid.repaired_series.power_kw[block_mask]))
        self.assertAlmostEqual(hybrid_block_peak, truth_block_peak, delta=0.15 * truth_block_peak)
        self.assertTrue(np.all(res_hybrid.provenance_mask[block_mask] == PROV_STITCHED))
        self.assertIn("measured", format_load_quality_summary_text(res_hybrid.summary))

    def test_short_profile_extension_e1_tiling_and_e3_bill_calibration(self) -> None:
        base = _make_commercial_2025_series(seed=11)
        # Keep only 28 days (Feb 2025) as a partial-year sample
        sample_mask = (
            (base.timestamps >= pd.Timestamp("2025-02-01 00:00:00"))
            & (base.timestamps < pd.Timestamp("2025-03-01 00:00:00"))
        )
        p_sub = np.where(sample_mask, base.power_kw, 0.0)
        gap_sub = ~sample_mask
        partial = LoadSeries2025(
            timestamps=base.timestamps,
            power_kw=p_sub,
            energy_kwh=p_sub * 0.25,
            month_indices=base.month_indices,
            is_peak_tou=base.is_peak_tou,
            is_gap=gap_sub,
            active_start_ts=pd.Timestamp("2025-02-01 00:00:00"),
            active_end_ts=pd.Timestamp("2025-02-28 23:45:00"),
            recorded_days=28.0,
            active_months=[2],
            is_full_year=False,
        )

        # E1: Calendar-Sync Weekly Tiling
        res_e1 = apply_load_repair_and_extension(
            partial, LoadRepairConfig(extension_method="weekly_tiling")
        )
        s_e1 = res_e1.repaired_series
        self.assertTrue(s_e1.is_full_year)
        self.assertEqual(s_e1.recorded_days, 365.0)
        self.assertFalse(np.any(s_e1.is_gap))
        self.assertTrue(np.allclose(s_e1.power_kw[sample_mask], base.power_kw[sample_mask]))
        self.assertTrue(np.all(res_e1.provenance_mask[sample_mask] == PROV_MEASURED))
        self.assertTrue(np.all(res_e1.provenance_mask[~sample_mask] == PROV_EXTRAPOLATED_TILED))
        self.assertTrue(any("Annual Peak Caveat" in w for w in res_e1.warnings))

        # E3: Monthly-Bill Energy Calibration
        bill_targets = {m: 80_000.0 + 5_000.0 * (m % 4) for m in range(1, 13)}
        res_e3 = apply_load_repair_and_extension(
            partial,
            LoadRepairConfig(extension_method="monthly_bill_energy", monthly_bill_kwh=bill_targets),
        )
        s_e3 = res_e3.repaired_series
        self.assertTrue(s_e3.is_full_year)
        for m, target_kwh in bill_targets.items():
            m_kwh = float(np.sum(s_e3.power_kw[s_e3.month_indices == m]) * 0.25)
            self.assertAlmostEqual(m_kwh, target_kwh, delta=0.01 * target_kwh)
        self.assertTrue(np.any(res_e3.provenance_mask == PROV_EXTRAPOLATED_BILL_CALIBRATED))

    def test_short_profile_under_7_days_blocks_extension(self) -> None:
        base = _make_commercial_2025_series(seed=5)
        sample_mask = (
            (base.timestamps >= pd.Timestamp("2025-05-01 00:00:00"))
            & (base.timestamps < pd.Timestamp("2025-05-05 00:00:00"))
        )
        p_sub = np.where(sample_mask, base.power_kw, 0.0)
        partial_4d = LoadSeries2025(
            timestamps=base.timestamps,
            power_kw=p_sub,
            energy_kwh=p_sub * 0.25,
            month_indices=base.month_indices,
            is_peak_tou=base.is_peak_tou,
            is_gap=~sample_mask,
            active_start_ts=pd.Timestamp("2025-05-01 00:00:00"),
            active_end_ts=pd.Timestamp("2025-05-04 23:45:00"),
            recorded_days=4.0,
            active_months=[5],
            is_full_year=False,
        )
        res = apply_load_repair_and_extension(
            partial_4d, LoadRepairConfig(extension_method="weekly_tiling")
        )
        self.assertFalse(res.repaired_series.is_full_year)
        self.assertTrue(any("7-day minimum" in w for w in res.warnings))

    def test_dracscen_bundle_provenance_roundtrip_and_excel_export(self) -> None:
        base = _make_commercial_2025_series(seed=19)
        p = base.power_kw.copy()
        gap_mask = np.zeros(len(p), dtype=bool)
        block = (
            (base.timestamps >= pd.Timestamp("2025-06-09 00:00:00"))
            & (base.timestamps < pd.Timestamp("2025-06-12 00:00:00"))
        )
        gap_mask[block] = True
        p[block] = 0.0
        gapped = LoadSeries2025(
            timestamps=base.timestamps,
            power_kw=p,
            energy_kwh=p * 0.25,
            month_indices=base.month_indices,
            is_peak_tou=base.is_peak_tou,
            is_gap=gap_mask,
            recorded_days=362.0,
            is_full_year=True,
        )
        rep_res = apply_load_repair_and_extension(gapped, LoadRepairConfig(gap_method="auto_hybrid"))
        rep_series = rep_res.repaired_series

        sys_cfg = CombinedSystemConfig(enable_grid=True, grid_limit_kw=250.0, enable_financials=False)
        rules_cfg = InteractionRulesConfig()
        fin_cfg = CombinedFinancialConfig()
        sim_res = simulate_combined_system_dispatch(
            load_kw=rep_series.power_kw,
            timestamps=rep_series.timestamps,
            system_cfg=sys_cfg,
            rules_cfg=rules_cfg,
            is_gap=rep_series.is_gap,
            provenance_mask=rep_series.provenance_mask,
            load_quality_summary=rep_series.repair_metadata,
        )

        # Verify Excel Sheet 1 includes Load Data Quality & Provenance row (when openpyxl is installed)
        if openpyxl is not None:
            xlsx_bytes = build_combined_verification_excel_bytes(sim_res)
            wb = openpyxl.load_workbook(io.BytesIO(xlsx_bytes), read_only=True)
            ws1_rows = list(wb["Summary & KPIs"].iter_rows(values_only=True))
            wb.close()
            self.assertTrue(
                any(len(r) >= 3 and r[1] == "Load Data Quality & Provenance" and "measured" in str(r[2]) for r in ws1_rows)
            )

        # Verify .dracscen bundle round-trip preserves provenance_mask & repair_metadata
        bundle_bytes = build_scenario_bundle_bytes(
            scenario_name="Repair Roundtrip Test",
            load_series=rep_series,
            load_label="Test [Auto-Hybrid]",
            system_cfg=sys_cfg,
            rules_cfg=rules_cfg,
            financial_cfg=fin_cfg,
            sim_res=sim_res,
            include_figures=False,
        )
        restored = load_scenario_bundle_bytes(bundle_bytes)
        r_load = restored["load_series"]
        r_sim = restored["sim_res"]
        self.assertIsNotNone(r_load.provenance_mask)
        self.assertTrue(np.array_equal(r_load.provenance_mask, rep_series.provenance_mask))
        self.assertIsNotNone(r_load.repair_metadata)
        self.assertEqual(r_load.repair_metadata.get("gap_method"), "auto_hybrid")
        self.assertIsNotNone(r_sim.provenance_mask)
        self.assertIsNotNone(r_sim.load_quality_summary)

        # Verify legacy bundle compatibility when provenance fields are absent
        buf_in = zipfile.ZipFile(io.BytesIO(bundle_bytes), "r")
        buf_out = io.BytesIO()
        with zipfile.ZipFile(buf_out, "w", compression=zipfile.ZIP_DEFLATED) as zout:
            for item in buf_in.infolist():
                if item.filename == "arrays.npz":
                    npz = np.load(io.BytesIO(buf_in.read(item.filename)))
                    kept = {k: npz[k] for k in npz.files if k != "load_provenance_mask"}
                    arr_io = io.BytesIO()
                    np.savez_compressed(arr_io, **kept)
                    zout.writestr(item.filename, arr_io.getvalue())
                else:
                    zout.writestr(item.filename, buf_in.read(item.filename))
        buf_in.close()
        legacy_restored = load_scenario_bundle_bytes(buf_out.getvalue())
        self.assertIsNone(legacy_restored["load_series"].provenance_mask)


if __name__ == "__main__":
    unittest.main()
