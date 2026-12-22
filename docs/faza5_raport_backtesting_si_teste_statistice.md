# Faza 5 — Backtesting Pseudo-Real-Time și Validare Statistică Formală

**Proiect:** Sistem de Nowcasting și Prognoză a PIB-ului României  
**Fereastră de evaluare:** `2013-Q1` – `2026-Q3` (**55 trimestre totale**, **52 trimestre Ex-COVID**, **28 trimestre Pre-COVID**, **23 trimestre Post-COVID**)  
**Etape informaționale simulate:** `M1` (sfârșitul lunii 1 a trimestrului țintă), `M2` (sfârșitul lunii 2), `M3` (sfârșitul lunii 3), `PRE_FLASH` (~T+42 zile, imediat înaintea semnalului INS la T+45)  
**Timp execuție completă (220 evaluări × 8 modele + 47 trimestre GaR):** `75.56s` ([src/backtest_phase5.py](file:///Users/adicodirlasu/Library/CloudStorage/OneDrive-Personal/My%20Work/Professional/AI/GDP%20Model/Gemini/src/backtest_phase5.py))

---

## 1. Designul Experimental Pseudo-Real-Time și Anti-Leakage

Evaluarea out-of-sample (OOS) a fost implementată strict cauzal prin modulul [src/evaluation.py](file:///Users/adicodirlasu/Library/CloudStorage/OneDrive-Personal/My%20Work/Professional/AI/GDP%20Model/Gemini/src/evaluation.py), replicând calendarul real de publicare INS / Eurostat / BNR (*ragged-edge calendar masking*):

1. **Decalaje de publicare lunare (`SERIES_LAG_MAP`):**
   - `lag = 0`: indicatori de încredere (`ESI`, `IFO`, `ZEW`, `BCR PMI`), piețe financiare (`ROBOR 3M`, `BET real`, `REER`, `Brent`, `TTF`) și date zilnice/auto disponibile la finalul lunii curente.
   - `lag = 1`: inflație (`IPC`, `IPP`), șomaj (`RO_UNEMP_SA`), agregate monetare/credit (`M1`, `M3`, credit real), execuție bugetară MF, `CFA`, `FCI`, autorizații de construire.
   - `lag = 2`: producție industrială (`IPI`), comerț cu amănuntul, construcții, servicii prestate întreprinderilor (`B2B`, `ITC`, `populație`), comerț exterior, salarii reale și `EA20/DE IPI`.
2. **Disponibilitate trimestrială:**
   - La **`M1`**: PIB-ul `Q-1` al României **nu este încă publicat** (apare la `T+45`, la mijlocul lunii 2); modelele estimează la orizont `h = 2` față de ultimul PIB disponibil (`Q-2`), în timp ce PIB Flash `EA20`/`DE` pentru `Q-1` este disponibil la `T+30`.
   - La **`M2`** și **`M3`**: PIB-ul `Q-1` al României devine disponibil (`h = 1`), iar fluxul lunar avansează progresiv pe măsură ce datele hard pentru luna 3 din `Q-1` și lunile 1–2 din `Q` sunt publicate.
   - La **`PRE_FLASH`** (~T+42): toate cele 3 luni ale trimestrului `Q` devin observabile pentru seriile `lag = 0, 1, 2`, împreună cu semnalul Flash `T+30` pentru `EA20` și Germania aferent trimestrului `Q`.
3. **Antrenament strict cauzal al modelelor:**
   - Parametrii `DynamicFactorEM` (`Block_DFM`) și hyperparameter-ul $\lambda_{\text{GLP}}$ (`BVAR_GLP`) sunt estimați **exclusiv pe ferestre trecute** (cache anual strict cauzal până la finalul anului `t-1` pentru EM, respectiv până la `gdp_last_avail` pentru BVAR).
   - Ponderile **`Ensemble_Causal_InvMSE`** se calculează exclusiv din erorile OOS realizate pe trimestre deja publicate (`past_q <= gdp_last_avail`, ultimele 16 trimestre ex-COVID, mărginite în `[0.05, 0.50]`).

---

## 2. Performanța Punctuală pe Fluxul de Informații (`Ex-COVID`, `n = 52`)

Tabelul de mai jos rezumă evoluția **RMSE** (`pp` creștere QoQ) și **acuratețea direcțională** pe măsură ce informația intra-trimestrială se acumulează din `M1` până la `PRE_FLASH` ([phase5_metrics_table.csv](file:///Users/adicodirlasu/Library/CloudStorage/OneDrive-Personal/My%20Work/Professional/AI/GDP%20Model/Gemini/outputs/phase5_metrics_table.csv)):

| Model | M1 (RMSE) | M2 (RMSE) | M3 (RMSE) | PRE_FLASH (RMSE) | Rel. RMSE vs AR(1) (`PRE_FLASH`) | Acc. Semn (`PRE_FLASH`) | Acc. Accelerare (`M2` / `PRE_FLASH`) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `Ensemble_Trimmed` | `1.3056` | `1.2940` | `1.2782` | **`1.2557`** | **`0.9276`** | `76.92%` | `82.69%` / `78.85%` |
| `Ensemble_Causal_InvMSE` | `1.2876` | `1.3109` | `1.3019` | **`1.2742`** | **`0.9413`** | **`78.85%`** | `82.69%` / `76.92%` |
| `Block_DFM` | `1.3521` | `1.3931` | `1.3730` | `1.3300` | `0.9825` | `75.00%` | `73.08%` / `75.00%` |
| `ElasticNet` | `1.3996` | `1.3456` | `1.3330` | `1.3461` | `0.9944` | `73.08%` | `76.92%` / `76.92%` |
| `AR1_Benchmark` | `1.3440` | `1.3538` | `1.3538` | `1.3538` | `1.0000` | `76.92%` | `73.08%` / `73.08%` |
| `Bridge_Exp` | **`1.2440`** | `1.3995` | `1.4393` | `1.3918` | `1.0281` | `71.15%` | `80.77%` / `71.15%` |
| `U_MIDAS` | `1.4337` | `1.3676` | `1.3686` | `1.4745` | `1.0892` | `75.00%` | `78.85%` / `75.00%` |
| `BVAR_GLP` | `1.3219` | `1.4572` | `1.4572` | `1.6258` | `1.2010` | `73.08%` | `78.85%` / `69.23%` |

### Concluzii structurale pe subperioade (`Pre-COVID`, `Post-COVID`, `Full Sample`):
1. **Convergența monotonică a ansamblului (`Ensemble_Trimmed`):** RMSE scade sistematic odată cu informația intra-trimestrială (`1.3056` → `1.2940` → `1.2782` → `1.2557`), reducând eroarea față de `AR(1)` cu **`-7.24%`** pe `Ex-COVID` și cu **`-31.68%`** pe întregul eșantion (`Full Sample`, `1.3228` vs `1.9362`).
2. **Salt calitativ în regimul Post-COVID (`2021-Q1` – `2026-Q3`, `n = 23`):** Odată cu integrarea seriilor moderne (`RO_SERV_B2B_PROD`, `RO_ELEC_LOAD_ADJ`, `RO_CAR_REG_NEW`), modelele structurale depășesc clar benchmark-ul `AR(1)` (`1.3395` la `M2/M3`):
   - La `M1`: `Ensemble_Causal_InvMSE` atinge **`RMSE = 1.2013`** (`Rel_RMSE = 0.9095`, `DM p_one = 0.0243`, `CW p_one = 0.0054`, loc #1 `MCS p = 1.000`).
   - La `M2`: `ElasticNet` atinge **`1.1978`** (`Rel_RMSE = 0.8942`, `DM p_one = 0.0209`, `CW p_one = 0.0001`), iar `U_MIDAS` **`1.2194`** (`DM p_one = 0.0803`, `CW p_one = 0.0346`).
   - La `M3`: `ElasticNet` coboară la **`1.1943`** (`MAE = 0.8476`, `DM p_one = 0.0292`, `CW p_one = 0.0005`), `U_MIDAS` atinge **`1.2001`** (cel mai mic MAE absolut: **`0.7762 pp`**), iar `Ensemble_Trimmed` **`1.2030`** (`DM p_one = 0.0084`, `CW p_one = 0.0003`). **Benchmark-ul `AR1_Benchmark` este eliminat statistic din MCS 90%** atât la `M2` (`p = 0.097`) cât și la `M3` (`p = 0.057`).
3. **Observație critică asupra `BVAR_GLP` la `PRE_FLASH`:** `BVAR_GLP` este competitiv la `M1` (`RMSE = 1.3219` Ex-COVID; `1.2238` Post-COVID, `MCS p = 0.900`), dar condiționarea liniară pe șocul `EA20` la `PRE_FLASH` introduce un bias pozitiv (`+0.5100 pp` Ex-COVID; `+0.7699 pp` Post-COVID), urcând RMSE la `1.6258`. Motivul economic este decuplarea parțială a ciclului de creștere al României față de Zona Euro în `2023–2026` combinată cu covarianța istorică ridicată din perioada 2020. *Recomandare pentru producție (Faza 6): menținerea BVAR necondiționat ca ancoră trimestrială, fără proiecție liniară mecanică a gap-ului EA20 la T+30.*

---

## 3. Validare Statistică Formală: Diebold-Mariano (HLN), Clark-West și MCS 90%

| Etapă / Subperioadă | Cel mai bun model (RMSE) | DM-HLN Stat (SE) | DM `p` (unilat.) | Clark-West Stat | CW `p` (unilat.) | Membri `MCS 90%` (`alpha = 0.10`, `B = 1000`) |
| --- | --- | ---: | ---: | ---: | ---: | --- |
| `M1` / `Ex_COVID` (`n=52`) | `Bridge_Exp` (`1.2440`) | `+1.6614` | `0.0514` | `+3.2308` | `0.0006` | `7/8` modele (`U_MIDAS` eliminat, `p=0.003`) |
| `M2` / `Ex_COVID` (`n=52`) | `Ensemble_Trimmed` (`1.2940`) | `+1.3612` | `0.0897` | `+2.8779` | `0.0020` | `8/8` (`Ensemble_Trimmed` `#1`, `p=1.000`) |
| `M3` / `Ex_COVID` (`n=52`) | `Ensemble_Trimmed` (`1.2782`) | `+1.5047` | `0.0693` | `+2.6622` | `0.0039` | `8/8` (`Ensemble_Trimmed` `#1`, `p=1.000`) |
| `PRE_FLASH` / `Ex_COVID` (`n=52`) | `Ensemble_Trimmed` (`1.2557`) | `+1.3679` | `0.0887` | `+2.2879` | `0.0111` | `8/8` (`Ensemble_Trimmed` `#1`, `p=1.000`) |
| `M2` / `Post_COVID` (`n=23`) | `ElasticNet` (`1.1978`) | `+2.1616` | `0.0209` | `+3.6181` | `0.0001` | `5/8` (**`AR1_Benchmark` eliminat**, `p=0.097`) |
| `M3` / `Post_COVID` (`n=23`) | `ElasticNet` (`1.1943`) | `+1.9964` | `0.0292` | `+3.2752` | `0.0005` | `5/8` (**`AR1_Benchmark` eliminat**, `p=0.057`) |
| `PRE_FLASH` / `Full` (`n=55`) | `Ensemble_Trimmed` (`1.3228`) | `+1.1411` | `0.1294` | `+1.2032` | `0.1145` | `8/8` (`Ensemble_Trimmed` `#1`, `p=1.000`) |

**Interpretare econometrică:** Testul **Clark-West** (recomandat pentru modele imbricate față de `AR(1)`) confirmă semnificația statistică la pragul de **1%–5%** pentru `Ensemble_Trimmed` și `Ensemble_Causal_InvMSE` în toate etapele pe `Ex-COVID` (`p = 0.0020 .. 0.0382`). În regimul recent `Post-COVID`, inclusiv testul conservator **Diebold-Mariano HLN** respinge egalitatea predictivă cu `AR(1)` (`p < 0.03`), iar **Model Confidence Set (MCS 90%)** exclude benchmark-ul autoregresiv la `M2` și `M3`.

Ponderile medii cauzale `Inverse-MSE` în ultimul an de evaluare (`2025-Q4` – `2026-Q3`, `PRE_FLASH`) evidențiază echilibrul dintre modele: `Block_DFM = 25.13%`, `U_MIDAS = 23.74%`, `ElasticNet = 22.57%`, `BVAR_GLP = 14.56%`, `Bridge_Exp = 14.00%`.

---

## 4. Evaluare Probabilistică: CRPS, PIT și Growth-at-Risk OOS

### 4.1 Densitatea predictivă `BVAR_GLP` vs baseline Gaussian `AR(1)` ([phase5_backtest_summary.json](file:///Users/adicodirlasu/Library/CloudStorage/OneDrive-Personal/My%20Work/Professional/AI/GDP%20Model/Gemini/outputs/phase5_backtest_summary.json))

| Etapă (`Ex-COVID`, `n=52`) | `BVAR_GLP` CRPS | `AR(1)` CRPS | `BVAR` PIT Mean | `BVAR` PIT Std (țintă `0.289`) | `BVAR` KS `p-val` | Acoperire `50%` / `80%` / `90%` (`BVAR`) |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| `M1` | `0.9038` | — | `0.4833` | `0.1846` | — | `80.8%` / `96.2%` / `100.0%` |
| `M2` / `M3` | `0.9213` | `0.7944` | `0.4584` | `0.1893` | `0.0109` | `82.7%` / `94.2%` / `98.1%` |
| `PRE_FLASH` | `0.9377` | `0.7944` | `0.3928` | **`0.2900`** | `0.0220` | **`46.2%` / `76.9%` / `80.8%`** |

Diagnosticul PIT indică o **sub-dispersie a PIT** (`std = 0.18–0.19 < 0.289`) la `M1–M3` cauzată de intervalele `BVAR_GLP` prea largi (acoperire empirică de `94–96%` la nivel nominal `80%`), ceea ce penalizează ușor scorul CRPS comparativ cu `AR(1)` Gaussian (`0.9213` vs `0.7944`).

### 4.2 Calibrarea out-of-sample Growth-at-Risk (`2015-Q1` – `2026-Q3`, `PRE_FLASH`)

Spre deosebire de BVAR, modelul **`Growth-at-Risk` (Regresie cuantile cu factorul DFM F1 și FCI)** demonstrează o calibrare probabilistică remarcabilă OOS:

| Eșantion GaR | `n` | `CRPS` Cuantile | Acoperire IQR `50%` | Acoperire `P10–P90` (`80%`) | `VaR 5%` Rată (Kupiec `p`) | `VaR 10%` Rată (Kupiec `p`) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| **`Full 2015–2026`** | `47` | `0.9432` | **`55.32%`** | **`80.85%`** | `4.26%` (`2/47`, **`p = 0.8102`**) | `10.64%` (`5/47`, **`p = 0.8851`**) |
| **`Ex-COVID`** | `44` | **`0.7532`** | `59.09%` | `86.36%` | `4.55%` (`2/44`, **`p = 0.8883`**) | `9.09%` (`4/44`, **`p = 0.8385`**) |

- Scorul CRPS pe cuantile pentru GaR în regim `Ex-COVID` (**`0.7532`**) depășește atât `AR(1)` (`0.7944`) cât și `BVAR_GLP` (`0.9377`), iar testele **Kupiec POF** pentru cozile stângi (`VaR 5%` și `VaR 10%`) confirmă o calibrare aproape ideală (`p > 0.81`).

---

## 5. Artefacte Generate în Faza 5 și Recomandări pentru Faza 6

- [src/evaluation.py](file:///Users/adicodirlasu/Library/CloudStorage/OneDrive-Personal/My%20Work/Professional/AI/GDP%20Model/Gemini/src/evaluation.py) — mascare ragged-edge, metrici, DM-HLN, Clark-West, MCS 90%, CRPS, PIT, Kupiec POF.
- [src/backtest_phase5.py](file:///Users/adicodirlasu/Library/CloudStorage/OneDrive-Personal/My%20Work/Professional/AI/GDP%20Model/Gemini/src/backtest_phase5.py) — pipeline complet pseudo-real-time (`55 × 4 = 220` puncte).
- [outputs/phase5_backtest_predictions.csv](file:///Users/adicodirlasu/Library/CloudStorage/OneDrive-Personal/My%20Work/Professional/AI/GDP%20Model/Gemini/outputs/phase5_backtest_predictions.csv) — predicții și erori individuale pe fiecare trimestru și etapă.
- [outputs/phase5_metrics_table.csv](file:///Users/adicodirlasu/Library/CloudStorage/OneDrive-Personal/My%20Work/Professional/AI/GDP%20Model/Gemini/outputs/phase5_metrics_table.csv) — tabelul complet cu metrici și p-values pe cele 4 subperioade (`128` rânduri).
- [outputs/phase5_backtest_summary.json](file:///Users/adicodirlasu/Library/CloudStorage/OneDrive-Personal/My%20Work/Professional/AI/GDP%20Model/Gemini/outputs/phase5_backtest_summary.json) — sumar structurat pentru raportare și Faza 6.

**Recomandări operaționale preluate în Faza 6 (Operaționalizare și Automatizare):**
1. Utilizarea **`Ensemble_Trimmed`** / **`Ensemble_Causal_InvMSE`** ca prognoză oficială de bază (*point forecast*) cu actualizare automată la fiecare etapă lunară (`M1 -> M2 -> M3 -> PRE_FLASH`).
2. Utilizarea **`Growth-at-Risk`** pentru benzile de incertitudine și probabilitatea de recesiune (`CRPS = 0.7532`, Kupiec `p > 0.81`).
3. Păstrarea **`BVAR_GLP`** necondiționat la `PRE_FLASH` și recalibrarea scalei varianței (`fan_bands`) conform diagnosticelor PIT înaintea automatizării lunare din Faza 6.
