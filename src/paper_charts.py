"""Shared SVG vector figure generator & Retina PNG exporter for the Research Paper and PowerPoint deck."""

from __future__ import annotations

import html
import json
import subprocess
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

ROOT_DIR = Path(__file__).resolve().parents[1]
OUTPUT_PROD_REPORT = ROOT_DIR / "outputs" / "production" / "latest_forecast_report.json"
OUTPUT_PHASE5_SUMMARY = ROOT_DIR / "outputs" / "phase5_backtest_summary.json"
OUTPUT_PHASE5_METRICS = ROOT_DIR / "outputs" / "phase5_metrics_table.csv"
OUTPUT_PHASE3_EDA = ROOT_DIR / "outputs" / "phase3_eda_diagnostics.json"
CHARTS_DIR = ROOT_DIR / "outputs" / "presentation" / "charts"
CHROME_BIN = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"


def load_all_project_outputs() -> dict[str, Any]:
    """Load verified Phase 3, Phase 5, and Phase 6 JSON/CSV outputs."""
    with open(OUTPUT_PROD_REPORT, "r", encoding="utf-8") as f:
        prod = json.load(f)
    with open(OUTPUT_PHASE5_SUMMARY, "r", encoding="utf-8") as f:
        p5_sum = json.load(f)
    p5_met = pd.read_csv(OUTPUT_PHASE5_METRICS)
    with open(OUTPUT_PHASE3_EDA, "r", encoding="utf-8") as f:
        p3_eda = json.load(f)
    return {
        "prod": prod,
        "p5_sum": p5_sum,
        "p5_met": p5_met,
        "p3_eda": p3_eda,
    }


def svg_architecture_diagram() -> str:
    """Figure 1: End-to-end bitemporal architecture & forecasting governance diagram."""
    w, h = 860, 320
    boxes = [
        (18, 36, 152, 232, "#f8fafc", "#1e3a8a", "1. Surse Multi-Instituționale", [
            "• INS TEMPO (PIB, IPI, IPC)",
            "• Eurostat / DG ECFIN (ESI)",
            "• BNR & MF (Execuție, Credit)",
            "• BCR PMI (T+1z) & OPCOM",
            "• Open-Meteo HDD/CDD",
            "• Ancore CEE & EA20 / DE",
        ]),
        (190, 36, 152, 232, "#eff6ff", "#1d4ed8", "2. Vintage DB & QA", [
            "• SQLite Bitemporal",
            "  258.288 obs | 410 serii",
            "• 11 Geografii | 23 SHA-256",
            "• Reconciliere INS-Eurostat",
            "  (r = 0,99984)",
            "• Jurnal revizii & look-ahead",
        ]),
        (362, 36, 152, 232, "#f0fdf4", "#15803d", "3. Preprocesare & EDA", [
            "• Corecție climatică (R²=0,90)",
            "• SA + Paște Ortodox",
            "• Mascare COVID 2020 Q2–Q4",
            "• Staționaritate ADF+KPSS",
            "  (83,1% staționare)",
            "• Ragged-edge neatins",
        ]),
        (534, 36, 152, 232, "#fffbeb", "#b45309", "4. Suită Multi-Model", [
            "• Benchmarks: AR(1), SAR(1,4)",
            "• Nowcast: Block-DFM (EM)",
            "• Mixed-Freq: U-MIDAS, Bridge",
            "• BVAR GLP + Lenza-Primiceri",
            "• ML: ElasticNet & Panel CEE",
            "• Growth-at-Risk & MinT",
        ]),
        (706, 36, 140, 232, "#fef2f2", "#b91c1c", "5. Producție & Audit", [
            "• Ensemble Trimmed + InvMSE",
            "• Validare DM / CW / MCS",
            "• Monitorizare Drift 8Q",
            "• Expert Overlay (Pure/Final)",
            "• Dashboard SVG & Audit DB",
            "• Buletin lunar automat",
        ]),
    ]
    lines = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="100%" height="auto" font-family="Helvetica, Arial, sans-serif">'
    ]
    lines.append(f'<rect x="0" y="0" width="{w}" height="{h}" fill="#ffffff"/>')
    lines.append(
        '<defs><marker id="arr" markerWidth="8" markerHeight="8" refX="6" refY="3" orient="auto">'
        '<path d="M0,0 L6,3 L0,6 Z" fill="#334155"/></marker></defs>'
    )
    for i, (x, y, bw, bh, bg, stroke, title, bullets) in enumerate(boxes):
        lines.append(
            f'<rect x="{x}" y="{y}" width="{bw}" height="{bh}" rx="8" fill="{bg}" stroke="{stroke}" stroke-width="1.8"/>'
        )
        lines.append(
            f'<rect x="{x}" y="{y}" width="{bw}" height="28" rx="8" fill="{stroke}"/>'
        )
        lines.append(
            f'<rect x="{x}" y="{y + 18}" width="{bw}" height="10" fill="{stroke}"/>'
        )
        lines.append(
            f'<text x="{x + bw/2:.1f}" y="{y + 18:.1f}" font-size="10.2" font-weight="bold" fill="#ffffff" text-anchor="middle">{html.escape(title)}</text>'
        )
        for j, b in enumerate(bullets):
            lines.append(
                f'<text x="{x + 8}" y="{y + 52 + j * 28}" font-size="9.2" fill="#1e293b">{html.escape(b)}</text>'
            )
        if i < len(boxes) - 1:
            nx = boxes[i + 1][0]
            lines.append(
                f'<line x1="{x + bw + 2}" y1="{y + bh/2:.1f}" x2="{nx - 4}" y2="{y + bh/2:.1f}" stroke="#334155" stroke-width="1.8" marker-end="url(#arr)"/>'
            )

    # Bottom governance ribbon
    lines.append(
        '<rect x="18" y="280" width="828" height="28" rx="6" fill="#0f172a"/>'
    )
    lines.append(
        '<text x="432" y="298" font-size="10.2" font-weight="bold" fill="#f8fafc" text-anchor="middle">'
        'Cadență Operațională Lunară: M1 (sfârșitul lunii 1) → M2 (sfârșitul lunii 2) → M3 (sfârșitul lunii 3) → PRE_FLASH (T+42z, înaintea Semnalului INS T+45z)'
        '</text>'
    )
    lines.append("</svg>")
    return "\n".join(lines)


def svg_phase5_rmse_convergence(p5_summary: dict[str, Any], w: int = 860, h: int = 440) -> str:
    """Figure 2: Pseudo-real-time OOS RMSE convergence across M1 -> PRE_FLASH (Ex-COVID, n=52)."""
    rmse_map = p5_summary.get("ex_covid_rmse_by_stage", {})
    stages = ["M1", "M2", "M3", "PRE_FLASH"]
    stage_labels = ["M1 (T-60z)", "M2 (T-30z)", "M3 (T0)", "PRE_FLASH (T+42z)"]
    series_cfg = [
        ("Ensemble_Trimmed", "#1d4ed8", "Ensemble Trimmed (loc #1 MCS PRE_FLASH)", "3.2", False),
        ("Ensemble_Causal_InvMSE", "#0284c7", "Ensemble Cauzal InvMSE", "2.6", False),
        ("Block_DFM", "#16a34a", "Block-DFM (EM + Kalman)", "2.0", False),
        ("ElasticNet", "#9333ea", "ElasticNet (TimeSeriesCV)", "2.0", False),
        ("Bridge_Exp", "#d97706", "Bridge Utilizări (Bottom-Up)", "1.8", False),
        ("AR1_Benchmark", "#475569", "AR(1) Benchmark", "2.4", True),
    ]

    vals = [
        float(rmse_map[m][s])
        for m, _, _, _, _ in series_cfg
        if m in rmse_map
        for s in stages
        if s in rmse_map[m]
    ]
    y_min = round(min(vals) - 0.04, 2)
    y_max = round(max(vals) + 0.05, 2)

    pad_l, pad_r, pad_t, pad_b = 70, 68, 48, 92
    plot_w = w - pad_l - pad_r
    plot_h = h - pad_t - pad_b

    def x_pos(i: int) -> float:
        return pad_l + (i / (len(stages) - 1)) * plot_w

    def y_pos(v: float) -> float:
        return pad_t + (1.0 - (v - y_min) / max(y_max - y_min, 1e-4)) * plot_h

    lines = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="100%" height="auto" font-family="Helvetica, Arial, sans-serif">',
        f'<rect x="0" y="0" width="{w}" height="{h}" fill="#ffffff"/>',
        f'<text x="{w/2:.1f}" y="24" font-size="14" font-weight="bold" fill="#0f172a" text-anchor="middle">'
        'Convergența RMSE Out-of-Sample pe Fluxul Informațional (2013-Q1 – 2026-Q3, Ex-COVID, n = 52 trimestre)</text>',
    ]

    for t in np.linspace(y_min, y_max, 6):
        yy = y_pos(float(t))
        lines.append(
            f'<line x1="{pad_l}" y1="{yy:.1f}" x2="{w - pad_r}" y2="{yy:.1f}" stroke="#e2e8f0" stroke-width="1"/>'
        )
        lines.append(
            f'<text x="{pad_l - 10}" y="{yy + 4:.1f}" font-size="11" text-anchor="end" fill="#475569">{t:.2f} pp</text>'
        )

    for i, lbl in enumerate(stage_labels):
        xx = x_pos(i)
        lines.append(f'<line x1="{xx:.1f}" y1="{pad_t}" x2="{xx:.1f}" y2="{pad_t + plot_h}" stroke="#f1f5f9" stroke-width="1"/>')
        lines.append(
            f'<text x="{xx:.1f}" y="{pad_t + plot_h + 20}" font-size="11.5" font-weight="bold" text-anchor="middle" fill="#1e293b">{html.escape(lbl)}</text>'
        )

    for m, col, lbl, sw, dashed in series_cfg:
        if m not in rmse_map:
            continue
        pts = [(x_pos(i), y_pos(float(rmse_map[m][s])), float(rmse_map[m][s])) for i, s in enumerate(stages)]
        p_str = " ".join(f"{px:.1f},{py:.1f}" for px, py, _ in pts)
        dash_attr = ' stroke-dasharray="6,4"' if dashed else ""
        lines.append(f'<polyline fill="none" stroke="{col}" stroke-width="{sw}"{dash_attr} points="{p_str}"/>')
        for px, py, val in pts:
            lines.append(f'<circle cx="{px:.1f}" cy="{py:.1f}" r="4.2" fill="{col}" stroke="#ffffff" stroke-width="1.2"/>')
        # End-point label on M1 and PRE_FLASH for highlighted series
        if m in ("Ensemble_Trimmed", "AR1_Benchmark", "Bridge_Exp"):
            lines.append(
                f'<text x="{pts[-1][0] - 6:.1f}" y="{pts[-1][1] - 8:.1f}" font-size="10.5" font-weight="bold" fill="{col}" text-anchor="end">{pts[-1][2]:.3f}</text>'
            )

    # Callout box bottom center-right inside chart
    lines.append(
        f'<rect x="{pad_l + 95}" y="{pad_t + plot_h - 46}" width="510" height="36" rx="6" fill="#eff6ff" stroke="#bfdbfe"/>'
    )
    lines.append(
        f'<text x="{pad_l + 107}" y="{pad_t + plot_h - 30}" font-size="10.2" font-weight="bold" fill="#1e3a8a">'
        'Câștig PRE_FLASH (Ex-COVID): Ensemble_Trimmed = 1,2557 (-7,24% vs AR(1) 1,3538; CW p=0,0111)</text>'
    )
    lines.append(
        f'<text x="{pad_l + 107}" y="{pad_t + plot_h - 16}" font-size="10.0" fill="#1e40af">'
        'Post-COVID (2021–2026): AR(1) eliminat din MCS 90% la M2 (p=0,097) și M3 (p=0,057)</text>'
    )

    # 2-row Legend at bottom
    for idx, (m, col, lbl, _, _) in enumerate(series_cfg):
        row = idx // 3
        col_idx = idx % 3
        lx = pad_l + col_idx * 260
        ly = h - 40 + row * 20
        lines.append(f'<rect x="{lx}" y="{ly - 6}" width="14" height="5" fill="{col}" rx="1"/>')
        lines.append(f'<text x="{lx + 20}" y="{ly}" font-size="10.5" fill="#1e293b">{html.escape(lbl)}</text>')

    lines.append("</svg>")
    return "\n".join(lines)


def svg_t0_model_comparison(prod_report: dict[str, Any], w: int = 860, h: int = 440) -> str:
    """Figure 3: Multi-model comparison for live target quarter T0 (2026-Q4)."""
    t0_q = prod_report["context"]["forecast_quarter"]
    preds = prod_report["t0_model_predictions"]
    items = [(k, float(v)) for k, v in preds.items() if v is not None and np.isfinite(float(v))]
    # Put Ensemble_Pure / Final clearly sorted by value
    items = [(k, v) for k, v in items if k != "Ensemble_Final"] + [("Ensemble_Production (Pure=Final)", float(preds["Ensemble_Final"]))]
    items.sort(key=lambda x: x[1], reverse=True)

    pad_l, pad_r, pad_t, pad_b = 215, 75, 48, 36
    plot_w = w - pad_l - pad_r
    plot_h = h - pad_t - pad_b

    vals = [v for _, v in items] + [0.0]
    v_min = min(vals) - 0.18
    v_max = max(vals) + 0.20

    def x_pos(val: float) -> float:
        return pad_l + ((val - v_min) / max(v_max - v_min, 1e-4)) * plot_w

    zero_x = x_pos(0.0)
    lines = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="100%" height="auto" font-family="Helvetica, Arial, sans-serif">',
        f'<rect x="0" y="0" width="{w}" height="{h}" fill="#ffffff"/>',
        f'<text x="{w/2:.1f}" y="24" font-size="14" font-weight="bold" fill="#0f172a" text-anchor="middle">'
        f'Comparația Nowcast-ului {html.escape(t0_q)} (% QoQ SCA) pe Suita Multi-Model</text>',
    ]

    for tick in np.linspace(round(v_min, 1), round(v_max, 1), 6):
        xt = x_pos(float(tick))
        if pad_l <= xt <= w - pad_r:
            lines.append(f'<line x1="{xt:.1f}" y1="{pad_t}" x2="{xt:.1f}" y2="{pad_t + plot_h}" stroke="#f1f5f9" stroke-width="1"/>')
            lines.append(f'<text x="{xt:.1f}" y="{h - 14}" font-size="10.5" fill="#475569" text-anchor="middle">{tick:+.1f}%</text>')

    lines.append(f'<line x1="{zero_x:.1f}" y1="{pad_t}" x2="{zero_x:.1f}" y2="{pad_t + plot_h}" stroke="#334155" stroke-width="1.5"/>')

    row_h = plot_h / max(len(items), 1)
    for i, (name, val) in enumerate(items):
        cy = pad_t + i * row_h + row_h * 0.16
        bh = row_h * 0.68
        xv = x_pos(val)
        bx = min(zero_x, xv)
        bw = max(abs(xv - zero_x), 2.5)
        is_prod = "Production" in name or name == "Ensemble_Pure"
        is_ens = name.startswith("Ensemble")
        color = "#1d4ed8" if is_prod else ("#0284c7" if is_ens else ("#64748b" if "Benchmark" in name else ("#dc2626" if val < 0 else "#0f766e")))
        lines.append(
            f'<text x="{pad_l - 10}" y="{cy + bh * 0.72:.1f}" font-size="11.5" text-anchor="end" font-weight="{"bold" if is_ens else "normal"}" fill="#0f172a">{html.escape(name)}</text>'
        )
        lines.append(f'<rect x="{bx:.1f}" y="{cy:.1f}" width="{bw:.1f}" height="{bh:.1f}" rx="3" fill="{color}"/>')
        tx = xv + 6 if val >= 0 else xv - 6
        anchor = "start" if val >= 0 else "end"
        lines.append(
            f'<text x="{tx:.1f}" y="{cy + bh * 0.72:.1f}" font-size="11" font-weight="bold" text-anchor="{anchor}" fill="#0f172a">{val:+.2f}%</text>'
        )

    lines.append("</svg>")
    return "\n".join(lines)


def svg_trajectory_and_scenarios(prod_report: dict[str, Any], w: int = 860, h: int = 440) -> str:
    """Figure 4: Quarterly GDP trajectory (2024-Q1..2028-Q4) with BVAR P10-P90 fan & EA20 scenarios."""
    hist = prod_report.get("historical_tail_qoq", {})
    table = prod_report.get("forecast_table", [])
    hist_qs = sorted(q for q in hist.keys() if q >= "2024-Q1")
    fc_qs = [r["quarter"] for r in table]
    all_qs = hist_qs + fc_qs

    bvar_bands = prod_report.get("bvar_fan_bands", {})
    scen = prod_report.get("bvar_scenarios", {})
    adv = scen.get("adverse_ea20", {})
    fav = scen.get("favorable_ea20", {})

    vals_all: list[float] = [float(hist[q]) for q in hist_qs]
    for r in table:
        q = r["quarter"]
        vals_all.extend([float(r["Ensemble_Final"]), float(r["AR1_Benchmark"])])
        if q in bvar_bands:
            vals_all.extend([float(bvar_bands[q]["p10"]), float(bvar_bands[q]["p90"])])
        if q in adv:
            vals_all.append(float(adv[q]))
        if q in fav:
            vals_all.append(float(fav[q]))

    y_min = float(np.floor((min(vals_all) - 0.3) * 2.0) / 2.0)
    y_max = float(np.ceil((max(vals_all) + 0.3) * 2.0) / 2.0)

    pad_l, pad_r, pad_t, pad_b = 64, 30, 48, 76
    plot_w = w - pad_l - pad_r
    plot_h = h - pad_t - pad_b
    n = max(len(all_qs) - 1, 1)

    def x_pos(i: int) -> float:
        return pad_l + (i / n) * plot_w

    def y_pos(v: float) -> float:
        return pad_t + (1.0 - (v - y_min) / max(y_max - y_min, 1e-4)) * plot_h

    idx_map = {q: i for i, q in enumerate(all_qs)}
    lines = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="100%" height="auto" font-family="Helvetica, Arial, sans-serif">',
        f'<rect x="0" y="0" width="{w}" height="{h}" fill="#ffffff"/>',
        f'<text x="{w/2:.1f}" y="24" font-size="14" font-weight="bold" fill="#0f172a" text-anchor="middle">'
        'Traiectoria PIB Real (% QoQ SCA): Istoric INS (2024–2026) &amp; Prognoze (2026-Q4 – 2028-Q4)</text>',
    ]

    for t in np.linspace(y_min, y_max, 7):
        yy = y_pos(float(t))
        stroke = "#64748b" if abs(t) < 1e-6 else "#e2e8f0"
        lines.append(f'<line x1="{pad_l}" y1="{yy:.1f}" x2="{w - pad_r}" y2="{yy:.1f}" stroke="{stroke}" stroke-width="{1.4 if abs(t)<1e-6 else 1.0}"/>')
        lines.append(f'<text x="{pad_l - 8}" y="{yy + 4:.1f}" font-size="10.5" text-anchor="end" fill="#475569">{t:+.1f}%</text>')

    if fc_qs:
        fx0 = x_pos(idx_map[fc_qs[0]]) - 8
        lines.append(f'<rect x="{fx0:.1f}" y="{pad_t}" width="{w - pad_r - fx0:.1f}" height="{plot_h}" fill="#f8fafc"/>')
        lines.append(f'<text x="{fx0 + 10:.1f}" y="{pad_t + 16}" font-size="10" font-weight="bold" fill="#1e3a8a">ORIZONT PROGNOZĂ (Ensemble Production)</text>')

    anchor = [(hist_qs[-1], float(hist[hist_qs[-1]]))] if hist_qs else []
    if fc_qs and hist_qs:
        up = [(x_pos(idx_map[anchor[0][0]]), y_pos(anchor[0][1]))]
        lo = [(x_pos(idx_map[anchor[0][0]]), y_pos(anchor[0][1]))]
        for q in fc_qs:
            if q in bvar_bands:
                up.append((x_pos(idx_map[q]), y_pos(float(bvar_bands[q]["p90"]))))
                lo.append((x_pos(idx_map[q]), y_pos(float(bvar_bands[q]["p10"]))))
        poly = " ".join(f"{px:.1f},{py:.1f}" for px, py in up + list(reversed(lo)))
        lines.append(f'<polygon points="{poly}" fill="#93c5fd" opacity="0.28"/>')

    # Historical
    h_pts = " ".join(f"{x_pos(idx_map[q]):.1f},{y_pos(float(hist[q])):.1f}" for q in hist_qs)
    lines.append(f'<polyline fill="none" stroke="#0f172a" stroke-width="2.8" points="{h_pts}"/>')
    for q in hist_qs:
        lines.append(f'<circle cx="{x_pos(idx_map[q]):.1f}" cy="{y_pos(float(hist[q])):.1f}" r="3.4" fill="#0f172a"/>')

    # Scenarios & AR1
    for path_dict, col, dash, sw in [
        (adv, "#dc2626", ' stroke-dasharray="5,3"', "1.8"),
        (fav, "#16a34a", ' stroke-dasharray="5,3"', "1.8"),
    ]:
        pts = anchor + [(r["quarter"], float(path_dict[r["quarter"]])) for r in table if r["quarter"] in path_dict]
        p_str = " ".join(f"{x_pos(idx_map[q]):.1f},{y_pos(v):.1f}" for q, v in pts)
        lines.append(f'<polyline fill="none" stroke="{col}" stroke-width="{sw}"{dash} points="{p_str}"/>')

    # AR1
    ar_pts = anchor + [(r["quarter"], float(r["AR1_Benchmark"])) for r in table]
    lines.append('<polyline fill="none" stroke="#64748b" stroke-width="1.6" stroke-dasharray="3,3" points="' + " ".join(f"{x_pos(idx_map[q]):.1f},{y_pos(v):.1f}" for q, v in ar_pts) + '"/>')

    # Ensemble Production
    ens_pts = anchor + [(r["quarter"], float(r["Ensemble_Final"])) for r in table]
    lines.append('<polyline fill="none" stroke="#1d4ed8" stroke-width="3.2" points="' + " ".join(f"{x_pos(idx_map[q]):.1f},{y_pos(v):.1f}" for q, v in ens_pts) + '"/>')
    for r in table:
        q = r["quarter"]
        v = float(r["Ensemble_Final"])
        dy_lbl = 16 if q == fc_qs[0] else -10
        lines.append(f'<circle cx="{x_pos(idx_map[q]):.1f}" cy="{y_pos(v):.1f}" r="4.0" fill="#1d4ed8" stroke="#ffffff" stroke-width="1.2"/>')
        lines.append(f'<text x="{x_pos(idx_map[q]):.1f}" y="{y_pos(v) + dy_lbl:.1f}" font-size="9.8" font-weight="bold" fill="#1d4ed8" text-anchor="middle">{v:+.2f}%</text>')

    for i, q in enumerate(all_qs):
        if i % 2 == 0 or q == fc_qs[-1]:
            lines.append(f'<text x="{x_pos(i):.1f}" y="{pad_t + plot_h + 18}" font-size="10" fill="#334155" text-anchor="middle">{html.escape(q)}</text>')

    leg = [
        ("#0f172a", "Realizat INS"),
        ("#1d4ed8", "Ensemble Producție"),
        ("#93c5fd", "Bandă BVAR P10–P90"),
        ("#16a34a", "Scenariu Favorabil EA20"),
        ("#dc2626", "Scenariu Advers EA20"),
        ("#64748b", "AR(1) Benchmark"),
    ]
    for idx, (col, lbl) in enumerate(leg):
        lx = pad_l + (idx % 3) * 255
        ly = h - 30 + (idx // 3) * 18
        lines.append(f'<rect x="{lx}" y="{ly - 6}" width="14" height="5" fill="{col}" rx="1"/>')
        lines.append(f'<text x="{lx + 20}" y="{ly}" font-size="10.2" fill="#1e293b">{html.escape(lbl)}</text>')

    lines.append("</svg>")
    return "\n".join(lines)


def svg_gar_and_mint(prod_report: dict[str, Any], w: int = 860, h: int = 420) -> str:
    """Figure 5: Dual panel — Left: Growth-at-Risk quantiles (2026-Q4); Right: MinT reconciled contributions."""
    t0_q = prod_report["context"]["forecast_quarter"]
    gar = prod_report["growth_at_risk"]
    gq = gar["quantiles"]
    prob_neg = 100.0 * float(gar["prob_contraction_lt_0"])
    mint_pp = prod_report["mint_reconciliation"]["reconciled_pp_contributions"]
    ens_t0 = float(prod_report["overlay_summary"]["final_t0"])

    lines = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="100%" height="auto" font-family="Helvetica, Arial, sans-serif">',
        f'<rect x="0" y="0" width="{w}" height="{h}" fill="#ffffff"/>',
        f'<text x="{w/2:.1f}" y="24" font-size="14" font-weight="bold" fill="#0f172a" text-anchor="middle">'
        f'Riscuri Asimetrice Growth-at-Risk și Reconciliere Ierarhică MinT ({html.escape(t0_q)})</text>',
    ]

    # Left panel: GaR Quantiles (x: 20..420)
    lines.append('<rect x="20" y="42" width="400" height="356" rx="8" fill="#f8fafc" stroke="#e2e8f0"/>')
    lines.append(f'<text x="220" y="64" font-size="12" font-weight="bold" fill="#1e3a8a" text-anchor="middle">A. Distribuția Growth-at-Risk ({html.escape(t0_q)})</text>')
    lines.append(f'<text x="220" y="82" font-size="10.5" fill="#b91c1c" font-weight="bold" text-anchor="middle">Probabilitate Contracție P(PIB &lt; 0) = {prob_neg:.1f}% | Kupiec VaR5% p = 0,810</text>')

    q_items = [("P05 (VaR 5%)", gq["p05"]), ("P10", gq["p10"]), ("P25", gq["p25"]), ("P50 (Mediană)", gq["p50"]), ("P75", gq["p75"]), ("P90", gq["p90"])]
    gx0, gx1 = 165, 398
    vmin_g, vmax_g = min(v for _, v in q_items) - 1.35, max(v for _, v in q_items) + 1.10

    def gx_pos(v: float) -> float:
        return gx0 + ((v - vmin_g) / max(vmax_g - vmin_g, 1e-4)) * (gx1 - gx0)

    zx_g = gx_pos(0.0)
    lines.append(f'<line x1="{zx_g:.1f}" y1="98" x2="{zx_g:.1f}" y2="368" stroke="#334155" stroke-width="1.4"/>')
    for i, (qlbl, qval) in enumerate(q_items):
        cy = 108 + i * 42
        xv = gx_pos(qval)
        bx = min(zx_g, xv)
        bw = max(abs(xv - zx_g), 3.0)
        col = "#dc2626" if qval < 0 else ("#1d4ed8" if "P50" in qlbl else "#0f766e")
        lines.append(f'<text x="115" y="{cy + 18}" font-size="10.5" text-anchor="end" fill="#1e293b">{html.escape(qlbl)}</text>')
        lines.append(f'<rect x="{bx:.1f}" y="{cy + 4}" width="{bw:.1f}" height="20" rx="3" fill="{col}"/>')
        tx = xv + 5 if qval >= 0 else xv - 5
        anc = "start" if qval >= 0 else "end"
        lines.append(f'<text x="{tx:.1f}" y="{cy + 18}" font-size="10.2" font-weight="bold" text-anchor="{anc}" fill="#0f172a">{qval:+.2f}%</text>')

    # Right panel: MinT Expenditure Contributions (x: 440..840)
    lines.append('<rect x="440" y="42" width="400" height="356" rx="8" fill="#f8fafc" stroke="#e2e8f0"/>')
    lines.append(f'<text x="640" y="64" font-size="12" font-weight="bold" fill="#1e3a8a" text-anchor="middle">B. Reconciliere MinT Utilizări (Contribuții pp)</text>')
    lines.append(f'<text x="640" y="82" font-size="10.5" fill="#1e40af" font-weight="bold" text-anchor="middle">Total Reconciliat Exact = Ensemble_Final ({ens_t0:+.2f}% QoQ)</text>')

    comp_labels = {
        "RO_HH_CONS_QOQ": "Consum Gospodării (P31)",
        "RO_GOV_CONS_QOQ": "Consum Guv. (P3_S13)",
        "RO_GFCF_QOQ": "FBCF Investiții (P51G)",
        "RO_EXP_QOQ": "Exporturi (P6)",
        "RO_IMP_QOQ": "Importuri (-P7)",
    }
    m_items = [(comp_labels.get(k, k), float(v)) for k, v in mint_pp.items()] + [("TOTAL PIB RECONS.", ens_t0)]
    mx0, mx1 = 640, 818
    vmin_m = min(v for _, v in m_items) - 0.65
    vmax_m = max(v for _, v in m_items) + 0.55

    def mx_pos(v: float) -> float:
        return mx0 + ((v - vmin_m) / max(vmax_m - vmin_m, 1e-4)) * (mx1 - mx0)

    zx_m = mx_pos(0.0)
    lines.append(f'<line x1="{zx_m:.1f}" y1="98" x2="{zx_m:.1f}" y2="368" stroke="#334155" stroke-width="1.4"/>')
    for i, (mlbl, mval) in enumerate(m_items):
        cy = 108 + i * 42
        xv = mx_pos(mval)
        bx = min(zx_m, xv)
        bw = max(abs(xv - zx_m), 3.0)
        is_tot = "TOTAL" in mlbl
        col = "#1d4ed8" if is_tot else ("#dc2626" if mval < 0 else "#16a34a")
        lines.append(f'<text x="582" y="{cy + 18}" font-size="10.5" font-weight="{"bold" if is_tot else "normal"}" text-anchor="end" fill="#1e293b">{html.escape(mlbl)}</text>')
        lines.append(f'<rect x="{bx:.1f}" y="{cy + 4}" width="{bw:.1f}" height="20" rx="3" fill="{col}"/>')
        tx = xv + 5 if mval >= 0 else xv - 5
        anc = "start" if mval >= 0 else "end"
        lines.append(f'<text x="{tx:.1f}" y="{cy + 18}" font-size="10.5" font-weight="bold" text-anchor="{anc}" fill="#0f172a">{mval:+.2f} pp</text>')

    lines.append("</svg>")
    return "\n".join(lines)


def generate_all_svgs_and_wrappers(out_dir: Path = CHARTS_DIR) -> dict[str, Path]:
    """Generate all 5 SVGs and HTML wrappers for the 4 data charts."""
    data = load_all_project_outputs()
    out_dir.mkdir(parents=True, exist_ok=True)

    svgs = {
        "fig1_architecture": svg_architecture_diagram(),
        "fig2_phase5_rmse": svg_phase5_rmse_convergence(data["p5_sum"], w=860, h=440),
        "fig3_t0_models": svg_t0_model_comparison(data["prod"], w=860, h=440),
        "fig4_trajectory": svg_trajectory_and_scenarios(data["prod"], w=860, h=440),
        "fig5_gar_mint": svg_gar_and_mint(data["prod"], w=860, h=420),
    }

    paths: dict[str, Path] = {}
    for name, svg_txt in svgs.items():
        svg_path = out_dir / f"{name}.svg"
        svg_path.write_text(svg_txt, encoding="utf-8")
        paths[f"{name}_svg"] = svg_path

        if name != "fig1_architecture":
            html_wrap = (
                "<!DOCTYPE html><html><head><meta charset='utf-8'>"
                "<style>html,body{margin:0;padding:12px;background:#fff;display:flex;justify-content:center;align-items:center;height:100vh;box-sizing:border-box;}"
                "svg{width:100%;height:100%;max-width:1360px;max-height:720px;}</style></head><body>"
                f"{svg_txt}</body></html>"
            )
            wrap_path = out_dir / f"{name}.html"
            wrap_path.write_text(html_wrap, encoding="utf-8")
            paths[f"{name}_html"] = wrap_path
    return paths


def render_charts_to_png(out_dir: Path = CHARTS_DIR) -> list[Path]:
    """Rasterize the 4 data chart HTML wrappers into 1400x760 PNGs using Google Chrome headless."""
    generate_all_svgs_and_wrappers(out_dir)
    chart_names = ["fig2_phase5_rmse", "fig3_t0_models", "fig4_trajectory", "fig5_gar_mint"]
    png_paths: list[Path] = []
    for name in chart_names:
        html_p = (out_dir / f"{name}.html").resolve()
        png_p = (out_dir / f"{name}.png").resolve()
        cmd = [
            CHROME_BIN,
            "--headless=new",
            "--disable-gpu",
            "--hide-scrollbars",
            "--window-size=1400,760",
            f"--screenshot={png_p}",
            html_p.as_uri(),
        ]
        subprocess.run(cmd, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        png_paths.append(png_p)
    return png_paths


if __name__ == "__main__":
    p_map = generate_all_svgs_and_wrappers()
    print(f"Generated {len(p_map)} SVG/HTML chart files in {CHARTS_DIR}")
    try:
        pngs = render_charts_to_png()
        print("Rendered PNG charts:", [str(p) for p in pngs])
    except Exception as exc:
        print(f"SVG wrappers ready; Chrome PNG export skipped or failed in current mode: {exc}")
