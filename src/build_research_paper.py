"""Build full Romanian academic Research Paper (HTML + native MathML + embedded vector SVG)
ready for PDF compilation via headless Google Chrome.
"""

from __future__ import annotations

import html
import sys
from pathlib import Path
from typing import Any

import pandas as pd

SRC_DIR = Path(__file__).resolve().parent
ROOT_DIR = SRC_DIR.parent
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from paper_charts import (  # noqa: E402
    load_all_project_outputs,
    svg_architecture_diagram,
    svg_gar_and_mint,
    svg_phase5_rmse_convergence,
    svg_t0_model_comparison,
    svg_trajectory_and_scenarios,
)

PAPER_HTML = ROOT_DIR / "outputs" / "paper" / "research_paper_pib_romania.html"


def _eq_row(num: int, mathml: str) -> str:
    return (
        '<div class="eq-row">'
        f'<div class="eq-body">{mathml}</div>'
        f'<div class="eq-num">({num})</div>'
        "</div>"
    )


def _fmt_ro(val: Any, digits: int = 4, sign: bool = False) -> str:
    if val is None or pd.isna(val):
        return "—"
    v = float(val)
    fmt = f"{v:+.{digits}f}" if sign else f"{v:.{digits}f}"
    return fmt.replace(".", ",")


def build_paper_html(out_html: Path = PAPER_HTML) -> Path:
    data = load_all_project_outputs()
    prod = data["prod"]
    p5_sum = data["p5_sum"]
    p5_met: pd.DataFrame = data["p5_met"]
    p3_eda = data["p3_eda"]

    svg_fig1 = svg_architecture_diagram()
    svg_fig2 = svg_phase5_rmse_convergence(p5_sum)
    svg_fig3 = svg_t0_model_comparison(prod)
    svg_fig4 = svg_trajectory_and_scenarios(prod)
    svg_fig5 = svg_gar_and_mint(prod)

    # Extract exact Phase 3 SA summary for Table 1
    sa_rows_cfg = [
        ("RO_REAL_WAGE_BILL", "Fond de salarii real", "Multiplicativ + Paște"),
        ("RO_TOURISM_NIGHTS", "Înnoptări în turism", "Multiplicativ + Paște"),
        ("RO_EXP_GOODS_REAL", "Exporturi de bunuri (real)", "Multiplicativ"),
        ("RO_IMP_GOODS_REAL", "Importuri de bunuri (real)", "Multiplicativ"),
        ("RO_RE_TX_BUC_IF", "Tranzacții imobiliare B–IF", "Multiplicativ + Paște"),
        ("RO_IND_NEW_ORDERS", "Comenzi noi în industrie", "Multiplicativ"),
        ("RO_EMPLOYEES", "Efectiv salariați", "Multiplicativ"),
        ("RO_MF_TVA_REAL", "Încasări TVA reale (MF)", "Multiplicativ + Paște"),
        ("RO_MF_VENITURI_REAL", "Venituri bugetare reale (MF)", "Multiplicativ"),
        ("RO_MF_CAPEX_REAL", "Cheltuieli de capital reale (MF)", "Aditiv (vârf dec.)"),
    ]
    sa_map = p3_eda.get("seasonal_adjustment_summary", {})
    t1_rows = []
    for key, label, mode_lbl in sa_rows_cfg:
        info = sa_map.get(key, {})
        t1_rows.append(
            f"<tr><td><code>{key}</code></td><td>{label}</td><td>{mode_lbl}</td>"
            f"<td class='num'>{info.get('n_obs','—')}</td>"
            f"<td class='num'>{_fmt_ro(info.get('f_pre'), 3)} ({_fmt_ro(info.get('p_pre'), 3)})</td>"
            f"<td class='num'>{_fmt_ro(info.get('f_post'), 3)} ({_fmt_ro(info.get('p_post'), 3)})</td></tr>"
        )

    # Extract Table 3: Phase 5 Ex-COVID across M1, M2, M3, PRE_FLASH
    ex_cov = p5_met[p5_met["subperiod"] == "Ex_COVID"].copy()
    models_order = [
        "Ensemble_Trimmed",
        "Ensemble_Causal_InvMSE",
        "Block_DFM",
        "ElasticNet",
        "AR1_Benchmark",
        "Bridge_Exp",
        "U_MIDAS",
        "BVAR_GLP",
    ]
    t3_rows = []
    for m in models_order:
        sub_m = ex_cov[ex_cov["model"] == m].set_index("stage")
        pf = sub_m.loc["PRE_FLASH"]
        mcs_txt = "Da" if bool(pf["in_mcs_90"]) else "Nu"
        t3_rows.append(
            f"<tr><td><code>{m}</code></td>"
            f"<td class='num'>{_fmt_ro(sub_m.loc['M1','rmse'],4)}</td>"
            f"<td class='num'>{_fmt_ro(sub_m.loc['M2','rmse'],4)}</td>"
            f"<td class='num'>{_fmt_ro(sub_m.loc['M3','rmse'],4)}</td>"
            f"<td class='num'><strong>{_fmt_ro(pf['rmse'],4)}</strong></td>"
            f"<td class='num'>{_fmt_ro(pf['rel_rmse_vs_ar1'],4)}</td>"
            f"<td class='num'>{_fmt_ro(100*pf['dir_sign_acc'],1)}%</td>"
            f"<td class='num'>{_fmt_ro(pf['dm_se_stat'],2,sign=True)} ({_fmt_ro(pf['dm_se_p_one'],3)})</td>"
            f"<td class='num'>{_fmt_ro(pf['cw_stat'],2,sign=True)} ({_fmt_ro(pf['cw_p_one'],3)})</td>"
            f"<td class='num'>{mcs_txt} ({_fmt_ro(pf['mcs_p_value'],3)})</td></tr>"
        )

    # Extract Table 4: Pre-COVID vs Post-COVID vs Full Sample at M2, M3, PRE_FLASH
    t4_specs = [
        ("Pre_COVID", "M1", "Bridge_Exp"),
        ("Pre_COVID", "PRE_FLASH", "Ensemble_Trimmed"),
        ("Post_COVID", "M1", "Ensemble_Causal_InvMSE"),
        ("Post_COVID", "M2", "ElasticNet"),
        ("Post_COVID", "M2", "Ensemble_Trimmed"),
        ("Post_COVID", "M3", "ElasticNet"),
        ("Post_COVID", "M3", "Ensemble_Trimmed"),
        ("Post_COVID", "M3", "AR1_Benchmark"),
        ("Full_Sample", "PRE_FLASH", "Ensemble_Trimmed"),
        ("Full_Sample", "PRE_FLASH", "AR1_Benchmark"),
    ]
    t4_rows = []
    for subp, stg, mod in t4_specs:
        r = p5_met[(p5_met["subperiod"] == subp) & (p5_met["stage"] == stg) & (p5_met["model"] == mod)].iloc[0]
        t4_rows.append(
            f"<tr><td>{subp} (n={int(r['n'])})</td><td>{stg}</td><td><code>{mod}</code></td>"
            f"<td class='num'>{_fmt_ro(r['rmse'],4)}</td>"
            f"<td class='num'>{_fmt_ro(r['mae'],4)}</td>"
            f"<td class='num'>{_fmt_ro(r['rel_rmse_vs_ar1'],4)}</td>"
            f"<td class='num'>{_fmt_ro(r['dm_se_p_one'],4)}</td>"
            f"<td class='num'>{_fmt_ro(r['cw_p_one'],4)}</td>"
            f"<td class='num'>{'Da' if bool(r['in_mcs_90']) else 'Eliminat'} ({_fmt_ro(r['mcs_p_value'],3)})</td></tr>"
        )

    # Table 5: Probabilistic BVAR CRPS/PIT vs AR1 & GaR Kupiec POF
    prob = p5_sum["probabilistic_evaluation"]
    gar_full = p5_sum["gar_oos_evaluation"]["results"]["Full_2015_2026"]
    gar_ex = p5_sum["gar_oos_evaluation"]["results"]["Ex_COVID"]
    t5_rows = []
    for stg in ["M1", "M2", "PRE_FLASH"]:
        d = prob[stg]["Ex_COVID"]
        t5_rows.append(
            f"<tr><td>BVAR_GLP ({stg}, Ex-COVID n={d['n']})</td>"
            f"<td class='num'>{_fmt_ro(d['bvar_crps_mean'],4)}</td>"
            f"<td class='num'>{_fmt_ro(d['ar1_crps_mean'],4)}</td>"
            f"<td class='num'>{_fmt_ro(d['bvar_pit']['mean'],3)} / {_fmt_ro(d['bvar_pit']['std'],3)}</td>"
            f"<td class='num'>{_fmt_ro(100*d['bvar_pit']['cov_80'],1)}%</td>"
            f"<td class='num'>KS p={_fmt_ro(d['bvar_pit']['ks_p_value'],3)}</td></tr>"
        )
    t5_rows.append(
        f"<tr><td>Growth-at-Risk (Full 2015–2026, n={gar_full['n']})</td>"
        f"<td class='num'>{_fmt_ro(gar_full['mean_gar_crps'],4)}</td>"
        f"<td class='num'>—</td>"
        f"<td class='num'>IQR 50%: {_fmt_ro(100*gar_full['cov_50_iqr'],1)}%</td>"
        f"<td class='num'>{_fmt_ro(100*gar_full['cov_80_p10_p90'],1)}%</td>"
        f"<td class='num'>Kupiec VaR5% p={_fmt_ro(gar_full['var_05_kupiec']['p_value'],3)}; VaR10% p={_fmt_ro(gar_full['var_10_kupiec']['p_value'],3)}</td></tr>"
    )
    t5_rows.append(
        f"<tr><td>Growth-at-Risk (Ex-COVID, n={gar_ex['n']})</td>"
        f"<td class='num'><strong>{_fmt_ro(gar_ex['mean_gar_crps'],4)}</strong></td>"
        f"<td class='num'>0,7944 (AR1)</td>"
        f"<td class='num'>IQR 50%: {_fmt_ro(100*gar_ex['cov_50_iqr'],1)}%</td>"
        f"<td class='num'>{_fmt_ro(100*gar_ex['cov_80_p10_p90'],1)}%</td>"
        f"<td class='num'>Kupiec VaR5% p={_fmt_ro(gar_ex['var_05_kupiec']['p_value'],3)}; VaR10% p={_fmt_ro(gar_ex['var_10_kupiec']['p_value'],3)}</td></tr>"
    )

    # Table 6: Live forecast trajectory
    t6_rows = []
    for r in prod["forecast_table"]:
        t6_rows.append(
            f"<tr><td><strong>{r['quarter']}</strong></td>"
            f"<td class='num'><strong>{_fmt_ro(r['Ensemble_Final'],2,sign=True)}%</strong></td>"
            f"<td class='num'>{_fmt_ro(r['BVAR_GLP'],2,sign=True)}%</td>"
            f"<td class='num'>[{_fmt_ro(r['BVAR_P10'],2,sign=True)}%, {_fmt_ro(r['BVAR_P90'],2,sign=True)}%]</td>"
            f"<td class='num'>{_fmt_ro(r['Adverse_EA20'],2,sign=True)}%</td>"
            f"<td class='num'>{_fmt_ro(r['Favorable_EA20'],2,sign=True)}%</td>"
            f"<td class='num'>{_fmt_ro(r['AR1_Benchmark'],2,sign=True)}%</td></tr>"
        )

    ann_ens = prod["annual_gdp"]["ensemble_final"]
    ann_bvar = prod["annual_gdp"]["bvar_glp"]
    ann_adv = prod["annual_gdp"]["adverse_ea20"]
    ann_fav = prod["annual_gdp"]["favorable_ea20"]
    ann_ar1 = prod["annual_gdp"]["ar1_benchmark"]

    # Equations in clean HTML5 MathML
    eq1 = _eq_row(1, '<math xmlns="http://www.w3.org/1998/Math/MathML" display="block"><msubsup><mi>y</mi><mi>t</mi><mtext>QoQ</mtext></msubsup><mo>=</mo><mn>100</mn><mo>&#x22C5;</mo><mi>&#x0394;</mi><mi>ln</mi><mo>(</mo><msubsup><mtext>PIB</mtext><mi>t</mi><mtext>SCA, CLV</mtext></msubsup><mo>)</mo><mo>&#x2248;</mo><mn>100</mn><mo>&#x22C5;</mo><mrow><mo>(</mo><mfrac><msubsup><mtext>PIB</mtext><mi>t</mi><mtext>SCA</mtext></msubsup><msubsup><mtext>PIB</mtext><mrow><mi>t</mi><mo>&#x2212;</mo><mn>1</mn></mrow><mtext>SCA</mtext></msubsup></mfrac><mo>&#x2212;</mo><mn>1</mn><mo>)</mo></mrow></math>')
    eq2 = _eq_row(2, '<math xmlns="http://www.w3.org/1998/Math/MathML" display="block"><msub><mtext>CarryOver</mtext><mi>Y</mi></msub><mo>=</mo><mrow><mo>(</mo><mfrac><mrow><mn>4</mn><mo>&#x22C5;</mo><msub><mi>I</mi><mrow><mi>Y</mi><mo>&#x2212;</mo><mn>1</mn><mo>,</mo><mi>Q</mi><mn>4</mn></mrow></msub></mrow><mrow><munderover><mo>&#x2211;</mo><mrow><mi>q</mi><mo>=</mo><mn>1</mn></mrow><mn>4</mn></munderover><msub><mi>I</mi><mrow><mi>Y</mi><mo>&#x2212;</mo><mn>1</mn><mo>,</mo><mi>q</mi></mrow></msub></mrow></mfrac><mo>&#x2212;</mo><mn>1</mn><mo>)</mo></mrow><mo>&#x00D7;</mo><mn>100</mn></math>')
    eq3 = _eq_row(3, '<math xmlns="http://www.w3.org/1998/Math/MathML" display="block"><mi>ln</mi><msub><mi>E</mi><mi>m</mi></msub><mo>=</mo><msub><mi>&#x03B2;</mi><mn>0</mn></msub><mo>+</mo><msub><mi>&#x03B2;</mi><mn>1</mn></msub><msub><mtext>HDD</mtext><mi>m</mi></msub><mo>+</mo><msub><mi>&#x03B2;</mi><mn>2</mn></msub><msubsup><mtext>HDD</mtext><mi>m</mi><mn>2</mn></msubsup><mo>+</mo><msub><mi>&#x03B2;</mi><mn>3</mn></msub><msub><mtext>CDD</mtext><mi>m</mi></msub><mo>+</mo><msub><mi>&#x03B2;</mi><mn>4</mn></msub><msubsup><mtext>CDD</mtext><mi>m</mi><mn>2</mn></msubsup><mo>+</mo><munderover><mo>&#x2211;</mo><mrow><mi>k</mi><mo>=</mo><mn>1</mn></mrow><mn>11</mn></munderover><msub><mi>&#x03B3;</mi><mi>k</mi></msub><msub><mi>D</mi><mrow><mi>k</mi><mo>,</mo><mi>m</mi></mrow></msub><mo>+</mo><msub><mi>&#x03B4;</mi><mn>1</mn></msub><mi>t</mi><mo>+</mo><msub><mi>&#x03B4;</mi><mn>2</mn></msub><msup><mi>t</mi><mn>2</mn></msup><mo>+</mo><msub><mi>&#x03B5;</mi><mi>m</mi></msub></math>')
    eq4 = _eq_row(4, '<math xmlns="http://www.w3.org/1998/Math/MathML" display="block"><msub><mi>y</mi><mi>t</mi></msub><mo>=</mo><mi>c</mi><mo>+</mo><msub><mi>&#x03D5;</mi><mn>1</mn></msub><msub><mi>y</mi><mrow><mi>t</mi><mo>&#x2212;</mo><mn>1</mn></mrow></msub><mo>+</mo><msub><mi>&#x03D5;</mi><mn>4</mn></msub><msub><mi>y</mi><mrow><mi>t</mi><mo>&#x2212;</mo><mn>4</mn></mrow></msub><mo>+</mo><munderover><mo>&#x2211;</mo><mrow><mi>j</mi><mo>&#x2208;</mo><mo>{</mo><mn>20</mn><mi>Q</mi><mn>2</mn><mo>,</mo><mn>20</mn><mi>Q</mi><mn>3</mn><mo>,</mo><mn>20</mn><mi>Q</mi><mn>4</mn><mo>}</mo></mrow><mrow/></munderover><msub><mi>&#x03B8;</mi><mi>j</mi></msub><msubsup><mi>D</mi><mi>t</mi><mi>j</mi></msubsup><mo>+</mo><msub><mi>u</mi><mi>t</mi></msub></math>')
    eq5 = _eq_row(5, '<math xmlns="http://www.w3.org/1998/Math/MathML" display="block"><msub><mover><mi>y</mi><mo>^</mo></mover><mi>t</mi></msub><mo>=</mo><msub><mi>&#x03B1;</mi><mn>0</mn></msub><mo>+</mo><mi>&#x03C1;</mi><msub><mi>y</mi><mrow><mi>t</mi><mo>&#x2212;</mo><mn>1</mn></mrow></msub><mo>+</mo><munderover><mo>&#x2211;</mo><mrow><mi>i</mi><mo>=</mo><mn>1</mn></mrow><mi>K</mi></munderover><munderover><mo>&#x2211;</mo><mrow><mi>m</mi><mo>=</mo><mn>1</mn></mrow><mn>3</mn></munderover><msub><mi>&#x03B2;</mi><mrow><mi>i</mi><mo>,</mo><mi>m</mi></mrow></msub><msubsup><mi>x</mi><mrow><mi>i</mi><mo>,</mo><mi>t</mi></mrow><mrow><mo>(</mo><mi>m</mi><mo>)</mo></mrow></msubsup><mo>+</mo><munderover><mo>&#x2211;</mo><mrow><mi>i</mi><mo>=</mo><mn>1</mn></mrow><mi>K</mi></munderover><munderover><mo>&#x2211;</mo><mrow><mi>m</mi><mo>=</mo><mn>2</mn></mrow><mn>3</mn></munderover><msub><mi>&#x03B3;</mi><mrow><mi>i</mi><mo>,</mo><mi>m</mi></mrow></msub><msubsup><mi>x</mi><mrow><mi>i</mi><mo>,</mo><mi>t</mi><mo>&#x2212;</mo><mn>1</mn></mrow><mrow><mo>(</mo><mi>m</mi><mo>)</mo></mrow></msubsup><mo>,</mo><mspace width="1em"/><munder><mi>min</mi><mi>&#x03B8;</mi></munder><mrow><mo>{</mo><mo>&#x2016;</mo><mi mathvariant="bold">y</mi><mo>&#x2212;</mo><mi mathvariant="bold">X</mi><mi>&#x03B8;</mi><msubsup><mo>&#x2016;</mo><mn>2</mn><mn>2</mn></msubsup><mo>+</mo><mi>&#x03BB;</mi><mo>&#x2016;</mo><mi>&#x03B8;</mi><msubsup><mo>&#x2016;</mo><mn>2</mn><mn>2</mn></msubsup><mo>}</mo></mrow></math>')
    eq6 = _eq_row(6, '<math xmlns="http://www.w3.org/1998/Math/MathML" display="block"><mover><mi mathvariant="bold">y</mi><mo>~</mo></mover><mo>=</mo><mover><mi mathvariant="bold">y</mi><mo>^</mo></mover><mo>+</mo><mi mathvariant="bold">W</mi><mi mathvariant="bold">w</mi><msup><mrow><mo>(</mo><msup><mi mathvariant="bold">w</mi><mi>&#x2032;</mi></msup><mi mathvariant="bold">W</mi><mi mathvariant="bold">w</mi><mo>)</mo></mrow><mrow><mo>&#x2212;</mo><mn>1</mn></mrow></msup><mrow><mo>(</mo><msubsup><mi>y</mi><mi>t</mi><mtext>Ens</mtext></msubsup><mo>&#x2212;</mo><msup><mi mathvariant="bold">w</mi><mi>&#x2032;</mi></msup><mover><mi mathvariant="bold">y</mi><mo>^</mo></mover><mo>)</mo></mrow><mo>,</mo><mspace width="1em"/><mtext>s.t.</mtext><mspace width="0.4em"/><munderover><mo>&#x2211;</mo><mrow><mi>c</mi><mo>=</mo><mn>1</mn></mrow><mn>5</mn></munderover><msub><mi>w</mi><mi>c</mi></msub><msub><mover><mi>y</mi><mo>~</mo></mover><mrow><mi>c</mi><mo>,</mo><mi>t</mi></mrow></msub><mo>=</mo><msubsup><mi>y</mi><mi>t</mi><mtext>Ens</mtext></msubsup></math>')
    eq7 = _eq_row(7, '<math xmlns="http://www.w3.org/1998/Math/MathML" display="block"><msub><mi mathvariant="bold">z</mi><mi>m</mi></msub><mo>=</mo><mi mathvariant="bold">&#x039B;</mi><msub><mi mathvariant="bold">f</mi><mi>m</mi></msub><mo>+</mo><msub><mi mathvariant="bold">e</mi><mi>m</mi></msub><mo>,</mo><mspace width="0.8em"/><msub><mi mathvariant="bold">e</mi><mi>m</mi></msub><mo>&#x223C;</mo><mi mathvariant="script">N</mi><mo>(</mo><mn mathvariant="bold">0</mn><mo>,</mo><mi mathvariant="bold">R</mi><mo>)</mo><mo>;</mo><mspace width="1.2em"/><msub><mi mathvariant="bold">f</mi><mi>m</mi></msub><mo>=</mo><mi mathvariant="bold">A</mi><msub><mi mathvariant="bold">f</mi><mrow><mi>m</mi><mo>&#x2212;</mo><mn>1</mn></mrow></msub><mo>+</mo><msub><mi mathvariant="bold">&#x03B7;</mi><mi>m</mi></msub><mo>,</mo><mspace width="0.8em"/><msub><mi mathvariant="bold">&#x03B7;</mi><mi>m</mi></msub><mo>&#x223C;</mo><mi mathvariant="script">N</mi><mo>(</mo><mn mathvariant="bold">0</mn><mo>,</mo><mi mathvariant="bold">Q</mi><mo>)</mo></math>')
    eq8 = _eq_row(8, '<math xmlns="http://www.w3.org/1998/Math/MathML" display="block"><msub><mi mathvariant="bold">A</mi><mtext>new</mtext></msub><mo>=</mo><mrow><mo>(</mo><munderover><mo>&#x2211;</mo><mrow><mi>m</mi><mo>=</mo><mn>2</mn></mrow><mi>M</mi></munderover><msub><mi mathvariant="double-struck">E</mi><mi>&#x03B8;</mi></msub><mo>[</mo><msub><mi mathvariant="bold">f</mi><mi>m</mi></msub><msubsup><mi mathvariant="bold">f</mi><mrow><mi>m</mi><mo>&#x2212;</mo><mn>1</mn></mrow><mi>&#x2032;</mi></msubsup><mo>&#x2223;</mo><msub><mi>&#x03A9;</mi><mi>M</mi></msub><mo>]</mo><mo>)</mo></mrow><msup><mrow><mo>(</mo><munderover><mo>&#x2211;</mo><mrow><mi>m</mi><mo>=</mo><mn>2</mn></mrow><mi>M</mi></munderover><msub><mi mathvariant="double-struck">E</mi><mi>&#x03B8;</mi></msub><mo>[</mo><msub><mi mathvariant="bold">f</mi><mrow><mi>m</mi><mo>&#x2212;</mo><mn>1</mn></mrow></msub><msubsup><mi mathvariant="bold">f</mi><mrow><mi>m</mi><mo>&#x2212;</mo><mn>1</mn></mrow><mi>&#x2032;</mi></msubsup><mo>&#x2223;</mo><msub><mi>&#x03A9;</mi><mi>M</mi></msub><mo>]</mo><mo>)</mo></mrow><mrow><mo>&#x2212;</mo><mn>1</mn></mrow></msup></math>')
    eq9 = _eq_row(9, '<math xmlns="http://www.w3.org/1998/Math/MathML" display="block"><msubsup><mover><mi>y</mi><mo>^</mo></mover><mi>t</mi><mtext>DFM</mtext></msubsup><mo>(</mo><msub><mi>&#x03A9;</mi><mrow><mi>v</mi><mo>+</mo><mn>1</mn></mrow></msub><mo>)</mo><mo>&#x2212;</mo><msubsup><mover><mi>y</mi><mo>^</mo></mover><mi>t</mi><mtext>DFM</mtext></msubsup><mo>(</mo><msub><mi>&#x03A9;</mi><mi>v</mi></msub><mo>)</mo><mo>=</mo><munderover><mo>&#x2211;</mo><mrow><mi>g</mi><mo>=</mo><mn>1</mn></mrow><mi>G</mi></munderover><msub><mtext>News</mtext><mrow><mi>g</mi><mo>,</mo><mi>v</mi><mo>&#x2192;</mo><mi>v</mi><mo>+</mo><mn>1</mn></mrow></msub><mo>=</mo><munder><mo>&#x2211;</mo><mrow><mi>g</mi></mrow></munder><munder><mo>&#x2211;</mo><mrow><mi>i</mi><mo>&#x2208;</mo><msub><mi mathvariant="script">B</mi><mi>g</mi></msub></mrow></munder><msub><mi>&#x03BA;</mi><mrow><mi>i</mi><mo>,</mo><mi>g</mi></mrow></msub><mo>(</mo><msub><mi>z</mi><mrow><mi>i</mi><mo>,</mo><mi>m</mi></mrow></msub><mo>&#x2212;</mo><mi mathvariant="double-struck">E</mi><mo>[</mo><msub><mi>z</mi><mrow><mi>i</mi><mo>,</mo><mi>m</mi></mrow></msub><mo>&#x2223;</mo><msub><mi>&#x03A9;</mi><mi>v</mi></msub><mo>]</mo><mo>)</mo></math>')
    eq10 = _eq_row(10, '<math xmlns="http://www.w3.org/1998/Math/MathML" display="block"><msub><mi mathvariant="bold">Y</mi><mi>t</mi></msub><mo>=</mo><msub><mi mathvariant="bold">c</mi><mn>0</mn></msub><mo>+</mo><munderover><mo>&#x2211;</mo><mrow><mi>&#x2113;</mi><mo>=</mo><mn>1</mn></mrow><mn>2</mn></munderover><msub><mi mathvariant="bold">B</mi><mi>&#x2113;</mi></msub><msub><mi mathvariant="bold">Y</mi><mrow><mi>t</mi><mo>&#x2212;</mo><mi>&#x2113;</mi></mrow></msub><mo>+</mo><msub><mi>s</mi><mi>t</mi></msub><msub><mi mathvariant="bold">&#x03B5;</mi><mi>t</mi></msub><mo>,</mo><mspace width="0.8em"/><msub><mi mathvariant="bold">&#x03B5;</mi><mi>t</mi></msub><mo>&#x223C;</mo><mi mathvariant="script">N</mi><mo>(</mo><mn mathvariant="bold">0</mn><mo>,</mo><mi mathvariant="bold">&#x03A3;</mi><mo>)</mo><mo>,</mo><mspace width="0.8em"/><msub><mi>s</mi><mi>t</mi></msub><mo>&#x2208;</mo><mo>{</mo><mn>8.0</mn><mo>,</mo><mn>6.0</mn><mo>,</mo><mn>2.5</mn><mo>,</mo><mn>1.5</mn><mo>,</mo><mn>1.0</mn><mo>}</mo></math>')
    eq11 = _eq_row(11, '<math xmlns="http://www.w3.org/1998/Math/MathML" display="block"><mtext>Var</mtext><mo>(</mo><mo>(</mo><msub><mi mathvariant="bold">B</mi><mi>&#x2113;</mi></msub><msub><mo>)</mo><mrow><mi>i</mi><mi>j</mi></mrow></msub><mo>&#x2223;</mo><mi mathvariant="bold">&#x03A3;</mi><mo>)</mo><mo>=</mo><mfrac><msup><mi>&#x03BB;</mi><mn>2</mn></msup><msup><mi>&#x2113;</mi><mn>2</mn></msup></mfrac><mfrac><msub><mi>&#x03A3;</mi><mrow><mi>i</mi><mi>i</mi></mrow></msub><msubsup><mi>s</mi><mi>j</mi><mn>2</mn></msubsup></mfrac><mo>,</mo><mspace width="1.2em"/><msup><mi>&#x03BB;</mi><mo>*</mo></msup><mo>=</mo><mi>arg</mi><munder><mi>max</mi><mrow><mi>&#x03BB;</mi><mo>&#x2208;</mo><mi>&#x039B;</mi></mrow></munder><mi>ln</mi><mi>p</mi><mo>(</mo><mover><mi mathvariant="bold">Y</mi><mo>~</mo></mover><mo>&#x2223;</mo><mi>&#x03BB;</mi><mo>)</mo></math>')
    eq12 = _eq_row(12, '<math xmlns="http://www.w3.org/1998/Math/MathML" display="block"><munder><mi>min</mi><mrow><msub><mi>&#x03B2;</mi><mn>0</mn></msub><mo>,</mo><mi mathvariant="bold">&#x03B2;</mi></mrow></munder><mrow><mo>{</mo><mfrac><mn>1</mn><mrow><mn>2</mn><mi>T</mi></mrow></mfrac><munderover><mo>&#x2211;</mo><mrow><mi>t</mi><mo>=</mo><mn>1</mn></mrow><mi>T</mi></munderover><msup><mrow><mo>(</mo><msub><mi>y</mi><mi>t</mi></msub><mo>&#x2212;</mo><msub><mi>&#x03B2;</mi><mn>0</mn></msub><mo>&#x2212;</mo><msubsup><mi mathvariant="bold">x</mi><mi>t</mi><mi>&#x2032;</mi></msubsup><mi mathvariant="bold">&#x03B2;</mi><mo>)</mo></mrow><mn>2</mn></msup><mo>+</mo><mi>&#x03B1;</mi><mrow><mo>(</mo><msub><mi>&#x03C1;</mi><mrow><mi>L</mi><mn>1</mn></mrow></msub><mo>&#x2016;</mo><mi mathvariant="bold">&#x03B2;</mi><msub><mo>&#x2016;</mo><mn>1</mn></msub><mo>+</mo><mfrac><mrow><mn>1</mn><mo>&#x2212;</mo><msub><mi>&#x03C1;</mi><mrow><mi>L</mi><mn>1</mn></mrow></msub></mrow><mn>2</mn></mfrac><mo>&#x2016;</mo><mi mathvariant="bold">&#x03B2;</mi><msubsup><mo>&#x2016;</mo><mn>2</mn><mn>2</mn></msubsup><mo>)</mo></mrow><mo>}</mo></mrow></math>')
    eq13 = _eq_row(13, '<math xmlns="http://www.w3.org/1998/Math/MathML" display="block"><msubsup><mover><mi>y</mi><mo>^</mo></mover><mi>t</mi><mtext>InvMSE</mtext></msubsup><mo>=</mo><munderover><mo>&#x2211;</mo><mrow><mi>m</mi><mo>=</mo><mn>1</mn></mrow><mn>5</mn></munderover><msub><mi>w</mi><mrow><mi>m</mi><mo>,</mo><mi>t</mi></mrow></msub><msubsup><mover><mi>y</mi><mo>^</mo></mover><mi>t</mi><mrow><mo>(</mo><mi>m</mi><mo>)</mo></mrow></msubsup><mo>,</mo><mspace width="0.8em"/><msub><mi>w</mi><mrow><mi>m</mi><mo>,</mo><mi>t</mi></mrow></msub><mo>&#x221D;</mo><mfrac><mn>1</mn><mrow><mi>max</mi><mo>(</mo><msubsup><mtext>MSE</mtext><mrow><mi>m</mi><mo>,</mo><mi>t</mi><mo>&#x2212;</mo><mn>16</mn><mo>:</mo><mi>t</mi><mo>&#x2212;</mo><mn>1</mn></mrow><mtext>ex-COVID</mtext></msubsup><mo>,</mo><msup><mn>10</mn><mrow><mo>&#x2212;</mo><mn>4</mn></mrow></msup><mo>)</mo></mrow></mfrac><mo>&#x2208;</mo><mo>[</mo><mn>0.05</mn><mo>,</mo><mn>0.50</mn><mo>]</mo></math>')
    eq14 = _eq_row(14, '<math xmlns="http://www.w3.org/1998/Math/MathML" display="block"><msub><mover><mi>Q</mi><mo>^</mo></mover><mi>&#x03C4;</mi></msub><mo>(</mo><msub><mi>y</mi><mi>t</mi></msub><mo>&#x2223;</mo><msub><mi mathvariant="bold">z</mi><mi>t</mi></msub><mo>)</mo><mo>=</mo><mi>arg</mi><munder><mi>min</mi><mi>&#x03B8;</mi></munder><munderover><mo>&#x2211;</mo><mrow><mi>s</mi><mo>&lt;</mo><mi>t</mi></mrow><mrow/></munderover><msub><mi>&#x03C1;</mi><mi>&#x03C4;</mi></msub><mo>(</mo><msub><mi>y</mi><mi>s</mi></msub><mo>&#x2212;</mo><msubsup><mi mathvariant="bold">z</mi><mi>s</mi><mi>&#x2032;</mi></msubsup><mi>&#x03B8;</mi><mo>)</mo><mo>+</mo><msub><mi>&#x03B1;</mi><mi>q</mi></msub><mo>&#x2016;</mo><mi>&#x03B8;</mi><msub><mo>&#x2016;</mo><mn>1</mn></msub><mo>,</mo><mspace width="0.8em"/><msub><mi>&#x03C1;</mi><mi>&#x03C4;</mi></msub><mo>(</mo><mi>u</mi><mo>)</mo><mo>=</mo><mi>u</mi><mo>(</mo><mi>&#x03C4;</mi><mo>&#x2212;</mo><msub><mn mathvariant="bold">1</mn><mrow><mo>{</mo><mi>u</mi><mo>&lt;</mo><mn>0</mn><mo>}</mo></mrow></msub><mo>)</mo></math>')
    eq15 = _eq_row(15, '<math xmlns="http://www.w3.org/1998/Math/MathML" display="block"><msub><mtext>DM</mtext><mtext>HLN</mtext></msub><mo>=</mo><msqrt><mfrac><mrow><mi>T</mi><mo>+</mo><mn>1</mn><mo>&#x2212;</mo><mn>2</mn><mi>h</mi><mo>+</mo><mi>h</mi><mo>(</mo><mi>h</mi><mo>&#x2212;</mo><mn>1</mn><mo>)</mo><mo>/</mo><mi>T</mi></mrow><mi>T</mi></mfrac></msqrt><mo>&#x22C5;</mo><mfrac><mover><mi>d</mi><mo>&#x00AF;</mo></mover><msqrt><msub><mover><mi>&#x03C9;</mi><mo>^</mo></mover><mtext>NW</mtext></msub><mo>/</mo><mi>T</mi></msqrt></mfrac><mo>,</mo><mspace width="0.8em"/><msub><mi>d</mi><mi>t</mi></msub><mo>=</mo><mi>L</mi><mo>(</mo><msubsup><mi>e</mi><mi>t</mi><mtext>AR1</mtext></msubsup><mo>)</mo><mo>&#x2212;</mo><mi>L</mi><mo>(</mo><msubsup><mi>e</mi><mi>t</mi><mtext>model</mtext></msubsup><mo>)</mo></math>')
    eq16 = _eq_row(16, '<math xmlns="http://www.w3.org/1998/Math/MathML" display="block"><msub><mi>f</mi><mi>t</mi></msub><mo>=</mo><msup><mrow><mo>(</mo><msub><mi>y</mi><mi>t</mi></msub><mo>&#x2212;</mo><msubsup><mover><mi>y</mi><mo>^</mo></mover><mi>t</mi><mtext>AR1</mtext></msubsup><mo>)</mo></mrow><mn>2</mn></msup><mo>&#x2212;</mo><mrow><mo>[</mo><msup><mrow><mo>(</mo><msub><mi>y</mi><mi>t</mi></msub><mo>&#x2212;</mo><msubsup><mover><mi>y</mi><mo>^</mo></mover><mi>t</mi><mtext>nested</mtext></msubsup><mo>)</mo></mrow><mn>2</mn></msup><mo>&#x2212;</mo><msup><mrow><mo>(</mo><msubsup><mover><mi>y</mi><mo>^</mo></mover><mi>t</mi><mtext>AR1</mtext></msubsup><mo>&#x2212;</mo><msubsup><mover><mi>y</mi><mo>^</mo></mover><mi>t</mi><mtext>nested</mtext></msubsup><mo>)</mo></mrow><mn>2</mn></msup><mo>]</mo></mrow><mo>,</mo><mspace width="0.8em"/><mtext>CW</mtext><mo>=</mo><mfrac><mover><mi>f</mi><mo>&#x00AF;</mo></mover><msqrt><msubsup><mover><mi>&#x03C9;</mi><mo>^</mo></mover><mtext>NW</mtext><mi>f</mi></msubsup><mo>/</mo><mi>T</mi></msqrt></mfrac></math>')
    eq17 = _eq_row(17, '<math xmlns="http://www.w3.org/1998/Math/MathML" display="block"><msub><mi>T</mi><mrow><mi>R</mi><mo>,</mo><mi mathvariant="script">M</mi></mrow></msub><mo>=</mo><munder><mi>max</mi><mrow><mi>i</mi><mo>,</mo><mi>j</mi><mo>&#x2208;</mo><mi mathvariant="script">M</mi></mrow></munder><mrow><mo>|</mo><mfrac><msub><mover><mi>d</mi><mo>&#x00AF;</mo></mover><mrow><mi>i</mi><mi>j</mi></mrow></msub><msqrt><mover><mtext>Var</mtext><mo>^</mo></mover><mo>(</mo><msub><mover><mi>d</mi><mo>&#x00AF;</mo></mover><mrow><mi>i</mi><mi>j</mi></mrow></msub><mo>)</mo></msqrt></mfrac><mo>|</mo></mrow><mo>,</mo><mspace width="1.2em"/><msub><mtext>CRPS</mtext><mi>t</mi></msub><mo>=</mo><mfrac><mn>1</mn><mi>M</mi></mfrac><munderover><mo>&#x2211;</mo><mrow><mi>m</mi><mo>=</mo><mn>1</mn></mrow><mi>M</mi></munderover><mo>|</mo><msub><mi>X</mi><mrow><mi>t</mi><mo>,</mo><mi>m</mi></mrow></msub><mo>&#x2212;</mo><msub><mi>y</mi><mi>t</mi></msub><mo>|</mo><mo>&#x2212;</mo><mfrac><mn>1</mn><mrow><mn>2</mn><msup><mi>M</mi><mn>2</mn></msup></mrow></mfrac><munderover><mo>&#x2211;</mo><mrow><mi>m</mi><mo>,</mo><mi>k</mi></mrow><mrow/></munderover><mo>|</mo><msub><mi>X</mi><mrow><mi>t</mi><mo>,</mo><mi>m</mi></mrow></msub><mo>&#x2212;</mo><msub><mi>X</mi><mrow><mi>t</mi><mo>,</mo><mi>k</mi></mrow></msub><mo>|</mo></math>')
    eq18 = _eq_row(18, '<math xmlns="http://www.w3.org/1998/Math/MathML" display="block"><msub><mtext>LR</mtext><mtext>POF</mtext></msub><mo>=</mo><mo>&#x2212;</mo><mn>2</mn><mi>ln</mi><mrow><mo>(</mo><mfrac><mrow><msup><mrow><mo>(</mo><mn>1</mn><mo>&#x2212;</mo><mi>&#x03B1;</mi><mo>)</mo></mrow><mrow><mi>T</mi><mo>&#x2212;</mo><mi>x</mi></mrow></msup><msup><mi>&#x03B1;</mi><mi>x</mi></msup></mrow><mrow><msup><mrow><mo>(</mo><mn>1</mn><mo>&#x2212;</mo><mover><mi>p</mi><mo>^</mo></mover><mo>)</mo></mrow><mrow><mi>T</mi><mo>&#x2212;</mo><mi>x</mi></mrow></msup><msup><mover><mi>p</mi><mo>^</mo></mover><mi>x</mi></msup></mrow></mfrac><mo>)</mo></mrow><mo>&#x2192;</mo><msubsup><mi>&#x03C7;</mi><mn>1</mn><mn>2</mn></msubsup><mo>,</mo><mspace width="1.2em"/><msubsup><mover><mi>y</mi><mo>^</mo></mover><mi>t</mi><mtext>Final</mtext></msubsup><mo>=</mo><msubsup><mover><mi>y</mi><mo>^</mo></mover><mi>t</mi><mtext>Pure</mtext></msubsup><mo>+</mo><msub><mi>&#x0394;</mi><mrow><mtext>Overlay</mtext><mo>,</mo><mi>t</mi></mrow></msub></math>')

    html_doc = f"""<!DOCTYPE html>
<html lang="ro">
<head>
<meta charset="utf-8"/>
<title>Nowcasting și Prognoza PIB-ului României — Research Paper</title>
<style>
  @page {{
    size: A4 portrait;
    margin: 19mm 17mm 20mm 17mm;
    @top-right {{
      content: "Working Paper | Nowcasting & Prognoză PIB România (v6.0.0)";
      font-family: "Helvetica Neue", Arial, sans-serif;
      font-size: 7.5pt;
      color: #64748b;
    }}
    @bottom-center {{
      content: "Pagina " counter(page) " din " counter(pages);
      font-family: "Helvetica Neue", Arial, sans-serif;
      font-size: 8pt;
      color: #475569;
    }}
  }}
  @page :first {{
    @top-right {{ content: normal; }}
  }}
  body {{
    font-family: "Georgia", "Times New Roman", serif;
    font-size: 10.2pt;
    line-height: 1.48;
    color: #0f172a;
    margin: 0;
  }}
  .title-block {{
    border-top: 4px solid #0f172a;
    border-bottom: 1.5px solid #cbd5e1;
    padding: 14px 0 12px 0;
    margin-bottom: 14px;
  }}
  .doc-kicker {{
    font-family: "Helvetica Neue", Arial, sans-serif;
    font-size: 8.5pt;
    font-weight: 700;
    letter-spacing: 0.08em;
    color: #1d4ed8;
    text-transform: uppercase;
    margin-bottom: 6px;
  }}
  h1.paper-title {{
    font-size: 17.5pt;
    line-height: 1.22;
    margin: 0 0 8px 0;
    color: #0f172a;
  }}
  .authors {{
    font-family: "Helvetica Neue", Arial, sans-serif;
    font-size: 9.5pt;
    color: #334155;
    margin-bottom: 6px;
  }}
  .abstract-box {{
    background: #f8fafc;
    border-left: 3.5px solid #1d4ed8;
    padding: 10px 14px;
    margin: 12px 0 16px 0;
    font-size: 9.4pt;
    line-height: 1.42;
    break-inside: avoid;
  }}
  .abstract-box p {{ margin: 0 0 6px 0; }}
  .abstract-box p:last-child {{ margin-bottom: 0; }}
  h2 {{
    font-family: "Helvetica Neue", Arial, sans-serif;
    font-size: 12.2pt;
    color: #0f172a;
    border-bottom: 1.2px solid #cbd5e1;
    padding-bottom: 3px;
    margin: 16px 0 8px 0;
    break-after: avoid;
  }}
  h3 {{
    font-family: "Helvetica Neue", Arial, sans-serif;
    font-size: 10.5pt;
    color: #1e3a8a;
    margin: 11px 0 5px 0;
    break-after: avoid;
  }}
  p {{ margin: 0 0 7px 0; text-align: justify; hyphens: auto; }}
  ul, ol {{ margin: 4px 0 8px 18px; padding: 0; }}
  li {{ margin-bottom: 3px; text-align: justify; }}
  code {{
    font-family: "Menlo", "Consolas", monospace;
    font-size: 8.4pt;
    background: #f1f5f9;
    padding: 0.5px 3px;
    border-radius: 3px;
    color: #0f172a;
  }}
  .eq-row {{
    display: flex;
    align-items: center;
    justify-content: space-between;
    background: #f8fafc;
    border: 1px solid #e2e8f0;
    border-radius: 5px;
    padding: 6px 12px;
    margin: 7px 0;
    break-inside: avoid;
  }}
  .eq-body {{
    flex: 1;
    text-align: center;
    font-size: 10.2pt;
    overflow-x: hidden;
  }}
  .eq-num {{
    font-family: "Helvetica Neue", Arial, sans-serif;
    font-size: 9pt;
    font-weight: 600;
    color: #475569;
    min-width: 34px;
    text-align: right;
  }}
  table {{
    width: 100%;
    border-collapse: collapse;
    font-family: "Helvetica Neue", Arial, sans-serif;
    font-size: 8.1pt;
    margin: 8px 0 12px 0;
    break-inside: avoid;
  }}
  th, td {{
    border-bottom: 1px solid #e2e8f0;
    padding: 4.5px 5.5px;
    text-align: left;
  }}
  th {{
    background: #0f172a;
    color: #ffffff;
    font-weight: 600;
  }}
  tr:nth-child(even) td {{ background: #f8fafc; }}
  td.num {{ text-align: right; font-variant-numeric: tabular-nums; }}
  caption {{
    caption-side: top;
    font-family: "Helvetica Neue", Arial, sans-serif;
    font-size: 8.8pt;
    font-weight: 700;
    color: #1e293b;
    text-align: left;
    margin-bottom: 4px;
  }}
  figure {{
    margin: 10px 0 12px 0;
    border: 1px solid #e2e8f0;
    border-radius: 6px;
    padding: 8px;
    background: #ffffff;
    break-inside: avoid;
  }}
  figcaption {{
    font-family: "Helvetica Neue", Arial, sans-serif;
    font-size: 8.3pt;
    color: #475569;
    margin-top: 5px;
    text-align: center;
  }}
  .ref-list {{
    font-size: 8.8pt;
    line-height: 1.38;
  }}
  .ref-list li {{
    margin-bottom: 4px;
  }}
</style>
</head>
<body>

<div class="title-block">
  <div class="doc-kicker">Lucrare de Cercetare Econometrică &amp; Arhitectură Operațională (v6.0.0)</div>
  <h1 class="paper-title">Nowcasting și Prognoza Multi-Orizont a PIB-ului României într-un Sistem Hibrid Bitemporal: De la Modele Dinamice cu Factori și BVAR Bayesian la Evaluare Pseudo-Real-Time</h1>
  <div class="authors"><strong>Echipa de Prognoză Macroeconomică (Macro Forecasting Team)</strong> &nbsp;|&nbsp; Decembrie 2026 &nbsp;|&nbsp; București</div>
</div>

<div class="abstract-box">
  <p><strong>Rezumat (RO):</strong> Această lucrare propune, formalizează matematic și evaluează empiric un sistem end-to-end de estimare în timp real (<em>nowcasting</em>) și prognoză pe termen scurt și mediu (<code>2026-Q4</code> – <code>2028-Q4</code>) a creșterii trimestriale reale a Produsului Intern Brut (PIB) al României (<code>% QoQ SCA</code>). Arhitectura integrează un depozit bitemporal <em>vintage</em> în SQLite (<code>258.288</code> observații, <code>410</code> serii, <code>11</code> geografii) cu o preprocesare econometrică riguroasă (corecție climatică cu <code>R² = 0,9013</code>, ajustare sezonieră cu regresor de Paște Ortodox și mascare pandemică) și nouă modele complementare: <code>AR(1)</code>, <code>SAR(1,4)</code>, <code>U-MIDAS</code> Ridge, ecuații <em>Bridge Bottom-Up</em> reconciliate ierarhic prin <em>Minimum Trace</em> (MinT), un Model Dinamic cu Factori pe blocuri (<code>Block-DFM</code> EM + filtru/smoother Kalman cu descompunere <em>News</em>), un <code>BVAR</code> ierarhic Giannone–Lenza–Primiceri cu scalarea volatilității COVID Lenza–Primiceri, <code>ElasticNetCV</code>, <code>Panel CEE ML</code> pe 7 economii (<code>N = 696</code>) și regresie cuantilică <em>Growth-at-Risk</em>. Într-un backtest strict cauzal pseudo-real-time pe <strong>55 de trimestre (<code>2013-Q1</code> – <code>2026-Q3</code>) × 4 etape calendaristice</strong> (<code>M1</code>, <code>M2</code>, <code>M3</code>, <code>PRE_FLASH</code>), ansamblul <code>Ensemble_Trimmed</code> reduce eroarea RMSE Ex-COVID (<code>n = 52</code>) progresiv de la <code>1,3056 pp</code> (<code>M1</code>) la <strong><code>1,2557 pp</code></strong> (<code>PRE_FLASH</code>, <code>-7,24%</code> vs. <code>AR(1)</code>, test Clark–West <code>p = 0,0111</code>, rang #1 în <em>Model Confidence Set</em> 90%). În regimul post-pandemic (<code>2021-Q1</code> – <code>2026-Q3</code>), atât <code>ElasticNet</code> (<code>RMSE = 1,1943</code> la <code>M3</code>) cât și ansamblul elimină benchmark-ul <code>AR(1)</code> din MCS 90%, iar <em>Growth-at-Risk</em> obține o calibrare aproape ideală a riscului de coadă (acoperire <code>80,85%</code> pe intervalul <code>P10–P90</code>; Kupiec POF <code>p = 0,810</code> la <code>VaR 5%</code>). Rularea live de producție indică o creștere a PIB de <code>+0,47% QoQ</code> în <code>2026-Q4</code> (probabilitate de contracție <code>38,6%</code>), respectiv <code>-0,20%</code> (2026), <code>+3,11%</code> (2027, <em>carry-over</em> <code>+1,39 pp</code>) și <code>+2,59%</code> (2028).</p>
  <p><strong>Abstract (EN):</strong> We design and empirically validate a bitemporal, leakage-free hybrid nowcasting and multi-horizon forecasting system for Romania’s quarterly real GDP growth. Combining a 410-series SQLite vintage warehouse with a 9-model econometric and machine-learning suite, a causal trimmed/inverse-MSE ensemble outperforms the autoregressive benchmark monotonically across the intra-quarter release flow (55 quarters × 4 calendar vintages, <code>2013-Q1</code>–<code>2026-Q3</code>), statistically dominates <code>AR(1)</code> in the post-COVID regime (Clark–West <code>p &lt; 0.001</code>, eliminating <code>AR(1)</code> from the 90% MCS at M2/M3), and delivers well-calibrated Growth-at-Risk tail quantiles (Kupiec POF <code>p &gt; 0.81</code>).</p>
  <p><strong>Cuvinte-cheie &amp; JEL:</strong> Nowcasting, PIB România, Block-DFM, BVAR Lenza–Primiceri, U-MIDAS, MinT, Growth-at-Risk, Model Confidence Set. <strong>JEL:</strong> <code>C32</code>, <code>C53</code>, <code>E27</code>, <code>E37</code>.</p>
</div>

<h2>1. Introducere și Motivație Economică</h2>
<p>Estimarea în timp real (<em>nowcasting</em>) a Produsului Intern Brut reprezintă o provocare centrală pentru decizia de politică monetară, execuția bugetară și managementul riscului macroeconomic în economiile emergente ale Europei Centrale și de Est (ECE). În cazul României, trei particularități structurale fac insuficientă utilizarea unui singur model econometric tradițional:</p>
<ol>
  <li><strong>Decalajul informațional (<em>ragged-edge problem</em>):</strong> Institutul Național de Statistică (INS) publică Estimarea Semnal a PIB-ului trimestrial la aproximativ <code>T+45</code> zile după încheierea trimestrului de referință, în timp ce datele reale lunare (producție industrială, comerț cu amănuntul, construcții, servicii B2B, comerț exterior) au decalaje de publicare de până la 35–45 de zile, iar indicatorii <em>soft</em> (Eurostat ESI, BCR Manufacturing PMI) și piețele financiare sunt observabili chiar din ziua <code>T-2</code> până la <code>T+1</code>. Suplimentar, estimările Flash pentru Zona Euro (<code>EA20</code>) și Germania (<code>DE</code>) apar la <code>T+30</code> zile, cu două săptămâni înaintea Semnalului INS.</li>
  <li><strong>Volatilitate idiosincratică și șocuri non-ciclică:</strong> Ponderea încă semnificativă a agriculturii generează deviații climatice puternice în trimestrul III (ce justifică monitorizarea paralelă a PIB-ului Non-Agricol), iar efectele calendaristice mobile ale Paștelui Ortodox distorsionează seriile lunare brute de consum și turism. Totodată, șocul exogen COVID-19 (<code>2020-Q2</code>–<code>2020-Q4</code>) afectează sever estimatorii de covarianță și selecția de predictori dacă nu este tratat explicit.</li>
  <li><strong>Disciplină <em>vintage</em> și guvernanța judecății de expert:</strong> Revizuirile succesive ale conturilor naționale (Semnal → Provizoriu 1 → Provizoriu 2 → Definitiv) pot induce erori retrospective (<em>look-ahead bias</em>) în validarea istorică dacă modelele nu sunt testate cu măști calendaristice realiste, iar intervențiile discreționare (ex. pachete fiscale sau șocuri agricole) necesită izolare formală față de semnalul cantitativ pur.</li>
</ol>
<p>Contribuția prezentului studiu constă în construirea și validarea riguroasă a unui sistem operațional complet — de la ingestia bitemporală verificată criptografic până la backtesting pseudo-real-time pe 220 de puncte informaționale, testare statistică formală și automatizare lunară cu audit SQLite.</p>

<h2>2. Revizuirea Literaturii de Specialitate (<em>Review of the Literature</em>)</h2>
<p>Literatura modernă de nowcasting și prognoză macroeconomică pe termen scurt este structurată în jurul a cinci direcții metodologice complementare, toate integrate critic în arhitectura dezvoltată pentru România.</p>

<h3>2.1. Modele Dinamice cu Factori (DFM), Ragged-Edge și Descompunerea Știrilor</h3>
<p>Abordarea canonică a nowcasting-ului în băncile centrale a fost consacrată de <strong>Giannone, Reichlin și Small (2008)</strong>, care au demonstrat că un model spațiu-stare cu factori dinamici estimat prin filtrul Kalman tratează nativ eșantioanele asimetrice (<em>ragged edge</em>) la final de lună fără interpolări ad-hoc. <strong>Bańbura și Modugno (2014)</strong> au extins algoritmul <em>Expectation–Maximization</em> (EM) pentru date lipsă arbitrare și date de frecvență mixtă, fundamentând totodată cadrul formal al <strong>News Decomposition</strong> folosit în sistemul NY Fed Staff Nowcast prezentat de <strong>Bok et al. (2018)</strong>: orice revizuire a nowcast-ului între două momente calendaristice este descompusă exact ca sumă ponderată a surprizelor informaționale din fiecare bloc economic. Structura teoretică a factorilor comuni pe paneluri mari staționare își are originea și în indicii de difuzie ai lui <strong>Stock și Watson (2002)</strong>.</p>

<h3>2.2. Regresii de Frecvență Mixtă (MIDAS / U-MIDAS), Sparse-Group LASSO și Bridge</h3>
<p>Alternativa directă la spațiul stărilor este reprezentată de regresia cu eșantionare de date mixte (<strong>MIDAS</strong>) introdusă de <strong>Ghysels, Santa-Clara și Valkanov (2004)</strong>. Atunci când raportul frecvențelor este mic — 3 luni pe trimestru — <strong>Foroni, Marcellino și Schumacher (2015)</strong> demonstrează că varianta nerestricționată (<strong>U-MIDAS</strong>), combinată cu regularizare penalizată, evită erorile de specificare polinomială ale lag-urilor. În prezența unui număr mare de serii lunare coliniare, penalizarea combinată L1/L2 (<strong>Elastic Net</strong>, <strong>Zou și Hastie, 2005</strong>) și extensia sa structurată pe grupuri și decalaje (<strong>sg-LASSO-MIDAS</strong>, <strong>Babii, Ghysels și Striaukas, 2022</strong>) oferă performanțe superioare în timp real. În paralel, ecuațiile <em>Bridge</em> pe componente ale PIB (metoda producției VAB și metoda utilizărilor) necesită coerență contabilă la agregare; <strong>Wickramasuriya, Athanasopoulos și Hyndman (2019)</strong> arată că proiecția <strong>Minimum Trace (MinT)</strong> asigură reconcilierea optimă în sensul minimizării varianței totale a erorilor de prognoză ierarhică.</p>

<h3>2.3. Autoregresii Vectoriale Bayesiene (BVAR) și Tratarea Șocurilor Pandemice</h3>
<p>Pentru orizonturile de la <code>T+1</code> la <code>T+8</code> trimestre, modelele VAR cu prior Minnesota reduc sever variabilitatea estimării în dimensiuni macroeconomice medii. <strong>Giannone, Lenza și Primiceri (2015)</strong> au introdus selecția ierarhică bazată pe maximizarea verosimilității marginale (GLP), eliminând alegerea arbitrară a hiperparametrilor de restrângere. După șocul extrem din 2020, <strong>Lenza și Primiceri (2022)</strong> au demonstrat că ignorarea heteroscedasticității pandemice distorsionează grav parametrii VAR și benzile de incertitudine, propunând scalarea varianței șocurilor pe ferestrele 2020–2021 — metodologie adoptată direct în acest proiect alături de prognoza condiționată.</p>

<h3>2.4. Prognoză Combinațională, Growth-at-Risk și Evaluare Statistică Formală</h3>
<p>În practica empirică, combinarea modelelor eterogene (<strong>Timmermann, 2006</strong>) atenuează instabilitatea structurală și reduce eroarea medie pătratică față de cel mai bun model individual ales ex-ante. Pentru evaluarea riscurilor asimetrice de recesiune, <strong>Adrian, Boyarchenko și Giannone (2019)</strong> au introdus cadrul <strong>Growth-at-Risk (GaR)</strong> bazat pe regresie cuantilică condiționată de indici ai condițiilor financiare (FCI), cu corecție de monotonicitate prin rearanjare (<strong>Chernozhukov, Fernández-Val și Galichon, 2010</strong>). În fine, validarea comparativă rigoristă impune testul de acuratețe egală <strong>Diebold și Mariano (1995)</strong> cu corecția de eșantion finit <strong>Harvey, Leybourne și Newbold (1997)</strong>, testul ajustat pentru modele imbricate față de <code>AR(1)</code> al lui <strong>Clark și West (2007)</strong>, selecția simultană a modelelor superioare prin <strong>Model Confidence Set (MCS)</strong> propusă de <strong>Hansen, Lunde și Nason (2011)</strong>, regulile strict proprii pentru densități precum <strong>CRPS</strong> (<strong>Gneiting și Raftery, 2007</strong>) și testul de calibrare a cozilor <strong>Kupiec (1995)</strong>.</p>

<h2>3. Soluția Propusă și Arhitectura Bitemporală</h2>
<p>Soluția propusă abandonează paradigma „un singur model universal” în favoarea unei <strong>arhitecturi modulare în 5 straturi</strong> (Figura 1), guvernată de două principii fundamentale: (i) <em>disciplină bitemporală strictă</em> (nicio serie nouă nu suprascrie distructiv istoricul și niciun capăt <em>ragged-edge</em> nu este interpolat artificial în depozitul central) și (ii) <em>separarea completă</em> între semnalul econometric pur (<code>Ensemble_Pure</code>) și ajustarea calitativă auditabilă (<code>Ensemble_Final</code>).</p>

<figure>
  {svg_fig1}
  <figcaption><strong>Figura 1.</strong> Arhitectura end-to-end a sistemului de nowcasting, prognoză multi-orizont și guvernanță (Fazele 1–6).</figcaption>
</figure>

<p>Cadența operațională lunară sincronizează rularea modelelor cu patru repere fixe față de calendarul INS/Eurostat: <code>M1</code> (sfârșitul lunii 1 a trimestrului țintă; PIB <code>Q-1</code> nepublicat încă), <code>M2</code> (sfârșitul lunii 2; după Semnalul INS <code>Q-1</code> la <code>T+45z</code> și datele <em>hard</em> pentru luna 1), <code>M3</code> (sfârșitul lunii 3; <em>soft</em> complet și <em>hard</em> pe 2 luni) și <code>PRE_FLASH</code> (~<code>T+42z</code>; imediat înaintea Semnalului INS pentru trimestrul <code>Q</code>).</p>

<h2>4. Date, Preprocesare Econometrică și Analiză Exploratorie</h2>

<h3>4.1. Ingestie Bitemporală și Controlul Calității (Faza 2)</h3>
<p>Depozitul central SQLite (<code>data/vintage/macro_vintage.sqlite</code>) centralizează la data de referință <code>2026-12-06</code> un total de <strong><code>258.288</code> observații</strong> valide, acoperind <strong><code>410</code> serii unice</strong> pe <strong><code>11</code> geografii</strong> (România, Zona Euro <code>EA20</code>, Germania, Franța, Italia, SUA și parteneri ECE: Polonia, Cehia, Ungaria, Bulgaria). Toate cele 23 de fișiere-sursă primare (Excel/CSV INS, BNR, MF, BCR PMI, OPCOM, Eurostat, Open-Meteo) au trecut verificarea de integritate SHA-256 (<code>23/23</code>). Cross-validarea țintei primare <code>RO_GDP_QOQ_SCA</code> între seria națională <code>CON104Q</code> (INS) și dataset-ul Eurostat <code>namq_10_gdp</code> a confirmat o corelație practic identică de <strong><code>r = 0,99984</code></strong> pe eșantionul comun.</p>

<h3>4.2. Corecție Climatică, Ajustare Sezonieră și Staționaritate (Faza 3)</h3>
<p>Din depozitul <em>vintage</em> au fost exportate patru matrici curate de modelare fără look-ahead: <code>features_monthly_stationary.csv</code> (<code>323</code> luni × <code>75</code> serii, <code>2000-01</code>–<code>2026-11</code>), <code>features_monthly_levels_sa.csv</code> (<code>323 × 59</code>), <code>features_quarterly_modeling.csv</code> (<code>107</code> trimestre × <code>94</code> coloane, <code>2000-Q1</code>–<code>2026-Q3</code>) și panelul regional <code>panel_cee_quarterly_modeling.csv</code> (<code>755 × 30</code>).</p>
<p>Definirea matematică a țintei primare și a efectului statistic de bază (<em>carry-over effect</em>) la intrarea în anul <em>Y</em> este:</p>
{eq1}
{eq2}
<p>Pentru consumul net de energie electrică (<code>RO_ELEC_LOAD_ADJ</code>), variațiile termice sezoniere au fost eliminate printr-o regresie log-liniară pe grade-zile de încălzire (<code>HDD18</code>) și răcire (<code>CDD18</code>), dummy-uri lunare și trend pătratic, mascând perioada de carantină COVID:</p>
{eq3}
<p>Modelul climatic explică <strong><code>R² = 0,9013</code></strong> din varianța consumului lunar (<code>n = 108</code> luni complete), cu coeficienți consistent pozitivi (<code>β₁ = +0,000354</code>, <code>β₃ = +0,000287</code>). Seriile lunare brute (<code>NSA</code>) au fost ajustate sezonier cu mascare COVID și regresor mobil dedicat pentru <strong>Paștele Ortodox</strong> pe seriile de consum, salarii, turism, TVA și imobiliare. Tabelul 1 confirmă eliminarea completă a sezonalității reziduale (test F post-SA nesemnificativ cu <code>p &gt; 0,79</code> pe seriile industriale, salariale și comerciale).</p>

<table>
  <caption>Tabelul 1. Diagnosticul ajustării sezoniere (F-statistic și p-value Pre-SA vs. Post-SA, Faza 3).</caption>
  <thead>
    <tr><th>Serie</th><th>Descriere</th><th>Mod &amp; Calendar</th><th class="num">Luni</th><th class="num">F Pre-SA (p)</th><th class="num">F Post-SA (p)</th></tr>
  </thead>
  <tbody>{''.join(t1_rows)}</tbody>
</table>

<p>Testarea combinată <strong>ADF + KPSS</strong> pe cele <code>59</code> serii lunare unice arată că, în niveluri ajustate sezonier, <code>41</code> serii sunt nestaționare, iar după transformările econometrice (<code>dlog</code>, <code>diff1</code>, <code>z-score</code>), <strong><code>49</code> serii (<code>83,1%</code>)</strong> devin strict staționare și <code>8</code> serii (<code>13,6%</code>) sunt la limită (ADF respinge rădăcina unitară la <code>p &lt; 0,001</code>). Analiza <em>lead-lag</em> pe sub-eșantionul <strong>Ex-COVID</strong> confirmă că șocul 2020 amplifică artificial corelațiile (ex. <code>RO_SERV_B2B_PROD</code> urcă de la <code>0,3969</code> ex-COVID la <code>0,6470</code> full-sample), motiv pentru care selecția predictorilor folosește exclusiv metrici Ex-COVID. Totodată, <strong>PIB Non-Agricol</strong> oferă un semnal ciclic superior față de PIB Total pentru indicatorii ciclici (Tabelul 2).</p>

<table>
  <caption>Tabelul 2. Top predictori operaționali Ex-COVID (coincidenți lag 0 și avansați lead 1) vs. PIB Total și Non-Agricol (Faza 3).</caption>
  <thead>
    <tr><th>Predictor</th><th>Bloc</th><th>Regim Temporal</th><th class="num">r (PIB Total)</th><th class="num">r (PIB Non-Agricol)</th><th>Semnal Intra-Trimestrial</th></tr>
  </thead>
  <tbody>
    <tr><td><code>RO_EXP_GOODS_REAL</code></td><td>Hard</td><td>Avansat (lead 1)</td><td class="num"><strong>+0,5040</strong></td><td class="num"><strong>+0,5157</strong></td><td>Puternic pe trimestrul anterior</td></tr>
    <tr><td><code>RO_UNEMP_SA</code></td><td>Labor</td><td>Coincident (lag 0)</td><td class="num"><strong>-0,5078</strong></td><td class="num">-0,4818</td><td>M1 = -0,466 (cel mai timpuriu)</td></tr>
    <tr><td><code>RO_BET_REAL</code></td><td>Financial</td><td>Coincident (lag 0)</td><td class="num">-0,4692</td><td class="num"><strong>-0,5178</strong></td><td>M3 = -0,518 (eșantion 2021+)</td></tr>
    <tr><td><code>RO_IMP_GOODS_REAL</code></td><td>Hard</td><td>Avansat (lead 1)</td><td class="num">+0,4441</td><td class="num">+0,4215</td><td>Cerere internă &amp; investiții</td></tr>
    <tr><td><code>RO_REAL_WAGE_BILL</code></td><td>Labor</td><td>Coincident (lag 0)</td><td class="num">+0,4029</td><td class="num"><strong>+0,4210</strong></td><td>M1 = +0,386, M3 = +0,297</td></tr>
    <tr><td><code>EA20_IPI</code> / <code>DE_IPI</code></td><td>External</td><td>Avansat (lead 1)</td><td class="num">+0,3991 / +0,3834</td><td class="num">+0,4086 / +0,4108</td><td>Transmitere lanț industrial 1Q</td></tr>
    <tr><td><code>RO_CONF_IND_LVL_Z</code></td><td>Soft</td><td>Coincident (lag 0)</td><td class="num">+0,2983</td><td class="num"><strong>+0,4203</strong></td><td>Disponibil la T-2z</td></tr>
    <tr><td><code>EA20_GDP</code> / <code>DE_GDP</code></td><td>External Q</td><td>Coincident (T+30z)</td><td class="num">+0,3630 / +0,3727</td><td class="num">—</td><td>Publicat cu 15z înainte de INS</td></tr>
    <tr><td><code>RO_FCI_COMPOSITE</code></td><td>Financial</td><td>Coincident (lag 0)</td><td class="num">-0,3047</td><td class="num">—</td><td>Nucleu Growth-at-Risk</td></tr>
  </tbody>
</table>

<h2>5. Metodologie și Specificația Matematică a Modelelor</h2>

<h3>5.1. Benchmark-uri Autoregresive și U-MIDAS Regularizat</h3>
<p>Etaloanele univariate <code>AR(1)</code> și <code>SAR(1,4)</code> includ variabile dummy pentru anomalia COVID (<code>2020-Q2</code>, <code>2020-Q3</code>, <code>2020-Q4</code>):</p>
{eq4}
<p>Modelul <code>U-MIDAS</code> mapează direct cele 3 felii lunare intra-trimestriale <code>(M1, M2, M3)</code> ale unui nucleu de <code>K = 10</code> indicatori (împreună cu lag-urile <code>M2, M3</code> ale trimestrului anterior) asupra creșterii PIB, regularizat prin regresie <strong>Ridge</strong> cu selectarea hiperparametru-lui λ prin validare încrucișată <em>Leave-One-Out</em> (GCV); capetele lipsă (<em>ragged-edge</em>) sunt completate cauzal la nivelul fiecărei etape printr-un filtru <code>AR(1)</code> expandabil:</p>
{eq5}

<h3>5.2. Bridge Bottom-Up și Reconciliere Ierarhică Minimum Trace (MinT)</h3>
<p>Modelele <em>Bridge</em> estimează ecuații separate pe componentele de ofertă (<code>VAB Industrie</code>, <code>Construcții</code>, <code>Comerț &amp; Servicii</code>, <code>IT&amp;C</code>, plus satelit <code>Agricultură</code>) și pe cele cinci componente de utilizări (<code>P31_S14</code> Consum gospodării <code>60,14%</code>, <code>P3_S13</code> Consum guvernamental <code>17,47%</code>, <code>P51G</code> FBCF <code>25,17%</code>, <code>P6</code> Exporturi <code>35,20%</code>, <code>P7</code> Importuri <code>-40,26%</code>). Pentru eliminarea discrepanțelor contabile față de prognoza agregată <code>Ensemble</code>, aplicăm reconcilierea <strong>MinT</strong> cu matrice diagonală a varianței erorilor istorice ex-COVID <math xmlns="http://www.w3.org/1998/Math/MathML" display="inline"><mi mathvariant="bold">W</mi></math>:</p>
{eq6}

<h3>5.3. Block Dynamic Factor Model (Block-DFM), EM și News Decomposition</h3>
<p>Nucleul de nowcasting <code>Block-DFM</code> extrage <code>r = 3</code> factori latenți lunari dintr-un panel de <code>32</code> serii distribuite pe <code>5</code> blocuri (<em>Soft</em>, <em>Hard</em>, <em>Muncă</em>, <em>Financiar-Monetar</em>, <em>Extern</em>):</p>
{eq7}
<p>Parametrii <code>(A, Q, Λ, R)</code> se estimează prin algoritmul <strong>EM</strong> (max 35 iterații, mascând lunile <code>2020-03..2020-06</code> pentru a preveni contaminarea încărcărilor factoriale), folosind momentele așteptate furnizate de filtrul Kalman și smoother-ul Rauch–Tung–Striebel (RTS):</p>
{eq8}
<p>De fiecare dată când apar informații lunare noi între vintage-ul <math xmlns="http://www.w3.org/1998/Math/MathML" display="inline"><msub><mi>&#x03A9;</mi><mi>v</mi></msub></math> și <math xmlns="http://www.w3.org/1998/Math/MathML" display="inline"><msub><mi>&#x03A9;</mi><mrow><mi>v</mi><mo>+</mo><mn>1</mn></mrow></msub></math>, revizuirea nowcast-ului DFM admite o descompunere aditivă exactă pe blocuri (<strong>News Decomposition</strong>):</p>
{eq9}

<h3>5.4. BVAR Ierarhic GLP, Scalare Lenza–Primiceri, ElasticNet și Panel CEE ML</h3>
<p>Sistemul Bayesian <code>BVAR(2)</code> operează pe <code>n = 6</code> variabile trimestriale din <code>2007-Q1</code> (<code>RO_GDP</code>, <code>RO_CPI_QOQ</code>, <code>ROBOR_3M</code>, <code>RO_CREDIT_REAL</code>, <code>RO_ESI_Z</code>, <code>EA20_GDP</code>) cu scalare explicită a varianței șocurilor pandemice <strong>Lenza–Primiceri (2022)</strong> prin ponderi inverse <math xmlns="http://www.w3.org/1998/Math/MathML" display="inline"><msub><mi>w</mi><mi>t</mi></msub><mo>=</mo><mn>1</mn><mo>/</mo><msubsup><mi>s</mi><mi>t</mi><mn>2</mn></msubsup></math>:</p>
{eq10}
<p>Sub priorul conjugat Normal–Inverse-Wishart (Minnesota), hiperparametrul global de restrângere λ este ales obiectiv pe grila <code>{{0,08; 0,12; 0,20; 0,30; 0,45; 0,65}}</code> maximizând verosimilitatea marginală analitică (<strong>GLP 2015</strong>):</p>
{eq11}
<p>Pentru prognoza pe baza multor predictori coliniari (<code>47</code> caracteristici contemporane și cu lag 1), utilizăm <code>ElasticNetCV</code> optimizat prin <code>TimeSeriesSplit</code> (5 fold-uri strict temporale) și un model <code>Panel CEE ML</code> (combinație 50/50 <code>HistGradientBoosting</code> cu adâncime maximă 3 + <code>RidgeCV</code> pe 7 economii: <code>RO, PL, CZ, HU, BG, DE, EA20</code>, <code>N = 696</code> observații):</p>
{eq12}

<h3>5.5. Combinarea Modelelor, Growth-at-Risk și Teste de Validare Statistică</h3>
<p>Pentru prognoza centrală evaluăm două scheme strict cauzale pe grupul celor 5 modele de bază (<code>Block_DFM</code>, <code>U_MIDAS</code>, <code>Bridge_Exp</code>, <code>ElasticNet</code>, <code>BVAR_GLP</code>): media trunchiată robustă (<code>Ensemble_Trimmed</code>, care elimină extremele minimă și maximă) și combinația <strong>Inverse-MSE rulantă</strong> pe ultimele 16 trimestre ex-COVID deja publicate (cu ponderi limitate în <code>[0,05; 0,50]</code>):</p>
{eq13}
<p>Riscurile asimetrice de scădere sunt modelate prin <strong>Growth-at-Risk</strong> (regresie cuantilică la nivelele <code>τ ∈ {{0,05; 0,10; 0,25; 0,50; 0,75; 0,90}}</code> condiționată pe <code>y_lag1</code>, factorul <code>DFM_F1</code> și indicele condițiilor financiare <code>RO_FCI_COMPOSITE</code>, urmată de rearanjarea monotonă Chernozhukov et al.):</p>
{eq14}
<p>Evaluarea formală pseudo-real-time aplică: (i) testul <strong>Diebold–Mariano</strong> cu ajustare <strong>HLN</strong> și varianță pe termen lung <strong>Newey–West HAC</strong>; (ii) testul <strong>Clark–West (2007)</strong> corectat pentru avantajul de varianță al benchmark-ului imbricat <code>AR(1)</code>; (iii) <strong>Model Confidence Set (MCS)</strong> bazat pe statistica de amplitudine <em>T<sub>R</sub></em> și bootstrap circular pe blocuri de lungime 4 (<code>B = 1.000</code> replicări, <code>α = 0,10</code>); (iv) scorul propriu <strong>CRPS</strong> empiric exact, diagnosticul de uniformitate <strong>PIT</strong> și testul <strong>Kupiec POF</strong> pentru calibrarea valorii la risc:</p>
{eq15}
{eq16}
{eq17}
{eq18}

<h2>6. Rezultate Empirice: Backtesting Pseudo-Real-Time (<code>2013-Q1</code> – <code>2026-Q3</code>)</h2>
<p>Evaluarea completă acoperă <strong><code>55</code> trimestre × <code>4</code> etape calendaristice</strong> (<code>220</code> puncte de testare), separând subperioadele <code>Ex-COVID</code> (<code>n = 52</code>, KPI primar), <code>Pre-COVID</code> (<code>2013–2019</code>, <code>n = 28</code>), <code>Post-COVID</code> (<code>2021–2026</code>, <code>n = 23</code>) și <code>Full Sample</code> (<code>n = 55</code>). Tabelul 3 prezintă performanța pe întregul eșantion <code>Ex-COVID</code>.</p>

<table>
  <caption>Tabelul 3. Performanța pseudo-real-time pe fluxul de informații (Ex-COVID, 2013-Q1 – 2026-Q3, n = 52).</caption>
  <thead>
    <tr><th>Model</th><th class="num">M1</th><th class="num">M2</th><th class="num">M3</th><th class="num">PRE_FLASH</th><th class="num">Rel. RMSE</th><th class="num">Semn</th><th class="num">DM-HLN (p₁)</th><th class="num">CW (p₁)</th><th class="num">MCS 90% (p)</th></tr>
  </thead>
  <tbody>{''.join(t3_rows)}</tbody>
</table>

<figure>
  {svg_fig2}
  <figcaption><strong>Figura 2.</strong> Convergența RMSE Ex-COVID pe fluxul informațional lunar și evidența superiorității în regimul Post-COVID.</figcaption>
</figure>

<h3>6.1. Analiza Sub-Regimurilor și Descoperiri Econometrice Cheie</h3>
<ol>
  <li><strong>Convergența monotonică și robustețea ansamblului:</strong> <code>Ensemble_Trimmed</code> este singura specificație care își reduce eroarea monoton la fiecare comunicat lunar (<code>1,3056 → 1,2940 → 1,2782 → 1,2557</code>), depășind <code>AR(1)</code> cu <code>-7,24%</code> pe <code>Ex-COVID</code> (Clark–West <code>p = 0,0111</code>, DM-HLN <code>p = 0,0887</code>) și obținând <strong>locul #1 în MCS 90% (<code>p = 1,000</code>)</strong> la etapele <code>M2</code>, <code>M3</code> și <code>PRE_FLASH</code>. Pe eșantionul complet cu șocul COVID (<code>n = 55</code>), reducerea de eroare la <code>PRE_FLASH</code> atinge <strong><code>-31,68%</code></strong> (<code>1,3228</code> vs. <code>1,9362</code>), iar acuratețea direcțională urcă la <code>78,85%</code>–<code>80,00%</code> (accelerarea trimestrială atingând <code>82,69%</code> la <code>M2</code>).</li>
  <li><strong>Superioritate statistică puternică în regimul Post-COVID (<code>2021–2026</code>):</strong> Odată cu integrarea indicatorilor moderni cu istoric din 2015–2022 (<code>RO_SERV_B2B_PROD</code>, <code>RO_ELEC_LOAD_ADJ</code>, <code>RO_CAR_REG_NEW</code>), câștigul de acuratețe devine puternic semnificativ (Tabelul 4): <code>ElasticNet</code> coboară la <code>RMSE = 1,1978</code> la <code>M2</code> (<code>DM p = 0,0209</code>, <code>CW p = 0,0001</code>) și <code>1,1943</code> la <code>M3</code> (<code>CW p = 0,0005</code>), <code>U_MIDAS</code> atinge cel mai mic MAE (<code>0,7762 pp</code>), iar <strong><code>AR1_Benchmark</code> este eliminat din MCS 90%</strong> atât la <code>M2</code> (<code>p = 0,097</code>), cât și la <code>M3</code> (<code>p = 0,057</code>).</li>
  <li><strong>Lecție metodologică privind condiționarea <code>BVAR_GLP</code> pe <code>EA20</code>:</strong> <code>BVAR_GLP</code> performează solid la <code>M1</code> (<code>1,3219</code> Ex-COVID; <code>1,2238</code> Post-COVID, <code>MCS p = 0,900</code>), dar proiecția liniară a diferențialului <code>EA20</code> la <code>PRE_FLASH</code> induce un bias pozitiv (<code>+0,5100 pp</code> Ex-COVID; <code>+0,7699 pp</code> Post-COVID; <code>RMSE = 1,6258</code>) din cauza decuplării ciclice parțiale România–Zona Euro din <code>2023–2026</code> și a covarianței dominate de 2020. În sistemul de producție (Faza 6), <code>BVAR_GLP</code> rulează strict necondiționat ca ancoră centrală, scenariile externe fiind izolate în modulul de stres.</li>
</ol>

<table>
  <caption>Tabelul 4. Comparație pe subperioade (Pre-COVID 2013–2019, Post-COVID 2021–2026 și Full Sample 2013–2026).</caption>
  <thead>
    <tr><th>Subperioadă</th><th>Etapă</th><th>Model</th><th class="num">RMSE</th><th class="num">MAE</th><th class="num">Rel. AR(1)</th><th class="num">DM p₁</th><th class="num">CW p₁</th><th class="num">MCS 90% (p)</th></tr>
  </thead>
  <tbody>{''.join(t4_rows)}</tbody>
</table>

<h3>6.2. Evaluare Probabilistică: CRPS, PIT și Growth-at-Risk Out-of-Sample</h3>
<p>Tabelul 5 evidențiază un contrast clar între cele două abordări probabilistice. Intervalele BVAR sunt excesiv de conservative (sub-dispersie a PIT cu deviație standard <code>0,185–0,189</code> față de ținta uniformă <code>0,289</code>, acoperire empirică <code>94–98%</code> la nivel nominal <code>80%</code>), penalizând scorul <code>CRPS</code> (<code>0,921</code> vs. <code>0,794</code> pentru <code>AR(1)</code> Gaussian). În schimb, <strong>Growth-at-Risk</strong> (evaluat strict OOS pe <code>2015-Q1</code>–<code>2026-Q3</code>) atinge un <strong><code>CRPS = 0,7532</code></strong> Ex-COVID (superior baseline-ului Gaussian), acoperire empirică de <strong><code>80,85%</code></strong> pe intervalul <code>P10–P90</code> (eșantion complet <code>n = 47</code>) și validează testul <strong>Kupiec POF</strong> cu o rată a depășirilor aproape exactă (<code>4,26%</code> la <code>VaR 5%</code>, <code>p = 0,810</code>; <code>10,64%</code> la <code>VaR 10%</code>, <code>p = 0,885</code>).</p>

<table>
  <caption>Tabelul 5. Validarea probabilistică: BVAR_GLP (CRPS &amp; PIT) vs. Growth-at-Risk OOS (2015-Q1 – 2026-Q3).</caption>
  <thead>
    <tr><th>Model / Eșantion</th><th class="num">CRPS</th><th class="num">CRPS AR(1)</th><th class="num">Calibrare PIT / IQR</th><th class="num">Acoperire 80%</th><th class="num">Teste Calibrare (KS / Kupiec)</th></tr>
  </thead>
  <tbody>{''.join(t5_rows)}</tbody>
</table>

<h2>7. Prognoza Live (<code>2026-Q4</code> – <code>2028-Q4</code>), News și Scenarii</h2>
<p>Plecând de la ultimul trimestru realizat (<code>2026-Q3 = +2,10% QoQ</code>) și datele lunare <em>ragged-edge</em> disponibile până la <code>2026-11</code> (etapa <code>M2</code>), combinația validată de producție (<code>50% Ensemble_Trimmed + 50% Ensemble_Causal_InvMSE</code>, folosind ponderile cauzale recente: <code>Block_DFM = 25,13%</code>, <code>U_MIDAS = 23,74%</code>, <code>ElasticNet = 22,57%</code>, <code>BVAR_GLP = 14,56%</code>, <code>Bridge_Exp = 14,00%</code>) proiectează pentru <strong><code>2026-Q4</code></strong> o creștere moderată de <strong><code>+0,47% QoQ</code></strong> (<code>Ensemble_Pure = +0,4680%</code>; <code>0</code> overlay-uri active).</p>

<figure>
  {svg_fig3}
  <figcaption><strong>Figura 3.</strong> Distribuția prognozelor individuale și combinate pentru trimestrul țintă <code>2026-Q4</code>.</figcaption>
</figure>

<p>Dispersia dintre modele are o interpretare macroeconomică limpede: <code>Block-DFM</code> (<code>-0,54%</code>) semnalează slăbiciunea recentă a sentimentului din octombrie–noiembrie (<code>RO_Soft_ECFIN</code> cu impact <code>-0,0491 pp</code> și consum electric/auto <code>-0,0251 pp</code>; revizuire totală din știri de <strong><code>-0,0688 pp</code></strong> față de finalul lui septembrie 2026), în timp ce <code>ElasticNet</code> (<code>+0,47%</code>), <code>Panel CEE ML</code> (<code>+0,45%</code>), <code>BVAR_GLP</code> (<code>+0,57%</code>) și <code>U-MIDAS</code> (<code>+0,67%</code>) converg către o încetinire pozitivă după saltul excepțional din T3.</p>

<figure>
  {svg_fig4}
  <figcaption><strong>Figura 4.</strong> Traiectoria prognozată <code>2026-Q4</code> – <code>2028-Q4</code>, benzi BVAR <code>P10–P90</code> și scenarii condiționate EA20.</figcaption>
</figure>

<figure>
  {svg_fig5}
  <figcaption><strong>Figura 5.</strong> Riscurile asimetrice <em>Growth-at-Risk</em> (stânga) și descompunerea reconciliată MinT a utilizărilor PIB pentru <code>2026-Q4</code> (dreapta).</figcaption>
</figure>

<p>Tabelul 6 sintetizează traiectoria completă până la <code>2028-Q4</code> și creșterile medii anuale. Deși media anuală a anului <strong>2026</strong> rămâne ușor negativă (<strong><code>-0,20%</code></strong>) ca urmare a efectului de bază din <code>2025-Q4</code> (<code>-1,5%</code>) și <code>2026-Q1</code> (<code>-0,3%</code>), revenirea din a doua jumătate a anului generează un <strong>carry-over statistic pozitiv de <code>+1,39 pp</code></strong> la intrarea în 2027, susținând o creștere anuală de <strong><code>+3,11%</code> în 2027</strong> (<code>+1,28%</code> în scenariul advers EA20; <code>+3,84%</code> în scenariul favorabil) și <strong><code>+2,59%</code> în 2028</strong>. Analiza <em>Growth-at-Risk</em> indică o asimetrie ușoară de scădere (<code>P05 = -3,39%</code>, <code>P50 = +0,56%</code>, <code>P90 = +3,06%</code>) și o probabilitate de contracție de <code>38,6%</code>, în timp ce reconcilierea MinT atribuie creșterea din <code>2026-Q4</code> investițiilor FBCF (<code>+0,95 pp</code>) și consumului privat (<code>+0,41 pp</code>), parțial contrabalansate de importuri (<code>-0,87 pp</code>) și consum guvernamental (<code>-0,26 pp</code>).</p>

<table>
  <caption>Tabelul 6. Traiectoria de prognoză trimestrială (% QoQ SCA) și sinteză anuală (2025–2028).</caption>
  <thead>
    <tr><th>Trimestru</th><th class="num">Ensemble Final</th><th class="num">BVAR Necond.</th><th class="num">Bandă BVAR P10–P90</th><th class="num">Advers EA20</th><th class="num">Favorabil EA20</th><th class="num">AR(1) Bench.</th></tr>
  </thead>
  <tbody>
    {''.join(t6_rows)}
    <tr><td><strong>Anual 2026 / 2027 / 2028</strong></td>
        <td class="num"><strong>{_fmt_ro(ann_ens['annual_growth_pct']['2026'],2)}% / {_fmt_ro(ann_ens['annual_growth_pct']['2027'],2)}% / {_fmt_ro(ann_ens['annual_growth_pct']['2028'],2)}%</strong></td>
        <td class="num">{_fmt_ro(ann_bvar['annual_growth_pct']['2026'],2)}% / {_fmt_ro(ann_bvar['annual_growth_pct']['2027'],2)}% / {_fmt_ro(ann_bvar['annual_growth_pct']['2028'],2)}%</td>
        <td class="num">Carry-Over 2027: <strong>{_fmt_ro(ann_ens['carry_over_into_2027_pp'],2,sign=True)} pp</strong></td>
        <td class="num">2027: {_fmt_ro(ann_adv['annual_growth_pct']['2027'],2)}%</td>
        <td class="num">2027: {_fmt_ro(ann_fav['annual_growth_pct']['2027'],2)}%</td>
        <td class="num">2027: {_fmt_ro(ann_ar1['annual_growth_pct']['2027'],2)}%</td></tr>
  </tbody>
</table>

<h2>8. Operaționalizare, Concluzii și Direcții Viitoare</h2>
<p>Sistemul a fost operaționalizat în versiunea <code>v6.0.0</code> printr-un orchestrator unic (<code>src/run_production_pipeline.py</code>, timp de execuție <code>2,14s</code>), dotat cu detecție automată a etapei calendaristice, logare bitemporală non-distructivă în SQLite (<code>forecast_runs</code>, <code>forecast_values</code>, <code>expert_overlays_audit</code>), monitorizare de drift pe ultimii 8 trimestre Ex-COVID (status curent <code>HEALTHY</code>), suită de teste automate (<code>4/4 OK</code>) și dashboard executiv HTML/SVG offline.</p>
<p>Direcțiile viitoare de cercetare includ: (i) integrarea automată a seriilor zilnice OPCOM/BNR prin regresie <em>sg-LASSO-MIDAS</em> nativă; (ii) evaluarea comparativă duală pe vintage-uri reale INS Semnal (<code>T+45z</code>) vs. Definitiv (<code>T+2Y</code>) pe măsură ce baza bitemporală acumulează noi descărcări; și (iii) calibrarea dinamică a densităților BVAR prin <em>conformal prediction</em> sau combinare log-liniară de densități (<em>density pooling</em>) între BVAR și Growth-at-Risk.</p>

<h2>Bibliografie</h2>
<ol class="ref-list">
  <li>Adrian, T., Boyarchenko, N., &amp; Giannone, D. (2019). Vulnerable Growth. <em>American Economic Review</em>, 109(4), 1263–1289.</li>
  <li>Babii, A., Ghysels, E., &amp; Striaukas, J. (2022). Machine Learning Time Series Regressions with an Application to Nowcasting. <em>Journal of Business &amp; Economic Statistics</em>, 40(3), 1094–1106.</li>
  <li>Bańbura, M., &amp; Modugno, M. (2014). Maximum Likelihood Estimation of Factor Models on Datasets with Arbitrary Pattern of Missing Data. <em>Journal of Applied Econometrics</em>, 29(1), 133–160.</li>
  <li>Bok, B., Caratelli, D., Giannone, D., Sbordone, A. M., &amp; Tambalotti, A. (2018). Macroeconomic Nowcasting and Forecasting with Big Data. <em>Annual Review of Economics</em>, 10, 615–643.</li>
  <li>Chernozhukov, V., Fernández-Val, I., &amp; Galichon, A. (2010). Quantile and Probability Curves without Crossing. <em>Econometrica</em>, 78(3), 1093–1125.</li>
  <li>Clark, T. E., &amp; West, K. D. (2007). Approximately Normal Tests for Equal Predictive Accuracy in Nested Models. <em>Journal of Econometrics</em>, 138(1), 291–311.</li>
  <li>Diebold, F. X., &amp; Mariano, R. S. (1995). Comparing Predictive Accuracy. <em>Journal of Business &amp; Economic Statistics</em>, 13(3), 253–263.</li>
  <li>Foroni, C., Marcellino, M., &amp; Schumacher, C. (2015). Unrestricted Mixed Data Sampling (MIDAS): MIDAS Regressions with Unrestricted Lag Polynomials. <em>Journal of the Royal Statistical Society Series A</em>, 178(1), 57–82.</li>
  <li>Ghysels, E., Santa-Clara, P., &amp; Valkanov, R. (2004). The MIDAS Touch: Mixed Data Sampling Regression Models. <em>CIRANO Working Paper</em>.</li>
  <li>Giannone, D., Lenza, M., &amp; Primiceri, G. E. (2015). Prior Selection for Vector Autoregressions. <em>Review of Economics and Statistics</em>, 97(2), 436–451.</li>
  <li>Giannone, D., Reichlin, L., &amp; Small, D. (2008). Nowcasting: The Real-Time Informational Content of Macroeconomic Data. <em>Journal of Monetary Economics</em>, 55(4), 665–676.</li>
  <li>Gneiting, T., &amp; Raftery, A. E. (2007). Strictly Proper Scoring Rules, Prediction, and Estimation. <em>Journal of the American Statistical Association</em>, 102(477), 359–378.</li>
  <li>Hansen, P. R., Lunde, A., &amp; Nason, J. M. (2011). The Model Confidence Set. <em>Econometrica</em>, 79(2), 453–497.</li>
  <li>Harvey, D., Leybourne, S., &amp; Newbold, P. (1997). Testing the Equality of Prediction Mean Squared Errors. <em>International Journal of Forecasting</em>, 13(2), 281–291.</li>
  <li>Kupiec, P. H. (1995). Techniques for Verifying the Accuracy of Risk Measurement Models. <em>The Journal of Derivatives</em>, 3(2), 73–84.</li>
  <li>Lenza, M., &amp; Primiceri, G. E. (2022). How to Estimate a Vector Autoregression after March 2020. <em>Journal of Applied Econometrics</em>, 37(4), 688–699.</li>
  <li>Stock, J. H., &amp; Watson, M. W. (2002). Forecasting Using Principal Components from a Large Number of Predictors. <em>Journal of the American Statistical Association</em>, 97(460), 1167–1179.</li>
  <li>Timmermann, A. (2006). Forecast Combinations. In <em>Handbook of Economic Forecasting</em> (Vol. 1, pp. 135–196). Elsevier.</li>
  <li>Wickramasuriya, S. L., Athanasopoulos, G., &amp; Hyndman, R. J. (2019). Optimal Forecast Reconciliation for Hierarchical and Grouped Time Series Through Trace Minimization. <em>Journal of the American Statistical Association</em>, 114(526), 804–819.</li>
  <li>Zou, H., &amp; Hastie, T. (2005). Regularization and Variable Selection via the Elastic Net. <em>Journal of the Royal Statistical Society Series B</em>, 67(2), 301–320.</li>
</ol>

</body>
</html>
"""
    out_html.parent.mkdir(parents=True, exist_ok=True)
    out_html.write_text(html_doc, encoding="utf-8")
    return out_html


if __name__ == "__main__":
    p = build_paper_html()
    print(f"Research paper HTML written to {p} ({p.stat().st_size} bytes)")
