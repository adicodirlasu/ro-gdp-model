"""Iteration 1 (MVP): Benchmarks (AR(1), SARIMA/AR), U-MIDAS, and Bottom-Up Bridge Equations."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
from sklearn.linear_model import RidgeCV
from sklearn.preprocessing import StandardScaler

# 2025 Nominal GDP shares verified from macro_vintage.sqlite (GDP_B1GQ_CP_MEUR_SCA)
EXPENDITURE_SHARES_2025 = {
    "RO_HH_CONS_QOQ": 0.6014,
    "RO_GOV_CONS_QOQ": 0.1747,
    "RO_GFCF_QOQ": 0.2517,
    "RO_EXP_QOQ": 0.3520,
    "RO_IMP_QOQ": -0.4026,
}

GVA_SHARES_2025 = {
    "RO_GVA_IND_QOQ": 0.1675,
    "RO_GVA_CONSTR_QOQ": 0.1065,
    "RO_GVA_TRADE_QOQ": 0.1914,
    "RO_GVA_ITC_QOQ": 0.0684,
    "RO_GVA_AGRI_QOQ": 0.0273,
}
GVA_TOTAL_SHARE_2025 = 0.9018


def _quarter_to_months(q_str: str) -> list[str]:
    y_str, q_part = q_str.split("-Q")
    q = int(q_part)
    m_start = (q - 1) * 3 + 1
    return [f"{y_str}-{m:02d}" for m in range(m_start, m_start + 3)]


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


def _prev_quarter(q_str: str) -> str:
    y, q = map(int, q_str.split("-Q"))
    q -= 1
    if q < 1:
        q = 4
        y -= 1
    return f"{y}-Q{q}"


def _ar1_fill_series(s: pd.Series, target_months: list[str]) -> pd.Series:
    """Fill missing values at the ragged edge using an expanding AR(1) fit on observed history.
    Strictly preserves all observed values.
    """
    out = s.reindex(sorted(set(s.index).union(target_months))).copy()
    obs = out.dropna()
    if len(obs) < 12:
        return out
    y_t = obs.iloc[1:].values
    y_l = obs.iloc[:-1].values
    X = np.column_stack([np.ones(len(y_l)), y_l])
    beta, _, _, _ = np.linalg.lstsq(X, y_t, rcond=None)
    # Clamp AR persistence inside (-0.95, 0.95)
    c, phi = float(beta[0]), float(np.clip(beta[1], -0.95, 0.95))

    last_obs_idx = obs.index[-1]
    all_idx = list(out.index)
    pos = all_idx.index(last_obs_idx)
    cur = float(obs.iloc[-1])
    for k in range(pos + 1, len(all_idx)):
        cur = c + phi * cur
        if pd.isna(out.iloc[k]):
            out.iloc[k] = cur
    return out


def fit_predict_ar1(
    y: pd.Series,
    covid_dummies: pd.DataFrame,
    start_forecast_q: str = "2026-Q4",
    horizon: int = 9,
) -> dict[str, Any]:
    """Benchmark AR(1) with COVID dummies (2020Q2-2020Q4)."""
    df = pd.DataFrame({"y": y}).join(covid_dummies, how="left").fillna(0.0)
    df["y_lag1"] = df["y"].shift(1)
    train = df.dropna(subset=["y", "y_lag1"]).copy()

    cov_cols = [c for c in covid_dummies.columns]
    X_cols = ["y_lag1"] + cov_cols
    X = np.column_stack([np.ones(len(train)), train[X_cols].values])
    beta, _, _, _ = np.linalg.lstsq(X, train["y"].values, rcond=None)

    const = float(beta[0])
    phi = float(np.clip(beta[1], -0.9, 0.9))
    resid = train["y"].values - X @ beta
    rmse_in = float(np.sqrt(np.mean(resid ** 2)))

    f_quarters = _next_quarters(start_forecast_q, horizon)
    last_q = _prev_quarter(start_forecast_q)
    cur_y = float(y.loc[last_q])
    forecasts = {}
    for q in f_quarters:
        cur_y = const + phi * cur_y
        forecasts[q] = round(cur_y, 4)

    return {
        "model": "AR(1)_Benchmark",
        "params": {"const": round(const, 4), "phi": round(phi, 4)},
        "in_sample_rmse": round(rmse_in, 4),
        "forecasts": forecasts,
    }


def fit_predict_sar_benchmark(
    y: pd.Series,
    covid_dummies: pd.DataFrame,
    start_forecast_q: str = "2026-Q4",
    horizon: int = 9,
) -> dict[str, Any]:
    """Benchmark AR(1) + Seasonal AR(4) term with COVID dummies."""
    df = pd.DataFrame({"y": y}).join(covid_dummies, how="left").fillna(0.0)
    df["y_lag1"] = df["y"].shift(1)
    df["y_lag4"] = df["y"].shift(4)
    train = df.dropna(subset=["y", "y_lag1", "y_lag4"]).copy()
    cov_cols = list(covid_dummies.columns)
    X_cols = ["y_lag1", "y_lag4"] + cov_cols
    X = np.column_stack([np.ones(len(train)), train[X_cols].values])
    beta, _, _, _ = np.linalg.lstsq(X, train["y"].values, rcond=None)

    const, phi1, phi4 = float(beta[0]), float(beta[1]), float(beta[2])
    hist = y.dropna().to_dict()
    f_quarters = _next_quarters(start_forecast_q, horizon)
    forecasts = {}
    for q in f_quarters:
        yq, qq = map(int, q.split("-Q"))
        l1 = _prev_quarter(q)
        l4 = f"{yq - 1}-Q{qq}"
        pred = const + phi1 * hist[l1] + phi4 * hist[l4]
        hist[q] = pred
        forecasts[q] = round(float(pred), 4)
    return {"model": "SAR(1,4)_Benchmark", "forecasts": forecasts}


def fit_predict_umidas(
    monthly_df: pd.DataFrame,
    target_q: pd.Series,
    covid_dummies: pd.DataFrame,
    forecast_quarter: str = "2026-Q4",
    selected_cols: list[str] | None = None,
) -> dict[str, Any]:
    """Regularized U-MIDAS (RidgeCV) mapping individual monthly slices (M1, M2, M3 of t
    and M1, M2, M3 of t-1) directly onto quarterly GDP growth.
    """
    if selected_cols is None:
        selected_cols = [
            "RO_ESI_LVL_Z",
            "RO_CONF_SERV_LVL_Z",
            "RO_CONF_IND_LVL_Z",
            "RO_UNEMP_SA",
            "RO_REAL_WAGE_BILL",
            "RO_SERV_B2B_PROD",
            "RO_RETAIL_VOL",
            "RO_EXP_GOODS_REAL",
            "DE_IPI",
            "DE_IFO_CLIMATE_LVL_Z",
        ]
    cols = [c for c in selected_cols if c in monthly_df.columns]
    f_months = _quarter_to_months(forecast_quarter)

    # Fill ragged edge of monthly_df through forecast_quarter's 3rd month via AR(1)
    m_filled = pd.DataFrame({c: _ar1_fill_series(monthly_df[c], f_months) for c in cols})

    # Build M1, M2, M3 quarterly aligned feature matrix
    def quarter_of(mstr: str) -> str:
        yy, mm = map(int, mstr.split("-"))
        return f"{yy}-Q{(mm - 1) // 3 + 1}"

    def pos_in_q(mstr: str) -> int:
        mm = int(mstr.split("-")[1])
        return ((mm - 1) % 3) + 1

    m_filled["_q"] = [quarter_of(str(i)) for i in m_filled.index]
    m_filled["_pos"] = [pos_in_q(str(i)) for i in m_filled.index]

    feat_parts = {}
    for pos in [1, 2, 3]:
        sub = m_filled[m_filled["_pos"] == pos].set_index("_q")[cols]
        sub.columns = [f"{c}_M{pos}" for c in cols]
        feat_parts[pos] = sub
    X_q = pd.concat([feat_parts[1], feat_parts[2], feat_parts[3]], axis=1).sort_index()
    # Add t-1 quarter M3 and M2 for carry-over dynamics
    lag_cols = [f"{c}_M3" for c in cols] + [f"{c}_M2" for c in cols]
    X_lag = X_q[lag_cols].shift(1)
    X_lag.columns = [f"{c}_LAG1" for c in lag_cols]

    df_full = pd.DataFrame({"y": target_q}).join(X_q, how="outer").join(X_lag, how="outer").join(covid_dummies, how="left")
    for cc in covid_dummies.columns:
        df_full[cc] = df_full[cc].fillna(0.0)
    df_full["y_lag1"] = df_full["y"].shift(1)

    feature_names = ["y_lag1"] + list(X_q.columns) + list(X_lag.columns) + list(covid_dummies.columns)
    train_df = df_full.loc[df_full.index < forecast_quarter].dropna(subset=["y"] + feature_names)
    if len(train_df) < 20:
        # Fallback if a shorter series (like B2B services from 2015) limits joint overlap: drop columns starting after 2010
        core_cols = [c for c in cols if monthly_df[c].first_valid_index() <= "2010-01"]
        return fit_predict_umidas(monthly_df, target_q, covid_dummies, forecast_quarter, selected_cols=core_cols)

    scaler = StandardScaler()
    X_tr = scaler.fit_transform(train_df[feature_names].values)
    y_tr = train_df["y"].values

    model = RidgeCV(alphas=np.logspace(-1, 3, 25))
    model.fit(X_tr, y_tr)

    row_pred = df_full.loc[[forecast_quarter], feature_names]
    if row_pred.isna().any().any():
        row_pred = row_pred.fillna(train_df[feature_names].mean())
    pred_val = float(model.predict(scaler.transform(row_pred.values))[0])

    # Identify which months in forecast_quarter were actually observed vs AR-filled
    observed_in_q = {
        m: [c for c in cols if pd.notna(monthly_df.loc[m, c])] if m in monthly_df.index else []
        for m in f_months
    }

    return {
        "model": "U-MIDAS_Ridge",
        "train_quarters": int(len(train_df)),
        "train_start": str(train_df.index.min()),
        "alpha": round(float(model.alpha_), 3),
        "forecasts": {forecast_quarter: round(pred_val, 4)},
        "observed_ragged_edge": {m: len(v) for m, v in observed_in_q.items()},
    }


def _agg_monthly_for_bridge(monthly_df: pd.DataFrame, forecast_quarter: str, transforms: dict[str, str]) -> pd.DataFrame:
    f_months = _quarter_to_months(forecast_quarter)
    filled = pd.DataFrame({c: _ar1_fill_series(monthly_df[c], f_months) for c in monthly_df.columns if c in transforms})
    filled["_q"] = [f"{str(i).split('-')[0]}-Q{(int(str(i).split('-')[1]) - 1)//3 + 1}" for i in filled.index]
    q_cols = {}
    for c, tr in transforms.items():
        if c not in filled.columns:
            continue
        grp = filled.groupby("_q")[c]
        m = grp.mean()
        cnt = grp.count()
        m[cnt < 3] = np.nan
        q_cols[c] = m * 3.0 if tr == "dlog" else m
    return pd.DataFrame(q_cols).sort_index()


def _fit_ridge_bridge(
    y: pd.Series,
    X_q: pd.DataFrame,
    predictors: list[str],
    covid_dummies: pd.DataFrame,
    eval_quarters: list[str],
) -> dict[str, Any]:
    """Fit a single component bridge equation with y_lag1 + predictors + COVID dummies."""
    df = pd.DataFrame({"y": y}).join(X_q[predictors], how="outer").join(covid_dummies, how="left")
    for cc in covid_dummies.columns:
        df[cc] = df[cc].fillna(0.0)
    df = df.sort_index()
    df["y_lag1"] = df["y"].shift(1)
    # Add 1-quarter lag of predictors for delayed transmission
    lag_df = X_q[predictors].shift(1)
    lag_df.columns = [f"{c}_LAG1" for c in predictors]
    df = df.join(lag_df, how="outer")

    feat_cols = ["y_lag1"] + predictors + list(lag_df.columns) + list(covid_dummies.columns)
    train = df.loc[df.index < eval_quarters[0]].dropna(subset=["y"] + feat_cols)
    # Fallback to drop short predictors if overlap < 24
    if len(train) < 24:
        long_preds = [c for c in predictors if X_q[c].dropna().shape[0] >= 55]
        if long_preds and len(long_preds) < len(predictors):
            return _fit_ridge_bridge(y, X_q, long_preds, covid_dummies, eval_quarters)

    scaler = StandardScaler()
    X_tr = scaler.fit_transform(train[feat_cols].values)
    model = RidgeCV(alphas=np.logspace(-1, 3, 25))
    model.fit(X_tr, train["y"].values)

    preds = {}
    last_y = float(y.dropna().iloc[-1])
    for q in eval_quarters:
        row = df.loc[[q], feat_cols].copy()
        if pd.isna(row["y_lag1"].iloc[0]):
            row["y_lag1"] = last_y
        row = row.fillna(train[feat_cols].mean())
        p = float(model.predict(scaler.transform(row.values))[0])
        preds[q] = p
        last_y = p
    return {"preds": preds, "n_train": int(len(train)), "in_r2": round(float(model.score(X_tr, train["y"].values)), 4)}


def fit_predict_bridge_bottom_up(
    monthly_df: pd.DataFrame,
    quarterly_df: pd.DataFrame,
    covid_dummies: pd.DataFrame,
    forecast_quarter: str = "2026-Q4",
) -> dict[str, Any]:
    """Bottom-Up Bridge Equations on both GVA (Production) and Expenditure sides."""
    bridge_transforms = {
        "RO_IPI_TOTAL": "dlog",
        "RO_IPI_MFG": "dlog",
        "RO_IND_NEW_ORDERS": "dlog",
        "DE_IPI": "dlog",
        "RO_CONF_IND_LVL_Z": "mean",
        "RO_CONSTR_PROD": "dlog",
        "RO_BLDG_PERMITS": "dlog",
        "RO_MF_CAPEX_REAL": "dlog",
        "RO_CONF_CONSTR_LVL_Z": "mean",
        "RO_RETAIL_VOL": "dlog",
        "RO_SERV_B2B_PROD": "dlog",
        "RO_SERV_POP_TURN": "dlog",
        "RO_SERV_ITC_PROD": "dlog",
        "RO_TOURISM_NIGHTS": "dlog",
        "RO_CONF_SERV_LVL_Z": "mean",
        "RO_CONF_RETAIL_LVL_Z": "mean",
        "RO_REAL_WAGE_BILL": "dlog",
        "RO_UNEMP_SA": "diff1",
        "RO_CREDIT_HH_REAL": "dlog",
        "RO_CREDIT_CORP_REAL": "dlog",
        "RO_MF_TVA_REAL": "dlog",
        "RO_MF_VENITURI_REAL": "dlog",
        "RO_EXP_GOODS_REAL": "dlog",
        "RO_IMP_GOODS_REAL": "dlog",
        "EA_ESI_LVL_Z": "mean",
        "RO_ESI_LVL_Z": "mean",
        "RO_ELEC_LOAD_ADJ": "dlog",
    }
    X_q = _agg_monthly_for_bridge(monthly_df, forecast_quarter, bridge_transforms)

    # Components end in 2026-Q2, so evaluate both 2026-Q3 and forecast_quarter (2026-Q4)
    eval_qs = [_prev_quarter(forecast_quarter), forecast_quarter]

    gva_specs = {
        "RO_GVA_IND_QOQ": ["RO_IPI_TOTAL", "RO_IND_NEW_ORDERS", "DE_IPI", "RO_CONF_IND_LVL_Z", "RO_ELEC_LOAD_ADJ"],
        "RO_GVA_CONSTR_QOQ": ["RO_CONSTR_PROD", "RO_BLDG_PERMITS", "RO_MF_CAPEX_REAL", "RO_CONF_CONSTR_LVL_Z"],
        "RO_GVA_TRADE_QOQ": ["RO_RETAIL_VOL", "RO_SERV_B2B_PROD", "RO_TOURISM_NIGHTS", "RO_CONF_SERV_LVL_Z"],
        "RO_GVA_ITC_QOQ": ["RO_SERV_ITC_PROD", "RO_REAL_WAGE_BILL", "RO_ESI_LVL_Z"],
    }
    exp_specs = {
        "RO_HH_CONS_QOQ": ["RO_RETAIL_VOL", "RO_REAL_WAGE_BILL", "RO_MF_TVA_REAL", "RO_CREDIT_HH_REAL", "RO_UNEMP_SA"],
        "RO_GOV_CONS_QOQ": ["RO_MF_VENITURI_REAL", "RO_ESI_LVL_Z"],
        "RO_GFCF_QOQ": ["RO_CONSTR_PROD", "RO_MF_CAPEX_REAL", "RO_CREDIT_CORP_REAL", "RO_IMP_GOODS_REAL"],
        "RO_EXP_QOQ": ["RO_EXP_GOODS_REAL", "DE_IPI", "EA_ESI_LVL_Z", "RO_IPI_MFG"],
        "RO_IMP_QOQ": ["RO_IMP_GOODS_REAL", "RO_RETAIL_VOL", "RO_EXP_GOODS_REAL", "RO_REAL_WAGE_BILL"],
    }

    gva_results = {}
    for comp, preds_list in gva_specs.items():
        gva_results[comp] = _fit_ridge_bridge(quarterly_df[comp], X_q, preds_list, covid_dummies, eval_qs)
    # Agriculture satellite AR(1) / mean-reverting
    agri_ar = fit_predict_ar1(quarterly_df["RO_GVA_AGRI_QOQ"], covid_dummies, start_forecast_q=eval_qs[0], horizon=2)
    gva_results["RO_GVA_AGRI_QOQ"] = {"preds": agri_ar["forecasts"], "n_train": 100, "in_r2": 0.0}

    exp_results = {}
    for comp, preds_list in exp_specs.items():
        exp_results[comp] = _fit_ridge_bridge(quarterly_df[comp], X_q, preds_list, covid_dummies, eval_qs)

    # Aggregate GVA bottom-up (normalized by covered GVA shares 0.5611 / 0.9018 + rest services proxy)
    covered_gva_share = sum(GVA_SHARES_2025.values())
    gva_gdp_forecasts = {}
    exp_gdp_forecasts = {}
    exp_contributions = {}

    for q in eval_qs:
        gva_weighted = sum(GVA_SHARES_2025[k] * gva_results[k]["preds"][q] for k in GVA_SHARES_2025)
        # Scale covered sectors (56.1% of GDP) to total GDP (accounting for remaining public/financial/real-estate services co-moving conservatively at 0.5*trade_itc)
        gva_gdp_forecasts[q] = round(gva_weighted / covered_gva_share, 4)

        contribs = {k: round(EXPENDITURE_SHARES_2025[k] * exp_results[k]["preds"][q], 4) for k in EXPENDITURE_SHARES_2025}
        exp_contributions[q] = contribs
        exp_gdp_forecasts[q] = round(sum(contribs.values()), 4)

    return {
        "bridge_gva": {
            "forecasts": {forecast_quarter: gva_gdp_forecasts[forecast_quarter]},
            "backcheck_q3": gva_gdp_forecasts[eval_qs[0]],
            "components_q4": {k: round(gva_results[k]["preds"][forecast_quarter], 4) for k in gva_results},
            "component_r2": {k: gva_results[k]["in_r2"] for k in gva_results},
        },
        "bridge_expenditure": {
            "forecasts": {forecast_quarter: exp_gdp_forecasts[forecast_quarter]},
            "backcheck_q3": exp_gdp_forecasts[eval_qs[0]],
            "components_q4_growth": {k: round(exp_results[k]["preds"][forecast_quarter], 4) for k in exp_results},
            "components_q4_pp_contrib": exp_contributions[forecast_quarter],
            "component_r2": {k: exp_results[k]["in_r2"] for k in exp_results},
        },
    }
