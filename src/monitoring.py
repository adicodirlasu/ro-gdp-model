"""Monitoring, automatic nowcast context detection, vintage revision alerts, and drift audit."""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import yaml


def next_quarter(q_str: str) -> str:
    """Return the quarter immediately following YYYY-Qn."""
    y, q = map(int, str(q_str).split("-Q"))
    q += 1
    if q > 4:
        q = 1
        y += 1
    return f"{y:04d}-Q{q}"


def quarter_to_months(q_str: str) -> list[str]:
    """Return the three YYYY-MM months inside YYYY-Qn."""
    y, q = map(int, str(q_str).split("-Q"))
    m0 = (q - 1) * 3 + 1
    return [f"{y:04d}-{m0 + k:02d}" for k in range(3)]


BLOCK_COVERAGE_GROUPS: dict[str, list[str]] = {
    "Soft_Confidence": ["RO_ESI_LVL_Z", "RO_CONF_IND_LVL_Z", "RO_CONF_SERV_LVL_Z", "RO_CONF_RETAIL_LVL_Z", "RO_CONF_CONSTR_LVL_Z", "RO_CONF_CONS_LVL_Z", "RO_BCR_PMI_LVL_Z"],
    "Hard_Activity": ["RO_IPI_TOTAL", "RO_RETAIL_VOL", "RO_CONSTR_PROD", "RO_SERV_B2B_PROD", "RO_UNEMP_SA", "RO_ELEC_LOAD_ADJ", "RO_CAR_REG_NEW"],
    "Monetary_Financial": ["RO_ROBOR_3M", "RO_M1_REAL", "RO_CREDIT_TOTAL_REAL", "RO_BET_REAL", "RO_FCI_COMPOSITE", "RO_REER_BIS"],
    "Fiscal_Prices": ["RO_CPI_MOM", "RO_PPI_YOY", "RO_MF_TVA_REAL", "RO_MF_VENITURI_REAL", "RO_MF_CAPEX_REAL"],
    "External": ["DE_IFO_CLIMATE_LVL_Z", "EA_ESI_LVL_Z", "DE_IPI", "EA20_IPI", "RO_EXP_GOODS_REAL", "RO_IMP_GOODS_REAL"],
}


def detect_nowcast_context(monthly_stat: pd.DataFrame, quarterly_df: pd.DataFrame) -> dict[str, Any]:
    """Infer target nowcast quarter, current calendar stage (M1..PRE_FLASH), and block coverage."""
    actual_gdp = quarterly_df["RO_GDP_QOQ_SCA"].dropna()
    last_actual_gdp_q = str(actual_gdp.index.max())
    forecast_quarter = next_quarter(last_actual_gdp_q)
    q_months = quarter_to_months(forecast_quarter)

    latest_monthly = str(monthly_stat.dropna(how="all").index.max())
    obs_months = [m for m in q_months if m in monthly_stat.index and monthly_stat.loc[m].notna().sum() >= 3]
    n_obs = len(obs_months)

    hard_cols = [c for c in BLOCK_COVERAGE_GROUPS["Hard_Activity"] if c in monthly_stat.columns]
    hard_m3 = int(monthly_stat.loc[q_months[2], hard_cols].notna().sum()) if q_months[2] in monthly_stat.index and hard_cols else 0

    if n_obs == 0 or n_obs == 1:
        inferred_stage = "M1" if n_obs <= 1 else "M2"
    elif n_obs == 2:
        inferred_stage = "M2"
    elif hard_m3 >= 3:
        inferred_stage = "PRE_FLASH"
    else:
        inferred_stage = "M3"

    # Compute block availability across forecast_quarter months
    block_cov: dict[str, Any] = {}
    for blk, cols in BLOCK_COVERAGE_GROUPS.items():
        present_cols = [c for c in cols if c in monthly_stat.columns]
        avail_cells = 0
        total_cells = len(present_cols) * 3
        for m in q_months:
            if m in monthly_stat.index and present_cols:
                avail_cells += int(monthly_stat.loc[m, present_cols].notna().sum())
        pct = round(100.0 * avail_cells / max(total_cells, 1), 1)
        block_cov[blk] = {"observed_cells": avail_cells, "total_cells": total_cells, "coverage_pct": pct}

    return {
        "last_actual_gdp_q": last_actual_gdp_q,
        "last_actual_gdp_val": round(float(actual_gdp.loc[last_actual_gdp_q]), 4),
        "forecast_quarter": forecast_quarter,
        "forecast_months": q_months,
        "observed_months_in_t0": obs_months,
        "latest_monthly_period": latest_monthly,
        "inferred_stage": inferred_stage,
        "block_coverage_t0": block_cov,
    }


def check_vintage_and_revisions(
    db_path: str | Path,
    calendar_path: str | Path,
) -> dict[str, Any]:
    """Inspect SQLite bitemporal store for latest vintage, QA status, revisions, and release calendar."""
    db_file = Path(db_path)
    out: dict[str, Any] = {
        "db_exists": db_file.exists(),
        "latest_vintage_date": None,
        "total_observations": 0,
        "total_series": 0,
        "latest_ingestion_run": None,
        "revision_alerts": [],
        "revision_alert_count": 0,
        "release_calendar": {"p0_count": 0, "available_count": 0, "sample_releases": []},
    }

    if db_file.exists():
        conn = sqlite3.connect(str(db_file))
        try:
            row = conn.execute(
                "SELECT MAX(vintage_date), COUNT(*), COUNT(DISTINCT series_id) FROM observations_vintage"
            ).fetchone()
            out["latest_vintage_date"] = row[0]
            out["total_observations"] = int(row[1] or 0)
            out["total_series"] = int(row[2] or 0)

            ir = conn.execute(
                """
                SELECT run_id, run_timestamp, vintage_date, files_processed, rows_inserted, revisions_detected, qa_status
                FROM ingestion_runs
                ORDER BY run_id DESC LIMIT 1
                """
            ).fetchone()
            if ir:
                out["latest_ingestion_run"] = {
                    "run_id": int(ir[0]),
                    "run_timestamp": ir[1],
                    "vintage_date": ir[2],
                    "files_processed": int(ir[3]),
                    "rows_inserted": int(ir[4]),
                    "revisions_detected": int(ir[5]),
                    "qa_status": ir[6],
                }

            revs = pd.read_sql_query(
                """
                SELECT series_id, geo, reference_period, old_vintage, new_vintage, old_value, new_value, abs_diff, severity
                FROM revisions_log
                ORDER BY id DESC LIMIT 20
                """,
                conn,
            )
            if not revs.empty:
                alerts = revs[
                    (revs["severity"].isin(["HIGH", "CRITICAL", "ALERT"]))
                    | ((revs["series_id"].str.contains("GDP", na=False)) & (revs["abs_diff"].abs() >= 0.25))
                ]
                out["revision_alerts"] = alerts.head(10).to_dict(orient="records")
                out["revision_alert_count"] = int(len(alerts))
        finally:
            conn.close()

    cal_file = Path(calendar_path)
    if cal_file.exists():
        with open(cal_file, "r", encoding="utf-8") as f:
            cal = yaml.safe_load(f) or {}
        m_rels = cal.get("monthly_releases", []) or []
        q_rels = cal.get("quarterly_releases", []) or []
        all_rels = m_rels + q_rels
        p0 = [r for r in all_rels if r.get("priority") == "P0"]
        avail = [r for r in all_rels if r.get("priority") == "Available"]
        out["release_calendar"] = {
            "total_releases": len(all_rels),
            "p0_count": len(p0),
            "available_count": len(avail),
            "sample_releases": [
                {
                    "code": r.get("code"),
                    "name": r.get("name"),
                    "source": r.get("source"),
                    "lag_days": r.get("typical_lag_days"),
                    "priority": r.get("priority"),
                }
                for r in m_rels[:8]
            ],
        }
    return out


def evaluate_model_drift(
    phase5_preds_path: str | Path,
    phase5_metrics_path: str | Path,
    phase5_summary_path: str | Path,
) -> dict[str, Any]:
    """Compare trailing 8-quarter Ex-COVID RMSE vs full Ex-COVID RMSE per model (Phase 5 drift audit)."""
    preds = pd.read_csv(phase5_preds_path)
    metrics = pd.read_csv(phase5_metrics_path)
    with open(phase5_summary_path, "r", encoding="utf-8") as f:
        summ = json.load(f)

    models = [
        "Ensemble_Trimmed",
        "Ensemble_Causal_InvMSE",
        "Block_DFM",
        "ElasticNet",
        "Bridge_Exp",
        "U_MIDAS",
        "BVAR_GLP",
        "AR1_Benchmark",
    ]

    drift_rows: list[dict[str, Any]] = []
    any_alert = False
    any_watch = False

    for st in ["PRE_FLASH", "M3"]:
        sub = preds[(preds["stage"] == st) & (~preds["is_covid"])].sort_values("quarter")
        tail8 = sub.tail(8)
        m_sub = metrics[(metrics["stage"] == st) & (metrics["subperiod"] == "Ex_COVID")].set_index("model")

        for m in models:
            full_rmse = float(m_sub.loc[m, "rmse"]) if m in m_sub.index else float(np.sqrt(np.mean(sub[f"err_{m}"] ** 2)))
            tail_rmse = float(np.sqrt(np.mean(tail8[f"err_{m}"] ** 2)))
            ratio = tail_rmse / max(full_rmse, 1e-6)
            if ratio > 1.25:
                status = "DRIFT_ALERT"
                any_alert = True
            elif ratio > 1.10:
                status = "WATCH"
                any_watch = True
            else:
                status = "OK"

            drift_rows.append(
                {
                    "stage": st,
                    "model": m,
                    "full_ex_covid_rmse": round(full_rmse, 4),
                    "trailing_8q_rmse": round(tail_rmse, 4),
                    "drift_ratio": round(ratio, 4),
                    "in_mcs_90": bool(m_sub.loc[m, "in_mcs_90"]) if m in m_sub.index else True,
                    "mcs_p_value": round(float(m_sub.loc[m, "mcs_p_value"]), 4) if m in m_sub.index else 1.0,
                    "status": status,
                }
            )

    overall_status = "DRIFT_ALERT" if any_alert else ("WATCH" if any_watch else "HEALTHY")
    gar_res = summ.get("gar_oos_evaluation", {}).get("results", {})
    prob_pf = summ.get("probabilistic_evaluation", {}).get("PRE_FLASH", {}).get("Ex_COVID", {})

    return {
        "overall_drift_status": overall_status,
        "trailing_window_quarters": 8,
        "drift_table": drift_rows,
        "phase5_ex_covid_rmse_by_stage": summ.get("ex_covid_rmse_by_stage", {}),
        "gar_validation": gar_res.get("Full_2015_2026", {}),
        "gar_ex_covid_crps": gar_res.get("Ex_COVID", {}).get("mean_gar_crps"),
        "bvar_pit_warning": "BVAR PIT indica intervale conservatoare la M1-M3 (std ~0.18-0.19) si bias EA20 la PRE_FLASH; in productie BVAR ruleaza neconditionat, iar riscul de coada este raportat prin benzile calibrate GaR.",
        "prob_preflash_ex_covid": prob_pf,
    }
