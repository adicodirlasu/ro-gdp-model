"""Phase 4 Orchestrator: Runs the full multi-model Romania GDP forecasting suite.

Models executed:
1. Benchmarks: AR(1), SAR(1,4)
2. Iteration 1 (MVP): U-MIDAS (Ridge), Bottom-Up Bridge (GVA & Expenditure)
3. Iteration 2 (Nowcast Core): Block-DFM (EM + Kalman Filter/RTS Smoother) + News Decomposition
4. Iteration 3 (Medium-Term & ML): BVAR (GLP + Lenza-Primiceri 2022 + Conditional EA20 Scenarios),
   ElasticNetCV (TimeSeriesSplit), Panel CEE ML (HistGradientBoosting + Ridge)
5. Iteration 4 (Combination & Risk): Preliminary Expanding-Window OOS, Inverse-MSE / Trimmed Mean
   Ensemble, MinT Hierarchical Reconciliation, Growth-at-Risk (Quantile Regression),
   and Annual GDP + Carry-Over Effect.
"""

from __future__ import annotations

import json
from pathlib import Path
import sys

import numpy as np
import pandas as pd

SRC_DIR = Path(__file__).resolve().parent
ROOT_DIR = SRC_DIR.parent
sys.path.insert(0, str(SRC_DIR))

from models.benchmarks_and_bridge import (
    fit_predict_ar1,
    fit_predict_bridge_bottom_up,
    fit_predict_sar_benchmark,
    fit_predict_umidas,
)
from models.bvar_and_ml import (
    fit_predict_bvar_glp,
    fit_predict_elastic_net,
    fit_predict_panel_cee,
)
from models.dfm_nowcast import fit_predict_dfm
from models.ensemble_and_risk import (
    compute_annual_gdp_and_carryover,
    fit_predict_gar,
    preliminary_expanding_oos,
    reconcile_mint_expenditure,
)

PROC_DIR = ROOT_DIR / "data" / "processed"
OUT_DIR = ROOT_DIR / "outputs"


def main() -> None:
    monthly_stat = pd.read_csv(PROC_DIR / "features_monthly_stationary.csv", index_col=0)
    monthly_lvl_sa = pd.read_csv(PROC_DIR / "features_monthly_levels_sa.csv", index_col=0)
    quarterly_df = pd.read_csv(PROC_DIR / "features_quarterly_modeling.csv", index_col=0)
    panel_cee = pd.read_csv(PROC_DIR / "panel_cee_quarterly_modeling.csv")

    covid_cols = ["COVID_DUMMY_2020Q2", "COVID_DUMMY_2020Q3", "COVID_DUMMY_2020Q4"]
    covid_dummies = quarterly_df[covid_cols].copy()
    target_q = quarterly_df["RO_GDP_QOQ_SCA"].copy()

    # 1. Benchmarks
    res_ar1 = fit_predict_ar1(target_q, covid_dummies, start_forecast_q="2026-Q4", horizon=9)
    res_sar = fit_predict_sar_benchmark(target_q, covid_dummies, start_forecast_q="2026-Q4", horizon=9)

    # 2. MVP: U-MIDAS & Bridge Bottom-Up
    res_umidas = fit_predict_umidas(monthly_stat, target_q, covid_dummies, forecast_quarter="2026-Q4")
    res_bridge = fit_predict_bridge_bottom_up(monthly_stat, quarterly_df, covid_dummies, forecast_quarter="2026-Q4")

    # 3. Block-DFM + News Decomposition
    res_dfm = fit_predict_dfm(monthly_stat, target_q, covid_dummies, forecast_quarter="2026-Q4", train_end_q="2026-Q3")

    # 4. BVAR (GLP + Lenza-Primiceri + Conditional Scenarios), ElasticNet, Panel CEE
    res_bvar = fit_predict_bvar_glp(monthly_lvl_sa, monthly_stat, quarterly_df, start_forecast_q="2026-Q4", horizon=9, end_q="2026-Q3")
    res_enet = fit_predict_elastic_net(monthly_stat, quarterly_df, covid_dummies, forecast_quarter="2026-Q4")
    res_panel = fit_predict_panel_cee(panel_cee, monthly_stat, forecast_quarter="2026-Q4")

    # 5. Preliminary Expanding OOS & Ensemble Weights
    res_oos = preliminary_expanding_oos(monthly_stat, monthly_lvl_sa, quarterly_df, covid_dummies, start_eval_q="2016-Q1", end_eval_q="2026-Q3")
    inv_weights = res_oos["inv_mse_weights"]

    # Map model 2026-Q4 predictions
    q4_preds = {
        "AR1": res_ar1["forecasts"]["2026-Q4"],
        "SAR14": res_sar["forecasts"]["2026-Q4"],
        "U_MIDAS": res_umidas["forecasts"]["2026-Q4"],
        "Bridge_GVA": res_bridge["bridge_gva"]["forecasts"]["2026-Q4"],
        "Bridge_Exp": res_bridge["bridge_expenditure"]["forecasts"]["2026-Q4"],
        "Block_DFM": res_dfm["forecasts"]["2026-Q4"],
        "BVAR_GLP": res_bvar["forecasts"]["2026-Q4"],
        "ElasticNet": res_enet["forecasts"]["2026-Q4"],
        "Panel_CEE_ML": res_panel["forecasts"]["2026-Q4"],
    }

    # Ensemble for 2026-Q4: Inverse-MSE weighted + Trimmed Mean over non-benchmark nowcast models
    weighted_models = [m for m in inv_weights if m in q4_preds]
    w_sum = sum(inv_weights[m] for m in weighted_models)
    ens_inv_mse_q4 = sum((inv_weights[m] / w_sum) * q4_preds[m] for m in weighted_models)

    pool_vals = sorted([q4_preds[m] for m in ["U_MIDAS", "Bridge_GVA", "Bridge_Exp", "Block_DFM", "BVAR_GLP", "ElasticNet", "Panel_CEE_ML"]])
    trimmed_mean_q4 = float(np.mean(pool_vals[1:-1]))
    ens_q4 = round(0.5 * ens_inv_mse_q4 + 0.5 * trimmed_mean_q4, 4)

    # Multi-quarter Ensemble path (2026-Q4 .. 2028-Q4):
    # - 2026-Q4: full multi-model Ensemble
    # - 2027-Q1: 50% Block-DFM + 50% BVAR_GLP
    # - 2027-Q2 .. 2028-Q4: BVAR_GLP baseline (blended with 20% AR1 anchor for long-horizon stability)
    ens_path = {}
    for q in sorted(res_bvar["forecasts"].keys()):
        if q == "2026-Q4":
            ens_path[q] = ens_q4
        elif q == "2027-Q1":
            ens_path[q] = round(0.5 * res_dfm["forecasts"]["2027-Q1"] + 0.5 * res_bvar["forecasts"]["2027-Q1"], 4)
        else:
            ens_path[q] = round(0.85 * res_bvar["forecasts"][q] + 0.15 * res_ar1["forecasts"][q], 4)

    # 6. MinT Reconciliation on 2026-Q4 Expenditure Components
    res_mint = reconcile_mint_expenditure(
        ens_q4,
        res_bridge["bridge_expenditure"]["components_q4_growth"],
        quarterly_df,
    )

    # 7. Growth-at-Risk (Quantile Regression)
    res_gar = fit_predict_gar(quarterly_df, monthly_stat, res_dfm["factor_all_q"], forecast_quarter="2026-Q4", train_end_q="2026-Q3")

    # 8. Annual GDP Growth & Carry-Over Effect
    annual_ens = compute_annual_gdp_and_carryover(quarterly_df, ens_path)
    annual_bvar = compute_annual_gdp_and_carryover(quarterly_df, res_bvar["forecasts"])
    annual_ar1 = compute_annual_gdp_and_carryover(quarterly_df, res_ar1["forecasts"])
    annual_adv = compute_annual_gdp_and_carryover(quarterly_df, res_bvar["conditional_scenarios"]["adverse_ea20"])
    annual_fav = compute_annual_gdp_and_carryover(quarterly_df, res_bvar["conditional_scenarios"]["favorable_ea20"])

    # Build summary forecast table CSV
    qs_all = sorted(res_bvar["forecasts"].keys())
    table_rows = []
    for q in qs_all:
        table_rows.append({
            "quarter": q,
            "Ensemble_Baseline": ens_path.get(q),
            "AR1_Benchmark": res_ar1["forecasts"].get(q),
            "Block_DFM": res_dfm["forecasts"].get(q),
            "BVAR_GLP": res_bvar["forecasts"].get(q),
            "BVAR_P10": res_bvar["fan_bands"][q]["p10"],
            "BVAR_P90": res_bvar["fan_bands"][q]["p90"],
            "BVAR_Adverse_EA20": res_bvar["conditional_scenarios"]["adverse_ea20"].get(q),
            "BVAR_Favorable_EA20": res_bvar["conditional_scenarios"]["favorable_ea20"].get(q),
            "U_MIDAS": res_umidas["forecasts"].get(q),
            "Bridge_GVA": res_bridge["bridge_gva"]["forecasts"].get(q),
            "Bridge_Exp": res_bridge["bridge_expenditure"]["forecasts"].get(q),
            "ElasticNet": res_enet["forecasts"].get(q),
            "Panel_CEE_ML": res_panel["forecasts"].get(q),
        })
    df_fc_table = pd.DataFrame(table_rows)

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    df_fc_table.to_csv(OUT_DIR / "phase4_forecast_table.csv", index=False)
    pd.DataFrame(res_dfm["news_decomposition_2026Q4"]["steps"]).to_csv(
        OUT_DIR / "phase4_news_decomposition_2026Q4.csv", index=False
    )

    # Strip factor_all_q from JSON to keep file concise
    res_dfm_clean = {k: v for k, v in res_dfm.items() if k != "factor_all_q"}

    full_output = {
        "forecast_origin": "2026-12-06",
        "nowcast_quarter": "2026-Q4",
        "nowcast_2026_Q4_by_model": q4_preds,
        "ensemble_nowcast_2026_Q4": {
            "inverse_mse_weighted": round(ens_inv_mse_q4, 4),
            "trimmed_mean": round(trimmed_mean_q4, 4),
            "final_ensemble": ens_q4,
        },
        "ensemble_quarterly_path": ens_path,
        "annual_gdp_and_carryover": {
            "Ensemble": annual_ens,
            "BVAR_GLP": annual_bvar,
            "AR1": annual_ar1,
            "BVAR_Adverse_EA20": annual_adv,
            "BVAR_Favorable_EA20": annual_fav,
        },
        "models_detail": {
            "AR1": res_ar1,
            "SAR14": res_sar,
            "U_MIDAS": res_umidas,
            "Bridge": res_bridge,
            "Block_DFM": res_dfm_clean,
            "BVAR_GLP": res_bvar,
            "ElasticNet": res_enet,
            "Panel_CEE_ML": res_panel,
        },
        "mint_reconciliation_2026Q4": res_mint,
        "growth_at_risk_2026Q4": res_gar,
        "preliminary_oos_evaluation": res_oos,
    }
    (OUT_DIR / "phase4_forecasts_and_diagnostics.json").write_text(
        json.dumps(full_output, indent=2, ensure_ascii=False), encoding="utf-8"
    )

    print("PHASE4_COMPLETE")
    print("2026-Q4 Nowcast by model:", json.dumps(q4_preds))
    print("Final Ensemble 2026-Q4:", ens_q4, "| InvMSE:", round(ens_inv_mse_q4, 4), "| Trimmed:", round(trimmed_mean_q4, 4))
    print("Annual GDP (Ensemble):", json.dumps(annual_ens))
    print("Growth-at-Risk 2026-Q4:", json.dumps(res_gar))
    print("Preliminary OOS (ex-COVID):", json.dumps(res_oos["models"]))


if __name__ == "__main__":
    main()
