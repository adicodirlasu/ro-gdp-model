"""Iteration 2 (Core Nowcasting): Dynamic Factor Model (EM + Kalman Filter/Smoother)
with native ragged-edge handling and incremental News Decomposition.
"""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
from sklearn.linear_model import RidgeCV
from sklearn.preprocessing import StandardScaler

DEFAULT_DFM_PANEL = [
    # Hard
    "RO_IPI_TOTAL", "RO_IPI_MFG", "RO_RETAIL_VOL", "RO_CONSTR_PROD",
    "RO_SERV_B2B_PROD", "RO_SERV_POP_TURN", "RO_IND_NEW_ORDERS",
    "RO_EXP_GOODS_REAL", "RO_IMP_GOODS_REAL", "RO_ELEC_LOAD_ADJ", "RO_CAR_REG_NEW",
    # Soft (including short BCR PMI!)
    "RO_ESI_LVL_Z", "RO_CONF_IND_LVL_Z", "RO_CONF_SERV_LVL_Z",
    "RO_CONF_RETAIL_LVL_Z", "RO_CONF_CONSTR_LVL_Z", "RO_CONF_CONS_LVL_Z",
    "RO_EEI_LVL_Z", "RO_BCR_PMI_LVL_Z",
    # Labor & Prices
    "RO_REAL_WAGE_BILL", "RO_EMPLOYEES", "RO_UNEMP_SA", "RO_CPI_MOM",
    # Monetary & Fiscal
    "RO_M1_REAL", "RO_CREDIT_TOTAL_REAL", "RO_MF_TVA_REAL", "RO_FCI_COMPOSITE",
    # External
    "DE_IPI", "EA20_IPI", "DE_IFO_CLIMATE_LVL_Z", "EA_ESI_LVL_Z", "DE_PMI_MFG_LVL_Z",
]

NEWS_BLOCK_MAP = {
    "RO_ESI_LVL_Z": "RO_Soft_ECFIN",
    "RO_CONF_IND_LVL_Z": "RO_Soft_ECFIN",
    "RO_CONF_SERV_LVL_Z": "RO_Soft_ECFIN",
    "RO_CONF_RETAIL_LVL_Z": "RO_Soft_ECFIN",
    "RO_CONF_CONSTR_LVL_Z": "RO_Soft_ECFIN",
    "RO_CONF_CONS_LVL_Z": "RO_Soft_ECFIN",
    "RO_EEI_LVL_Z": "RO_Soft_ECFIN",
    "RO_BCR_PMI_LVL_Z": "RO_BCR_PMI",
    "DE_IFO_CLIMATE_LVL_Z": "External_Soft",
    "EA_ESI_LVL_Z": "External_Soft",
    "DE_PMI_MFG_LVL_Z": "External_Soft",
    "RO_CAR_REG_NEW": "RO_Hard_Auto_Elec",
    "RO_ELEC_LOAD_ADJ": "RO_Hard_Auto_Elec",
    "RO_FCI_COMPOSITE": "RO_Financial",
}


class DynamicFactorEM:
    """Linear Gaussian State-Space DFM estimated via EM + Kalman Filter/RTS Smoother."""

    def __init__(self, n_factors: int = 3, max_iter: int = 40, tol: float = 1e-4):
        self.r = n_factors
        self.max_iter = max_iter
        self.tol = tol
        self.means_: np.ndarray | None = None
        self.stds_: np.ndarray | None = None
        self.Lambda_: np.ndarray | None = None
        self.R_: np.ndarray | None = None
        self.A_: np.ndarray | None = None
        self.Q_: np.ndarray | None = None
        self.f0_: np.ndarray | None = None
        self.P0_: np.ndarray | None = None

    def _standardize(self, X: np.ndarray, fit: bool, mask_rows: np.ndarray | None = None) -> np.ndarray:
        if fit:
            ref = X[mask_rows] if mask_rows is not None else X
            self.means_ = np.nanmean(ref, axis=0)
            self.stds_ = np.nanstd(ref, axis=0)
            self.stds_ = np.where((~np.isfinite(self.stds_)) | (self.stds_ < 1e-8), 1.0, self.stds_)
            self.means_ = np.where(~np.isfinite(self.means_), 0.0, self.means_)
        Z = (X - self.means_) / self.stds_
        return np.clip(Z, -6.0, 6.0)

    def _init_params(self, Z: np.ndarray) -> None:
        T, N = Z.shape
        Z_imp = np.where(np.isnan(Z), 0.0, Z)
        # SVD initialization for factor loadings
        U, S, Vt = np.linalg.svd(Z_imp, full_matrices=False)
        r = self.r
        F0 = U[:, :r] * np.sqrt(T)
        self.Lambda_ = (Vt[:r, :].T * (S[:r] / np.sqrt(T)))
        resid = Z_imp - F0 @ self.Lambda_.T
        var_e = np.nanvar(np.where(np.isnan(Z), np.nan, resid), axis=0)
        var_e = np.where((~np.isfinite(var_e)) | (var_e < 0.05), 0.5, var_e)
        self.R_ = np.diag(var_e)

        # VAR(1) initialization on F0
        Ft = F0[1:]
        Fl = F0[:-1]
        A_T = np.linalg.lstsq(Fl, Ft, rcond=None)[0]
        self.A_ = A_T.T
        # Enforce stationarity of A
        eigvals = np.linalg.eigvals(self.A_)
        max_eig = np.max(np.abs(eigvals))
        if max_eig >= 0.96:
            self.A_ = self.A_ * (0.94 / max_eig)
        u = Ft - Fl @ self.A_.T
        Q = (u.T @ u) / max(len(u) - r, 1) + 1e-4 * np.eye(r)
        self.Q_ = 0.5 * (Q + Q.T)
        self.f0_ = np.zeros(r)
        self.P0_ = np.eye(r)

    def _kalman_filter_smoother(self, Z: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray, float]:
        T, N = Z.shape
        r = self.r
        f_pred = np.zeros((T, r))
        P_pred = np.zeros((T, r, r))
        f_filt = np.zeros((T, r))
        P_filt = np.zeros((T, r, r))
        loglik = 0.0

        f_cur = self.f0_.copy()
        P_cur = self.P0_.copy()

        for t in range(T):
            if t > 0:
                f_cur = self.A_ @ f_filt[t - 1]
                P_cur = self.A_ @ P_filt[t - 1] @ self.A_.T + self.Q_
            P_cur = 0.5 * (P_cur + P_cur.T) + 1e-6 * np.eye(r)
            f_pred[t] = f_cur
            P_pred[t] = P_cur

            obs_mask = ~np.isnan(Z[t])
            if not np.any(obs_mask):
                f_filt[t] = f_cur
                P_filt[t] = P_cur
                continue

            z_o = Z[t, obs_mask]
            H_o = self.Lambda_[obs_mask, :]
            R_o = self.R_[np.ix_(obs_mask, obs_mask)]

            v = z_o - H_o @ f_cur
            S = H_o @ P_cur @ H_o.T + R_o
            S = 0.5 * (S + S.T) + 1e-6 * np.eye(len(z_o))
            try:
                S_inv_H = np.linalg.solve(S, H_o)
                K = P_cur @ S_inv_H.T
                S_inv_v = np.linalg.solve(S, v)
                sign, logdet = np.linalg.slogdet(S)
                if sign > 0:
                    loglik += -0.5 * (len(z_o) * np.log(2 * np.pi) + logdet + float(v @ S_inv_v))
            except np.linalg.LinAlgError:
                K = P_cur @ H_o.T @ np.linalg.pinv(S)

            f_upd = f_cur + K @ v
            IKH = np.eye(r) - K @ H_o
            P_upd = IKH @ P_cur @ IKH.T + K @ R_o @ K.T
            P_upd = 0.5 * (P_upd + P_upd.T)
            f_filt[t] = f_upd
            P_filt[t] = P_upd

        # RTS Smoother
        f_smooth = f_filt.copy()
        P_smooth = P_filt.copy()
        P_lag_smooth = np.zeros((T, r, r))  # Cov(f_t, f_{t-1} | T)
        J_mats = np.zeros((T, r, r))

        for t in range(T - 2, -1, -1):
            P_p = P_pred[t + 1] + 1e-6 * np.eye(r)
            J = P_filt[t] @ self.A_.T @ np.linalg.pinv(P_p)
            J_mats[t] = J
            f_smooth[t] = f_filt[t] + J @ (f_smooth[t + 1] - f_pred[t + 1])
            P_smooth[t] = P_filt[t] + J @ (P_smooth[t + 1] - P_pred[t + 1]) @ J.T
            P_smooth[t] = 0.5 * (P_smooth[t] + P_smooth[t].T)

        for t in range(1, T):
            P_lag_smooth[t] = P_smooth[t] @ J_mats[t - 1].T

        return f_smooth, P_smooth, P_lag_smooth, loglik

    def fit(self, df_monthly: pd.DataFrame, covid_months: tuple[str, ...] = ("2020-03", "2020-04", "2020-05", "2020-06")) -> "DynamicFactorEM":
        X = df_monthly.values.astype(float)
        fit_mask = ~df_monthly.index.astype(str).isin(covid_months)
        Z = self._standardize(X, fit=True, mask_rows=fit_mask)
        # Mask COVID shocks in factor estimation by setting extreme lockdown obs to NaN during EM
        Z_em = Z.copy()
        Z_em[~fit_mask] = np.nan

        self._init_params(Z_em)
        T, N = Z_em.shape
        r = self.r
        prev_ll = -np.inf

        for _ in range(self.max_iter):
            f_s, P_s, P_lag, ll = self._kalman_filter_smoother(Z_em)
            if abs(ll - prev_ll) < self.tol * max(abs(prev_ll), 1.0):
                break
            prev_ll = ll

            # M-step for A and Q
            E_ff_curr = np.zeros((r, r))
            E_ff_prev = np.zeros((r, r))
            E_ff_cross = np.zeros((r, r))
            for t in range(1, T):
                E_ff_curr += P_s[t] + np.outer(f_s[t], f_s[t])
                E_ff_prev += P_s[t - 1] + np.outer(f_s[t - 1], f_s[t - 1])
                E_ff_cross += P_lag[t] + np.outer(f_s[t], f_s[t - 1])

            A_new = E_ff_cross @ np.linalg.pinv(E_ff_prev + 1e-4 * np.eye(r))
            eigvals = np.linalg.eigvals(A_new)
            max_eig = np.max(np.abs(eigvals))
            if max_eig >= 0.97:
                A_new = A_new * (0.95 / max_eig)
            Q_new = (E_ff_curr - A_new @ E_ff_cross.T) / max(T - 1, 1)
            Q_new = 0.5 * (Q_new + Q_new.T) + 1e-4 * np.eye(r)

            # M-step for Lambda and diag(R)
            Lambda_new = self.Lambda_.copy()
            diag_r = np.diag(self.R_).copy()
            for i in range(N):
                obs_t = np.where(~np.isnan(Z_em[:, i]))[0]
                if len(obs_t) < 6:
                    continue
                S_ff = np.zeros((r, r))
                S_zf = np.zeros(r)
                for t in obs_t:
                    S_ff += P_s[t] + np.outer(f_s[t], f_s[t])
                    S_zf += Z_em[t, i] * f_s[t]
                lam_i = np.linalg.solve(S_ff + 1e-3 * np.eye(r), S_zf)
                Lambda_new[i, :] = lam_i

                err_var = 0.0
                for t in obs_t:
                    E_f2 = P_s[t] + np.outer(f_s[t], f_s[t])
                    err_var += Z_em[t, i] ** 2 - 2.0 * Z_em[t, i] * (lam_i @ f_s[t]) + float(lam_i @ E_f2 @ lam_i)
                diag_r[i] = max(err_var / len(obs_t), 0.03)

            self.A_ = A_new
            self.Q_ = Q_new
            self.Lambda_ = Lambda_new
            self.R_ = np.diag(diag_r)
            self.f0_ = f_s[0]
            self.P0_ = P_s[0] + 1e-4 * np.eye(r)

        return self

    def smooth_factors(self, df_monthly: pd.DataFrame) -> pd.DataFrame:
        """Run Kalman filter + smoother with fixed parameters on any ragged-edge dataframe."""
        Z = self._standardize(df_monthly.values.astype(float), fit=False)
        f_s, _, _, _ = self._kalman_filter_smoother(Z)
        cols = [f"DFM_F{k + 1}" for k in range(self.r)]
        return pd.DataFrame(f_s, index=df_monthly.index, columns=cols)


def fit_predict_dfm(
    monthly_df: pd.DataFrame,
    target_q: pd.Series,
    covid_dummies: pd.DataFrame,
    forecast_quarter: str = "2026-Q4",
    train_end_q: str = "2026-Q3",
    panel_cols: list[str] | None = None,
) -> dict[str, Any]:
    """Fit Block-DFM on monthly panel, project through 2026-12, forecast GDP,
    and compute incremental News Decomposition between 2026-09 and 2026-11.
    """
    cols = [c for c in (panel_cols or DEFAULT_DFM_PANEL) if c in monthly_df.columns]
    # Extend monthly index through the 3rd month of forecast_quarter (2026-12)
    y_f, q_f = map(int, forecast_quarter.split("-Q"))
    end_m = f"{y_f}-{q_f * 3:02d}"
    sub_m = monthly_df[cols].copy()
    if end_m not in sub_m.index:
        sub_m.loc[end_m] = np.nan
    sub_m = sub_m.sort_index()

    dfm = DynamicFactorEM(n_factors=3, max_iter=35)
    dfm.fit(sub_m)

    def _predict_from_monthly_slice(m_slice: pd.DataFrame) -> tuple[dict[str, float], pd.DataFrame, RidgeCV, StandardScaler, list[str]]:
        factors_m = dfm.smooth_factors(m_slice)
        factors_m["_q"] = [f"{str(i).split('-')[0]}-Q{(int(str(i).split('-')[1]) - 1)//3 + 1}" for i in factors_m.index]
        # Quarterly mean of smoothed monthly factors
        factors_q = factors_m.groupby("_q").mean()
        # Lag1 factor
        f_lag = factors_q.shift(1)
        f_lag.columns = [f"{c}_LAG1" for c in factors_q.columns]

        df_reg = pd.DataFrame({"y": target_q}).join(factors_q, how="outer").join(f_lag, how="outer").join(covid_dummies, how="left")
        for cc in covid_dummies.columns:
            df_reg[cc] = df_reg[cc].fillna(0.0)
        df_reg["y_lag1"] = df_reg["y"].shift(1)

        f_names = ["y_lag1"] + list(factors_q.columns) + list(f_lag.columns) + list(covid_dummies.columns)
        train = df_reg.loc[df_reg.index <= train_end_q].dropna(subset=["y"] + f_names)
        scaler = StandardScaler()
        X_tr = scaler.fit_transform(train[f_names].values)
        reg = RidgeCV(alphas=np.logspace(-1, 2.5, 25))
        reg.fit(X_tr, train["y"].values)

        row = df_reg.loc[[forecast_quarter], f_names]
        pred_q4 = float(reg.predict(scaler.transform(row.values))[0])
        return {forecast_quarter: round(pred_q4, 4)}, factors_q, reg, scaler, f_names

    # Full forecast (through 2026-11 actuals + 2026-12 Kalman forecast)
    preds_now, factors_q, reg, scaler, f_names = _predict_from_monthly_slice(sub_m)

    # Also forecast T+1 (2027-Q1) via Kalman state extrapolation (3 months forward)
    # Append 2027-01..2027-03 as NaN
    y_next, q_next = (y_f + 1, 1) if q_f == 4 else (y_f, q_f + 1)
    q_next_str = f"{y_next}-Q{q_next}"
    sub_m_ext = sub_m.copy()
    for mm in range((q_next - 1) * 3 + 1, q_next * 3 + 1):
        sub_m_ext.loc[f"{y_next}-{mm:02d}"] = np.nan
    sub_m_ext = sub_m_ext.sort_index()
    f_ext_m = dfm.smooth_factors(sub_m_ext)
    f_ext_m["_q"] = [f"{str(i).split('-')[0]}-Q{(int(str(i).split('-')[1]) - 1)//3 + 1}" for i in f_ext_m.index]
    f_ext_q = f_ext_m.groupby("_q").mean()
    row_next = {}
    row_next["y_lag1"] = preds_now[forecast_quarter]
    for c in [f"DFM_F{k+1}" for k in range(3)]:
        row_next[c] = float(f_ext_q.loc[q_next_str, c])
        row_next[f"{c}_LAG1"] = float(f_ext_q.loc[forecast_quarter, c])
    for cc in covid_dummies.columns:
        row_next[cc] = 0.0
    x_next = np.array([[row_next[k] for k in f_names]])
    pred_next = float(reg.predict(scaler.transform(x_next))[0])
    preds_now[q_next_str] = round(pred_next, 4)

    # News Decomposition for 2026-Q4: baseline at 2026-09 -> add 2026-10 & 2026-11 sequentially by block
    m_base = sub_m.copy()
    m_base.loc[m_base.index > "2026-09"] = np.nan
    base_pred = _predict_from_monthly_slice(m_base)[0][forecast_quarter]

    # Sequential addition of newly observed groups in 2026-10 & 2026-11
    groups_order = ["RO_Soft_ECFIN", "RO_BCR_PMI", "External_Soft", "RO_Hard_Auto_Elec", "RO_Financial", "Other_External"]
    news_rows = []
    cur_slice = m_base.copy()
    prev_pred = base_pred
    for grp in groups_order:
        added_cols = []
        for c in cols:
            c_grp = NEWS_BLOCK_MAP.get(c, "Other_External")
            if c_grp == grp:
                for m_new in ["2026-10", "2026-11"]:
                    if m_new in sub_m.index and pd.notna(sub_m.loc[m_new, c]):
                        cur_slice.loc[m_new, c] = sub_m.loc[m_new, c]
                        added_cols.append(f"{c}@{m_new}")
        if not added_cols:
            continue
        new_pred = _predict_from_monthly_slice(cur_slice)[0][forecast_quarter]
        delta = round(new_pred - prev_pred, 4)
        news_rows.append({
            "news_block": grp,
            "indicators_updated_count": len(added_cols),
            "sample_indicators": ", ".join(added_cols[:4]),
            "nowcast_before": round(prev_pred, 4),
            "nowcast_after": round(new_pred, 4),
            "impact_pp": delta,
        })
        prev_pred = new_pred

    return {
        "model": "Block-DFM_EM_Kalman",
        "n_monthly_series": len(cols),
        "n_factors": 3,
        "forecasts": preds_now,
        "news_decomposition_2026Q4": {
            "baseline_at_2026_09": round(base_pred, 4),
            "final_at_2026_11": preds_now[forecast_quarter],
            "total_news_revision_pp": round(preds_now[forecast_quarter] - base_pred, 4),
            "steps": news_rows,
        },
        "factor_latest_q": factors_q.tail(6).round(4).to_dict(orient="index"),
        "factor_all_q": factors_q.round(4).to_dict(orient="index"),
    }
