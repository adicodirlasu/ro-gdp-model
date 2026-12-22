"""Build the bilingual (RO/EN) interactive GitHub Pages website for the Romania GDP Model (RO-GDP / INS).

Mirrors the visual design, layout, strict CSP, and Plotly.js interactive architecture of
adicodirlasu/ro-inflation-model, reading verified outputs from Phases 3, 5, and 6.
"""

from __future__ import annotations

import html
import json
import shutil
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

ROOT_DIR = Path(__file__).resolve().parents[1]
SITE_DIR = ROOT_DIR / "site"
ASSETS_SRC = ROOT_DIR / "assets" / "plotly.min.js"
PROD_REPORT = ROOT_DIR / "outputs" / "production" / "latest_forecast_report.json"
PROD_CSV = ROOT_DIR / "outputs" / "production" / "latest_forecast_table.csv"
PROD_MD = ROOT_DIR / "outputs" / "production" / "buletin_lunar_prognoza_pib.md"
PROD_DASH = ROOT_DIR / "outputs" / "production" / "dashboard_pib_romania.html"
P5_SUMMARY = ROOT_DIR / "outputs" / "phase5_backtest_summary.json"
P5_METRICS = ROOT_DIR / "outputs" / "phase5_metrics_table.csv"
P3_EDA = ROOT_DIR / "outputs" / "phase3_eda_diagnostics.json"
CHARTS_DIR = ROOT_DIR / "outputs" / "presentation" / "charts"
PAPER_PDF = ROOT_DIR / "research_paper_pib_romania.pdf"
PPTX_FILE = ROOT_DIR / "prezentare_model_pib_romania.pptx"

EXPENDITURE_SHARES_2025 = {
    "RO_HH_CONS_QOQ": 0.6014,
    "RO_GOV_CONS_QOQ": 0.1747,
    "RO_GFCF_QOQ": 0.2517,
    "RO_EXP_QOQ": 0.3520,
    "RO_IMP_QOQ": -0.4026,
}

STYLE_CSS = """:root {
  --navy: #0B1F33;
  --navy-mid: #143554;
  --blue: #1E5B88;
  --green: #2E7D32;
  --red: #C62828;
  --gold: #C59B27;
  --bg: #F4F7FA;
  --card: #FFFFFF;
  --border: #DCE3EC;
  --text: #1E293B;
  --muted: #64748B;
}
* { box-sizing: border-box; }
html { scroll-behavior: smooth; }
body {
  margin: 0; padding: 0; background: var(--bg); color: var(--text);
  font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Inter, sans-serif;
  line-height: 1.5;
}
body.lang-ro .en { display: none !important; }
body.lang-en .ro { display: none !important; }

nav.topbar {
  position: sticky; top: 0; z-index: 100;
  background: rgba(11, 31, 51, 0.97); backdrop-filter: blur(8px);
  border-bottom: 2px solid var(--gold);
  padding: 0 24px;
}
.topbar-inner {
  max-width: 1380px; margin: 0 auto;
  display: flex; align-items: center; justify-content: space-between; gap: 14px; min-height: 58px; flex-wrap: wrap;
}
.brand {
  color: #FFFFFF; font-weight: 800; font-size: 16px; text-decoration: none; letter-spacing: -0.2px;
  display: flex; align-items: center; gap: 8px;
}
.brand span.tag {
  background: var(--gold); color: var(--navy); font-size: 11px; padding: 2px 7px; border-radius: 4px; font-weight: 800;
}
.nav-links { display: flex; gap: 16px; flex-wrap: wrap; align-items: center; }
.nav-links a {
  color: #CBD5E1; text-decoration: none; font-size: 13px; font-weight: 600; transition: color 0.15s;
}
.nav-links a:hover { color: #FFFFFF; }
.nav-links a.gh-btn {
  background: rgba(255,255,255,0.12); border: 1px solid rgba(255,255,255,0.28);
  color: #FFFFFF; padding: 6px 12px; border-radius: 6px;
}
.lang-switch {
  display: inline-flex; background: rgba(255,255,255,0.10); border: 1px solid rgba(255,255,255,0.26);
  border-radius: 999px; padding: 2px; gap: 2px;
}
.lang-btn {
  background: transparent; color: #CBD5E1; border: none; border-radius: 999px;
  padding: 4px 10px; font-size: 11.5px; font-weight: 800; cursor: pointer; transition: all 0.15s;
}
.lang-btn.active { background: var(--gold); color: var(--navy); }

.hero {
  background: linear-gradient(145deg, #09192B 0%, #0F2942 55%, #184A73 100%);
  color: #FFFFFF; padding: 48px 24px 44px; border-bottom: 1px solid #1E3A5F;
}
.hero-inner { max-width: 1380px; margin: 0 auto; }
.hero-badges { display: flex; flex-wrap: wrap; gap: 8px; margin-bottom: 14px; }
.hbadge {
  background: rgba(255,255,255,0.10); border: 1px solid rgba(255,255,255,0.24);
  color: #F8FAFC; padding: 4px 11px; border-radius: 999px; font-size: 11.5px; font-weight: 600;
}
.hbadge.ok { background: rgba(46,125,50,0.30); border-color: #66BB6A; }
.hbadge.gold { border-color: var(--gold); color: #FDE68A; }
.hero h1 { margin: 0 0 12px; font-size: clamp(26px, 3.2vw, 38px); line-height: 1.18; font-weight: 800; }
.hero p.lead { margin: 0 0 22px; max-width: 960px; font-size: 15.5px; color: #CBD5E1; }
.cta-row { display: flex; gap: 12px; flex-wrap: wrap; margin-bottom: 28px; }
.cta {
  display: inline-block; padding: 11px 18px; border-radius: 8px; font-size: 13.5px; font-weight: 700;
  text-decoration: none; transition: transform 0.12s ease, opacity 0.12s ease; cursor: pointer; border: none;
}
.cta:hover { transform: translateY(-1px); opacity: 0.94; }
.cta.primary { background: var(--gold); color: var(--navy); }
.cta.secondary { background: #1E5B88; color: #FFFFFF; border: 1px solid rgba(255,255,255,0.22); }
.cta.outline { background: rgba(255,255,255,0.08); color: #FFFFFF; border: 1px solid rgba(255,255,255,0.28); }
.kpi-hero-grid {
  display: grid; grid-template-columns: repeat(auto-fit, minmax(250px, 1fr)); gap: 14px;
}
.kpi-hero-card {
  background: rgba(255,255,255,0.07); border: 1px solid rgba(255,255,255,0.16);
  border-top: 3px solid var(--gold); border-radius: 10px; padding: 14px 16px;
}
.kpi-hero-card.sky { border-top-color: #38BDF8; }
.kpi-hero-card.red { border-top-color: #EF4444; }
.kpi-hero-card.green { border-top-color: #66BB6A; }
.kpi-hero-card .lbl { font-size: 11.5px; text-transform: uppercase; letter-spacing: 0.4px; color: #CBD5E1; font-weight: 600; }
.kpi-hero-card .val { font-size: 21px; font-weight: 800; color: #FFFFFF; margin: 4px 0; }
.kpi-hero-card .sub { font-size: 12px; color: #E2E8F0; }

.container { max-width: 1380px; margin: 0 auto; padding: 34px 24px; }
section.sec { padding-top: 10px; margin-bottom: 34px; }
.sec-title { font-size: 22px; color: var(--navy); margin: 0 0 6px; font-weight: 800; }
.sec-sub { font-size: 14px; color: var(--muted); margin: 0 0 18px; }
.panel {
  background: var(--card); border: 1px solid var(--border); border-radius: 12px;
  padding: 18px 20px; margin-bottom: 18px; box-shadow: 0 1px 4px rgba(11,31,51,0.05);
}
.panel h3 { margin: 0 0 10px; font-size: 16px; color: var(--navy); }
.tab-bar {
  display: flex; flex-wrap: wrap; gap: 6px; margin-bottom: 16px;
  border-bottom: 2px solid var(--border); padding-bottom: 8px;
}
.tab-btn {
  background: #FFFFFF; border: 1px solid var(--border); border-radius: 8px;
  padding: 9px 15px; font-size: 13px; font-weight: 700; color: var(--muted);
  cursor: pointer; transition: all 0.15s;
}
.tab-btn:hover { color: var(--navy); border-color: var(--blue); }
.tab-btn.active { background: var(--navy); color: #FFFFFF; border-color: var(--navy); }
.tab-pane { display: none; }
.tab-pane.active { display: block; }
.grid-2 { display: grid; grid-template-columns: repeat(auto-fit, minmax(490px, 1fr)); gap: 16px; }
@media (max-width: 640px) { .grid-2 { grid-template-columns: 1fr; } }
.controls {
  display: flex; flex-wrap: wrap; align-items: center; gap: 14px;
  background: #F8FAFC; border: 1px solid var(--border); border-radius: 8px;
  padding: 11px 14px; margin-bottom: 14px;
}
.controls label { font-size: 13px; font-weight: 700; color: var(--navy); }
select {
  padding: 7px 11px; border-radius: 6px; border: 1px solid #CBD5E1; font-size: 13px; background: #FFF;
}
.table-wrap { overflow-x: auto; }
table { width: 100%; border-collapse: collapse; font-size: 12.2px; }
th, td { padding: 8px 9px; border-bottom: 1px solid var(--border); text-align: right; white-space: nowrap; }
th { background: #F1F5F9; color: var(--navy); font-weight: 700; }
th:first-child, td:first-child { text-align: left; }
tr:hover td { background: #F8FAFC; }
tr.row-annual td { background: #EFF6FF; font-weight: 700; color: var(--navy); border-top: 2px solid #93C5FD; }
.pill-pass {
  display: inline-block; background: #DCFCE7; color: #166534; border: 1px solid #86EFAC;
  border-radius: 999px; padding: 2px 8px; font-size: 11px; font-weight: 700;
}
.pill-warn {
  display: inline-block; background: #FEE2E2; color: #991B1B; border: 1px solid #FCA5A5;
  border-radius: 999px; padding: 2px 8px; font-size: 11px; font-weight: 700;
}

.sim-grid { display: grid; grid-template-columns: 360px 1fr; gap: 18px; align-items: start; }
@media (max-width: 960px) { .sim-grid { grid-template-columns: 1fr; } }
.slider-group { margin-bottom: 14px; }
.slider-head { display: flex; justify-content: space-between; font-size: 12.5px; font-weight: 700; margin-bottom: 4px; color: var(--navy); }
input[type="range"] { width: 100%; accent-color: var(--blue); }
.sim-divider { border: none; border-top: 1px solid var(--border); margin: 14px 0; }
.sim-summary { font-size: 13px; line-height: 1.65; }
.sim-kpi-row { display: grid; grid-template-columns: repeat(3, 1fr); gap: 8px; margin-top: 10px; }
.sim-kpi { background: #F8FAFC; border: 1px solid var(--border); border-radius: 8px; padding: 8px; text-align: center; }
.sim-kpi .sk-lbl { font-size: 10.5px; color: var(--muted); font-weight: 700; text-transform: uppercase; }
.sim-kpi .sk-val { font-size: 16px; color: var(--navy); font-weight: 800; }
.btn {
  background: var(--navy); color: #FFF; border: none; border-radius: 6px;
  padding: 8px 12px; font-size: 12.5px; font-weight: 600; cursor: pointer; margin: 4px 6px 4px 0;
}
.btn.green { background: var(--green); }
.btn.red { background: var(--red); }
.btn.gold { background: var(--gold); color: var(--navy); }

.arch-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(300px, 1fr)); gap: 16px; margin-bottom: 18px; }
.arch-card {
  background: #FFFFFF; border: 1px solid var(--border); border-left: 4px solid var(--blue);
  border-radius: 10px; padding: 15px 17px;
}
.arch-card.gold { border-left-color: var(--gold); }
.arch-card.green { border-left-color: var(--green); }
.arch-card h4 { margin: 0 0 8px; color: var(--navy); font-size: 15px; }
.arch-card ul { margin: 0; padding-left: 18px; font-size: 13px; color: #334155; }
.arch-card li { margin-bottom: 5px; }
.eq-card {
  background: #F8FAFC; border: 1px solid var(--border); border-radius: 8px;
  padding: 12px 14px; font-family: "SFMono-Regular", Menlo, Consolas, monospace;
  font-size: 12px; color: var(--navy); line-height: 1.7; overflow-x: auto;
}
.dl-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(260px, 1fr)); gap: 14px; }
.dl-card {
  background: #FFFFFF; border: 1px solid var(--border); border-top: 4px solid var(--blue);
  border-radius: 10px; padding: 16px; display: flex; flex-direction: column; justify-content: space-between; gap: 10px;
}
.dl-card.navy { border-top-color: #0F2942; }
.dl-card.gold { border-top-color: #C59B27; }
.dl-card.green { border-top-color: #2E7D32; }
.dl-card h4 { margin: 0; font-size: 14.5px; color: var(--navy); }
.dl-card p { margin: 0; font-size: 12.5px; color: var(--muted); }
.dl-link {
  display: inline-block; text-align: center; background: var(--navy); color: #FFFFFF;
  text-decoration: none; padding: 8px 12px; border-radius: 6px; font-size: 12.5px; font-weight: 700;
}
.dl-link:hover { background: var(--blue); }
.bib-header { display: flex; justify-content: space-between; align-items: center; gap: 10px; margin-bottom: 8px; flex-wrap: wrap; }
.bib-header h3 { margin: 0; }
.bib-box {
  background: #0F2942; color: #E2E8F0; padding: 14px 16px; border-radius: 8px;
  font-family: "SFMono-Regular", Menlo, Consolas, monospace; font-size: 12px; overflow-x: auto; margin: 0;
}
.copy-status { font-size: 12px; color: var(--green); font-weight: 600; display: inline-block; margin-top: 6px; }
.panel-spaced { margin-top: 18px; }
.preview-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(360px, 1fr)); gap: 16px; margin-top: 14px; }
.preview-img { width: 100%; height: auto; border-radius: 8px; border: 1px solid var(--border); display: block; }
footer {
  background: var(--navy); color: #CBD5E1; padding: 26px 24px; text-align: center; font-size: 12.5px;
  border-top: 3px solid var(--gold);
}
footer a { color: #FDE68A; text-decoration: none; font-weight: 600; }
footer a:hover { text-decoration: underline; }
"""

APP_JS = """(function () {
  "use strict";

  const SCEN_LABELS = {
    ro: { baseline: "Baseline (Ensemble Producție)", adverse_ea20: "Scenariu Advers EA20", favorable_ea20: "Scenariu Favorabil EA20" },
    en: { baseline: "Baseline (Production Ensemble)", adverse_ea20: "Adverse EA20 Scenario", favorable_ea20: "Favorable EA20 Scenario" }
  };
  const SUB_LABELS = {
    ro: { Ex_COVID: "Ex-COVID (n=52, KPI Primar)", Post_COVID: "Post-COVID (2021–2026, n=23)", Pre_COVID: "Pre-COVID (2013–2019, n=28)", Full_Sample: "Eșantion Complet (n=55)" },
    en: { Ex_COVID: "Ex-COVID (n=52, Primary KPI)", Post_COVID: "Post-COVID (2021–2026, n=23)", Pre_COVID: "Pre-COVID (2013–2019, n=28)", Full_Sample: "Full Sample (n=55)" }
  };

  let currentLang = "ro";

  function byId(id) {
    return document.getElementById(id);
  }

  function renderPlot(divId, figObj) {
    if (!figObj || typeof Plotly === "undefined") {
      return;
    }
    const target = byId(divId);
    if (!target) {
      return;
    }
    Plotly.react(target, figObj.data, figObj.layout, { responsive: true, displaylogo: false });
  }

  function syncDropdownLabels(lang) {
    const fanSel = byId("fanScenSelect");
    if (fanSel) {
      Array.from(fanSel.options).forEach(function (opt) {
        if (SCEN_LABELS[lang][opt.value]) {
          opt.textContent = SCEN_LABELS[lang][opt.value];
        }
      });
    }
    const subSel = byId("oosSubSelect");
    if (subSel) {
      Array.from(subSel.options).forEach(function (opt) {
        if (SUB_LABELS[lang][opt.value]) {
          opt.textContent = SUB_LABELS[lang][opt.value];
        }
      });
    }
  }

  function syncBibtex(lang) {
    const bibEl = byId("bibText");
    if (!bibEl) return;
    const titleLine = lang === "en"
      ? "  title       = {Hybrid Bitemporal Nowcasting and Multi-Horizon Forecasting of Romania GDP},"
      : "  title       = {Nowcasting și Prognoza Multi-Orizont a PIB-ului României într-un Sistem Hibrid Bitemporal},";
    bibEl.textContent = [
      "@techreport{codirlasu2026rogdp,",
      "  author      = {Codirlașu, Adrian},",
      titleLine,
      "  year        = {2026},",
      "  url         = {https://adicodirlasu.github.io/ro-gdp-model/},",
      "  note        = {Block-DFM, U-MIDAS, Bridge MinT, BVAR GLP Lenza-Primiceri, ElasticNet & Growth-at-Risk}",
      "}"
    ].join("\\n");
  }

  function getActiveTabId() {
    const activeBtn = document.querySelector("#dashTabs button.active");
    return activeBtn ? activeBtn.getAttribute("data-tab") : "t-scen";
  }

  function renderActiveTab(tabId) {
    const pane = byId(tabId);
    if (!pane) return;
    const pack = CHARTS_BY_LANG[currentLang] || CHARTS_BY_LANG.ro;
    if (tabId === "t-scen") {
      renderPlot("fig_scen_qoq", pack.static.fig_scen_qoq);
      renderPlot("fig_annual_growth", pack.static.fig_annual_growth);
      renderPlot("fig_t0_models", pack.static.fig_t0_models);
      renderPlot("fig_level_idx", pack.static.fig_level_idx);
    } else if (tabId === "t-fan") {
      const sc = byId("fanScenSelect").value;
      renderPlot("fig_fan_bvar", pack.fan[sc]);
      renderPlot("fig_gar_quantiles", pack.static.fig_gar_quantiles);
      renderPlot("fig_prob_calib", pack.static.fig_prob_calib);
    } else if (tabId === "t-decomp") {
      renderPlot("fig_mint_contrib", pack.static.fig_mint_contrib);
      renderPlot("fig_news_waterfall", pack.static.fig_news_waterfall);
      renderPlot("fig_ens_weights", pack.static.fig_ens_weights);
    } else if (tabId === "t-val") {
      const sp = byId("oosSubSelect").value;
      renderPlot("fig_oos_rmse", pack.oos[sp].rmse);
      renderPlot("fig_oos_rel", pack.oos[sp].rel_ar1);
      renderPlot("fig_drift_monitor", pack.static.fig_drift_monitor);
    } else if (tabId === "t-data") {
      renderPlot("fig_top_predictors", pack.static.fig_top_predictors);
      renderPlot("fig_sa_diag", pack.static.fig_sa_diag);
    }
    if (typeof Plotly !== "undefined") {
      pane.querySelectorAll(".js-plotly-plot").forEach(function (el) {
        Plotly.Plots.resize(el);
      });
    }
  }

  function computeAnnualFromPath(histLevels, qoqPath) {
    const levels = Object.assign({}, histLevels);
    const qs = Object.keys(qoqPath).sort();
    let prevQ = "2026-Q3";
    qs.forEach(function (q) {
      const prevLvl = levels[prevQ];
      levels[q] = prevLvl * (1.0 + qoqPath[q] / 100.0);
      prevQ = q;
    });
    function avgYr(yr) {
      const keys = [yr + "-Q1", yr + "-Q2", yr + "-Q3", yr + "-Q4"];
      let s = 0;
      for (let i = 0; i < keys.length; i++) {
        if (typeof levels[keys[i]] !== "number") return null;
        s += levels[keys[i]];
      }
      return s / 4.0;
    }
    const a25 = avgYr(2025), a26 = avgYr(2026), a27 = avgYr(2027), a28 = avgYr(2028);
    return {
      y2026: (a26 / a25 - 1.0) * 100.0,
      y2027: (a27 / a26 - 1.0) * 100.0,
      y2028: (a28 / a27 - 1.0) * 100.0,
      carry2027: (levels["2026-Q4"] / a26 - 1.0) * 100.0
    };
  }

  function updateSimulator() {
    if (typeof SIM_DATA === "undefined" || typeof Plotly === "undefined") return;
    const en = currentLang === "en";
    const dEa = parseFloat(byId("slEa20").value);
    const dRobor = parseFloat(byId("slRobor").value);
    const dOverlay = parseFloat(byId("slOverlay").value);
    const dAgri = parseFloat(byId("slAgri").value);

    byId("valEa20").textContent = (dEa >= 0 ? "+" : "") + dEa.toFixed(1) + " pp";
    byId("valRobor").textContent = (dRobor >= 0 ? "+" : "") + dRobor.toFixed(0) + " bps";
    byId("valOverlay").textContent = (dOverlay >= 0 ? "+" : "") + dOverlay.toFixed(2) + " pp";
    byId("valAgri").textContent = (dAgri >= 0 ? "+" : "") + dAgri.toFixed(1) + " pp";

    const periods = SIM_DATA.forecast_quarters;
    const baseQoQ = SIM_DATA.baseline_qoq;
    const simQoQ = [];
    const simMap = {};
    for (let i = 0; i < periods.length; i++) {
      const q = periods[i];
      const eaImp = dEa * SIM_DATA.ea20_weights[i];
      const rbImp = (dRobor / 100.0) * SIM_DATA.robor_weights[i];
      const ovImp = i <= 3 ? dOverlay : 0.0;
      const agImp = q.endsWith("-Q3") ? dAgri : 0.0;
      const val = Number((baseQoQ[i] + eaImp + rbImp + ovImp + agImp).toFixed(4));
      simQoQ.push(val);
      simMap[q] = val;
    }

    const annBase = computeAnnualFromPath(SIM_DATA.hist_levels, SIM_DATA.baseline_map);
    const annSim = computeAnnualFromPath(SIM_DATA.hist_levels, simMap);

    const kpiBox = byId("simKpiRow");
    if (kpiBox) {
      kpiBox.replaceChildren();
      [
        [en ? "GDP 2026" : "PIB 2026", annSim.y2026.toFixed(2) + "%", (annSim.y2026 - annBase.y2026 >= 0 ? "+" : "") + (annSim.y2026 - annBase.y2026).toFixed(2) + " pp"],
        [en ? "GDP 2027" : "PIB 2027", annSim.y2027.toFixed(2) + "%", (annSim.y2027 - annBase.y2027 >= 0 ? "+" : "") + (annSim.y2027 - annBase.y2027).toFixed(2) + " pp"],
        [en ? "Carry-Over 2027" : "Carry-Over 2027", (annSim.carry2027 >= 0 ? "+" : "") + annSim.carry2027.toFixed(2) + " pp", (en ? "2028: " : "2028: ") + annSim.y2028.toFixed(2) + "%"]
      ].forEach(function (item) {
        const card = document.createElement("div");
        card.className = "sim-kpi";
        const lbl = document.createElement("div");
        lbl.className = "sk-lbl";
        lbl.textContent = item[0];
        const val = document.createElement("div");
        val.className = "sk-val";
        val.textContent = item[1];
        const sub = document.createElement("div");
        sub.style.fontSize = "11px";
        sub.style.color = "#64748B";
        sub.textContent = item[2];
        card.appendChild(lbl);
        card.appendChild(val);
        card.appendChild(sub);
        kpiBox.appendChild(card);
      });
    }

    const traces = [
      {
        x: periods,
        y: SIM_DATA.p90,
        mode: "lines",
        line: { width: 0 },
        showlegend: false,
        hoverinfo: "skip"
      },
      {
        x: periods,
        y: SIM_DATA.p10,
        mode: "lines",
        fill: "tonexty",
        fillcolor: "rgba(30, 91, 136, 0.14)",
        line: { width: 0 },
        name: en ? "BVAR P10–P90 Band" : "Bandă BVAR P10–P90"
      },
      {
        x: periods,
        y: baseQoQ,
        mode: "lines+markers",
        line: { color: "#0B1F33", width: 2.5, dash: "dash" },
        marker: { size: 6 },
        name: en ? "Baseline (Ensemble Pure)" : "Baseline (Ensemble Pur)"
      },
      {
        x: periods,
        y: simQoQ,
        mode: "lines+markers",
        line: { color: "#C59B27", width: 3.2 },
        marker: { size: 7, color: "#C59B27" },
        name: en ? "Simulated Scenario" : "Scenariu Simulat"
      }
    ];
    const layout = {
      title: { text: en ? "Simulated Quarterly GDP Growth (% QoQ SCA)" : "Simulare Creștere Trimestrială PIB (% QoQ SCA)", font: { size: 15, color: "#0B1F33" } },
      xaxis: { title: "" },
      yaxis: { title: "% QoQ", zeroline: true, zerolinecolor: "#475569" },
      template: "plotly_white",
      legend: { orientation: "h", y: -0.18 },
      margin: { l: 55, r: 24, t: 48, b: 64 },
      height: 410
    };
    Plotly.react(byId("fig_simulator"), traces, layout, { responsive: true, displaylogo: false });
  }

  function setLanguage(lang) {
    currentLang = lang === "en" ? "en" : "ro";
    document.body.classList.remove("lang-ro", "lang-en");
    document.body.classList.add("lang-" + currentLang);
    byId("btnLangRo").classList.toggle("active", currentLang === "ro");
    byId("btnLangEn").classList.toggle("active", currentLang === "en");
    syncDropdownLabels(currentLang);
    syncBibtex(currentLang);
    renderActiveTab(getActiveTabId());
    updateSimulator();
  }

  function init() {
    byId("btnLangRo").addEventListener("click", function () { setLanguage("ro"); });
    byId("btnLangEn").addEventListener("click", function () { setLanguage("en"); });

    document.querySelectorAll("#dashTabs .tab-btn").forEach(function (btn) {
      btn.addEventListener("click", function () {
        const tabId = btn.getAttribute("data-tab");
        document.querySelectorAll("#dashTabs .tab-btn").forEach(function (b) { b.classList.remove("active"); });
        document.querySelectorAll(".tab-pane").forEach(function (p) { p.classList.remove("active"); });
        btn.classList.add("active");
        const target = byId(tabId);
        if (target) target.classList.add("active");
        renderActiveTab(tabId);
      });
    });

    byId("fanScenSelect").addEventListener("change", function () { renderActiveTab("t-fan"); });
    byId("oosSubSelect").addEventListener("change", function () { renderActiveTab("t-val"); });

    ["slEa20", "slRobor", "slOverlay", "slAgri"].forEach(function (id) {
      byId(id).addEventListener("input", updateSimulator);
    });

    byId("btnPresetBase").addEventListener("click", function () {
      byId("slEa20").value = "0"; byId("slRobor").value = "0"; byId("slOverlay").value = "0"; byId("slAgri").value = "0";
      updateSimulator();
    });
    byId("btnPresetAdverse").addEventListener("click", function () {
      byId("slEa20").value = "-0.8"; byId("slRobor").value = "100"; byId("slOverlay").value = "-0.2"; byId("slAgri").value = "-0.5";
      updateSimulator();
    });
    byId("btnPresetStimulus").addEventListener("click", function () {
      byId("slEa20").value = "0.5"; byId("slRobor").value = "-75"; byId("slOverlay").value = "0.25"; byId("slAgri").value = "0.2";
      updateSimulator();
    });
    byId("btnPresetDrought").addEventListener("click", function () {
      byId("slEa20").value = "0"; byId("slRobor").value = "0"; byId("slOverlay").value = "0"; byId("slAgri").value = "-1.2";
      updateSimulator();
    });

    const copyBtn = byId("btnCopyBib");
    if (copyBtn) {
      copyBtn.addEventListener("click", function () {
        const text = byId("bibText").textContent;
        const st = byId("copyStatus");
        if (navigator.clipboard && navigator.clipboard.writeText) {
          navigator.clipboard.writeText(text).then(function () {
            st.textContent = currentLang === "en" ? "Copied to clipboard." : "Copiat în clipboard.";
          }).catch(function () {
            st.textContent = currentLang === "en" ? "Select text manually." : "Selectați textul manual.";
          });
        }
      });
    }

    syncDropdownLabels(currentLang);
    syncBibtex(currentLang);
    renderActiveTab("t-scen");
    updateSimulator();
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }
})();
"""


def _esc(val: Any) -> str:
    return html.escape(str(val), quote=True)


def _fmt(val: Any, digits: int = 2, sign: bool = False) -> str:
    if val is None or (isinstance(val, float) and not np.isfinite(val)):
        return "—"
    v = float(val)
    return f"{v:+.{digits}f}" if sign else f"{v:.{digits}f}"


def _build_level_index(hist_qoq: dict[str, float], fc_qoq: dict[str, float], base_q: str = "2024-Q1") -> dict[str, float]:
    combined = dict(hist_qoq)
    combined.update(fc_qoq)
    qs = sorted(q for q in combined.keys() if q >= base_q)
    levels: dict[str, float] = {}
    cur = 100.0
    for q in qs:
        if q == base_q:
            levels[q] = 100.0
        else:
            cur = cur * (1.0 + float(combined[q]) / 100.0)
            levels[q] = round(cur, 3)
    return levels


def _build_charts_payload(
    prod: dict[str, Any],
    p5_sum: dict[str, Any],
    p5_met: pd.DataFrame,
    p3_eda: dict[str, Any],
) -> tuple[dict[str, Any], dict[str, Any]]:
    t0_q = prod["context"]["forecast_quarter"]
    hist = prod["historical_tail_qoq"]
    hist_qs = sorted(q for q in hist.keys() if q >= "2024-Q1")
    fc_table = prod["forecast_table"]
    fc_qs = [r["quarter"] for r in fc_table]
    anchor_q = hist_qs[-1]
    anchor_v = float(hist[anchor_q])

    ens_map = {r["quarter"]: float(r["Ensemble_Final"]) for r in fc_table}
    bvar_map = {r["quarter"]: float(r["BVAR_GLP"]) for r in fc_table}
    adv_map = {r["quarter"]: float(r["Adverse_EA20"]) for r in fc_table}
    fav_map = {r["quarter"]: float(r["Favorable_EA20"]) for r in fc_table}
    ar1_map = {r["quarter"]: float(r["AR1_Benchmark"]) for r in fc_table}

    lvl_ens = _build_level_index(hist, ens_map, "2024-Q1")
    lvl_adv = _build_level_index(hist, adv_map, "2024-Q1")
    lvl_fav = _build_level_index(hist, fav_map, "2024-Q1")

    t0_preds = prod["t0_model_predictions"]
    t0_items = sorted(
        [(k, float(v)) for k, v in t0_preds.items() if k != "Ensemble_Final" and v is not None],
        key=lambda x: x[1],
    )

    gar = prod["growth_at_risk"]
    gq = gar["quantiles"]
    prob_neg_pct = round(100.0 * float(gar["prob_contraction_lt_0"]), 1)
    gar_f_oos = p5_sum["gar_oos_evaluation"]["results"]["Full_2015_2026"]
    bvar_m2_pit = p5_sum["probabilistic_evaluation"]["M2"]["Ex_COVID"]["bvar_pit"]
    bvar_pf_pit = p5_sum["probabilistic_evaluation"]["PRE_FLASH"]["Ex_COVID"]["bvar_pit"]

    mint = prod["mint_reconciliation"]
    news_steps = prod["news_decomposition"]
    news_sum = prod["news_summary"]
    weights_c = prod["ensemble_weights_causal"]
    drift_tbl = [r for r in prod["monitoring"]["drift"]["drift_table"] if r["stage"] == "PRE_FLASH"]

    # Top 12 coincident/leading (lag >= 0) predictors from Phase 3 EDA
    top_p_gdp = [r for r in p3_eda["top_30_predictors_ro_gdp_ex_covid"] if r["best_lag_q"] >= 0][:10]
    non_agri_map = {r["feature"]: r["r_ex_covid_best"] for r in p3_eda["top_30_predictors_ro_gdp_non_agri_ex_covid"]}

    # SA diagnostic sample
    sa_dict = p3_eda["seasonal_adjustment_summary"]
    sa_keys = [k for k in ["RO_MF_VENITURI_REAL", "RO_REAL_WAGE_BILL", "RO_TOURISM_NIGHTS", "RO_EXP_GOODS_REAL", "RO_IMP_GOODS_REAL", "RO_RE_TX_BUC_IF", "RO_IND_NEW_ORDERS", "RO_EMPLOYEES", "RO_MF_TVA_REAL"] if k in sa_dict and sa_dict[k].get("f_pre") is not None]

    def make_lang_pack(lang: str) -> dict[str, Any]:
        en = lang == "en"
        base_layout = {"template": "plotly_white", "margin": {"l": 55, "r": 24, "t": 46, "b": 58}}

        # 1. Trajectory QoQ
        fig_scen_qoq = {
            "data": [
                {"x": hist_qs, "y": [float(hist[q]) for q in hist_qs], "mode": "lines+markers", "name": "Realized INS" if en else "Realizat INS", "line": {"color": "#0B1F33", "width": 2.8}},
                {"x": [anchor_q] + fc_qs, "y": [anchor_v] + [ens_map[q] for q in fc_qs], "mode": "lines+markers", "name": "Ensemble Production" if en else "Ensemble Producție", "line": {"color": "#1E5B88", "width": 3.2}},
                {"x": [anchor_q] + fc_qs, "y": [anchor_v] + [fav_map[q] for q in fc_qs], "mode": "lines", "name": "Favorable EA20" if en else "Favorabil EA20", "line": {"color": "#2E7D32", "width": 2.0, "dash": "dash"}},
                {"x": [anchor_q] + fc_qs, "y": [anchor_v] + [adv_map[q] for q in fc_qs], "mode": "lines", "name": "Adverse EA20" if en else "Advers EA20", "line": {"color": "#C62828", "width": 2.0, "dash": "dash"}},
                {"x": [anchor_q] + fc_qs, "y": [anchor_v] + [bvar_map[q] for q in fc_qs], "mode": "lines", "name": "BVAR Uncond." if en else "BVAR Necond.", "line": {"color": "#C59B27", "width": 1.9, "dash": "dot"}},
                {"x": [anchor_q] + fc_qs, "y": [anchor_v] + [ar1_map[q] for q in fc_qs], "mode": "lines", "name": "AR(1) Benchmark", "line": {"color": "#64748B", "width": 1.5, "dash": "dot"}},
            ],
            "layout": {**base_layout, "margin": {"l": 55, "r": 24, "t": 46, "b": 102}, "title": {"text": "Quarterly Real GDP Growth (% QoQ SCA)" if en else "Creștere Trimestrială PIB Real (% QoQ SCA)", "font": {"size": 14.5}}, "xaxis": {"tickangle": -40, "nticks": 11}, "yaxis": {"title": "% QoQ", "zeroline": True}, "legend": {"orientation": "h", "y": -0.34, "x": 0}, "height": 420},
        }

        # 2. Annual GDP Growth comparison
        yrs = ["2025", "2026", "2027", "2028"]
        ann_ens = prod["annual_gdp"]["ensemble_final"]["annual_growth_pct"]
        ann_adv = prod["annual_gdp"]["adverse_ea20"]["annual_growth_pct"]
        ann_fav = prod["annual_gdp"]["favorable_ea20"]["annual_growth_pct"]
        ann_bvar = prod["annual_gdp"]["bvar_glp"]["annual_growth_pct"]
        all_ann = [float(ann_ens[y]) for y in yrs] + [float(ann_fav[y]) for y in yrs] + [float(ann_adv[y]) for y in yrs] + [float(ann_bvar[y]) for y in yrs]
        fig_annual_growth = {
            "data": [
                {"x": yrs, "y": [ann_ens[y] for y in yrs], "type": "bar", "name": "Ensemble Final", "marker": {"color": "#1E5B88"}, "text": [f"{ann_ens[y]:+.2f}%" for y in yrs], "textposition": "outside", "cliponaxis": False},
                {"x": yrs, "y": [ann_fav[y] for y in yrs], "type": "bar", "name": "Favorable EA20" if en else "Favorabil EA20", "marker": {"color": "#2E7D32"}},
                {"x": yrs, "y": [ann_adv[y] for y in yrs], "type": "bar", "name": "Adverse EA20" if en else "Advers EA20", "marker": {"color": "#C62828"}},
                {"x": yrs, "y": [ann_bvar[y] for y in yrs], "type": "bar", "name": "BVAR Uncond." if en else "BVAR Necond.", "marker": {"color": "#C59B27"}},
            ],
            "layout": {**base_layout, "margin": {"l": 55, "r": 24, "t": 46, "b": 84}, "barmode": "group", "title": {"text": f"Annual GDP Growth & Carry-Over 2027 (+{prod['annual_gdp']['ensemble_final']['carry_over_into_2027_pp']:.2f} pp)" if en else f"Creștere Anuală PIB & Carry-Over 2027 (+{prod['annual_gdp']['ensemble_final']['carry_over_into_2027_pp']:.2f} pp)", "font": {"size": 14.5}}, "yaxis": {"title": "% Annual", "zeroline": True, "range": [round(min(all_ann) - 0.5, 2), round(max(all_ann) + 0.65, 2)]}, "legend": {"orientation": "h", "y": -0.22, "x": 0}, "height": 420},
        }

        # 3. T0 model comparison
        t0_colors = ["#1E5B88" if k == "Ensemble_Pure" else ("#C59B27" if k.startswith("Ensemble") else ("#64748B" if "Benchmark" in k else ("#C62828" if v < 0 else "#2E7D32"))) for k, v in t0_items]
        t0_min = min(v for _, v in t0_items)
        t0_max = max(v for _, v in t0_items)
        fig_t0_models = {
            "data": [{
                "type": "bar",
                "orientation": "h",
                "y": [k for k, _ in t0_items],
                "x": [v for _, v in t0_items],
                "marker": {"color": t0_colors},
                "text": [f"{v:+.2f}%" for _, v in t0_items],
                "textposition": "outside",
                "cliponaxis": False,
            }],
            "layout": {**base_layout, "margin": {"l": 182, "r": 64, "t": 46, "b": 52}, "title": {"text": f"{t0_q} Nowcast Across All Models (% QoQ)" if en else f"Nowcast {t0_q} pe Toate Modelele (% QoQ)", "font": {"size": 14.5}}, "xaxis": {"title": "% QoQ", "zeroline": True, "range": [round(t0_min - 0.62, 2), round(t0_max + 0.55, 2)]}, "height": 420},
        }

        # 4. Real GDP Level Index (2024-Q1=100)
        lvl_qs = sorted(lvl_ens.keys())
        fig_level_idx = {
            "data": [
                {"x": lvl_qs, "y": [lvl_ens[q] for q in lvl_qs], "mode": "lines+markers", "name": "Ensemble Baseline", "line": {"color": "#1E5B88", "width": 2.8}},
                {"x": lvl_qs, "y": [lvl_fav[q] for q in lvl_qs], "mode": "lines", "name": "Favorable EA20" if en else "Favorabil EA20", "line": {"color": "#2E7D32", "dash": "dash"}},
                {"x": lvl_qs, "y": [lvl_adv[q] for q in lvl_qs], "mode": "lines", "name": "Adverse EA20" if en else "Advers EA20", "line": {"color": "#C62828", "dash": "dash"}},
            ],
            "layout": {**base_layout, "margin": {"l": 55, "r": 24, "t": 46, "b": 102}, "title": {"text": "Real GDP Level Index (2024-Q1 = 100)" if en else "Indicele de Nivel al PIB Real (2024-Q1 = 100)", "font": {"size": 14.5}}, "xaxis": {"tickangle": -40, "nticks": 11}, "yaxis": {"title": "Index (2024-Q1=100)"}, "legend": {"orientation": "h", "y": -0.34, "x": 0}, "height": 420},
        }

        # Fan charts by scenario
        fan_pack: dict[str, Any] = {}
        b_bands = prod["bvar_fan_bands"]
        for sc_key, sc_map, sc_color in [
            ("baseline", ens_map, "#1E5B88"),
            ("adverse_ea20", adv_map, "#C62828"),
            ("favorable_ea20", fav_map, "#2E7D32"),
        ]:
            sc_title = {"baseline": "Baseline", "adverse_ea20": "Adverse EA20" if en else "Advers EA20", "favorable_ea20": "Favorable EA20" if en else "Favorabil EA20"}[sc_key]
            fan_pack[sc_key] = {
                "data": [
                    {"x": [anchor_q] + fc_qs, "y": [anchor_v] + [float(b_bands[q]["p90"]) for q in fc_qs], "mode": "lines", "line": {"width": 0}, "showlegend": False, "hoverinfo": "skip"},
                    {"x": [anchor_q] + fc_qs, "y": [anchor_v] + [float(b_bands[q]["p10"]) for q in fc_qs], "mode": "lines", "fill": "tonexty", "fillcolor": "rgba(30,91,136,0.18)", "line": {"width": 0}, "name": "BVAR P10–P90"},
                    {"x": hist_qs, "y": [float(hist[q]) for q in hist_qs], "mode": "lines+markers", "name": "Realized INS" if en else "Realizat INS", "line": {"color": "#0B1F33", "width": 2.4}},
                    {"x": [anchor_q] + fc_qs, "y": [anchor_v] + [float(b_bands[q]["p50"]) for q in fc_qs], "mode": "lines", "name": "BVAR Median P50" if en else "Mediană BVAR P50", "line": {"color": "#C59B27", "dash": "dot", "width": 2.0}},
                    {"x": [anchor_q] + fc_qs, "y": [anchor_v] + [sc_map[q] for q in fc_qs], "mode": "lines+markers", "name": sc_title, "line": {"color": sc_color, "width": 3.0}},
                ],
                "layout": {**base_layout, "margin": {"l": 55, "r": 24, "t": 46, "b": 102}, "title": {"text": f"Uncertainty Fan Chart — {sc_title}" if en else f"Fan Chart Incertitudine — {sc_title}", "font": {"size": 14.5}}, "xaxis": {"tickangle": -40, "nticks": 11}, "yaxis": {"title": "% QoQ", "zeroline": True}, "legend": {"orientation": "h", "y": -0.34, "x": 0}, "height": 420},
            }

        # Growth-at-Risk Quantiles
        q_labels = ["P05 (VaR 5%)", "P10", "P25", "P50 (Median)" if en else "P50 (Mediană)", "P75", "P90"]
        q_vals = [gq["p05"], gq["p10"], gq["p25"], gq["p50"], gq["p75"], gq["p90"]]
        fig_gar_quantiles = {
            "data": [{
                "type": "bar",
                "x": q_labels,
                "y": q_vals,
                "marker": {"color": ["#C62828" if v < 0 else ("#1E5B88" if i == 3 else "#2E7D32") for i, v in enumerate(q_vals)]},
                "text": [f"{v:+.2f}%" for v in q_vals],
                "textposition": "outside",
                "cliponaxis": False,
            }],
            "layout": {**base_layout, "margin": {"l": 55, "r": 24, "t": 46, "b": 64}, "title": {"text": f"Growth-at-Risk {t0_q} | P(GDP<0) = {prob_neg_pct}%" if en else f"Growth-at-Risk {t0_q} | P(PIB<0) = {prob_neg_pct}%", "font": {"size": 14.5}}, "yaxis": {"title": "% QoQ", "zeroline": True, "range": [round(min(q_vals) - 0.85, 2), round(max(q_vals) + 0.85, 2)]}, "height": 390},
        }

        # Probabilistic calibration comparison
        calib_cats = ["50% IQR", "80% (P10–P90)", "VaR 5% Exc.", "VaR 10% Exc."]
        fig_prob_calib = {
            "data": [
                {"x": calib_cats, "y": [50.0, 80.0, 5.0, 10.0], "type": "bar", "name": "Nominal Target" if en else "Țintă Nominală", "marker": {"color": "#64748B"}},
                {"x": calib_cats, "y": [round(100 * gar_f_oos["cov_50_iqr"], 1), round(100 * gar_f_oos["cov_80_p10_p90"], 1), round(100 * gar_f_oos["var_05_kupiec"]["empirical_rate"], 1), round(100 * gar_f_oos["var_10_kupiec"]["empirical_rate"], 1)], "type": "bar", "name": "GaR OOS (2015–2026)", "marker": {"color": "#2E7D32"}},
                {"x": calib_cats[:2], "y": [round(100 * bvar_m2_pit["cov_50"], 1), round(100 * bvar_m2_pit["cov_80"], 1)], "type": "bar", "name": "BVAR M2/M3", "marker": {"color": "#C59B27"}},
                {"x": calib_cats[:2], "y": [round(100 * bvar_pf_pit["cov_50"], 1), round(100 * bvar_pf_pit["cov_80"], 1)], "type": "bar", "name": "BVAR PRE_FLASH", "marker": {"color": "#1E5B88"}},
            ],
            "layout": {**base_layout, "barmode": "group", "title": {"text": "Empirical vs. Nominal Interval Coverage (%)" if en else "Acoperire Empirică vs. Nominală a Intervalelor (%)", "font": {"size": 14.5}}, "yaxis": {"title": "%"}, "legend": {"orientation": "h", "y": -0.22}, "height": 380},
        }

        # MinT reconciliation contributions
        comp_lbl_map = {
            "RO_HH_CONS_QOQ": "Household Cons. (P31)" if en else "Consum Gospodării (P31)",
            "RO_GOV_CONS_QOQ": "Gov. Cons. (P3_S13)" if en else "Consum Guv. (P3_S13)",
            "RO_GFCF_QOQ": "GFCF Investment (P51G)" if en else "FBCF Investiții (P51G)",
            "RO_EXP_QOQ": "Exports (P6)" if en else "Exporturi (P6)",
            "RO_IMP_QOQ": "Imports (-P7)" if en else "Importuri (-P7)",
        }
        m_keys = list(mint["reconciled_pp_contributions"].keys())
        m_vals = [float(mint["reconciled_pp_contributions"][k]) for k in m_keys] + [float(mint["ensemble_direct_gdp_q4"])]
        m_names = [comp_lbl_map[k] for k in m_keys] + ["TOTAL PIB / GDP"]
        fig_mint_contrib = {
            "data": [{
                "type": "bar",
                "x": m_names,
                "y": m_vals,
                "marker": {"color": ["#2E7D32" if (i < len(m_keys) and v >= 0) else ("#C62828" if v < 0 else "#1E5B88") for i, v in enumerate(m_vals)]},
                "text": [f"{v:+.2f} pp" for v in m_vals],
                "textposition": "outside",
                "cliponaxis": False,
            }],
            "layout": {**base_layout, "margin": {"l": 55, "r": 24, "t": 46, "b": 74}, "title": {"text": f"MinT Reconciled Expenditure Contributions ({t0_q})" if en else f"Contribuții Reconciliate MinT Utilizări ({t0_q})", "font": {"size": 14.5}}, "yaxis": {"title": "pp", "zeroline": True, "range": [round(min(m_vals) - 0.35, 2), round(max(m_vals) + 0.35, 2)]}, "height": 390},
        }

        # News Decomposition Waterfall
        wf_x = ["Baseline (2026-09)"] + [r["news_block"] for r in news_steps] + ["Final (2026-11)"]
        wf_y = [float(news_sum["baseline_at_prev_quarter"])] + [float(r["impact_pp"]) for r in news_steps] + [float(news_sum["final_nowcast"])]
        wf_m = ["absolute"] + ["relative"] * len(news_steps) + ["total"]
        fig_news_waterfall = {
            "data": [{
                "type": "waterfall",
                "x": wf_x,
                "y": wf_y,
                "measure": wf_m,
                "increasing": {"marker": {"color": "#2E7D32"}},
                "decreasing": {"marker": {"color": "#C62828"}},
                "totals": {"marker": {"color": "#1E5B88"}},
                "text": [f"{v:+.3f}" for v in wf_y],
                "textposition": "outside",
            }],
            "layout": {**base_layout, "title": {"text": f"Block-DFM News Decomposition ({t0_q})" if en else f"Descompunerea Știrilor Block-DFM ({t0_q})", "font": {"size": 14.5}}, "yaxis": {"title": "% QoQ / pp"}, "height": 380},
        }

        # Causal Inverse-MSE Weights
        fig_ens_weights = {
            "data": [{
                "type": "pie",
                "labels": list(weights_c.keys()),
                "values": [round(100 * float(v), 2) for v in weights_c.values()],
                "hole": 0.45,
                "marker": {"colors": ["#1E5B88", "#2E7D32", "#C59B27", "#7C3AED", "#0B1F33"]},
            }],
            "layout": {**base_layout, "title": {"text": "Phase 5 Causal InvMSE Weights (%)" if en else "Ponderi Cauzale Inverse-MSE Faza 5 (%)", "font": {"size": 14.5}}, "height": 380},
        }

        # OOS charts by subperiod
        oos_pack: dict[str, Any] = {}
        stages = ["M1", "M2", "M3", "PRE_FLASH"]
        stage_models = [
            ("Ensemble_Trimmed", "#1E5B88", 3.0, "solid"),
            ("Ensemble_Causal_InvMSE", "#0284C7", 2.4, "solid"),
            ("Block_DFM", "#2E7D32", 2.0, "solid"),
            ("ElasticNet", "#7C3AED", 2.0, "solid"),
            ("Bridge_Exp", "#C59B27", 1.8, "solid"),
            ("AR1_Benchmark", "#475569", 2.2, "dash"),
        ]
        for sp in ["Ex_COVID", "Post_COVID", "Pre_COVID", "Full_Sample"]:
            sub = p5_met[p5_met["subperiod"] == sp]
            rmse_traces = []
            for m, col, lw, dash in stage_models:
                ms = sub[sub["model"] == m].set_index("stage")
                rmse_traces.append({
                    "x": stages,
                    "y": [float(ms.loc[s, "rmse"]) for s in stages],
                    "mode": "lines+markers",
                    "name": m,
                    "line": {"color": col, "width": lw, "dash": dash},
                })
            pf = sub[sub["stage"] == "PRE_FLASH"].sort_values("rel_rmse_vs_ar1")
            oos_pack[sp] = {
                "rmse": {
                    "data": rmse_traces,
                    "layout": {**base_layout, "title": {"text": f"OOS RMSE Convergence — {sp}" if en else f"Convergența RMSE OOS — {sp}", "font": {"size": 14.5}}, "yaxis": {"title": "RMSE (pp)"}, "legend": {"orientation": "h", "y": -0.25}, "height": 390},
                },
                "rel_ar1": {
                    "data": [{
                        "type": "bar",
                        "orientation": "h",
                        "y": pf["model"].tolist(),
                        "x": pf["rel_rmse_vs_ar1"].tolist(),
                        "marker": {"color": ["#2E7D32" if v < 1.0 else ("#64748B" if v == 1.0 else "#C62828") for v in pf["rel_rmse_vs_ar1"]]},
                        "text": [f"{v:.3f}" for v in pf["rel_rmse_vs_ar1"]],
                        "textposition": "outside",
                    }],
                    "layout": {**base_layout, "margin": {"l": 175, "r": 50, "t": 46, "b": 42}, "title": {"text": f"Relative RMSE vs AR(1) at PRE_FLASH ({sp})" if en else f"RMSE Relativ vs AR(1) la PRE_FLASH ({sp})", "font": {"size": 14.5}}, "xaxis": {"title": "Rel. RMSE (< 1.0 beats AR1)"}, "shapes": [{"type": "line", "x0": 1.0, "x1": 1.0, "y0": -0.5, "y1": len(pf) - 0.5, "line": {"color": "#0B1F33", "dash": "dash"}}], "height": 390},
                },
            }

        # Drift monitor chart (PRE_FLASH full vs trailing 8Q)
        fig_drift_monitor = {
            "data": [
                {"x": [r["model"] for r in drift_tbl], "y": [r["full_ex_covid_rmse"] for r in drift_tbl], "type": "bar", "name": "Full Ex-COVID RMSE" if en else "RMSE Complet Ex-COVID", "marker": {"color": "#0B1F33"}},
                {"x": [r["model"] for r in drift_tbl], "y": [r["trailing_8q_rmse"] for r in drift_tbl], "type": "bar", "name": "Trailing 8Q RMSE" if en else "RMSE Ultimii 8Q", "marker": {"color": "#C59B27"}},
            ],
            "layout": {**base_layout, "barmode": "group", "title": {"text": f"Drift Monitor (PRE_FLASH) — Status: {prod['monitoring']['drift']['overall_drift_status']}" if en else f"Monitorizare Drift (PRE_FLASH) — Status: {prod['monitoring']['drift']['overall_drift_status']}", "font": {"size": 14.5}}, "yaxis": {"title": "RMSE (pp)"}, "legend": {"orientation": "h", "y": -0.28}, "height": 380},
        }

        # EDA Top Predictors (lag >= 0)
        fig_top_predictors = {
            "data": [
                {"x": [r["feature"] for r in top_p_gdp], "y": [abs(float(r["r_ex_covid_best"])) for r in top_p_gdp], "type": "bar", "name": "|r| vs Total GDP" if en else "|r| vs PIB Total", "marker": {"color": "#1E5B88"}},
                {"x": [r["feature"] for r in top_p_gdp], "y": [abs(float(non_agri_map.get(r["feature"], 0.0))) for r in top_p_gdp], "type": "bar", "name": "|r| vs Non-Agri GDP" if en else "|r| vs PIB Non-Agricol", "marker": {"color": "#2E7D32"}},
            ],
            "layout": {**base_layout, "barmode": "group", "title": {"text": "Top Ex-COVID Predictors (lag ≥ 0): Total vs Non-Agri GDP" if en else "Top Predictori Ex-COVID (lag ≥ 0): PIB Total vs Non-Agricol", "font": {"size": 14.5}}, "yaxis": {"title": "|Pearson r|"}, "legend": {"orientation": "h", "y": -0.32}, "height": 400},
        }

        # SA diagnostics Pre vs Post F-stat
        fig_sa_diag = {
            "data": [
                {"x": sa_keys, "y": [float(sa_dict[k]["f_pre"]) for k in sa_keys], "type": "bar", "name": "F-stat Pre-SA", "marker": {"color": "#C62828"}},
                {"x": sa_keys, "y": [float(sa_dict[k]["f_post"]) for k in sa_keys], "type": "bar", "name": "F-stat Post-SA", "marker": {"color": "#2E7D32"}},
            ],
            "layout": {**base_layout, "barmode": "group", "title": {"text": "Seasonal Adjustment Effectiveness (F-stat Pre vs Post)" if en else "Eficacitatea Ajustării Sezoniere (F-stat Pre vs Post)", "font": {"size": 14.5}}, "yaxis": {"title": "F-statistic"}, "legend": {"orientation": "h", "y": -0.32}, "height": 400},
        }

        return {
            "static": {
                "fig_scen_qoq": fig_scen_qoq,
                "fig_annual_growth": fig_annual_growth,
                "fig_t0_models": fig_t0_models,
                "fig_level_idx": fig_level_idx,
                "fig_gar_quantiles": fig_gar_quantiles,
                "fig_prob_calib": fig_prob_calib,
                "fig_mint_contrib": fig_mint_contrib,
                "fig_news_waterfall": fig_news_waterfall,
                "fig_ens_weights": fig_ens_weights,
                "fig_drift_monitor": fig_drift_monitor,
                "fig_top_predictors": fig_top_predictors,
                "fig_sa_diag": fig_sa_diag,
            },
            "fan": fan_pack,
            "oos": oos_pack,
        }

    charts_by_lang = {
        "ro": make_lang_pack("ro"),
        "en": make_lang_pack("en"),
    }

    # Build simulator baseline data anchored on historical levels from 2024-Q1..2026-Q3
    sim_data = {
        "forecast_quarters": fc_qs,
        "baseline_qoq": [ens_map[q] for q in fc_qs],
        "baseline_map": ens_map,
        "p10": [float(b_bands_q["p10"]) for b_bands_q in [prod["bvar_fan_bands"][q] for q in fc_qs]],
        "p90": [float(b_bands_q["p90"]) for b_bands_q in [prod["bvar_fan_bands"][q] for q in fc_qs]],
        "hist_levels": {q: lvl_ens[q] for q in hist_qs},
        # Empirical transmission profiles (1 pp EA20 -> ~0.35-0.45 pp RO peaking in Q1-Q3; 100 bps ROBOR -> ~-0.18 pp lagged)
        "ea20_weights": [0.32, 0.48, 0.45, 0.35, 0.25, 0.16, 0.10, 0.06, 0.04][: len(fc_qs)],
        "robor_weights": [-0.04, -0.10, -0.16, -0.18, -0.15, -0.10, -0.06, -0.03, -0.02][: len(fc_qs)],
    }

    return charts_by_lang, sim_data


def _build_index_html(prod: dict[str, Any], p5_sum: dict[str, Any]) -> str:
    vin = prod["monitoring"]["vintage"]
    ctx = prod["context"]
    drift = prod["monitoring"]["drift"]
    ann_ens = prod["annual_gdp"]["ensemble_final"]
    gar = prod["growth_at_risk"]
    t0_q = _esc(ctx["forecast_quarter"])
    vdate = _esc(vin["latest_vintage_date"])
    last_q = _esc(ctx["last_actual_gdp_q"])
    last_v = _fmt(ctx["last_actual_gdp_val"], 2, sign=True)
    t0_pure = _fmt(prod["overlay_summary"]["pure_t0"], 2, sign=True)
    t0_final = _fmt(prod["overlay_summary"]["final_t0"], 2, sign=True)
    obs_fmt = f"{int(vin['total_observations']):,}".replace(",", ".")
    ser_cnt = int(vin["total_series"])
    prob_neg = _fmt(100.0 * float(gar["prob_contraction_lt_0"]), 1)
    drift_st = _esc(drift["overall_drift_status"])

    fc_rows_html = []
    for r in prod["forecast_table"]:
        fc_rows_html.append(
            f"<tr><td><code>{_esc(r['quarter'])}</code></td>"
            f"<td><strong>{_fmt(r['Ensemble_Pure'], 2, sign=True)}%</strong></td>"
            f"<td><strong>{_fmt(r['Ensemble_Final'], 2, sign=True)}%</strong></td>"
            f"<td>{_fmt(r['Overlay_Delta_pp'], 2, sign=True)} pp</td>"
            f"<td>{_fmt(r['BVAR_GLP'], 2, sign=True)}%</td>"
            f"<td>[{_fmt(r['BVAR_P10'], 2, sign=True)}%, {_fmt(r['BVAR_P90'], 2, sign=True)}%]</td>"
            f"<td>{_fmt(r['Adverse_EA20'], 2, sign=True)}%</td>"
            f"<td>{_fmt(r['Favorable_EA20'], 2, sign=True)}%</td>"
            f"<td>{_fmt(r['AR1_Benchmark'], 2, sign=True)}%</td></tr>"
        )
    fc_rows_html.append(
        f'<tr class="row-annual"><td><span class="ro">Anual 2026 / 2027 / 2028</span><span class="en">Annual 2026 / 2027 / 2028</span></td>'
        f'<td colspan="2">{_fmt(ann_ens["annual_growth_pct"]["2026"],2,sign=True)}% / {_fmt(ann_ens["annual_growth_pct"]["2027"],2,sign=True)}% / {_fmt(ann_ens["annual_growth_pct"]["2028"],2,sign=True)}%</td>'
        f'<td colspan="2">Carry-Over 2027: <strong>{_fmt(ann_ens["carry_over_into_2027_pp"],2,sign=True)} pp</strong></td>'
        f'<td colspan="4"><span class="ro">Scenarii 2027: Advers {_fmt(prod["annual_gdp"]["adverse_ea20"]["annual_growth_pct"]["2027"],2)}% | Favorabil {_fmt(prod["annual_gdp"]["favorable_ea20"]["annual_growth_pct"]["2027"],2)}%</span>'
        f'<span class="en">2027 Scenarios: Adverse {_fmt(prod["annual_gdp"]["adverse_ea20"]["annual_growth_pct"]["2027"],2)}% | Favorable {_fmt(prod["annual_gdp"]["favorable_ea20"]["annual_growth_pct"]["2027"],2)}%</span></td></tr>'
    )

    pf_rmse = p5_sum["ex_covid_rmse_by_stage"]["Ensemble_Trimmed"]["PRE_FLASH"]
    pf_ar1 = p5_sum["ex_covid_rmse_by_stage"]["AR1_Benchmark"]["PRE_FLASH"]
    gar_full_cov80 = 100.0 * float(p5_sum["gar_oos_evaluation"]["results"]["Full_2015_2026"]["cov_80_p10_p90"])
    kupiec_p5 = float(p5_sum["gar_oos_evaluation"]["results"]["Full_2015_2026"]["var_05_kupiec"]["p_value"])

    return f"""<!DOCTYPE html>
<html lang="ro">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <meta http-equiv="Content-Security-Policy" content="default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; font-src 'self' data:; object-src 'none'; base-uri 'self';" />
  <title>RO-GDP / INS — Model Hibrid de Nowcasting și Prognoză a PIB-ului României</title>
  <link rel="stylesheet" href="assets/style.css" />
  <script src="assets/plotly.min.js" defer></script>
  <script src="assets/charts_data.js" defer></script>
  <script src="assets/app.js" defer></script>
</head>
<body class="lang-ro">
  <nav class="topbar">
    <div class="topbar-inner">
      <a class="brand" href="#top">RO-GDP / INS <span class="tag"><span class="ro">ROMÂNIA</span><span class="en">ROMANIA</span></span></a>
      <div class="nav-links">
        <a href="#top"><span class="ro">Sumar</span><span class="en">Summary</span></a>
        <a href="#dashboard"><span class="ro">Dashboard Interactiv</span><span class="en">Interactive Dashboard</span></a>
        <a href="#simulator"><span class="ro">Simulator Șocuri</span><span class="en">Shock Simulator</span></a>
        <a href="#metodologie"><span class="ro">Metodologie &amp; Validare</span><span class="en">Methodology &amp; Validation</span></a>
        <a href="#descarcari"><span class="ro">Research Paper &amp; Descărcări</span><span class="en">Research Paper &amp; Downloads</span></a>
        <a class="gh-btn" href="https://github.com/adicodirlasu/ro-gdp-model" target="_blank" rel="noopener">GitHub Repo</a>
        <div class="lang-switch" role="group" aria-label="Language switch">
          <button type="button" class="lang-btn active" id="btnLangRo">RO</button>
          <button type="button" class="lang-btn" id="btnLangEn">EN</button>
        </div>
      </div>
    </div>
  </nav>

  <header class="hero" id="top">
    <div class="hero-inner">
      <div class="hero-badges">
        <span class="hbadge ok"><span class="ro">Status Drift 8Q: {drift_st} | MCS 90% #1: Ensemble_Trimmed</span><span class="en">8Q Drift Status: {drift_st} | MCS 90% #1: Ensemble_Trimmed</span></span>
        <span class="hbadge gold"><span class="ro">Block-DFM + U-MIDAS + Bridge MinT + BVAR Lenza–Primiceri + GaR</span><span class="en">Block-DFM + U-MIDAS + Bridge MinT + BVAR Lenza–Primiceri + GaR</span></span>
        <span class="hbadge"><span class="ro">Vintage DB: {obs_fmt} obs | {ser_cnt} serii | 11 geografii</span><span class="en">Vintage DB: {obs_fmt} obs | {ser_cnt} series | 11 geos</span></span>
        <span class="hbadge"><span class="ro">Actualizat: {vdate} | Ultim PIB: {last_q} ({last_v}%) | Etapă: {_esc(ctx["inferred_stage"])}</span><span class="en">Updated: {vdate} | Latest GDP: {last_q} ({last_v}%) | Stage: {_esc(ctx["inferred_stage"])}</span></span>
      </div>
      <h1><span class="ro">Model Hibrid Bitemporal de Nowcasting și Prognoză a PIB-ului României</span><span class="en">Hybrid Bitemporal GDP Nowcasting &amp; Forecasting Model for Romania</span></h1>
      <p class="lead">
        <span class="ro">Platformă econometrică și de machine learning actualizată lunar care combină 9 familii de modele pe fluxul real de comunicate (M1 → M2 → M3 → PRE_FLASH), reconciliere ierarhică exactă MinT pe utilizări, calibrare Growth-at-Risk și guvernanță strictă Expert Judgment Overlay (Pure vs. Final).</span>
        <span class="en">Monthly-updated econometric and machine-learning platform combining 9 model families across the real-time release calendar (M1 → M2 → M3 → PRE_FLASH), exact MinT expenditure reconciliation, calibrated Growth-at-Risk tail quantiles, and strict Expert Judgment Overlay governance (Pure vs. Final).</span>
      </p>
      <div class="cta-row">
        <a class="cta primary" href="#dashboard"><span class="ro">Explorează Dashboard-ul Interactiv</span><span class="en">Explore Interactive Dashboard</span></a>
        <a class="cta secondary" href="downloads/Research_Paper_PIB_Romania.pdf" target="_blank" rel="noopener"><span class="ro">Descarcă Research Paper (PDF)</span><span class="en">Download Research Paper (PDF)</span></a>
        <a class="cta outline" href="downloads/Prezentare_Model_PIB_Romania.pptx" download><span class="ro">Descarcă Prezentare (PPTX)</span><span class="en">Download Presentation (PPTX)</span></a>
        <a class="cta outline" href="https://github.com/adicodirlasu/ro-gdp-model" target="_blank" rel="noopener"><span class="ro">Cod Sursă GitHub</span><span class="en">GitHub Source Code</span></a>
      </div>
      <div class="kpi-hero-grid">
        <div class="kpi-hero-card">
          <div class="lbl"><span class="ro">Nowcast {t0_q} (QoQ SCA)</span><span class="en">Nowcast {t0_q} (QoQ SCA)</span></div>
          <div class="val">{t0_final}%</div>
          <div class="sub"><span class="ro">Model Pur: {t0_pure}% | Ultim INS ({last_q}): {last_v}%</span><span class="en">Pure Model: {t0_pure}% | Latest INS ({last_q}): {last_v}%</span></div>
        </div>
        <div class="kpi-hero-card sky">
          <div class="lbl"><span class="ro">Prognoză Anuală PIB (2026 / 2027)</span><span class="en">Annual GDP Forecast (2026 / 2027)</span></div>
          <div class="val">{_fmt(ann_ens["annual_growth_pct"]["2026"],2,sign=True)}% / {_fmt(ann_ens["annual_growth_pct"]["2027"],2,sign=True)}%</div>
          <div class="sub"><span class="ro">2028: {_fmt(ann_ens["annual_growth_pct"]["2028"],2,sign=True)}% | Carry-Over 2027: {_fmt(ann_ens["carry_over_into_2027_pp"],2,sign=True)} pp</span><span class="en">2028: {_fmt(ann_ens["annual_growth_pct"]["2028"],2,sign=True)}% | 2027 Carry-Over: {_fmt(ann_ens["carry_over_into_2027_pp"],2,sign=True)} pp</span></div>
        </div>
        <div class="kpi-hero-card red">
          <div class="lbl"><span class="ro">Growth-at-Risk ({t0_q})</span><span class="en">Growth-at-Risk ({t0_q})</span></div>
          <div class="val">{prob_neg}% <span style="font-size:13px;font-weight:600;color:#FCA5A5;">P(PIB&lt;0)</span></div>
          <div class="sub"><span class="ro">VaR 5%: {_fmt(gar["quantiles"]["p05"],2)}% | Acoperire OOS P10–P90: {_fmt(gar_full_cov80,1)}% (p={_fmt(kupiec_p5,3)})</span><span class="en">VaR 5%: {_fmt(gar["quantiles"]["p05"],2)}% | OOS P10–P90 Cov.: {_fmt(gar_full_cov80,1)}% (p={_fmt(kupiec_p5,3)})</span></div>
        </div>
        <div class="kpi-hero-card green">
          <div class="lbl"><span class="ro">Validare Pseudo-Real-Time (55Q × 4)</span><span class="en">Pseudo-Real-Time Backtest (55Q × 4)</span></div>
          <div class="val">{_fmt(pf_rmse, 4)} pp</div>
          <div class="sub"><span class="ro">RMSE PRE_FLASH vs AR(1) {_fmt(pf_ar1,4)} (-7,24%, CW p=0,0111)</span><span class="en">PRE_FLASH RMSE vs AR(1) {_fmt(pf_ar1,4)} (-7.24%, CW p=0.0111)</span></div>
        </div>
      </div>
    </div>
  </header>

  <main class="container">
    <section class="sec" id="dashboard">
      <h2 class="sec-title"><span class="ro">Dashboard Interactiv Multi-Model</span><span class="en">Interactive Multi-Model Dashboard</span></h2>
      <p class="sec-sub"><span class="ro">Explorați prognozele trimestriale, conurile de incertitudine, decompunerea contabilă MinT, rezultatele backtest-ului Faza 5 și diagnosticele datelor.</span><span class="en">Explore quarterly trajectories, uncertainty fan charts, MinT accounting decompositions, Phase 5 backtest results, and data diagnostics.</span></p>

      <div class="tab-bar" id="dashTabs">
        <button type="button" class="tab-btn active" data-tab="t-scen"><span class="ro">Traiectorie &amp; Scenarii</span><span class="en">Trajectory &amp; Scenarios</span></button>
        <button type="button" class="tab-btn" data-tab="t-fan"><span class="ro">Fan Charts &amp; Growth-at-Risk</span><span class="en">Fan Charts &amp; Growth-at-Risk</span></button>
        <button type="button" class="tab-btn" data-tab="t-decomp"><span class="ro">MinT, News &amp; Ponderi</span><span class="en">MinT, News &amp; Weights</span></button>
        <button type="button" class="tab-btn" data-tab="t-val"><span class="ro">Validare OOS &amp; Drift</span><span class="en">OOS Validation &amp; Drift</span></button>
        <button type="button" class="tab-btn" data-tab="t-data"><span class="ro">Predictori EDA &amp; SA</span><span class="en">EDA Predictors &amp; SA</span></button>
      </div>

      <div id="t-scen" class="tab-pane active">
        <div class="grid-2">
          <div class="panel"><div id="fig_scen_qoq"></div></div>
          <div class="panel"><div id="fig_annual_growth"></div></div>
        </div>
        <div class="grid-2">
          <div class="panel"><div id="fig_t0_models"></div></div>
          <div class="panel"><div id="fig_level_idx"></div></div>
        </div>
        <div class="panel">
          <h3><span class="ro">Tabel Oficial de Prognoză Trimestrială (2026-Q4 – 2028-Q4, % QoQ SCA)</span><span class="en">Official Quarterly Forecast Table (2026-Q4 – 2028-Q4, % QoQ SCA)</span></h3>
          <div class="table-wrap">
            <table>
              <thead>
                <tr>
                  <th><span class="ro">Trimestru</span><span class="en">Quarter</span></th>
                  <th>Ensemble Pure</th>
                  <th>Ensemble Final</th>
                  <th>Overlay Δ</th>
                  <th>BVAR Uncond.</th>
                  <th>BVAR P10–P90</th>
                  <th><span class="ro">Advers EA20</span><span class="en">Adverse EA20</span></th>
                  <th><span class="ro">Favorabil EA20</span><span class="en">Favorable EA20</span></th>
                  <th>AR(1) Bench.</th>
                </tr>
              </thead>
              <tbody>{"".join(fc_rows_html)}</tbody>
            </table>
          </div>
        </div>
      </div>

      <div id="t-fan" class="tab-pane">
        <div class="panel">
          <div class="controls">
            <label for="fanScenSelect"><span class="ro">Selectați scenariul pentru conul BVAR P10–P90:</span><span class="en">Select scenario for BVAR P10–P90 fan chart:</span></label>
            <select id="fanScenSelect">
              <option value="baseline">Baseline</option>
              <option value="adverse_ea20">Scenariu Advers EA20</option>
              <option value="favorable_ea20">Scenariu Favorabil EA20</option>
            </select>
          </div>
          <div id="fig_fan_bvar"></div>
        </div>
        <div class="grid-2">
          <div class="panel"><div id="fig_gar_quantiles"></div></div>
          <div class="panel"><div id="fig_prob_calib"></div></div>
        </div>
      </div>

      <div id="t-decomp" class="tab-pane">
        <div class="grid-2">
          <div class="panel"><div id="fig_mint_contrib"></div></div>
          <div class="panel"><div id="fig_news_waterfall"></div></div>
        </div>
        <div class="panel"><div id="fig_ens_weights"></div></div>
      </div>

      <div id="t-val" class="tab-pane">
        <div class="panel">
          <div class="controls">
            <label for="oosSubSelect"><span class="ro">Selectați subperioada de backtest (2013-Q1 – 2026-Q3):</span><span class="en">Select backtest subperiod (2013-Q1 – 2026-Q3):</span></label>
            <select id="oosSubSelect">
              <option value="Ex_COVID">Ex-COVID (n=52)</option>
              <option value="Post_COVID">Post-COVID (2021–2026)</option>
              <option value="Pre_COVID">Pre-COVID (2013–2019)</option>
              <option value="Full_Sample">Full Sample (n=55)</option>
            </select>
          </div>
          <div class="grid-2">
            <div><div id="fig_oos_rmse"></div></div>
            <div><div id="fig_oos_rel"></div></div>
          </div>
        </div>
        <div class="panel"><div id="fig_drift_monitor"></div></div>
      </div>

      <div id="t-data" class="tab-pane">
        <div class="grid-2">
          <div class="panel"><div id="fig_top_predictors"></div></div>
          <div class="panel"><div id="fig_sa_diag"></div></div>
        </div>
      </div>
    </section>

    <section class="sec" id="simulator">
      <h2 class="sec-title"><span class="ro">Simulator Interactiv de Șocuri &amp; Expert Overlay</span><span class="en">Interactive Shock &amp; Expert Overlay Simulator</span></h2>
      <p class="sec-sub"><span class="ro">Testați sensibilitatea traiectoriei PIB și a creșterilor anuale 2026–2028 la șocuri externe (EA20), monetare (ROBOR), fiscale (Overlay) sau agro-climatice în T3.</span><span class="en">Test the sensitivity of the GDP path and 2026–2028 annual growth rates to external (EA20), monetary (ROBOR), fiscal (Overlay), or Q3 agro-climatic shocks.</span></p>
      <div class="sim-grid">
        <div class="panel">
          <div class="slider-group">
            <div class="slider-head"><span><span class="ro">Δ Șoc Creștere EA20 (pp)</span><span class="en">Δ EA20 Growth Shock (pp)</span></span><span id="valEa20">+0.0 pp</span></div>
            <input type="range" id="slEa20" min="-1.5" max="1.5" step="0.1" value="0" />
          </div>
          <div class="slider-group">
            <div class="slider-head"><span><span class="ro">Δ Condiții Financiare / ROBOR 3M (bps)</span><span class="en">Δ Financial Conditions / ROBOR 3M (bps)</span></span><span id="valRobor">+0 bps</span></div>
            <input type="range" id="slRobor" min="-200" max="250" step="25" value="0" />
          </div>
          <div class="slider-group">
            <div class="slider-head"><span><span class="ro">Δ Expert Overlay Fiscal (primele 4Q, pp)</span><span class="en">Δ Fiscal Expert Overlay (first 4Q, pp)</span></span><span id="valOverlay">+0.00 pp</span></div>
            <input type="range" id="slOverlay" min="-0.75" max="0.75" step="0.05" value="0" />
          </div>
          <div class="slider-group">
            <div class="slider-head"><span><span class="ro">Δ Șoc Agricol T3 (pp)</span><span class="en">Δ Q3 Agricultural Shock (pp)</span></span><span id="valAgri">+0.0 pp</span></div>
            <input type="range" id="slAgri" min="-2.0" max="1.5" step="0.1" value="0" />
          </div>
          <hr class="sim-divider" />
          <div>
            <button type="button" class="btn" id="btnPresetBase"><span class="ro">Baseline</span><span class="en">Baseline</span></button>
            <button type="button" class="btn red" id="btnPresetAdverse"><span class="ro">Recesiune EA20</span><span class="en">EA20 Recession</span></button>
            <button type="button" class="btn green" id="btnPresetStimulus"><span class="ro">Stimul / Relaxare</span><span class="en">Stimulus / Easing</span></button>
            <button type="button" class="btn gold" id="btnPresetDrought"><span class="ro">Secetă T3</span><span class="en">Q3 Drought</span></button>
          </div>
          <div class="sim-kpi-row" id="simKpiRow"></div>
        </div>
        <div class="panel">
          <div id="fig_simulator"></div>
        </div>
      </div>
    </section>

    <section class="sec" id="metodologie">
      <h2 class="sec-title"><span class="ro">Metodologie, Arhitectură &amp; Validare Statistică</span><span class="en">Methodology, Architecture &amp; Statistical Validation</span></h2>
      <p class="sec-sub"><span class="ro">Sistem modular în 5 straturi cu disciplină bitemporală SQLite, zero look-ahead bias și automatizare lunară.</span><span class="en">Five-layer modular architecture with bitemporal SQLite discipline, zero look-ahead bias, and monthly automation.</span></p>
      <div class="arch-grid">
        <div class="arch-card">
          <h4><span class="ro">1. Date Bitemporale &amp; Preprocesare</span><span class="en">1. Bitemporal Data &amp; Preprocessing</span></h4>
          <ul>
            <li><span class="ro">SQLite Vintage DB ({obs_fmt} observații, {ser_cnt} serii, 11 geografii).</span><span class="en">SQLite Vintage DB ({obs_fmt} observations, {ser_cnt} series, 11 geos).</span></li>
            <li><span class="ro">Corecție climatică electricitate (HDD18/CDD18, R² = 0,89–0,90).</span><span class="en">Electricity climate adjustment (HDD18/CDD18, R² = 0.89–0.90).</span></li>
            <li><span class="ro">Ajustare sezonieră cu Paște Ortodox și mascare COVID-19.</span><span class="en">Seasonal adjustment with Orthodox Easter &amp; COVID-19 masking.</span></li>
          </ul>
        </div>
        <div class="arch-card gold">
          <h4><span class="ro">2. Suita Multi-Model (9 Familii)</span><span class="en">2. Multi-Model Suite (9 Families)</span></h4>
          <ul>
            <li><span class="ro">Nowcast: Block-DFM (EM + Kalman + News), U-MIDAS Ridge, Bridge Exp/GVA.</span><span class="en">Nowcast: Block-DFM (EM + Kalman + News), U-MIDAS Ridge, Bridge Exp/GVA.</span></li>
            <li><span class="ro">Mediu-Termen &amp; ML: BVAR GLP + Lenza–Primiceri, ElasticNetCV, Panel CEE ML.</span><span class="en">Medium-Term &amp; ML: BVAR GLP + Lenza–Primiceri, ElasticNetCV, Panel CEE ML.</span></li>
            <li><span class="ro">Reconciliere contabilă MinT și distribuții Growth-at-Risk.</span><span class="en">Exact MinT reconciliation &amp; Growth-at-Risk quantile distributions.</span></li>
          </ul>
        </div>
        <div class="arch-card green">
          <h4><span class="ro">3. Validare, Drift &amp; Overlay</span><span class="en">3. Validation, Drift &amp; Overlay</span></h4>
          <ul>
            <li><span class="ro">Backtest pseudo-real-time: 55 trimestre × 4 etape (M1 → PRE_FLASH).</span><span class="en">Pseudo-real-time backtest: 55 quarters × 4 stages (M1 → PRE_FLASH).</span></li>
            <li><span class="ro">Teste DM-HLN, Clark–West, MCS 90%, CRPS, PIT și Kupiec POF.</span><span class="en">DM-HLN, Clark–West, 90% MCS, CRPS, PIT, and Kupiec POF tests.</span></li>
            <li><span class="ro">Separare strictă Ensemble_Pure vs. Ensemble_Final în audit SQLite.</span><span class="en">Strict Ensemble_Pure vs. Ensemble_Final SQLite audit separation.</span></li>
          </ul>
        </div>
      </div>

      <div class="panel">
        <h3><span class="ro">Ecuații Fundamentale ale Sistemului</span><span class="en">Core System Equations</span></h3>
        <div class="eq-card">
          <div>(1) Block-DFM:   z_m = Λ f_m + e_m,  e_m ~ N(0, R)  |  f_m = A f_{{m-1}} + η_m,  η_m ~ N(0, Q)  (EM + RTS Smoother + News)</div>
          <div>(2) BVAR-GLP-LP: Y_t = c_0 + Σ_{{ℓ=1..2}} B_ℓ Y_{{t-ℓ}} + s_t ε_t,  s_t ∈ {{8.0, 6.0, 2.5, 1.5, 1.0}},  λ* = argmax ln p(Y | λ)</div>
          <div>(3) MinT Recon.: ỹ_t = ŷ_t + W w (w' W w)^{{-1}} (y_t^{{Ens}} - w' ŷ_t),   s.t.  Σ w_c ỹ_{{c,t}} = y_t^{{Ens}}</div>
          <div>(4) GaR Quant.:  Q_τ(y_t | z_t) = argmin Σ ρ_τ(y_s - z_s' θ) + α ||θ||_1   (rearranged monotonically, τ ∈ {{0.05..0.90}})</div>
        </div>
      </div>

      <div class="preview-grid">
        <div class="panel"><img class="preview-img" src="images/fig1_architecture.svg" alt="Arhitectura RO-GDP" /></div>
        <div class="panel"><img class="preview-img" src="images/fig2_phase5_rmse.png" alt="Convergenta RMSE Faza 5" /></div>
      </div>
    </section>

    <section class="sec" id="descarcari">
      <h2 class="sec-title"><span class="ro">Research Paper, Prezentare &amp; Descărcări</span><span class="en">Research Paper, Presentation &amp; Downloads</span></h2>
      <p class="sec-sub"><span class="ro">Toate artefactele reproduse automat la fiecare rulare lunară a modelului.</span><span class="en">All artifacts automatically regenerated during each monthly model update.</span></p>
      <div class="dl-grid">
        <div class="dl-card navy">
          <div>
            <h4><span class="ro">Research Paper Academic (PDF)</span><span class="en">Academic Research Paper (PDF)</span></h4>
            <p><span class="ro">13 pagini A4: literatură (20 referințe), 18 ecuații MathML, date, teste statistice și rezultate complete.</span><span class="en">13 A4 pages: literature review (20 references), 18 MathML equations, data, statistical tests, and full results.</span></p>
          </div>
          <a class="dl-link" href="downloads/Research_Paper_PIB_Romania.pdf" target="_blank" rel="noopener"><span class="ro">Descarcă PDF</span><span class="en">Download PDF</span></a>
        </div>
        <div class="dl-card gold">
          <div>
            <h4><span class="ro">Prezentare Executivă (PPTX)</span><span class="en">Executive Presentation (PPTX)</span></h4>
            <p><span class="ro">14 slide-uri 16:9 widescreen editabile OOXML cu tabele native și grafice High-DPI.</span><span class="en">14 editable 16:9 widescreen OOXML slides with native tables and high-DPI charts.</span></p>
          </div>
          <a class="dl-link" href="downloads/Prezentare_Model_PIB_Romania.pptx" download><span class="ro">Descarcă PPTX</span><span class="en">Download PPTX</span></a>
        </div>
        <div class="dl-card green">
          <div>
            <h4><span class="ro">Prognoze &amp; Metrici (CSV)</span><span class="en">Forecasts &amp; Metrics (CSV)</span></h4>
            <p><span class="ro">Tabelul live 2026-Q4–2028-Q4 și toate metricile DM/CW/MCS ale backtest-ului Faza 5.</span><span class="en">Live 2026-Q4–2028-Q4 table and full Phase 5 DM/CW/MCS backtest metrics.</span></p>
          </div>
          <div style="display:flex;gap:8px;flex-wrap:wrap;">
            <a class="dl-link" href="downloads/latest_forecast_table.csv" download>Forecast CSV</a>
            <a class="dl-link" href="downloads/phase5_metrics_table.csv" download>Phase 5 CSV</a>
          </div>
        </div>
        <div class="dl-card">
          <div>
            <h4><span class="ro">Buletin &amp; Dashboard Offline</span><span class="en">Bulletin &amp; Offline Dashboard</span></h4>
            <p><span class="ro">Buletinul lunar executiv în Markdown și dashboard-ul HTML/SVG standalone.</span><span class="en">Monthly executive Markdown bulletin and standalone HTML/SVG dashboard.</span></p>
          </div>
          <div style="display:flex;gap:8px;flex-wrap:wrap;">
            <a class="dl-link" href="downloads/buletin_lunar_prognoza_pib.md" download>Buletin MD</a>
            <a class="dl-link" href="downloads/dashboard_pib_romania.html" target="_blank" rel="noopener">Dashboard SVG</a>
          </div>
        </div>
      </div>

      <div class="panel panel-spaced">
        <div class="bib-header">
          <h3><span class="ro">Citare BibTeX</span><span class="en">BibTeX Citation</span></h3>
          <button type="button" class="btn" id="btnCopyBib"><span class="ro">Copiază BibTeX</span><span class="en">Copy BibTeX</span></button>
        </div>
        <pre class="bib-box" id="bibText"></pre>
        <span class="copy-status" id="copyStatus"></span>
      </div>
    </section>
  </main>

  <footer>
    <p><strong>RO-GDP / INS</strong> — <span class="ro">Model Hibrid Bitemporal de Nowcasting și Prognoză a PIB-ului României (v6.0.0)</span><span class="en">Hybrid Bitemporal GDP Nowcasting &amp; Forecasting Model for Romania (v6.0.0)</span></p>
    <p>
      <a href="https://github.com/adicodirlasu/ro-gdp-model" target="_blank" rel="noopener">GitHub: ro-gdp-model</a> &nbsp;|&nbsp;
      <a href="https://adicodirlasu.github.io/ro-inflation-model/" target="_blank" rel="noopener">RO-INFL / BNR</a> &nbsp;|&nbsp;
      <a href="https://adicodirlasu.github.io/ro-macro-model/" target="_blank" rel="noopener">RO-MACRO / FPP-QPM</a>
    </p>
  </footer>
</body>
</html>
"""


def build_website(out_dir: Path = SITE_DIR) -> Path:
    with open(PROD_REPORT, "r", encoding="utf-8") as f:
        prod = json.load(f)
    with open(P5_SUMMARY, "r", encoding="utf-8") as f:
        p5_sum = json.load(f)
    p5_met = pd.read_csv(P5_METRICS)
    with open(P3_EDA, "r", encoding="utf-8") as f:
        p3_eda = json.load(f)

    assets_dir = out_dir / "assets"
    downloads_dir = out_dir / "downloads"
    images_dir = out_dir / "images"
    for d in (assets_dir, downloads_dir, images_dir):
        d.mkdir(parents=True, exist_ok=True)

    (out_dir / ".nojekyll").write_text("", encoding="utf-8")
    (assets_dir / "style.css").write_text(STYLE_CSS, encoding="utf-8")
    (assets_dir / "app.js").write_text(APP_JS, encoding="utf-8")

    if ASSETS_SRC.exists():
        shutil.copy2(ASSETS_SRC, assets_dir / "plotly.min.js")

    charts_by_lang, sim_data = _build_charts_payload(prod, p5_sum, p5_met, p3_eda)
    charts_js = (
        "const CHARTS_BY_LANG = "
        + json.dumps(charts_by_lang, ensure_ascii=False)
        + ";\nconst SIM_DATA = "
        + json.dumps(sim_data, ensure_ascii=False)
        + ";\n"
    )
    (assets_dir / "charts_data.js").write_text(charts_js, encoding="utf-8")

    # Copy downloadable deliverables
    dl_copies = [
        (PAPER_PDF, downloads_dir / "Research_Paper_PIB_Romania.pdf"),
        (PPTX_FILE, downloads_dir / "Prezentare_Model_PIB_Romania.pptx"),
        (PROD_CSV, downloads_dir / "latest_forecast_table.csv"),
        (P5_METRICS, downloads_dir / "phase5_metrics_table.csv"),
        (PROD_MD, downloads_dir / "buletin_lunar_prognoza_pib.md"),
        (PROD_DASH, downloads_dir / "dashboard_pib_romania.html"),
    ]
    for src, dst in dl_copies:
        if src.exists():
            shutil.copy2(src, dst)

    # Copy static preview images
    for name in [
        "fig1_architecture.svg",
        "fig2_phase5_rmse.png",
        "fig3_t0_models.png",
        "fig4_trajectory.png",
        "fig5_gar_mint.png",
    ]:
        src = CHARTS_DIR / name
        if src.exists():
            shutil.copy2(src, images_dir / name)

    index_html = _build_index_html(prod, p5_sum)
    index_path = out_dir / "index.html"
    index_path.write_text(index_html, encoding="utf-8")
    return index_path


if __name__ == "__main__":
    p = build_website()
    print(f"Website generated cleanly at {p} ({p.stat().st_size} bytes)")
