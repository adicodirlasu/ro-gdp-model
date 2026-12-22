# Faza 2: Raport de Verificare a Datelor (`AI/Data/Date PIB`) și Ingestie în Vintage DB

**Data execuției:** 6 Decembrie 2026  
**Vintage Date canonic:** `2026-12-06`  
**Baza de date bitemporală:** `data/vintage/macro_vintage.sqlite` (SQLite, schema `series_metadata`, `observations_vintage`, `ingestion_runs`, `revisions_log`)  
**Script principal:** `src/ingest_phase2.py`  

---

## 1. Verdictul Verificării `AI/Data/Date PIB`

Folderul încărcat în Google Drive (`AI/Data/Date PIB`, ID: `1YQwILRKkocotZipmKO8amlJxrXFjaOFm`) este de **calitate instituțională ridicată**:
- **Integritate SHA-256:** Toate cele **23 de fișiere** preluate local din `Date PIB` au fost verificate față de `manifest_sha256.csv` cu **23/23 potriviri exacte** (`mismatched: []`).
- **Acoperire completă P0 + P1 + majoritatea P2:** Datele acoperă toate golurile critice identificate în Faza 1:
  - Conturi naționale actualizate până la **`2026-Q3`** pentru România (`+2.1%` QoQ SCA, `+0.5%` YoY NSA, `+0.3%` YoY SCA, flag `p`), Zona Euro (`EA20 = +0.4%`), Germania (`DE = +0.1%`) și panelul CEE (`PL +0.8%`, `CZ +0.6%`, `HU +0.4%`, `BG +0.6%`).
  - Blocul *Soft* complet până în **`2026-11`**: `ei_bssi_m_r2` (ESI + toate sectoarele + EEI), **BCR Romania Manufacturing PMI** (`2023-07` – `2026-11`, 41 luni, 0 lipsă), **CFA România** (`2011-05` – `2026-10`, 186 luni), **Ifo** (inclusiv istoric vintage 57.474 obs), **ZEW**, **PMI Germania/EA**.
  - Blocul *Hard* & *Piața Muncii*: servicii B2B (`sts_sepr_m`, `sts_setu_m`), autorizații construire (`sts_cobp_m`, `RO` ok 3.813 rânduri până în `2026-09`), comenzi noi industrie (`IND102K`, `2005-01` – `2026-09`), turism (`TUR105H`), auto (`DGPCI` + `ACEA`), **Masa salarială reală** (`2000-01` – `2026-09`, cu tranziția CAEN Rev.3 `FOM105I/FOM106G` aplicată curat).
  - Blocul *Fizic, Fiscal & Extern*: consum electric fizic (`Energy-Charts Load MWh`, 109 luni complete `2015-02` – `2026-11`), meteo (`temp_c`, `hdd18`, `cdd18` până în `2026-10`), `gov_10q_ggnfa` (`2026-Q2`), `lc_lci_r2_q` (`2026-Q3`), `IRCC` (`2026-Q4` aplicat), `PNRR` (doar plățile efective `status == 'platit'`).

### Observații QA importante descoperite la inspecție:
1. **`fizic/meteo_lunar_romania.csv` — `precip_mm` are `0` valori nenule:** Temperatura (`temp_c`), `hdd18` și `cdd18` au 238/239 luni populate (până în `2026-10`; `2026-11` este exclus corect deoarece lipsesc zile din finalul lunii), dar coloana `precip_mm` este complet goală (`NaN`). Impact: **nu afectează** ajustarea climatică a consumului electric (care folosește `hdd18`/`cdd18`), dar pentru modelarea satelitară a secetei agricole din T3 va fi necesară o re-extragere a precipitațiilor în Faza 3 (dacă se modelează separat agricultura).
2. **`public/acoperire_public.csv` — Google Trends (`trends`) a eșuat la sursă** (`RetryError` din `trends.google.ro`). Impact: **nul asupra modelelor core** (seria era opțională P2).
3. **Reconcilierea Eurostat (`namq_10_gdp CLV_PCH_PRE SCA`) vs. INS (`CON104Q` din OneDrive):**
   - Pe cele **77 de trimestre comune (`2007-Q2` – `2026-Q2`)**, corelația Pearson este **$r = 0,99984$**, cu o diferență medie absolută de **$0,0315$ pp** și o diferență maximă de $0,1729$ pp (în `2025-Q4`, explicată de rotunjirea la 1 zecimală a Eurostat `CLV_PCH_PRE` și revizuirile ușoare de ajustare sezonieră dintre cele două extrageri).

---

## 2. Rezultatele Ingestiei în `macro_vintage.sqlite`

Pipeline-ul `src/ingest_phase2.py` a unificat într-o singură bază de date bitemporală sursele din `AI/Data/Date PIB`, `AI/Data` (*Sector bancar*, *Sector extern*, *Execuție bugetară*) și OneDrive (`Date_macro_financiare.xlsx/.csv`, serii zilnice agregate lunar):

| Metrică Bază de Date (`macro_vintage.sqlite`) | Valoare Verificată |
| :--- | :---: |
| **Total observații bitemporale stocate** | **258.288** |
| **Perechi distincte `(series_id, geo)`** | **2.052** |
| **Serii unice (`series_id`)** | **410** |
| **Geografii (`geo`)** | **11** (`RO, PL, CZ, HU, BG, DE, EA20, EA21, EA, GLOBAL, US`) |
| **Snapshot `panel_ro_monthly_latest.csv`** | **420 luni × 130 serii** |
| **Snapshot `panel_ro_quarterly_latest.csv`** | **108 trimestre (`2000-Q1` – `2026-Q3`) × 259 serii** |
| **Snapshot `panel_cee_quarterly_latest.csv`** | **108 trimestre × 1.598 coloane (`geo__series_id`)** |

---

## 3. Starea de Pregătire pentru Faza 3 (Preprocesare & EDA)

Toate snapshot-urile curate pentru Faza 3 sunt deja exportate în `data/vintage/`:
- [panel_ro_monthly_latest.csv](file:///Users/adicodirlasu/Library/CloudStorage/OneDrive-Personal/My Work/Professional/AI/GDP Model/Gemini/data/vintage/panel_ro_monthly_latest.csv)
- [panel_ro_quarterly_latest.csv](file:///Users/adicodirlasu/Library/CloudStorage/OneDrive-Personal/My Work/Professional/AI/GDP Model/Gemini/data/vintage/panel_ro_quarterly_latest.csv)
- [panel_cee_quarterly_latest.csv](file:///Users/adicodirlasu/Library/CloudStorage/OneDrive-Personal/My Work/Professional/AI/GDP Model/Gemini/data/vintage/panel_cee_quarterly_latest.csv)
- Raportul QA complet: [phase2_qa_report.json](file:///Users/adicodirlasu/Library/CloudStorage/OneDrive-Personal/My Work/Professional/AI/GDP Model/Gemini/outputs/phase2_qa_report.json)

**Următorul pas (Faza 3):** ajustarea sezonieră a seriilor `NSA` (execuție bugetară MF, comenzi noi `IND102K`, înnoptări `TUR105H`, tranzacții ANCPI, consum electric ajustat climatic cu `hdd18`/`cdd18`), deflatarea fluxurilor nominale, testele ADF/KPSS, transformările de staționaritate, tratarea outlierilor 2020T2–2020T3 și analiza *lead-lag* față de PIB și PIB non-agricol.
