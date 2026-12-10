"""
Equivalence and Regression Tests for CSV Ingestion & Simulation Speedups
(`tests/test_csv_performance_and_equivalence.py`).
"""

import unittest
import numpy as np
import pandas as pd

from current_model.core.csv_parser import (
    parse_csv_content,
    parse_csv_preview,
    detect_suggested_columns,
    generate_sample_demo_csv,
)
from current_model.core.load_processor import process_load_profile_data
from current_model.core.solar_engine import (
    calculate_solar_position_and_poa,
    generate_synthetic_solar_weather,
)
from current_model.ui_sandbox.Currentsituation_sandbox.engine.consumption_pipeline import (
    normalize_load_profile_2025,
)
from current_model.ui_sandbox.Combined_sandbox.engine.models_and_presets import (
    CombinedSystemConfig,
    InteractionRulesConfig,
)
from current_model.ui_sandbox.Combined_sandbox.engine.dispatch_simulation import (
    _execute_coupled_dispatch_arrays,
    simulate_combined_system_dispatch,
)
from current_model.ui_sandbox.Combined_sandbox.engine.load_repair_and_extension import (
    LoadRepairConfig,
    _compute_slot_medians,
    apply_load_repair_and_extension,
)


class TestCsvPerformanceAndEquivalence(unittest.TestCase):
    def test_csv_parser_delimiters_and_european_decimals(self):
        csv_eu = "Datum;Uhrzeit;Zaehler_kW\n01.03.2025;00:00;12,5\n01.03.2025;00:15;15,75\n"
        df = parse_csv_content(csv_eu, skiprows=0)
        self.assertEqual(len(df), 2)
        t_cols, p_cols, unit = detect_suggested_columns(df)
        self.assertEqual(t_cols, ["Datum", "Uhrzeit"])
        self.assertEqual(p_cols, ["Zaehler_kW"])
        self.assertIn("kW", unit)
        clean = process_load_profile_data(df, t_cols, p_cols, unit, dayfirst=True)
        self.assertAlmostEqual(float(clean["Total_Demand_kW"].iloc[0]), 12.5, places=3)
        self.assertAlmostEqual(float(clean["Total_Demand_kW"].iloc[1]), 15.75, places=3)
        self.assertEqual(clean["timestamp"].iloc[0], pd.Timestamp("2025-03-01 00:00:00"))

    def test_csv_iso_and_extraneous_id_prefix_and_time_only_fallback(self):
        csv_iso = "timestamp,power_kw\n2025-05-10 08:00:00,42.0\n2025-05-10 08:15:00,48.5\n"
        df_iso = parse_csv_content(csv_iso)
        clean_iso = process_load_profile_data(
            df_iso, ["timestamp"], ["power_kw"], "kW (Active Power - Direct)", dayfirst=False
        )
        self.assertEqual(clean_iso["timestamp"].iloc[1], pd.Timestamp("2025-05-10 08:15:00"))
        self.assertAlmostEqual(float(clean_iso["Total_Demand_kW"].iloc[1]), 48.5, places=3)

        csv_pref = "ts,val\nID123 14.07.2025 12:30,100\nID124 14.07.2025 12:45,120\n"
        df_pref = parse_csv_content(csv_pref)
        clean_pref = process_load_profile_data(
            df_pref, ["ts"], ["val"], "kW (Active Power - Direct)", dayfirst=True
        )
        self.assertEqual(clean_pref["timestamp"].iloc[0], pd.Timestamp("2025-07-14 12:30:00"))

        times = [f"{h:02d}:{m:02d}" for _ in range(2) for h in range(24) for m in (0, 15, 30, 45)]
        df_time_only = pd.DataFrame({"time": times, "kw": np.full(len(times), 10.0)})
        clean_to = process_load_profile_data(
            df_time_only, ["time"], ["kw"], "kW (Active Power - Direct)", dayfirst=True
        )
        self.assertEqual(clean_to["timestamp"].iloc[0], pd.Timestamp("2026-01-01 00:00:00"))
        self.assertEqual(clean_to["timestamp"].iloc[-1], pd.Timestamp("2026-01-02 23:45:00"))

    def test_demo_csv_full_year_pipeline(self):
        _, csv_text = generate_sample_demo_csv(days=365)
        df_raw = parse_csv_content(csv_text, skiprows=0)
        self.assertEqual(len(df_raw), 35040)
        t_cols, p_cols, unit = detect_suggested_columns(df_raw)
        self.assertEqual(len(p_cols), 4)
        df_clean = process_load_profile_data(df_raw, t_cols, p_cols, unit, dayfirst=True)
        self.assertEqual(len(df_clean), 35040)
        ls, _ = normalize_load_profile_2025(df_clean, "Total_Demand_kW", "timestamp")
        self.assertEqual(len(ls.power_kw), 35040)

    def test_normalize_load_profile_non_2025_leap_day_shift(self):
        ts_2024 = pd.to_datetime(["2024-02-28 12:00:00", "2024-02-29 12:00:00", "2024-03-01 12:00:00"])
        df = pd.DataFrame({"timestamp": ts_2024, "Total_Demand_kW": [10.0, 20.0, 30.0]})
        ls, _ = normalize_load_profile_2025(df, "Total_Demand_kW", "timestamp")
        self.assertEqual(len(ls.power_kw), 35040)
        self.assertGreater(float(ls.peak_demand_kw), 0.0)

    def test_dispatch_numpy_fast_path_equivalence(self):
        n = 96
        ts = pd.date_range("2025-01-01 00:00:00", periods=n, freq="15min")
        rem_load = np.linspace(50.0, 150.0, n)
        surplus = np.where(np.arange(n) % 4 == 0, 25.0, 0.0)
        gap = np.zeros(n, dtype=bool)
        gap[10:12] = True
        cfg = CombinedSystemConfig(
            enable_grid=True,
            grid_limit_kw=100.0,
            enable_solar=True,
            enable_battery=False,
            enable_generator=False,
        )
        rules = InteractionRulesConfig()
        out = _execute_coupled_dispatch_arrays(
            rem_load_after_solar_kw=rem_load,
            solar_surplus_kw=surplus,
            grid_limit_kw=100.0,
            system_cfg=cfg,
            rules_cfg=rules,
            gap_mask=gap,
        )
        self.assertEqual(float(out["grid_import_kw"][10]), 0.0)
        self.assertEqual(float(out["solar_export_kw"][10]), 0.0)
        self.assertAlmostEqual(float(out["unmet_overload_kw"][-1]), 50.0, places=4)
        self.assertEqual(float(np.sum(out["bess_discharge_kw"])), 0.0)
        self.assertEqual(float(np.sum(out["gen_output_kw"])), 0.0)

        cfg_no_solar = CombinedSystemConfig(
            enable_grid=True,
            grid_limit_kw=100.0,
            enable_solar=False,
            enable_battery=False,
            enable_generator=False,
        )
        sim = simulate_combined_system_dispatch(rem_load, ts, cfg_no_solar, rules, is_gap=gap)
        self.assertGreater(sim.kpis.baseline_overload_kwh, 0.0)

    def test_vectorized_slot_medians_and_solar_poa(self):
        ts = pd.date_range("2025-01-01 00:00:00", periods=96 * 14, freq="15min")
        power = 100.0 + 20.0 * np.sin(np.arange(len(ts)) * 2.0 * np.pi / 96.0)
        gap = np.zeros(len(ts), dtype=bool)
        gap[50:54] = True
        slot_table, pos_med = _compute_slot_medians(ts, power, gap)
        self.assertEqual(slot_table.shape, (7, 96))
        self.assertGreater(pos_med, 90.0)

        df_w = generate_synthetic_solar_weather(52.3676, 4.9041, tilt_deg=30.0, azimuth_deg=180.0, year=2025)
        self.assertEqual(len(df_w), 35040)
        self.assertGreater(float(df_w["POA_W_m2"].max()), 500.0)
        poa, elev = calculate_solar_position_and_poa(
            ts[:96],
            52.3676,
            4.9041,
            30.0,
            180.0,
            df_w["GHI_W_m2"].to_numpy()[:96],
            df_w["DNI_W_m2"].to_numpy()[:96],
            df_w["DHI_W_m2"].to_numpy()[:96],
        )
        self.assertEqual(len(poa), 96)
        self.assertEqual(len(elev), 96)

    def test_parse_csv_preview_and_usecols(self):
        # 1. Named multi-year CSV: preview reads 50 rows + last row for exact min/max dates
        rows_named = [
            f"{ts.strftime('%d.%m.%Y')};{ts.strftime('%H:%M')};{100 + i % 20:.1f};{999.0}"
            for i, ts in enumerate(pd.date_range("2025-01-01", "2026-05-31 23:45", freq="15min"))
        ]
        csv_named = "Date;Time;Power_kW;Unused_Col\n" + "\n".join(rows_named)
        df_prev, df_last, approx_rows = parse_csv_preview(csv_named, skiprows=0, preview_rows=50)
        self.assertEqual(len(df_prev), 50)
        self.assertIsNotNone(df_last)
        self.assertEqual(len(df_last), 1)
        self.assertGreater(approx_rows, 45000)
        self.assertEqual(str(df_prev["Date"].iloc[0]), "01.01.2025")
        self.assertEqual(str(df_last["Date"].iloc[0]), "31.05.2026")

        df_sel = parse_csv_content(csv_named, skiprows=0, usecols=["Date", "Time", "Power_kW"])
        self.assertEqual(list(df_sel.columns), ["Date", "Time", "Power_kW"])
        self.assertEqual(len(df_sel), len(rows_named))

        # 2. Headerless CSV (date in first row -> Col_1, Col_2, Col_3, Col_4)
        csv_hl = "\n".join([
            f"ID{i};01.01.2025;0{i}:00;{50 + i}"
            for i in range(5)
        ] + ["ID99;31.05.2026;23:45;75"])
        df_hl_prev, df_hl_last, _ = parse_csv_preview(csv_hl, skiprows=0, preview_rows=3)
        self.assertEqual(list(df_hl_prev.columns), ["Col_1", "Col_2", "Col_3", "Col_4"])
        self.assertIsNotNone(df_hl_last)
        self.assertEqual(str(df_hl_last["Col_2"].iloc[0]), "31.05.2026")

        df_hl_sel = parse_csv_content(csv_hl, skiprows=0, usecols=["Col_2", "Col_3", "Col_4"])
        self.assertEqual(list(df_hl_sel.columns), ["Col_2", "Col_3", "Col_4"])
        self.assertEqual(len(df_hl_sel), 6)

    def test_allow_long_gaps_and_accuracy_assessment(self):
        # Build a 365-day dataframe with a 25-day interior gap in spring
        ts = pd.date_range("2025-01-01 00:00:00", periods=35040, freq="15min")
        dow = ts.dayofweek.to_numpy(dtype=float)
        hr = ts.hour.to_numpy(dtype=float)
        power = 120.0 + 80.0 * (dow < 5) * ((hr >= 8) & (hr < 18))
        df_full = pd.DataFrame({"timestamp": ts, "load_kw": power})
        # Drop 25 days (indices 8640..11040, April) so normalize_load_profile_2025 marks a 25-day interior gap
        df_gapped = pd.concat([df_full.iloc[:8640], df_full.iloc[11040:]], ignore_index=True)
        series_gapped, _ = normalize_load_profile_2025(df_gapped)

        # Default (allow_long_gaps=False): >21-day gap remains unfilled
        res_default = apply_load_repair_and_extension(
            series_gapped,
            LoadRepairConfig(gap_method="stitch", allow_long_gaps=False),
        )
        self.assertGreater(res_default.summary["gap_unfilled_pct"], 5.0)
        self.assertTrue(any("left unfilled" in w for w in res_default.warnings))

        # Opt-in allow_long_gaps=True: stitches the 25-day gap & attaches accuracy assessment
        res_long = apply_load_repair_and_extension(
            series_gapped,
            LoadRepairConfig(gap_method="stitch", allow_long_gaps=True),
        )
        self.assertEqual(res_long.summary["gap_unfilled_pct"], 0.0)
        self.assertGreaterEqual(res_long.summary["max_filled_gap_days"], 24.5)
        self.assertTrue(any("Long-gap stitching active" in w for w in res_long.warnings))
        acc = res_long.summary["accuracy_assessment"]
        self.assertTrue(acc["confidence_tier"].startswith("Low"))
        self.assertGreater(acc["estimated_energy_uncertainty_pct"], 0.0)
        self.assertGreaterEqual(acc["max_filled_gap_days"], 24.5)
        self.assertIn("uncertainty", acc["explanation"].lower())

        # Unmodified measured baseline reports Exact (Measured) with 0.0% uncertainty
        series_clean, _ = normalize_load_profile_2025(df_full)
        res_clean = apply_load_repair_and_extension(series_clean, LoadRepairConfig(gap_method="ignore"))
        self.assertEqual(res_clean.summary["accuracy_assessment"]["confidence_tier"], "Exact (Measured)")
        self.assertEqual(res_clean.summary["accuracy_assessment"]["estimated_energy_uncertainty_pct"], 0.0)


if __name__ == "__main__":
    unittest.main()
