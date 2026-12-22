"""Phase 3 Pipeline: Econometric Preprocessing, Seasonal & Climate Adjustment,
Stationarity Testing (ADF/KPSS), Outlier Detection, and Lead-Lag EDA.

Reads strictly from bitemporal Vintage DB as of vintage_date='2026-12-06'
and config/feature_config.yaml. Outputs processed datasets to data/processed/
and full diagnostics to outputs/phase3_eda_diagnostics.json.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
from pathlib import Path
import sys

import numpy as np
import pandas as pd
import yaml

SRC_DIR = Path(__file__).resolve().parent
ROOT_DIR = SRC_DIR.parent
sys.path.insert(0, str(SRC_DIR))

from econometrics import (
    adf_test,
    aggregate_monthly_to_quarterly,
    combined_stationarity_verdict,
    detect_outliers,
    kpss_test,
    lead_lag_analysis,
    seasonal_adjust_monthly,
    weather_adjust_electricity,
)
from vintage_db import connect_db, get_as_of

CONFIG_PATH = ROOT_DIR / "config" / "feature_config.yaml"
DB_PATH = ROOT_DIR / "data" / "vintage" / "macro_vintage.sqlite"
PROCESSED_DIR = ROOT_DIR / "data" / "processed"
DIAG_PATH = ROOT_DIR / "outputs" / "phase3_eda_diagnostics.json"


def build_cee_quarterly_panel(conn, vintage_date: str) -> pd.DataFrame:
    """Build clean multi-country quarterly panel (RO, PL, CZ, HU, BG, DE, EA20) for Phase 4 Panel ML."""
    geos = ["RO", "PL", "CZ", "HU", "BG", "DE", "EA20"]
    # Fetch quarterly Eurostat series
    q_sids = [
        "GDP_B1GQ_CLV_PCH_PRE_SCA",
        "GDP_P31_S14_S15_CLV_PCH_PRE_SCA",
        "GDP_P51G_CLV_PCH_PRE_SCA",
        "GDP_P6_CLV_PCH_PRE_SCA",
        "GDP_P7_CLV_PCH_PRE_SCA",
        "GVA_B-E_CLV_PCH_PRE_SCA",
        "GVA_F_CLV_PCH_PRE_SCA",
        "GVA_G-I_CLV_PCH_PRE_SCA",
        "GVA_J_CLV_PCH_PRE_SCA",
        "LCI_B-S_D1_D4_MD5_PCH_PRE_SCA",
        "ESA_B9_PC_GDP_SCA",
    ]
    m_sids = [
        "ECFIN_BS-ESI-I",
        "ECFIN_BS-ICI-BAL",
        "ECFIN_BS-SCI-BAL",
        "ECFIN_BS-RCI-BAL",
        "ECFIN_BS-CCI-BAL",
        "ECFIN_BS-CSMCI-BAL",
        "IPI_I21_B-D",
        "SERV_PROD_I21_H-N_X_K",
    ]

    frames = []
    for g in geos:
        q_df = get_as_of(conn, vintage_date, "Q", geo=g, series_ids=q_sids)
        m_geo = "EA21" if g == "EA20" else g
        # For EA20 IPI use EA20, for EA20 ECFIN splice EA20<=2025-12 & EA21>=2026-01
        m_df = get_as_of(conn, vintage_date, "M", geo=g, series_ids=m_sids)
        if g == "EA20":
            m_ea21 = get_as_of(conn, vintage_date, "M", geo="EA21", series_ids=[c for c in m_sids if c.startswith("ECFIN_")])
            for c in m_ea21.columns:
                if c in m_df.columns:
                    m_df[c] = m_df[c].combine_first(m_ea21[c])
                else:
                    m_df[c] = m_ea21[c]

        if m_df.empty or q_df.empty:
            continue
        # Transform monthly to stationary before aggregating to quarter
        m_stat = pd.DataFrame(index=m_df.index)
        m_tr = {}
        for c in m_df.columns:
            if c.startswith(("IPI_", "SERV_")):
                s = m_df[c].where(m_df[c] > 0)
                m_stat[f"{c}_QOQ"] = np.log(s).diff() * 100.0
                m_tr[f"{c}_QOQ"] = "dlog"
            else:
                m_stat[f"{c}_D1"] = m_df[c].diff()
                m_tr[f"{c}_D1"] = "diff1"
                m_stat[f"{c}_LVL_Z"] = (m_df[c] - m_df[c].mean()) / m_df[c].std()
                m_tr[f"{c}_LVL_Z"] = "mean"
        mq_agg, _ = aggregate_monthly_to_quarterly(m_stat, m_tr)

        panel_g = q_df.join(mq_agg, how="outer")
        panel_g = panel_g.loc[panel_g.index >= "2000-Q1"].copy()
        panel_g["geo"] = g
        panel_g["quarter"] = panel_g.index
        panel_g["GDP_QOQ_LAG1"] = panel_g["GDP_B1GQ_CLV_PCH_PRE_SCA"].shift(1)
        panel_g["COVID_2020Q2"] = (panel_g["quarter"] == "2020-Q2").astype(int)
        panel_g["COVID_2020Q3"] = (panel_g["quarter"] == "2020-Q3").astype(int)
        frames.append(panel_g.reset_index(drop=True))

    out = pd.concat(frames, ignore_index=True)
    cols_order = ["quarter", "geo"] + [c for c in out.columns if c not in {"quarter", "geo"}]
    return out[cols_order].sort_values(["geo", "quarter"]).reset_index(drop=True)


def main(vintage_date_arg: str | None = None) -> None:
    cfg = yaml.safe_load(CONFIG_PATH.read_text(encoding="utf-8"))
    conn = connect_db(DB_PATH)

    if vintage_date_arg:
        vintage_date = vintage_date_arg
    else:
        max_v_row = conn.execute("SELECT MAX(vintage_date) FROM observations_vintage").fetchone()
        vintage_date = str(max_v_row[0]) if max_v_row and max_v_row[0] else cfg["vintage_date"]

    covid_m = tuple(cfg["covid_window_monthly"])
    covid_q = tuple(cfg["covid_window_quarterly"])

    # Gather all required (geo, frequency) slices cleanly
    m_ro = get_as_of(conn, vintage_date, "M", geo="RO")
    m_de = get_as_of(conn, vintage_date, "M", geo="DE")
    m_ea20 = get_as_of(conn, vintage_date, "M", geo="EA20")
    m_ea21 = get_as_of(conn, vintage_date, "M", geo="EA21")
    m_ea_grp = get_as_of(conn, vintage_date, "M", geo="EA_GROUP_PROVIDER")
    m_glob = get_as_of(conn, vintage_date, "M", geo="GLOBAL")
    m_us = get_as_of(conn, vintage_date, "M", geo="US")

    geo_monthly_map = {
        "RO": m_ro,
        "DE": m_de,
        "EA20": m_ea20,
        "EA21": m_ea21,
        "EA_GROUP_PROVIDER": m_ea_grp,
        "GLOBAL": m_glob,
        "US": m_us,
    }

    # Unified canonical monthly calendar from 2000-01 up to current calendar month (drop trailing completely empty months)
    max_cal_month = dt.date.today().strftime("%Y-%m")
    all_months = sorted({m for df in geo_monthly_map.values() if not df.empty for m in df.index if "2000-01" <= str(m) <= max_cal_month})
    while all_months:
        last_m = all_months[-1]
        has_any = any(
            (last_m in df.index and df.loc[last_m].notna().any())
            for df in geo_monthly_map.values()
            if not df.empty
        )
        if has_any:
            break
        all_months.pop()
    master_idx = pd.Index(all_months, name="month")

    # Deflators aligned to master_idx
    ro_cpi = m_ro["OD_RO_CPI_INDEX"].reindex(master_idx)
    ea_hicp = m_ea20["OD_EA_HICP_INDEX"].reindex(master_idx)

    # Pre-compute special derived raw monthly series on master_idx
    re_buc_if = m_ro["OD_RO_RE_TX_BUC"].reindex(master_idx) + m_ro["OD_RO_RE_TX_IF"].reindex(master_idx)
    real_policy = m_ro["OD_RO_POLICY"].reindex(master_idx) - m_ro["OD_RO_CPI_YOY"].reindex(master_idx)

    # Weather adjust physical electricity load
    elec_adj, elec_diag = weather_adjust_electricity(
        m_ro["load_mwh"].reindex(master_idx),
        m_ro["hdd18"].reindex(master_idx),
        m_ro["cdd18"].reindex(master_idx),
        covid_months=covid_m,
    )

    levels_sa: dict[str, pd.Series] = {}
    stationary_m: dict[str, pd.Series] = {}
    transforms_map: dict[str, str] = {}
    block_map: dict[str, str] = {}
    sa_diagnostics: dict[str, dict] = {}
    stationarity_report: list[dict] = []
    outlier_report: dict[str, list] = {}

    for block_name, items in cfg["blocks"].items():
        for spec in items:
            fid = spec["id"]
            sid = spec["series_id"]
            geo = spec["geo"]
            block_map[fid] = block_name

            if sid == "DERIVED_RO_FCI":
                # Build later from processed components
                continue
            elif sid == "DERIVED_RE_TX_BUC_IF":
                raw_s = re_buc_if.copy()
            elif sid == "DERIVED_REAL_POLICY_RATE":
                raw_s = real_policy.copy()
            elif spec.get("weather_adj"):
                raw_s = elec_adj.copy()
                sa_diagnostics[fid] = elec_diag
            else:
                src_df = geo_monthly_map.get(geo, pd.DataFrame())
                if sid not in src_df.columns:
                    print(f"WARNING: Missing {sid} for geo={geo}")
                    continue
                raw_s = src_df[sid].reindex(master_idx)

            # Deflate nominal series before SA
            defl_mode = spec.get("deflate", "none")
            if defl_mode == "RO_CPI":
                raw_s = raw_s / (ro_cpi / 100.0)
            elif defl_mode == "EA_HICP":
                raw_s = raw_s / (ea_hicp / 100.0)

            # Seasonal Adjustment if needed
            if not spec.get("is_sa", True) and not spec.get("weather_adj", False):
                sa_s, diag = seasonal_adjust_monthly(
                    raw_s,
                    mode=spec.get("sa_mode", "mult"),
                    mask_covid=True,
                    easter_adj=spec.get("easter", False),
                    covid_months=covid_m,
                )
                sa_diagnostics[fid] = diag
            else:
                sa_s = raw_s.copy()

            levels_sa[fid] = sa_s

            # Stationary transformation
            tr = spec["transform"]
            transforms_map[fid] = tr
            if tr == "dlog":
                pos_s = sa_s.where(sa_s > 0)
                stat_s = np.log(pos_s).diff() * 100.0
            elif tr == "diff1":
                stat_s = sa_s.diff()
            elif tr == "level":
                stat_s = sa_s.copy()
            else:
                raise ValueError(f"Unknown transform: {tr}")

            stationary_m[fid] = stat_s

            # Stationarity tests (level vs stationary)
            adf_lvl = adf_test(sa_s)
            kpss_lvl = kpss_test(sa_s)
            adf_tr = adf_test(stat_s)
            kpss_tr = kpss_test(stat_s)
            verdict_lvl = combined_stationarity_verdict(adf_lvl, kpss_lvl)
            verdict_tr = combined_stationarity_verdict(adf_tr, kpss_tr)

            stationarity_report.append({
                "feature": fid,
                "block": block_name,
                "transform": tr,
                "n_valid": int(stat_s.dropna().shape[0]),
                "first_valid": str(stat_s.first_valid_index()),
                "last_valid": str(stat_s.last_valid_index()),
                "level_verdict": verdict_lvl,
                "transformed_verdict": verdict_tr,
                "adf_t_stat": adf_tr["t_stat"],
                "adf_p_val": adf_tr["p_value"],
                "kpss_stat": kpss_tr["stat"],
            })

            # Outliers on stationary series
            outs = detect_outliers(stat_s, z_thresh=4.0)
            if outs:
                outlier_report[fid] = outs

    # Build RO_FCI_COMPOSITE (Financial Conditions Index: higher = tighter financial conditions)
    fci_parts = {
        "real_robor": levels_sa["RO_ROBOR_3M"] - m_ro["OD_RO_CPI_YOY"].reindex(master_idx),
        "neg_term_spread": -levels_sa["RO_TERM_SPREAD_10Y_1Y"],
        "dlog_reer": stationary_m["RO_REER_BIS"],
        "neg_dlog_bet": -stationary_m["RO_BET_REAL"],
        "neg_dlog_credit": -stationary_m["RO_CREDIT_TOTAL_REAL"],
    }
    fci_df = pd.DataFrame(fci_parts)
    fci_z = (fci_df - fci_df.mean()) / fci_df.std()
    # Equal-weight average across available components (require >= 3 components)
    fci_series = fci_z.mean(axis=1).where(fci_z.notna().sum(axis=1) >= 3)
    levels_sa["RO_FCI_COMPOSITE"] = fci_series
    stationary_m["RO_FCI_COMPOSITE"] = fci_series
    transforms_map["RO_FCI_COMPOSITE"] = "mean"
    block_map["RO_FCI_COMPOSITE"] = "Block_Monetary_Fiscal"
    adf_fci = adf_test(fci_series)
    kpss_fci = kpss_test(fci_series)
    stationarity_report.append({
        "feature": "RO_FCI_COMPOSITE",
        "block": "Block_Monetary_Fiscal",
        "transform": "zscore_composite",
        "n_valid": int(fci_series.dropna().shape[0]),
        "first_valid": str(fci_series.first_valid_index()),
        "last_valid": str(fci_series.last_valid_index()),
        "level_verdict": combined_stationarity_verdict(adf_fci, kpss_fci),
        "transformed_verdict": combined_stationarity_verdict(adf_fci, kpss_fci),
        "adf_t_stat": adf_fci["t_stat"],
        "adf_p_val": adf_fci["p_value"],
        "kpss_stat": kpss_fci["stat"],
    })

    # Also keep standardized level versions of key Soft indicators (DFM uses levels/diffs flexibly)
    soft_levels_z = {}
    for spec in cfg["blocks"]["Block_Soft"]:
        fid = spec["id"]
        if fid in levels_sa:
            s = levels_sa[fid]
            soft_levels_z[f"{fid}_LVL_Z"] = (s - s.mean()) / s.std()
            transforms_map[f"{fid}_LVL_Z"] = "mean"
            block_map[f"{fid}_LVL_Z"] = "Block_Soft_Level"
    for ext_soft in ["DE_PMI_MFG", "DE_IFO_CLIMATE", "DE_IFO_EXPECT", "DE_ZEW_EXPECT", "EA_ZEW_EXPECT", "DE_ESI", "EA_ESI"]:
        if ext_soft in levels_sa:
            s = levels_sa[ext_soft]
            soft_levels_z[f"{ext_soft}_LVL_Z"] = (s - s.mean()) / s.std()
            transforms_map[f"{ext_soft}_LVL_Z"] = "mean"
            block_map[f"{ext_soft}_LVL_Z"] = "Block_External_Level"

    df_levels_sa = pd.DataFrame(levels_sa, index=master_idx)
    df_stat_m = pd.DataFrame({**stationary_m, **soft_levels_z}, index=master_idx)

    # ------------------------------------------------------------------
    # Quarterly Aggregation & Targets Assembly
    # ------------------------------------------------------------------
    q_predictors, q_slices = aggregate_monthly_to_quarterly(df_stat_m, transforms_map)

    q_ro = get_as_of(conn, vintage_date, "Q", geo="RO")
    q_ea20 = get_as_of(conn, vintage_date, "Q", geo="EA20")
    q_de = get_as_of(conn, vintage_date, "Q", geo="DE")

    target_cols = {}
    p_spec = cfg["targets"]["primary"]
    target_cols[p_spec["id"]] = q_ro[p_spec["series_id"]]
    for sec in cfg["targets"]["secondary"]:
        target_cols[sec["id"]] = q_ro[sec["series_id"]]
    for comp in cfg["targets"]["gva_components"] + cfg["targets"]["expenditure_components"]:
        if comp["series_id"] in q_ro.columns:
            target_cols[comp["id"]] = q_ro[comp["series_id"]]
    for ext in cfg["external_quarterly_anchors"]:
        src = q_ea20 if ext["geo"] == "EA20" else q_de
        if ext["series_id"] in src.columns:
            target_cols[ext["id"]] = src[ext["series_id"]]

    df_targets_q = pd.DataFrame(target_cols)
    df_targets_q = df_targets_q.loc[(df_targets_q.index >= "2000-Q1") & (df_targets_q.index <= "2026-Q3")].copy()
    df_targets_q["COVID_DUMMY_2020Q2"] = (df_targets_q.index == "2020-Q2").astype(int)
    df_targets_q["COVID_DUMMY_2020Q3"] = (df_targets_q.index == "2020-Q3").astype(int)
    df_targets_q["COVID_DUMMY_2020Q4"] = (df_targets_q.index == "2020-Q4").astype(int)

    df_q_modeling = df_targets_q.join(q_predictors, how="left")

    # ------------------------------------------------------------------
    # Lead-Lag & Intra-Quarter EDA vs. RO_GDP_QOQ_SCA and RO_GDP_NON_AGRI_QOQ_SCA
    # ------------------------------------------------------------------
    eda_gdp = lead_lag_analysis(q_predictors, q_slices, df_targets_q["RO_GDP_QOQ_SCA"], covid_quarters=("2020-Q1", "2020-Q2", "2020-Q3", "2020-Q4"))
    for row in eda_gdp:
        row["block"] = block_map.get(row["feature"], "Other")

    eda_non_agri = lead_lag_analysis(q_predictors, q_slices, df_targets_q["RO_GDP_NON_AGRI_QOQ_SCA"], covid_quarters=("2020-Q1", "2020-Q2", "2020-Q3", "2020-Q4"))
    for row in eda_non_agri:
        row["block"] = block_map.get(row["feature"], "Other")

    # Also test quarterly external anchors (EA20 & DE GDP) vs RO GDP
    ext_q_corrs = {}
    t_ex = df_targets_q["RO_GDP_QOQ_SCA"].drop(index=["2020-Q1", "2020-Q2", "2020-Q3", "2020-Q4"], errors="ignore")
    for anchor in ["EA20_GDP_QOQ_SCA", "DE_GDP_QOQ_SCA"]:
        s_ex = df_targets_q[anchor].drop(index=["2020-Q1", "2020-Q2", "2020-Q3", "2020-Q4"], errors="ignore")
        ext_q_corrs[anchor] = {
            "r_ex_covid_lag0": round(float(t_ex.corr(s_ex)), 4),
            "r_ex_covid_lead1": round(float(t_ex.corr(s_ex.shift(1))), 4),
            "r_full_lag0": round(float(df_targets_q["RO_GDP_QOQ_SCA"].corr(df_targets_q[anchor])), 4),
        }

    # Build CEE panel for ML
    df_cee = build_cee_quarterly_panel(conn, vintage_date)
    conn.close()

    # ------------------------------------------------------------------
    # Save processed outputs & diagnostics
    # ------------------------------------------------------------------
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    df_stat_m.to_csv(PROCESSED_DIR / "features_monthly_stationary.csv")
    df_levels_sa.to_csv(PROCESSED_DIR / "features_monthly_levels_sa.csv")
    df_q_modeling.to_csv(PROCESSED_DIR / "features_quarterly_modeling.csv")
    df_cee.to_csv(PROCESSED_DIR / "panel_cee_quarterly_modeling.csv", index=False)

    verdict_counts_lvl = {}
    verdict_counts_tr = {}
    for r in stationarity_report:
        verdict_counts_lvl[r["level_verdict"]] = verdict_counts_lvl.get(r["level_verdict"], 0) + 1
        verdict_counts_tr[r["transformed_verdict"]] = verdict_counts_tr.get(r["transformed_verdict"], 0) + 1

    diagnostics = {
        "vintage_date": vintage_date,
        "dataset_shapes": {
            "features_monthly_stationary": list(df_stat_m.shape),
            "features_monthly_levels_sa": list(df_levels_sa.shape),
            "features_quarterly_modeling": list(df_q_modeling.shape),
            "panel_cee_quarterly_modeling": list(df_cee.shape),
        },
        "climate_adjustment_electricity": elec_diag,
        "seasonal_adjustment_summary": sa_diagnostics,
        "stationarity_summary": {
            "total_series_tested": len(stationarity_report),
            "before_transform_verdicts": verdict_counts_lvl,
            "after_transform_verdicts": verdict_counts_tr,
            "details": stationarity_report,
        },
        "external_quarterly_anchors_vs_ro_gdp": ext_q_corrs,
        "top_30_predictors_ro_gdp_ex_covid": eda_gdp[:30],
        "top_30_predictors_ro_gdp_non_agri_ex_covid": eda_non_agri[:30],
        "outliers_summary_count": {k: len(v) for k, v in outlier_report.items()},
        "outliers_sample": {k: v[:6] for k, v in list(outlier_report.items())[:15]},
    }

    DIAG_PATH.parent.mkdir(parents=True, exist_ok=True)
    DIAG_PATH.write_text(json.dumps(diagnostics, indent=2, ensure_ascii=False), encoding="utf-8")

    print("PHASE3_PREPROCESSING_EDA_DONE")
    print("Shapes:", json.dumps(diagnostics["dataset_shapes"]))
    print("Stationarity before:", verdict_counts_lvl, "-> after:", verdict_counts_tr)
    print("Electricity climate R2:", elec_diag.get("r2_climate_seasonal"))
    print("Top 10 predictors RO GDP (ex-COVID):")
    for row in eda_gdp[:10]:
        print(f"  {row['feature']:28s} | lag={row['best_lag_q']:+d} | r_ex={row['r_ex_covid_best']:+.4f} | r_full={row['r_full_sample_best_lag']:+.4f} | M1/M2/M3={row['intra_quarter_ex_covid']}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Phase 3 Econometric Preprocessing & EDA Pipeline")
    parser.add_argument("--vintage-date", default=None, help="Vintage date YYYY-MM-DD (defaults to MAX(vintage_date) in DB)")
    args = parser.parse_args()
    main(vintage_date_arg=args.vintage_date)
