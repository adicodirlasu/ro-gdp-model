"""Automated unit & integration tests for Phase 6 production modules."""

from __future__ import annotations

import json
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path

import pandas as pd

ROOT_DIR = Path(__file__).resolve().parents[1]
SRC_DIR = ROOT_DIR / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from dashboard_builder import build_html_dashboard, build_markdown_bulletin  # noqa: E402
from monitoring import detect_nowcast_context, evaluate_model_drift  # noqa: E402
from overlay import (  # noqa: E402
    apply_overlays,
    audit_overlay_value_added,
    load_overlays,
    log_forecast_run,
)
from sync_data_monthly import _decode_jsonstat, _norm_time  # noqa: E402
from run_monthly_update import build_monthly_email_summary  # noqa: E402


class TestProductionPipeline(unittest.TestCase):
    def test_overlay_validation_and_immutability(self) -> None:
        pure = {"2026-Q4": 0.45, "2027-Q1": 0.55, "2027-Q2": 0.60}
        pure_orig = dict(pure)
        overlays = [
            {
                "overlay_id": "OVL-ACTIVE-1",
                "target_quarter": "2027-Q1",
                "delta_pp": -0.20,
                "category": "fiscal",
                "author": "Test",
                "created_at": "2026-12-07",
                "rationale": "Test active",
                "status": "active",
            },
            {
                "overlay_id": "OVL-DRAFT-2",
                "target_quarter": "2027-Q2",
                "delta_pp": -0.50,
                "category": "agriculture",
                "author": "Test",
                "created_at": "2026-12-07",
                "rationale": "Draft should not apply",
                "status": "draft",
            },
        ]
        res = apply_overlays(pure, overlays)
        self.assertEqual(pure, pure_orig)
        self.assertAlmostEqual(res["final_path"]["2026-Q4"], 0.45)
        self.assertAlmostEqual(res["final_path"]["2027-Q1"], 0.35)
        self.assertAlmostEqual(res["final_path"]["2027-Q2"], 0.60)
        self.assertEqual(len(res["applied_overlays"]), 1)

        with tempfile.TemporaryDirectory() as tmp:
            bad_yaml = Path(tmp) / "bad_overlays.yaml"
            bad_yaml.write_text(
                """overlays:
  - overlay_id: "BAD"
    target_quarter: "2027-Q1"
    delta_pp: 4.5
    category: "fiscal"
    status: "active"
    rationale: "Too big"
""",
                encoding="utf-8",
            )
            with self.assertRaises(ValueError):
                load_overlays(bad_yaml)

    def test_sqlite_logging_and_value_added_audit(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            db_path = Path(tmp) / "test_vintage.sqlite"
            pure = {"2026-Q4": 0.50, "2027-Q1": 0.60}
            final = {"2026-Q4": 0.50, "2027-Q1": 0.40}
            applied = [
                {
                    "overlay_id": "OVL-TEST",
                    "target_quarter": "2027-Q1",
                    "delta_pp": -0.20,
                    "category": "fiscal",
                    "author": "UnitTest",
                    "created_at": "2026-12-07",
                    "rationale": "Testing",
                    "status": "active",
                }
            ]
            run_id = log_forecast_run(
                db_path=db_path,
                run_meta={
                    "vintage_date": "2026-12-07",
                    "forecast_quarter": "2026-Q4",
                    "inferred_stage": "M3",
                },
                pure_path=pure,
                final_path=final,
                model_paths={"AR1_Benchmark": {"2026-Q4": 0.55}},
                applied_overlays=applied,
            )
            self.assertGreaterEqual(run_id, 1)

            conn = sqlite3.connect(str(db_path))
            n_runs = conn.execute("SELECT COUNT(*) FROM forecast_runs").fetchone()[0]
            n_vals = conn.execute("SELECT COUNT(*) FROM forecast_values").fetchone()[0]
            n_ov = conn.execute("SELECT COUNT(*) FROM expert_overlays_audit").fetchone()[0]
            conn.close()
            self.assertEqual(n_runs, 1)
            self.assertEqual(n_vals, 3)
            self.assertEqual(n_ov, 1)

            # Synthetic settled actuals showing overlay helped (0.42 closer to 0.40 than 0.60)
            actuals = pd.Series({"2026-Q4": 0.50, "2027-Q1": 0.42})
            audit = audit_overlay_value_added(db_path, actuals)
            self.assertEqual(audit["n_evaluated"], 2)
            self.assertEqual(audit["n_with_nonzero_overlay"], 1)
            self.assertGreater(audit["value_added_pp"], 0.0)

    def test_monitoring_context_and_drift_live_files(self) -> None:
        m_stat = pd.read_csv(ROOT_DIR / "data" / "processed" / "features_monthly_stationary.csv", index_col=0)
        q_df = pd.read_csv(ROOT_DIR / "data" / "processed" / "features_quarterly_modeling.csv", index_col=0)
        ctx = detect_nowcast_context(m_stat, q_df)
        self.assertEqual(ctx["last_actual_gdp_q"], "2026-Q3")
        self.assertEqual(ctx["forecast_quarter"], "2026-Q4")
        self.assertIn(ctx["inferred_stage"], {"M1", "M2", "M3", "PRE_FLASH"})

        drift = evaluate_model_drift(
            ROOT_DIR / "outputs" / "phase5_backtest_predictions.csv",
            ROOT_DIR / "outputs" / "phase5_metrics_table.csv",
            ROOT_DIR / "outputs" / "phase5_backtest_summary.json",
        )
        self.assertIn(drift["overall_drift_status"], {"HEALTHY", "WATCH", "DRIFT_ALERT"})
        self.assertGreaterEqual(len(drift["drift_table"]), 16)

    def test_dashboard_builder_svg_outputs(self) -> None:
        with open(ROOT_DIR / "outputs" / "phase5_backtest_summary.json", "r", encoding="utf-8") as f:
            s5 = json.load(f)
        mock_report = {
            "model_version": "6.0.0",
            "run_id": 99,
            "context": {
                "last_actual_gdp_q": "2026-Q3",
                "last_actual_gdp_val": -0.05,
                "forecast_quarter": "2026-Q4",
                "inferred_stage": "M3",
            },
            "historical_tail_qoq": {"2025-Q4": 0.4, "2026-Q1": 0.2, "2026-Q2": 0.3, "2026-Q3": -0.05},
            "forecast_table": [
                {
                    "quarter": "2026-Q4",
                    "Ensemble_Pure": 0.45,
                    "Ensemble_Final": 0.45,
                    "Overlay_Delta_pp": 0.0,
                    "BVAR_GLP": 0.50,
                    "BVAR_P10": -0.80,
                    "BVAR_P90": 1.80,
                    "AR1_Benchmark": 0.42,
                },
                {
                    "quarter": "2027-Q1",
                    "Ensemble_Pure": 0.55,
                    "Ensemble_Final": 0.55,
                    "Overlay_Delta_pp": 0.0,
                    "BVAR_GLP": 0.60,
                    "BVAR_P10": -0.90,
                    "BVAR_P90": 2.00,
                    "AR1_Benchmark": 0.48,
                },
            ],
            "bvar_fan_bands": {"2026-Q4": {"p10": -0.8, "p90": 1.8}, "2027-Q1": {"p10": -0.9, "p90": 2.0}},
            "bvar_scenarios": {"adverse_ea20": {"2026-Q4": 0.2, "2027-Q1": 0.1}, "favorable_ea20": {"2026-Q4": 0.7, "2027-Q1": 0.9}},
            "t0_model_predictions": {"Ensemble_Final": 0.45, "Block_DFM": 0.40, "AR1_Benchmark": 0.42},
            "news_decomposition": [{"news_block": "RO_Soft_ECFIN", "indicators_updated_count": 7, "nowcast_after": 0.45, "impact_pp": -0.05}],
            "mint_reconciliation": {"reconciled_components_growth": {"RO_HH_CONS_QOQ": 0.5}, "reconciled_pp_contributions": {"RO_HH_CONS_QOQ": 0.3}},
            "growth_at_risk": {"prob_contraction_lt_0": 0.28, "quantiles": {"p05": -1.1, "p50": 0.5, "p90": 1.9}},
            "annual_gdp": {"ensemble_final": {"annual_growth_pct": {"2026": 1.4, "2027": 2.1, "2028": 2.4}, "carry_over_into_2027_pp": 0.5}},
            "overlay_summary": {"applied_overlays": [], "all_overlays": []},
            "overlay_value_added_audit": {"n_evaluated": 0},
            "monitoring": {
                "vintage": {"latest_vintage_date": "2026-12-06", "total_series": 410, "total_observations": 258288, "revision_alert_count": 0},
                "drift": {
                    "overall_drift_status": "HEALTHY",
                    "phase5_ex_covid_rmse_by_stage": s5["ex_covid_rmse_by_stage"],
                    "gar_validation": s5["gar_oos_evaluation"]["results"]["Full_2015_2026"],
                    "drift_table": [{"stage": "PRE_FLASH", "model": "Ensemble_Trimmed", "full_ex_covid_rmse": 1.2557, "trailing_8q_rmse": 1.20, "drift_ratio": 0.955, "in_mcs_90": True, "mcs_p_value": 1.0, "status": "OK"}],
                    "bvar_pit_warning": "Diagnostic PIT OK note.",
                },
            },
        }
        with tempfile.TemporaryDirectory() as tmp:
            html_file = build_html_dashboard(mock_report, Path(tmp) / "dash.html")
            md_file = build_markdown_bulletin(mock_report, Path(tmp) / "bulletin.md")
            text = html_file.read_text(encoding="utf-8")
            self.assertGreaterEqual(text.count("<svg"), 3)
            self.assertNotIn("NaN", text)
            self.assertNotIn("undefined", text)
            self.assertTrue(md_file.exists())

    def test_sync_jsonstat_decoder_and_monthly_email_summary(self) -> None:
        mock_js = {
            "id": ["geo", "time"],
            "size": [2, 2],
            "dimension": {
                "geo": {"category": {"index": {"RO": 0, "EA20": 1}}},
                "time": {"category": {"index": {"2026-Q2": 0, "2026-Q3": 1}}},
            },
            "value": {"0": 0.1, "1": 2.1, "3": 0.4},
        }
        rows = _decode_jsonstat(mock_js)
        self.assertEqual(len(rows), 3)
        self.assertEqual(rows[1]["geo"], "RO")
        self.assertEqual(_norm_time("2026Q3"), "2026-Q3")
        self.assertEqual(_norm_time("2026M11"), "2026-11")

        with open(ROOT_DIR / "outputs" / "production" / "latest_forecast_report.json", "r", encoding="utf-8") as f:
            rep = json.load(f)
        with tempfile.TemporaryDirectory() as tmp:
            p = build_monthly_email_summary(rep, {"onedrive": {"status": "OK", "updated": []}, "gdrive": {"status": "OK", "downloaded_count": 0}, "public_apis": {"rows_fetched": 12, "sources_status": {"bnr": "OK"}}}, None, out_path=Path(tmp) / "summary.md")
            txt = p.read_text(encoding="utf-8")
            self.assertIn("2026-Q4", txt)
            self.assertIn("Growth-at-Risk", txt)


if __name__ == "__main__":
    unittest.main()
