# Buletin Lunar de Prognoză a PIB-ului României — 2026-Q4

**Run ID:** `2` | **Vintage DB:** `2026-12-13` | **Etapă calendaristică:** `M2`  
**Ultimul PIB realizat (INS):** `2026-Q3` = `2.00%` QoQ SCA

---

## 1. Semnal Sintetic și Prognoză Anuală

- **Nowcast `2026-Q4` (`Ensemble_Pure`):** **`0.49%`** QoQ
- **Nowcast `2026-Q4` (`Ensemble_Final`):** **`0.49%`** QoQ (Overlay activ: `+0.00 pp`; `0` intervenții active)
- **Prognoză creștere anuală PIB (Ensemble Final):**
  - **2026:** **`-0.07%`**
  - **2027:** **`3.08%`** *(Carry-Over statistic din 2026: `1.41 pp`)*
  - **2028:** **`2.61%`**
- **Risc de contracție (`Growth-at-Risk`, `2026-Q4`):** **`35.7%`** (`P05 = -3.40%`, `P50 = 0.66%`, `P90 = 3.07%`)

---

## 2. Traiectoria Trimestrială Completă

| Trimestru | `Ensemble_Pure` | `Ensemble_Final` | `Overlay_Delta_pp` | `BVAR_GLP` | `BVAR_P10..P90` | `AR1_Benchmark` |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `2026-Q4` | `0.4896%` | `0.4896%` | `+0.0000` | `0.5776%` | `-2.20..3.31%` | `0.8180%` |
| `2027-Q1` | `0.8543%` | `0.8543%` | `+0.0000` | `0.3605%` | `-2.27..3.16%` | `0.9114%` |
| `2027-Q2` | `0.5083%` | `0.5083%` | `+0.0000` | `0.4385%` | `-2.28..3.08%` | `0.9040%` |
| `2027-Q3` | `0.5031%` | `0.5031%` | `+0.0000` | `0.4322%` | `-2.55..3.24%` | `0.9046%` |
| `2027-Q4` | `0.6221%` | `0.6221%` | `+0.0000` | `0.5722%` | `-2.18..3.46%` | `0.9046%` |
| `2028-Q1` | `0.5926%` | `0.5926%` | `+0.0000` | `0.5375%` | `-2.16..3.32%` | `0.9046%` |
| `2028-Q2` | `0.6927%` | `0.6927%` | `+0.0000` | `0.6553%` | `-2.06..3.17%` | `0.9046%` |
| `2028-Q3` | `0.8410%` | `0.8410%` | `+0.0000` | `0.8298%` | `-1.98..3.55%` | `0.9046%` |
| `2028-Q4` | `0.8155%` | `0.8155%` | `+0.0000` | `0.7998%` | `-2.08..3.71%` | `0.9046%` |

---

## 3. Stare Monitorizare, Drift și Guvernanță

- **Status global drift (`PRE_FLASH` / `M3`, ultimii 8Q vs Faza 5 Ex-COVID):** **`HEALTHY`**
- **Alerte revizii istorice în `macro_vintage.sqlite`:** `0` alerte detectate (`517164` observații, `411` serii).
- **Dashboard vizual complet:** [dashboard_pib_romania.html](file:///Users/adicodirlasu/Library/CloudStorage/OneDrive-Personal/My%20Work/Professional/AI/GDP%20Model/Gemini/outputs/production/dashboard_pib_romania.html)
