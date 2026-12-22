# Faza 1: Auditul Datelor Existente (OneDrive & Google Drive) și Gap Analysis

**Data auditului:** 6 Decembrie 2026  
**Surse auditate:**
1. **OneDrive:** `My Work/Professional/AI/Codex/Date macro`
2. **Google Drive:** `AI/Data` (Folder ID: `1MObkfOEdRVbw3wzDjiyPqAiFX-PdIOQ_`)

---

## 1. Rezumat Executiv al Auditului

Baza de date deja construită în **OneDrive** și **Google Drive** este **excepțională** și acoperă aproximativ **70–75% din necesarul total** al unui sistem instituțional de prognoză a PIB-ului României. În particular, componentele **Conturi Naționale (PIB & VAB/Utilizări)**, **Prețuri/Inflație**, **Sector Bancar/Monetar**, **Execuție Bugetară (MF)**, **Sector Extern/BOP** și **Piețe de Energie/Obligațiuni** sunt deja curățate, documentate și actualizate până în trimestrele/lunile recente ale anului 2026.

Totuși, analiza comparativă față de arhitectura multi-model (DFM + U-MIDAS + Bridge + BVAR + GaR) evidențiază **3 goluri critice de prioritate P0** (fără de care nowcasting-ul în timp real la reperele M1–M3 își pierde avantajul de viteză) și câteva completări de prioritate **P1/P2**.

### Scorul de Acoperire pe Cele 7 Blocuri Informaționale

| Bloc Informațional | Acoperire Estimată | Status | Ce există deja (rezumat) | Ce lipsește critic (P0 / P1) |
| :--- | :---: | :--- | :--- | :--- |
| **1. Conturi Naționale (Țintă)** | **85%** | Foarte bun | 180 serii trimestriale INS (`CON104P/Q/U`, `CON106H/L/N`, 2007Q1–2026Q2) | Update `2026-Q3` (+ Semnal/Prov.1), istoric *vintages* pentru RA-DFM, opțional 2000–2006 |
| **2. Activitate Reală (Hard Lunar)** | **65%** | Bun (incomplet pe servicii) | IPI (`sts_inpr_m`), Retail (`sts_trtu_m`), Construcții (`sts_copr_m`), Servicii populație (`PSC1072`), Export/Import bunuri (`INS_M_EXP/IMP`), Tranzacții imobiliare ANCPI | **P0:** Servicii prestate întreprinderilor B2B (`sts_sepr_m` / `sts_setu_m`); **P1:** Autorizații construire (`sts_cobp_m`), comenzi noi industrie, turism, auto |
| **3. Soft / Sentiment (Lunar, Lag ~0)** | **0%** | **GAP CRITIC P0** | *Nicio serie prezentă în OneDrive sau GDrive* | **P0:** Eurostat DG ECFIN `ei_bssi_m_r2` (ESI România, Industrie, Servicii, Comerț, Construcții, Consumatori, EEI); **P0:** BCR Manufacturing PMI; **P1:** CFA România |
| **4. Piața Muncii & Prețuri** | **75%** | Foarte bun pe prețuri | IPC, IAPC RO/EA, Core, IPPI (`sts_inpp_m`), Câștig salarial net (`FOM106D`), Șomaj BIM (`une_rt_m`) | **P0:** Efectivul de salariați (`FOM104D`) pentru a calcula **Masa salarială reală**; **P1:** `lc_lci_r2_q` (Cost orar muncă), locuri de muncă vacante |
| **5. Monetar, Financiar & Credit** | **98%** | **Complet (Instituțional)** | 259 serii `Sector bancar` (M1/M2/M3, credit pe sectoare/valute, dobânzi BNR/BCE, prudențial) + `Fixed Income` LSEG/BNR/CDS + zilnic BVB BET, ROBOR, EUR/RON, curbe randamente | **P1:** IRCC trimestrial (dacă nu e inclus în file) + construcția derivată a unui **Indice al Condițiilor Financiare (FCI)** |
| **6. Fiscal & Fonduri UE/PNRR** | **85%** | Foarte bun | `Executie_bugetara_2006_prezent.xlsx` (cash lunar 2006–2026: TVA, impozite, CapEx, FEN/PNRR, deficit) + `Datorie publica` | **P1:** Conturi trimestriale ESA 2010 (`gov_10q_ggnfa`), tracker structurat al tranșelor și plăților PNRR (MIPE) |
| **7. Mediu Extern & Alternative** | **40%** | Parțial (bun pe energie/piețe) | Brent, TTF, EA HICP, ECB Policy, EURIBOR, S&P500, DAX, OPCOM PZU/Forward, EEX | **P0:** **PIB Zona Euro (`EA20`) & Germania (`DE`)**, **IPI EA20 & DE**, **ESI/Ifo/ZEW/PMI EA20/DE**; **P1:** **Consum fizic electricitate Transelectrica (MWh)** + date meteo (HDD/CDD & precipitații) |

---

## 2. Inventarul Detaliat al Datelor Existente

### 2.1. OneDrive (`My Work/Professional/AI/Codex/Date macro`)

| Fișier | Acoperire Temporală | Conținut Verificat & Utilitate Directă în Modelul PIB |
| :--- | :--- | :--- |
| **`Date_macro_financiare.xlsx`** (+ `.csv`) | **Trimestrial:** `2007-Q1` – `2026-Q2` (80 rânduri)<br>**Lunar:** `2007-01` – `2026-11` (240 rânduri) | **Pilonul central:**<br>• **180 serii trimestriale INS (`CON104P/Q/U` SAS & `CON106H/L/N` brute):** PIB total, VAB pe 10 ramuri CAEN, Consum gospodării, Consum guvernamental, FBCF, Stocuri, Export/Import bunuri & servicii, Impozite nete.<br>• **25 serii lunare:** `RO_HICP`, `RO_CORE`, `RO_CPI_YOY`, `RO_CPI_INDEX`, `RO_PPI`, `RO_NET_WAGE`, `RO_POLICY`, `ROBOR_3M`, `EURRON`, `EA_HICP`, `ECB_POLICY`, `EURIBOR_3M`, `BRENT`, `TTF`, `RO_REER`, `RO_IPI_INDEX`, `RO_RETAIL_INDEX`, `RO_SERVICES_POP_INDEX` (`PSC1072`), `RO_CONSTRUCTION_INDEX`, `RO_UNEMPLOYMENT_SA`, `RO_IMO_ASK_PRICE`, `RO_RE_TX_BUC`, `RO_RE_TX_IF`. |
| **`Date_macro_financiare_zilnic.csv`** | `2007-01-02` – `2026-11-17` (5.163 rânduri) | `EURRON_D`, curba completă `ROBOR`/`ROBID` (O/N–12M), `ESTR_EONIA`, `BET`, `SP500`, `EURIBOR` (1W–12M), randamente `RO_YIELD_RON/EUR/USD` (1Y/3Y/5Y/10Y). Ideal pentru FCI și indicatori financiari zilnici/lunari. |
| **`Preturi_zilnice_titluri_stat_BNR.xlsx`** | 5.000 rânduri (fixing BNR zilnic) | Cotații BID/ASK/Midpoint pe 6M, 12M, 3Y, 5Y, 10Y — utile pentru panta curbei (*term spread* 10Y–6M, predictor clasic de recesiune). |
| **`Preturi_zilnice_energie_OPCOM.xlsx`** & **`..._contracte_termen_OPCOM.xlsx`** | 7.727 rânduri (PZU) + forward weekly/monthly/quarterly/yearly | Prețuri de energie electrică OPCOM PZU (`BASE`, `PEAK`, `OFFPEAK`) și forward — utile pentru șocuri de cost energetic industrial și anticipații de preț. *(Notă: sunt **prețuri**, nu **volume consumate** MWh!)* |
| **`preturi_zilnice_ajustate_DAX_10_ani.csv`** | 2.561 rânduri (2016–2026) | Prețuri zilnice pentru 40 de companii germane DAX — proxy financiar de înaltă frecvență pentru ciclul industrial german (auto/industrie). |

### 2.2. Google Drive (`AI/Data`)

| Subfolder (`ID`) | Acoperire & Volum | Conținut Verificat & Utilitate Directă în Modelul PIB |
| :--- | :--- | :--- |
| **`Sector bancar`** (`1vVO3h6U9ZYw2yzt2KXK7fOYuNtgY-dzz`) | 259 serii (2006/2007 – 2026-10/12; trimestrial până în `2026-Q3`) | `M1`, `M2`, `M3` (`BNR_ANL_M3`), credit neguvernamental (`BNR_ANL_AINC`), credite gospodării (consum/locuințe) și companii, în RON și valută, dobânzi BNR & BCE MIR, volume noi credite, indicatori prudențiali (`IS`, `NPL`, `ROA`, `ROE`). |
| **`Sector extern`** (`1hjxCgGV06RzUW8X323u1AY9oDWOu_x15`) | 216 serii (2006/2007 – 2026-09/11/Q3) | Balanța de plăți lunară/trimestrială BNR/Eurostat/FMI (cont curent, bunuri, servicii, EBOPS, ISD), `Comert_exterior.xlsx` (`INS_M_EXP_TOTAL`, `INS_M_IMP_TOTAL`, 2013-01 – 2026-09, intra-UE vs. extra-UE), datorie externă, rezerve valutare, REER BIS/FRED. |
| **`Executie bugetara`** (`1HrvuvuYhW0_iwr9ekoEcubKoO29OVQ_B`) | `2006-01` – `2026` (lunar cumulat & diferențiat) | `Executie_bugetara_2006_prezent.xlsx` (date cash MF): încasări TVA, accize, impozit profit/venit, cheltuieli de personal, cheltuieli de capital, sume FEN/PNRR, sold bugetar. Esențial pentru proxy consum (TVA), impuls fiscal și investiții publice. |
| **`Datorie publica`** (`1lxC1hMvCR4mCHLLK7s4oMjzUe7MFZf53`) | 2012 – 2026-12 | Statistici datorie publică MF/BNR/Eurostat, licitații titluri de stat, emisiuni Fidelis/Tezaur, prospecte. |
| **`Fixed Income`** (`11c0vuJhSLjC1xAn0KVfmhU_gEzKsqfsW`) + **`Date obligatiuni RON/valuta`** | Zilnic până la `2026-12-03` | Eurobonduri RO, Z-spread, asset swap spread, benchmark spreads, **CDS România**, curbe swap EUR/USD, indici JPM. Ideal pentru măsurarea primei de risc suveran în Growth-at-Risk. |
| **`Data Opcom`** & **`Data EEX`** | Zilnic / termen până la `2026-12-06` | PZU, PCCB, forward OPCOM și curbe futures EEX (Base/Peak) — șocuri energetice și anticipații costuri industriale. |
| **`Date Inflatie`** (`17dqX21Eob9r0KiSJ0GofvR95AzmBvZ1j`) | Actualizat `2026-12-06` | Date granulare de inflație (complementare seriilor `Date_macro_financiare.xlsx`). |

---

## 3. Ce Mai Lipsește: Gap Analysis Prioritizat

Pentru a debloca întregul potențial al modelelor DFM, U-MIDAS, Bridge Bottom-Up și BVAR, iată exact datele care trebuie adăugate în **Faza 2**, ordonate după impactul asupra acurateței prognozei:

### Prioritatea P0 — Critice (Obligatorii pentru MVP și Nowcasting M1–M3)

1. **Blocul de Sentiment / Sondaje (`ei_bssi_m_r2` — Eurostat DG ECFIN):**
   - *De ce este P0:* Este singurul set de date lunare publicat în **penultima zi a fiecărei luni** ($T-2$ zile), oferind primul semnal pentru luna curentă înaintea oricărei statistici *hard*.
   - *Ce serii trebuie extrase (`geo=RO`, lunar, `SA`):*
     - Economic Sentiment Indicator (`BS-ESI-I`);
     - Employment Expectations Indicator (`BS-EEI-I`);
     - Încrederea în Industrie (`BS-ICI-BAL` + comenzi noi / așteptări producție);
     - Încrederea în Servicii (`BS-SCI-BAL`);
     - Încrederea în Comerț cu amănuntul (`BS-RCI-BAL`);
     - Încrederea în Construcții (`BS-CCI-BAL`);
     - Încrederea Consumatorilor (`BS-CSMCI-BAL`).
2. **Activitate Economică și Sentiment Extern (`EA20` și `DE` — Germania):**
   - *De ce este P0:* România este o economie mică deschisă sincronizată industrial cu Zona Euro și Germania; în plus, **Eurostat Flash GDP pentru `EA20` și `DE` apare la $T+30$z** (cu 15 zile înainte de Semnalul INS!).
   - *Ce serii trebuie extrase:*
     - `namq_10_gdp`: PIB real `QoQ SCA` pentru `EA20` și `DE`;
     - `sts_inpr_m`: Producția industrială lunară (`B-D`, `SCA`) pentru `EA20` și `DE`;
     - `ei_bssi_m_r2`: ESI & încrederea în industrie pentru `EA20` și `DE` (+ Ifo Business Climate / ZEW Germania, PMI Zona Euro/Germania dacă există sursă deschisă/LSEG).
3. **Servicii Prestate Întreprinderilor (B2B) — Eurostat `sts_sepr_m` / `sts_setu_m` (sau INS TEMPO `PSV...`):**
   - *De ce este P0:* În `Date_macro_financiare.xlsx` există doar `RO_SERVICES_POP_INDEX` (`PSC1072` — servicii prestate populației, ex. HoReCa/turism/servicii personale), dar **lipsește blocul masiv al serviciilor B2B** (IT&C, transport, activități profesionale și științifice), care generează cea mai mare parte din VAB-ul economiei și explică decuplarea recentă dintre industrie și PIB.
4. **Efectivul de Salariați (`INS TEMPO FOM104D`):**
   - *De ce este P0:* În fișierele existente avem salariul mediu net (`FOM106D`), dar fără numărul de salariați nu putem construi **masa salarială reală agregată** ($\text{Salariu net} \times \text{Efectiv salariați} / \text{IPC}$), cel mai puternic driver fundamental al consumului privat.
5. **BCR Romania Manufacturing PMI (S&P Global / BCR):**
   - *De ce este P0 pentru nowcast-ul curent:* Publicat în **prima zi lucrătoare a lunii** ($T+1$z), înaintea tuturor datelor industriale INS. DFM-ul prin EM-Kalman îl poate integra începând din 2023 fără a tăia istoricul 2007–2022 al celorlalte serii.
6. **Actualizarea `2026-Q3` pentru Conturile Naționale (`CON104Q` / `namq_10_gdp`):**
   - *De ce este P0:* `Date_macro_financiare.xlsx` se oprește la `2026-Q2` (deși `Sector bancar` și `Sector extern` merg până în `2026-Q3`/`2026-11`). Ingestia automată din Eurostat/INS TEMPO aduce automat `2026-Q3` (Semnal + Provizoriu 1) și orice revizuiri recente.

### Prioritatea P1 — Importante (Creștere de precizie pe componente și riscuri)

7. **Consumul Fizic de Energie Electrică (MWh) — CNTEE Transelectrica:**
   - În OneDrive/GDrive aveți excelent acoperite **prețurile** OPCOM și EEX, dar pentru prognoza producției fizice (în special în industrie/servicii în timp real) este necesară **sarcina / consumul net intern în MWh** de la Transelectrica (zilnic/orar, agregat lunar și corectat de temperatură).
8. **Date Meteo (Temperatură medie & Precipitații — ERA5 / Open-Meteo / ANM):**
   - Necesare atât pentru **corecția climatică (HDD/CDD)** a consumului electric Transelectrica, cât și ca proxy pentru **șocurile agricole din T3** (seceta de vară) în modelul satelitar al VAB Agricultură.
9. **Indicatori *Hard* de Nișă și Avansați (*Leading*):**
   - `sts_cobp_m` (Autorizații de construire clădiri rezidențiale — *leading* pentru construcții);
   - `sts_inno_m` (Comenzi noi în industria prelucrătoare — *leading* pentru IPI și exporturi);
   - `sts_copr_m` detaliat pe **clădiri vs. lucrări inginerești** (infrastructură PNRR);
   - Înmatriculări auto noi (DGPCI / ACEA) și înnoptări turistice (`TUR105H` INS TEMPO);
   - `lc_lci_r2_q` (Indicele costului forței de muncă) și `jvs_q_nace2` (Rata locurilor de muncă vacante).
10. **Conturi Publice Trimestriale ESA 2010 (`gov_10q_ggnfa`) și Tracker PNRR (MIPE):**
    - Execuția din Google Drive este pe bază *cash*; integrarea `gov_10q_ggnfa` asigură reconcilierea cu `P3_S13` (consum guvernamental) și deficitul ESA, iar un tabel structurat al tranșelor PNRR ajută la explicarea vârfurilor din FBCF.

### Prioritatea P2 — Opționale / Avansate (Pentru RA-DFM, ML Panel & Alternative)

11. **Arhiva de *Vintages* Istorice (pentru RA-DFM):**
    - Păstrarea snapshot-urilor la fiecare descărcare în `Vintage DB` (și extragerea revizuirilor disponibile în arhivele INS/Eurostat) pentru a calibra eroarea de estimare dintre *Semnal* și *Provizoriu 2/Definitiv*.
12. **Panel Regional CEE (pentru modele ML cu arbori — LightGBM/XGBoost):**
    - Extragerea seriilor armonizate Eurostat (`namq_10_gdp`, `sts_inpr_m`, `sts_trtu_m`, `ei_bssi_m_r2`, `une_rt_m`) pentru **Polonia (`PL`), Cehia (`CZ`), Ungaria (`HU`), Bulgaria (`BG`)** — multiplicând setul de antrenare ML de 5×.
13. **Indicatori Alternativi suplimentari:**
    - Indicele de încredere **CFA România** (lunar);
    - **Google Trends** România (căutări șomaj, credite, imobiliare, auto);
    - **Trafic marfă Portul Constanța** / transport feroviar-rutier trimestrial.
