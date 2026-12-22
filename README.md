# Model de Prognoză și Nowcasting a PIB-ului României

Sistem multi-model (DFM, U-MIDAS, Bridge Bottom-Up, BVAR GLP + Lenza–Primiceri, ElasticNet, Panel CEE ML, Ensemble MinT și Growth-at-Risk) pentru estimarea în timp real (*nowcasting*) și prognoza pe termen scurt și mediu a PIB-ului României.

- **Site Interactiv GitHub Pages:** https://adicodirlasu.github.io/ro-gdp-model/
- **Repository GitHub:** https://github.com/adicodirlasu/ro-gdp-model

---

## Documentație și Livrabile Curente

- **Deep Research (Blueprint Tehnic Complet):**
  - Markdown: [deep_research_model_forecast_pib_romania.md](file:///Users/adicodirlasu/Library/CloudStorage/OneDrive-Personal/My Work/Professional/AI/GDP Model/Gemini/deep_research_model_forecast_pib_romania.md)
  - PDF: [deep_research_model_forecast_pib_romania.pdf](file:///Users/adicodirlasu/Library/CloudStorage/OneDrive-Personal/My Work/Professional/AI/GDP Model/Gemini/deep_research_model_forecast_pib_romania.pdf)
- **Faza 1 — Scop, Guvernanță & Audit Date:**
  - Specificații ținte, KPI-uri și protocol *Expert Overlay*: [docs/faza1_specificatii_si_guvernanta.md](file:///Users/adicodirlasu/Library/CloudStorage/OneDrive-Personal/My Work/Professional/AI/GDP Model/Gemini/docs/faza1_specificatii_si_guvernanta.md)
  - Auditul inițial al datelor și Gap Analysis: [docs/faza1_audit_date_si_gap_analysis.md](file:///Users/adicodirlasu/Library/CloudStorage/OneDrive-Personal/My Work/Professional/AI/GDP Model/Gemini/docs/faza1_audit_date_si_gap_analysis.md)
- **Faza 2 — Ingestie Multi-Sursă, Vintage DB & QA:**
  - Raport verificare `AI/Data/Date PIB` și ingestie: [docs/faza2_raport_verificare_si_ingestie.md](file:///Users/adicodirlasu/Library/CloudStorage/OneDrive-Personal/My Work/Professional/AI/GDP Model/Gemini/docs/faza2_raport_verificare_si_ingestie.md)
  - Raport QA JSON: [outputs/phase2_qa_report.json](file:///Users/adicodirlasu/Library/CloudStorage/OneDrive-Personal/My Work/Professional/AI/GDP Model/Gemini/outputs/phase2_qa_report.json)
- **Faza 3 — Preprocesare Econometrică & EDA:**
  - Raport preprocesare, ajustare sezonieră & climatică, ADF/KPSS și top predictori: [docs/faza3_raport_preprocesare_si_eda.md](file:///Users/adicodirlasu/Library/CloudStorage/OneDrive-Personal/My Work/Professional/AI/GDP Model/Gemini/docs/faza3_raport_preprocesare_si_eda.md)
  - Diagnostice EDA JSON: [outputs/phase3_eda_diagnostics.json](file:///Users/adicodirlasu/Library/CloudStorage/OneDrive-Personal/My Work/Professional/AI/GDP Model/Gemini/outputs/phase3_eda_diagnostics.json)
- **Faza 4 — Suite Multi-Model & Prognoza Live (`2026-Q4` – `2028-Q4`):**
  - Raport rezultate modele, scenarii BVAR, MinT și Growth-at-Risk: [docs/faza4_rezultate_modele_si_prognoza.md](file:///Users/adicodirlasu/Library/CloudStorage/OneDrive-Personal/My Work/Professional/AI/GDP Model/Gemini/docs/faza4_rezultate_modele_si_prognoza.md)
  - Tabel prognoze CSV: [outputs/phase4_forecast_table.csv](file:///Users/adicodirlasu/Library/CloudStorage/OneDrive-Personal/My Work/Professional/AI/GDP Model/Gemini/outputs/phase4_forecast_table.csv)
  - News Decomposition `2026-Q4`: [outputs/phase4_news_decomposition_2026Q4.csv](file:///Users/adicodirlasu/Library/CloudStorage/OneDrive-Personal/My Work/Professional/AI/GDP Model/Gemini/outputs/phase4_news_decomposition_2026Q4.csv)
  - Diagnostice complete JSON: [outputs/phase4_forecasts_and_diagnostics.json](file:///Users/adicodirlasu/Library/CloudStorage/OneDrive-Personal/My Work/Professional/AI/GDP Model/Gemini/outputs/phase4_forecasts_and_diagnostics.json)

- **Faza 5 — Backtesting Pseudo-Real-Time & Validare Statistică:**
  - Raport evaluare (`M1/M2/M3/PRE_FLASH`, DM-HLN, Clark–West, MCS 90%, CRPS, PIT, GaR): [docs/faza5_raport_backtesting_si_teste_statistice.md](file:///Users/adicodirlasu/Library/CloudStorage/OneDrive-Personal/My%20Work/Professional/AI/GDP%20Model/Gemini/docs/faza5_raport_backtesting_si_teste_statistice.md)
  - Predicții pseudo-real-time CSV: [outputs/phase5_backtest_predictions.csv](file:///Users/adicodirlasu/Library/CloudStorage/OneDrive-Personal/My%20Work/Professional/AI/GDP%20Model/Gemini/outputs/phase5_backtest_predictions.csv)
  - Tabel metrici & teste CSV: [outputs/phase5_metrics_table.csv](file:///Users/adicodirlasu/Library/CloudStorage/OneDrive-Personal/My%20Work/Professional/AI/GDP%20Model/Gemini/outputs/phase5_metrics_table.csv)
  - Sumar statistic JSON: [outputs/phase5_backtest_summary.json](file:///Users/adicodirlasu/Library/CloudStorage/OneDrive-Personal/My%20Work/Professional/AI/GDP%20Model/Gemini/outputs/phase5_backtest_summary.json)
- **Faza 6 — Operaționalizare Producție, Guvernanță & Dashboard Executiv:**
  - Manual operațional și protocol *Expert Judgment Overlay*: [docs/faza6_manual_operationalizare_si_guvernanta.md](file:///Users/adicodirlasu/Library/CloudStorage/OneDrive-Personal/My%20Work/Professional/AI/GDP%20Model/Gemini/docs/faza6_manual_operationalizare_si_guvernanta.md)
  - Dashboard HTML (grafice vectoriale SVG offline): [outputs/production/dashboard_pib_romania.html](file:///Users/adicodirlasu/Library/CloudStorage/OneDrive-Personal/My%20Work/Professional/AI/GDP%20Model/Gemini/outputs/production/dashboard_pib_romania.html)
  - Buletin lunar Markdown: [outputs/production/buletin_lunar_prognoza_pib.md](file:///Users/adicodirlasu/Library/CloudStorage/OneDrive-Personal/My%20Work/Professional/AI/GDP%20Model/Gemini/outputs/production/buletin_lunar_prognoza_pib.md)
  - Prognoză producție CSV & JSON: [outputs/production/latest_forecast_table.csv](file:///Users/adicodirlasu/Library/CloudStorage/OneDrive-Personal/My%20Work/Professional/AI/GDP%20Model/Gemini/outputs/production/latest_forecast_table.csv), [outputs/production/latest_forecast_report.json](file:///Users/adicodirlasu/Library/CloudStorage/OneDrive-Personal/My%20Work/Professional/AI/GDP%20Model/Gemini/outputs/production/latest_forecast_report.json)
- **Publicație Academică & Prezentare Executivă:**
  - Research Paper PDF (Literatură, Ecuații MathML, Date, Teste Statistice & Rezultate — 13 pagini): [research_paper_pib_romania.pdf](file:///Users/adicodirlasu/Library/CloudStorage/OneDrive-Personal/My%20Work/Professional/AI/GDP%20Model/Gemini/research_paper_pib_romania.pdf)
  - Prezentare PowerPoint (`.pptx`, 14 slide-uri 16:9 OOXML + grafice High-DPI): [prezentare_model_pib_romania.pptx](file:///Users/adicodirlasu/Library/CloudStorage/OneDrive-Personal/My%20Work/Professional/AI/GDP%20Model/Gemini/prezentare_model_pib_romania.pptx)

---

## Rulare Pipeline-uri (`src/`)

```bash
# Faza 2: Ingestie multi-sursă în Vintage DB & snapshot-uri
python3 src/ingest_phase2.py

# Faza 3: Ajustare sezonieră & climatică, staționaritate, EDA și export dataset-uri
python3 src/preprocess_eda_phase3.py

# Faza 4: Rulare suite multi-model (MVP, DFM, BVAR GLP, ML, Ensemble, MinT, GaR)
python3 src/run_phase4.py

# Faza 5: Backtesting pseudo-real-time (55 trimestre x 4 etape) & teste DM / CW / MCS / CRPS / PIT
python3 src/backtest_phase5.py

# Faza 6: Rulare pipeline complet de producție (Overlay + Monitoring + Audit SQLite + Dashboard HTML/MD)
python3 src/run_production_pipeline.py

# Automatizare Lunară Completă (Sync OneDrive/GDrive/Eurostat/BNR/Open-Meteo + Ingestie + Preprocesare + Prognoză + PDF + PPTX + Site)
python3 src/run_monthly_update.py

# Regenerare site static GitHub Pages (site/)
python3 src/build_website.py

# Testare automată suite producție și securitate site
python3 -m unittest discover -s tests -v
```

---

## Stadiul Roadmap-ului

- [x] **Deep Research & Blueprint Arhitectural** (Markdown + PDF)
- [x] **Faza 1 (S1–S2):** Definire ținte, KPI, guvernanță, calendar comunicate, audit și Gap Analysis
- [x] **Faza 2 (S2–S4):** Ingestie completă în `data/vintage/macro_vintage.sqlite`, verificare QA și snapshot-uri Faza 3
- [x] **Faza 3 (S4–S5):** Preprocesare econometrică, ajustare sezonieră & climatică, teste ADF/KPSS și EDA
- [x] **Faza 4 (S6–S10):** Dezvoltare iterativă (MVP → Block-DFM → BVAR GLP → ElasticNet & Panel CEE → Ensemble MinT & Growth-at-Risk)
- [x] **Faza 5 (S10–S12):** Backtesting *pseudo-real-time* (`M1/M2/M3/Pre-Semnal`) și teste statistice DM / Clark–West / MCS
- [x] **Faza 6 (S12–S14):** Operaționalizare automată și *Expert Judgment Overlay*
