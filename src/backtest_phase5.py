"""Phase 5: Pseudo-real-time expanding-window backtest (2013-Q1 .. 2026-Q3, 55 quarters)
across 4 information stages (M1, M2, M3, PRE_FLASH) + formal statistical validation
(Diebold-Mariano HLN, Clark-West, Model Confidence Set 90%, CRPS, PIT, and GaR OOS).
"""

from __future__ import annotations

import json
import sys
import time
import warnings
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from scipy import stats
from sklearn.linear_model import RidgeCV
from sklearn.preprocessing import StandardScaler

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT / "src") not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT / "src"))

from evaluation import (  # noqa: E402
    BACKTEST_STAGES,
    apply_ragged_edge_mask,
    build_quarterly_vintage_slice,
    clark_west_test,
    compute_point_metrics,
    crps_from_draws,
    crps_from_quantiles,
    diebold_mariano_test,
    kupiec_pof_test,
    model_confidence_set,
    pit_diagnostics,
    pit_from_draws,
    quarter_release_cutoff,
)
from models.benchmarks_and_bridge import (  # noqa: E402
    fit_predict_ar1,
    fit_predict_bridge_bottom_up,
    fit_predict_umidas,
)
from models.bvar_and_ml import fit_predict_bvar_glp, fit_predict_elastic_net  # noqa: E402
from models.dfm_nowcast import DEFAULT_DFM_PANEL, DynamicFactorEM  # noqa: E402
from models.ensemble_and_risk import fit_predict_gar  # noqa: E402

PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"
OUTPUT_DIR = PROJECT_ROOT / "outputs"

COVID_QUARTERS = {"2020-Q2", "2020-Q3", "2020-Q4"}
CORE_ENSEMBLE_MODELS = ["Block_DFM", "U_MIDAS", "Bridge_Exp", "ElasticNet", "BVAR_GLP"]
ALL_POINT_MODELS = [
    "AR1_Benchmark",
    "Block_DFM",
    "U_MIDAS",
    "Bridge_Exp",
    "ElasticNet",
    "BVAR_GLP",
    "Ensemble_Causal_InvMSE",
    "Ensemble_Trimmed",
]


def _quarter_to_months(q_str: str) -> list[str]:
    y, q = map(int, q_str.split("-Q"))
    m0 = (q - 1) * 3 + 1
    return [f"{y:04d}-{m0 + k:02d}" for k in range(3)]


def _shift_quarter(q_str: str, offset: int) -> str:
    y, q = map(int, q_str.split("-Q"))
    total = y * 4 + (q - 1) + offset
    ny, nq0 = divmod(total, 4)
    return f"{ny:04d}-Q{nq0 + 1}"


def _quarter_list(start_q: str, end_q: str) -> list[str]:
    out = []
    cur = start_q
    while cur <= end_q:
        out.append(cur)
        cur = _shift_quarter(cur, 1)
    return out


def _quarter_from_month(m_str: str) -> str:
    y, m = map(int, m_str.split("-"))
    return f"{y:04d}-Q{(m - 1) // 3 + 1}"


def _subperiod_masks(df: pd.DataFrame) -> dict[str, pd.Series]:
    q = df["quarter"].astype(str)
    return {
        "Ex_COVID": ~q.isin(COVID_QUARTERS),
        "Pre_COVID": q <= "2019-Q4",
        "Post_COVID": q >= "2021-Q1",
        "Full_Sample": pd.Series(True, index=df.index),
    }


def _fit_predict_block_dfm_causal(
    monthly_stat_full: pd.DataFrame,
    m_stat_cut: pd.DataFrame,
    q_cut: pd.DataFrame,
    cov_cut: pd.DataFrame,
    target_q: str,
    stage: str,
    cut_info: dict[str, str | int],
    em_cache: dict[tuple[int, tuple[str, ...]], DynamicFactorEM],
) -> tuple[float, dict[str, dict[str, float]]]:
    """Strictly causal Block-DFM nowcast using annually cached EM parameters."""
    valid_cols = tuple(
        c for c in DEFAULT_DFM_PANEL
        if c in m_stat_cut.columns and int(m_stat_cut[c].notna().sum()) >= 12
    )
    year = int(target_q[:4])
    cache_key = (year, valid_cols)

    if cache_key not in em_cache:
        # Strictly causal training window up to December of year - 1
        train_m = monthly_stat_full.loc[: f"{year - 1}-12", list(valid_cols)].copy()
        em_model = DynamicFactorEM(n_factors=3, max_iter=35, tol=1e-4)
        em_model.fit(train_m)
        em_cache[cache_key] = em_model

    dfm_model = em_cache[cache_key]
    q_months = _quarter_to_months(target_q)
    ext_idx = sorted(set(m_stat_cut.index).union(q_months))
    m_ext = m_stat_cut[list(valid_cols)].reindex(ext_idx)
    f_smooth = dfm_model.smooth_factors(m_ext)

    f_smooth["_q"] = [_quarter_from_month(str(i)) for i in f_smooth.index]
    f_q = f_smooth.groupby("_q")[["DFM_F1", "DFM_F2", "DFM_F3"]].mean().sort_index()
    f_q_dict = {
        str(idx): {"DFM_F1": float(r["DFM_F1"]), "DFM_F2": float(r["DFM_F2"]), "DFM_F3": float(r["DFM_F3"])}
        for idx, r in f_q.iterrows()
    }

    df_reg = pd.DataFrame({"y": q_cut["RO_GDP_QOQ_SCA"]}).join(f_q, how="outer").join(cov_cut, how="left")
    for cc in cov_cut.columns:
        df_reg[cc] = df_reg[cc].fillna(0.0)
    df_reg = df_reg.sort_index()

    if stage == "M1":
        df_reg["y_lag"] = df_reg["y"].shift(2)
        f_names = ["y_lag", "DFM_F1", "DFM_F2", "DFM_F3"] + list(cov_cut.columns)
    elif stage == "PRE_FLASH":
        df_reg["y_lag"] = df_reg["y"].shift(1)
        df_reg["EA20_GDP"] = q_cut["EA20_GDP_QOQ_SCA"]
        f_names = ["y_lag", "DFM_F1", "DFM_F2", "DFM_F3", "EA20_GDP"] + list(cov_cut.columns)
    else:
        df_reg["y_lag"] = df_reg["y"].shift(1)
        f_names = ["y_lag", "DFM_F1", "DFM_F2", "DFM_F3"] + list(cov_cut.columns)

    gdp_last = str(cut_info["gdp_last_avail"])
    tr_df = df_reg.loc[df_reg.index <= gdp_last].dropna(subset=["y"] + f_names)
    sc = StandardScaler()
    X_tr = sc.fit_transform(tr_df[f_names].values)
    rg = RidgeCV(alphas=np.logspace(-1, 2.5, 18)).fit(X_tr, tr_df["y"].values)

    row = df_reg.loc[[target_q], f_names].copy()
    if row.isna().any().any():
        row = row.fillna(tr_df[f_names].mean())
    pred = float(rg.predict(sc.transform(row.values))[0])
    return round(pred, 4), f_q_dict


def run_phase5_backtest(
    start_q: str = "2013-Q1",
    end_q: str = "2026-Q3",
    gar_start_q: str = "2015-Q1",
) -> dict[str, Any]:
    t0 = time.time()
    warnings.filterwarnings("ignore", category=RuntimeWarning)

    monthly_stat = pd.read_csv(PROCESSED_DIR / "features_monthly_stationary.csv", index_col=0)
    monthly_levels_sa = pd.read_csv(PROCESSED_DIR / "features_monthly_levels_sa.csv", index_col=0)
    quarterly_df = pd.read_csv(PROCESSED_DIR / "features_quarterly_modeling.csv", index_col=0)

    eval_quarters = _quarter_list(start_q, end_q)
    em_cache: dict[tuple[int, tuple[str, ...]], DynamicFactorEM] = {}
    bvar_lam_cache: dict[tuple[int, str], float] = {}

    records: list[dict[str, Any]] = []
    gar_records: list[dict[str, Any]] = []

    # Causal history of past predictions per (stage, quarter, model) for rolling InvMSE weights & AR1 prob baseline
    pred_history: dict[str, dict[str, dict[str, float]]] = {s: {} for s in BACKTEST_STAGES}

    for q_idx, q in enumerate(eval_quarters):
        y_actual = float(quarterly_df.loc[q, "RO_GDP_QOQ_SCA"])
        q_prev = _shift_quarter(q, -1)
        y_prev_actual = float(quarterly_df.loc[q_prev, "RO_GDP_QOQ_SCA"])

        for stage in BACKTEST_STAGES:
            cut = quarter_release_cutoff(q, stage)
            gdp_last = str(cut["gdp_last_avail"])
            h_from_gdp = int(cut["horizon_from_gdp"])

            m_stat_cut = apply_ragged_edge_mask(monthly_stat, q, stage)
            m_lvl_cut = apply_ragged_edge_mask(monthly_levels_sa, q, stage)
            q_cut = build_quarterly_vintage_slice(quarterly_df, q, stage)
            cov_cut = q_cut[["COVID_DUMMY_2020Q2", "COVID_DUMMY_2020Q3", "COVID_DUMMY_2020Q4"]]

            preds: dict[str, float] = {}

            # 1. AR(1) Benchmark
            ar_start = q_prev if stage == "M1" else q
            res_ar = fit_predict_ar1(
                q_cut["RO_GDP_QOQ_SCA"], cov_cut, start_forecast_q=ar_start, horizon=h_from_gdp
            )
            preds["AR1_Benchmark"] = float(res_ar["forecasts"][q])

            # 2. Block-DFM
            p_dfm, f_q_dict = _fit_predict_block_dfm_causal(
                monthly_stat, m_stat_cut, q_cut, cov_cut, q, stage, cut, em_cache
            )
            preds["Block_DFM"] = p_dfm

            # 3. U-MIDAS
            res_um = fit_predict_umidas(m_stat_cut, q_cut["RO_GDP_QOQ_SCA"], cov_cut, forecast_quarter=q)
            preds["U_MIDAS"] = float(res_um["forecasts"][q])

            # 4. Bridge Expenditure
            res_br = fit_predict_bridge_bottom_up(m_stat_cut, q_cut, cov_cut, forecast_quarter=q)
            preds["Bridge_Exp"] = float(res_br["bridge_expenditure"]["forecasts"][q])

            # 5. ElasticNet
            res_en = fit_predict_elastic_net(m_stat_cut, q_cut, cov_cut, forecast_quarter=q)
            preds["ElasticNet"] = float(res_en["forecasts"][q])

            # 6. BVAR GLP (+ MC draws for CRPS & PIT)
            year = int(q[:4])
            lam_key = (year, stage)
            fixed_lam = bvar_lam_cache.get(lam_key)
            bvar_start = q_prev if stage == "M1" else q
            cond_ea = (
                {q: float(q_cut.loc[q, "EA20_GDP_QOQ_SCA"])}
                if stage == "PRE_FLASH" and pd.notna(q_cut.loc[q, "EA20_GDP_QOQ_SCA"])
                else None
            )
            res_bv = fit_predict_bvar_glp(
                m_lvl_cut,
                m_stat_cut,
                q_cut,
                start_forecast_q=bvar_start,
                horizon=h_from_gdp,
                end_q=gdp_last,
                lags=2,
                n_draws=250,
                seed=42 + q_idx,
                fixed_lambda=fixed_lam,
                cond_ea20_path=cond_ea,
                return_draws=True,
                run_scenarios=False,
            )
            if fixed_lam is None:
                bvar_lam_cache[lam_key] = float(res_bv["optimal_lambda_glp"])
            preds["BVAR_GLP"] = float(res_bv["forecasts"][q])

            bvar_draws_q = np.asarray(res_bv["gdp_draws"][q], dtype=float)
            bvar_crps = crps_from_draws(y_actual, bvar_draws_q)
            bvar_pit = pit_from_draws(y_actual, bvar_draws_q)
            bvar_p10 = float(res_bv["fan_bands"][q]["p10"])
            bvar_p90 = float(res_bv["fan_bands"][q]["p90"])

            # Causal AR(1) Gaussian probabilistic baseline (trailing ex-COVID errors up to gdp_last)
            past_qs_avail = [
                pq for pq in sorted(pred_history[stage].keys())
                if pq <= gdp_last and pq not in COVID_QUARTERS
            ]
            if len(past_qs_avail) >= 6:
                ar_past_errs = [
                    pred_history[stage][pq]["AR1_Benchmark"] - float(quarterly_df.loc[pq, "RO_GDP_QOQ_SCA"])
                    for pq in past_qs_avail[-20:]
                ]
                ar_sigma = max(float(np.std(ar_past_errs, ddof=1)), 0.15)
            else:
                ar_sigma = max(float(res_ar["in_sample_rmse"]), 0.30)
            if stage == "M1":
                ar_sigma *= 1.15
            # Exact CRPS for Normal(mu, sigma^2): sigma * (z*(2*Phi(z)-1) + 2*phi(z) - 1/sqrt(pi))
            z_ar = (y_actual - preds["AR1_Benchmark"]) / ar_sigma
            ar1_crps = float(ar_sigma * (z_ar * (2.0 * stats.norm.cdf(z_ar) - 1.0) + 2.0 * stats.norm.pdf(z_ar) - 1.0 / np.sqrt(np.pi)))
            ar1_pit = float(stats.norm.cdf(z_ar))

            # 7. Causal Rolling Inverse-MSE Ensemble (strictly using prior published quarters <= gdp_last)
            tail_qs = past_qs_avail[-16:]
            if len(tail_qs) >= 4:
                inv_mse_raw = {}
                for m in CORE_ENSEMBLE_MODELS:
                    sq_errs = [
                        (pred_history[stage][pq][m] - float(quarterly_df.loc[pq, "RO_GDP_QOQ_SCA"])) ** 2
                        for pq in tail_qs
                    ]
                    inv_mse_raw[m] = 1.0 / max(float(np.mean(sq_errs)), 1e-4)
                tot_inv = sum(inv_mse_raw.values())
                w_raw = {m: v / tot_inv for m, v in inv_mse_raw.items()}
                w_clip = {m: float(np.clip(w, 0.05, 0.50)) for m, w in w_raw.items()}
                tot_clip = sum(w_clip.values())
                weights = {m: v / tot_clip for m, v in w_clip.items()}
            else:
                weights = {m: 1.0 / len(CORE_ENSEMBLE_MODELS) for m in CORE_ENSEMBLE_MODELS}

            preds["Ensemble_Causal_InvMSE"] = round(
                sum(weights[m] * preds[m] for m in CORE_ENSEMBLE_MODELS), 4
            )

            # 8. Trimmed Ensemble (drop min & max of 5 core models)
            core_sorted = sorted(preds[m] for m in CORE_ENSEMBLE_MODELS)
            preds["Ensemble_Trimmed"] = round(float(np.mean(core_sorted[1:-1])), 4)

            pred_history[stage][q] = dict(preds)

            row: dict[str, Any] = {
                "quarter": q,
                "stage": stage,
                "is_covid": q in COVID_QUARTERS,
                "gdp_last_avail": gdp_last,
                "horizon_from_gdp": h_from_gdp,
                "y_actual": round(y_actual, 4),
                "y_prev_actual": round(y_prev_actual, 4),
                "bvar_lambda": float(res_bv["optimal_lambda_glp"]),
                "bvar_p10": round(bvar_p10, 4),
                "bvar_p90": round(bvar_p90, 4),
                "bvar_crps": round(bvar_crps, 4),
                "bvar_pit": round(bvar_pit, 4),
                "ar1_crps": round(ar1_crps, 4),
                "ar1_pit": round(ar1_pit, 4),
            }
            for m in ALL_POINT_MODELS:
                row[f"pred_{m}"] = round(preds[m], 4)
                row[f"err_{m}"] = round(preds[m] - y_actual, 4)
            for m in CORE_ENSEMBLE_MODELS:
                row[f"w_{m}"] = round(weights[m], 4)
            records.append(row)

            # Growth-at-Risk OOS evaluation at PRE_FLASH (2015-Q1 .. 2026-Q3)
            if stage == "PRE_FLASH" and q >= gar_start_q:
                gar_res = fit_predict_gar(q_cut, m_stat_cut, f_q_dict, forecast_quarter=q, train_end_q=gdp_last)
                qs_gar = gar_res["quantiles"]
                q_map = {
                    0.05: qs_gar["p05"],
                    0.10: qs_gar["p10"],
                    0.25: qs_gar["p25"],
                    0.50: qs_gar["p50"],
                    0.75: qs_gar["p75"],
                    0.90: qs_gar["p90"],
                }
                gar_records.append(
                    {
                        "quarter": q,
                        "is_covid": q in COVID_QUARTERS,
                        "y_actual": round(y_actual, 4),
                        "p05": qs_gar["p05"],
                        "p10": qs_gar["p10"],
                        "p25": qs_gar["p25"],
                        "p50": qs_gar["p50"],
                        "p75": qs_gar["p75"],
                        "p90": qs_gar["p90"],
                        "prob_contraction_lt_0": float(gar_res["prob_contraction_lt_0"]),
                        "gar_crps": round(crps_from_quantiles(y_actual, q_map), 4),
                        "exceed_p05": bool(y_actual < qs_gar["p05"]),
                        "exceed_p10": bool(y_actual < qs_gar["p10"]),
                        "in_iqr": bool(qs_gar["p25"] <= y_actual <= qs_gar["p75"]),
                        "in_80": bool(qs_gar["p10"] <= y_actual <= qs_gar["p90"]),
                    }
                )

    pred_df = pd.DataFrame(records)
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    pred_df.to_csv(OUTPUT_DIR / "phase5_backtest_predictions.csv", index=False)

    # Aggregate statistical metrics, DM-HLN, CW, MCS (alpha=0.10) across stage x subperiod
    metrics_rows: list[dict[str, Any]] = []
    mcs_summary: dict[str, Any] = {}
    prob_summary: dict[str, Any] = {}

    for stage in BACKTEST_STAGES:
        df_s = pred_df[pred_df["stage"] == stage].copy().reset_index(drop=True)
        masks = _subperiod_masks(df_s)
        mcs_summary[stage] = {}
        prob_summary[stage] = {}

        for sub_name, mask in masks.items():
            sub = df_s[mask].copy().reset_index(drop=True)
            h_eval = 2 if stage == "M1" else 1

            # Build loss matrix (squared errors) for MCS 90%
            sq_loss_df = pd.DataFrame(
                {m: (sub[f"err_{m}"].to_numpy(dtype=float)) ** 2 for m in ALL_POINT_MODELS}
            )
            mcs_df = model_confidence_set(sq_loss_df, alpha=0.10, B=1000, block_len=4, seed=42)
            mcs_map = mcs_df.set_index("model").to_dict(orient="index")
            mcs_summary[stage][sub_name] = {
                "n_quarters": int(len(sub)),
                "mcs_90_survivors": mcs_df[mcs_df["in_mcs"]]["model"].tolist(),
                "ranking": [
                    {
                        "model": r["model"],
                        "mse": round(float(r["mean_loss"]), 4),
                        "mcs_p_value": round(float(r["mcs_p_value"]), 4),
                        "in_mcs_90": bool(r["in_mcs"]),
                    }
                    for _, r in mcs_df.iterrows()
                ],
            }

            ar1_metrics = compute_point_metrics(
                sub["y_actual"], sub["pred_AR1_Benchmark"], sub["y_prev_actual"]
            )
            ar1_rmse = ar1_metrics["rmse"]

            for m in ALL_POINT_MODELS:
                pm = compute_point_metrics(sub["y_actual"], sub[f"pred_{m}"], sub["y_prev_actual"])
                rel_rmse = pm["rmse"] / ar1_rmse if ar1_rmse and ar1_rmse > 0 else np.nan

                if m == "AR1_Benchmark":
                    dm_se = {"dm_stat": 0.0, "p_value_two_sided": 1.0, "p_value_one_sided_better": 0.5}
                    dm_ae = {"dm_stat": 0.0, "p_value_two_sided": 1.0, "p_value_one_sided_better": 0.5}
                    cw = {"cw_stat": 0.0, "p_value_one_sided": 0.5}
                else:
                    dm_se = diebold_mariano_test(
                        sub["err_AR1_Benchmark"], sub[f"err_{m}"], h=h_eval, loss="se", harvey_leybourne_newbold=True
                    )
                    dm_ae = diebold_mariano_test(
                        sub["err_AR1_Benchmark"], sub[f"err_{m}"], h=h_eval, loss="ae", harvey_leybourne_newbold=True
                    )
                    cw = clark_west_test(
                        sub["y_actual"], sub["pred_AR1_Benchmark"], sub[f"pred_{m}"], h=h_eval
                    )

                mcs_info = mcs_map[m]
                metrics_rows.append(
                    {
                        "stage": stage,
                        "subperiod": sub_name,
                        "model": m,
                        "n": pm["n"],
                        "rmse": round(pm["rmse"], 4),
                        "mae": round(pm["mae"], 4),
                        "bias": round(pm["bias"], 4),
                        "rel_rmse_vs_ar1": round(rel_rmse, 4),
                        "dir_sign_acc": round(pm["dir_sign_acc"], 4),
                        "dir_accel_acc": round(pm["dir_accel_acc"], 4),
                        "dm_se_stat": round(dm_se["dm_stat"], 4),
                        "dm_se_p_two": round(dm_se["p_value_two_sided"], 4),
                        "dm_se_p_one": round(dm_se["p_value_one_sided_better"], 4),
                        "dm_ae_stat": round(dm_ae["dm_stat"], 4),
                        "dm_ae_p_two": round(dm_ae["p_value_two_sided"], 4),
                        "cw_stat": round(cw["cw_stat"], 4),
                        "cw_p_one": round(cw["p_value_one_sided"], 4),
                        "mcs_p_value": round(float(mcs_info["mcs_p_value"]), 4),
                        "in_mcs_90": bool(mcs_info["in_mcs"]),
                    }
                )

            if sub_name in ("Ex_COVID", "Full_Sample"):
                bv_crps_mean = float(sub["bvar_crps"].mean())
                ar_crps_mean = float(sub["ar1_crps"].mean())
                prob_summary[stage][sub_name] = {
                    "n": int(len(sub)),
                    "bvar_crps_mean": round(bv_crps_mean, 4),
                    "ar1_crps_mean": round(ar_crps_mean, 4),
                    "crps_skill_vs_ar1": round(1.0 - bv_crps_mean / ar_crps_mean, 4) if ar_crps_mean > 0 else np.nan,
                    "bvar_pit": {k: round(float(v), 4) if np.isfinite(v) else None for k, v in pit_diagnostics(sub["bvar_pit"]).items()},
                    "ar1_pit": {k: round(float(v), 4) if np.isfinite(v) else None for k, v in pit_diagnostics(sub["ar1_pit"]).items()},
                }

    metrics_df = pd.DataFrame(metrics_rows)
    metrics_df.to_csv(OUTPUT_DIR / "phase5_metrics_table.csv", index=False)

    # GaR Summary (2015-Q1 .. 2026-Q3)
    gar_df = pd.DataFrame(gar_records)
    gar_summary: dict[str, Any] = {}
    for label, gsub in [("Full_2015_2026", gar_df), ("Ex_COVID", gar_df[~gar_df["is_covid"]])]:
        kup5 = kupiec_pof_test(gsub["exceed_p05"], 0.05)
        kup10 = kupiec_pof_test(gsub["exceed_p10"], 0.10)
        contractions = gsub["y_actual"] < 0.0
        gar_summary[label] = {
            "n": int(len(gsub)),
            "mean_gar_crps": round(float(gsub["gar_crps"].mean()), 4),
            "cov_50_iqr": round(float(gsub["in_iqr"].mean()), 4),
            "cov_80_p10_p90": round(float(gsub["in_80"].mean()), 4),
            "var_05_kupiec": {k: round(float(v), 4) if isinstance(v, (float, np.floating)) and np.isfinite(v) else v for k, v in kup5.items()},
            "var_10_kupiec": {k: round(float(v), 4) if isinstance(v, (float, np.floating)) and np.isfinite(v) else v for k, v in kup10.items()},
            "contractions_count": int(contractions.sum()),
            "mean_prob_neg_on_contraction": round(float(gsub.loc[contractions, "prob_contraction_lt_0"].mean()), 4) if contractions.any() else None,
            "mean_prob_neg_on_expansion": round(float(gsub.loc[~contractions, "prob_contraction_lt_0"].mean()), 4),
        }

    # Horizon / information-flow convergence diagnostic (Ex-COVID)
    ex_cov = metrics_df[metrics_df["subperiod"] == "Ex_COVID"]
    rmse_by_stage = (
        ex_cov.pivot(index="model", columns="stage", values="rmse")[list(BACKTEST_STAGES)]
        .round(4)
        .to_dict(orient="index")
    )

    # Average causal InvMSE weights in the final year (2025-Q4 .. 2026-Q3, Ex-COVID) at PRE_FLASH
    pf_recent = pred_df[(pred_df["stage"] == "PRE_FLASH") & (pred_df["quarter"] >= "2025-Q4")]
    avg_recent_weights = {
        m: round(float(pf_recent[f"w_{m}"].mean()), 4) for m in CORE_ENSEMBLE_MODELS
    }

    summary = {
        "phase": "Phase 5 - Pseudo-Real-Time Backtesting & Statistical Validation",
        "eval_window": f"{start_q}..{end_q}",
        "n_quarters_total": len(eval_quarters),
        "n_quarters_ex_covid": int((~pred_df[pred_df["stage"] == "PRE_FLASH"]["is_covid"]).sum()),
        "stages": list(BACKTEST_STAGES),
        "runtime_seconds": round(time.time() - t0, 2),
        "ex_covid_rmse_by_stage": rmse_by_stage,
        "mcs_90": mcs_summary,
        "probabilistic_evaluation": prob_summary,
        "gar_oos_evaluation": {"window": f"{gar_start_q}..{end_q}", "results": gar_summary},
        "recent_causal_ensemble_weights_preflash": avg_recent_weights,
    }

    with open(OUTPUT_DIR / "phase5_backtest_summary.json", "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2, ensure_ascii=False)

    return summary


if __name__ == "__main__":
    res = run_phase5_backtest()
    print(f"Phase 5 backtest completed in {res['runtime_seconds']}s.")
    print("Ex-COVID RMSE by stage:")
    for model, d in res["ex_covid_rmse_by_stage"].items():
        print(f"  {model:24s}: M1={d['M1']:.4f} | M2={d['M2']:.4f} | M3={d['M3']:.4f} | PRE_FLASH={d['PRE_FLASH']:.4f}")
    print("\nEx-COVID MCS 90% survivors by stage:")
    for st in BACKTEST_STAGES:
        print(f"  {st:10s}: {res['mcs_90'][st]['Ex_COVID']['mcs_90_survivors']}")
