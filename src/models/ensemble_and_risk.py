"""Iteration 4: Preliminary Expanding-Window OOS Evaluation, Inverse-MSE / Trimmed Mean Ensemble,
MinT Hierarchical Reconciliation, Growth-at-Risk (Quantile Regression), and Annual Carry-Over.
"""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
from scipy.stats import norm
from sklearn.linear_model import QuantileRegressor, RidgeCV
from sklearn.preprocessing import StandardScaler

from models.benchmarks_and_bridge import (
    EXPENDITURE_SHARES_2025,
    fit_predict_ar1,
    fit_predict_bridge_bottom_up,
    fit_predict_umidas,
)
from models.bvar_and_ml import fit_predict_bvar_glp, fit_predict_elastic_net
from models.dfm_nowcast import DynamicFactorEM


def preliminary_expanding_oos(
    monthly_df: pd.DataFrame,
    monthly_levels_sa: pd.DataFrame,
    quarterly_df: pd.DataFrame,
    covid_dummies: pd.DataFrame,
    start_eval_q: str = "2016-Q1",
    end_eval_q: str = "2026-Q3",
) -> dict[str, Any]:
    """Fast expanding-window OOS evaluation (1-step ahead / nowcast at end-of-quarter info)
    used to compute Inverse-MSE ensemble weights for Phase 4.
    (Full M1/M2/M3/Pre-Flash ragged-edge backtesting + DM/CW tests belong to Phase 5.)
    """
    all_qs = [q for q in quarterly_df.index if start_eval_q <= q <= end_eval_q and pd.notna(quarterly_df.loc[q, "RO_GDP_QOQ_SCA"])]
    covid_qs = {"2020-Q2", "2020-Q3", "2020-Q4"}

    # Pre-smooth DFM factors on full sample only for speed? NO - fit DFM at 2-3 expanding anchors or fit causal ridge on monthly summary;
    # Wait: to keep zero leakage and fast runtime (~15s), fit AR(1), U-MIDAS, Bridge_Exp, ElasticNet strictly expanding at every quarter,
    # and fit DFM expanding every 4 quarters!
    model_names = ["AR1", "U_MIDAS", "Bridge_Exp", "Block_DFM", "BVAR_GLP", "ElasticNet"]
    errs: dict[str, list[tuple[str, float, float]]] = {m: [] for m in model_names}

    # Cache DFM fit yearly to keep expanding OOS fast yet strictly causal
    dfm_model: DynamicFactorEM | None = None
    last_dfm_year = None
    prev_dfm_cols: list[str] = []
    from models.dfm_nowcast import DEFAULT_DFM_PANEL
    dfm_cols = [c for c in DEFAULT_DFM_PANEL if c in monthly_df.columns]

    for q in all_qs:
        y_actual = float(quarterly_df.loc[q, "RO_GDP_QOQ_SCA"])
        yy, qq = map(int, q.split("-Q"))
        q_end_m = f"{yy}-{qq * 3:02d}"
        m_cut = monthly_df.loc[monthly_df.index <= q_end_m]
        ml_cut = monthly_levels_sa.loc[monthly_levels_sa.index <= q_end_m]
        q_cut = quarterly_df.loc[quarterly_df.index < q]
        cov_cut = covid_dummies.loc[covid_dummies.index <= q]

        # 1. AR(1)
        p_ar1 = fit_predict_ar1(q_cut["RO_GDP_QOQ_SCA"], cov_cut, start_forecast_q=q, horizon=1)["forecasts"][q]
        errs["AR1"].append((q, y_actual, p_ar1))

        # 2. U-MIDAS
        try:
            p_um = fit_predict_umidas(m_cut, q_cut["RO_GDP_QOQ_SCA"], cov_cut, forecast_quarter=q)["forecasts"][q]
            errs["U_MIDAS"].append((q, y_actual, p_um))
        except Exception:
            pass

        # 3. Bridge Expenditure
        try:
            br = fit_predict_bridge_bottom_up(m_cut, q_cut, cov_cut, forecast_quarter=q)
            p_br = br["bridge_expenditure"]["forecasts"][q]
            errs["Bridge_Exp"].append((q, y_actual, p_br))
        except Exception:
            pass

        # 4. Block-DFM (re-fit EM annually or when new series enter, smooth strictly up to q_end_m!)
        try:
            valid_dfm_cols = [c for c in dfm_cols if m_cut[c].notna().sum() >= 12]
            if dfm_model is None or last_dfm_year != yy or valid_dfm_cols != prev_dfm_cols:
                dfm_model = DynamicFactorEM(n_factors=3, max_iter=25).fit(m_cut[valid_dfm_cols])
                last_dfm_year = yy
                prev_dfm_cols = valid_dfm_cols
            f_m = dfm_model.smooth_factors(m_cut[valid_dfm_cols])
            f_m["_q"] = [f"{str(i).split('-')[0]}-Q{(int(str(i).split('-')[1]) - 1)//3 + 1}" for i in f_m.index]
            f_q = f_m.groupby("_q").mean()
            f_lag = f_q.shift(1)
            f_lag.columns = [f"{c}_LAG1" for c in f_q.columns]
            df_reg = pd.DataFrame({"y": q_cut["RO_GDP_QOQ_SCA"]}).join(f_q, how="outer").join(f_lag, how="outer").join(cov_cut, how="left")
            for cc in cov_cut.columns:
                df_reg[cc] = df_reg[cc].fillna(0.0)
            df_reg = df_reg.sort_index()
            df_reg["y_lag1"] = df_reg["y"].shift(1)
            f_names = ["y_lag1"] + list(f_q.columns) + list(f_lag.columns) + list(cov_cut.columns)
            tr_df = df_reg.loc[df_reg.index < q].dropna(subset=["y"] + f_names)
            sc = StandardScaler()
            rg = RidgeCV(alphas=np.logspace(-1, 2.5, 15)).fit(sc.fit_transform(tr_df[f_names].values), tr_df["y"].values)
            row_dfm = df_reg.loc[[q], f_names].copy()
            if pd.isna(row_dfm["y_lag1"].iloc[0]):
                row_dfm["y_lag1"] = float(q_cut["RO_GDP_QOQ_SCA"].dropna().iloc[-1])
            p_dfm = float(rg.predict(sc.transform(row_dfm.values))[0])
            errs["Block_DFM"].append((q, y_actual, p_dfm))
        except Exception as exc:
            print(f"OOS Block_DFM skip {q}: {exc}")

        # 5. BVAR GLP (only 1-step ahead mean from Bn, fast!)
        try:
            prev_q = q_cut.index.max()
            bv = fit_predict_bvar_glp(ml_cut, m_cut, q_cut, start_forecast_q=q, horizon=1, end_q=prev_q, n_draws=30)
            errs["BVAR_GLP"].append((q, y_actual, bv["forecasts"][q]))
        except Exception:
            pass

        # 6. ElasticNet
        try:
            p_en = fit_predict_elastic_net(m_cut, q_cut, cov_cut, forecast_quarter=q)["forecasts"][q]
            errs["ElasticNet"].append((q, y_actual, p_en))
        except Exception:
            pass

    summary = {}
    ar1_rmse_ex = None
    for m, rec_list in errs.items():
        if not rec_list:
            continue
        df_e = pd.DataFrame(rec_list, columns=["q", "actual", "pred"])
        df_e["err"] = df_e["actual"] - df_e["pred"]
        df_ex = df_e[~df_e["q"].isin(covid_qs)]
        rmse_full = float(np.sqrt(np.mean(df_e["err"] ** 2)))
        rmse_ex = float(np.sqrt(np.mean(df_ex["err"] ** 2)))
        mae_ex = float(np.mean(np.abs(df_ex["err"])))
        if m == "AR1":
            ar1_rmse_ex = rmse_ex
        summary[m] = {
            "n_quarters": int(len(df_e)),
            "n_ex_covid": int(len(df_ex)),
            "rmse_full": round(rmse_full, 4),
            "rmse_ex_covid": round(rmse_ex, 4),
            "mae_ex_covid": round(mae_ex, 4),
        }

    for m in summary:
        summary[m]["rel_rmsfe_ex_covid_vs_ar1"] = round(summary[m]["rmse_ex_covid"] / ar1_rmse_ex, 4) if ar1_rmse_ex else None

    # Compute Inverse-MSE weights over active non-benchmark models
    weight_candidates = [m for m in ["U_MIDAS", "Bridge_Exp", "Block_DFM", "BVAR_GLP", "ElasticNet"] if m in summary]
    inv_mse = {m: 1.0 / (summary[m]["rmse_ex_covid"] ** 2) for m in weight_candidates}
    tot_w = sum(inv_mse.values())
    weights = {m: round(v / tot_w, 4) for m, v in inv_mse.items()}

    return {"eval_window": f"{start_eval_q}..{end_eval_q}", "models": summary, "inv_mse_weights": weights}


def reconcile_mint_expenditure(
    ensemble_gdp_q4: float,
    exp_growth_q4: dict[str, float],
    quarterly_df: pd.DataFrame,
) -> dict[str, Any]:
    """Reconcile direct Ensemble GDP forecast with Bottom-Up Expenditure components
    via MinT-style variance-weighted adjustment (s.t. sum(w_i * y_i) = y_total).
    """
    comps = list(EXPENDITURE_SHARES_2025.keys())
    w_vec = np.array([EXPENDITURE_SHARES_2025[c] for c in comps])
    y_hat_comps = np.array([exp_growth_q4[c] for c in comps])

    # Historical variance of each component growth (ex-COVID) as proxy for forecast error variance
    hist = quarterly_df[comps].drop(index=["2020-Q2", "2020-Q3", "2020-Q4"], errors="ignore").dropna()
    W_diag = np.maximum(hist.var().values, 0.05)

    # Discrepancy between direct Ensemble GDP and implied expenditure sum
    implied_gdp = float(w_vec @ y_hat_comps)
    discrepancy = ensemble_gdp_q4 - implied_gdp

    # Weighted least-squares projection: min (y_tilde - y_hat)^T W^{-1} (y_tilde - y_hat) s.t. w^T y_tilde = ensemble_gdp
    denom = float(w_vec @ (W_diag * w_vec))
    adj = (W_diag * w_vec) * (discrepancy / denom)
    y_reconciled = y_hat_comps + adj

    return {
        "ensemble_direct_gdp_q4": round(ensemble_gdp_q4, 4),
        "raw_expenditure_sum_q4": round(implied_gdp, 4),
        "discrepancy_pp": round(discrepancy, 4),
        "reconciled_components_growth": {comps[i]: round(float(y_reconciled[i]), 4) for i in range(len(comps))},
        "reconciled_pp_contributions": {comps[i]: round(float(w_vec[i] * y_reconciled[i]), 4) for i in range(len(comps))},
    }


def fit_predict_gar(
    quarterly_df: pd.DataFrame,
    monthly_df: pd.DataFrame,
    dfm_factors_q: dict[str, dict[str, float]],
    forecast_quarter: str = "2026-Q4",
    train_end_q: str = "2026-Q3",
) -> dict[str, Any]:
    """Growth-at-Risk (Quantile Regression at tau = 0.05..0.90) using y_lag1, DFM F1, and FCI."""
    # Assemble FCI quarterly mean
    idx_q = [f"{str(i).split('-')[0]}-Q{(int(str(i).split('-')[1]) - 1)//3 + 1}" for i in monthly_df.index]
    fci_q = pd.DataFrame({"fci": monthly_df["RO_FCI_COMPOSITE"], "q": idx_q}).groupby("q")["fci"].mean()

    df_f = pd.DataFrame.from_dict(dfm_factors_q, orient="index")
    df = pd.DataFrame({"y": quarterly_df["RO_GDP_QOQ_SCA"]}).join(fci_q).join(df_f)
    df["y_lag1"] = df["y"].shift(1)
    # Exclude extreme 2020Q2-Q3 single-quarter anomalies or keep robust quantile regression (quantile regression is naturally outlier-resistant!)
    feat_cols = ["y_lag1", "DFM_F1", "fci"]
    train = df.loc[df.index <= train_end_q].dropna(subset=["y"] + feat_cols)

    sc = StandardScaler()
    X_tr = sc.fit_transform(train[feat_cols].values)
    y_tr = train["y"].values

    # Forecast row for 2026-Q4 (if FCI 2026-Q4 partial uses Oct, else last available)
    row_fci = float(fci_q.loc[forecast_quarter]) if forecast_quarter in fci_q.index and pd.notna(fci_q.loc[forecast_quarter]) else float(fci_q.dropna().iloc[-1])
    # Re-run DFM smoother quickly or pass latest factor; wait: factor_latest_q from dfm_nowcast has 2026-Q4!
    f1_q4 = float(df_f.loc[forecast_quarter, "DFM_F1"])
    x_q4 = sc.transform(np.array([[float(quarterly_df.loc[train_end_q, "RO_GDP_QOQ_SCA"]), f1_q4, row_fci]]))

    taus = [0.05, 0.10, 0.25, 0.50, 0.75, 0.90]
    raw_q = {}
    for tau in taus:
        qr = QuantileRegressor(quantile=tau, alpha=0.05, solver="highs")
        qr.fit(X_tr, y_tr)
        raw_q[tau] = float(qr.predict(x_q4)[0])

    # Chernozhukov et al. (2010) monotonic quantile rearrangement
    sorted_vals = sorted(raw_q.values())
    q_rearranged = {f"p{int(t * 100):02d}": round(float(sorted_vals[i]), 4) for i, t in enumerate(taus)}

    # Approximate downside probability P(GDP < 0) via piecewise linear interpolation of empirical quantile CDF
    if sorted_vals[0] >= 0.0:
        prob_neg = 0.02
    elif sorted_vals[-1] <= 0.0:
        prob_neg = 0.95
    else:
        prob_neg = float(np.interp(0.0, sorted_vals, taus))

    return {
        "model": "Growth_at_Risk_QuantileReg",
        "train_quarters": int(len(train)),
        "forecast_quarter": forecast_quarter,
        "quantiles": q_rearranged,
        "prob_contraction_lt_0": round(prob_neg, 4),
    }


def compute_annual_gdp_and_carryover(
    quarterly_df: pd.DataFrame,
    qoq_forecast_path: dict[str, float],
) -> dict[str, Any]:
    """Reconstruct quarterly level index from actual QoQ through 2026-Q3 + forecasts 2026-Q4..2028-Q4
    and compute annual growth rates for 2025 (actual), 2026, 2027, 2028 + statistical carry-over.
    """
    actual_qoq = quarterly_df["RO_GDP_QOQ_SCA"].dropna()
    combined = actual_qoq.to_dict()
    for q, val in sorted(qoq_forecast_path.items()):
        combined[q] = val

    qs_sorted = sorted(combined.keys())
    idx_levels = {}
    cur_lvl = 100.0
    for q in qs_sorted:
        cur_lvl = cur_lvl * (1.0 + combined[q] / 100.0)
        idx_levels[q] = cur_lvl

    def annual_avg(yr: int) -> float | None:
        qs = [f"{yr}-Q{k}" for k in [1, 2, 3, 4]]
        if all(q in idx_levels for q in qs):
            return float(np.mean([idx_levels[q] for q in qs]))
        return None

    annual_growth = {}
    for yr in [2025, 2026, 2027, 2028]:
        a_cur = annual_avg(yr)
        a_prev = annual_avg(yr - 1)
        if a_cur and a_prev:
            annual_growth[str(yr)] = round((a_cur / a_prev - 1.0) * 100.0, 2)

    # Carry-over into 2027 = (4 * I_{2026-Q4} / sum(I_{2026-Q1..Q4}) - 1) * 100
    carry_over_2027 = round((idx_levels["2026-Q4"] / annual_avg(2026) - 1.0) * 100.0, 2)
    carry_over_2028 = round((idx_levels["2027-Q4"] / annual_avg(2027) - 1.0) * 100.0, 2) if annual_avg(2027) else None

    return {
        "annual_growth_pct": annual_growth,
        "carry_over_into_2027_pp": carry_over_2027,
        "carry_over_into_2028_pp": carry_over_2028,
    }
