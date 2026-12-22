(function () {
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
    ].join("\n");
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
