# Faza 6 — Manual de Operaționalizare, Automatizare și Guvernanță Producție (`v6.0.0`)

**Proiect:** Sistem de Nowcasting și Prognoză a PIB-ului României  
**Modul principal producție:** [src/run_production_pipeline.py](file:///Users/adicodirlasu/Library/CloudStorage/OneDrive-Personal/My%20Work/Professional/AI/GDP%20Model/Gemini/src/run_production_pipeline.py)  
**Sincronizare & Orchestrare Lunară:** [src/sync_data_monthly.py](file:///Users/adicodirlasu/Library/CloudStorage/OneDrive-Personal/My%20Work/Professional/AI/GDP%20Model/Gemini/src/sync_data_monthly.py), [src/run_monthly_update.py](file:///Users/adicodirlasu/Library/CloudStorage/OneDrive-Personal/My%20Work/Professional/AI/GDP%20Model/Gemini/src/run_monthly_update.py)  
**Testare automată:** [tests/test_production_pipeline.py](file:///Users/adicodirlasu/Library/CloudStorage/OneDrive-Personal/My%20Work/Professional/AI/GDP%20Model/Gemini/tests/test_production_pipeline.py)  

---

## 1. Fluxul Operațional Lunar și Comenzi CLI

Actualizarea lunară completă (sincronizare OneDrive + Google Drive + Eurostat/BNR/Open-Meteo → Vintage DB dinamic → Preprocesare → Prognoză → Dashboard HTML + Research Paper PDF + Prezentare PPTX + Rezumat Gmail) se rulează printr-o singură comandă:

```bash
# Ciclu lunar complet (sincronizare surse + ingestie + preprocesare + prognoza + PDF + PPTX)
python3 src/run_monthly_update.py

# Sincronizare independentă a datelor brute
python3 src/sync_data_monthly.py

# Rulare rapidă pe datele preprocesate curente + logging audit în SQLite
python3 src/run_production_pipeline.py

# Simulare / Dry-Run fără sincronizare sau scriere în SQLite
python3 src/run_monthly_update.py --skip-sync --skip-ingest --skip-preprocess --skip-pdf --skip-db-log --vintage-date 2026-12-06
```

### Cadența automatizată recomandată (`Ziua 16 a fiecărei luni, 09:00 Europe/Bucharest`)
Automatizarea Antigravity **`Actualizare Lunară Model PIB România`** execută întregul flux pe **ziua 16 a fiecărei luni la 09:00 (`Europe/Bucharest`)** — imediat după publicarea IPC, a datelor reale lunare INS (IPI, retail, construcții, servicii) și a Semnalului INS (`T+45z` în lunile februarie, mai, august, noiembrie) — și pregătește rezumatul lunar în Gmail pentru [adicodirlasu@gmail.com](mailto:adicodirlasu@gmail.com).

### Alternativă `cron` local (macOS)
```cron
0 9 16 * * cd "/Users/adicodirlasu/Library/CloudStorage/OneDrive-Personal/My Work/Professional/AI/GDP Model/Gemini" && /usr/bin/python3 src/run_monthly_update.py >> outputs/production/cron.log 2>&1
```

---

## 2. Protocolul `Expert Judgment Overlay` și Auditabilitatea SQLite

Regulile de guvernanță implementate în [src/overlay.py](file:///Users/adicodirlasu/Library/CloudStorage/OneDrive-Personal/My%20Work/Professional/AI/GDP%20Model/Gemini/src/overlay.py) și [config/expert_overlays.yaml](file:///Users/adicodirlasu/Library/CloudStorage/OneDrive-Personal/My%20Work/Professional/AI/GDP%20Model/Gemini/config/expert_overlays.yaml) garantează separarea strictă între modelul econometric (`Ensemble_Pure`) și ajustările calitative (`Ensemble_Final`):

1. **Activarea unui overlay:** editați [config/expert_overlays.yaml](file:///Users/adicodirlasu/Library/CloudStorage/OneDrive-Personal/My%20Work/Professional/AI/GDP%20Model/Gemini/config/expert_overlays.yaml), setați `status: "active"`, completați `target_quarter`, `delta_pp` (limită de siguranță `±3.0 pp`; avertisment peste `±1.5 pp`), `category` (`fiscal`, `agriculture`, `pnrr`, `external`, `monetary`, `other`), `author` și `rationale`, apoi rulați `python3 src/run_production_pipeline.py`.
2. **Stocare bitemporală non-distructivă în `data/vintage/macro_vintage.sqlite`:**
   - `observations_vintage` (`258,288` observații) nu este modificată niciodată la rularea prognozei.
   - `forecast_runs`, `forecast_values` și `expert_overlays_audit` păstrează istoricul complet al fiecărui `run_id` pentru auditul semestrial *Value-Added of Judgment* (`audit_overlay_value_added`).

---

## 3. Monitorizare Drift, Revizii și Reguli de Răspuns (*Playbook*)

Modulul [src/monitoring.py](file:///Users/adicodirlasu/Library/CloudStorage/OneDrive-Personal/My%20Work/Professional/AI/GDP%20Model/Gemini/src/monitoring.py) verifică automat la fiecare rulare:
- **Stabilitatea OOS (*Drift Ratio*):** compară RMSE pe ultimii `8` trimestre Ex-COVID cu RMSE-ul istoric complet din Faza 5 (`OK <= 1.10`, `WATCH > 1.10`, `DRIFT_ALERT > 1.25`). În caz de `DRIFT_ALERT`, se declanșează re-rularea `python3 src/backtest_phase5.py` pentru recalibrarea ponderilor cauzale `Inverse-MSE`.
- **Alerte de revizuire:** citește `revisions_log` din SQLite pentru modificări PIB `>= 0.25 pp` sau revizii lunare majore.
- **Corecții integrate din Faza 5 în Producție:** `BVAR_GLP` rulează strict necondiționat în prognoza centrală (scenariile `EA20` rămân separat în `conditional_scenarios`), iar evaluarea riscurilor de coadă folosește quantilele calibrate **Growth-at-Risk** (`Kupiec POF p > 0.81`).

---

## 4. Livrabile Operaționale Curente (`outputs/production/`)

- [dashboard_pib_romania.html](file:///Users/adicodirlasu/Library/CloudStorage/OneDrive-Personal/My%20Work/Professional/AI/GDP%20Model/Gemini/outputs/production/dashboard_pib_romania.html) — Dashboard executiv HTML offline cu 3 grafice vectoriale SVG (traiectorie PIB & benzi P10–P90, comparație modele `T0`, convergență RMSE Faza 5), tabele News/MinT/Drift și registru Overlay.
- [buletin_lunar_prognoza_pib.md](file:///Users/adicodirlasu/Library/CloudStorage/OneDrive-Personal/My%20Work/Professional/AI/GDP%20Model/Gemini/outputs/production/buletin_lunar_prognoza_pib.md) — Buletin executiv lunar.
- [latest_forecast_table.csv](file:///Users/adicodirlasu/Library/CloudStorage/OneDrive-Personal/My%20Work/Professional/AI/GDP%20Model/Gemini/outputs/production/latest_forecast_table.csv) — Tabel complet `2026-Q4` – `2028-Q4` (`9` trimestre × `18` coloane).
- [latest_forecast_report.json](file:///Users/adicodirlasu/Library/CloudStorage/OneDrive-Personal/My%20Work/Professional/AI/GDP%20Model/Gemini/outputs/production/latest_forecast_report.json) — Raport structurat complet pentru integrare API/BI.
