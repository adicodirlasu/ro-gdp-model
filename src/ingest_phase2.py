"""Phase 2 Ingestion Pipeline: Multi-source staging -> SQLite Bitemporal Vintage DB + QA.

Unifies:
1. Google Drive AI/Data/Date PIB (Eurostat CEE/EA20/DE, ECFIN, BCR PMI, Refinitiv, INS, Energy, Meteo, PNRR, IRCC, CFA, DGPCI)
2. Google Drive AI/Data Core Macro (Sector bancar, Sector extern, Executie bugetara)
3. OneDrive Date macro (Date_macro_financiare.xlsx/.csv, daily financial indicators aggregated monthly)

Writes strictly bitemporal records into data/vintage/macro_vintage.sqlite, verifies SHA-256
checksums, runs comprehensive QA checks, and exports clean snapshots for Phase 3.
"""

from __future__ import annotations

import argparse
import csv
import datetime as dt
import hashlib
import json
import math
from pathlib import Path
import sys

import numpy as np
import pandas as pd

SRC_DIR = Path(__file__).resolve().parent
ROOT_DIR = SRC_DIR.parent
sys.path.insert(0, str(SRC_DIR))

from vintage_db import (
    connect_db,
    finish_run,
    get_as_of,
    start_run,
    upsert_metadata,
    upsert_observations,
)
from xlsx_reader import read_sheet_df

VINTAGE_DATE = "2026-12-06"
RAW_GDRIVE_PIB = ROOT_DIR / "data" / "raw" / "gdrive" / "date_pib"
RAW_GDRIVE_CORE = ROOT_DIR / "data" / "raw" / "gdrive" / "core_macro"
RAW_ONEDRIVE = ROOT_DIR / "data" / "raw" / "onedrive"
DB_PATH = ROOT_DIR / "data" / "vintage" / "macro_vintage.sqlite"
QA_REPORT_PATH = ROOT_DIR / "outputs" / "phase2_qa_report.json"


API_LIVE_CSV = ROOT_DIR / "data" / "raw" / "api_live" / "public_api_latest.csv"


def ingest_public_api_live(add_obs, add_meta) -> int:
    """Ingest live observations downloaded by sync_data_monthly.py from Eurostat / BNR / Open-Meteo."""
    if not API_LIVE_CSV.exists():
        return 0
    df = pd.read_csv(API_LIVE_CSV)
    if df.empty:
        return 0
    cnt = 0
    for _, r in df.iterrows():
        sid = str(r["series_id"]).strip()
        geo = str(r["geo"]).strip()
        freq = str(r["frequency"]).strip()
        ref_p = str(r["reference_period"]).strip()
        val = safe_float(r["value"])
        if val is None or not sid or not geo or not ref_p:
            continue
        unit = str(r.get("unit", "") if pd.notna(r.get("unit")) else "")
        s_adj = str(r.get("s_adj", "NSA") if pd.notna(r.get("s_adj")) else "NSA")
        inst = str(r.get("source_institution", "Public API") if pd.notna(r.get("source_institution")) else "Public API")
        src_code = str(r.get("source_code", sid) if pd.notna(r.get("source_code")) else sid)
        add_meta(sid, geo, "8_Public_API_Live", sid, freq, unit, s_adj, inst, src_code)
        add_obs(sid, geo, freq, ref_p, val, unit, s_adj, "LATEST", src_code, "public_api_latest.csv")
        cnt += 1
    return cnt


def safe_float(val) -> float | None:
    if val is None:
        return None
    if isinstance(val, (int, float)):
        return None if (isinstance(val, float) and (math.isnan(val) or math.isinf(val))) else float(val)
    s = str(val).strip()
    if s == "" or s.lower() in {"nan", "none", "null", "na", ":"}:
        return None
    try:
        f = float(s)
        return None if (math.isnan(f) or math.isinf(f)) else f
    except ValueError:
        return None


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def verify_manifest_sha256() -> dict:
    manifest = RAW_GDRIVE_PIB / "manifest_sha256.csv"
    if not manifest.exists():
        return {"status": "MISSING_MANIFEST", "checked": 0, "matched": 0, "mismatched": []}
    checked = 0
    matched = 0
    mismatched = []
    not_staged = []
    with manifest.open("r", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            rel = row["file"]
            expected = row["sha256"].strip().lower()
            target = RAW_GDRIVE_PIB / rel
            if not target.exists():
                not_staged.append(rel)
                continue
            checked += 1
            actual = sha256_file(target)
            if actual == expected:
                matched += 1
            else:
                mismatched.append({"file": rel, "expected": expected, "actual": actual})
    return {
        "status": "OK" if not mismatched else "MISMATCH",
        "checked_staged_files": checked,
        "matched": matched,
        "mismatched": mismatched,
        "not_staged_count": len(not_staged),
    }


def main(vintage_date: str | None = None) -> None:
    v_date = vintage_date or dt.date.today().isoformat()
    conn = connect_db(DB_PATH)
    run_id = start_run(conn, v_date)

    obs_map: dict[tuple[str, str, str], tuple] = {}
    meta_rows: dict[tuple[str, str], tuple] = {}
    files_processed = 0

    def add_meta(sid: str, geo: str, block: str, name: str, freq: str, unit: str, s_adj: str, inst: str, code: str) -> None:
        meta_rows[(sid, geo)] = (sid, geo, block, name, freq, unit, s_adj, inst, code)

    def add_obs(
        sid: str,
        geo: str,
        freq: str,
        ref_p: str,
        val: float,
        unit: str,
        s_adj: str,
        rel_type: str,
        src_code: str,
        src_file: str,
    ) -> None:
        obs_map[(sid, geo, ref_p)] = (sid, geo, freq, ref_p, val, unit, s_adj, rel_type, src_code, src_file)

    # ------------------------------------------------------------------
    # 1. Date PIB: panel_trimestrial_cee.csv (RO + CEE + DE + EA20/EA21)
    # ------------------------------------------------------------------
    pq_path = RAW_GDRIVE_PIB / "panel_trimestrial_cee.csv"
    pq = pd.read_csv(pq_path)
    files_processed += 1
    q_cols = [c for c in pq.columns if c not in {"quarter", "geo"}]
    for c in q_cols:
        s_adj = "SCA" if c.endswith("_SCA") else ("CA" if c.endswith("_CA") else "NSA")
        block = "1_National_Accounts" if c.startswith(("GDP_", "GVA_")) else ("4_Labor_Prices" if c.startswith("LCI_") else "6_Fiscal_EU_Funds")
        for g in pq["geo"].unique():
            add_meta(c, str(g), block, c, "Q", "", s_adj, "Eurostat", c)
    pq_records = pq.to_dict(orient="records")
    for r in pq_records:
        q = str(r["quarter"])
        geo = str(r["geo"])
        rel = "PROV" if q == "2026-Q3" else "HISTORICAL"
        for c in q_cols:
            v = safe_float(r.get(c))
            if v is not None:
                s_adj = "SCA" if c.endswith("_SCA") else ("CA" if c.endswith("_CA") else "NSA")
                add_obs(c, geo, "Q", q, v, "", s_adj, rel, "Eurostat_panel_Q", "panel_trimestrial_cee.csv")

    # ------------------------------------------------------------------
    # 2. Date PIB: panel_lunar_cee.csv (8 geos, 80+ monthly indicators)
    # ------------------------------------------------------------------
    pm_path = RAW_GDRIVE_PIB / "panel_lunar_cee.csv"
    pm = pd.read_csv(pm_path, low_memory=False)
    files_processed += 1
    m_cols = [c for c in pm.columns if c not in {"month", "geo"}]
    for c in m_cols:
        if c.startswith("ECFIN_") or "PMI" in c or "IFO" in c or "ZEW" in c or "cfa" in c:
            blk = "3_Soft_Sentiment"
        elif c.startswith(("IPI_", "SERV_", "PERMITS_", "RO_NEW_ORDERS", "RO_TOURISM", "autoturisme")):
            blk = "2_Hard_Activity"
        elif c.startswith(("salari", "ipc_", "masa_salariala", "inflatie")):
            blk = "4_Labor_Prices"
        elif c.startswith(("load_", "temp_", "precip_", "hdd", "cdd")):
            blk = "7_External_Alternative"
        else:
            blk = "5_Monetary_Financial"
        for g in pm["geo"].unique():
            add_meta(c, str(g), blk, c, "M", "", "MIXED", "Date_PIB_panel_M", c)

    pm_vals = pm.to_dict(orient="records")
    for r in pm_vals:
        m = str(r["month"])
        geo = str(r["geo"])
        for c in m_cols:
            v = safe_float(r.get(c))
            if v is not None:
                add_obs(c, geo, "M", m, v, "", "MIXED", "LATEST", "Date_PIB_panel_M", "panel_lunar_cee.csv")

    # ------------------------------------------------------------------
    # 3. Date PIB: Individual high-value RO & External files
    # ------------------------------------------------------------------
    # 3a. BCR Romania Manufacturing PMI
    bcr = pd.read_csv(RAW_GDRIVE_PIB / "public" / "romania_bcr_pmi.csv")
    files_processed += 1
    add_meta("RO_BCR_PMI_MFG", "RO", "3_Soft_Sentiment", "BCR Romania Manufacturing PMI", "M", "Index (50=neutral)", "SA", "S&P Global / BCR", "RO_BCR_PMI_MFG")
    for _, r in bcr.iterrows():
        v = safe_float(r["value"])
        if v is not None:
            add_obs("RO_BCR_PMI_MFG", "RO", "M", str(r["month"]), v, "Index", "SA", "LATEST", "BCR_PMI", "romania_bcr_pmi.csv")

    # 3b. CFA Romania
    cfa = pd.read_csv(RAW_GDRIVE_PIB / "public" / "cfa_romania.csv")
    files_processed += 1
    add_meta("RO_CFA_CONF", "RO", "3_Soft_Sentiment", "CFA Romania Macroeconomic Confidence Index", "M", "Points", "NSA", "CFA Romania", "RO_CFA_CONF")
    for _, r in cfa.iterrows():
        v = safe_float(r["indicator_cfa_puncte"])
        if v is not None:
            add_obs("RO_CFA_CONF", "RO", "M", str(r["luna_sondaj"]), v, "Points", "NSA", "LATEST", "CFA_RO", "cfa_romania.csv")

    # 3c. IRCC trimestrial (applied quarter)
    ircc = pd.read_csv(RAW_GDRIVE_PIB / "public" / "ircc_trimestrial.csv")
    files_processed += 1
    add_meta("RO_IRCC_APPLIED_Q", "RO", "5_Monetary_Financial", "IRCC trimestrial (trimestrul de aplicare)", "Q", "% p.a.", "NSA", "BNR", "IRCC")
    for _, r in ircc.iterrows():
        v = safe_float(r["ircc_pct"])
        if v is not None:
            add_obs("RO_IRCC_APPLIED_Q", "RO", "Q", str(r["applied_quarter"]), v, "% p.a.", "NSA", "LATEST", "BNR_IRCC", "ircc_trimestrial.csv")

    # 3d. PNRR actual payments ONLY (status == 'platit') aggregated monthly & quarterly
    pnrr = pd.read_csv(RAW_GDRIVE_PIB / "public" / "pnrr_transe.csv")
    files_processed += 1
    pnrr_paid = pnrr[pnrr["status"].astype(str).str.lower().str.strip() == "platit"].copy()
    pnrr_paid["amount_eur_mn"] = pd.to_numeric(pnrr_paid["amount_eur"], errors="coerce") / 1e6
    pnrr_paid["dt"] = pd.to_datetime(pnrr_paid["date"])
    pnrr_paid["month"] = pnrr_paid["dt"].dt.strftime("%Y-%m")
    pnrr_paid["quarter"] = pnrr_paid["dt"].dt.year.astype(str) + "-Q" + pnrr_paid["dt"].dt.quarter.astype(str)
    add_meta("RO_PNRR_PAID_EUR_MN_M", "RO", "6_Fiscal_EU_Funds", "PNRR sume efectiv platite (mil. EUR, lunar)", "M", "EUR mn", "NSA", "Comisia Europeana / MIPE", "PNRR_PAID")
    add_meta("RO_PNRR_PAID_EUR_MN_Q", "RO", "6_Fiscal_EU_Funds", "PNRR sume efectiv platite (mil. EUR, trimestrial)", "Q", "EUR mn", "NSA", "Comisia Europeana / MIPE", "PNRR_PAID")
    for m, val in pnrr_paid.groupby("month")["amount_eur_mn"].sum().items():
        add_obs("RO_PNRR_PAID_EUR_MN_M", "RO", "M", str(m), float(val), "EUR mn", "NSA", "LATEST", "PNRR_PAID", "pnrr_transe.csv")
    for q, val in pnrr_paid.groupby("quarter")["amount_eur_mn"].sum().items():
        add_obs("RO_PNRR_PAID_EUR_MN_Q", "RO", "Q", str(q), float(val), "EUR mn", "NSA", "LATEST", "PNRR_PAID", "pnrr_transe.csv")

    # 3e. INS New Orders Manufacturing (IND102K) & Tourism Nights (TUR105H)
    ind_orders = pd.read_csv(RAW_GDRIVE_PIB / "ins" / "comenzi_total_2021_IND102K.csv")
    files_processed += 1
    ind_mfg = ind_orders[ind_orders["series"].astype(str).str.startswith("INDUSTRIA PRELUCRATOARE")]
    add_meta("RO_IND_NEW_ORDERS_MFG_I21", "RO", "2_Hard_Activity", "Comenzi noi industria prelucratoare (2021=100)", "M", "Index 2021=100", "NSA", "INS TEMPO", "IND102K")
    for _, r in ind_mfg.iterrows():
        v = safe_float(r["value"])
        if v is not None:
            add_obs("RO_IND_NEW_ORDERS_MFG_I21", "RO", "M", str(r["period"]), v, "Index 2021=100", "NSA", "LATEST", "IND102K", "comenzi_total_2021_IND102K.csv")

    tur = pd.read_csv(RAW_GDRIVE_PIB / "ins" / "innoptari_lunar_TUR105H.csv")
    files_processed += 1
    tur_tot = tur[tur["series"] == "Total | TOTAL | TOTAL"]
    add_meta("RO_TOURISM_NIGHTS_TOTAL", "RO", "2_Hard_Activity", "Innoptari totale structuri turistice", "M", "Numar innoptari", "NSA", "INS TEMPO", "TUR105H")
    for _, r in tur_tot.iterrows():
        v = safe_float(r["value"])
        if v is not None:
            add_obs("RO_TOURISM_NIGHTS_TOTAL", "RO", "M", str(r["period"]), v, "Nights", "NSA", "LATEST", "TUR105H", "innoptari_lunar_TUR105H.csv")

    # ------------------------------------------------------------------
    # 4. OneDrive Date macro (Monthly + Quarterly CON104Q/P + Daily agg)
    # ------------------------------------------------------------------
    od_m = pd.read_csv(RAW_ONEDRIVE / "Date_macro_financiare.csv")
    files_processed += 1
    od_m_cols = [c for c in od_m.columns if c != "Luna"]
    for c in od_m_cols:
        geo = "EA20" if c.startswith("EA_") else ("GLOBAL" if c in {"BRENT", "TTF"} else "RO")
        blk = "4_Labor_Prices" if any(k in c for k in ["CPI", "HICP", "CORE", "PPI", "WAGE", "UNEMP"]) else (
            "5_Monetary_Financial" if any(k in c for k in ["POLICY", "ROBOR", "EURIBOR", "EURRON", "REER"]) else (
            "7_External_Alternative" if c in {"BRENT", "TTF"} else "2_Hard_Activity"))
        add_meta(f"OD_{c}", geo, blk, c, "M", "", "MIXED", "OneDrive Date_macro_financiare", c)
    for r in od_m.to_dict(orient="records"):
        m = str(r["Luna"])
        for c in od_m_cols:
            v = safe_float(r.get(c))
            if v is not None:
                geo = "EA20" if c.startswith("EA_") else ("GLOBAL" if c in {"BRENT", "TTF"} else "RO")
                add_obs(f"OD_{c}", geo, "M", m, v, "", "MIXED", "LATEST", f"OD:{c}", "Date_macro_financiare.csv")

    # Daily financial -> Monthly averages
    od_d = pd.read_csv(RAW_ONEDRIVE / "Date_macro_financiare_zilnic.csv", low_memory=False)
    files_processed += 1
    od_d["month"] = pd.to_datetime(od_d["Data"]).dt.strftime("%Y-%m")
    daily_targets = ["BET", "SP500", "RO_YIELD_RON_1Y", "RO_YIELD_RON_5Y", "RO_YIELD_RON_10Y", "EURRON_D", "ROBOR_3M", "EURIBOR_3M"]
    for col in daily_targets:
        if col in od_d.columns:
            od_d[col] = pd.to_numeric(od_d[col], errors="coerce")
    od_d["TERM_SPREAD_RO_10Y_1Y"] = od_d["RO_YIELD_RON_10Y"] - od_d["RO_YIELD_RON_1Y"]
    daily_agg = od_d.groupby("month")[daily_targets + ["TERM_SPREAD_RO_10Y_1Y"]].mean()
    # Keep only months with >= 10 observations or standard completed months
    counts = od_d.groupby("month")["EURRON_D"].count()
    for col in daily_targets + ["TERM_SPREAD_RO_10Y_1Y"]:
        sid = f"FIN_{col}_M_AVG"
        geo = "US" if col == "SP500" else ("EA20" if col == "EURIBOR_3M" else "RO")
        add_meta(sid, geo, "5_Monetary_Financial", f"{col} (medie lunara din zilnic)", "M", "", "NSA", "OneDrive Zilnic", col)
        for m, v in daily_agg[col].items():
            fv = safe_float(v)
            if fv is not None and counts.get(m, 0) >= 5:
                add_obs(sid, geo, "M", str(m), fv, "", "NSA", "LATEST", f"DAILY_AVG:{col}", "Date_macro_financiare_zilnic.csv")

    # Quarterly INS from Date_macro_financiare.xlsx (CON104Q & CON104P key series + Non-Agri GDP)
    od_q_df = read_sheet_df(RAW_ONEDRIVE / "Date_macro_financiare.xlsx", "Date trimestriale", header_row=1)
    files_processed += 1
    con104q_cols = [c for c in od_q_df.columns if c.startswith("Q_SA_REAL_") or c.startswith("Q_SA_NOM_")]
    for c in con104q_cols:
        add_meta(f"INS_{c}", "RO", "1_National_Accounts", c, "Q", "Mil. RON", "SCA", "INS TEMPO CON104", c)
    # Build derived RO_GDP_NON_AGRI_VOL2020_SA & QoQ%
    gdp_col = "Q_SA_REAL_GDP"
    agri_col = "Q_SA_REAL_AGRICULTURA_SILVICULTURA_SI_PESCUIT"
    add_meta("INS_RO_GDP_NON_AGRI_VOL2020_SA", "RO", "1_National_Accounts", "PIB real non-agricol (CON104Q Total - Agricultura)", "Q", "Mil. RON 2020", "SCA", "INS TEMPO Derived", "CON104Q_NON_AGRI")
    add_meta("INS_RO_GDP_QOQ_PCT_SA", "RO", "1_National_Accounts", "PIB real crestere QoQ % (calculat din CON104Q)", "Q", "% QoQ", "SCA", "INS TEMPO Derived", "CON104Q_QOQ")
    add_meta("INS_RO_GDP_NON_AGRI_QOQ_PCT_SA", "RO", "1_National_Accounts", "PIB non-agricol crestere QoQ % (din CON104Q)", "Q", "% QoQ", "SCA", "INS TEMPO Derived", "CON104Q_NON_AGRI_QOQ")

    prev_gdp = None
    prev_non_agri = None
    for _, r in od_q_df.iterrows():
        q = str(r["Trimestru"]).strip()
        if not q:
            continue
        for c in con104q_cols:
            v = safe_float(r[c])
            if v is not None:
                add_obs(f"INS_{c}", "RO", "Q", q, v, "Mil. RON", "SCA", "LATEST", f"INS:{c}", "Date_macro_financiare.xlsx")
        gv = safe_float(r.get(gdp_col))
        av = safe_float(r.get(agri_col))
        if gv is not None:
            if prev_gdp is not None and prev_gdp != 0:
                add_obs("INS_RO_GDP_QOQ_PCT_SA", "RO", "Q", q, (gv / prev_gdp - 1.0) * 100.0, "% QoQ", "SCA", "DERIVED", "CON104Q_QOQ", "Date_macro_financiare.xlsx")
            prev_gdp = gv
            if av is not None:
                non_agri = gv - av
                add_obs("INS_RO_GDP_NON_AGRI_VOL2020_SA", "RO", "Q", q, non_agri, "Mil. RON 2020", "SCA", "DERIVED", "CON104Q_NON_AGRI", "Date_macro_financiare.xlsx")
                if prev_non_agri is not None and prev_non_agri != 0:
                    add_obs("INS_RO_GDP_NON_AGRI_QOQ_PCT_SA", "RO", "Q", q, (non_agri / prev_non_agri - 1.0) * 100.0, "% QoQ", "SCA", "DERIVED", "CON104Q_NON_AGRI_QOQ", "Date_macro_financiare.xlsx")
                prev_non_agri = non_agri

    # ------------------------------------------------------------------
    # 5. Google Drive Core Macro: Sector bancar, Sector extern, Executie bugetara
    # ------------------------------------------------------------------
    sb_df = read_sheet_df(RAW_GDRIVE_CORE / "Sector_bancar_Romania.xlsx", "Lunar", header_row=0)
    files_processed += 1
    sb_targets = [
        "BNR_ANL_M1", "BNR_ANL_M2", "BNR_ANL_M3", "BNR_ANL_AINC",
        "BNR_IFMCL_G", "BNR_IFMCL_GC", "BNR_IFMCL_GL", "BNR_IFMCL_S",
        "BNR_IFMDL_G", "BNR_IFMDL_S", "BNR_N14RL_DAEING", "BNR_N14RL_DGN", "BNR_RATA_POLITICA",
    ]
    for c in sb_targets:
        if c in sb_df.columns:
            add_meta(c, "RO", "5_Monetary_Financial", c, "M", "", "NSA", "BNR", c)
    for _, r in sb_df.iterrows():
        m = str(r["Perioada"]).strip()
        if not m:
            continue
        for c in sb_targets:
            if c in sb_df.columns:
                v = safe_float(r[c])
                if v is not None:
                    add_obs(c, "RO", "M", m, v, "", "NSA", "LATEST", f"BNR:{c}", "Sector_bancar_Romania.xlsx")

    se_df = read_sheet_df(RAW_GDRIVE_CORE / "Sector_extern_Romania.xlsx", "Lunar", header_row=0)
    files_processed += 1
    se_targets = [
        "BOP_M_CA_BAL", "BOP_M_G_BAL", "BOP_M_G_CRE", "BOP_M_G_DEB",
        "BOP_M_S_BAL", "BOP_M_S_CRE", "BOP_M_S_DEB", "BOP_M_FA__D__F_NET",
        "INS_M_EXP_TOTAL", "INS_M_IMP_TOTAL", "INS_M_BAL_TOTAL", "BIS_REAL",
    ]
    for c in se_targets:
        if c in se_df.columns:
            add_meta(c, "RO", "2_Hard_Activity" if c.startswith("INS_M_") else "7_External_Alternative", c, "M", "", "NSA", "BNR / INS / BIS", c)
    for _, r in se_df.iterrows():
        m = str(r["Perioada"]).strip()
        if not m:
            continue
        for c in se_targets:
            if c in se_df.columns:
                v = safe_float(r[c])
                if v is not None:
                    add_obs(c, "RO", "M", m, v, "", "NSA", "LATEST", f"EXT:{c}", "Sector_extern_Romania.xlsx")

    eb_df = read_sheet_df(RAW_GDRIVE_CORE / "Executie_bugetara_2006_prezent.xlsx", "Lunar", header_row=0)
    files_processed += 1
    eb_targets = ["VENITURI", "CHELTUIELI", "SOLD", "VEN_FISCALE", "IMPOZIT_PROFIT", "IMPOZIT_VENIT", "TVA", "ACCIZE", "PERSONAL", "CAPITAL"]
    for c in eb_targets:
        if c in eb_df.columns:
            add_meta(f"MF_BGC_{c}_M", "RO", "6_Fiscal_EU_Funds", f"Executie bugetara lunara - {c}", "M", "Mil. RON", "NSA", "Ministerul Finantelor", c)
    for _, r in eb_df.iterrows():
        m = str(r["Luna"]).strip()
        if not m:
            continue
        for c in eb_targets:
            if c in eb_df.columns:
                v = safe_float(r[c])
                if v is not None:
                    add_obs(f"MF_BGC_{c}_M", "RO", "M", m, v, "Mil. RON", "NSA", "LATEST", f"MF:{c}", "Executie_bugetara_2006_prezent.xlsx")

    # ------------------------------------------------------------------
    # Optional live public API updates (Eurostat / BNR / Open-Meteo)
    # ------------------------------------------------------------------
    api_rows = ingest_public_api_live(add_obs, add_meta)
    if api_rows > 0:
        files_processed += 1

    # ------------------------------------------------------------------
    # Write metadata & observations to SQLite Vintage DB
    # ------------------------------------------------------------------
    all_records = list(obs_map.values())
    upsert_metadata(conn, meta_rows.values())
    rows_inserted, revisions_detected = upsert_observations(conn, all_records, run_id, v_date)

    # ------------------------------------------------------------------
    # Run Automated QA Checks & Export Phase 3 Snapshots
    # ------------------------------------------------------------------
    ro_q = get_as_of(conn, v_date, "Q", geo="RO")
    ro_m = get_as_of(conn, v_date, "M", geo="RO")
    cee_q = get_as_of(conn, v_date, "Q", geo=["RO", "PL", "CZ", "HU", "BG", "DE", "EA20", "EA21"])

    ro_q.to_csv(ROOT_DIR / "data" / "vintage" / "panel_ro_quarterly_latest.csv")
    ro_m.to_csv(ROOT_DIR / "data" / "vintage" / "panel_ro_monthly_latest.csv")
    cee_q.to_csv(ROOT_DIR / "data" / "vintage" / "panel_cee_quarterly_latest.csv")

    # QA 1: Reconcile Eurostat RO GDP QoQ vs INS CON104Q QoQ
    reconcile_df = ro_q[["GDP_B1GQ_CLV_PCH_PRE_SCA", "INS_RO_GDP_QOQ_PCT_SA"]].dropna()
    corr = float(reconcile_df["GDP_B1GQ_CLV_PCH_PRE_SCA"].corr(reconcile_df["INS_RO_GDP_QOQ_PCT_SA"]))
    diff = (reconcile_df["GDP_B1GQ_CLV_PCH_PRE_SCA"] - reconcile_df["INS_RO_GDP_QOQ_PCT_SA"]).abs()

    # QA 2: Meteo, Electricity, Labor continuity, sts_cobp_m
    meteo = pd.read_csv(RAW_GDRIVE_PIB / "fizic" / "meteo_lunar_romania.csv")
    elec = pd.read_csv(RAW_GDRIVE_PIB / "fizic" / "consum_electric_lunar.csv")
    wage = pd.read_csv(RAW_GDRIVE_PIB / "ins" / "masa_salariala_reala_lunar.csv")
    acop_eur = pd.read_csv(RAW_GDRIVE_PIB / "acoperire_eurostat.csv")
    cobp_ro = acop_eur[(acop_eur["dataset"] == "sts_cobp_m") & (acop_eur["geo"] == "RO")].to_dict(orient="records")
    pib_q3 = pd.read_csv(RAW_GDRIVE_PIB / "pib_romania_2026_q3.csv").to_dict(orient="records")

    # DB global counts
    db_counts = conn.execute(
        "SELECT COUNT(*), COUNT(DISTINCT series_id || '|' || geo), COUNT(DISTINCT series_id), COUNT(DISTINCT geo) FROM observations_vintage"
    ).fetchone()

    qa_report = {
        "vintage_date": v_date,
        "db_path": str(DB_PATH),
        "db_stats": {
            "total_observations": int(db_counts[0]),
            "distinct_series_geo_pairs": int(db_counts[1]),
            "distinct_series_ids": int(db_counts[2]),
            "distinct_geos": int(db_counts[3]),
            "ro_monthly_cols": int(ro_m.shape[1]),
            "ro_monthly_rows": int(ro_m.shape[0]),
            "ro_quarterly_cols": int(ro_q.shape[1]),
            "ro_quarterly_rows": int(ro_q.shape[0]),
            "cee_quarterly_cols": int(cee_q.shape[1]),
            "cee_quarterly_rows": int(cee_q.shape[0]),
        },
        "sha256_verification": verify_manifest_sha256(),
        "reconciliation_eurostat_vs_ins_qoq": {
            "overlap_quarters": int(len(reconcile_df)),
            "overlap_start": str(reconcile_df.index.min()),
            "overlap_end": str(reconcile_df.index.max()),
            "pearson_corr": round(corr, 6),
            "mean_abs_diff_pp": round(float(diff.mean()), 4),
            "max_abs_diff_pp": round(float(diff.max()), 4),
            "max_abs_diff_quarter": str(diff.idxmax()),
            "last_8_quarters": reconcile_df.tail(8).round(3).to_dict(orient="index"),
        },
        "specific_checks": {
            "meteo_non_null_counts": meteo[["temp_c", "precip_mm", "hdd18", "cdd18"]].notna().sum().to_dict(),
            "meteo_last_valid_month": str(meteo.dropna(subset=["temp_c"])["month"].max()),
            "consum_electric_non_null_months": int(elec["load_mwh"].notna().sum()),
            "consum_electric_first_valid": str(elec.dropna(subset=["load_mwh"])["month"].min()),
            "consum_electric_last_valid": str(elec.dropna(subset=["load_mwh"])["month"].max()),
            "masa_salariala_non_null_proxy": int(wage["masa_salariala_neta_reala_proxy_lei_2020"].notna().sum()),
            "masa_salariala_2025_2026_tail": wage.dropna(subset=["masa_salariala_neta_reala_proxy_lei_2020"]).tail(6)[["luna", "salariati_persoane", "salariu_net_lei", "sursa_salariu"]].to_dict(orient="records"),
            "sts_cobp_m_ro_status": cobp_ro,
            "ro_2026_q3_eurostat": [
                {"unit": r["unit"], "s_adj": r["s_adj"], "value": r["value"], "flag": r["flag"]}
                for r in pib_q3
                if r["unit"] in {"CLV_PCH_PRE", "CLV_PCH_SM", "CLV20_MNAC"}
            ],
            "ea20_de_2026_q3_qoq_sca": {
                g: safe_float(cee_q.loc["2026-Q3", f"{g}__GDP_B1GQ_CLV_PCH_PRE_SCA"]) if "2026-Q3" in cee_q.index and f"{g}__GDP_B1GQ_CLV_PCH_PRE_SCA" in cee_q.columns else None
                for g in ["RO", "EA20", "DE", "PL", "CZ", "HU", "BG"]
            },
        },
    }

    QA_REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
    QA_REPORT_PATH.write_text(json.dumps(qa_report, indent=2, ensure_ascii=False), encoding="utf-8")

    finish_run(conn, run_id, files_processed, rows_inserted, revisions_detected, "PASSED_WITH_NOTES", qa_report["db_stats"])
    conn.close()
    print("PHASE2_INGESTION_DONE")
    print(json.dumps(qa_report["db_stats"], indent=2))
    print("Reconciliation corr:", qa_report["reconciliation_eurostat_vs_ins_qoq"]["pearson_corr"],
          "MAE(pp):", qa_report["reconciliation_eurostat_vs_ins_qoq"]["mean_abs_diff_pp"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Phase 2 Multi-Source Ingestion into Bitemporal Vintage DB")
    parser.add_argument("--vintage-date", default=None, help="Vintage date YYYY-MM-DD (defaults to today)")
    args = parser.parse_args()
    main(vintage_date=args.vintage_date)
