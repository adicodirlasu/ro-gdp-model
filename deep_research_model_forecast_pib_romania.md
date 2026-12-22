# Deep Research: Arhitectură, Metodologii, Date și Roadmap pentru un Model de Prognoză a PIB-ului României

**Tip document:** Blueprint Tehnic și Metodologic (Standard Instituțional)  
**Domeniu:** Macroeconometrie Aplicată, Nowcasting și Prognoză Macroeconomică  
**Țară țintă:** România (Conturi Naționale ESA 2010 / SEC 2010)  
**Data redactării:** Decembrie 2026  

---

## Rezumat Executiv (Executive Summary)

Construirea unui sistem performant de prognoză (*forecasting*) și estimare în timp real (*nowcasting*) a Produsului Intern Brut (PIB) pentru România necesită depășirea paradigmei „modelului unic”. Economia României combină trăsăturile unei piețe emergente convergente (volatilitate ridicată a componentelor agricole și a investițiilor publice din fonduri UE/PNRR, impulsuri fiscale pro-ciclice) cu integrarea profundă în lanțurile valorice industriale europene și cu particularități statistice pronunțate (decalaje de publicare ale conturilor naționale, revizuiri frecvente și semnificative ale seriilor trimestriale, inclusiv prin recalcularea ajustării sezoniere).

Literatura empirică recentă (inclusiv cercetările Băncii Naționale a României, ale Băncii Centrale Europene și ale Fondului Monetar Internațional) demonstrează că **niciun model econometric individual nu domină uniform pe toate orizonturile de timp și în toate regimurile economice**. Prin urmare, soluția optimă recomandată este o **arhitectură multi-model ierarhică (Ensemble Ecosystem)**, structurată pe trei straturi complementare în funcție de orizontul de prognoză:

1. **Strat 1 — Nowcasting ($T_0$) și Termen Foarte Scurt ($T+1$):**
   - **Dynamic Factor Model (DFM)** pe blocuri economice cu estimare prin algoritmul Expectation-Maximization (EM) și Filtru Kalman, extins către **Release-Augmented DFM (RA-DFM)** pentru a valorifica semnalul din revizuirile istorice ale Institutului Național de Statistică (INS).
   - **U-MIDAS / MIDAS** (Mixed-Data Sampling) pentru exploatarea directă a seriilor lunare fără agregare prealabilă rigidă.
   - **Bridge Equations (Bottom-Up)** construite pe cele două metode oficiale ale contabilității naționale: *Metoda Producției* (Valoarea Adăugată Brută pe ramuri CAEN) și *Metoda Utilizărilor* (Consum privat, Consum guvernamental, Formare Brută de Capital Fix, Export net).

2. **Strat 2 — Prognoză pe Termen Scurt și Mediu ($T+1$ până la $T+8$ trimestre):**
   - **Bayesian Vector Autoregression (BVAR)** cu *priors* ierarhice Giannone–Lenza–Primiceri (GLP) și corecție de volatilitate pandemică Lenza–Primiceri (2022), utilizat atât pentru prognoze necondiționate, cât și pentru **prognoze condiționate** de traiectorii externe sau decizii de politică monetară/fiscală.
   - **Modele de Machine Learning regularizate liniar (sg-LASSO-MIDAS, Elastic Net)** care permit selecția automată a predictorilor relevanți și evitarea supra-învățării (*overfitting*) pe eșantioane trimestriale relativ scurte ($T \approx 100$–$120$ observații pentru România).

3. **Strat 3 — Analiza Riscurilor, Coerență Structurală și Scenarii ($T+1$ până la $T+12$):**
   - **Growth-at-Risk (GaR)** și **Quantile Factor Models (QFM)** pentru estimarea distribuției asimetrice a creșterii PIB și cuantificarea riscurilor de coadă (*downside tail risk*, ex. cuantilele 5% și 10%) induse de condițiile financiare și șocurile externe.
   - **Agregare Ensemble și Reconciliere Ierarhică (MinT — Minimum Trace)** pentru combinarea prognozelor individuale și asigurarea coerenței contabile între PIB total și componentele sale, completată opțional cu calibrări din modele semi-structurale/DSGE (tip MAMTF / R.E.M. 2.0 ale BNR).

### Matricea de Sinteză pe Orizonturi de Prognoză

| Orizont | Denumire Operațională | Scop Principal | Frecvența Inputurilor | Familii de Modele Recomandate | Benchmark Obligatoriu |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **$T_0$** (trimestrul curent, până la *Semnal* INS) | **Nowcasting** | Urmărirea în timp real a dinamicii trimestriale pe măsură ce apar datele lunare (*ragged-edge*) | Zilnică, săptămânală, lunară (hard + soft + alternative) | DFM / RA-DFM, U-MIDAS, Bridge Bottom-Up (VAB & Utilizări) | AR(1), Random Walk cu drift |
| **$T+1 \dots T+4$** (1–4 trimestre) | **Short-Term Forecasting** | Prognoza anului curent și a anului următor; calculul *carry-over effect* | Lunară (agregată/MIDAS) și trimestrială | BVAR (GLP + Lenza–Primiceri), sg-LASSO-MIDAS, MIDAS-AR, Ensemble | AR(p) / SARIMA, Prognoza CNSP / CE |
| **$T+5 \dots T+12$** (1–3 ani) | **Medium-Term & Scenarios** | Convergență la PIB potențial, analize de senzitivitate, stres fiscal/extern | Trimestrială (macro, monetar, fiscal, extern) | Conditional BVAR, Modele Semi-Structurale (QPM/MAMTF), DSGE (shadow) | Trend potențial (HP / MV Filter) + AR |
| **$T_0 \dots T+4$** (distribuție completă) | **Risk & Tail Monitoring** | Construcția *fan charts* asimetrice și monitorizarea riscurilor de recesiune | Lunară și trimestrială (indici condiții financiare, spread-uri) | Quantile Regression (Growth-at-Risk), QFM | Distribuție Gaussiană simetrică (RMSE istoric) |

---

## 1. Particularitățile Structurale și Statistice ale Economiei României

Un model de prognoză construit „după manual” pe date americane sau din Zona Euro eșuează frecvent în România dacă nu încorporează explicit mecanismele de producere a datelor statistice naționale și șocurile structurale specifice economiei românești.

### 1.1. Ciclul de Publicare INS și „Problema Revizuirilor”

Institutul Național de Statistică (INS) publică PIB-ul trimestrial în conformitate cu Sistemul European de Conturi (**ESA 2010 / SEC 2010**) într-o succesiune strictă de versiuni (*vintages*), pe măsură ce sursele administrative și cercetările statistice devin disponibile:

1. **Estimarea „Semnal” (*Flash Estimate*, $\approx T+45$ zile de la încheierea trimestrului):**
   - Publicată la circa 45 de zile (ex. ~15 mai pentru T1, ~14 august pentru T2, ~14 noiembrie pentru T3, ~14 februarie pentru T4).
   - Furnizează exclusiv dinamica agregată a PIB (serie ajustată sezonier trimestru-la-trimestru și serie brută/SAS an-la-an), fără defalcarea pe resurse (VAB) sau utilizări.
   - Se bazează pe date statistice parțiale (de regulă primele 2 luni ale trimestrului și estimări econometrice interne ale INS pentru luna a 3-a).
2. **Varianta Provizorie (1) ($\approx T+65\text{–}70$ zile):**
   - Introduce prima descompunere completă a PIB pe categorii de resurse (ramuri CAEN Rev. 2) și categorii de utilizări (consum final, FBCF, variația stocurilor, export/import).
   - Poate revizui deja cifra de creștere din estimarea semnal pe baza datelor complete pentru luna a 3-a și a execuțiilor bugetare trimestriale.
3. **Varianta Provizorie (2) ($\approx T+95$ zile):**
   - Integrează surse contabile suplimentare (balanțe trimestriale, cercetări structurale intermediare, date revizuite de comerț exterior și balanță de plăți de la BNR).
4. **Variantele Semidefinitivă și Definitivă (ciclul anual, $T+9$ până la $T+24$ luni):**
   - Reconciliază conturile trimestriale cu datele anuale din bilanțurile contabile depuse la ANAF/MF și cu tablourile resurse-utilizări (TRU). De asemenea, la fiecare 5 ani au loc **revizuiri de referință (*benchmark revisions*)** (ex. schimbarea anului de bază din 2015 în 2021, recalibrarea economiei neobservate).

#### Impactul ajustării sezoniere prin JDemetra+
Standardul oficial al Eurostat utilizat de INS pentru ajustarea sezonieră și a numărului de zile lucrătoare este pachetul software **JDemetra+** (algoritmul **TRAMO/SEATS**). Deoarece estimarea componentelor sezoniere și a efectelor de calendar folosește filtre simetrice bilaterale, **fiecare nouă observație trimestrială sau revizuire a unui trimestru recent modifică retroactiv factorii sezonieri pentru ultimii 3–5 ani**. Astfel, o serie ajustată sezonier (SAS) descărcată astăzi din Eurostat/INS *nu* este identică cu seria pe care un analist o vedea în timp real acum doi ani.

#### Evidența empirică BNR privind revizuirile (RA-DFM)
Un rezultat esențial pentru modelarea României provine din lucrarea de cercetare a BNR **Pleșa, Sîrbu & Tănase (2025)** — *„Taking into account data revisions when nowcasting Romanian GDP”* (BNR Occasional Papers No. 39, iunie 2025). Studiul aplică în premieră pentru România un **Release-Augmented Dynamic Factor Model (RA-DFM)** și demonstrează două aspecte critice:
- În România, revizuirile succesive ale indicatorilor lunari și ale conturilor naționale sunt substanțiale și nu reprezintă pur și simplu „zgomot alb” (*measurement error*), ci încorporează **informație predictivă (*news*)** despre starea latentă a economiei.
- Integrarea explicită a istoricului de *vintages* îmbunătățește semnificativ acuratețea prognozelor pentru componentele de comerț exterior (exporturi și importuri), în timp ce pentru PIB-ul agregat și cererea internă (consum, FBCF) provocările rămân ridicate din cauza ruperilor structurale post-pandemice și a decuplării parțiale dintre indicatorii lunari tradiționali (ex. producția industrială) și valoarea adăugată din servicii.

### 1.2. Driveri Macroeconomici și Anomalii Specifice României

Pentru ca un model să performeze în producție, trebuie să adreseze explicit șase trăsături structurale ale economiei românești:

1. **Volatilitatea Agriculturii și efectul de „T3”:**
   - Deși agricultura, silvicultura și pescuitul reprezintă doar ~3,5%–4,5% din PIB-ul anual al României, ponderea sa în valoarea adăugată a trimestrului III depășește frecvent 7%–9%, iar variațiile anuale induse de secetă sau recolte record pot oscila între $-20\%$ și $+25\%$.
   - Aceste fluctuații nu sunt explicate de indicatori industriali, de consum sau de sentiment. **Recomandare arhitecturală:** modelarea separată a **PIB non-agricol** (care răspunde curat la ciclul economic și la indicatorii de înaltă frecvență) și combinarea cu o componentă satelitară agricolă (bazată pe date meteo/precipitații, indici NDVI de vegetație sau estimări MADR/EUROSTAT de recoltă).
2. **Variația stocurilor și discrepanța statistică (`P52_P53`):**
   - În datele provizorii INS pe metoda utilizărilor, contribuția variației stocurilor la creșterea PIB poate atinge $\pm 1,5\text{–}3,0$ puncte procentuale într-un singur trimestru, absorbind frecvent discrepanțele statistice dintre metoda producției și metoda cheltuielilor înainte de reconcilierea definitivă.
   - Modelarea directă a stocurilor prin regresii standard este ineficientă; abordarea corectă este prognozarea **cererii finale interne (Consum + FBCF)** și a exportului net, tratând variația stocurilor prin *smoothing* sau ca reziduu reconciliat față de prognoza din partea ofertei (VAB).
3. **Integrarea industrială cu Zona Euro (Germania):**
   - Industria prelucrătoare românească (în special subsectoarele auto, echipamente electrice, mașini și utilaje) este strâns legată de lanțurile de aprovizionare germane și vest-europene. Dinamica comenzilor noi din industria germană, indicele **Ifo Business Climate** și **PMI Manufacturing Zona Euro/Germania** au frecvent un avans (*lead*) de 1–3 luni asupra producției industriale și a exporturilor de bunuri ale României.
4. **Impulsul fiscal, deficitele gemene și ciclul fondurilor UE / PNRR:**
   - România prezintă o sensibilitate ridicată a consumului privat la șocurile de venituri administrate (majorări ale salariului minim, recalculări de pensii, salarii publice) și a investițiilor (FBCF) la plățile de capital bugetare și la decontările din **PNRR** și fondurile de coeziune. Aceste șocuri produc discontinuități pe care modelele pur autoregresive nu le pot anticipa fără variabile exogene fiscale sau intervenții structurate (*expert overlay*).
5. **Euroizarea parțială și canalul cursului de schimb:**
   - După cum este documentat în modelul DSGE al BNR (**R.E.M. 2.0**, Copaciu, Nalban & Bulete), o proporție semnificativă a creditării corporative, a prețurilor imobiliare/serviciilor și a datoriilor externe este denominată sau indexată în EUR. Prin urmare, condițiile financiare relevante pentru România depind atât de ratele interne (dobânda de politică monetară BNR, ROBOR 3M, IRCC), cât și de **EURIBOR 3M**, **spread-ul suveran RO 10Y vs. Bund** și dinamica cursului real efectiv (REER).
6. **Rupturi structurale (COVID-19 și criza energetică 2022–2023):**
   - Observațiile din 2020T2 (contracție extremă) și 2020T3 (rebound mecanic) distorsionează masiv estimările de covarianță în modelele liniare (DFM, VAR, OLS) dacă sunt lăsate netratate. Orice pipeline modern trebuie să implementeze mecanisme explicite de atenuare a outlierilor (metoda **Lenza & Primiceri 2022** pentru scalarea volatilității în VAR/BVAR și variabile dummy sau *down-weighting* robust în DFM/MIDAS).

---

## 2. Metodologii de Prognoză a PIB: Analiză Tehnică și Comparativă

Fie $y_t$ rata de creștere trimestrială a PIB real ajustat sezonier și calendaristic (QoQ, exprimată ca diferență logaritmică $\Delta \ln Y_t \times 100$ sau procentuală), iar $\Omega_v$ setul de informații disponibile la data *vintage* $v$. Obiectivul general este estimarea așteptării condiționate $\hat{y}_{t+h|v} = \mathbb{E}[y_{t+h} \mid \Omega_v]$ și a distribuției predictive $p(y_{t+h} \mid \Omega_v)$ pentru orizonturi $h \in \{0, 1, \dots, H\}$.

---

### 2.1. Modele Benchmark Univariate (AR, ARIMA, SARIMA, Random Walk)

#### Intuiție și Formulare Matematică
Modelele univariate utilizează exclusiv dinamica istorică a seriei PIB pentru a proiecta valorile viitoare. Ele nu reprezintă soluția finală de prognoză, ci **etalonul minim obligatoriu**: orice model multivariat sau de Machine Learning care nu bate constant un `AR(1)` sau un `Random Walk cu drift` în testare *out-of-sample* trebuie respins sau recalibrat.

Un model **ARIMA(p, d, q)** asupra nivelului logaritmat $Y_t$ (sau ARMA asupra creșterii staționare $y_t = \Delta \ln Y_t$) are forma:

$$\phi(L)(1 - L)^d \ln Y_t = c + \theta(L)\varepsilon_t, \qquad \varepsilon_t \sim \mathcal{N}(0, \sigma^2)$$

unde $L$ este operatorul de întârziere (*lag*), $\phi(L) = 1 - \sum_{i=1}^p \phi_i L^i$, iar $\theta(L) = 1 + \sum_{j=1}^q \theta_j L^j$. Pentru serii brute (nesezonalizate), se utilizează **SARIMA(p,d,q)(P,D,Q)_4** cu diferențiere sezonieră $(1 - L^4)^D$.

#### Evaluare în contextul României
- **Avantaje:** Fără risc de supra-parametrizare; imun la lag-urile și erorile de revizuire ale altor indicatori; rapid de rulat în backtesting.
- **Limitări:** Incapabil să detecteze puncte de inflexiune (*turning points*); suferă sever la schimbările de regim (ex. dacă eșantionul include 2020T2 fără dummy, coeficientul AR(1) se deformează artificial spre valori negative).
- **Rol recomandat:** Benchmark de referință pentru calculul *Relative RMSFE* ($\text{RMSFE}_{\text{model}} / \text{RMSFE}_{\text{AR(1)}}$) și testele Diebold–Mariano / Clark–West.

---

### 2.2. Ecuații Bridge (Top-Down și Bottom-Up pe VAB și Utilizări)

#### Intuiție și Formulare Matematică
Ecuațiile *Bridge* rezolvă problema frecvențelor mixte în doi pași transparenți: (1) indicatorii lunari $x_{i, m}$ sunt completați până la sfârșitul trimestrului curent folosind modele auxiliare univariate (ex. `AR(p)` sau `SARIMA` pentru lunile lipsă din trimestru), (2) valorile lunare sunt agregate la frecvență trimestrială (medie pentru indici/rate, sumă pentru fluxuri), iar apoi (3) se estimează o regresie liniară pe PIB sau pe o componentă a acestuia:

$$y_t = \alpha + \sum_{k=1}^{K_y} \rho_k y_{t-k} + \sum_{i=1}^{N} \sum_{j=0}^{K_x} \beta_{i,j} x_{i, t-j}^{(Q)} + u_t$$

unde $x_{i,t}^{(Q)} = \frac{1}{3}(x_{i,3t} + x_{i,3t-1} + x_{i,3t-2})$ pentru indici de volum sau niveluri de sentiment.

#### Abordarea Bottom-Up (Aliniată Conturilor Naționale INS și CNSP)
Un avantaj major pentru România este construcția **ecuațiilor Bridge pe componente**, reflectând modul efectiv în care INS compilează PIB-ul (similar practicii de dezagregare a **Comisiei Naționale de Strategie și Prognoză — CNSP** și echipelor de analiză bancară):

1. **Pe Metoda Producției (Oferta):**
   $$\Delta \text{PIB}_t \approx \sum_{s \in \mathcal{S}} w_{s, t-4}^{\text{VAB}} \cdot \widehat{\Delta \text{VAB}}_{s, t} + w_{\text{imp}, t-4} \cdot \widehat{\Delta \text{ImpoziteNete}}_t$$
   unde sectoarele $\mathcal{S}$ sunt:
   - *Industrie* (legată prin bridge de indicele producției industriale `sts_inpr_m`, PMI Manufacturing, exporturi bunuri);
   - *Construcții* (legată de indicele lucrărilor de construcții `sts_copr_m`, autorizații de construire, cheltuieli de capital bugetare);
   - *Comerț, transport, HoReCa, IT&C, servicii* (legate de volumul cifrei de afaceri în comerț cu amănuntul `sts_trtu_m`, servicii de piață `sts_sepr_m`, înnoptări turistice, înmatriculări auto);
   - *Agricultură* (model satelitar sezonier + estimări anuale);
   - *Impozite nete pe produs* (legate de încasările lunare de TVA și accize din execuția MF, deflatate cu IPC).

2. **Pe Metoda Utilizărilor (Cererea):**
   $$\Delta \text{PIB}_t \approx w_C \widehat{\Delta C}_t + w_G \widehat{\Delta G}_t + w_I \widehat{\Delta I}_t + w_X \widehat{\Delta X}_t - w_M \widehat{\Delta M}_t + \text{Contribuție Stocuri}_t$$
   unde consumul privat ($C$) este legat de vânzările cu amănuntul, masa salarială reală și creditul de consum; formarea brută de capital fix ($I$) de producția de construcții, importurile de bunuri de capital și absorbția PNRR; exporturile ($X$) și importurile ($M$) de datele lunare de comerț internațional cu bunuri (`ei_eteu27_2020_m` / BNR servicii) și cererea externă din Zona Euro.

#### Evaluare în contextul României
- **Avantaje:** Interpretabilitate economică maximă; permite identificarea clară a surselor de creștere (consum vs. investiții vs. export net); ușor de explicat decidenților și comitetelor de investiții.
- **Limitări:** Agregarea lunar→trimestrial cu ponderi egale ($1/3, 1/3, 1/3$) ignoră dinamica intra-trimestrială (luna a 3-a are adesea un efect de *carry-over* diferit față de luna 1); necesită estimarea manuală a multor modele auxiliare pentru lunile lipsă; nu exploatează automat covarianța simultană dintre zeci de serii.

---

### 2.3. Modele MIDAS și U-MIDAS (Mixed-Data Sampling)

#### Intuiție și Formulare Matematică
Modelele **MIDAS** (Ghysels, Santa-Clara & Valkanov 2004; Clements & Galvão 2008) elimină nevoia de agregare rigidă în trepte și de prognoze auxiliare, mapând direct seriile lunare (frecvență înaltă, $m=3$ observații pe trimestru) pe PIB-ul trimestrial. Pentru a evita explozia numărului de parametri atunci când se includ multe lag-uri lunare ($L_{\max}$), ponderile lag-urilor sunt parametrizate printr-o funcție polinomială parsimonioasă $B(L^{1/m}; \theta)$:

$$y_t = \alpha + \sum_{k=1}^{p} \rho_k y_{t-k} + \beta \sum_{j=0}^{L_{\max}} w(j; \theta) \, x_{t - j/m}^{(m)} + \varepsilon_t$$

unde $x_{t - j/m}^{(m)}$ reprezintă indicatorul lunar cu decalaj de $j$ luni față de finalul trimestrului $t$. Cele două scheme clasice de ponderare sunt:
- **Polinomul Almon Exponențial** (2 parametri $\theta_1, \theta_2$):
  $$w(j; \theta_1, \theta_2) = \frac{\exp(\theta_1 j + \theta_2 j^2)}{\sum_{i=0}^{L_{\max}} \exp(\theta_1 i + \theta_2 i^2)}$$
- **Funcția Beta normalizată** (flexibilă pentru descreștere monotonă sau în formă de cocoașă).

Pentru **nowcasting cu informație parțială** (de ex. când sunt disponibile doar luna 1 sau lunile 1 și 2 din trimestrul $t$), se estimează ecuații **MIDAS cu aliniere prin *leads*** (o ecuație separată pentru fiecare moment de publicare: $M_1, M_2, M_3$).

#### Varianta U-MIDAS (Unrestricted MIDAS)
Foroni, Marcellino & Schumacher (2015) au demonstrat că atunci când diferența de frecvență este mică — exact cazul **lunar vs. trimestrial ($m = 3$)** — nu este întotdeauna necesară constrângerea neliniară prin polinoame Almon/Beta. **U-MIDAS** estimează prin OLS (sau Ridge/LASSO) coeficienți neconstrânși pentru fiecare lună a trimestrului:

$$y_t = \alpha + \rho y_{t-1} + \beta_1 x_{t, M1} + \beta_2 x_{t, M2} + \beta_3 x_{t, M3} + \gamma_1 x_{t-1, M1} + \dots + \varepsilon_t$$

#### Extensii moderne relevante pentru România
- **Factor-MIDAS:** extrage 1–3 componente principale (PCA) dintr-un panel mare de serii lunare și le introduce într-o ecuație MIDAS/U-MIDAS.
- **sg-LASSO-MIDAS** (Babii, Ghysels & Striaukas 2022): combină structura MIDAS cu penalizarea *sparse-group LASSO*, permițând introducerea simultană a zeci de indicatori lunari și zilnici (inclusiv consum electric sau date financiare) fără supra-parametrizare.

#### Evaluare în contextul României
- **Avantaje:** Studiile empirice comparative pe România (ex. *Romanian Journal of Economic Forecasting*, cercetări BNR) arată că MIDAS / U-MIDAS oferă câștiguri de acuratețe față de ecuațiile bridge clasice în interiorul trimestrului, deoarece capturează diferențiat impactul lunii 1, lunii 2 și lunii 3 asupra *carry-over*-ului trimestrial.
- **Limitări:** U-MIDAS devine instabilă dacă se introduc simultan mulți indicatori ($N > 3\text{–}4$) fără regularizare; MIDAS neliniar (NLS) poate suferi de convergență la optime locale pe eșantioane scurte.

---

### 2.4. Modele Factoriale Dinamice (DFM), RA-DFM și QFM

#### Intuiție și Formulare Matematică
**Dynamic Factor Models (DFM)** reprezintă standardul de aur al băncilor centrale (ECB, Fed NY, BoE, BNR) pentru nowcasting-ul din seturi de date mari ($N = 30\text{–}100+$ serii) cu frecvențe mixte și lipsuri asimetrice la capătul eșantionului (**ragged-edge problem**). Ideea centrală este că mișcarea comună a zeci de indicatori economici derivă dintr-un număr mic ($r \ll N$) de **factori latenți comuni** $f_t$, restul variației fiind zgomot idiosincratic specific fiecărei serii.

Modelul este formulat în **spațiul stărilor (*state-space*)** la frecvență lunară:

$$\text{Ecuația de măsură:} \qquad X_t = \Lambda f_t + e_t, \qquad e_t \sim \mathcal{N}(0, R)$$

$$\text{Ecuația de tranziție:} \qquad f_t = \sum_{p=1}^{P} A_p f_{t-p} + u_t, \qquad u_t \sim \mathcal{N}(0, Q)$$

Pentru a integra **PIB-ul trimestrial** ($y_t^Q$, observat doar în lunile 3, 6, 9, 12) alături de seriile lunare în același sistem, se aplică aproximarea **Mariano–Murasawa (2003)** pentru diferențe logaritmice trimestriale:

$$y_t^Q \approx \frac{1}{3} y_t^M + \frac{2}{3} y_{t-1}^M + y_{t-2}^M + \frac{2}{3} y_{t-3}^M + \frac{1}{3} y_{t-4}^M$$

unde $y_t^M = \Lambda_y f_t + e_{y,t}$ reprezintă creșterea lunară latentă a PIB. Această identitate leagă direct factorii lunari de variabila țintă trimestrială, în timp ce matricea de selecție din Filtrul Kalman gestionează automat orice valori lipsă (*NaN*) atât în interiorul eșantionului (istoric scurt al unor serii precum BCR PMI), cât și la capăt (*ragged-edge*).

#### Structura pe Blocuri Recomandată pentru România
Pentru a evita ca un singur bloc supra-reprezentat (de ex. 15 subindici de prețuri sau 10 sondaje) să domine factorul global, se utilizează un **DFM cu structură pe blocuri (Block-DFM)** (Bańbura, Giannone & Reichlin 2011):
- **Factor Global (1–2 factori):** încarcă pe toate seriile (captează ciclul economic comun al României).
- **Bloc Activitate Reală / Hard (1 factor):** producție industrială, comerț cu amănuntul, construcții, servicii, comerț exterior, consum electric.
- **Bloc Soft / Sentiment (1 factor):** ESI România, încredere industrie/servicii/consumatori, BCR Manufacturing PMI, Ifo Germania.
- **Bloc Piața Muncii & Prețuri / Nominal (1 factor):** șomaj, salarii, IAPC, IPPI.
- **Bloc Extern / Financiar (1 factor):** PIB Zona Euro/Germania, PMI Zona Euro, credit neguvernamental real, ROBOR/EURIBOR, curs real.

Estimarea parametrilor $(\Lambda, A_1 \dots A_P, R, Q)$ se realizează prin **algoritmul Expectation-Maximization (EM)** combinat cu **Kalman Filter și Kalman Smoother** (Bańbura & Modigliani 2014).

#### News Decomposition (Decompunerea pe Știri)
Un atu operațional major al DFM este capacitatea de a explica *de ce* s-a modificat prognoza între două date ($v$ și $v+1$) după apariția unor noi date statistice:

$$\mathbb{E}[y_T \mid \Omega_{v+1}] - \mathbb{E}[y_T \mid \Omega_v] = \sum_{j \in \mathcal{J}_{v+1}} \underbrace{\delta_{j, v+1}}_{\text{pondere Kalman}} \cdot \underbrace{\left( x_{j, t_j}^{(v+1)} - \mathbb{E}[x_{j, t_j} \mid \Omega_v] \right)}_{\text{surpriza statistică (news)}}$$

Astfel, la fiecare comunicat INS sau Eurostat, echipa de prognoză obține instantaneu o atribuire matematică exactă (ex.: *„Nowcast-ul PIB pentru T3 a crescut cu +0.18 pp: +0.12 pp din surpriza pozitivă a vânzărilor cu amănuntul, +0.09 pp din producția industrială și -0.03 pp din înrăutățirea ESI”*).

#### Extensia RA-DFM (Release-Augmented DFM) pentru Revizuirile INS
Conform **Pleșa, Sîrbu & Tănase (2025, BNR Occasional Papers No. 39)**, în economiile emergente cu revizuiri ample, variabila preliminară $y_t^{(r)}$ (ex. *Semnal* sau *Provizoriu 1*) diferă sistematic de varianta finală $y_t^{(F)}$. **RA-DFM** extinde vectorul de observații incluzând simultan diversele etape de publicare (*releases*) și corelând erorile de revizuire în sistemul state-space. Astfel, filtrul Kalman învață dacă estimările preliminare ale INS tind să subestimeze sau să supraestimeze anumite componente (ex. comerț exterior, investiții) și ajustează automat prognoza curentă.

#### Extensia QFM (Quantile Factor Model) & Growth-at-Risk
Pentru evaluarea riscurilor asimetrice, factorii extrași din DFM (sau factori dependenți de cuantilă $\tau \in \{0.05, 0.10, 0.25, 0.50, 0.75, 0.90\}$) sunt utilizați în **regresii cuantilică (Growth-at-Risk, Adrian, Boyarchenko & Giannone 2019)**:

$$Q_\tau(y_{t+h} \mid \Omega_t) = \alpha_\tau + \beta_\tau y_t + \gamma_\tau f_t^{\text{macro}} + \psi_\tau \text{FCI}_t$$

unde $\text{FCI}_t$ este un Indice al Condițiilor Financiare pentru România (spread suveran, ROBOR, curs, volatilitate BVB, credit). Cercetările recente ale BNR explorează QFM tocmai pentru a surprinde asimetria severă a riscurilor de recesiune în momente de stres financiar sau energetic.

---

### 2.5. Modele VAR Bayesiene (BVAR, MF-BVAR, FAVAR, TVP-SV-VAR)

#### Intuiție și Formulare Matematică
Modelele Vector Autoregressive (VAR) captează interdependențele dinamice bidirecționale dintre PIB și variabilele macroeconomice (inflație, dobândă, curs, cerere externă, deficit bugetar). Însă cu $n = 8\text{–}15$ variabile și $p = 4$ lag-uri trimestriale, un VAR neconstrâns are $n^2 p + n \approx 260\text{–}915$ parametri — imposibil de estimat prin OLS pe doar $T \approx 100$ trimestre disponibile pentru România.

**BVAR** rezolvă „blestemul dimensionalității” prin aplicarea unor distribuții *a priori* (**Minnesota Prior**, Litterman 1986) care restrâng coeficienții lag-urilor îndepărtate spre zero, permițând datelor să domine doar acolo unde semnalul este robust:

$$Y_t = c + \sum_{l=1}^{p} A_l Y_{t-l} + \varepsilon_t, \qquad \varepsilon_t \sim \mathcal{N}(0, \Sigma)$$

În implementarea modernă **Giannone, Lenza & Primiceri (GLP 2015)**, hiperparametrii de restrângere ($\lambda$ — *overall tightness*, $\mu$ — *sum-of-coefficients*, $\delta$ — *co-persistence*) nu sunt fixați arbitrar, ci sunt **estimați ierarhic** prin maximizarea densității marginale a datelor (*marginal likelihood*).

#### Tratarea șocului COVID-19 (Lenza & Primiceri 2022)
Pentru România, includerea trimestrelor 2020T2–2020T3 în estimarea BVAR fără corecție distruge matricea de covarianță $\Sigma$ și benzile de incertitudine (*fan charts*). Soluția standard este modelul **BVAR cu scalarea volatilității pandemice (Lenza & Primiceri 2022)**:

$$\varepsilon_t \sim \mathcal{N}(0, s_t^2 \Sigma), \qquad s_t = \begin{cases} \bar{s}_0, \bar{s}_1, \bar{s}_2 & \text{pentru } t \in \{\text{2020T2, 2020T3, 2020T4}\} \\ 1 + (\bar{s}_2 - 1)\rho^{t - t_0} & \text{ulterior} \end{cases}$$

Aceasta permite păstrarea tuturor datelor în eșantion fără a lăsa șocul exogen din 2020 să altereze coeficienții dinamici ai ciclului economic normal.

#### Variante Avansate pentru România
- **MF-BVAR (Mixed-Frequency BVAR, Schorfheide & Song 2015):** Integrează serii lunare și PIB trimestrial într-un singur sistem Bayesian în spațiul stărilor, estimat prin Gibbs Sampling. Excelent pentru orizonturi $T_0 \dots T+6$, însă costisitor computațional în backtesting extensiv.
- **FAVAR (Factor-Augmented VAR):** Include 2–3 factori extrași dintr-un set larg de indicatori (conform practicii BNR în analiza transmisiei monetare) alături de PIB, inflație și rata dobânzii.
- **Conditional BVAR Forecasting (Waggoner & Zha 1999):** Permite generarea traiectoriei PIB-ului României **condiționat** de ipoteze exogene privind PIB-ul Zonei Euro, dobânda BNR, prețul petrolului/gazelor sau o consolidare fiscală planificată. Aceasta este unealta de bază pentru scenariile de politică economică și testele de stres.
- **TVP-SV-VAR (Time-Varying Parameters with Stochastic Volatility):** Captează evoluția treptată a parametrilor (ex. scăderea elasticității PIB față de agricultură sau schimbarea transmisiei dobânzii pe măsură ce piața financiară s-a dezvoltat), dar necesită restricții puternice pe un eșantion scurt.

---

### 2.6. Modele Structurale și Semi-Structurale (MAMTF, DSGE R.E.M. 2.0, Ecuații Simultane CNSP)

#### Rolul în Ecosistemul Instituțional din România
Instituțiile oficiale din România utilizează această clasă de modele ca pilon central pentru **consistență macroeconomică pe termen mediu și analize contrafactuale**:
1. **BNR — MAMTF (Modelul pentru Analiză și Prognoză pe Termen Mediu):** Model semi-structural de tip *Quarterly Projection Model (QPM)* / Neo-Keynesian în *gaps* (deviații de la trendurile potențiale). Include blocuri pentru output gap, curba Phillips (inflație core și componente exogene), regula de politică monetară (Taylor rule), paritatea descoperită a dobânzilor (UIP) și blocul extern (Zona Euro).
2. **BNR — DSGE (R.E.M. 2.0 — Romanian Economic Model):** Dezvoltat de Copaciu, Nalban & Bulete și utilizat ca *„shadow model”* în paralel cu MAMTF (alături de contribuții academice precum Caraiani în *Romanian Journal of Economic Forecasting*). Este un model de echilibru general stocastic dinamic estimat Bayesian, cu caracteristici calibrate pe România: economie mică deschisă, **euroizare parțială** a bilanțurilor și creditului, fricțiuni financiare (accelerator financiar), **petrolul/energia** ca input intermediar explicit și inflație dezagregată (core vs. administrată).
3. **CNSP (Comisia Națională de Strategie și Prognoză):** Utilizează sisteme de **ecuații simultane** și balanțe macroeconomice care leagă conturile naționale (resurse și utilizări), piața muncii, sectorul bugetar (venituri/cheltuieli publice) și balanța de plăți, integrate cu ipoteze exogene privind fondurile UE/PNRR și mediul extern.

#### Compromis și Recomandare
Modelele QPM și DSGE sunt **nepotrivite pentru nowcasting ($T_0$)** din cauza structurii teoretice rigide și a incapacității de a ingera zeci de indicatori lunari eterogeni; în schimb, sunt ideale pentru **coerența pe termen mediu ($T+4 \dots T+12$)**, separarea *PIB potențial vs. output gap* și analiza șocurilor structurale (ex. impactul unei creșteri permanente a taxelor sau al unei divergențe FED–BCE). Pentru o echipă care construiește un sistem de prognoză de la zero, se recomandă începerea cu DFM + Bridge + BVAR și adăugarea unui modul QPM simplificat (4–6 ecuații comportamentale în *gaps*) în faza de maturizare.

---

### 2.7. Machine Learning, Regularizare și Deep Learning

#### Modele Liniare Regularizate (LASSO, Ridge, Elastic Net, sg-LASSO)
În contextul României ($T \approx 100\text{–}110$ trimestre post-2000, $N = 50\text{–}150$ potențiali predictori), regresia regularizată este una dintre cele mai eficiente metode ML:

$$\min_{\beta} \frac{1}{2T} \left\| y - X\beta \right\|_2^2 + \lambda \left[ \alpha \|\beta\|_1 + \frac{1-\alpha}{2}\|\beta\|_2^2 \right]$$

- **LASSO ($\alpha = 1$):** Forțează coeficienții irelevanți exact la zero (selecție automată de variabile).
- **Elastic Net ($\alpha \in (0, 1)$):** Păstrează grupuri de variabile corelate (de ex. subindici de încredere sau multiple maturități de dobândă), evitând selecția instabilă a unui singur reprezentant.
- **sg-LASSO-MIDAS:** Aplică penalizare structurată pe grupuri de lag-uri ale aceluiași indicator lunar, păstrând forma netedă a polinoamelor MIDAS simultan cu eliminarea indicatorilor inutili. Studiile empirice pe România confirmă că metodele tip LASSO filtrează eficient zgomotul din seriile cu frecvență înaltă și stabilizează prognoza.

#### Metode Bazate pe Arbori de Decizie (Random Forest, XGBoost, LightGBM, CatBoost)
- **Potențial:** Captează nativ **neliniarități și efecte de prag** (ex. impactul condițiilor financiare devine mult mai puternic în timpul crizelor decât în expansiuni; efectul secetei sau al șocurilor energetice).
- **Capcană critică pe date macro:** Arborii nu pot **extrapola** în afara intervalului observat în antrenare și tind să supra-învețe sever pe 100 de observații trimestriale.
- **Soluții de mitigare dacă se utilizează Boosting/RF:**
  1. *Target detrended / stationary* (creștere QoQ, nu niveluri);
  2. Constrângeri stricte de regularizare (`max_depth=2` sau `3`, `min_child_samples >= 10`, *shrinkage* mic);
  3. **Panel Pooling (Cross-Country Transfer Learning):** Antrenarea unui model LightGBM/XGBoost pe un panel format din economiile Europei Centrale și de Est + Zona Euro (RO, PL, CZ, HU, BG, DE, EA20 — multiplicând eșantionul de $7\times$–$10\times$, la ~700–1.000 observații trimestriale) folosind caracteristici standardizate (z-scores) și efecte fixe de țară.
  4. **Local Linear Forests** sau **Macroeconomic Random Forests (Goulet Coulombe 2020)**, care combină arbori pentru definirea regimurilor cu regresii Ridge locale în frunze (permițând extrapolare liniară stabilă).

#### Deep Learning (LSTM, Temporal Fusion Transformer, N-BEATS)
Pentru serii trimestriale univariat-naționale de ~100 de puncte, arhitecturile Deep Learning antrenate de la zero sunt **nerecomandate** în producția primară din cauza varianței enorme a estimării și lipsei de interpretabilitate economică. Ele pot fi explorate doar ca exercițiu secundar dacă sunt pre-antrenate pe un panel larg multinațional (hundreds of countries/series) sau aplicate exclusiv pe serii zilnice/orare de înaltă frecvență (ex. agregarea consumului electric Transelectrica sau a tranzacțiilor zilnice înainte de introducerea în DFM).

---

### 2.8. Combinarea Prognozelor (Ensembling) și Reconcilierea Ierarhică

Deoarece erorile modelelor individuale nu sunt perfect corelate, combinarea prognozelor (*Forecast Combination*) reduce consistent varianța erorii de prognoză (*Timmermann 2006*).

1. **Scheme de ponderare recomandate:**
   - **Medie simplă / Trimmed Mean (Media trunchiată):** Elimină cea mai optimistă și cea mai pesimistă prognoză din ansamblu — surprinzător de greu de bătut (*Forecast Combination Puzzle*) pe eșantioane mici.
   - **Ponderare Invers-MSE (Bates–Granger):** $w_{i, t} \propto \left(\sum_{s=t-W}^{t-1} e_{i,s}^2\right)^{-1}$ pe o fereastră mobilă (ex. $W = 12\text{–}16$ trimestre).
   - **Dynamic Model Averaging / Selection (DMA/DMS, Raftery et al.):** Permite ponderilor să evolueze în timp, acordând automat greutate mai mare modelelor non-liniare/ML în perioade de turbulență și modelelor DFM/BVAR liniare în perioade stabile.
   - **Stacking Regularizat (Ridge / Constrained Least Squares cu $w_i \ge 0, \sum w_i = 1$):** Optimizat exclusiv *out-of-sample* pe vintage-uri istorice.

2. **Reconcilierea Ierarhică (Top-Down vs. Bottom-Up — MinT):**
   Când se produc prognoze atât pentru PIB agregat (din DFM/BVAR), cât și pentru componentele sale (VAB pe sectoare și Utilizări din Bridge/MIDAS), suma componentelor nu coincide exact cu prognoza directă a totalului:
   $$\hat{y}_{\text{PIB}}^{\text{direct}} \neq \sum_k w_k \hat{y}_k^{\text{componentă}}$$
   Metoda **MinT (Minimum Trace, Wickramasuriya et al. 2019)** ajustează optim atât totalul, cât și componentele, minimizând suma varianțelor erorilor de prognoză sub constrângerea de aditivitate contabilă $S \tilde{y} = \tilde{y}$, exploatând matricea de covarianță a reziduurilor istorice ale fiecărui nivel.

---

### 2.9. Matrice Comparativă Completă a Metodologiilor

| Familie de Modele | Orizont Optim | Suport Ragged-Edge & Frecvență Mixtă | Rezistență la Revizuiri INS | Interpretabilitate / News Attribution | Risc Overfitting ($T \approx 100$) | Complexitate Implementare | Rol Recomandat în Arhitectură |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **AR(1) / SARIMA** | $T_0 \dots T+2$ | Nu (doar trimestrial) | Scăzută (sensibil la ultimul punct) | Minimă (doar inerție) | Foarte scăzut | Foarte redusă | **Benchmark obligatoriu** |
| **Bridge Equations (Bottom-Up)** | $T_0 \dots T+1$ | Parțial (necesită modele auxiliare AR) | Medie | **Foarte ridicată** (VAB & Utilizări) | Scăzut–Mediu | Redusă | **Pilon Core #1** (explicabilitate contabilă) |
| **MIDAS / U-MIDAS** | $T_0 \dots T+2$ | **Da** (mapare directă lunar→trim.) | Medie | Ridicată | Mediu (ridicat la U-MIDAS cu $N$ mare) | Redusă–Medie | **Pilon Core #2** (dinamica intra-trimestrială) |
| **DFM (EM + Kalman)** | $T_0 \dots T+2$ | **Excelent** (nativ pentru orice lipsă) | Ridicată (filtrare zgomot idiosincratic) | **Excelentă** (*News Decomposition*) | Scăzut–Mediu | Ridicată | **Motor principal Nowcasting** |
| **RA-DFM** | $T_0 \dots T+1$ | **Excelent** | **Maximă** (învață structura revizuirilor) | Ridicată | Mediu | Foarte ridicată | **Extensie avansată Nowcasting RO** |
| **BVAR (GLP + Lenza–Primiceri)** | $T+1 \dots T+8$ | Doar în varianta MF-BVAR | Ridicată (shrinkage Bayesian) | Ridicată (IRF, FEVD, scenarii) | Scăzut (controlat de priors) | Medie–Ridicată | **Motor principal Termen Scurt-Mediu & Scenarii** |
| **QPM / DSGE (MAMTF / R.E.M.)** | $T+4 \dots T+12$ | Nu | Ridicată (ancorat în trend potențial) | Maximă (structurală) | Scăzut (calibrat/Bayesian) | Foarte ridicată | **Coerență medie & analiză de șocuri (Shadow)** |
| **sg-LASSO / Elastic Net** | $T_0 \dots T+4$ | Da (cu structură MIDAS/lags) | Medie | Ridicată (coeficienți rari) | Scăzut–Mediu (validat CV) | Medie | **Predictor ML principal & selecție variabile** |
| **XGBoost / RF (Panel CEE)** | $T_0 \dots T+4$ | Doar prin feature engineering | Medie | Medie (SHAP values) | **Ridicat** (fără panel pooling) | Medie–Ridicată | **Detector non-liniarități / puncte de inflexiune** |
| **Quantile / QFM (GaR)** | $T_0 \dots T+4$ | Da (prin factori DFM) | Medie | Ridicată (risc de coadă) | Mediu | Medie | **Evaluare riscuri asimetrice (*Fan Charts*)** |

---

## 3. Datele Necesare, Coduri Exacte și Surse Programatice

Calitatea prognozei macroeconomice în România este determinată în proporție de ~70% de calitatea ingineriei datelor, alinierea calendarelor și gestionarea seriilor ajustate sezonier. Mai jos este inventarul complet, structurat pe **7 blocuri informaționale**, cu codurile oficiale **Eurostat**, **INS TEMPO-Online**, **BNR** și **ECB**.

### 3.1. Data Dictionary Structurat pe 7 Blocuri

#### Bloc 1: Conturi Naționale — Variabila Țintă și Descompunerea Contabilă
| Indicator | Sursă & Cod Dataset / Matrice Exact | Frecvență | Lag Publicare | Transformare Recomandată | Rol în Model |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **PIB real și nominal total (`B1GQ`)** | Eurostat: `namq_10_gdp` (`geo=RO`, `na_item=B1GQ`, `unit=CLV_PCH_PRE` QoQ / `CLV_PCH_SM` YoY / `CLV10_MEUR` / `CP_MNAC`, `s_adj=SCA, NSA`)<br>INS TEMPO: `CON106A`, `CON106P`, `CON106I` | Trimestrială | Semnal: $T+45$z<br>Prov.1: $T+65$z<br>Prov.2: $T+95$z | Ținta principală: QoQ % (`SCA`, sau $\Delta \ln \times 100$); secundar YoY % | Variabilă țintă principală |
| **Componente Utilizări (`P31_S14`, `P3_S13`, `P51G`, `P52_P53`, `P6`, `P7`)** | Eurostat: `namq_10_gdp` (`P31_S14` Consum gospodării, `P3_S13` Consum guv., `P51G` FBCF, `P6` Exporturi, `P7` Importuri)<br>INS TEMPO: `CON106P` | Trimestrială | $T+65$z (Prov.1) | Contribuții la creștere (pp) și $\Delta \ln$ QoQ | Bridge Bottom-Up (Cerere) & reconciliere MinT |
| **Valoare Adăugată Brută pe 10 ramuri CAEN (`A*10`)** | Eurostat: `namq_10_a10` (`geo=RO`, secțiuni A, B-E, F, G-I, J, K, L, M-N, O-Q, R-U)<br>INS TEMPO: `CON106P` | Trimestrială | $T+65$z (Prov.1) | $\Delta \ln$ QoQ (`SCA`); calcul **PIB non-agricol** (Total minus ramura A) | Bridge Bottom-Up (Ofertă) & separare agricultură |
| **PIB Regional (structură structurală/anuală)** | INS TEMPO: `CON103I` (macroregiuni, regiuni, județe) | Anuală | $T+12\text{–}18$ luni | Ponderi regionale / verificare revizuiri anuale | Calibrare structurală și revizuiri |

#### Bloc 2: Activitate Reală („Hard Data” — Lunar)
| Indicator | Sursă & Cod Exact | Frecvență | Lag Publicare | Transformare Recomandată | Rol în Model |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Indicele Producției Industriale (Total & Prelucrătoare)** | Eurostat: `sts_inpr_m` (`geo=RO`, `nace_r2=B-D`, `C`, `s_adj=SCA`)<br>INS TEMPO: `IND104H` / serii lunare industrie | Lunară | $T+40\text{–}45$z | $\Delta \ln$ MoM și medie mobilă 3M (`SCA`) | Proxy direct VAB Industrie (Bridge, DFM, MIDAS) |
| **Cifra de afaceri în comerț cu amănuntul (volum)** | Eurostat: `sts_trtu_m` (`geo=RO`, `nace_r2=G47`, `indic_bt=TOVV`, `s_adj=SCA`)<br>INS TEMPO: `COM104A` / com. presă INS | Lunară | $T+35\text{–}38$z | $\Delta \ln$ MoM (deflatată, `SCA`) | Proxy principal Consum privat (`P31_S14`) |
| **Indicele lucrărilor de construcții (clădiri & inginerie)** | Eurostat: `sts_copr_m` (`geo=RO`, `nace_r2=F`, `s_adj=SCA`)<br>INS TEMPO: `CNT104B` | Lunară | $T+45\text{–}50$z | $\Delta \ln$ MoM (`SCA`, netezită 3M) | Proxy VAB Construcții și componentă FBCF |
| **Producția / Cifra de afaceri în servicii de piață** | Eurostat: `sts_sepr_m` (`Production in services`) / `sts_setu_m`<br>INS: servicii prestate populației și întreprinderilor | Lunară | $T+45\text{–}55$z | $\Delta \ln$ MoM (`SCA`) | Proxy VAB Servicii (G–N), pondere >50% din PIB |
| **Comerț internațional cu bunuri (Exporturi & Importuri FOB/CIF)** | Eurostat: `ei_eteu27_2020_m` / `ext_st_eu27_2020sitc` (sau BNR Balanța de Plăți lunară)<br>INS TEMPO: `EXP101J` / `IMP101J` | Lunară | $T+40$z (primar) | Deflatare cu prețuri externe/IPPI + $\Delta \ln$ MoM (`SCA`) | Proxy Export net (`P6`, `P7`) și investiții (import bunuri capital) |
| **Autorizații de construire (clădiri rezidențiale)** | INS TEMPO / Eurostat `sts_cobp_m` | Lunară | $T+30\text{–}35$z | $\Delta \ln$ sau deviație față de trend (`SCA`) | Indicator avansat (*leading*) pentru construcții |
| **Turism (înnoptări) & Înmatriculări auto noi** | INS TEMPO (`TUR105H`), DGPCI / ACEA | Lunară | $T+15\text{–}35$z | $\Delta \ln$ MoM (`SCA`) | Proxy HoReCa și consum bunuri durabile |

#### Bloc 3: Indicatori de Sentiment și Încredere („Soft Data” — Lag Minim)
| Indicator | Sursă & Cod Exact | Frecvență | Lag Publicare | Transformare Recomandată | Rol în Model |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Economic Sentiment Indicator (ESI) & componente sectoriale** | Eurostat DG ECFIN: `ei_bssi_m_r2` (`geo=RO`, `indic=BS-ESI-I`, Industrie, Servicii, Comerț, Construcții, Consumatori, EEI) | Lunară | **$T-2$z** (final de lună!) | Nivel standardizat (z-score) și diferență $\Delta_1$ / $\Delta_3$ | Ancoră timpurie DFM (singurul set disponibil în luna 3 înainte de închiderea trimestrului) |
| **BCR Romania Manufacturing PMI** | S&P Global / BCR (lansat recent, serie din ~2023) | Lunară | **$T+1$z** (prima zi lucrătoare) | Nivel ($>50$ expansiune) și $\Delta_1$; tratat ca serie cu istoric scurt în EM-Kalman | Puls rapid al industriei prelucrătoare (comenzi noi, ocupare) |
| **Indicatorul de Încredere Macroeconomică CFA România** | Asociația CFA România | Lunară | $T+20\text{–}25$z | Nivel & componenta de condiții curente/anticipate | Semnal suplimentar din rândul analiștilor financiari |

#### Bloc 4: Piața Muncii și Prețuri
| Indicator | Sursă & Cod Exact | Frecvență | Lag Publicare | Transformare Recomandată | Rol în Model |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Rata șomajului BIM** | Eurostat: `une_rt_m` (`geo=RO`, `s_adj=SA`)<br>INS: comunicare lunară șomaj BIM | Lunară | $T+30$z | Diferență $\Delta_1$ (pp) | Bloc Piața Muncii (DFM, BVAR) |
| **Efectiv salariați & Câștig salarial mediu net** | INS TEMPO: `FOM104D`, `FOM106E` / comunicate lunare INS | Lunară | $T+40\text{–}45$z | **Masa salarială reală** $= \Delta \ln(\text{Salariu net} \times \text{Efectiv} / \text{IPC})$ | Determinant fundamental al consumului privat |
| **Indicele Costului Forței de Muncă (LCI)** | Eurostat: `lc_lci_r2_q` (`geo=RO`) | Trimestrială | $T+65$z | $\Delta \ln$ QoQ (`SCA`) | Presiuni costuri salariale și competitivitate |
| **Inflația IAPC / IPC & Core** | Eurostat: `prc_hicp_midx`, `prc_hicp_manr`<br>INS TEMPO: `IPC101A` | Lunară | $T+12\text{–}15$z | $\Delta \ln$ MoM (`SCA`), utilizată și ca deflator pentru serii nominale | Deflatare serii nominale; bloc nominal BVAR/QPM |
| **Prețurile Producției Industriale (IPPI)** | Eurostat: `sts_inpp_m` (`geo=RO`) | Lunară | $T+32$z | $\Delta \ln$ MoM | Deflator pentru producție/exporturi și presiuni în amonte |

#### Bloc 5: Sector Monetar, Financiar și Credit
| Indicator | Sursă & Cod Exact | Frecvență | Lag Publicare | Transformare Recomandată | Rol în Model |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Dobânda de politică monetară BNR, ROBOR 3M, IRCC** | BNR (Baza de date interactivă) / ECB SDMX API (`FM` dataflow) | Zilnică / Lunară | $T+0\text{–}1$z | Nivel sau diferență $\Delta_1$; dobânda reală ex-post/ex-ante ($r_t - \pi_t$) | Transmisie monetară (BVAR, FCI pentru Growth-at-Risk) |
| **Masa monetară M1, M2, M3** | BNR (Statistică monetară) / ECB Data Portal API (`BSI` dataflow, `RO`) | Lunară | $T+25$z | Creștere reală (deflatată cu IPC) și viteza de circulație | Lichiditate agregată în economie |
| **Creditul neguvernamental (RON vs. Valută; Populație vs. Companii)** | BNR (Baza de date interactivă) / ECB Data Portal API | Lunară | $T+25$z | Flux de credit (*credit impulse*) și creștere reală YoY/MoM | Finanțare consum și investiții; captare euroizare parțială |
| **Curs de schimb EUR/RON & REER** | BNR XML (`curs.bnr.ro`) / Eurostat `ert_eff_ic_m` | Zilnică / Lunară | $T+0$z | $\Delta \ln$ MoM | Competitivitate externă și canal bilanțier |
| **Randamente titluri de stat RO 10Y & Indice BVB BET** | ECB (`IRS` / `YC`), BNR, Bursa de Valori București | Zilnică / Lunară | $T+0$z | Spread RO 10Y – DE 10Y (bps); randament log BET | Indice condiții financiare (FCI) & prime de risc |

#### Bloc 6: Sector Fiscal-Bugetar și Fonduri Europene / PNRR
| Indicator | Sursă & Cod Exact | Frecvență | Lag Publicare | Transformare Recomandată | Rol în Model |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Execuția bugetară consolidată (Venituri TVA, Impozit profit/venit, Cheltuieli de capital, Sume FEN/PNRR)** | Ministerul Finanțelor (raportare lunară execuție buget general consolidat) | Lunară | $T+25\text{–}30$z | Flux lunar deflatat și ajustat sezonier; pondere în PIB nominal; impuls fiscal | Proxy în timp real pentru consum (TVA), investiții publice (CapEx + FEN/PNRR) și șocuri fiscale |
| **Conturi nefinanciare trimestriale ale administrației publice** | Eurostat: `gov_10q_ggnfa` (`geo=RO`) | Trimestrială | $T+95$z | % din PIB, $\Delta$ anuală a soldului primar | Calibrare BVAR fiscal & coerență ESA 2010 |
| **Stadiul absorbției PNRR & Coeziune** | MIPE (raportări oficiale plăți/cereri de rambursare) | Lunară / Trimestrială | Variabil | Flux cumulat deflatat / Dummy de tranșe mari | Ajustare expert & exogene pentru FBCF |

#### Bloc 7: Mediu Extern și Date Alternative de Frecvență Ridicată
| Indicator | Sursă & Cod Exact | Frecvență | Lag Publicare | Transformare Recomandată | Rol în Model |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **PIB Zona Euro (`EA20`) și Germania (`DE`)** | Eurostat: `namq_10_gdp` (`geo=EA20, DE`, `s_adj=SCA`) | Trimestrială | $T+30$z (Eurostat Flash) | $\Delta \ln$ QoQ (`SCA`) | Ancoră externă (publicat cu ~15 zile înainte de Semnalul INS!) |
| **Ifo Business Climate (DE), ZEW, PMI Zona Euro & Germania** | Ifo Institut, ZEW, S&P Global, Eurostat (`ei_bssi_m_r2` pentru `EA20`/`DE`) | Lunară | $T-5\text{z}$ până la $T+1\text{z}$ | Nivel standardizat / $\Delta_1$ | Indicator avansat pentru industria și exporturile RO |
| **Euribor 3M, Preț Petrol Brent, Gaze TTF** | ECB API, ICE/FRED/Yahoo Finance | Zilnică / Lunară | $T+0$z | $\Delta \ln$ MoM (Brent, TTF), nivel (Euribor) | Șocuri externe de ofertă și condiții financiare globale |
| **Consum și sarcină electrică națională (Transelectrica)** | CNTEE Transelectrica (`transelectrica.ro` — date SEN orare/zilnice) | Orară / Zilnică | $T+1$z | Agregare lunară, **ajustare de temperatură** (Grade-Zile Încălzire/Răcire HDD/CDD) + `JDemetra+` | Proxy fizic imediat pentru activitatea industrială și de servicii |
| **Google Trends, Trafic Port Constanța / Marfă, e-Factura / Carduri** | Google Trends API, APMC / INS Transporturi, date interne bancare (dacă există) | Săptămânală / Lunară | $T+1\text{–}30$z | Indici de căutare șomaj/auto/imobiliare, creștere reală volume | Semnal suplimentar în perioade de șocuri rapide (crize, lockdown) |

---

### 3.2. Integrare Programatică: API-uri, Endpoints și Protocoale de Extracție

Un sistem de producție trebuie să elimine complet descărcarea manuală a fișierelor Excel. Arhitectura de ingestie se bazează pe patru conectori principali:

1. **Eurostat Dissemination API (REST / JSON-stat & SDMX-CSV):**
   - Endpoint de bază:
     `https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data/{DATASET_CODE}`
   - Exemplu interogare PIB real România (creștere YoY, ajustată sezonier și calendaristic):
     `https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data/namq_10_gdp?geo=RO&unit=CLV_PCH_SM&s_adj=SCA&na_item=B1GQ`
   - Exemplu interogare creștere QoQ România: înlocuire `unit=CLV_PCH_PRE`.
   - Biblioteci recomandate: `eurostat` în Python (`eurostat.get_data_df('namq_10_gdp', filter_pars={'geo': 'RO'})`) și pachetul oficial `eurostat` în R.

2. **INS TEMPO-Online JSON API:**
   - Structura REST JSON a INS (`statistici.insse.ro:8077/tempo-ins/`):
     - Arbore de domenii/context: `http://statistici.insse.ro:8077/tempo-ins/context/`
     - Metadate și structură matrice (ex. `CON106P`, `CON103I`): `http://statistici.insse.ro:8077/tempo-ins/matrix/{MATRIX_CODE}`
     - Extragere observații prin `POST` către endpoint-ul de pivot/query cu ID-urile dimensiunilor selectate.
   - Biblioteci recomandate: pachetul R **`TEMPO`** (CRAN / `rprojectromania.r-universe.dev` — `tempo_meta()`, `tempo_get()`) sau biblioteca Python **`tempo.py`** (`LeafNode.by_code('CON106P')`), completată cu *retry/backoff* robust deoarece serverul TEMPO poate avea ferestre de latență.

3. **ECB Data Portal SDMX API (pentru datele monetare și financiare raportate de BNR către BCE):**
   - Deoarece BNR nu oferă un API REST generalizat pentru toate cele peste 4.500 de serii din Baza de date interactivă (ci doar fișiere XML oficiale pentru cursul valutar la `curs.bnr.ro` și exporturi XLSX/CSV din portal), **ECB SDMX 2.1 REST API** (`https://data-api.ecb.europa.eu/service/data/{DATAFLOW}/{KEY}?format=csvdata`) oferă cel mai stabil canal programatic oficial pentru seriile armonizate ale României (rate de dobândă, agregate monetare, credit, randamente titluri pe 10 ani).
   - Pentru seriile exclusiv naționale din BNR (ex. ROBOR pe scadențe, IRCC, detalii credit neguvernamental) și pentru execuția bugetară lunară a MF, se implementează parsere automate dedicate (XML pentru `curs.bnr.ro`, descărcare programatică XLSX/HTML din BNR/MF cu validare strictă de schemă).

---

### 3.3. Designul Bazei de Date „Vintage” (Real-Time Data Warehouse)

Cea mai frecventă eroare în cercetarea macroeconomică este testarea modelelor pe seria *finală* descărcată astăzi (*in-sample look-ahead bias*), ignorând faptul că în timp real modelul ar fi văzut o cifră provizorie diferită și o ajustare sezonieră diferită.

Pentru a permite **backtesting pseudo-real-time** autentic și antrenarea modelelor **RA-DFM**, baza de date trebuie proiectată ca un depozit bitemporal (*Vintage Database*) în DuckDB sau PostgreSQL:

| Coloană | Tip Date | Descriere și Rol |
| :--- | :--- | :--- |
| `series_id` | `VARCHAR` | Identificator canonic intern (ex. `RO_GDP_QOQ_SCA`, `RO_IND_PROD_MOM`) |
| `reference_period` | `DATE` | Perioada la care se referă observația (ex. `2025-09-01` pentru T3 sau septembrie) |
| `vintage_date` | `DATE` | Data calendaristică exactă la care valoarea a devenit publică/cunoscută (`2025-11-14`) |
| `value` | `DOUBLE` | Valoarea numerică observată la acel `vintage_date` |
| `unit` | `VARCHAR` | Unitatea de măsură (`PCH_PRE`, `IDX_2021`, `RON_MN`, `PCT`) |
| `s_adj` | `VARCHAR` | Tip ajustare (`NSA`, `SA`, `SCA`) |
| `release_type` | `VARCHAR` | Etapa publicării (`FLASH`, `PROV_1`, `PROV_2`, `SEMI_DEF`, `DEF`, `REVISED`) |
| `source_code` | `VARCHAR` | Sursa și codul original (`EUROSTAT:namq_10_gdp`, `INS:CON106P`) |

**Regulă de aur la interogare:** Pentru a simula o prognoză făcută la orice dată istorică $v^*$, pipeline-ul execută interogarea `WHERE vintage_date <= v*` și păstrează, pentru fiecare `(series_id, reference_period)`, cea mai recentă înregistrare cu `vintage_date` maxim $\le v^*$.

---

## 4. Arhitectura Recomandată și Stack-ul Tehnologic

### 4.1. Diagrama Arhitecturii End-to-End

```mermaid
flowchart TD
    S1["Surse API Oficiale (Eurostat REST, INS TEMPO, ECB SDMX)"] --> ING["Pipeline Ingestie & QA (Validare scheme, alerte revizuiri)"]
    S2["Surse Naționale & Alternative (BNR XML/Portal, MF Execuție, Transelectrica, BCR PMI)"] --> ING
    ING --> VDB[("Vintage Data Warehouse (DuckDB / PostgreSQL bitemporal)")]
    VDB --> PREP["Preprocesare Econometrică (JDemetra+ SA, Deflatare, Outlieri Lenza-Primiceri, Staționaritate)"]
    PREP --> L1["Strat 1: Nowcasting T0 (DFM/RA-DFM, U-MIDAS, Bridge VAB/Utilizări)"]
    PREP --> L2["Strat 2: Short & Medium T+1..T+8 (BVAR GLP, sg-LASSO-MIDAS, Panel LightGBM)"]
    PREP --> L3["Strat 3: Riscuri & Scenarii (Growth-at-Risk / QFM, Conditional BVAR)"]
    L1 --> ENS["Ensemble & Reconciliere Ierarhică (Invers-MSE / DMA + MinT)"]
    L2 --> ENS
    L3 --> FC["Fan Charts Asimetrice & Analiză Scenarii"]
    ENS --> EVAL["Evaluare Pseudo-Real-Time (DM / CW / MCS) & News Attribution"]
    ENS --> OV["Expert Judgment Overlay (Ajustări documentate: Fiscal, PNRR, Secetă)"]
    OV --> OUT["Raportare Executivă & Dashboard (Nowcast, Prognoză Anuală, Waterfall News)"]
    FC --> OUT
```

### 4.2. Analiza Stack-ului Tehnologic: Python vs. R vs. Arhitectură Hibridă

| Componentă | Ecosistem Python | Ecosistem R | Evaluare și Recomandare |
| :--- | :--- | :--- | :--- |
| **Ingestie API** | `eurostat`, `requests`, `sdmx1`, `tempo.py` | `eurostat`, `TEMPO` (matur pentru INS), `rsdmx` | Python excela la orchestrare generală; `TEMPO` în R este foarte stabil pentru INS |
| **Stocare & ETL** | `polars` / `pandas`, `duckdb` / `sqlalchemy` | `data.table`, `duckdb`, `arrow` | **Python + DuckDB/PostgreSQL** este standardul industrial modern |
| **Ajustare Sezonieră** | `statsmodels` X-13 (necesită binar extern) | **`RJDemetra`** (interfață directă la standardul UE/INS **JDemetra+**) | **R (`RJDemetra`)** este superior pentru replicarea exactă a procedurii INS |
| **Nowcasting (DFM / MIDAS)** | `statsmodels.tsa.statespace.DynamicFactorMQ`, `midaspy` (limitat) | **`dfms`**, **`nowcasting`**, **`midasr`**, **`tempdisagg`** | R are pachete econometrice specializate mai mature (`midasr`, `dfms`) |
| **BVAR & Scenarii** | `pymc`, `bambi`, implementări proprii NumPy/JAX | **`BVAR`** (GLP 2015 nativ), **`bvartools`**, **`vars`** | **`BVAR` în R** implementează direct GLP (2015) și Conditional Forecasting |
| **ML & Regularizare** | **`scikit-learn`**, **`lightgbm`**, **`xgboost`**, `statsmodels` QuantReg | `glmnet`, `midasml` (`sg-LASSO-MIDAS`), `quantreg` | Python (`scikit-learn`, `lightgbm`) este superior pentru MLOps și ML |
| **Orchestrare & Tracking** | **Prefect / Dagster**, **MLflow**, **Streamlit / FastAPI** | `targets`, `plumber`, `shiny` | **Python** domină net producția, API-urile și monitorizarea |

**Recomandare practică de arhitectură:**
- **Opțiunea A (Recomandată — Hibrid Orchestrat în Python):** Pipeline-ul principal (ingestie, Vintage DB în DuckDB/PostgreSQL, preprocesare, `DynamicFactorMQ`, ML `scikit-learn`/`lightgbm`, ensemble, MLflow, orchestrare Prefect și dashboard Streamlit) rulează în **Python**, apelând prin `rpy2` sau un micro-serviciu R containerizat pachetele de nișă fără echivalent perfect în Python: **`RJDemetra`** (pentru ajustare sezonieră identică cu INS), **`BVAR`** (GLP + scenarii condiționate) și **`midasml` / `midasr`**.
- **Opțiunea B (Pure Python):** Fezabilă integral dacă se utilizează `DynamicFactorMQ` din `statsmodels`, implementare custom U-MIDAS cu `scikit-learn` (ElasticNet/Ridge), BVAR în `PyMC`/NumPy cu prior Minnesota/GLP și X-13ARIMA-SEATS prin `statsmodels.tsa.x13`. Elimină dependența de R, cu un mic efort suplimentar la codarea BVAR și a ajustării sezoniere.

---

## 5. Pașii de Realizare — Roadmap Operațional (6 Faze, 12–14 Săptămâni)

Implementarea trebuie să urmeze o abordare incrementală, livrând un produs funcțional (*MVP*) încă de la jumătatea proiectului și rafinându-l prin testare riguroasă *pseudo-real-time*.

```mermaid
flowchart LR
    F1["Faza 1: Scop & Target (S1-S2)"] --> F2["Faza 2: Inginerie & Vintage DB (S2-S4)"]
    F2 --> F3["Faza 3: Preprocesare & EDA (S4-S5)"]
    F3 --> F4["Faza 4: Modelare MVP -> Ensemble (S6-S10)"]
    F4 --> F5["Faza 5: Backtesting & Teste DM/CW (S10-S12)"]
    F5 --> F6["Faza 6: MLOps & Expert Overlay (S12-S14)"]
```

### Faza 1 (Săptămânile 1–2): Definirea Scopului, a Țintei și a Guvernanței
- **Decizii de design:**
  - Stabilirea variabilei țintă primare: **creșterea trimestrială a PIB real ajustat sezonier și calendaristic (QoQ, `SCA`)**, din care se derivă automat rata anuală (**YoY**) și **prognoza de creștere anuală a PIB** (incluzând efectul statistic de *carry-over*).
  - Stabilirea țintei secundare: **PIB non-agricol** + componentele VAB și Utilizări.
  - Definirea exactă a momentelor de rulare în sincronizare cu calendarul INS/Eurostat (ex. ziua 10 a lunii după PMI/ESI, ziua 42 după datele industriale/comerț, și imediat după *Semnal* $T+45$ și *Provizoriu 1* $T+65$).
- **Criteriu de acceptare (*Definition of Done*):** Document de specificații aprobat + calendar anual automatizat al comunicatelor INS, BNR, MF și Eurostat.

### Faza 2 (Săptămânile 2–4): Ingineria Datelor și Construcția Vintage DB
- **Activități:**
  - Dezvoltarea conectorilor API (`namq_10_gdp`, `namq_10_a10`, `sts_*`, `ei_bssi_m_r2`, `une_rt_m`, `prc_hicp_*` din Eurostat; `CON106P` și seriile lunare din INS TEMPO; ECB SDMX; parsere BNR/MF/Transelectrica).
  - Construirea schemei bitemporale (`Vintage DB`) și popularea istoricului (2000T1–prezent). Acolo unde nu există arhive vintage vechi gratuite pentru toate seriile lunare, se folosesc arhivele de *revisions* din Eurostat/ALFRED/BNR unde sunt disponibile și se începe captarea zilnică a snapshot-urilor reale din ziua 1 a proiectului.
  - Implementarea regulilor automate de **Data QA**: detectare valori lipsă, verificarea schimbării anului de bază (ex. tranziția `2015=100` → `2021=100`), alerte automate când o revizuire depășește $\pm 0,3$ pp pe PIB sau $\pm 2\sigma$ pe seriile lunare.
- **Criteriu de acceptare:** Pipeline automatizat care actualizează toate cele ~50–80 de serii în sub 5 minute, cu log complet de audit.

### Faza 3 (Săptămânile 4–5): Preprocesare Econometrică și Analiză Exploratorie (EDA)
- **Activități:**
  - **Ajustarea sezonieră unitară:** Seriile descărcate ca `NSA` (ex. execuția bugetară MF, Transelectrica, unele serii TEMPO, încasări TVA) trec prin **JDemetra+ / TRAMO-SEATS** (cu ajustare de zile lucrătoare pentru România și corecție de Paște ortodox, esențială pentru comerțul cu amănuntul din aprilie/mai!). Pentru consumul electric Transelectrica, se aplică anterior o regresie de **corecție climatică** pe grade-zile de încălzire/răcire (HDD/CDD).
  - **Deflatare:** Toate seriile nominale (vânzări nominale, salarii, credit, venituri TVA, exporturi/importuri valorice) sunt aduse în termeni reali folosind IPC, HICP sau IPPI corespunzător.
  - **Testarea staționarității și transformări:** Aplicarea testelor **ADF (Augmented Dickey-Fuller)** și **KPSS** pe fiecare serie; transformare în diferențe logaritmice ($\Delta \ln$), diferențe simple ($\Delta_1$) pentru rate/sentiment sau niveluri standardizate ($z$-scores).
  - **Tratarea outlierilor:** Identificarea formală a șocurilor 2020T2–2020T3 (și a punctelor extreme din criza energetică) și pregătirea măștilor de *dummy* / scalare Lenza–Primiceri.
  - **Analiza *Lead-Lag*:** Calculul corelațiilor încrucișate (*cross-correlations*) la decalaje $k \in [-3, +3]$ luni față de PIB pentru a valida puterea predictivă a fiecărui indicator.
- **Criteriu de acceptare:** Catalog de transformări înghețat (*feature config YAML*) și raport EDA cu top 30 indicatori după corelația dinamică cu PIB și PIB non-agricol.

### Faza 4 (Săptămânile 6–10): Dezvoltare Iterativă a Modelelor (MVP → Producție)
- **Iterația 1 — MVP Funcțional (S6):**
  - Benchmark `AR(1)` + `SARIMA`;
  - `Bridge Equations` Bottom-Up (pe 4 sectoare VAB și 4 componente de Utilizări);
  - `U-MIDAS` pe top 5 indicatori lunari (producție industrială, retail, construcții, ESI, exporturi).
- **Iterația 2 — Motorul Core de Nowcasting (S7–S8):**
  - `Block-DFM` (estimare EM + Kalman) cu cele 5 blocuri descrise în Secțiunea 2.4;
  - Implementarea modulului de **News Decomposition** (atribuirea modificării prognozei pe fiecare comunicat).
- **Iterația 3 — Termen Scurt-Mediu & Machine Learning (S8–S9):**
  - `BVAR` cu priors GLP (2015) și scalare Lenza–Primiceri (2022) (variabile: PIB RO, HICP/Core, ROBOR 3M/Dobândă BNR, REER, Credit real, PIB EA20, Petrol/Gaze, Impuls fiscal);
  - `Elastic Net` și `sg-LASSO-MIDAS` cu validare încrucișată temporală (*expanding time-series CV*);
  - Opțional: `LightGBM` antrenat în panel CEE (RO, PL, CZ, HU, BG, EA20).
- **Iterația 4 — Ensemble, Riscuri și RA-DFM (S10):**
  - Strat de combinare (`Trimmed Mean`, `Invers-MSE`, `Stacking Ridge`) + reconciliere contabilă **MinT**;
  - `Growth-at-Risk` (regresie cuantilică la $\tau \in \{0.05, 0.10, 0.25, 0.50, 0.75, 0.90\}$) pentru *fan charts* asimetrice;
  - Prototip **RA-DFM** dacă istoricul vintage colectat/reconstruit acoperă suficient de multe cicluri de revizuire.

### Faza 5 (Săptămânile 10–12): Validare, Backtesting Pseudo-Real-Time și Teste Statistice
Aceasta este faza care separă un model academic de unul instituțional de încredere:
- **Simularea *Ragged-Edge*:** Backtesting-ul se rulează pe minimum **40–60 de trimestre istorice** (ex. 2011T1–2026T2, evaluând separat sub-perioadele pre-COVID 2011–2019 și post-COVID 2021–2026), simulând fluxul calendaristic exact în 4 momente cheie pentru fiecare trimestru $T$:
  1. **M1 (Luna 1, ziua 15):** Doar indicatorii `soft` din luna 1 + date `hard` din trimestrul anterior;
  2. **M2 (Luna 2, ziua 15):** `Hard` luna 1 (parțial) + `Soft` luna 2;
  3. **M3 (Luna 3, ziua 15):** `Hard` lunile 1–2 + `Soft` luna 3;
  4. **Pre-Semnal ($T+35$ zile):** `Hard` complet pe toate cele 3 luni (exact înaintea publicării Semnalului INS la $T+45$).
- **Metrici de evaluare:**
  - *Punctuale:* **RMSE**, **MAE**, **RMSFE relativ** față de `AR(1)` ($< 1,0$ indică valoare adăugată), și **Directional Accuracy** (procentul trimestrelor în care modelul anticipează corect accelerarea vs. încetinirea creșterii).
  - *Probabilistice (pentru BVAR și GaR):* **CRPS** (*Continuous Ranked Probability Score*), **Log Predictive Score** și testul de uniformitate **PIT** (*Probability Integral Transform*).
- **Teste statistice formale de acuratețe comparativă:**
  - **Testul Diebold–Mariano (DM):** pentru modele neîmbricate (*non-nested*);
  - **Testul Clark–West (CW):** obligatoriu când comparăm modele mari față de un `AR(1)` imbricat (*nested*), ajustând pentru varianța estimării parametrilor adiționali;
  - **Model Confidence Set (MCS, Hansen et al. 2011):** identifică statistic subsetul de modele superioare care intră în ensemble.
- **Evaluare duală a țintei:** Fiecare model este evaluat atât împotriva **estimării Semnal INS** (relevant pentru reacția piețelor financiare la $T+45$), cât și împotriva **variantei Provizoriu 2 / Definitive** (relevant pentru fundamentarea deciziilor economice reale).

### Faza 6 (Săptămânile 12–14): Operaționalizare (MLOps Macro), Monitorizare și Expert Overlay
- **Automatizare & Raportare:**
  - Orchestrare declanșată de cron/event la comunicatele INS/Eurostat/BNR;
  - Generare automată a raportului executiv: *Nowcast $T_0$*, *Prognoza anuală cu efect carry-over*, *Grafic Waterfall News Attribution* (ce indicator a mișcat prognoza), *Fan Chart* din GaR/BVAR și *Descompunerea VAB vs. Utilizări*.
- **Monitorizare Drift:** Urmărirea continuă a erorilor cumulative (CUSUM pe reziduuri), verificarea stabilității factorilor DFM și recalibrarea trimestrială a hiperparametrilor BVAR/LASSO.
- **Protocolul de *Expert Judgment Overlay*:**
  - Prognoza econometrică brută (*model-pure forecast*) **nu se modifică ad-hoc** în cod. Orice intervenție a economiștilor (ex. pachet fiscal nou anunțat cu dată certă, secetă severă confirmată în iulie, blocare/deblocare a unei tranșe PNRR) se înregistrează ca un **overlay separat și auditabil** ($\hat{y}^{\text{final}} = \hat{y}^{\text{model}} + \Delta_{\text{expert}}$), cu justificare scrisă și evaluare ex-post pentru a verifica dacă intervențiile umane au îmbunătățit sau degradat acuratețea modelului.

---

## 6. Riscuri Critice, Capcane Metodologice (*Pitfalls*) și Mitigare

| Capcană / Risc | Descriere Tehnică în Contextul României | Strategie de Mitigare |
| :--- | :--- | :--- |
| **1. Look-Ahead Bias prin ajustare sezonieră** | Utilizarea seriei `SCA` descărcate azi pentru a simula un backtest din 2018 introduce informație viitoare prin filtrele bilaterale TRAMO/SEATS ale INS. | Stocare în `Vintage DB` a seriilor brute (`NSA`) și re-estimarea ajustării sezoniere în fiecare pas al backtest-ului *expanding window* exclusiv până la data $v^*$. |
| **2. Overfitting ML pe eșantion mic** | Antrenarea XGBoost/Random Forest/Neural Nets pe $T \approx 100$ trimestre cu 50+ variabile produce $R^2 \approx 0,99$ *in-sample* și erori catastrofale *out-of-sample*. | Utilizarea prioritară a modelelor liniare cu regularizare (`Elastic Net`, `sg-LASSO`, `BVAR`) și aplicarea *panel pooling* (UE/CEE) pentru orice model bazat pe arbori. |
| **3. Contaminarea cu șocul COVID-19** | Contracția istorică din 2020T2 și revenirea din 2020T3 distorsionează varianțele, covarianțele și parametrii AR/VAR pentru toată decada următoare. | Implementarea explicită a scalării volatilității **Lenza & Primiceri (2022)** în BVAR și a variabilelor *dummy* / ponderării robuste pentru 2020T2–2020T4 în DFM și MIDAS. |
| **4. Decuplarea Industrie vs. PIB** | În 2022–2025, industria României a traversat perioade de stagnare/contracție în timp ce PIB-ul a continuat să crească prin servicii (IT&C, comerț, construcții). Un model ancorat excesiv în `sts_inpr_m` va subestima sistematic PIB-ul. | Construirea unui **Block-DFM** echilibrat unde blocul de *Servicii, Construcții și Consum* are greutate structurală separată de blocul *Industrie*, plus monitorizarea execuției bugetare (TVA, CapEx). |
| **5. Serii noi cu istoric scurt (ex. BCR PMI)** | BCR Romania Manufacturing PMI are un istoric foarte scurt comparativ cu seriile INS/Eurostat din 2000; o regresie OLS clasică ar pierde 20+ ani de date dacă l-ar include direct. | DFM estimat prin **EM + Kalman Filter** gestionează nativ seriile care încep târziu (tratează perioada anterioară ca `NaN`), permițând integrarea imediată a PMI fără a trunchia eșantionul. |
| **6. Confuzia QoQ vs. YoY și *Carry-Over Effect*** | Compararea eronată a prognozelor QoQ (`SCA`) cu comunicatele YoY (`NSA` sau `SCA`), sau ignorarea efectului statistic de bază (*carry-over*) la calculul creșterii anuale. | Standardizarea internă a tuturor modelelor pe dinamica **QoQ (`SCA`)**, derivând creșterea **anuală** exclusiv prin reconstituirea indicelui de nivel trimestrial $I_t = I_{t-1}(1 + g_t^{\text{QoQ}})$ și calcularea mediei anuale $\frac{\sum_{q=1}^4 I_{y,q}}{\sum_{q=1}^4 I_{y-1,q}} - 1$. |

---

## 7. Referințe Bibliografice și Surse Oficiale

### Literatură Aplicată pe Economia României
1. **Pleșa, G., Sîrbu, D., & Tănase, A. (2025).** *Taking into account data revisions when nowcasting Romanian GDP*. National Bank of Romania, Occasional Papers No. 39 (June 2025).
2. **Copaciu, M., Nalban, V., & Bulete, C. (2015/2016).** *R.E.M. 2.0: An estimated DSGE model for Romania*. National Bank of Romania / Economic Modelling.
3. **Caraiani, P.** Lucrări privind modelarea DSGE Bayesiană, ciclurile economice și prognoza PIB-ului României publicate în *Romanian Journal of Economic Forecasting (RJEF)*.
4. **Banca Națională a României (BNR).** *Raport asupra inflației* — Casete metodologice privind sistemul de prognoză (MAMTF, modele pe termen scurt, modele satelitare și modelul DSGE ca *shadow forecast*).
5. **Comisia Națională de Strategie și Prognoză (CNSP).** Metodologia prognozelor macroeconomice de primăvară și toamnă (abordarea pe resurse și utilizări, corelare cu ESA 2010 și fondurile europene).

### Literatură Econometrică Fundamentală
6. **Giannone, D., Reichlin, L., & Small, D. (2008).** *Nowcasting: The real-time informational content of macroeconomic data*. Journal of Monetary Economics, 55(4), 665–676.
7. **Bańbura, M., & Modigliani, M. (2014).** *Maximum likelihood estimation of factor models on datasets with arbitrary pattern of missing data*. Journal of Applied Econometrics, 29(1), 133–160.
8. **Mariano, R. S., & Murasawa, Y. (2003).** *A new coincident index of business cycles based on monthly and quarterly series*. Journal of Applied Econometrics, 18(4), 427–443.
9. **Ghysels, E., Santa-Clara, P., & Valkanov, R. (2004).** *The MIDAS touch: Mixed data sampling regression models*.
10. **Foroni, C., Marcellino, M., & Schumacher, C. (2015).** *Unrestricted mixed data sampling (MIDAS): MIDAS regressions with unrestricted lag polynomials*. Journal of the Royal Statistical Society: Series A, 178(1), 57–82.
11. **Giannone, D., Lenza, M., & Primiceri, G. E. (2015).** *Prior selection for vector autoregressions*. Review of Economics and Statistics, 97(2), 436–451.
12. **Lenza, M., & Primiceri, G. E. (2022).** *How to estimate a vector autoregression after March 2020*. Journal of Applied Econometrics, 37(4), 688–699.
13. **Babii, A., Ghysels, E., & Striaukas, J. (2022).** *Machine learning time series regressions with an application to nowcasting*. Journal of Business & Economic Statistics, 40(3), 1094–1106.
14. **Adrian, T., Boyarchenko, N., & Giannone, D. (2019).** *Vulnerable growth*. American Economic Review, 109(4), 1263–1289.
15. **Waggoner, D. F., & Zha, T. (1999).** *Conditional forecasts in dynamic multivariate models*. Review of Economics and Statistics, 81(4), 639–651.
16. **Wickramasuriya, S. L., Athanasopoulos, G., & Hyndman, R. J. (2019).** *Optimal forecast reconciliation for hierarchical and grouped time series through trace minimization*. JASA, 114(526), 804–819.

### Portaluri de Date și Documentație Tehnică Oficială
- **Eurostat Dissemination API & Data Browser:** `https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data/` (`namq_10_gdp`, `namq_10_a10`, `sts_inpr_m`, `sts_trtu_m`, `sts_copr_m`, `sts_sepr_m`, `sts_inpp_m`, `ei_bssi_m_r2`, `ei_eteu27_2020_m`, `prc_hicp_midx`, `une_rt_m`, `gov_10q_ggnfa`, `lc_lci_r2_q`).
- **Institutul Național de Statistică (INS) — TEMPO-Online & JSON API:** `http://statistici.insse.ro:8077/tempo-ins/` (`CON106A`, `CON106P`, `CON106I`, `CON103I`), calendar comunicate de presă și metodologie ajustare sezonieră **JDemetra+**.
- **Banca Națională a României (BNR):** Baza de date interactivă (`bnr.ro`), feed XML curs valutar (`curs.bnr.ro`), Occasional Papers.
- **Banca Centrală Europeană (ECB Data Portal SDMX API):** `https://data-api.ecb.europa.eu/service/data/`.
- **Ministerul Finanțelor (Execuție bugetară lunară), MIPE (PNRR), CNTEE Transelectrica (date SEN).**
