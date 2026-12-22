"""Iteration 3: Bayesian VAR (GLP Marginal Likelihood + Lenza-Primiceri 2022 COVID scaling
+ Conditional Forecasting), ElasticNetCV (TimeSeriesSplit), and Panel CEE ML.
"""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
from scipy.special import multigammaln
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.linear_model import ElasticNetCV, RidgeCV
from sklearn.model_selection import TimeSeriesSplit
from sklearn.preprocessing import StandardScaler


def _next_quarters(start_q: str, n: int) -> list[str]:
    y, q = map(int, start_q.split("-Q"))
    out = []
    for _ in range(n):
        out.append(f"{y}-Q{q}")
        q += 1
        if q > 4:
            q = 1
            y += 1
    return out


def _build_bvar_matrix(
    monthly_levels_sa: pd.DataFrame,
    monthly_stat: pd.DataFrame,
    quarterly_df: pd.DataFrame,
    end_q: str = "2026-Q3",
) -> pd.DataFrame:
    """Assemble clean 6-variable quarterly system for BVAR (2007-Q1 .. end_q):
    [RO_GDP_QOQ_SCA, RO_CPI_QOQ, RO_ROBOR_3M_LVL, RO_CREDIT_REAL_QOQ, RO_ESI_LVL_Z, EA20_GDP_QOQ_SCA]
    """
    idx_q = [f"{str(i).split('-')[0]}-Q{(int(str(i).split('-')[1]) - 1)//3 + 1}" for i in monthly_stat.index]

    def q_mean(col: str, src: pd.DataFrame) -> pd.Series:
        tmp = pd.DataFrame({"v": src[col], "q": idx_q})
        grp = tmp.groupby("q")["v"]
        res = grp.mean()
        res[grp.count() < 3] = np.nan
        return res

    def q_sum3(col: str, src: pd.DataFrame) -> pd.Series:
        return q_mean(col, src) * 3.0

    bvar_df = pd.DataFrame({
        "RO_GDP_QOQ_SCA": quarterly_df["RO_GDP_QOQ_SCA"],
        "RO_CPI_QOQ": q_sum3("RO_CPI_MOM", monthly_stat),
        "RO_ROBOR_3M_LVL": q_mean("RO_ROBOR_3M", monthly_levels_sa),
        "RO_CREDIT_REAL_QOQ": q_sum3("RO_CREDIT_TOTAL_REAL", monthly_stat),
        "RO_ESI_LVL_Z": q_mean("RO_ESI_LVL_Z", monthly_stat),
        "EA20_GDP_QOQ_SCA": quarterly_df["EA20_GDP_QOQ_SCA"],
    }).sort_index()
    return bvar_df.loc[(bvar_df.index >= "2007-Q1") & (bvar_df.index <= end_q)].dropna()


def _niw_bvar_posterior_and_ml(
    Y: np.ndarray,
    X: np.ndarray,
    weights: np.ndarray,
    lam: float,
    lags: int,
    s_diag: np.ndarray,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, float, float]:
    """Conjugate Normal-Inverse-Wishart BVAR with Minnesota prior & GLP marginal likelihood."""
    T, n = Y.shape
    k = X.shape[1]  # 1 + n * lags

    # Weighted least squares rows for Lenza-Primiceri (2022) COVID variance scaling
    w_sqrt = np.sqrt(weights)[:, None]
    Yw = Y * w_sqrt
    Xw = X * w_sqrt

    # Prior mean B0: stationary QoQ/diff variables shrunk toward 0 (or small AR(1)=0.2 on own lag 1)
    B0 = np.zeros((k, n))
    # Own first lag prior mean = 0.2 for stationary growth, 0.85 for persistent rate/level
    for i in range(n):
        B0[1 + i, i] = 0.85 if i in {2, 4} else 0.20

    # Prior precision Omega0^{-1}
    v0_inv = np.zeros(k)
    v0_inv[0] = 1e-4  # uninformative prior on intercept
    for l in range(1, lags + 1):
        for j in range(n):
            v0_inv[1 + (l - 1) * n + j] = (l ** 2) * (s_diag[j] / (lam ** 2))
    V0_inv = np.diag(v0_inv)

    # Prior scale Psi0 (degrees of freedom nu0 = n + 2)
    nu0 = float(n + 2)
    Psi0 = (nu0 - n - 1.0) * np.diag(s_diag)

    XtX = Xw.T @ Xw
    Vn_inv = V0_inv + XtX
    Vn = np.linalg.pinv(Vn_inv)
    Bn = Vn @ (V0_inv @ B0 + Xw.T @ Yw)

    resid_post = Yw - Xw @ Bn
    diff_B = Bn - B0
    Psi_n = Psi0 + resid_post.T @ resid_post + diff_B.T @ V0_inv @ diff_B
    Psi_n = 0.5 * (Psi_n + Psi_n.T)
    nu_n = nu0 + T

    # Log Marginal Likelihood (GLP 2015 formula) with scale-normalized slogdet to avoid overflow
    def _safe_logdet(M: np.ndarray) -> float:
        d = M.shape[0]
        scale = float(np.max(np.abs(np.diag(M))))
        if not np.isfinite(scale) or scale <= 0:
            scale = 1.0
        with np.errstate(divide="ignore", over="ignore", invalid="ignore"):
            sign, ld = np.linalg.slogdet(M / scale)
        if not np.isfinite(ld) or sign <= 0:
            return -1e9
        return float(d * np.log(scale) + ld)

    logdet_V0_inv = _safe_logdet(V0_inv[1:, 1:])
    logdet_Vn_inv = _safe_logdet(Vn_inv[1:, 1:])
    logdet_Psi0 = _safe_logdet(Psi0)
    logdet_Psin = _safe_logdet(Psi_n)

    log_ml = (
        -0.5 * n * T * np.log(np.pi)
        + 0.5 * n * (logdet_V0_inv - logdet_Vn_inv)
        + 0.5 * nu0 * logdet_Psi0
        - 0.5 * nu_n * logdet_Psin
        + float(multigammaln(nu_n / 2.0, n) - multigammaln(nu0 / 2.0, n))
    )
    return Bn, Vn, Psi_n, nu_n, float(log_ml)


def fit_predict_bvar_glp(
    monthly_levels_sa: pd.DataFrame,
    monthly_stat: pd.DataFrame,
    quarterly_df: pd.DataFrame,
    start_forecast_q: str = "2026-Q4",
    horizon: int = 9,
    end_q: str = "2026-Q3",
    lags: int = 2,
    n_draws: int = 500,
    seed: int = 42,
    fixed_lambda: float | None = None,
    cond_ea20_path: dict[str, float] | None = None,
    return_draws: bool = False,
    run_scenarios: bool = True,
) -> dict[str, Any]:
    """Fit BVAR with GLP hierarchical lambda selection and Lenza-Primiceri COVID scaling,
    producing unconditional fan forecasts and conditional EA20 scenarios.
    """
    bvar_df = _build_bvar_matrix(monthly_levels_sa, monthly_stat, quarterly_df, end_q=end_q)
    vals = bvar_df.values
    quarters = list(bvar_df.index)
    T_all, n = vals.shape

    Y = vals[lags:]
    q_eff = quarters[lags:]
    X_cols = [np.ones(len(Y))]
    for l in range(1, lags + 1):
        X_cols.append(vals[lags - l : T_all - l])
    X = np.column_stack(X_cols)

    # Lenza-Primiceri (2022) COVID variance scaling weights: w_t = 1 / s_t^2
    weights = np.ones(len(Y))
    scale_map = {"2020-Q2": 8.0, "2020-Q3": 6.0, "2020-Q4": 2.5, "2021-Q1": 1.5}
    for i, q in enumerate(q_eff):
        if q in scale_map:
            weights[i] = 1.0 / (scale_map[q] ** 2)

    # AR(1) residual variances (excluding COVID) for Minnesota scaling
    s_diag = np.zeros(n)
    no_cov = np.array([q not in {"2020-Q2", "2020-Q3", "2020-Q4"} for q in q_eff])
    for j in range(n):
        y_j = Y[no_cov, j]
        x_j = np.column_stack([np.ones(np.sum(no_cov)), X[no_cov, 1 + j]])
        b_j = np.linalg.lstsq(x_j, y_j, rcond=None)[0]
        res_j = y_j - x_j @ b_j
        s_diag[j] = max(float(np.var(res_j)), 1e-4)

    # GLP grid optimization over tightness lambda (or fixed cached lambda)
    lam_grid = [fixed_lambda] if fixed_lambda is not None else [0.08, 0.12, 0.20, 0.30, 0.45, 0.65]
    best_ml = -np.inf
    best_lam = float(lam_grid[0])
    best_post = None
    for lam in lam_grid:
        Bn, Vn, Psi_n, nu_n, ml = _niw_bvar_posterior_and_ml(Y, X, weights, lam, lags, s_diag)
        if best_post is None or ml > best_ml:
            best_ml = ml
            best_lam = float(lam)
            best_post = (Bn, Vn, Psi_n, nu_n)

    Bn, Vn, Psi_n, nu_n = best_post
    Sigma_mean = Psi_n / max(nu_n - n - 1.0, 1.0)

    # Monte Carlo simulation (unconditional & conditional on EA20 path)
    rng = np.random.default_rng(seed)
    f_quarters = _next_quarters(start_forecast_q, horizon)
    init_hist = vals[-lags:].copy()  # shape (lags, n), oldest to newest

    def _simulate(ea20_path: dict[str, float] | None = None) -> np.ndarray:
        draws = np.zeros((n_draws, horizon, n))
        # Cholesky of Sigma_mean and Vn
        L_sig = np.linalg.cholesky(Sigma_mean + 1e-6 * np.eye(n))
        L_Vn = np.linalg.cholesky(Vn + 1e-8 * np.eye(Vn.shape[0]))
        for d in range(n_draws):
            # Sample B around Bn using Kronecker approx with Sigma_mean (standard fast NIW draw)
            Z_b = rng.standard_normal((Vn.shape[0], n))
            B_draw = Bn + L_Vn @ Z_b @ L_sig.T
            hist_buf = list(init_hist.copy())
            for h_idx, q_str in enumerate(f_quarters):
                x_row = [1.0]
                for l in range(1, lags + 1):
                    x_row.extend(hist_buf[-l])
                x_vec = np.array(x_row)
                eps = L_sig @ rng.standard_normal(n)
                y_next = x_vec @ B_draw + eps
                # Conditional forecasting adjustment (Kalman / variance-covariance projection on EA20 shock)
                if ea20_path is not None and q_str in ea20_path:
                    ea_idx = n - 1
                    mean_pred = x_vec @ B_draw
                    ea_gap = ea20_path[q_str] - mean_pred[ea_idx]
                    # Conditional update: E[eps | eps_ea = ea_gap] = Sigma[:, ea] / Sigma[ea, ea] * ea_gap
                    cond_adj = (Sigma_mean[:, ea_idx] / max(Sigma_mean[ea_idx, ea_idx], 1e-6)) * ea_gap
                    # Add orthogonal conditional noise
                    y_next = mean_pred + cond_adj + 0.5 * eps
                    y_next[ea_idx] = ea20_path[q_str]
                hist_buf.append(y_next)
                draws[d, h_idx, :] = y_next
        return draws

    draws_uncond = _simulate(cond_ea20_path)
    gdp_draws = draws_uncond[:, :, 0]
    mean_fc = np.mean(gdp_draws, axis=0)
    p10_fc = np.percentile(gdp_draws, 10, axis=0)
    p50_fc = np.percentile(gdp_draws, 50, axis=0)
    p90_fc = np.percentile(gdp_draws, 90, axis=0)

    cond_scenarios: dict[str, Any] = {}
    if run_scenarios:
        adv_vals = [0.1, -0.2, -0.2, -0.1, 0.0]
        fav_vals = [0.4, 0.7, 0.7, 0.7, 0.6]
        adv_path = {q: adv_vals[i] for i, q in enumerate(f_quarters[:len(adv_vals)])}
        fav_path = {q: fav_vals[i] for i, q in enumerate(f_quarters[:len(fav_vals)])}
        draws_adv = _simulate(adv_path)[:, :, 0].mean(axis=0)
        draws_fav = _simulate(fav_path)[:, :, 0].mean(axis=0)
        cond_scenarios = {
            "adverse_ea20": {q: round(float(draws_adv[i]), 4) for i, q in enumerate(f_quarters)},
            "favorable_ea20": {q: round(float(draws_fav[i]), 4) for i, q in enumerate(f_quarters)},
        }

    out: dict[str, Any] = {
        "model": "BVAR_GLP_LenzaPrimiceri",
        "variables": list(bvar_df.columns),
        "sample": f"{bvar_df.index.min()}..{bvar_df.index.max()}",
        "optimal_lambda_glp": best_lam,
        "marginal_log_likelihood": round(best_ml, 2),
        "forecasts": {q: round(float(mean_fc[i]), 4) for i, q in enumerate(f_quarters)},
        "fan_bands": {
            q: {"p10": round(float(p10_fc[i]), 4), "p50": round(float(p50_fc[i]), 4), "p90": round(float(p90_fc[i]), 4)}
            for i, q in enumerate(f_quarters)
        },
        "conditional_scenarios": cond_scenarios,
    }
    if return_draws:
        out["gdp_draws"] = {q: gdp_draws[:, i].tolist() for i, q in enumerate(f_quarters)}
    return out


def fit_predict_elastic_net(
    monthly_df: pd.DataFrame,
    quarterly_df: pd.DataFrame,
    covid_dummies: pd.DataFrame,
    forecast_quarter: str = "2026-Q4",
) -> dict[str, Any]:
    """ElasticNetCV with TimeSeriesSplit over stationary quarterly predictors (no leakage)."""
    from models.benchmarks_and_bridge import _agg_monthly_for_bridge

    candidate_tr = {
        "RO_IPI_TOTAL": "dlog", "RO_RETAIL_VOL": "dlog", "RO_CONSTR_PROD": "dlog",
        "RO_REAL_WAGE_BILL": "dlog", "RO_UNEMP_SA": "diff1", "RO_CPI_MOM": "dlog",
        "RO_M1_REAL": "dlog", "RO_CREDIT_TOTAL_REAL": "dlog", "RO_MF_TVA_REAL": "dlog",
        "RO_REER_BIS": "dlog", "RO_ROBOR_3M": "diff1",
        "RO_ESI_LVL_Z": "mean", "RO_CONF_IND_LVL_Z": "mean", "RO_CONF_SERV_LVL_Z": "mean",
        "RO_CONF_RETAIL_LVL_Z": "mean", "RO_CONF_CONSTR_LVL_Z": "mean", "RO_CONF_CONS_LVL_Z": "mean",
        "DE_IPI": "dlog", "EA20_IPI": "dlog", "DE_IFO_CLIMATE_LVL_Z": "mean",
        "EA_ESI_LVL_Z": "mean", "GLOBAL_BRENT": "dlog", "RO_FCI_COMPOSITE": "mean",
    }
    X_q = _agg_monthly_for_bridge(monthly_df, forecast_quarter, candidate_tr)
    # Add 1-quarter lags of all predictors + y_lag1
    X_lag = X_q.shift(1)
    X_lag.columns = [f"{c}_LAG1" for c in X_q.columns]
    df = pd.DataFrame({"y": quarterly_df["RO_GDP_QOQ_SCA"]}).join(X_q, how="outer").join(X_lag, how="outer").join(covid_dummies, how="left")
    for cc in covid_dummies.columns:
        df[cc] = df[cc].fillna(0.0)
    df = df.sort_index()
    df["y_lag1"] = df["y"].shift(1)

    feat_cols = ["y_lag1"] + list(X_q.columns) + list(X_lag.columns) + list(covid_dummies.columns)
    train = df.loc[df.index < forecast_quarter].dropna(subset=["y"] + feat_cols)

    scaler = StandardScaler()
    X_tr = scaler.fit_transform(train[feat_cols].values)
    y_tr = train["y"].values

    tscv = TimeSeriesSplit(n_splits=5)
    enet = ElasticNetCV(l1_ratio=[0.1, 0.3, 0.5, 0.7, 0.9], cv=tscv, max_iter=20000, tol=1e-3, random_state=42)
    enet.fit(X_tr, y_tr)

    row = df.loc[[forecast_quarter], feat_cols].fillna(train[feat_cols].mean())
    pred_q4 = float(enet.predict(scaler.transform(row.values))[0])

    nonzero = [(feat_cols[i], round(float(enet.coef_[i]), 4)) for i in range(len(feat_cols)) if abs(enet.coef_[i]) > 1e-4]
    nonzero.sort(key=lambda x: abs(x[1]), reverse=True)

    return {
        "model": "ElasticNet_TimeSeriesCV",
        "train_quarters": int(len(train)),
        "l1_ratio": float(enet.l1_ratio_),
        "alpha": round(float(enet.alpha_), 4),
        "nonzero_features_count": len(nonzero),
        "top_features": nonzero[:12],
        "forecasts": {forecast_quarter: round(pred_q4, 4)},
    }


def fit_predict_panel_cee(
    panel_cee_df: pd.DataFrame,
    monthly_df: pd.DataFrame,
    forecast_quarter: str = "2026-Q4",
) -> dict[str, Any]:
    """Cross-country Panel ML (HistGradientBoosting + Ridge) across RO, PL, CZ, HU, BG, DE, EA20."""
    from models.benchmarks_and_bridge import _ar1_fill_series, _quarter_to_months

    df = panel_cee_df.copy()
    feat_base = [
        "GDP_QOQ_LAG1",
        "ECFIN_BS-ESI-I_D1", "ECFIN_BS-ESI-I_LVL_Z",
        "ECFIN_BS-ICI-BAL_LVL_Z", "ECFIN_BS-SCI-BAL_LVL_Z",
        "ECFIN_BS-RCI-BAL_LVL_Z", "ECFIN_BS-CCI-BAL_LVL_Z",
        "ECFIN_BS-CSMCI-BAL_LVL_Z", "IPI_I21_B-D_QOQ",
        "COVID_2020Q2", "COVID_2020Q3",
    ]
    # Add geo one-hot dummies
    geos = sorted(df["geo"].unique())
    for g in geos:
        df[f"GEO_{g}"] = (df["geo"] == g).astype(float)
    feat_cols = feat_base + [f"GEO_{g}" for g in geos]

    train = df[df["quarter"] < forecast_quarter].dropna(subset=["GDP_B1GQ_CLV_PCH_PRE_SCA"] + feat_base).copy()

    # Regularized HistGradientBoosting (shallow trees to prevent overfitting)
    hgb = HistGradientBoostingRegressor(
        max_depth=3,
        min_samples_leaf=15,
        learning_rate=0.05,
        max_iter=120,
        l2_regularization=5.0,
        random_state=42,
    )
    hgb.fit(train[feat_cols].values, train["GDP_B1GQ_CLV_PCH_PRE_SCA"].values)

    # Panel Ridge
    scaler = StandardScaler()
    ridge = RidgeCV(alphas=np.logspace(0, 3, 20))
    ridge.fit(scaler.fit_transform(train[feat_cols].values), train["GDP_B1GQ_CLV_PCH_PRE_SCA"].values)

    # Construct 2026-Q4 feature row for RO from monthly_df (with AR1 fill for 2026-12)
    f_months = _quarter_to_months(forecast_quarter)
    map_ro = {
        "ECFIN_BS-ESI-I_D1": ("RO_ESI", "mean"),
        "ECFIN_BS-ESI-I_LVL_Z": ("RO_ESI_LVL_Z", "mean"),
        "ECFIN_BS-ICI-BAL_LVL_Z": ("RO_CONF_IND_LVL_Z", "mean"),
        "ECFIN_BS-SCI-BAL_LVL_Z": ("RO_CONF_SERV_LVL_Z", "mean"),
        "ECFIN_BS-RCI-BAL_LVL_Z": ("RO_CONF_RETAIL_LVL_Z", "mean"),
        "ECFIN_BS-CCI-BAL_LVL_Z": ("RO_CONF_CONSTR_LVL_Z", "mean"),
        "ECFIN_BS-CSMCI-BAL_LVL_Z": ("RO_CONF_CONS_LVL_Z", "mean"),
        "IPI_I21_B-D_QOQ": ("RO_IPI_TOTAL", "dlog"),
    }
    ro_q_row = {}
    ro_hist = df[df["geo"] == "RO"].set_index("quarter")
    yy_p, qq_p = map(int, forecast_quarter.split("-Q"))
    prev_q_str = f"{yy_p - 1}-Q4" if qq_p == 1 else f"{yy_p}-Q{qq_p - 1}"
    ro_q_row["GDP_QOQ_LAG1"] = float(ro_hist.loc[prev_q_str, "GDP_B1GQ_CLV_PCH_PRE_SCA"])
    for pcol, (mcol, tr) in map_ro.items():
        s_fill = _ar1_fill_series(monthly_df[mcol], f_months).loc[f_months]
        ro_q_row[pcol] = float(s_fill.mean() * 3.0 if tr == "dlog" else s_fill.mean())
    ro_q_row["COVID_2020Q2"] = 0.0
    ro_q_row["COVID_2020Q3"] = 0.0
    for g in geos:
        ro_q_row[f"GEO_{g}"] = 1.0 if g == "RO" else 0.0

    X_pred = np.array([[ro_q_row[c] for c in feat_cols]])
    pred_hgb = float(hgb.predict(X_pred)[0])
    pred_ridge = float(ridge.predict(scaler.transform(X_pred))[0])
    pred_blend = 0.5 * pred_hgb + 0.5 * pred_ridge

    return {
        "model": "Panel_CEE_ML_Blend",
        "panel_observations": int(len(train)),
        "countries": geos,
        "submodels": {
            "HistGradientBoosting": round(pred_hgb, 4),
            "Panel_Ridge": round(pred_ridge, 4),
        },
        "forecasts": {forecast_quarter: round(pred_blend, 4)},
    }
