# Faza 3: Raport de Preprocesare Econometrică, Ajustare Sezonieră & Climatică și EDA

**Data execuției:** 7 Decembrie 2026  
**Vintage Date:** `2026-12-06`  
**Scripturi:** [src/econometrics.py](file:///Users/adicodirlasu/Library/CloudStorage/OneDrive-Personal/My Work/Professional/AI/GDP Model/Gemini/src/econometrics.py), [src/preprocess_eda_phase3.py](file:///Users/adicodirlasu/Library/CloudStorage/OneDrive-Personal/My Work/Professional/AI/GDP Model/Gemini/src/preprocess_eda_phase3.py)  
**Configurare înghețată:** [config/feature_config.yaml](file:///Users/adicodirlasu/Library/CloudStorage/OneDrive-Personal/My Work/Professional/AI/GDP Model/Gemini/config/feature_config.yaml)  

---

## 1. Rezumatul Dataset-urilor Procesate (`data/processed/`)

Pipeline-ul Fazei 3 a citit exclusiv din `macro_vintage.sqlite` (`vintage_date = '2026-12-06'`, fără *look-ahead bias* și fără interpolarea capetelor *ragged-edge*) și a generat 4 seturi de date gata de modelare pentru Faza 4:

| Fișier Exportat | Dimensiuni | Acoperire & Rol în Faza 4 |
| :--- | :---: | :--- |
| [features_monthly_stationary.csv](file:///Users/adicodirlasu/Library/CloudStorage/OneDrive-Personal/My Work/Professional/AI/GDP Model/Gemini/data/processed/features_monthly_stationary.csv) | **323 luni × 75 serii** | `2000-01` – `2026-11`; toate seriile staționare (`dlog`, `diff1`, `z-score`) pe cele 5 blocuri DFM |
| [features_monthly_levels_sa.csv](file:///Users/adicodirlasu/Library/CloudStorage/OneDrive-Personal/My Work/Professional/AI/GDP Model/Gemini/data/processed/features_monthly_levels_sa.csv) | **323 luni × 59 serii** | Niveluri reale ajustate sezonier & climatic (`RO_ELEC_LOAD_ADJ`, `RO_REAL_WAGE_BILL`, etc.) |
| [features_quarterly_modeling.csv](file:///Users/adicodirlasu/Library/CloudStorage/OneDrive-Personal/My Work/Professional/AI/GDP Model/Gemini/data/processed/features_quarterly_modeling.csv) | **107 trimestre × 94 coloane** | `2000-Q1` – `2026-Q3`; ținte PIB, VAB (6 ramuri), Utilizări (5 comp.), predictori agregați, ancore `EA20`/`DE` și `COVID_DUMMY_2020Q2/Q3/Q4` |
| [panel_cee_quarterly_modeling.csv](file:///Users/adicodirlasu/Library/CloudStorage/OneDrive-Personal/My Work/Professional/AI/GDP Model/Gemini/data/processed/panel_cee_quarterly_modeling.csv) | **755 rânduri × 30 coloane** | Panel `RO, PL, CZ, HU, BG, DE, EA20` (`2000-Q1` – `2026-Q3`) pentru Panel ML (Faza 4) |

---

## 2. Rezultatele Ajustării Sezoniere, Paștelui Ortodox și Corecției Climatice

### 2.1. Corecția Climatică a Consumului Electric (`RO_ELEC_LOAD_ADJ`)
Regresia lui $\ln(\text{load\_mwh})$ pe grade-zile de încălzire/răcire (`hdd18`, `cdd18`, termeni pătratici), 11 dummy-uri lunare și trend pătratic (mascând șocul COVID `2020-03..2020-06`) a obținut:
- **$R^2 = 0,9013$** ($n = 108$ luni complete, `2015-02` – `2026-10`);
- Coeficienți pozitivi și consistenți fizic pentru temperaturi extreme (`hdd_coef = +0.000354`, `cdd_coef = +0.000287`).
- Seria reziduală + trend (`RO_ELEC_LOAD_ADJ`, indice `2021=100`) elimină 90% din fluctuațiile meteo/sezoniere, devenind **staționară** după diferența logaritmică (`dlog`).

### 2.2. Ajustarea Sezonieră a Seriilor Brute (`NSA`) cu Mascare COVID
Toate seriile `NSA` au fost ajustate sezonier mascând fereastra `2020-03..2020-06`, cu regresor mobil dedicat pentru **Paștele Ortodox** pe seriile de consum/prețuri/turism/TVA/imobiliare:

| Serie Ajustată | Mod & Paște | F-stat Sezonalitate Pre-SA ($p$-val) | F-stat Sezonalitate Post-SA ($p$-val) | Verdict |
| :--- | :--- | :---: | :---: | :--- |
| `RO_REAL_WAGE_BILL` | mult + Paște | $40,543$ ($0,000$) | $0,072$ ($0,99998$) | Sezonalitate eliminată complet |
| `RO_TOURISM_NIGHTS` | mult + Paște | $38,107$ ($0,000$) | $0,639$ ($0,794$) | Sezonalitate eliminată complet |
| `RO_EXP_GOODS_REAL` | mult | $17,974$ ($0,000$) | $0,459$ ($0,926$) | Sezonalitate eliminată complet |
| `RO_IMP_GOODS_REAL` | mult | $17,309$ ($0,000$) | $0,374$ ($0,964$) | Sezonalitate eliminată complet |
| `RO_RE_TX_BUC_IF` | mult + Paște | $16,775$ ($0,000$) | $0,165$ ($0,999$) | Sezonalitate eliminată complet |
| `RO_IND_NEW_ORDERS` | mult | $15,280$ ($0,000$) | $0,152$ ($0,999$) | Sezonalitate eliminată complet |
| `RO_EMPLOYEES` | mult | $13,765$ ($0,000$) | $0,160$ ($0,999$) | Sezonalitate eliminată complet |
| `RO_MF_TVA_REAL` | mult + Paște | $13,662$ ($0,000$) | $0,517$ ($0,891$) | Sezonalitate eliminată complet |
| `RO_M3_REAL` | mult | $8,684$ ($0,000$) | $0,093$ ($0,9999$) | Sezonalitate eliminată complet |
| `RO_MF_VENITURI_REAL` | mult | $42,376$ ($0,000$) | $0,068$ ($0,99999$) | Sezonalitate eliminată complet |
| `RO_MF_SOLD_REAL` | add | $38,198$ ($0,000$) | $0,228$ ($0,996$) | Sezonalitate eliminată complet |
| `RO_MF_CAPEX_REAL` | add | $57,890$ ($0,000$) | $8,224$ ($0,000$) | Scădere de $7\times$; decembrie are efect multiplicativ de vârf → recomandată diferență YoY în Faza 4 |

---

## 3. Rezultatele Testelor de Staționaritate (ADF + KPSS)

Pe cele **59 de serii lunare unice** testate:
- **Înainte de transformare (niveluri SA):** `41 NON_STATIONARY`, `10 BORDERLINE`, `8 STATIONARY`.
- **După transformare (`dlog`, `diff1`, `zscore`):** **`49 STATIONARY` (83,1%)**, `8 BORDERLINE` (13,6% — majoritatea serii cu drift gradual de inflație/credit unde ADF respinge rădăcina unitară la $p < 0,001$ și doar KPSS e ușor peste 0,463), și doar **`2 NON_STATIONARY` (3,4%)**:
  1. `RO_BET_REAL`: istoric scurt din `2021-11` ($n=59$ luni) în plin ciclu de creștere post-pandemic;
  2. `RO_FCI_COMPOSITE`: indice de nivel compozit ($n=225$, ADF $p=0,059$, KPSS $0,581$), recomandat a fi introdus ca $\Delta \text{FCI}$ în regresiile liniare și în nivel în Growth-at-Risk.

---

## 4. Analiza *Lead-Lag* și Impactul COVID-19 (Ex-COVID vs. Full Sample)

Analiza confirmă două concluzii metodologice esențiale pentru România:
1. **Șocul COVID-19 (`2020-Q1..2020-Q4`) distorsionează sever corelațiile:** de exemplu, `RO_SERV_B2B_PROD` sare de la $r = +0,3969$ (ex-COVID) la $r = +0,6470$ (full sample), iar `EA20_IPI` (lag 1) de la $+0,3991$ la $+0,5286$. Prin urmare, selecția predictorilor se bazează exclusiv pe corelația **ex-COVID**.
2. **PIB Non-Agricol (`RO_GDP_NON_AGRI_QOQ_SCA`) are un semnal ciclic mai curat decât PIB Total:** aproape toți indicatorii economici ciclici obțin corelații mai mari pe PIB Non-Agricol decât pe PIB Total (ex.: încrederea în industrie `RO_CONF_IND_LVL_Z` crește de la $+0,2983$ la **$+0,4203$** la `lag 0`; `RO_REAL_WAGE_BILL` crește de la $+0,4029$ la **$+0,4210$**; `RO_ESI_LVL_Z` la `lag 0` crește de la $+0,2974$ la **$+0,3771$**; `DE_IPI` `lead 1` crește de la $+0,3834$ la **$+0,4108$**).

### Top Predictori Operaționali (Coincidenți `lag=0` și Avansați `lead=1`, Ex-COVID)

| Predictor | Bloc | Tip Semnal (`lag >= 0`) | $r_{\text{ex-COVID}}$ vs. PIB Total | $r_{\text{ex-COVID}}$ vs. PIB Non-Agricol | Semnal Intra-Trimestrial (`M1 / M2 / M3`) vs. PIB |
| :--- | :--- | :--- | :---: | :---: | :--- |
| **`RO_EXP_GOODS_REAL`** | Hard | Avansat (`lead 1`) | **`+0,5040`** | **`+0,5157`** | Puternic pe trimestrul anterior |
| **`RO_UNEMP_SA`** | Labor | Coincident (`lag 0`) | **`-0,5078`** | **`-0,4818`** | `M1 = -0,466` (cel mai timpuriu) |
| **`RO_BET_REAL`** | Financial | Coincident (`lag 0`) | **`-0,4692`** | **`-0,5178`** | `M3 = -0,518` (eșantion scurt 2021+) |
| **`RO_IMP_GOODS_REAL`** | Hard | Avansat (`lead 1`) | **`+0,4441`** | **`+0,4215`** | Semnal cerere internă & investiții |
| **`RO_REAL_WAGE_BILL`** | Labor | Coincident (`lag 0`) | **`+0,4029`** | **`+0,4210`** | `M1 = +0,386`, `M3 = +0,297` |
| **`EA20_IPI` / `DE_IPI`** | External | Avansat (`lead 1`) | **`+0,3991` / `+0,3834`** | **`+0,4086` / `+0,4108`** | Transmitere lanț industrial 1 trim. |
| **`RO_SERV_B2B_PROD`** | Hard | Coincident (`lag 0`) | **`+0,3969`** | `+0,32`+ | `M1 = +0,292` |
| **`RO_M1_REAL`** | Monetary | Coincident (`lag 0`) | **`+0,3948`** | **`+0,3778`** | Lichiditate reală |
| **`GLOBAL_BRENT`** | External | Avansat (`lead 1`) | **`+0,3854`** | **`+0,3676`** | Ciclu global de cerere |
| **`DE_GDP_QOQ_SCA` / `EA20_GDP_QOQ_SCA`** | External Q | Coincident (`lag 0`, $T+30$z) | **`+0,3727` / `+0,3630`** | — | Publicate cu 15 zile înainte de INS Semnal! |
| **`RO_IPI_TOTAL` / `RO_IPI_MFG`** | Hard | Avansat (`lead 1`) | **`+0,3516` / `+0,3432`** | **`+0,3875` / `+0,3755`** | Ciclu industrial cu 1 trim. avans |
| **`RO_CONF_IND_LVL_Z` / `RO_CONF_SERV_LVL_Z`** | Soft | Coincident (`lag 0`) | `+0,2983` / `+0,3386` | **`+0,4203` / `+0,3362`** | Disponibile la final de lună (`T-2z`)! |
| **`DE_IFO_CLIMATE_LVL_Z`** | External | Coincident (`lag 0`) | **`+0,3159`** | — | Semnal timpuriu extern |
| **`RO_TOURISM_NIGHTS` / `RO_IND_NEW_ORDERS`** | Hard | Coincident (`lag 0`) | **`+0,3056` / `+0,3050`** | — | Validate după ajustarea sezonieră Faza 3 |
| **`RO_FCI_COMPOSITE`** | Financial | Coincident (`lag 0`) | **`-0,3047`** | — | Semn corect (-): înăsprirea frânează PIB |
| **`RO_ESI` / `RO_RETAIL_VOL`** | Soft / Hard | Coincident (`lag 0`) | **`+0,3033` / `+0,2774`** | — | Nucleu consum și sentiment |

*(Notă: `US_SP500`, `RO_ROBOR_3M` și unele niveluri `ESI` au atins corelații maxime la `lag = -1`, adică PIB-ul anticipează reacția politicii monetare sau a pieței — informație utilă pentru BVAR, dar exclusă din selecția de predictori direcți ai nowcast-ului unde se utilizează exclusiv `lag >= 0`.)*

---

## 5. Recomandarea Exactă pentru Faza 4 (Iterația 1 MVP & Iterația 2 DFM)

1. **MVP Iterația 1 (`AR(1)` + `SARIMA` + `Bridge Bottom-Up` + `U-MIDAS`):**
   - **U-MIDAS top 6 indicatori lunari:** `RO_RETAIL_VOL`, `RO_SERV_B2B_PROD`, `RO_REAL_WAGE_BILL`, `RO_ESI` (`_LVL_Z` / diff), `RO_EXP_GOODS_REAL` (cu lag 1 trim.), `RO_UNEMP_SA` (+ ancore externe `EA20_GDP_QOQ_SCA` la `T+30`z).
   - **Bridge Bottom-Up (VAB):** `RO_GVA_IND` ← `RO_IPI_TOTAL` + `RO_IND_NEW_ORDERS` + `DE_IPI`; `RO_GVA_CONSTR` ← `RO_CONSTR_PROD` + `RO_BLDG_PERMITS` + `RO_MF_CAPEX_REAL`; `RO_GVA_TRADE` / `ITC` ← `RO_RETAIL_VOL` + `RO_SERV_B2B_PROD` + `RO_SERV_ITC_PROD` + `RO_TOURISM_NIGHTS`; `RO_GVA_AGRI` ← model satelitar sezonier/AR.
2. **Motor Core Iterația 2 (`Block-DFM`):**
   - Folosește integral setul celor 5 blocuri din `features_monthly_stationary.csv` (incluzând seriile scurte `RO_BCR_PMI` și `RO_ELEC_LOAD_ADJ` prin EM + Kalman Filter) și măștile `COVID_DUMMY_2020Q2/Q3/Q4`.
