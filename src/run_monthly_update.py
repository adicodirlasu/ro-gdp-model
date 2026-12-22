"""Unified Monthly Update Orchestrator for the Romania GDP Model (v6.0.0).

Executes the full monthly cycle end-to-end:
1. Data sync (OneDrive + Google Drive + Eurostat/BNR/Open-Meteo APIs) via src/sync_data_monthly.py
2. Phase 2 ingestion into SQLite Vintage DB (src/ingest_phase2.py --vintage-date <date>)
3. Phase 3 preprocessing & EDA (src/preprocess_eda_phase3.py --vintage-date <date>)
4. Phase 6 production forecast, drift monitoring, overlays & SQLite audit (src/run_production_pipeline.py)
5. Charts (PNG+SVG), Research Paper HTML/PDF, PowerPoint PPTX, and GitHub Pages static site regeneration
6. Generates Markdown executive email summary at outputs/production/monthly_email_summary.md
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

SRC_DIR = Path(__file__).resolve().parent
ROOT_DIR = SRC_DIR.parent
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

PROD_DIR = ROOT_DIR / "outputs" / "production"
CHROME_BIN = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
EMAIL_SUMMARY_MD = PROD_DIR / "monthly_email_summary.md"


def _fmt(v: Any, digits: int = 2, sign: bool = False) -> str:
    if v is None:
        return "—"
    fv = float(v)
    fmt = f"{fv:+.{digits}f}" if sign else f"{fv:.{digits}f}"
    return fmt.replace(".", ",")


def build_monthly_email_summary(
    report: dict[str, Any],
    sync_report: dict[str, Any] | None,
    qa_report: dict[str, Any] | None,
    out_path: Path = EMAIL_SUMMARY_MD,
) -> Path:
    """Create concise Romanian Markdown summary ready for Gmail sending or draft creation."""
    ctx = report["context"]
    t0_q = ctx["forecast_quarter"]
    t0_pure = report["overlay_summary"]["pure_t0"]
    t0_final = report["overlay_summary"]["final_t0"]
    ann = report["annual_gdp"]["ensemble_final"]
    gar = report["growth_at_risk"]
    vin = report["monitoring"]["vintage"]
    drift = report["monitoring"]["drift"]

    sync_lines = ["- Sincronizare sărită (`--skip-sync`)."]
    if sync_report:
        od = sync_report.get("onedrive", {})
        gd = sync_report.get("gdrive", {})
        ap = sync_report.get("public_apis", {})
        sync_lines = [
            f"- **OneDrive:** status `{od.get('status')}`, fișiere actualizate: `{len(od.get('updated', []))}`",
            f"- **Google Drive:** status `{gd.get('status')}`, fișiere descărcate: `{gd.get('downloaded_count', 0)}`",
            f"- **API-uri Publice:** rânduri preluate `{ap.get('rows_fetched', 0)}` ({json.dumps(ap.get('sources_status', {}), ensure_ascii=False)})",
        ]

    db_obs = vin.get("total_observations")
    latest_run = vin.get("latest_ingestion_run") or {}
    rev_cnt = vin.get("revision_alert_count", 0)
    pdf_ok = (ROOT_DIR / "research_paper_pib_romania.pdf").exists()
    pptx_ok = (ROOT_DIR / "prezentare_model_pib_romania.pptx").exists()
    site_ok = (ROOT_DIR / "site" / "index.html").exists()

    md = f"""# Actualizare Lunară Model Prognoză PIB România — {t0_q} ({ctx['inferred_stage']})

**Data rulării:** `{report.get('generated_at')}` | **Vintage DB:** `{vin.get('latest_vintage_date')}` | **Run ID producție:** `{report.get('run_id')}`

## 1. Rezumat Executiv Prognoză
- **Ultimul PIB realizat (INS):** `{ctx['last_actual_gdp_q']}` = `{_fmt(ctx['last_actual_gdp_val'], 2, sign=True)}% QoQ SCA`
- **Nowcast `{t0_q}` (`Ensemble_Pure`):** **`{_fmt(t0_pure, 2, sign=True)}% QoQ`**
- **Nowcast `{t0_q}` (`Ensemble_Final`):** **`{_fmt(t0_final, 2, sign=True)}% QoQ`** (Overlay-uri active: `{len(report['overlay_summary']['applied_overlays'])}`)
- **Prognoză creștere anuală PIB (Ensemble Final):**
  - **2026:** `{_fmt(ann['annual_growth_pct'].get('2026'), 2, sign=True)}%`
  - **2027:** `{_fmt(ann['annual_growth_pct'].get('2027'), 2, sign=True)}%` *(Carry-Over statistic: `{_fmt(ann.get('carry_over_into_2027_pp'), 2, sign=True)} pp`)*
  - **2028:** `{_fmt(ann['annual_growth_pct'].get('2028'), 2, sign=True)}%`
- **Growth-at-Risk (`{t0_q}`):** Probabilitate contracție `P(PIB < 0)` = **`{_fmt(100.0 * float(gar['prob_contraction_lt_0']), 1)}%`** (`P05 = {_fmt(gar['quantiles']['p05'], 2)}%`, `P50 = {_fmt(gar['quantiles']['p50'], 2)}%`, `P90 = {_fmt(gar['quantiles']['p90'], 2)}%`)

## 2. Status Date, Ingestie & Monitorizare
{chr(10).join(sync_lines)}
- **Bază SQLite Bitemporală:** `{db_obs}` observații totale; ultima ingestie: `rows_inserted={latest_run.get('rows_inserted', '—')}`, `revisions_detected={latest_run.get('revisions_detected', '—')}`
- **Monitorizare Drift (ultimii 8Q Ex-COVID):** **`{drift['overall_drift_status']}`** | Alerte majore revizii: `{rev_cnt}`
- **QA Phase 2:** `{qa_report.get('sha256_verification', {}).get('status', 'N/A') if qa_report else 'N/A'}`

## 3. Livrabile Generate Automat
- **Dashboard HTML interactiv (SVG):** `{ROOT_DIR / 'outputs' / 'production' / 'dashboard_pib_romania.html'}`
- **Buletin Markdown:** `{ROOT_DIR / 'outputs' / 'production' / 'buletin_lunar_prognoza_pib.md'}`
- **Tabel CSV prognoze:** `{ROOT_DIR / 'outputs' / 'production' / 'latest_forecast_table.csv'}`
- **Research Paper PDF:** `{ROOT_DIR / 'research_paper_pib_romania.pdf'}` (`{'ACTUALIZAT' if pdf_ok else 'NEGENERAT'}`)
- **Prezentare PowerPoint PPTX:** `{ROOT_DIR / 'prezentare_model_pib_romania.pptx'}` (`{'ACTUALIZAT' if pptx_ok else 'NEGENERAT'}`)
- **Site GitHub Pages (`site/`):** `{ROOT_DIR / 'site' / 'index.html'}` (`{'ACTUALIZAT' if site_ok else 'NEGENERAT'}`) — https://adicodirlasu.github.io/ro-gdp-model/
"""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(md, encoding="utf-8")
    return out_path


def run_monthly_update(
    vintage_date: str | None = None,
    skip_sync: bool = False,
    skip_onedrive: bool = False,
    skip_gdrive: bool = False,
    skip_apis: bool = False,
    skip_ingest: bool = False,
    skip_preprocess: bool = False,
    skip_pdf: bool = False,
    skip_website: bool = False,
    skip_db_log: bool = False,
) -> dict[str, Any]:
    t0 = time.time()
    v_date = vintage_date or dt.date.today().isoformat()

    sync_rep: dict[str, Any] | None = None
    if not skip_sync:
        sync_cmd = [sys.executable, str(SRC_DIR / "sync_data_monthly.py")]
        if skip_onedrive:
            sync_cmd.append("--skip-onedrive")
        if skip_gdrive:
            sync_cmd.append("--skip-gdrive")
        if skip_apis:
            sync_cmd.append("--skip-apis")
        subprocess.run(sync_cmd, cwd=str(ROOT_DIR), check=True)
        sync_json = PROD_DIR / "last_sync_report.json"
        if sync_json.exists():
            sync_rep = json.loads(sync_json.read_text(encoding="utf-8"))

    if not skip_ingest:
        subprocess.run(
            [sys.executable, str(SRC_DIR / "ingest_phase2.py"), "--vintage-date", v_date],
            cwd=str(ROOT_DIR),
            check=True,
        )

    if not skip_preprocess:
        subprocess.run(
            [sys.executable, str(SRC_DIR / "preprocess_eda_phase3.py"), "--vintage-date", v_date],
            cwd=str(ROOT_DIR),
            check=True,
        )

    # Production forecast run
    from run_production_pipeline import run_production_pipeline  # noqa: E402

    report = run_production_pipeline(
        run_ingest=False,
        run_preprocess=False,
        skip_db_log=skip_db_log,
    )

    # Regenerate SVGs, PNG charts (when Chrome works), Research Paper HTML/PDF, and PPTX
    subprocess.run([sys.executable, str(SRC_DIR / "paper_charts.py")], cwd=str(ROOT_DIR), check=True)
    subprocess.run([sys.executable, str(SRC_DIR / "build_research_paper.py")], cwd=str(ROOT_DIR), check=True)

    pdf_status = "SKIPPED"
    if not skip_pdf:
        paper_html = (ROOT_DIR / "outputs" / "paper" / "research_paper_pib_romania.html").resolve()
        paper_pdf = (ROOT_DIR / "research_paper_pib_romania.pdf").resolve()
        res_pdf = subprocess.run(
            [
                CHROME_BIN,
                "--headless=new",
                "--disable-gpu",
                "--no-pdf-header-footer",
                f"--print-to-pdf={paper_pdf}",
                paper_html.as_uri(),
            ],
            capture_output=True,
            text=True,
        )
        pdf_status = "OK" if res_pdf.returncode == 0 else f"CHROME_ERR({res_pdf.returncode})"

    # Ensure existing PNG charts + fresh report data rebuild PPTX cleanly
    subprocess.run([sys.executable, str(SRC_DIR / "build_presentation_pptx.py")], cwd=str(ROOT_DIR), check=True)

    website_status = "SKIPPED"
    if not skip_website:
        subprocess.run([sys.executable, str(SRC_DIR / "build_website.py")], cwd=str(ROOT_DIR), check=True)
        website_status = "OK"

    qa_path = ROOT_DIR / "outputs" / "phase2_qa_report.json"
    qa_rep = json.loads(qa_path.read_text(encoding="utf-8")) if qa_path.exists() else None
    summary_md = build_monthly_email_summary(report, sync_rep, qa_rep)

    return {
        "vintage_date": v_date,
        "runtime_seconds": round(time.time() - t0, 2),
        "forecast_quarter": report["context"]["forecast_quarter"],
        "inferred_stage": report["context"]["inferred_stage"],
        "t0_pure": report["overlay_summary"]["pure_t0"],
        "t0_final": report["overlay_summary"]["final_t0"],
        "pdf_status": pdf_status,
        "website_status": website_status,
        "email_summary_path": str(summary_md),
    }


def _parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Monthly Automated Update for Romania GDP Model")
    p.add_argument("--vintage-date", default=None, help="Override vintage_date YYYY-MM-DD (default: today)")
    p.add_argument("--skip-sync", action="store_true")
    p.add_argument("--skip-onedrive", action="store_true")
    p.add_argument("--skip-gdrive", action="store_true")
    p.add_argument("--skip-apis", action="store_true")
    p.add_argument("--skip-ingest", action="store_true")
    p.add_argument("--skip-preprocess", action="store_true")
    p.add_argument("--skip-pdf", action="store_true")
    p.add_argument("--skip-website", action="store_true")
    p.add_argument("--skip-db-log", action="store_true")
    return p.parse_args()


if __name__ == "__main__":
    args = _parse_args()
    out = run_monthly_update(
        vintage_date=args.vintage_date,
        skip_sync=args.skip_sync,
        skip_onedrive=args.skip_onedrive,
        skip_gdrive=args.skip_gdrive,
        skip_apis=args.skip_apis,
        skip_ingest=args.skip_ingest,
        skip_preprocess=args.skip_preprocess,
        skip_pdf=args.skip_pdf,
        skip_website=args.skip_website,
        skip_db_log=args.skip_db_log,
    )
    print(json.dumps(out, indent=2, ensure_ascii=False))
