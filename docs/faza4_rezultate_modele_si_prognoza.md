# Faza 4: Suite-ul Multi-Model și Prognoza Live a PIB-ului României (`2026-Q4` – `2028-Q4`)

**Data execuției:** 7 Decembrie 2026  
**Date disponibile până la:** `2026-Q3` (PIB RO = `+2,1%` QoQ SCA) și **`2026-11`** (34 indicatori lunari *ragged-edge* activi pentru `2026-Q4`)  
**Script orchestrator:** [src/run_phase4.py](file:///Users/adicodirlasu/Library/CloudStorage/OneDrive-Personal/My Work/Professional/AI/GDP Model/Gemini/src/run_phase4.py)  

---

## 1. Nowcast Live `2026-Q4` pe Toate Familiile de Modele

Toate modelele au fost estimate pe datele procesate din Faza 3 (fără interpolare la capătul eșantionului), integrând datele lunare reale disponibile până la `2026-11`:

| Model / Familie | Tip & Orizont | Nowcast `2026-Q4` (% QoQ SCA) | Pondere OOS Invers-MSE | Observații Tehnice |
| :--- | :--- | :---: | :---: | :--- |
| **`AR(1)_Benchmark`** | Benchmark univariat | `+0,8057%` | — (etalon) | Proiectează inerția din `+2,1%` (`2026-Q3`) |
| **`SAR(1,4)_Benchmark`** | Benchmark sezonier | `+0,8488%` | — (etalon) | Termen AR(1) + AR(4) cu dummy COVID |
| **`Block_DFM`** (EM + Kalman) | Nowcasting Core | **`-0,5374%`** | **`22,13%`** (#1 OOS) | Captează slăbiciunea sentimentului `2026-10/11` (ESI, PMI, electricitate) |
| **`ElasticNet`** (`TimeSeriesCV`) | ML Regularizat | **`+0,4697%`** | **`20,98%`** (#2 OOS) | 12+ predictori activi (`RO_UNEMP_SA`, `RO_IPI_LAG1`, `EA20_IPI_LAG1`, `RO_REAL_WAGE_BILL`) |
| **`U_MIDAS`** (`RidgeCV`) | Frecvență mixtă | **`+0,6736%`** | **`19,37%`** | Mapează direct lunile M1, M2, M3 |
| **`Bridge_Exp`** (Utilizări) | Bottom-Up Cerere | **`+1,0815%`** | **`18,90%`** | Backcheck pe `2026-Q3`: `+2,11%` (vs. actual `+2,1%`) |
| **`BVAR_GLP`** (Lenza–Primiceri) | Bayesian Macro | **`+0,5693%`** | **`18,62%`** | `λ_opt = 0,20`, 6 variabile, scalare COVID 2020 |
| **`Bridge_GVA`** (VAB Ofertă) | Bottom-Up Producție | **`+0,5510%`** | — (în Trimmed) | VAB Comerț/Servicii (`+1,81%`), IT&C (`+1,00%`), Construcții (`-1,24%`) |
| **`Panel_CEE_ML`** (7 țări) | `HistGB` + `Ridge` | **`+0,4463%`** | — (în Trimmed) | `HistGradientBoosting = +0,4496%`, `Panel_Ridge = +0,4429%` ($N=696$) |
| **`Ensemble_Baseline`** | **50% Inv-MSE + 50% Trimmed** | **`+0,4812%`** | **100%** | `Inv-MSE = +0,4205%` \| `Trimmed Mean = +0,5420%` |

---

## 2. News Decomposition (`2026-Q4`): Ce A Mișcat Nowcast-ul DFM

Comparând rularea **Block-DFM** cu informația de la finalul lui `2026-09` față de situația curentă (`2026-11`), nowcast-ul `Block-DFM` s-a ajustat cu **`-0,0688 pp`** (de la `-0,4686%` la `-0,5374%`):

| Bloc de Știri (`2026-10` & `2026-11`) | Serii Actualizate | Nowcast Înainte | Nowcast După | Impact (`pp`) |
| :--- | :---: | :---: | :---: | :---: |
| **`RO_Soft_ECFIN`** (`ESI`, `ICI`, `SCI`, `RCI`, `CCI`, `CSMCI`, `EEI`) | 14 | `-0,4686%` | `-0,5177%` | **`-0,0491 pp`** |
| **`RO_BCR_PMI`** (`48,7` în oct. → `47,8` în nov.) | 2 | `-0,5177%` | `-0,5141%` | `+0,0036 pp` |
| **`External_Soft`** (`DE Ifo`, `EA ESI`, `DE PMI`, `ZEW`) | 6 | `-0,5141%` | `-0,5123%` | `+0,0018 pp` |
| **`RO_Hard_Auto_Elec`** (`RO_ELEC_LOAD_ADJ` oct., `autoturisme_noi`) | 3 | `-0,5123%` | `-0,5374%` | **`-0,0251 pp`** |
| **Total Revizuire din Știri (`2026-09` → `2026-11`)** | **25** | **`-0,4686%`** | **`-0,5374%`** | **`-0,0688 pp`** |

---

## 3. Prognoza Trimestrială (`2026-Q4` – `2028-Q4`) & Prognoza Anuală cu *Carry-Over Effect*

### 3.1. Traiectoria Trimestrială (% QoQ SCA)

| Trimestru | Ensemble Baseline | AR(1) Benchmark | Block-DFM | BVAR GLP | BVAR Bandă `P10..P90` | BVAR Adversus (`EA20`) | BVAR Favorabil (`EA20`) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **`2026-Q4`** | **`+0,48%`** | `+0,81%` | `-0,54%` | `+0,57%` | `[-2,19%, +3,32%]` | `+0,28%` | `+0,62%` |
| **`2027-Q1`** | **`+0,90%`** | `+0,91%` | `+1,46%` | `+0,34%` | `[-2,29%, +3,14%]` | `-0,03%` | `+0,82%` |
| **`2027-Q2`** | **`+0,50%`** | `+0,90%` | — | `+0,43%` | `[-2,29%, +3,07%]` | `-0,03%` | `+1,02%` |
| **`2027-Q3`** | **`+0,50%`** | `+0,90%` | — | `+0,43%` | `[-2,57%, +3,24%]` | `+0,08%` | `+0,95%` |
| **`2027-Q4`** | **`+0,62%`** | `+0,90%` | — | `+0,57%` | `[-2,18%, +3,45%]` | `+0,14%` | `+0,87%` |
| **`2028-Q1`** | **`+0,59%`** | `+0,90%` | — | `+0,53%` | `[-2,17%, +3,31%]` | `+0,47%` | `+0,79%` |
| **`2028-Q2`** | **`+0,69%`** | `+0,90%` | — | `+0,65%` | `[-2,07%, +3,17%]` | `+0,79%` | `+0,52%` |
| **`2028-Q3`** | **`+0,84%`** | `+0,90%` | — | `+0,83%` | `[-1,99%, +3,56%]` | `+0,88%` | `+0,52%` |
| **`2028-Q4`** | **`+0,81%`** | `+0,90%` | — | `+0,80%` | `[-2,09%, +3,71%]` | `+0,76%` | `+0,46%` |

### 3.2. Creșterea Anuală a PIB (`2025`–`2028`) și Efectul Statistic *Carry-Over*

| Model / Scenariu | PIB 2025 (Actual) | PIB 2026 (Est.) | *Carry-Over* în 2027 (`pp`) | PIB 2027 (Prognoză) | *Carry-Over* în 2028 (`pp`) | PIB 2028 (Prognoză) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **`Ensemble_Baseline`** | `+0,80%` | **`-0,20%`** | **`+1,40 pp`** | **`+3,12%`** | `+0,84 pp` | **`+2,59%`** |
| **`BVAR_GLP` (Necondiționat)** | `+0,80%` | `-0,17%` | `+1,47 pp` | `+2,51%` | `+0,74 pp` | `+2,40%` |
| **`BVAR_Adverse_EA20`** (`EA20 ≈ -0,2%`) | `+0,80%` | `-0,24%` | `+1,25 pp` | **`+1,28%`** | `+0,13 pp` | `+1,84%` |
| **`BVAR_Favorable_EA20`** (`EA20 ≈ +0,7%`) | `+0,80%` | `-0,16%` | `+1,51 pp` | **`+3,84%`** | `+1,38 pp` | `+2,96%` |
| **`AR(1)_Benchmark`** | `+0,80%` | `-0,11%` | `+1,65 pp` | `+3,96%` | `+1,35 pp` | `+3,65%` |

*Observație economică:* Media anuală estimată pentru **2026 (`-0,20%`)** este apăsată de efectul de bază negativ generat de contracția din `2025-Q4` (`-1,5%`) și `2026-Q1` (`-0,3%`), în ciuda revenirii din `2026-Q3` (`+2,1%`). Această revenire lasă însă un **carry-over pozitiv de `+1,40 pp`** la intrarea în 2027.

---

## 4. Reconciliere Ierarhică MinT (`2026-Q4` pe Utilizări)

Prognoza agregată `Ensemble` (`+0,4812%`) a fost reconciliată contabil prin metoda **MinT** cu cele 5 componente de utilizări din `Bridge_Exp` (`suma brută = +1,0815%`, discrepanță `-0,6003 pp`):

| Componentă Utilizări (Pondere PIB 2025) | Bridge Brut (% QoQ) | MinT Reconciliat (% QoQ) | Contribuție Reconciliată (`pp`) |
| :--- | :---: | :---: | :---: |
| **Consum gospodării (`P31_S14`, 60,14%)** | `+0,8802%` | `+0,6980%` | **`+0,4198 pp`** |
| **Consum guvernamental (`P3_S13`, 17,47%)** | `-0,9062%` | `-1,4630%` | **`-0,2556 pp`** |
| **Formare Brută de Capital Fix (`P51G`, 25,17%)** | `+4,0262%` | `+3,7614%` | **`+0,9467 pp`** |
| **Exporturi (`P6`, 35,20%)** | `+1,1044%` | `+0,6731%` | **`+0,2369 pp`** |
| **Importuri (`P7`, -40,26%)** | `+1,7180%` | `+2,1527%` | **`-0,8667 pp`** |
| **Total Reconciliat PIB `2026-Q4`** | *(`+1,0815%`)* | — | **`+0,4812 pp`** *(exact)* |

---

## 5. Growth-at-Risk (`2026-Q4`): Riscuri Asimetrice

Regresia cuantilică antrenată pe 75 de trimestre (`y_lag1`, `DFM_F1`, `RO_FCI_COMPOSITE`) indică o distribuție ușor înclinată spre risc negativ (*downside skew*):
- **Cuantile `2026-Q4` (% QoQ):** `p05 = -3,39%` \| `p10 = -2,92%` \| `p25 = -0,68%` \| **`p50 = +0,56%`** \| `p75 = +2,00%` \| `p90 = +3,07%`
- **Probabilitatea estimată de contracție trimestrială ($P(\text{PIB}_{2026\text{-Q4}} < 0)$):** **`38,63%`**.

---

## 6. Evaluare Preliminară *Out-of-Sample* (*Expanding Window* `2016-Q1` – `2026-Q3`)

*(Evaluare la final de trimestru; validarea completă pe reperele `M1/M2/M3/Pre-Semnal` cu teste DM/CW/MCS are loc în Faza 5.)*

| Model | $N_{\text{total}}$ / $N_{\text{ex-COVID}}$ | RMSE Full | RMSE Ex-COVID | MAE Ex-COVID | Relative RMSFE vs. AR(1) |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **`Block_DFM`** | 43 / 40 | **`1,5909`** | **`1,4285`** | `1,1369` | **`0,9567`** (#1) |
| **`ElasticNet`** | 43 / 40 | `1,8892` | **`1,4673`** | **`1,0556`** | **`0,9827`** (#2) |
| **`AR1` (Benchmark)** | 43 / 40 | `2,1571` | `1,4931` | `1,1686` | `1,0000` |
| **`U_MIDAS`** | 43 / 40 | `2,3684` | `1,5270` | `1,1431` | `1,0227` |
| **`Bridge_Exp`** | 43 / 40 | `1,8473` | `1,5460` | `1,1639` | `1,0354` |
| **`BVAR_GLP`** | 43 / 40 | `2,3314` | `1,5576` | `1,1400` | `1,0432` |

*(Notă: `Block_DFM` și `ElasticNet` bat deja benchmark-ul `AR(1)` atât pe RMSE complet, cât și ex-COVID; `U_MIDAS`, `Bridge_Exp` și `BVAR_GLP` au MAE mai mic decât `AR(1)`, urmând a fi calibrate în Faza 5 pe reperele reale `M1/M2/M3/Pre-Semnal`.)*
