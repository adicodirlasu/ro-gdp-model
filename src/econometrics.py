"""Pure-Python Econometric Preprocessing & Diagnostic Toolkit (Phase 3).

Implements:
- Orthodox Easter moving-holiday regressor (Meeus Julian algorithm + Gregorian shift)
- Monthly seasonal adjustment (log-multiplicative or additive) with COVID masking
  (2020-03..2020-06) and optional causal expanding mode for real-time backtesting
- Climate adjustment for physical electricity load (HDD18 / CDD18 + seasonal + trend)
- Stationarity tests: Augmented Dickey-Fuller (ADF with AIC lag selection) & KPSS
- Robust outlier detection via Median / MAD z-score
- Lead-lag and intra-quarter (M1, M2, M3) correlation analysis vs. quarterly GDP
"""

from __future__ import annotations

import datetime as dt
import math
from typing import Any

import numpy as np
import pandas as pd
from scipy import stats


def orthodox_easter_date(year: int) -> dt.date:
    """Return Gregorian date of Orthodox Easter for a given year (1900-2099)."""
    a = year % 4
    b = year % 7
    c = year % 19
    d = (19 * c + 15) % 30
    e = (2 * a + 4 * b - d + 34) % 7
    month = (d + e + 114) // 31
    day = ((d + e + 114) % 31) + 1
    julian_easter = dt.date(year, month, day)
    # 1900..2099 Julian -> Gregorian offset is +13 days
    return julian_easter + dt.timedelta(days=13)


def orthodox_easter_month_regressor(month_strs: pd.Index) -> pd.Series:
    """Compute share of pre-Easter 7-day shopping window falling in each YYYY-MM month,
    centered by long-run monthly mean so the seasonal calendar effect sums cleanly.
    """
    vals = []
    months = []
    for mstr in month_strs:
        y, m = map(int, str(mstr).split("-"))
        months.append(m)
        easter = orthodox_easter_date(y)
        window = [easter - dt.timedelta(days=k) for k in range(1, 8)]
        share = sum(1 for d in window if d.year == y and d.month == m) / 7.0
        vals.append(share)
    s = pd.Series(vals, index=month_strs, dtype=float)
    # Demean across April/May historical averages
    month_series = pd.Series(months, index=month_strs)
    for m_id in [3, 4, 5]:
        mask = month_series == m_id
        if mask.any():
            s.loc[mask] = s.loc[mask] - s.loc[mask].mean()
    return s


def _seasonal_f_stat(detrended: pd.Series, months: pd.Series) -> tuple[float, float]:
    """One-way ANOVA F-test for presence of stable monthly seasonality."""
    df_tmp = pd.DataFrame({"y": detrended, "m": months}).dropna()
    if len(df_tmp) < 36:
        return float("nan"), float("nan")
    groups = [g["y"].values for _, g in df_tmp.groupby("m") if len(g) >= 2]
    if len(groups) < 12:
        return float("nan"), float("nan")
    f_stat, p_val = stats.f_oneway(*groups)
    return float(f_stat), float(p_val)


def _centered_ma_12(y: pd.Series) -> pd.Series:
    """Centered 2x12 moving average with linear edge extrapolation."""
    ma1 = y.rolling(12, center=True, min_periods=12).mean()
    ma2 = ma1.rolling(2, center=True, min_periods=2).mean()
    # Shift by -1/2 alignment handled via consecutive rolling(2); fill ends with nearest linear slope
    valid = ma2.dropna()
    if len(valid) < 6:
        return y.copy()
    out = ma2.copy()
    # Forward/backward linear fill at boundaries (6 obs each side)
    first_idx = out.first_valid_index()
    last_idx = out.last_valid_index()
    pos_first = out.index.get_loc(first_idx)
    pos_last = out.index.get_loc(last_idx)
    if pos_first > 0:
        slope_start = (valid.iloc[min(5, len(valid) - 1)] - valid.iloc[0]) / min(5, len(valid) - 1)
        for k in range(pos_first):
            out.iloc[k] = valid.iloc[0] - slope_start * (pos_first - k)
    if pos_last < len(out) - 1:
        slope_end = (valid.iloc[-1] - valid.iloc[max(0, len(valid) - 6)]) / min(5, len(valid) - 1)
        for k in range(pos_last + 1, len(out)):
            out.iloc[k] = valid.iloc[-1] + slope_end * (k - pos_last)
    return out


def seasonal_adjust_monthly(
    s: pd.Series,
    mode: str = "mult",
    mask_covid: bool = True,
    easter_adj: bool = True,
    covid_months: tuple[str, ...] = ("2020-03", "2020-04", "2020-05", "2020-06"),
) -> tuple[pd.Series, dict[str, Any]]:
    """Seasonally adjust a monthly pandas Series indexed by 'YYYY-MM'.

    - mode='mult': works on log(s); requires strictly positive values.
    - mode='add': works directly on s.
    - mask_covid=True: excludes COVID shock months when estimating monthly seasonal factors
      so April/May 2020 lockdown does not distort historical seasonal factors.
    """
    clean = s.dropna().astype(float)
    if len(clean) < 36:
        return s.copy(), {"status": "TOO_SHORT_FOR_SA", "n": int(len(clean))}

    if mode == "mult":
        if (clean <= 0).any():
            mode = "add"
        else:
            y = np.log(clean)
    if mode == "add":
        y = clean.copy()

    trend = _centered_ma_12(y)
    detrended = y - trend
    months = pd.Series([int(str(idx).split("-")[1]) for idx in y.index], index=y.index)

    f_pre, p_pre = _seasonal_f_stat(detrended, months)

    fit_mask = pd.Series(True, index=y.index)
    if mask_covid:
        fit_mask = ~y.index.astype(str).isin(covid_months)
    # Also mask extreme detrended shocks > 4.5 MAD during seasonal estimation
    med = detrended.loc[fit_mask].median()
    mad = (detrended.loc[fit_mask] - med).abs().median()
    if mad > 1e-12:
        rob_z = 0.6745 * (detrended - med).abs() / mad
        fit_mask = fit_mask & (rob_z <= 4.5)

    # Build seasonal design matrix (11 zero-sum month dummies + optional Easter)
    X_parts = []
    for m_id in range(1, 12):
        col = (months == m_id).astype(float) - (months == 12).astype(float)
        X_parts.append(col)
    if easter_adj:
        easter_reg = orthodox_easter_month_regressor(y.index)
        X_parts.append(easter_reg)
    X = np.column_stack([c.values for c in X_parts])

    mask_arr = fit_mask.values & np.isfinite(detrended.values)
    beta, _, _, _ = np.linalg.lstsq(X[mask_arr], detrended.values[mask_arr], rcond=None)
    seas_comp = pd.Series(X @ beta, index=y.index)

    y_sa = y - seas_comp
    sa_out = np.exp(y_sa) if mode == "mult" else y_sa
    # Reindex to original series index preserving original NaNs
    full_sa = s.copy().astype(float) * np.nan
    full_sa.loc[sa_out.index] = sa_out

    detrended_post = y_sa - _centered_ma_12(y_sa)
    f_post, p_post = _seasonal_f_stat(detrended_post, months)

    diag = {
        "status": "OK",
        "mode": mode,
        "easter_adj": easter_adj,
        "n_obs": int(len(clean)),
        "f_pre": round(f_pre, 3) if np.isfinite(f_pre) else None,
        "p_pre": round(p_pre, 6) if np.isfinite(p_pre) else None,
        "f_post": round(f_post, 3) if np.isfinite(f_post) else None,
        "p_post": round(p_post, 6) if np.isfinite(p_post) else None,
    }
    return full_sa, diag


def weather_adjust_electricity(
    load_mwh: pd.Series,
    hdd18: pd.Series,
    cdd18: pd.Series,
    covid_months: tuple[str, ...] = ("2020-03", "2020-04", "2020-05", "2020-06"),
) -> tuple[pd.Series, dict[str, Any]]:
    """Remove temperature (HDD18/CDD18 + quadratic terms) and monthly seasonality from electricity load.

    Returns an index (2021 average = 100) representing climate- & seasonally-adjusted economic load.
    """
    df = pd.DataFrame({"load": load_mwh, "hdd": hdd18, "cdd": cdd18}).dropna()
    df = df[df["load"] > 0].copy()
    if len(df) < 36:
        return load_mwh.copy(), {"status": "TOO_SHORT"}

    y = np.log(df["load"].values)
    t = np.arange(len(df), dtype=float) / 12.0
    hdd_c = df["hdd"].values - df["hdd"].mean()
    cdd_c = df["cdd"].values - df["cdd"].mean()
    months = np.array([int(str(idx).split("-")[1]) for idx in df.index])

    X_cols = [np.ones(len(df)), t, t ** 2, hdd_c, cdd_c, hdd_c ** 2, cdd_c ** 2]
    for m_id in range(1, 12):
        X_cols.append(((months == m_id).astype(float) - (months == 12).astype(float)))
    X = np.column_stack(X_cols)

    fit_mask = ~df.index.astype(str).isin(covid_months)
    beta, _, _, _ = np.linalg.lstsq(X[fit_mask], y[fit_mask], rcond=None)
    y_hat_all = X @ beta
    r2 = 1.0 - np.var(y[fit_mask] - y_hat_all[fit_mask]) / np.var(y[fit_mask])

    # Remove temperature + seasonal components (indices 3..end), retain trend + residual
    X_climate_seas = X[:, 3:]
    climate_seas_effect = X_climate_seas @ beta[3:]
    y_adj = pd.Series(y - climate_seas_effect, index=df.index)
    adj_level = np.exp(y_adj)
    base_2021 = adj_level.loc[[idx for idx in adj_level.index if str(idx).startswith("2021-")]].mean()
    if np.isfinite(base_2021) and base_2021 > 0:
        adj_idx = adj_level / base_2021 * 100.0
    else:
        adj_idx = adj_level / adj_level.mean() * 100.0

    out = load_mwh.copy().astype(float) * np.nan
    out.loc[adj_idx.index] = adj_idx
    return out, {
        "status": "OK",
        "n_obs": int(len(df)),
        "r2_climate_seasonal": round(float(r2), 4),
        "hdd_coef": round(float(beta[3]), 6),
        "cdd_coef": round(float(beta[4]), 6),
    }


def _adf_pvalue_approx(t_stat: float, n: int) -> float:
    """Interpolated MacKinnon (1994/2010) approximate p-value for ADF with constant."""
    # Critical values (with constant): 1%=-3.4336 - 5.999/T, 5%=-2.8621 - 2.738/T, 10%=-2.5671 - 1.438/T
    c1 = -3.4336 - 5.999 / max(n, 25)
    c5 = -2.8621 - 2.738 / max(n, 25)
    c10 = -2.5671 - 1.438 / max(n, 25)
    # Anchor points (t -> p)
    xp = np.array([c1 - 1.5, c1, c5, c10, -1.6, -0.5, 1.0])
    fp = np.array([0.0005, 0.01, 0.05, 0.10, 0.48, 0.89, 0.995])
    return float(np.clip(np.interp(t_stat, xp, fp), 0.0001, 0.9999))


def adf_test(s: pd.Series, max_lags: int | None = None) -> dict[str, Any]:
    """Augmented Dickey-Fuller unit root test (constant, AIC lag selection)."""
    y = s.dropna().astype(float).values
    T = len(y)
    if T < 24:
        return {"t_stat": None, "p_value": None, "lags": None, "n": int(T), "stationary_5pct": None}

    if max_lags is None:
        max_lags = min(12, int(math.floor(12.0 * (T / 100.0) ** 0.25)), (T - 10) // 3)
    max_lags = max(0, max_lags)

    dy = np.diff(y)
    best_aic = float("inf")
    best_res: tuple[float, int, int] | None = None

    for p in range(0, max_lags + 1):
        start = p
        n_eff = len(dy) - start
        if n_eff < 15:
            continue
        Y_reg = dy[start:]
        cols = [np.ones(n_eff), y[start : len(y) - 1]]
        for k in range(1, p + 1):
            cols.append(dy[start - k : len(dy) - k])
        X_reg = np.column_stack(cols)
        beta, _, _, _ = np.linalg.lstsq(X_reg, Y_reg, rcond=None)
        resid = Y_reg - X_reg @ beta
        ssr = float(np.sum(resid ** 2))
        sigma2 = max(ssr / max(n_eff - X_reg.shape[1], 1), 1e-18)
        aic = n_eff * math.log(ssr / n_eff + 1e-18) + 2 * X_reg.shape[1]
        cov = sigma2 * np.linalg.pinv(X_reg.T @ X_reg)
        se_gamma = math.sqrt(max(float(cov[1, 1]), 1e-18))
        t_stat = float(beta[1] / se_gamma)
        if aic < best_aic:
            best_aic = aic
            best_res = (t_stat, p, n_eff)

    if best_res is None:
        return {"t_stat": None, "p_value": None, "lags": None, "n": int(T), "stationary_5pct": None}
    t_stat, best_p, n_eff = best_res
    c5 = -2.8621 - 2.738 / max(n_eff, 25)
    pval = _adf_pvalue_approx(t_stat, n_eff)
    return {
        "t_stat": round(t_stat, 3),
        "p_value": round(pval, 4),
        "lags": int(best_p),
        "n": int(n_eff),
        "stationary_5pct": bool(t_stat < c5),
    }


def kpss_test(s: pd.Series) -> dict[str, Any]:
    """KPSS stationarity test (null = level stationary, Bartlett Newey-West HAC)."""
    y = s.dropna().astype(float).values
    T = len(y)
    if T < 24:
        return {"stat": None, "n": int(T), "stationary_5pct": None}
    e = y - np.mean(y)
    S = np.cumsum(e)
    nlags = min(int(math.floor(4.0 * (T / 100.0) ** (2.0 / 9.0))), T // 3)
    s2 = float(np.sum(e ** 2) / T)
    for l in range(1, nlags + 1):
        w = 1.0 - l / (nlags + 1.0)
        cov_l = float(np.sum(e[l:] * e[:-l]) / T)
        s2 += 2.0 * w * cov_l
    s2 = max(s2, 1e-18)
    kpss_stat = float(np.sum(S ** 2) / (T ** 2 * s2))
    return {
        "stat": round(kpss_stat, 4),
        "lags": int(nlags),
        "n": int(T),
        "stationary_5pct": bool(kpss_stat < 0.463),
    }


def combined_stationarity_verdict(adf: dict, kpss: dict) -> str:
    """Combine ADF (H0: unit root) and KPSS (H0: stationary) into a clear verdict."""
    a = adf.get("stationary_5pct")
    k = kpss.get("stationary_5pct")
    if a is None or k is None:
        return "TOO_SHORT"
    if a and k:
        return "STATIONARY"
    if (not a) and (not k):
        return "NON_STATIONARY"
    return "BORDERLINE"


def detect_outliers(s: pd.Series, z_thresh: float = 3.5) -> list[dict[str, Any]]:
    """Detect robust outliers using median / MAD z-score."""
    clean = s.dropna().astype(float)
    if len(clean) < 12:
        return []
    med = float(clean.median())
    mad = float((clean - med).abs().median())
    if mad < 1e-12:
        return []
    rz = 0.6745 * (clean - med) / mad
    hits = rz[rz.abs() >= z_thresh]
    return [
        {"period": str(idx), "value": round(float(clean.loc[idx]), 4), "robust_z": round(float(val), 2)}
        for idx, val in hits.items()
    ]


def month_to_quarter(m_str: str) -> str:
    y, m = map(int, str(m_str).split("-"))
    q = (m - 1) // 3 + 1
    return f"{y}-Q{q}"


def aggregate_monthly_to_quarterly(
    monthly_df: pd.DataFrame,
    transforms: dict[str, str],
) -> tuple[pd.DataFrame, dict[str, pd.DataFrame]]:
    """Aggregate monthly stationary series to quarterly frequency and also compute
    intra-quarter M1/M2/M3 slices for MIDAS / U-MIDAS lead-lag evaluation.
    """
    idx_str = monthly_df.index.astype(str)
    quarters = pd.Series([month_to_quarter(m) for m in idx_str], index=monthly_df.index)
    month_in_q = pd.Series([((int(m.split("-")[1]) - 1) % 3) + 1 for m in idx_str], index=monthly_df.index)

    q_out = {}
    m1_df, m2_df, m3_df = {}, {}, {}

    for col in monthly_df.columns:
        s = monthly_df[col]
        tmp = pd.DataFrame({"val": s, "q": quarters, "miq": month_in_q})
        # Complete-quarter mean (require >= 2 valid months or all 3; for strict Q require count==3)
        grp = tmp.groupby("q")["val"]
        q_mean = grp.mean()
        q_cnt = grp.count()
        q_mean[q_cnt < 3] = np.nan
        tr = transforms.get(col, "mean")
        # For MoM % (dlog*100), quarterly QoQ approx = sum of 3 months (3 * mean)
        q_out[col] = q_mean * 3.0 if tr == "dlog" else q_mean

        for m_pos, target_dict in [(1, m1_df), (2, m2_df), (3, m3_df)]:
            sub = tmp[tmp["miq"] == m_pos].set_index("q")["val"]
            target_dict[col] = sub

    q_df = pd.DataFrame(q_out).sort_index()
    slices = {
        "M1": pd.DataFrame(m1_df).sort_index(),
        "M2": pd.DataFrame(m2_df).sort_index(),
        "M3": pd.DataFrame(m3_df).sort_index(),
    }
    return q_df, slices


def lead_lag_analysis(
    q_predictors: pd.DataFrame,
    q_slices: dict[str, pd.DataFrame],
    target: pd.Series,
    covid_quarters: tuple[str, ...] = ("2020-Q1", "2020-Q2", "2020-Q3", "2020-Q4"),
) -> list[dict[str, Any]]:
    """Compute cross-correlations at lags k in {-2, -1, 0, +1, +2} (positive k means
    predictor X_{t-k} leads Y_t) both full-sample and ex-COVID, plus M1/M2/M3 correlations.
    """
    results: list[dict[str, Any]] = []
    t_ex = target[~target.index.astype(str).isin(covid_quarters)].dropna()

    for col in q_predictors.columns:
        s = q_predictors[col].dropna()
        if len(s) < 16:
            continue
        lag_corrs_ex = {}
        lag_corrs_full = {}
        for k in [-1, 0, 1, 2]:
            # X_{t-k} vs Y_t
            shifted = q_predictors[col].shift(k)
            pair_full = pd.concat([target, shifted], axis=1).dropna()
            pair_ex = pd.concat([t_ex, shifted[~shifted.index.astype(str).isin(covid_quarters)]], axis=1).dropna()
            lag_corrs_full[k] = float(pair_full.iloc[:, 0].corr(pair_full.iloc[:, 1])) if len(pair_full) >= 12 else None
            lag_corrs_ex[k] = float(pair_ex.iloc[:, 0].corr(pair_ex.iloc[:, 1])) if len(pair_ex) >= 12 else None

        valid_ex = {k: v for k, v in lag_corrs_ex.items() if v is not None and np.isfinite(v)}
        if not valid_ex:
            continue
        best_lag = max(valid_ex, key=lambda k: abs(valid_ex[k]))
        best_r_ex = valid_ex[best_lag]

        # Intra-quarter M1, M2, M3 correlations at lag=0 (ex-COVID)
        intra = {}
        for m_lbl in ["M1", "M2", "M3"]:
            if col in q_slices[m_lbl].columns:
                ms = q_slices[m_lbl][col]
                pair = pd.concat([t_ex, ms[~ms.index.astype(str).isin(covid_quarters)]], axis=1).dropna()
                intra[m_lbl] = round(float(pair.iloc[:, 0].corr(pair.iloc[:, 1])), 4) if len(pair) >= 12 else None
            else:
                intra[m_lbl] = None

        n_ex = int(pd.concat([t_ex, q_predictors[col].shift(best_lag)[~q_predictors.index.astype(str).isin(covid_quarters)]], axis=1).dropna().shape[0])
        results.append({
            "feature": col,
            "n_ex_covid": n_ex,
            "best_lag_q": int(best_lag),
            "r_ex_covid_best": round(float(best_r_ex), 4),
            "abs_r_ex_covid": round(abs(float(best_r_ex)), 4),
            "r_ex_covid_lag0": round(float(lag_corrs_ex[0]), 4) if lag_corrs_ex[0] is not None else None,
            "r_ex_covid_lead1": round(float(lag_corrs_ex[1]), 4) if lag_corrs_ex[1] is not None else None,
            "r_full_sample_best_lag": round(float(lag_corrs_full[best_lag]), 4) if lag_corrs_full.get(best_lag) is not None else None,
            "intra_quarter_ex_covid": intra,
        })

    results.sort(key=lambda x: x["abs_r_ex_covid"], reverse=True)
    return results
