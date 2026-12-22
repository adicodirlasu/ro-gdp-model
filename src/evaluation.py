"""Evaluation, ragged-edge masking, and statistical validation tools for Phase 5.

Implements:
- Realistic calendar ragged-edge masking (`M1`, `M2`, `M3`, `PRE_FLASH`)
- Point forecast metrics (RMSE, MAE, Bias, directional sign & acceleration)
- Diebold-Mariano (1995) with Harvey-Leybourne-Newbold (1997) adjustment and HAC variance
- Clark-West (2007) MSPE-adjusted test for nested models
- Hansen, Lunde & Nason (2011) Model Confidence Set (MCS) via block bootstrap
- Probabilistic scoring: exact empirical CRPS, quantile CRPS, PIT diagnostics, Kupiec POF
"""

from __future__ import annotations

from typing import Iterable
import numpy as np
import pandas as pd
from scipy import stats


# Publication lag in months relative to calendar month end:
# lag = 0 -> released at end of current month (ESI/conf/PMI, FX/rates, equities, commodities, electricity/auto)
# lag = 1 -> released ~15-30 days after month end (CPI, unemployment, monetary, fiscal MF, CFA, FCI, permits)
# lag = 2 -> released ~35-45 days after month end (IPI, retail, construction, services, external trade, wages)
SERIES_LAG_MAP: dict[str, int] = {
    # Lag 0: Soft confidence & financial & high-freq physical available at month end
    "RO_ESI": 0,
    "RO_ESI_LVL_Z": 0,
    "RO_CONF_IND": 0,
    "RO_CONF_IND_LVL_Z": 0,
    "RO_CONF_SERV": 0,
    "RO_CONF_SERV_LVL_Z": 0,
    "RO_CONF_RETAIL": 0,
    "RO_CONF_RETAIL_LVL_Z": 0,
    "RO_CONF_CONSTR": 0,
    "RO_CONF_CONSTR_LVL_Z": 0,
    "RO_CONF_CONS": 0,
    "RO_CONF_CONS_LVL_Z": 0,
    "RO_EEI": 0,
    "RO_EEI_LVL_Z": 0,
    "RO_BCR_PMI": 0,
    "RO_BCR_PMI_LVL_Z": 0,
    "DE_PMI_MFG": 0,
    "DE_PMI_MFG_LVL_Z": 0,
    "DE_IFO_CLIMATE": 0,
    "DE_IFO_CLIMATE_LVL_Z": 0,
    "DE_IFO_EXP": 0,
    "DE_IFO_EXP_LVL_Z": 0,
    "DE_IFO_CURR": 0,
    "DE_IFO_CURR_LVL_Z": 0,
    "DE_ZEW_EXP": 0,
    "DE_ZEW_EXP_LVL_Z": 0,
    "DE_ZEW_CURR": 0,
    "DE_ZEW_CURR_LVL_Z": 0,
    "EA_ZEW_EXP": 0,
    "EA_ZEW_EXP_LVL_Z": 0,
    "DE_ESI": 0,
    "DE_ESI_LVL_Z": 0,
    "EA_ESI": 0,
    "EA_ESI_LVL_Z": 0,
    "RO_ROBOR_3M": 0,
    "RO_REAL_POLICY_RATE": 0,
    "RO_TERM_SPREAD_10Y_1Y": 0,
    "RO_REER_BIS": 0,
    "RO_BET_REAL": 0,
    "US_SP500": 0,
    "GLOBAL_BRENT": 0,
    "GLOBAL_TTF": 0,
    "EA_EURIBOR_3M": 0,
    "RO_CAR_REG_NEW": 0,
    "RO_ELEC_LOAD_ADJ": 0,
    # Lag 1: Fast macro, prices, monetary, fiscal, financial conditions
    "RO_UNEMP_SA": 1,
    "RO_CPI_MOM": 1,
    "RO_CORE_YOY": 1,
    "RO_PPI_YOY": 1,
    "RO_M1_REAL": 1,
    "RO_M3_REAL": 1,
    "RO_CREDIT_TOTAL_REAL": 1,
    "RO_CREDIT_HH_REAL": 1,
    "RO_CREDIT_CORP_REAL": 1,
    "RO_MF_TVA_REAL": 1,
    "RO_MF_CAPEX_REAL": 1,
    "RO_MF_VENITURI_REAL": 1,
    "RO_MF_SOLD_REAL": 1,
    "RO_CFA_CONF": 1,
    "RO_FCI_COMPOSITE": 1,
    "RO_BLDG_PERMITS": 1,
    # Lag 2: Hard real-economy activity, external trade, wages & employment
    "RO_IPI_TOTAL": 2,
    "RO_IPI_MFG": 2,
    "RO_RETAIL_VOL": 2,
    "RO_CONSTR_PROD": 2,
    "RO_SERV_B2B_PROD": 2,
    "RO_SERV_B2B_TURN": 2,
    "RO_SERV_ITC_PROD": 2,
    "RO_SERV_POP_TURN": 2,
    "RO_IND_NEW_ORDERS": 2,
    "RO_TOURISM_NIGHTS": 2,
    "RO_RE_TX_BUC_IF": 2,
    "RO_EXP_GOODS_REAL": 2,
    "RO_IMP_GOODS_REAL": 2,
    "RO_REAL_WAGE_BILL": 2,
    "RO_EMPLOYEES": 2,
    "DE_IPI": 2,
    "EA20_IPI": 2,
}

BACKTEST_STAGES: tuple[str, ...] = ("M1", "M2", "M3", "PRE_FLASH")


def _quarter_to_months(q_str: str) -> list[str]:
    """Return the 3 YYYY-MM strings belonging to quarter YYYY-Qn."""
    year, q_part = q_str.split("-Q")
    y = int(year)
    q = int(q_part)
    m_start = (q - 1) * 3 + 1
    return [f"{y:04d}-{m_start + k:02d}" for k in range(3)]


def _shift_month(month_str: str, offset: int) -> str:
    """Shift a YYYY-MM string by `offset` months."""
    y, m = map(int, month_str.split("-"))
    total = y * 12 + (m - 1) + offset
    ny, nm = divmod(total, 12)
    return f"{ny:04d}-{nm + 1:02d}"


def _shift_quarter(q_str: str, offset: int) -> str:
    """Shift a YYYY-Qn string by `offset` quarters."""
    year, q_part = q_str.split("-Q")
    total = int(year) * 4 + (int(q_part) - 1) + offset
    ny, nq0 = divmod(total, 4)
    return f"{ny:04d}-Q{nq0 + 1}"


def quarter_release_cutoff(target_q: str, stage: str) -> dict[str, str | int]:
    """Return realistic pseudo-real-time release cutoffs for `target_q` at `stage`.

    Calendar logic for target quarter Q = (m1, m2, m3):
    - M1 (end of month m1 of Q):
        * lag=0 up to m1, lag=1 up to m3(Q-1), lag=2 up to m2(Q-1)
        * RO GDP Flash for Q-1 not released until T+45 (mid-m2 of Q) -> gdp_last_avail = Q-2 (h=2)
        * EA20/DE GDP Flash for Q-1 released at T+30 (end of m1 of Q) -> ea_last_avail = Q-1
    - M2 (end of month m2 of Q):
        * lag=0 up to m2, lag=1 up to m1, lag=2 up to m3(Q-1)
        * RO GDP Flash for Q-1 already published at T+45 -> gdp_last_avail = Q-1 (h=1)
        * ea_last_avail = Q-1
    - M3 (end of month m3 of Q):
        * lag=0 up to m3, lag=1 up to m2, lag=2 up to m1
        * gdp_last_avail = Q-1, ea_last_avail = Q-1
    - PRE_FLASH (~T+42 after Q ends, right before RO GDP Flash at T+45):
        * Monthly data for target quarter Q (m1, m2, m3) is complete across lag=0, 1, 2
        * gdp_last_avail = Q-1
        * EA20/DE Flash GDP for Q released at T+30 -> ea_last_avail = Q
    """
    if stage not in BACKTEST_STAGES:
        raise ValueError(f"Unsupported stage '{stage}'. Expected one of {BACKTEST_STAGES}.")

    q_months = _quarter_to_months(target_q)
    if stage == "M1":
        ref_month = q_months[0]
        gdp_last = _shift_quarter(target_q, -2)
        ea_last = _shift_quarter(target_q, -1)
        horizon = 2
    elif stage == "M2":
        ref_month = q_months[1]
        gdp_last = _shift_quarter(target_q, -1)
        ea_last = _shift_quarter(target_q, -1)
        horizon = 1
    elif stage == "M3":
        ref_month = q_months[2]
        gdp_last = _shift_quarter(target_q, -1)
        ea_last = _shift_quarter(target_q, -1)
        horizon = 1
    else:  # PRE_FLASH: end of Q plus ~42 days, monthly window kept through m3 of Q
        ref_month = _shift_month(q_months[2], 2)
        gdp_last = _shift_quarter(target_q, -1)
        ea_last = target_q
        horizon = 1

    monthly_slice_end = q_months[0] if stage == "M1" else (q_months[1] if stage == "M2" else q_months[2])
    return {
        "target_q": target_q,
        "stage": stage,
        "ref_month": ref_month,
        "monthly_slice_end": monthly_slice_end,
        "gdp_last_avail": gdp_last,
        "ea_last_avail": ea_last,
        "horizon_from_gdp": horizon,
    }


def apply_ragged_edge_mask(
    monthly_df: pd.DataFrame,
    target_q: str,
    stage: str,
    lag_map: dict[str, int] | None = None,
) -> pd.DataFrame:
    """Slice monthly_df up to `monthly_slice_end` and mask future-release observations as NaN."""
    cut = quarter_release_cutoff(target_q, stage)
    ref_month = str(cut["ref_month"])
    slice_end = str(cut["monthly_slice_end"])
    lmap = lag_map or SERIES_LAG_MAP

    df_cut = monthly_df.loc[:slice_end].copy()
    months_idx = df_cut.index.astype(str)
    for col in df_cut.columns:
        lag = lmap.get(col, 2)  # Conservative default lag=2 for unmapped columns
        avail_month = _shift_month(ref_month, -lag)
        mask = months_idx > avail_month
        if mask.any():
            df_cut.loc[mask, col] = np.nan
    return df_cut


def build_quarterly_vintage_slice(
    quarterly_df: pd.DataFrame,
    target_q: str,
    stage: str,
) -> pd.DataFrame:
    """Build pseudo-real-time quarterly DataFrame ending at `target_q`, masking unreleased GDP."""
    cut = quarter_release_cutoff(target_q, stage)
    gdp_last = str(cut["gdp_last_avail"])
    ea_last = str(cut["ea_last_avail"])

    q_cut = quarterly_df.loc[:target_q].copy()
    q_idx = q_cut.index.astype(str)

    # Mask unreleased Romanian GDP columns after gdp_last
    ro_mask = q_idx > gdp_last
    for col in q_cut.columns:
        if col.startswith("EA20_") or col.startswith("DE_"):
            ea_mask = q_idx > ea_last
            if ea_mask.any():
                q_cut.loc[ea_mask, col] = np.nan
        elif not col.startswith("COVID_DUMMY_"):
            if ro_mask.any():
                q_cut.loc[ro_mask, col] = np.nan
    return q_cut


def compute_point_metrics(
    y_true: Iterable[float],
    y_pred: Iterable[float],
    y_prev: Iterable[float] | None = None,
) -> dict[str, float]:
    """Compute RMSE, MAE, Bias, directional sign accuracy, and directional acceleration accuracy."""
    yt = np.asarray(list(y_true), dtype=float)
    yp = np.asarray(list(y_pred), dtype=float)
    valid = np.isfinite(yt) & np.isfinite(yp)
    yt = yt[valid]
    yp = yp[valid]
    n = int(len(yt))
    if n == 0:
        return {
            "n": 0,
            "rmse": np.nan,
            "mae": np.nan,
            "bias": np.nan,
            "dir_sign_acc": np.nan,
            "dir_accel_acc": np.nan,
        }
    err = yp - yt
    rmse = float(np.sqrt(np.mean(err ** 2)))
    mae = float(np.mean(np.abs(err)))
    bias = float(np.mean(err))
    sign_acc = float(np.mean((yp >= 0.0) == (yt >= 0.0)))

    accel_acc = np.nan
    if y_prev is not None:
        ypr = np.asarray(list(y_prev), dtype=float)[valid]
        ok = np.isfinite(ypr)
        if ok.sum() > 0:
            accel_acc = float(np.mean(((yp[ok] - ypr[ok]) >= 0.0) == ((yt[ok] - ypr[ok]) >= 0.0)))

    return {
        "n": n,
        "rmse": rmse,
        "mae": mae,
        "bias": bias,
        "dir_sign_acc": sign_acc,
        "dir_accel_acc": accel_acc,
    }


def _newey_west_lrv(x: np.ndarray, max_lag: int) -> float:
    """Newey-West Bartlett HAC long-run variance estimator for the mean of x."""
    x = np.asarray(x, dtype=float)
    n = len(x)
    if n <= 1:
        return 0.0
    xc = x - np.mean(x)
    gamma0 = float(np.dot(xc, xc) / n)
    lrv = gamma0
    L = min(max_lag, n - 1)
    for k in range(1, L + 1):
        w = 1.0 - k / (L + 1.0)
        cov_k = float(np.dot(xc[k:], xc[:-k]) / n)
        lrv += 2.0 * w * cov_k
    return max(lrv, 1e-12)


def diebold_mariano_test(
    e_bench: Iterable[float],
    e_model: Iterable[float],
    h: int = 1,
    loss: str = "se",
    harvey_leybourne_newbold: bool = True,
) -> dict[str, float]:
    """Diebold-Mariano test comparing benchmark errors `e_bench` vs candidate `e_model`.

    Convention: loss differential d_t = L(e_bench,t) - L(e_model,t).
    Positive DM statistic means `e_model` has lower loss (beats `e_bench`).
    """
    eb = np.asarray(list(e_bench), dtype=float)
    em = np.asarray(list(e_model), dtype=float)
    ok = np.isfinite(eb) & np.isfinite(em)
    eb, em = eb[ok], em[ok]
    T = len(eb)
    if T < 6:
        return {
            "T": T,
            "mean_loss_diff": np.nan,
            "dm_stat": np.nan,
            "p_value_two_sided": np.nan,
            "p_value_one_sided_better": np.nan,
        }

    if loss == "se":
        d = eb ** 2 - em ** 2
    elif loss == "ae":
        d = np.abs(eb) - np.abs(em)
    else:
        raise ValueError(f"Unsupported loss '{loss}'. Use 'se' or 'ae'.")

    nw_lag = max(h - 1, int(np.floor(4.0 * (T / 100.0) ** (2.0 / 9.0))))
    lrv = _newey_west_lrv(d, max_lag=nw_lag)
    se_mean = float(np.sqrt(lrv / T))
    if se_mean <= 1e-12:
        dm = 0.0
    else:
        dm = float(np.mean(d) / se_mean)

    if harvey_leybourne_newbold:
        # HLN (1997) finite-sample adjustment
        adj_num = T + 1.0 - 2.0 * h + (h * (h - 1.0)) / T
        if adj_num > 0:
            dm *= float(np.sqrt(adj_num / T))
        p_two = float(2.0 * stats.t.sf(np.abs(dm), df=T - 1))
        p_one = float(stats.t.sf(dm, df=T - 1))
    else:
        p_two = float(2.0 * stats.norm.sf(np.abs(dm)))
        p_one = float(stats.norm.sf(dm))

    return {
        "T": int(T),
        "mean_loss_diff": float(np.mean(d)),
        "dm_stat": float(dm),
        "p_value_two_sided": p_two,
        "p_value_one_sided_better": p_one,
    }


def clark_west_test(
    y_true: Iterable[float],
    y_bench: Iterable[float],
    y_nested: Iterable[float],
    h: int = 1,
) -> dict[str, float]:
    """Clark & West (2007) MSPE-adjusted test for nested models.

    H0: parsimonious benchmark `y_bench` and larger nested model `y_nested` have equal MSPE.
    H1: `y_nested` outperforms `y_bench` (one-sided upper-tail test).
    """
    yt = np.asarray(list(y_true), dtype=float)
    yb = np.asarray(list(y_bench), dtype=float)
    yn = np.asarray(list(y_nested), dtype=float)
    ok = np.isfinite(yt) & np.isfinite(yb) & np.isfinite(yn)
    yt, yb, yn = yt[ok], yb[ok], yn[ok]
    T = len(yt)
    if T < 6:
        return {"T": T, "mean_f": np.nan, "cw_stat": np.nan, "p_value_one_sided": np.nan}

    e1 = yt - yb
    e2 = yt - yn
    adj = yb - yn
    f = (e1 ** 2) - (e2 ** 2 - adj ** 2)

    nw_lag = max(h - 1, int(np.floor(4.0 * (T / 100.0) ** (2.0 / 9.0))))
    lrv = _newey_west_lrv(f, max_lag=nw_lag)
    se_mean = float(np.sqrt(lrv / T))
    cw = float(np.mean(f) / se_mean) if se_mean > 1e-12 else 0.0
    p_one = float(stats.norm.sf(cw))
    return {
        "T": int(T),
        "mean_f": float(np.mean(f)),
        "cw_stat": cw,
        "p_value_one_sided": p_one,
    }


def model_confidence_set(
    loss_matrix: pd.DataFrame,
    alpha: float = 0.10,
    B: int = 1000,
    block_len: int = 4,
    seed: int = 42,
) -> pd.DataFrame:
    """Hansen, Lunde & Nason (2011) Model Confidence Set using stationary/moving block bootstrap.

    Uses range statistic T_R = max_{i,j in M} |t_{i,j}| over surviving models M.
    Returns DataFrame indexed by model with mean_loss, elimination_rank, mcs_p_value, in_mcs.
    """
    df = loss_matrix.dropna(axis=0, how="any").copy()
    models = list(df.columns)
    T, K = df.shape
    if T < 8 or K < 2:
        return pd.DataFrame(
            {
                "model": models,
                "mean_loss": [float(df[m].mean()) if T > 0 else np.nan for m in models],
                "mcs_p_value": [1.0] * len(models),
                "in_mcs": [True] * len(models),
            }
        )

    L_mat = df.to_numpy(dtype=float)  # (T, K)
    rng = np.random.default_rng(seed)

    # Pre-generate circular block bootstrap indices of shape (B, T)
    n_blocks = int(np.ceil(T / block_len))
    starts = rng.integers(0, T, size=(B, n_blocks))
    offsets = np.arange(block_len)[None, None, :]
    boot_idx = (starts[:, :, None] + offsets) % T
    boot_idx = boot_idx.reshape(B, n_blocks * block_len)[:, :T]

    # Sample mean losses per bootstrap draw: shape (B, K)
    L_boot = L_mat[boot_idx, :].mean(axis=1)
    L_mean = L_mat.mean(axis=0)  # (K,)

    active = list(range(K))
    p_values = np.ones(K, dtype=float)
    elim_order = np.zeros(K, dtype=int)
    max_p_so_far = 0.0
    step = 0

    while len(active) > 1:
        step += 1
        idx = np.asarray(active)
        m_obs = L_mean[idx]
        d_obs = m_obs[:, None] - m_obs[None, :]  # (m, m)

        m_boot = L_boot[:, idx]  # (B, m)
        d_boot = m_boot[:, :, None] - m_boot[:, None, :]  # (B, m, m)
        centered = d_boot - d_obs[None, :, :]
        se = np.sqrt(np.mean(centered ** 2, axis=0))
        se_safe = np.where(se > 1e-12, se, np.inf)

        t_obs = np.abs(d_obs) / se_safe
        np.fill_diagonal(t_obs, 0.0)
        T_R_obs = float(np.max(t_obs))

        t_boot = np.abs(centered) / se_safe[None, :, :]
        for k_i in range(len(active)):
            t_boot[:, k_i, k_i] = 0.0
        T_R_boot = np.max(t_boot, axis=(1, 2))

        p_val = float(np.mean(T_R_boot >= T_R_obs))
        max_p_so_far = max(max_p_so_far, p_val)

        # Eliminate the model with worst average t-stat relative to others (equiv max excess loss)
        mean_diff_i = np.mean(d_obs / np.where(se > 1e-12, se, 1.0), axis=1)
        worst_local = int(np.argmax(mean_diff_i))
        worst_global = active[worst_local]

        p_values[worst_global] = min(1.0, max_p_so_far)
        elim_order[worst_global] = step
        active.pop(worst_local)

    # Last surviving model gets p_value = 1.0
    if active:
        p_values[active[0]] = 1.0
        elim_order[active[0]] = step + 1

    res = pd.DataFrame(
        {
            "model": models,
            "mean_loss": L_mean,
            "mcs_p_value": p_values,
            "elim_rank": K - elim_order + 1,
            "in_mcs": p_values >= alpha,
        }
    ).sort_values(["mean_loss", "mcs_p_value"], ascending=[True, False]).reset_index(drop=True)
    return res


def crps_from_draws(y_true: float, draws: Iterable[float]) -> float:
    """Exact empirical CRPS: E|X - y| - 0.5 E|X - X'| computed in O(M log M)."""
    if not np.isfinite(y_true):
        return np.nan
    x = np.sort(np.asarray(list(draws), dtype=float))
    x = x[np.isfinite(x)]
    M = len(x)
    if M == 0:
        return np.nan
    term1 = float(np.mean(np.abs(x - y_true)))
    # E|X - X'| = (2 / M^2) * sum_{i=0}^{M-1} (2*i - M + 1) * x_i
    weights = 2.0 * np.arange(M) - M + 1.0
    e_abs_diff = float((2.0 / (M ** 2)) * np.dot(weights, x))
    return float(max(0.0, term1 - 0.5 * e_abs_diff))


def crps_from_quantiles(y_true: float, quantiles: dict[float, float]) -> float:
    """Approximate CRPS via trapezoidal integration of 2 * pinball_loss(q_tau) over tau."""
    if not np.isfinite(y_true) or not quantiles:
        return np.nan
    taus = sorted(t for t, v in quantiles.items() if np.isfinite(v))
    if len(taus) < 2:
        return np.nan
    qs = []
    for tau in taus:
        q_val = float(quantiles[tau])
        err = y_true - q_val
        qs.append(2.0 * ((tau - (1.0 if err < 0 else 0.0)) * err))
    return float(np.trapezoid(qs, taus))


def pit_from_draws(y_true: float, draws: Iterable[float]) -> float:
    """Empirical Probability Integral Transform F_hat(y_true)."""
    if not np.isfinite(y_true):
        return np.nan
    x = np.asarray(list(draws), dtype=float)
    x = x[np.isfinite(x)]
    if len(x) == 0:
        return np.nan
    return float(np.mean(x <= y_true))


def pit_diagnostics(pits: Iterable[float]) -> dict[str, float]:
    """Uniformity and calibration diagnostics on PIT values in [0, 1]."""
    p = np.asarray(list(pits), dtype=float)
    p = p[np.isfinite(p)]
    n = int(len(p))
    if n < 5:
        return {
            "n": n,
            "mean": np.nan,
            "std": np.nan,
            "ks_stat": np.nan,
            "ks_p_value": np.nan,
            "cov_50": np.nan,
            "cov_80": np.nan,
            "cov_90": np.nan,
        }
    ks = stats.kstest(p, "uniform")
    return {
        "n": n,
        "mean": float(np.mean(p)),
        "std": float(np.std(p, ddof=1)),
        "uniform_std_target": float(1.0 / np.sqrt(12.0)),
        "ks_stat": float(ks.statistic),
        "ks_p_value": float(ks.pvalue),
        "cov_50": float(np.mean((p >= 0.25) & (p <= 0.75))),
        "cov_80": float(np.mean((p >= 0.10) & (p <= 0.90))),
        "cov_90": float(np.mean((p >= 0.05) & (p <= 0.95))),
    }


def kupiec_pof_test(exceedances: Iterable[bool | int], nominal_alpha: float) -> dict[str, float]:
    """Kupiec (1995) Proportion of Failures likelihood-ratio test for VaR exceedance rate."""
    exc = np.asarray(list(exceedances), dtype=int)
    n = len(exc)
    x = int(exc.sum())
    if n < 5:
        return {"n": n, "exceedances": x, "empirical_rate": np.nan, "lr_pof": np.nan, "p_value": np.nan}
    p_hat = x / n
    a = nominal_alpha
    if x == 0:
        lr = -2.0 * (n * np.log(1.0 - a) - 0.0)
    elif x == n:
        lr = -2.0 * (n * np.log(a) - 0.0)
    else:
        ll_null = x * np.log(a) + (n - x) * np.log(1.0 - a)
        ll_alt = x * np.log(p_hat) + (n - x) * np.log(1.0 - p_hat)
        lr = max(0.0, float(-2.0 * (ll_null - ll_alt)))
    return {
        "n": n,
        "exceedances": x,
        "empirical_rate": float(p_hat),
        "nominal_rate": float(a),
        "lr_pof": float(lr),
        "p_value": float(stats.chi2.sf(lr, df=1)),
    }
