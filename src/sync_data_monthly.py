"""Monthly multi-source data synchronizer for Romania GDP Nowcasting & Forecasting.

Synchronizes:
1. OneDrive Date macro files -> data/raw/onedrive/
2. Google Drive AI/Data folders -> data/raw/gdrive/{date_pib, core_macro}/ (via `gdrive readonly`)
3. Public Macro APIs (Eurostat REST 1.0, BNR FX XML, Open-Meteo HDD/CDD) -> data/raw/api_live/public_api_latest.csv

Writes structured sync report to outputs/production/last_sync_report.json.
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import os
import shutil
import subprocess
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import yaml

ROOT_DIR = Path(__file__).resolve().parents[1]
CONFIG_PATH = ROOT_DIR / "config" / "project_config.yaml"
RAW_ONEDRIVE = ROOT_DIR / "data" / "raw" / "onedrive"
RAW_GDRIVE_PIB = ROOT_DIR / "data" / "raw" / "gdrive" / "date_pib"
RAW_GDRIVE_CORE = ROOT_DIR / "data" / "raw" / "gdrive" / "core_macro"
API_LIVE_CSV = ROOT_DIR / "data" / "raw" / "api_live" / "public_api_latest.csv"
SYNC_REPORT_JSON = ROOT_DIR / "outputs" / "production" / "last_sync_report.json"

ONEDRIVE_FILES = [
    "Date_macro_financiare.xlsx",
    "Date_macro_financiare.csv",
    "Date_macro_financiare_zilnic.csv",
    "Preturi_zilnice_energie_OPCOM.xlsx",
    "Preturi_zilnice_titluri_stat_BNR.xlsx",
]


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def sync_onedrive(cfg: dict[str, Any]) -> dict[str, Any]:
    """Copy updated OneDrive files from local OneDrive folder into data/raw/onedrive/."""
    src_dir = Path(cfg["existing_data_sources"]["onedrive_macro_dir"])
    RAW_ONEDRIVE.mkdir(parents=True, exist_ok=True)
    try:
        exists = src_dir.exists()
    except OSError as exc:
        return {"status": f"ACCESS_DENIED: {exc}", "source_dir": str(src_dir), "updated": [], "unchanged": []}
    if not exists:
        return {"status": "UNAVAILABLE", "source_dir": str(src_dir), "updated": [], "unchanged": []}

    updated: list[str] = []
    unchanged: list[str] = []
    missing: list[str] = []

    for fname in ONEDRIVE_FILES:
        src = src_dir / fname
        dst = RAW_ONEDRIVE / fname
        if not src.exists():
            missing.append(fname)
            continue
        if dst.exists() and dst.stat().st_size == src.stat().st_size and _sha256(dst) == _sha256(src):
            unchanged.append(fname)
        else:
            shutil.copy2(src, dst)
            updated.append(fname)

    return {
        "status": "OK",
        "source_dir": str(src_dir),
        "updated": updated,
        "unchanged": unchanged,
        "missing": missing,
    }


def _gdrive_ls_json(folder_id: str) -> list[dict[str, Any]]:
    """Run `gdrive readonly ls FOLDER_ID` and parse JSON/tab output."""
    cmd = ["gdrive", "readonly", "ls", folder_id, "--json"]
    res = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
    if res.returncode != 0:
        # Retry without --json if older flag formatting applies
        cmd2 = ["gdrive", "readonly", "ls", folder_id]
        res2 = subprocess.run(cmd2, capture_output=True, text=True, timeout=60)
        if res2.returncode != 0:
            raise RuntimeError(res.stderr.strip() or res2.stderr.strip() or "gdrive ls failed")
        items = []
        for line in res2.stdout.splitlines():
            parts = line.strip().split()
            if len(parts) >= 2 and len(parts[0]) > 15:
                items.append({"id": parts[0], "name": parts[-1], "mimeType": ""})
        return items

    payload = json.loads(res.stdout)
    if isinstance(payload, list):
        return payload
    return payload.get("files", payload.get("items", []))


def _gdrive_download_file(file_id: str, dest: Path) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    cmd = ["gdrive", "readonly", "download", file_id, "--out", str(dest)]
    res = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
    if res.returncode != 0:
        raise RuntimeError(res.stderr.strip() or f"gdrive download failed for {file_id}")


def sync_gdrive(cfg: dict[str, Any]) -> dict[str, Any]:
    """Download updated macro files from Google Drive AI/Data folders via `gdrive readonly`."""
    if shutil.which("gdrive") is None:
        return {"status": "CLI_MISSING", "downloaded": [], "errors": []}

    subfolders = cfg["existing_data_sources"]["google_drive"]["subfolders"]
    downloaded: list[str] = []
    errors: list[str] = []

    core_targets = {
        subfolders["executie_bugetara"]: "Executie_bugetara_2006_prezent.xlsx",
        subfolders["sector_bancar"]: "Sector_bancar_Romania.xlsx",
        subfolders["sector_extern"]: "Sector_extern_Romania.xlsx",
    }

    for fid, target_name in core_targets.items():
        try:
            items = _gdrive_ls_json(fid)
            for it in items:
                if it.get("name") == target_name:
                    dest = RAW_GDRIVE_CORE / target_name
                    _gdrive_download_file(it["id"], dest)
                    downloaded.append(f"core_macro/{target_name}")
        except Exception as exc:
            errors.append(f"core_macro/{target_name}: {exc}")

    # Sync top-level CSV/XLSX files & known subdirectories (ins, public, fizic, refinitiv) in date_pib
    try:
        date_pib_id = subfolders["date_pib"]
        top_items = _gdrive_ls_json(date_pib_id)
        for it in top_items:
            name = str(it.get("name", ""))
            mime = str(it.get("mimeType", ""))
            if mime == "application/vnd.google-apps.folder" or name in {"ins", "public", "fizic", "refinitiv"}:
                if name in {"ins", "public", "fizic", "refinitiv"}:
                    try:
                        sub_items = _gdrive_ls_json(it["id"])
                        for sit in sub_items:
                            sname = str(sit.get("name", ""))
                            if sname.endswith((".csv", ".xlsx")):
                                _gdrive_download_file(sit["id"], RAW_GDRIVE_PIB / name / sname)
                                downloaded.append(f"date_pib/{name}/{sname}")
                    except Exception as exc:
                        errors.append(f"date_pib/{name}: {exc}")
            elif name.endswith((".csv", ".xlsx")):
                _gdrive_download_file(it["id"], RAW_GDRIVE_PIB / name)
                downloaded.append(f"date_pib/{name}")
    except Exception as exc:
        errors.append(f"date_pib: {exc}")

    status = "OK" if not errors else ("PARTIAL" if downloaded else "ERROR")
    return {"status": status, "downloaded_count": len(downloaded), "downloaded": downloaded, "errors": errors}


def _fetch_json(url: str, timeout: int = 35) -> dict[str, Any]:
    req = urllib.request.Request(url, headers={"User-Agent": "RomaniaGDPForecast/6.0"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _decode_jsonstat(data: dict[str, Any]) -> list[dict[str, Any]]:
    """Decode Eurostat JSON-stat 2.0 response into flat dict rows."""
    dims = data.get("id", [])
    sizes = data.get("size", [])
    if not dims or not sizes:
        return []
    dim_maps: list[dict[int, str]] = []
    for d in dims:
        idx_map = data["dimension"][d]["category"]["index"]
        if isinstance(idx_map, list):
            dim_maps.append({i: str(code) for i, code in enumerate(idx_map)})
        else:
            dim_maps.append({int(pos): str(code) for code, pos in idx_map.items()})

    vals = data.get("value", {})
    if isinstance(vals, list):
        items = [(i, v) for i, v in enumerate(vals) if v is not None]
    else:
        items = [(int(k), v) for k, v in vals.items() if v is not None]

    shape = tuple(sizes)
    out: list[dict[str, Any]] = []
    for flat_idx, val in items:
        coords = np.unravel_index(flat_idx, shape)
        row = {dims[ax]: dim_maps[ax].get(int(pos), "") for ax, pos in enumerate(coords)}
        row["_value"] = float(val)
        out.append(row)
    return out


def _norm_time(t: str) -> str:
    t = str(t).strip()
    if len(t) == 6 and "Q" in t:  # 2026Q3 -> 2026-Q3
        return f"{t[:4]}-{t[4:]}"
    if len(t) == 7 and "M" in t:  # 2026M11 -> 2026-11
        return t.replace("M", "-")
    return t


def sync_public_apis() -> dict[str, Any]:
    """Fetch latest observations from Eurostat, BNR FX XML, and Open-Meteo Archive."""
    records: list[dict[str, Any]] = []
    sources_status: dict[str, str] = {}

    euro_base = "https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data"

    # 1. Eurostat namq_10_gdp (RO, EA20, DE, PL, CZ, HU, BG)
    try:
        q_params = [
            ("lang", "EN"),
            ("unit", "CLV_PCH_PRE"),
            ("s_adj", "SCA"),
            ("na_item", "B1GQ"),
            ("sinceTimePeriod", "2024-Q1"),
        ] + [("geo", g) for g in ["RO", "EA20", "DE", "PL", "CZ", "HU", "BG"]]
        url = f"{euro_base}/namq_10_gdp?{urllib.parse.urlencode(q_params)}"
        for r in _decode_jsonstat(_fetch_json(url)):
            records.append({
                "series_id": "GDP_B1GQ_CLV_PCH_PRE_SCA",
                "geo": r["geo"],
                "frequency": "Q",
                "reference_period": _norm_time(r["time"]),
                "value": r["_value"],
                "unit": "PC_PRE",
                "s_adj": "SCA",
                "source_institution": "Eurostat API",
                "source_code": "namq_10_gdp",
            })
        sources_status["eurostat_namq_10_gdp"] = "OK"
    except Exception as exc:
        sources_status["eurostat_namq_10_gdp"] = f"ERR: {exc}"

    # 2. Eurostat ei_bssi_m_r2 (ESI & Sector Confidence for RO, DE, EA20, EA21)
    try:
        m_params = [
            ("lang", "EN"),
            ("s_adj", "SA"),
            ("sinceTimePeriod", "2024-01"),
        ] + [("indic", ind) for ind in ["BS-ESI-I", "BS-ICI-BAL", "BS-SCI-BAL", "BS-RCI-BAL", "BS-CCI-BAL", "BS-CSMCI-BAL"]] + [("geo", g) for g in ["RO", "DE", "EA20", "EA21"]]
        url = f"{euro_base}/ei_bssi_m_r2?{urllib.parse.urlencode(m_params)}"
        for r in _decode_jsonstat(_fetch_json(url)):
            records.append({
                "series_id": f"ECFIN_{r['indic']}",
                "geo": r["geo"],
                "frequency": "M",
                "reference_period": _norm_time(r["time"]),
                "value": r["_value"],
                "unit": "BAL",
                "s_adj": "SA",
                "source_institution": "Eurostat API",
                "source_code": "ei_bssi_m_r2",
            })
        sources_status["eurostat_ei_bssi_m_r2"] = "OK"
    except Exception as exc:
        sources_status["eurostat_ei_bssi_m_r2"] = f"ERR: {exc}"

    # 3. Eurostat sts_inpr_m (Industrial Production B-D, SCA)
    try:
        i_params = [
            ("lang", "EN"),
            ("nace_r2", "B-D"),
            ("unit", "I21"),
            ("s_adj", "SCA"),
            ("sinceTimePeriod", "2024-01"),
        ] + [("geo", g) for g in ["RO", "DE", "EA20"]]
        url = f"{euro_base}/sts_inpr_m?{urllib.parse.urlencode(i_params)}"
        for r in _decode_jsonstat(_fetch_json(url)):
            records.append({
                "series_id": "IPI_I21_B-D",
                "geo": r["geo"],
                "frequency": "M",
                "reference_period": _norm_time(r["time"]),
                "value": r["_value"],
                "unit": "I21",
                "s_adj": "SCA",
                "source_institution": "Eurostat API",
                "source_code": "sts_inpr_m",
            })
        sources_status["eurostat_sts_inpr_m"] = "OK"
    except Exception as exc:
        sources_status["eurostat_sts_inpr_m"] = f"ERR: {exc}"

    # 4. Eurostat une_rt_m (Unemployment SA RO)
    try:
        u_params = [
            ("lang", "EN"),
            ("age", "TOTAL"),
            ("sex", "T"),
            ("unit", "PC_ACT"),
            ("s_adj", "SA"),
            ("geo", "RO"),
            ("sinceTimePeriod", "2024-01"),
        ]
        url = f"{euro_base}/une_rt_m?{urllib.parse.urlencode(u_params)}"
        for r in _decode_jsonstat(_fetch_json(url)):
            records.append({
                "series_id": "OD_RO_UNEMPLOYMENT_SA",
                "geo": "RO",
                "frequency": "M",
                "reference_period": _norm_time(r["time"]),
                "value": r["_value"],
                "unit": "PC_ACT",
                "s_adj": "SA",
                "source_institution": "Eurostat API",
                "source_code": "une_rt_m",
            })
        sources_status["eurostat_une_rt_m"] = "OK"
    except Exception as exc:
        sources_status["eurostat_une_rt_m"] = f"ERR: {exc}"

    # 5. BNR FX XML (latest EUR/RON)
    try:
        req = urllib.request.Request("https://www.bnr.ro/nbrfxrates.xml", headers={"User-Agent": "RomaniaGDPForecast/6.0"})
        with urllib.request.urlopen(req, timeout=20) as resp:
            xml_txt = resp.read().decode("utf-8")
        root = ET.fromstring(xml_txt)
        ns = {"bnr": "http://www.bnr.ro/xsd"}
        cube = root.find(".//bnr:Cube", ns)
        if cube is not None:
            ref_date = cube.attrib.get("date", "")
            for rate in cube.findall("bnr:Rate", ns):
                if rate.attrib.get("currency") == "EUR" and rate.text:
                    records.append({
                        "series_id": "OD_RO_EURRON",
                        "geo": "RO",
                        "frequency": "M",
                        "reference_period": ref_date[:7],
                        "value": float(rate.text),
                        "unit": "RON",
                        "s_adj": "NSA",
                        "source_institution": "BNR XML",
                        "source_code": "EUR",
                    })
        sources_status["bnr_fx_xml"] = "OK"
    except Exception as exc:
        sources_status["bnr_fx_xml"] = f"ERR: {exc}"

    # 6. Open-Meteo Archive Bucharest HDD18 / CDD18 (recent 90 days -> complete prior months)
    try:
        end_dt = (dt.date.today() - dt.timedelta(days=5)).isoformat()
        start_dt = (dt.date.today() - dt.timedelta(days=95)).strftime("%Y-%m-01")
        om_url = (
            "https://archive-api.open-meteo.com/v1/archive?"
            f"latitude=44.4268&longitude=26.1025&start_date={start_dt}&end_date={end_dt}"
            "&daily=temperature_2m_mean&timezone=Europe%2FBucharest"
        )
        om = _fetch_json(om_url)
        daily = om.get("daily", {})
        dates = daily.get("time", [])
        temps = daily.get("temperature_2m_mean", [])
        if dates and temps:
            df_t = pd.DataFrame({"date": dates, "temp": temps}).dropna()
            df_t["month"] = df_t["date"].astype(str).str.slice(0, 7)
            df_t["hdd18"] = np.maximum(18.0 - df_t["temp"].astype(float), 0.0)
            df_t["cdd18"] = np.maximum(df_t["temp"].astype(float) - 18.0, 0.0)
            for m_str, grp in df_t.groupby("month"):
                if len(grp) >= 20:
                    for sid, val in [("hdd18", grp["hdd18"].sum()), ("cdd18", grp["cdd18"].sum())]:
                        records.append({
                            "series_id": sid,
                            "geo": "RO",
                            "frequency": "M",
                            "reference_period": str(m_str),
                            "value": round(float(val), 2),
                            "unit": "degree_days",
                            "s_adj": "NSA",
                            "source_institution": "Open-Meteo",
                            "source_code": "archive",
                        })
        sources_status["open_meteo"] = "OK"
    except Exception as exc:
        sources_status["open_meteo"] = f"ERR: {exc}"

    API_LIVE_CSV.parent.mkdir(parents=True, exist_ok=True)
    if records:
        df_out = pd.DataFrame(records).drop_duplicates(subset=["series_id", "geo", "reference_period"], keep="last")
        df_out.to_csv(API_LIVE_CSV, index=False)

    return {
        "rows_fetched": len(records),
        "sources_status": sources_status,
        "output_csv": str(API_LIVE_CSV),
    }


def run_sync(
    skip_onedrive: bool = False,
    skip_gdrive: bool = False,
    skip_apis: bool = False,
) -> dict[str, Any]:
    cfg = yaml.safe_load(CONFIG_PATH.read_text(encoding="utf-8"))
    report: dict[str, Any] = {
        "sync_timestamp": dt.datetime.now().isoformat(timespec="seconds"),
        "onedrive": {"status": "SKIPPED"} if skip_onedrive else sync_onedrive(cfg),
        "gdrive": {"status": "SKIPPED"} if skip_gdrive else sync_gdrive(cfg),
        "public_apis": {"status": "SKIPPED"} if skip_apis else sync_public_apis(),
    }
    SYNC_REPORT_JSON.parent.mkdir(parents=True, exist_ok=True)
    SYNC_REPORT_JSON.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    return report


def _parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Synchronize OneDrive, Google Drive, and Public APIs for Romania GDP Model")
    p.add_argument("--skip-onedrive", action="store_true")
    p.add_argument("--skip-gdrive", action="store_true")
    p.add_argument("--skip-apis", action="store_true")
    return p.parse_args()


if __name__ == "__main__":
    args = _parse_args()
    rep = run_sync(skip_onedrive=args.skip_onedrive, skip_gdrive=args.skip_gdrive, skip_apis=args.skip_apis)
    print(json.dumps(rep, indent=2, ensure_ascii=False))
