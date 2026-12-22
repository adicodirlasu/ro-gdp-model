"""Phase 6 Unified Production Pipeline Orchestrator for Romania GDP Forecasting.

Single-command execution:
    python3 src/run_production_pipeline.py [--run-ingest] [--run-preprocess] [--overlays PATH] [--output-dir DIR] [--skip-db-log]
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

SRC_DIR = Path(__file__).resolve().parent
ROOT_DIR = SRC_DIR.parent
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from dashboard_builder import build_html_dashboard, build_markdown_bulletin  # noqa: E402
from models.benchmarks_and_bridge import (  # noqa: E402
    fit_predict_ar1,
    fit_predict_bridge_bottom_up,
    fit_predict_sar_benchmark,
    fit_predict_umidas,
)
from models.bvar_and_ml import (  # noqa: E402
    fit_predict_bvar_glp,
    fit_predict_elastic_net,
    fit_predict_panel_cee,
)
from models.dfm_nowcast import fit_predict_dfm  # noqa: E402
from models.ensemble_and_risk import (  # noqa: E402
    compute_annual_gdp_and_carryover,
    fit_predict_gar,
    reconcile_mint_expenditure,
)
from monitoring import (  # noqa: E402
    check_vintage_and_revisions,
    detect_nowcast_context,
    evaluate_model_drift,
    next_quarter,
)
from overlay import (  # noqa: E402
    apply_overlays,
    audit_overlay_value_added,
    load_overlays,
    log_forecast_run,
)

PROC_DIR = ROOT_DIR / "data" / "processed"
DB_PATH = ROOT_DIR / "data" / "vintage" / "macro_vintage.sqlite"
CALENDAR_PATH = ROOT_DIR / "config" / "release_calendar_template.yaml"
PHASE5_PREDS_PATH = ROOT_DIR / "outputs" / "phase5_backtest_predictions.csv"
PHASE5_METRICS_PATH = ROOT_DIR / "outputs" / "phase5_metrics_table.csv"
PHASE5_SUMMARY_PATH = ROOT_DIR / "outputs" / "phase5_backtest_summary.json"

CORE_ENSEMBLE_MODELS = ["Block_DFM", "U_MIDAS", "Bridge_Exp", "ElasticNet", "BVAR_GLP"]


def _load_validated_weights(phase5_summary_path: Path) -> dict[str, float]:
    """Read Phase 5 recent causal InvMSE weights for CORE_ENSEMBLE_MODELS."""
    if phase5_summary_path.exists():
        with open(phase5_summary_path, "r", encoding="utf-8") as f:
            s5 = json.load(f)
        w = s5.get("recent_causal_ensemble_weights_preflash", {})
        if all(m in w for m in CORE_ENSEMBLE_MODELS):
            tot = sum(float(w[m]) for m in CORE_ENSEMBLE_MODELS)
            return {m: round(float(w[m]) / tot, 4) for m in CORE_ENSEMBLE_MODELS}
    return {m: round(1.0 / len(CORE_ENSEMBLE_MODELS), 4) for m in CORE_ENSEMBLE_MODELS}


def run_production_pipeline(
    run_ingest: bool = False,
    run_preprocess: bool = False,
    overlays_path: str | Path = ROOT_DIR / "config" / "expert_overlays.yaml",
    output_dir: str | Path = ROOT_DIR / "outputs" / "production",
    skip_db_log: bool = False,
) -> dict[str, Any]:
    """Execute complete end-to-end production GDP nowcast, forecast, overlays, audit & dashboard."""
    t0 = time.time()

    if run_ingest:
        subprocess.run([sys.executable, str(SRC_DIR / "ingest_phase2.py")], cwd=str(ROOT_DIR), check=True)
    if run_preprocess:
        subprocess.run([sys.executable, str(SRC_DIR / "preprocess_eda_phase3.py")], cwd=str(ROOT_DIR), check=True)

    monthly_stat = pd.read_csv(PROC_DIR / "features_monthly_stationary.csv", index_col=0)
    monthly_lvl_sa = pd.read_csv(PROC_DIR / "features_monthly_levels_sa.csv", index_col=0)
    quarterly_df = pd.read_csv(PROC_DIR / "features_quarterly_modeling.csv", index_col=0)
    panel_cee = pd.read_csv(PROC_DIR / "panel_cee_quarterly_modeling.csv")

    ctx = detect_nowcast_context(monthly_stat, quarterly_df)
    t0_q = ctx["forecast_quarter"]
    t1_q = next_quarter(t0_q)
    last_actual_q = ctx["last_actual_gdp_q"]

    covid_cols = ["COVID_DUMMY_2020Q2", "COVID_DUMMY_2020Q3", "COVID_DUMMY_2020Q4"]
    covid_dummies = quarterly_df[covid_cols].copy()
    target_q = quarterly_df["RO_GDP_QOQ_SCA"].copy()

    # 1. Execute multi-model suite dynamically anchored on last_actual_q -> t0_q
    res_ar1 = fit_predict_ar1(target_q, covid_dummies, start_forecast_q=t0_q, horizon=9)
    res_sar = fit_predict_sar_benchmark(target_q, covid_dummies, start_forecast_q=t0_q, horizon=9)
    res_umidas = fit_predict_umidas(monthly_stat, target_q, covid_dummies, forecast_quarter=t0_q)
    res_bridge = fit_predict_bridge_bottom_up(monthly_stat, quarterly_df, covid_dummies, forecast_quarter=t0_q)
    res_dfm = fit_predict_dfm(monthly_stat, target_q, covid_dummies, forecast_quarter=t0_q, train_end_q=last_actual_q)
    # Per Phase 5 finding: BVAR_GLP runs unconditional baseline without linear EA20 PRE_FLASH adjustment;
    # conditional EA20 paths are preserved strictly inside conditional_scenarios.
    res_bvar = fit_predict_bvar_glp(
        monthly_lvl_sa,
        monthly_stat,
        quarterly_df,
        start_forecast_q=t0_q,
        horizon=9,
        end_q=last_actual_q,
        cond_ea20_path=None,
        run_scenarios=True,
    )
    res_enet = fit_predict_elastic_net(monthly_stat, quarterly_df, covid_dummies, forecast_quarter=t0_q)
    res_panel = fit_predict_panel_cee(panel_cee, monthly_stat, forecast_quarter=t0_q)

    # 2. Compute Phase-5-validated Production Ensemble (Ensemble_Pure)
    t0_all_models = {
        "AR1_Benchmark": float(res_ar1["forecasts"][t0_q]),
        "SAR14_Benchmark": float(res_sar["forecasts"][t0_q]),
        "Block_DFM": float(res_dfm["forecasts"][t0_q]),
        "U_MIDAS": float(res_umidas["forecasts"][t0_q]),
        "Bridge_Exp": float(res_bridge["bridge_expenditure"]["forecasts"][t0_q]),
        "Bridge_GVA": float(res_bridge["bridge_gva"]["forecasts"][t0_q]),
        "ElasticNet": float(res_enet["forecasts"][t0_q]),
        "BVAR_GLP": float(res_bvar["forecasts"][t0_q]),
        "Panel_CEE_ML": float(res_panel["forecasts"][t0_q]),
    }

    inv_weights = _load_validated_weights(PHASE5_SUMMARY_PATH)
    ens_inv_mse_t0 = round(sum(inv_weights[m] * t0_all_models[m] for m in CORE_ENSEMBLE_MODELS), 4)
    core_sorted = sorted(t0_all_models[m] for m in CORE_ENSEMBLE_MODELS)
    ens_trimmed_t0 = round(float(np.mean(core_sorted[1:-1])), 4)
    ens_pure_t0 = round(0.5 * ens_trimmed_t0 + 0.5 * ens_inv_mse_t0, 4)

    t0_all_models["Ensemble_Causal_InvMSE"] = ens_inv_mse_t0
    t0_all_models["Ensemble_Trimmed"] = ens_trimmed_t0
    t0_all_models["Ensemble_Pure"] = ens_pure_t0

    # Multi-quarter pure path (T0..T+8)
    qs_horizon = sorted(res_bvar["forecasts"].keys())
    pure_path: dict[str, float] = {}
    for q in qs_horizon:
        if q == t0_q:
            pure_path[q] = ens_pure_t0
        elif q == t1_q and t1_q in res_dfm["forecasts"]:
            pure_path[q] = round(0.5 * res_dfm["forecasts"][t1_q] + 0.5 * res_bvar["forecasts"][t1_q], 4)
        else:
            pure_path[q] = round(0.85 * res_bvar["forecasts"][q] + 0.15 * res_ar1["forecasts"][q], 4)

    # 3. Apply Expert Judgment Overlay Protocol (strict separation Pure vs Final)
    overlays_list = load_overlays(overlays_path)
    ov_res = apply_overlays(pure_path, overlays_list)
    final_path = ov_res["final_path"]
    t0_all_models["Ensemble_Final"] = float(final_path[t0_q])

    # 4. Hierarchical MinT Reconciliation & Growth-at-Risk & Annual Growth + Carry-Over
    res_mint = reconcile_mint_expenditure(
        final_path[t0_q],
        res_bridge["bridge_expenditure"]["components_q4_growth"],
        quarterly_df,
    )
    res_gar = fit_predict_gar(
        quarterly_df,
        monthly_stat,
        res_dfm["factor_all_q"],
        forecast_quarter=t0_q,
        train_end_q=last_actual_q,
    )

    annual_gdp = {
        "ensemble_pure": compute_annual_gdp_and_carryover(quarterly_df, pure_path),
        "ensemble_final": compute_annual_gdp_and_carryover(quarterly_df, final_path),
        "bvar_glp": compute_annual_gdp_and_carryover(quarterly_df, res_bvar["forecasts"]),
        "ar1_benchmark": compute_annual_gdp_and_carryover(quarterly_df, res_ar1["forecasts"]),
        "adverse_ea20": compute_annual_gdp_and_carryover(quarterly_df, res_bvar["conditional_scenarios"]["adverse_ea20"]),
        "favorable_ea20": compute_annual_gdp_and_carryover(quarterly_df, res_bvar["conditional_scenarios"]["favorable_ea20"]),
    }

    # 5. Build forecast table DataFrame
    bvar_bands = res_bvar["fan_bands"]
    scen = res_bvar["conditional_scenarios"]
    table_rows = []
    for q in qs_horizon:
        table_rows.append(
            {
                "quarter": q,
                "Ensemble_Pure": pure_path[q],
                "Ensemble_Final": final_path[q],
                "Overlay_Delta_pp": ov_res["delta_by_quarter"][q],
                "AR1_Benchmark": res_ar1["forecasts"].get(q),
                "SAR14_Benchmark": res_sar["forecasts"].get(q),
                "Block_DFM": res_dfm["forecasts"].get(q),
                "U_MIDAS": res_umidas["forecasts"].get(q),
                "Bridge_Exp": res_bridge["bridge_expenditure"]["forecasts"].get(q),
                "Bridge_GVA": res_bridge["bridge_gva"]["forecasts"].get(q),
                "ElasticNet": res_enet["forecasts"].get(q),
                "Panel_CEE_ML": res_panel["forecasts"].get(q),
                "BVAR_GLP": res_bvar["forecasts"].get(q),
                "BVAR_P10": bvar_bands[q]["p10"],
                "BVAR_P50": bvar_bands[q]["p50"],
                "BVAR_P90": bvar_bands[q]["p90"],
                "Adverse_EA20": scen["adverse_ea20"].get(q),
                "Favorable_EA20": scen["favorable_ea20"].get(q),
            }
        )
    fc_df = pd.DataFrame(table_rows)

    # 6. Monitoring (Vintage, Revisions, Drift) & SQLite Audit Logging
    vintage_info = check_vintage_and_revisions(DB_PATH, CALENDAR_PATH)
    drift_info = evaluate_model_drift(PHASE5_PREDS_PATH, PHASE5_METRICS_PATH, PHASE5_SUMMARY_PATH)
    ov_audit = audit_overlay_value_added(DB_PATH, target_q)

    run_id: int | str = "DRY-RUN"
    if not skip_db_log:
        run_meta = {
            "run_timestamp": dt.datetime.now().isoformat(timespec="seconds"),
            "vintage_date": vintage_info.get("latest_vintage_date") or dt.date.today().isoformat(),
            "forecast_quarter": t0_q,
            "inferred_stage": ctx["inferred_stage"],
            "model_version": "6.0.0",
            "t0_pure": pure_path[t0_q],
            "t0_final": final_path[t0_q],
            "drift_status": drift_info["overall_drift_status"],
        }
        model_paths = {
            "AR1_Benchmark": res_ar1["forecasts"],
            "SAR14_Benchmark": res_sar["forecasts"],
            "Block_DFM": res_dfm["forecasts"],
            "U_MIDAS": res_umidas["forecasts"],
            "Bridge_Exp": res_bridge["bridge_expenditure"]["forecasts"],
            "Bridge_GVA": res_bridge["bridge_gva"]["forecasts"],
            "ElasticNet": res_enet["forecasts"],
            "Panel_CEE_ML": res_panel["forecasts"],
            "BVAR_GLP": res_bvar["forecasts"],
        }
        run_id = log_forecast_run(
            DB_PATH, run_meta, pure_path, final_path, model_paths, ov_res["applied_overlays"]
        )

    # 7. Assemble Report Payload & Persist Production Outputs
    hist_tail = {str(k): round(float(v), 4) for k, v in target_q.dropna().tail(12).items()}
    news_steps = res_dfm.get("news_decomposition", {}).get("steps", [])

    report: dict[str, Any] = {
        "phase": "Phase 6 - Operational Production Pipeline",
        "model_version": "6.0.0",
        "run_id": run_id,
        "generated_at": dt.datetime.now().isoformat(timespec="seconds"),
        "runtime_seconds": round(time.time() - t0, 2),
        "context": ctx,
        "ensemble_weights_causal": inv_weights,
        "t0_model_predictions": t0_all_models,
        "forecast_table": table_rows,
        "bvar_fan_bands": bvar_bands,
        "bvar_scenarios": scen,
        "historical_tail_qoq": hist_tail,
        "news_decomposition": news_steps,
        "news_summary": res_dfm.get("news_decomposition", {}),
        "mint_reconciliation": res_mint,
        "growth_at_risk": res_gar,
        "annual_gdp": annual_gdp,
        "overlay_summary": {
            "pure_t0": pure_path[t0_q],
            "final_t0": final_path[t0_q],
            "applied_overlays": ov_res["applied_overlays"],
            "all_overlays": ov_res["all_overlays"],
            "warnings": ov_res["warnings"],
        },
        "overlay_value_added_audit": ov_audit,
        "monitoring": {
            "vintage": vintage_info,
            "drift": drift_info,
        },
    }

    out_p = Path(output_dir)
    out_p.mkdir(parents=True, exist_ok=True)
    fc_df.to_csv(out_p / "latest_forecast_table.csv", index=False)
    with open(out_p / "latest_forecast_report.json", "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2, ensure_ascii=False)
    build_html_dashboard(report, out_p / "dashboard_pib_romania.html")
    build_markdown_bulletin(report, out_p / "buletin_lunar_prognoza_pib.md")

    return report


def _parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Romania GDP Nowcasting & Forecasting Production Pipeline (v6.0.0)")
    p.add_argument("--run-ingest", action="store_true", help="Re-run Phase 2 ingestion before forecasting.")
    p.add_argument("--run-preprocess", action="store_true", help="Re-run Phase 3 preprocessing/EDA before forecasting.")
    p.add_argument("--overlays", default=str(ROOT_DIR / "config" / "expert_overlays.yaml"), help="Path to expert overlays YAML.")
    p.add_argument("--output-dir", default=str(ROOT_DIR / "outputs" / "production"), help="Output directory for production artifacts.")
    p.add_argument("--skip-db-log", action="store_true", help="Dry run without inserting into SQLite forecast_runs.")
    return p.parse_args()


if __name__ == "__main__":
    args = _parse_args()
    rep = run_production_pipeline(
        run_ingest=args.run_ingest,
        run_preprocess=args.run_preprocess,
        overlays_path=args.overlays,
        output_dir=args.output_dir,
        skip_db_log=args.skip_db_log,
    )
    t0_q = rep["context"]["forecast_quarter"]
    print(f"Production pipeline completed in {rep['runtime_seconds']}s (run_id={rep['run_id']}).")
    print(f"Target quarter: {t0_q} | Stage: {rep['context']['inferred_stage']} | Drift: {rep['monitoring']['drift']['overall_drift_status']}")
    print(f"Ensemble Pure ({t0_q}): {rep['overlay_summary']['pure_t0']:+.4f}% | Ensemble Final ({t0_q}): {rep['overlay_summary']['final_t0']:+.4f}% | Active Overlays: {len(rep['overlay_summary']['applied_overlays'])}")
    print("Annual GDP (Ensemble Final):", rep["annual_gdp"]["ensemble_final"]["annual_growth_pct"])
