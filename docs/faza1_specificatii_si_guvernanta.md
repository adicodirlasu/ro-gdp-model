# Faza 1: Specificații, Definirea Țintelor și Guvernanța Modelului de Prognoză a PIB

**Proiect:** Sistem de Nowcasting și Prognoză Macroeconomică a PIB pentru România  
**Faza:** 1 din 6 (Săptămânile 1–2)  
**Status:** Activ / Definitivat ca bază pentru Faza 2  
**Data:** Decembrie 2026  

---

## 1. Obiectivul Operațional al Sistemului

Sistemul urmărește estimarea în timp real (*nowcasting*) a trimestrului curent ($T_0$) și prognoza trimestrială și anuală a Produsului Intern Brut (PIB) al României pe orizonturile $T+1 \dots T+8$ trimestre (extensibil până la $T+12$ pentru scenarii), combinând datele statistice oficiale deja centralizate în infrastructura proiectului (OneDrive + Google Drive) cu serii de înaltă frecvență preluate automat prin API-urile Eurostat, INS TEMPO-Online, BCE și BNR.

---

## 2. Definirea Formală a Variabilelor Țintă (*Targets*)

### 2.1. Ținta Primară: Creșterea Trimestrială a PIB Real (`QoQ SCA`)

- **Definiție:** Variația procentuală trimestru-la-trimestru a PIB-ului real, ajustată sezonier și după numărul de zile lucrătoare (`SCA`), calculată în prețuri medii ale anului 2020 (sau indici înlănțuiți de volum `CLV`):

$$y_t^{\text{QoQ}} = \left(\frac{\text{PIB}_t^{\text{SCA, real}}}{\text{PIB}_{t-1}^{\text{SCA, real}}} - 1\right) \times 100 \approx \Delta \ln(\text{PIB}_t^{\text{SCA, real}}) \times 100$$

- **Sursă canonică în proiect:**
  - Primară (deja în OneDrive): `Date_macro_financiare.xlsx` → sheet `Date trimestriale` → seria `CON104Q` (`Q_SA_VOL2020_GDP` / prețuri medii ale anului 2020, serie ajustată sezonier) și `CON104U` / `CON104P`.
  - Reconciliere și verificare automată: Eurostat `namq_10_gdp` (`geo=RO`, `na_item=B1GQ`, `unit=CLV_PCH_PRE`, `s_adj=SCA`).

### 2.2. Ținte Secundare și Derivate

| Țintă | Definiție & Formulă | Sursă Canonică | Utilizare |
| :--- | :--- | :--- | :--- |
| **PIB Non-Agricol (`QoQ SCA`)** | $\text{PIB}_t^{\text{non-agri}} = \text{PIB}_t^{\text{real}} - \text{VAB}_{t}^{\text{Agricultură}}$ | `CON104Q` (Total minus `AGRICULTURA_SILVICULTURA_SI_PESCUIT`) | Eliminarea zgomotului climatic din T3; semnal ciclic curat |
| **Creșterea An-la-An (`YoY NSA` & `YoY SCA`)** | $\left(\frac{\text{PIB}_t}{\text{PIB}_{t-4}} - 1\right) \times 100$ | Eurostat `CLV_PCH_SM` (`SCA`/`NSA`), INS `CON106L`/`CON104Q` | Comparabilitate cu comunicatele publice INS și consensul analiștilor |
| **Creșterea Anuală a PIB (`Annual %`)** | $\left(\frac{\sum_{q=1}^4 I_{Y, q}}{\sum_{q=1}^4 I_{Y-1, q}} - 1\right) \times 100$ | Derivată din reconstrucția indicelui de nivel $I_t = I_{t-1}(1 + y_t^{\text{QoQ}}/100)$ | Prognoza anuală oficială și calculul *carry-over effect* |
| **Componente VAB (Metoda Producției)** | 4 macro-sectoare: Industrie (`B-E`), Construcții (`F`), Comerț & Servicii (`G-U`), Agricultură (`A`) + Impozite nete | `CON104Q` / Eurostat `namq_10_a10` | Modelare *Bottom-Up* (Bridge + reconciliere MinT) |
| **Componente Utilizări (Metoda Cheltuielilor)** | Consum gospodării (`P31_S14`), Consum guv. (`P3_S13`), FBCF (`P51G`), Export (`P6`), Import (`P7`) | `CON104Q` / Eurostat `namq_10_gdp` | Modelare *Bottom-Up* și analiză cerere agregată vs. ofertă |

#### Calculul explicit al *Carry-Over Effect* (Efectul Statistic de Bază)
Dacă la începutul anului $Y$ toate cele patru trimestre ale anului $Y$ ar înregistra o creștere QoQ zero ($y_{Y,1} = y_{Y,2} = y_{Y,3} = y_{Y,4} = 0\%$), creșterea anuală mecanică (*carry-over*) determinată de traiectoria din anul $Y-1$ este:

$$\text{CarryOver}_Y = \left(\frac{4 \cdot I_{Y-1, Q4}}{\sum_{q=1}^{4} I_{Y-1, q}} - 1\right) \times 100$$

Această metrică va fi afișată separat în fiecare raport de prognoză anuală pentru a separa dinamica moștenită de impulsul economic nou prognozat.

---

## 3. Orizonturi de Prognoză și Momente de Evaluare (*Release-Aligned*)

### 3.1. Ciclul de Nowcasting ($T_0$)
Pentru fiecare trimestru țintă $T_0$, sistemul este proiectat să ruleze și să fie evaluat la **4 repere standardizate** (sincronizate cu calendarul INS/Eurostat):

1. **M1 (Luna 1 a trimestrului, ziua ~15):** Sunt disponibili indicatorii *soft* pentru luna 1 (ESI, BCR PMI la $T+1$z), piețele financiare/OPCOM/curs, plus datele *hard* din trimestrul anterior ($T-1$).
2. **M2 (Luna 2, ziua ~15):** Se adaugă date *hard* pentru luna 1 (retail, producție industrială, construcții, comerț exterior parțial, execuție bugetară) și *soft* pentru luna 2; apare **Eurostat Flash EA20/DE** pentru $T-1$ (~T+30z) și **Semnalul INS** pentru $T-1$ (~T+45z).
3. **M3 (Luna 3, ziua ~15):** Date *hard* pe primele 2 luni + *soft* pe toate cele 3 luni (ESI la final de lună, PMI imediat după închidere) + date financiare/energie complete.
4. **Pre-Semnal ($T+35\text{–}40$ zile după încheierea trimestrului):** Date *hard* complete pe toate cele 3 luni ale trimestrului $T_0$ (cu ~5–10 zile înainte de publicarea Estimării Semnal INS la $T+45$z).

### 3.2. Orizonturile Multi-Trimestru ($T+1 \dots T+8$)
- **$T+1 \dots T+4$ (Termen Scurt):** Acoperă anul curent și anul următor; motor principal: BVAR (GLP + Lenza–Primiceri) + sg-LASSO-MIDAS + Ensemble.
- **$T+5 \dots T+8$ (Termen Mediu):** Convergența către creșterea potențială și analize de scenarii condiționate (șocuri externe Zona Euro, traiectorii dobânzi, consolidare fiscală, absorbție PNRR).

---

## 4. Benchmark-uri și Criterii Obiective de Succes (KPI)

Un model este promovat în Ansamblul de Producție doar dacă depășește etaloanele de bază în testarea *pseudo-real-time* (minimum 40 de trimestre *out-of-sample*, evaluând separat sub-eșantioanele **pre-COVID 2011–2019** și **post-COVID 2021–2026**):

1. **Benchmark-uri obligatorii:**
   - `AR(1)` estimat pe fereastră expandabilă (*expanding window*);
   - `SARIMA(1,0,0)(1,0,0)_4` / Random Walk cu drift;
   - Comparație de referință cu prognozele instituționale (CNSP / Comisia Europeană) pentru orizontul anual.
2. **Praguri țintă de acuratețe:**
   - **Nowcast Pre-Semnal ($T+35$z):** $\text{Relative RMSFE vs. AR(1)} < 0.85$ (reducere a erorii de cel puțin 15%) și acuratețe direcțională (*Directional Accuracy*) $\ge 70\%$.
   - **Nowcast M2 / M3:** $\text{Relative RMSFE vs. AR(1)} < 0.90$.
   - **Termen Scurt ($T+1 \dots T+2$):** $\text{Relative RMSFE vs. AR(1)} < 0.92$, cu semnificație statistică confirmată prin testul **Clark–West (CW)** pentru modele imbricate sau **Diebold–Mariano (DM)** pentru modele neîmbricate ($p < 0.10$).
3. **Evaluare duală a adevărului de referință:**
   - *Evaluare „Market-Facing”:* față de **Estimarea Semnal INS** ($T+45$z);
   - *Evaluare „Structurală”:* față de **Varianta Provizorie 2 / Definitivă** (după stabilizarea revizuirilor și reconcilierea anuală).

---

## 5. Guvernanța Datelor, Versionare și Protocolul *Expert Judgment Overlay*

### 5.1. Reguli de Guvernanță a Bazei de Date (*Vintage Discipline*)
- **Fără suprascriere distructivă:** Orice descărcare nouă (Eurostat, INS TEMPO, BNR, MF, OneDrive/GDrive) scrie o nouă intrare cu `vintage_date = data_curentă` în depozitul bitemporal (`Vintage DB`).
- **Ajustare sezonieră reproductibilă:** Seriile brute (`NSA`) ajustate intern (execuție bugetară, consum electric, vânzări imobiliare ANCPI) sunt re-estimate sezonier cu `JDemetra+` / `X-13` folosind exclusiv datele până la `vintage_date`, prevenind contaminarea retroactivă (*look-ahead bias*).
- **Alertare automată la revizuiri:** Orice modificare a unei observații istorice față de vintage-ul precedent care depășește $\pm 0,25$ pp pe PIB QoQ sau $\pm 2\sigma$ pe indicatorii lunari generează o înregistrare în jurnalul de revizuiri și declanșează modulul *News Decomposition*.

### 5.2. Protocolul `Expert Judgment Overlay`
Pentru a păstra integritatea științifică a modelelor și capacitatea de audit ex-post:
1. **Separare strictă:** Output-ul matematic al ansamblului (`model_pure_forecast`) nu se modifică niciodată manual în codul sau parametrii modelului.
2. **Registru de ajustări (`overlay_log`):** Orice intervenție bazată pe informație necuprinsă încă în seriile statistice — de ex.:
   - pachet fiscal adoptat legislativ cu impact din trimestrul următor (modificări TVA, accize, înghețare/majorare salarii sau pensii);
   - secetă severă în T3 confirmată de datele agronomice înainte de raportarea VAB Agricultură;
   - deblocare/blocare majoră a unei cereri de plată PNRR;
   se aplică aditiv ca $\hat{y}^{\text{final}} = \hat{y}^{\text{model}} + \Delta_{\text{expert}}$, documentând autorul, data, justificarea cantitativă și orizontul afectat.
3. **Audit semestrial (*Value-Added of Judgment*):** Se compară periodic acuratețea $\hat{y}^{\text{final}}$ față de $\hat{y}^{\text{model}}$ pentru a verifica dacă ajustările umane aduc valoare adăugată statistică.
