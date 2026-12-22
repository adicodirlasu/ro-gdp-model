"""Pure-Python self-contained HTML (+ inline SVG) executive dashboard and Markdown bulletin."""

from __future__ import annotations

import html
from pathlib import Path
from typing import Any

import numpy as np


def _fmt(v: Any, digits: int = 2, suffix: str = "") -> str:
    if v is None:
        return "—"
    try:
        fv = float(v)
        if not np.isfinite(fv):
            return "—"
        return f"{fv:.{digits}f}{suffix}"
    except (TypeError, ValueError):
        return html.escape(str(v))


def _svg_trajectory_chart(report: dict[str, Any]) -> str:
    """SVG Chart 1: Quarterly GDP QoQ history + Pure/Final Ensemble + BVAR P10-P90 + Scenarios."""
    hist = report.get("historical_tail_qoq", {})
    table = report.get("forecast_table", [])
    hist_qs = sorted(hist.keys())[-10:]
    fc_qs = [r["quarter"] for r in table]
    all_qs = hist_qs + fc_qs

    bvar_bands = report.get("bvar_fan_bands", {})
    scen = report.get("bvar_scenarios", {})
    adv = scen.get("adverse_ea20", {})
    fav = scen.get("favorable_ea20", {})

    vals_all: list[float] = [float(hist[q]) for q in hist_qs]
    for r in table:
        q = r["quarter"]
        vals_all.extend([float(r["Ensemble_Pure"]), float(r["Ensemble_Final"])])
        if q in bvar_bands:
            vals_all.extend([float(bvar_bands[q]["p10"]), float(bvar_bands[q]["p90"])])
        if q in adv:
            vals_all.append(float(adv[q]))
        if q in fav:
            vals_all.append(float(fav[q]))

    y_min = float(np.floor((min(vals_all) - 0.35) * 2.0) / 2.0)
    y_max = float(np.ceil((max(vals_all) + 0.35) * 2.0) / 2.0)
    if y_max <= y_min:
        y_max = y_min + 2.0

    w, h = 760, 290
    pad_l, pad_r, pad_t, pad_b = 54, 24, 24, 52
    plot_w = w - pad_l - pad_r
    plot_h = h - pad_t - pad_b
    n = max(len(all_qs) - 1, 1)

    def x_pos(idx: int) -> float:
        return pad_l + (idx / n) * plot_w

    def y_pos(val: float) -> float:
        return pad_t + (1.0 - (val - y_min) / (y_max - y_min)) * plot_h

    idx_map = {q: i for i, q in enumerate(all_qs)}
    lines = [
        f'<svg viewBox="0 0 {w} {h}" width="100%" height="auto" role="img" aria-label="Traiectorie PIB QoQ">'
    ]

    # Grid lines
    ticks = np.linspace(y_min, y_max, 6)
    for t in ticks:
        yy = y_pos(float(t))
        stroke = "#cbd5e1" if abs(t) > 1e-6 else "#64748b"
        dash = "" if abs(t) < 1e-6 else ' stroke-dasharray="3,3"'
        lines.append(
            f'<line x1="{pad_l}" y1="{yy:.1f}" x2="{w - pad_r}" y2="{yy:.1f}" stroke="{stroke}" stroke-width="1"{dash}/>'
        )
        lines.append(
            f'<text x="{pad_l - 8}" y="{yy + 4:.1f}" font-size="10" text-anchor="end" fill="#475569">{t:.1f}%</text>'
        )

    # Forecast zone shading
    if fc_qs:
        fx0 = x_pos(idx_map[fc_qs[0]]) - 6
        lines.append(
            f'<rect x="{fx0:.1f}" y="{pad_t}" width="{w - pad_r - fx0:.1f}" height="{plot_h}" fill="#f1f5f9" opacity="0.8"/>'
        )

    # BVAR P10-P90 fan polygon anchored at last actual quarter
    if fc_qs and hist_qs:
        anchor_q = hist_qs[-1]
        anchor_val = float(hist[anchor_q])
        upper_pts = [(x_pos(idx_map[anchor_q]), y_pos(anchor_val))]
        lower_pts = [(x_pos(idx_map[anchor_q]), y_pos(anchor_val))]
        for q in fc_qs:
            if q in bvar_bands:
                upper_pts.append((x_pos(idx_map[q]), y_pos(float(bvar_bands[q]["p90"]))))
                lower_pts.append((x_pos(idx_map[q]), y_pos(float(bvar_bands[q]["p10"]))))
        poly_pts = upper_pts + list(reversed(lower_pts))
        pts_str = " ".join(f"{px:.1f},{py:.1f}" for px, py in poly_pts)
        lines.append(f'<polygon points="{pts_str}" fill="#93c5fd" opacity="0.28"/>')

    # Historical actual polyline
    hist_pts = " ".join(f"{x_pos(idx_map[q]):.1f},{y_pos(float(hist[q])):.1f}" for q in hist_qs)
    lines.append(f'<polyline fill="none" stroke="#0f172a" stroke-width="2.4" points="{hist_pts}"/>')

    anchor_prefix = [(hist_qs[-1], float(hist[hist_qs[-1]]))] if hist_qs else []

    # Adverse & Favorable scenarios
    if adv:
        pts = anchor_prefix + [(r["quarter"], float(adv[r["quarter"]])) for r in table if r["quarter"] in adv]
        p_str = " ".join(f"{x_pos(idx_map[q]):.1f},{y_pos(v):.1f}" for q, v in pts)
        lines.append(f'<polyline fill="none" stroke="#dc2626" stroke-width="1.5" stroke-dasharray="4,3" points="{p_str}"/>')
    if fav:
        pts = anchor_prefix + [(r["quarter"], float(fav[r["quarter"]])) for r in table if r["quarter"] in fav]
        p_str = " ".join(f"{x_pos(idx_map[q]):.1f},{y_pos(v):.1f}" for q, v in pts)
        lines.append(f'<polyline fill="none" stroke="#16a34a" stroke-width="1.5" stroke-dasharray="4,3" points="{p_str}"/>')

    # Ensemble Pure & Ensemble Final
    pure_pts = anchor_prefix + [(r["quarter"], float(r["Ensemble_Pure"])) for r in table]
    final_pts = anchor_prefix + [(r["quarter"], float(r["Ensemble_Final"])) for r in table]
    lines.append(
        '<polyline fill="none" stroke="#1d4ed8" stroke-width="2.6" points="'
        + " ".join(f"{x_pos(idx_map[q]):.1f},{y_pos(v):.1f}" for q, v in pure_pts)
        + '"/>'
    )
    lines.append(
        '<polyline fill="none" stroke="#d97706" stroke-width="2.2" stroke-dasharray="5,3" points="'
        + " ".join(f"{x_pos(idx_map[q]):.1f},{y_pos(v):.1f}" for q, v in final_pts)
        + '"/>'
    )

    # Forecast dots and X labels (every 2nd quarter)
    for i, q in enumerate(all_qs):
        xx = x_pos(i)
        if i % 2 == 0 or q in (hist_qs[-1] if hist_qs else "", fc_qs[0] if fc_qs else "", fc_qs[-1] if fc_qs else ""):
            lines.append(
                f'<text x="{xx:.1f}" y="{h - 22}" font-size="9.5" text-anchor="middle" fill="#475569">{html.escape(q)}</text>'
            )
    for r in table:
        q = r["quarter"]
        lines.append(
            f'<circle cx="{x_pos(idx_map[q]):.1f}" cy="{y_pos(float(r["Ensemble_Final"])):.1f}" r="3.2" fill="#1d4ed8"/>'
        )

    # Compact legend at bottom
    leg_items = [
        ("#0f172a", "Realizat INS"),
        ("#1d4ed8", "Ensemble Pure"),
        ("#d97706", "Ensemble Final"),
        ("#93c5fd", "BVAR P10-P90"),
        ("#dc2626", "Scenariu Advers"),
        ("#16a34a", "Scenariu Favorabil"),
    ]
    lx = pad_l
    for col, lbl in leg_items:
        lines.append(f'<rect x="{lx}" y="{h - 12}" width="10" height="4" fill="{col}"/>')
        lines.append(f'<text x="{lx + 14}" y="{h - 8}" font-size="9.5" fill="#334155">{html.escape(lbl)}</text>')
        lx += 112

    lines.append("</svg>")
    return "\n".join(lines)


def _svg_t0_model_bars(report: dict[str, Any]) -> str:
    """SVG Chart 2: Horizontal bar comparison across all models for T0."""
    preds = report.get("t0_model_predictions", {})
    items = [(k, float(v)) for k, v in preds.items() if v is not None and np.isfinite(float(v))]
    items.sort(key=lambda x: x[1], reverse=True)

    w, h = 520, max(240, 26 * len(items) + 44)
    pad_l, pad_r, pad_t, pad_b = 155, 58, 16, 24
    plot_w = w - pad_l - pad_r

    vals = [v for _, v in items] + [0.0]
    v_min = min(vals) - 0.15
    v_max = max(vals) + 0.15
    if v_max <= v_min:
        v_max = v_min + 1.0

    def x_pos(val: float) -> float:
        return pad_l + ((val - v_min) / (v_max - v_min)) * plot_w

    zero_x = x_pos(0.0)
    lines = [
        f'<svg viewBox="0 0 {w} {h}" width="100%" height="auto" role="img" aria-label="Comparatie Modele T0">'
    ]
    lines.append(
        f'<line x1="{zero_x:.1f}" y1="{pad_t}" x2="{zero_x:.1f}" y2="{h - pad_b}" stroke="#475569" stroke-width="1.2"/>'
    )

    row_h = (h - pad_t - pad_b) / max(len(items), 1)
    for i, (name, val) in enumerate(items):
        cy = pad_t + i * row_h + row_h * 0.2
        bar_h = row_h * 0.6
        xv = x_pos(val)
        bx = min(zero_x, xv)
        bw = max(abs(xv - zero_x), 2.0)
        is_ens = name.startswith("Ensemble")
        color = "#1d4ed8" if is_ens else ("#64748b" if "Benchmark" in name else "#0284c7")
        lines.append(
            f'<text x="{pad_l - 8}" y="{cy + bar_h * 0.72:.1f}" font-size="10.5" text-anchor="end" font-weight="{"700" if is_ens else "400"}" fill="#1e293b">{html.escape(name)}</text>'
        )
        lines.append(
            f'<rect x="{bx:.1f}" y="{cy:.1f}" width="{bw:.1f}" height="{bar_h:.1f}" rx="2" fill="{color}"/>'
        )
        tx = xv + 5 if val >= 0 else xv - 5
        anchor = "start" if val >= 0 else "end"
        lines.append(
            f'<text x="{tx:.1f}" y="{cy + bar_h * 0.72:.1f}" font-size="10" text-anchor="{anchor}" fill="#0f172a">{val:+.2f}%</text>'
        )

    lines.append("</svg>")
    return "\n".join(lines)


def _svg_phase5_convergence(drift: dict[str, Any]) -> str:
    """SVG Chart 3: Phase 5 RMSE convergence M1 -> M2 -> M3 -> PRE_FLASH (Ex-COVID)."""
    rmse_map = drift.get("phase5_ex_covid_rmse_by_stage", {})
    stages = ["M1", "M2", "M3", "PRE_FLASH"]
    series_cfg = [
        ("Ensemble_Trimmed", "#1d4ed8", "Ensemble Trimmed", "2.6"),
        ("Ensemble_Causal_InvMSE", "#0284c7", "Ensemble InvMSE", "2.2"),
        ("Block_DFM", "#16a34a", "Block-DFM", "1.8"),
        ("ElasticNet", "#9333ea", "ElasticNet", "1.8"),
        ("AR1_Benchmark", "#64748b", "AR(1) Benchmark", "2.0"),
    ]

    vals = [
        float(rmse_map[m][s])
        for m, _, _, _ in series_cfg
        if m in rmse_map
        for s in stages
        if s in rmse_map[m]
    ]
    y_min = min(vals) - 0.04 if vals else 1.2
    y_max = max(vals) + 0.04 if vals else 1.5

    w, h = 520, 260
    pad_l, pad_r, pad_t, pad_b = 52, 24, 20, 48
    plot_w = w - pad_l - pad_r
    plot_h = h - pad_t - pad_b

    def x_pos(i: int) -> float:
        return pad_l + (i / (len(stages) - 1)) * plot_w

    def y_pos(v: float) -> float:
        return pad_t + (1.0 - (v - y_min) / max(y_max - y_min, 1e-4)) * plot_h

    lines = [
        f'<svg viewBox="0 0 {w} {h}" width="100%" height="auto" role="img" aria-label="Convergenta RMSE Faza 5">'
    ]
    for t in np.linspace(y_min, y_max, 5):
        yy = y_pos(float(t))
        lines.append(
            f'<line x1="{pad_l}" y1="{yy:.1f}" x2="{w - pad_r}" y2="{yy:.1f}" stroke="#e2e8f0" stroke-width="1"/>'
        )
        lines.append(
            f'<text x="{pad_l - 8}" y="{yy + 4:.1f}" font-size="10" text-anchor="end" fill="#475569">{t:.2f}</text>'
        )

    for i, s in enumerate(stages):
        lines.append(
            f'<text x="{x_pos(i):.1f}" y="{h - 24}" font-size="10.5" font-weight="600" text-anchor="middle" fill="#334155">{s}</text>'
        )

    lx = pad_l
    for m, col, lbl, sw in series_cfg:
        if m not in rmse_map:
            continue
        pts = [(x_pos(i), y_pos(float(rmse_map[m][s]))) for i, s in enumerate(stages) if s in rmse_map[m]]
        p_str = " ".join(f"{px:.1f},{py:.1f}" for px, py in pts)
        dash = ' stroke-dasharray="4,3"' if m == "AR1_Benchmark" else ""
        lines.append(f'<polyline fill="none" stroke="{col}" stroke-width="{sw}"{dash} points="{p_str}"/>')
        for px, py in pts:
            lines.append(f'<circle cx="{px:.1f}" cy="{py:.1f}" r="3.0" fill="{col}"/>')
        lines.append(f'<rect x="{lx}" y="{h - 11}" width="9" height="4" fill="{col}"/>')
        lines.append(f'<text x="{lx + 12}" y="{h - 7}" font-size="9" fill="#334155">{html.escape(lbl)}</text>')
        lx += 94

    lines.append("</svg>")
    return "\n".join(lines)


def build_html_dashboard(report: dict[str, Any], out_path: str | Path) -> Path:
    """Render self-contained Romanian executive HTML dashboard."""
    ctx = report["context"]
    drift = report["monitoring"]["drift"]
    vin = report["monitoring"]["vintage"]
    ov = report["overlay_summary"]
    ann_final = report["annual_gdp"]["ensemble_final"]["annual_growth_pct"]
    carry_2027 = report["annual_gdp"]["ensemble_final"].get("carry_over_into_2027_pp")
    gar = report["growth_at_risk"]

    t0_q = ctx["forecast_quarter"]
    t0_row = next((r for r in report["forecast_table"] if r["quarter"] == t0_q), {})

    svg_traj = _svg_trajectory_chart(report)
    svg_bars = _svg_t0_model_bars(report)
    svg_conv = _svg_phase5_convergence(drift)

    # Tables HTML
    news_rows = "".join(
        f"<tr><td>{html.escape(str(r.get('news_block', r.get('step', ''))))} ({int(r.get('indicators_updated_count', 0))} ser.)</td>"
        f"<td class='num'>{_fmt(r.get('nowcast_after', r.get('forecast')), 4)}%</td>"
        f"<td class='num'>{float(r.get('impact_pp', r.get('news_pp', 0.0))):+.4f} pp</td></tr>"
        for r in report.get("news_decomposition", [])
    )
    mint_pp = report.get("mint_reconciliation", {}).get("reconciled_pp_contributions", {})
    mint_gr = report.get("mint_reconciliation", {}).get("reconciled_components_growth", {})
    mint_rows = "".join(
        f"<tr><td>{html.escape(k)}</td><td class='num'>{_fmt(mint_gr.get(k), 2)}%</td><td class='num'>{_fmt(v, 3)} pp</td></tr>"
        for k, v in mint_pp.items()
    )

    gar_q = gar.get("quantiles", {})
    gar_val5 = report["monitoring"]["drift"].get("gar_validation", {})
    gar_kupiec_p = gar_val5.get("var_05_kupiec", {}).get("p_value")

    drift_rows = "".join(
        f"<tr><td>{html.escape(r['model'])}</td>"
        f"<td class='num'>{_fmt(r['full_ex_covid_rmse'], 4)}</td>"
        f"<td class='num'>{_fmt(r['trailing_8q_rmse'], 4)}</td>"
        f"<td class='num'>{_fmt(r['drift_ratio'], 3)}</td>"
        f"<td>{'Da' if r['in_mcs_90'] else 'Nu'} ({_fmt(r['mcs_p_value'], 3)})</td>"
        f"<td><span class='badge badge-{r['status'].lower()}'>{html.escape(r['status'])}</span></td></tr>"
        for r in drift.get("drift_table", [])
        if r["stage"] == "PRE_FLASH"
    )

    overlay_rows = "".join(
        f"<tr><td>{html.escape(o['overlay_id'])}</td>"
        f"<td>{html.escape(o['target_quarter'])}</td>"
        f"<td class='num'>{float(o['delta_pp']):+.2f} pp</td>"
        f"<td>{html.escape(o['category'])}</td>"
        f"<td><span class='badge badge-{html.escape(o['status'])}'>{html.escape(o['status'].upper())}</span></td>"
        f"<td>{html.escape(o['rationale'])}</td></tr>"
        for o in ov.get("all_overlays", [])
    ) or "<tr><td colspan='6'>Nicio intrare in registrul de overlay-uri.</td></tr>"

    fc_rows = "".join(
        f"<tr><td><strong>{html.escape(r['quarter'])}</strong></td>"
        f"<td class='num'><strong>{_fmt(r['Ensemble_Pure'], 2)}%</strong></td>"
        f"<td class='num'><strong>{_fmt(r['Ensemble_Final'], 2)}%</strong></td>"
        f"<td class='num'>{float(r.get('Overlay_Delta_pp', 0.0)):+.2f}</td>"
        f"<td class='num'>{_fmt(r.get('BVAR_GLP'), 2)}%</td>"
        f"<td class='num'>{_fmt(r.get('BVAR_P10'), 2)}% .. {_fmt(r.get('BVAR_P90'), 2)}%</td>"
        f"<td class='num'>{_fmt(r.get('AR1_Benchmark'), 2)}%</td></tr>"
        for r in report.get("forecast_table", [])
    )

    html_doc = f"""<!DOCTYPE html>
<html lang="ro">
<head>
<meta charset="utf-8"/>
<meta name="viewport" content="width=device-width, initial-scale=1"/>
<title>Dashboard Prognoză PIB România — {html.escape(t0_q)}</title>
<style>
  :root {{ --bg: #f8fafc; --card: #ffffff; --ink: #0f172a; --muted: #475569; --accent: #1d4ed8; --border: #e2e8f0; }}
  body {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; background: var(--bg); color: var(--ink); margin: 0; padding: 24px; line-height: 1.45; }}
  .container {{ max-width: 1180px; margin: 0 auto; }}
  header {{ background: linear-gradient(135deg, #0f172a, #1e3a8a); color: #fff; padding: 20px 26px; border-radius: 10px; margin-bottom: 18px; display: flex; justify-content: space-between; flex-wrap: wrap; gap: 12px; }}
  header h1 {{ margin: 0 0 4px 0; font-size: 20px; }}
  header .sub {{ font-size: 13px; color: #cbd5e1; }}
  .kpi-grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(210px, 1fr)); gap: 14px; margin-bottom: 18px; }}
  .card {{ background: var(--card); border: 1px solid var(--border); border-radius: 10px; padding: 16px 18px; box-shadow: 0 1px 2px rgba(15,23,42,0.04); }}
  .kpi-label {{ font-size: 12px; color: var(--muted); text-transform: uppercase; letter-spacing: 0.04em; }}
  .kpi-val {{ font-size: 24px; font-weight: 700; color: var(--ink); margin: 4px 0; }}
  .kpi-sub {{ font-size: 12px; color: var(--muted); }}
  .grid-2 {{ display: grid; grid-template-columns: 1fr 1fr; gap: 16px; margin-bottom: 18px; }}
  .full-row {{ margin-bottom: 18px; }}
  h2 {{ font-size: 15px; margin: 0 0 10px 0; color: #1e293b; border-bottom: 1px solid var(--border); padding-bottom: 6px; }}
  table {{ width: 100%; border-collapse: collapse; font-size: 12.5px; }}
  th, td {{ padding: 7px 8px; border-bottom: 1px solid var(--border); text-align: left; }}
  th {{ background: #f1f5f9; font-weight: 600; color: #334155; }}
  td.num {{ text-align: right; font-variant-numeric: tabular-nums; }}
  .badge {{ display: inline-block; padding: 2px 7px; border-radius: 999px; font-size: 11px; font-weight: 600; }}
  .badge-ok, .badge-healthy, .badge-active {{ background: #dcfce7; color: #166534; }}
  .badge-watch, .badge-draft {{ background: #fef9c3; color: #854d0e; }}
  .badge-drift_alert, .badge-expired {{ background: #fee2e2; color: #991b1b; }}
  .note {{ font-size: 12px; color: var(--muted); margin-top: 8px; }}
  @media (max-width: 900px) {{ .grid-2 {{ grid-template-columns: 1fr; }} }}
  @media print {{ body {{ background: #fff; padding: 8px; }} .card {{ break-inside: avoid; }} }}
</style>
</head>
<body>
<div class="container">
  <header>
    <div>
      <h1>Prognoza &amp; Nowcasting PIB România — Pipeline Producție v{html.escape(str(report.get('model_version','6.0.0')))}</h1>
      <div class="sub">Vintage Date: <strong>{html.escape(str(vin.get('latest_vintage_date')))}</strong> | Run ID: <strong>#{html.escape(str(report.get('run_id','DRY-RUN')))}</strong> | Trimestru țintă: <strong>{html.escape(t0_q)}</strong> (Etapă detectată: <strong>{html.escape(ctx['inferred_stage'])}</strong>)</div>
    </div>
    <div style="text-align:right; font-size:12.5px; color:#e2e8f0;">
      <div>Ultim PIB realizat INS: <strong>{html.escape(ctx['last_actual_gdp_q'])} ({_fmt(ctx['last_actual_gdp_val'], 2)}% QoQ)</strong></div>
      <div>Overlay-uri Expert Active: <strong>{len(ov['applied_overlays'])}</strong></div>
    </div>
  </header>

  <section class="kpi-grid">
    <div class="card">
      <div class="kpi-label">Nowcast {html.escape(t0_q)} (QoQ SCA)</div>
      <div class="kpi-val">{_fmt(t0_row.get('Ensemble_Final'), 2, '%')}</div>
      <div class="kpi-sub">Model Pur: {_fmt(t0_row.get('Ensemble_Pure'), 2, '%')} | Δ Expert: {float(t0_row.get('Overlay_Delta_pp', 0.0)):+.2f} pp</div>
    </div>
    <div class="card">
      <div class="kpi-label">Prognoză Anuală PIB (%)</div>
      <div class="kpi-val">{_fmt(ann_final.get('2026'), 2, '%')} <span style="font-size:14px;color:#64748b;">(2026)</span></div>
      <div class="kpi-sub">2027: <strong>{_fmt(ann_final.get('2027'), 2, '%')}</strong> | 2028: <strong>{_fmt(ann_final.get('2028'), 2, '%')}</strong> | Carry-Over 2027: {_fmt(carry_2027, 2, ' pp')}</div>
    </div>
    <div class="card">
      <div class="kpi-label">Growth-at-Risk ({html.escape(t0_q)})</div>
      <div class="kpi-val">{_fmt(100.0 * float(gar.get('prob_contraction_lt_0', 0.0)), 1, '%')} <span style="font-size:13px;color:#64748b;">P(PIB &lt; 0)</span></div>
      <div class="kpi-sub">VaR 5%: {_fmt(gar_q.get('p05'), 2, '%')} | Mediana P50: {_fmt(gar_q.get('p50'), 2, '%')} | Kupiec VaR5% p={_fmt(gar_kupiec_p, 3)}</div>
    </div>
    <div class="card">
      <div class="kpi-label">Monitorizare Drift &amp; Vintage</div>
      <div class="kpi-val"><span class="badge badge-{drift['overall_drift_status'].lower()}">{html.escape(drift['overall_drift_status'])}</span></div>
      <div class="kpi-sub">Serii SQLite: {vin.get('total_series')} ({vin.get('total_observations'):,} obs) | Alerte revizii: {vin.get('revision_alert_count')}</div>
    </div>
  </section>

  <section class="card full-row">
    <h2>1. Traiectoria Trimestrială PIB QoQ (%) — Realizat vs. Prognoze, Benzi BVAR P10–P90 și Scenarii EA20</h2>
    {svg_traj}
  </section>

  <section class="grid-2">
    <div class="card">
      <h2>2. Comparație Multi-Model pentru Nowcast {html.escape(t0_q)}</h2>
      {svg_bars}
    </div>
    <div class="card">
      <h2>3. Convergența RMSE Pseudo-Real-Time (Faza 5, Ex-COVID)</h2>
      {svg_conv}
    </div>
  </section>

  <section class="card full-row">
    <h2>4. Tabel Oficial de Prognoză ({html.escape(str(report['forecast_table'][0]['quarter']))} – {html.escape(str(report['forecast_table'][-1]['quarter']))})</h2>
    <table>
      <thead><tr><th>Trimestru</th><th class="num">Ensemble Pur</th><th class="num">Ensemble Final</th><th class="num">Overlay Δ</th><th class="num">BVAR Necondiționat</th><th class="num">BVAR P10 – P90</th><th class="num">AR(1) Benchmark</th></tr></thead>
      <tbody>{fc_rows}</tbody>
    </table>
  </section>

  <section class="grid-2">
    <div class="card">
      <h2>5. Block-DFM News Decomposition ({html.escape(t0_q)})</h2>
      <table>
        <thead><tr><th>Pas informațional</th><th class="num">Prognoză DFM</th><th class="num">Impact News</th></tr></thead>
        <tbody>{news_rows or "<tr><td colspan='3'>Nedisponibil</td></tr>"}</tbody>
      </table>
    </div>
    <div class="card">
      <h2>6. Reconciliere MinT pe Utilizări ({html.escape(t0_q)})</h2>
      <table>
        <thead><tr><th>Componentă</th><th class="num">Creștere Reconciliată</th><th class="num">Contribuție (pp)</th></tr></thead>
        <tbody>{mint_rows}</tbody>
      </table>
    </div>
  </section>

  <section class="grid-2">
    <div class="card">
      <h2>7. Audit Drift &amp; Validare Statistică (PRE_FLASH, ultimii 8Q vs complet)</h2>
      <table>
        <thead><tr><th>Model</th><th class="num">RMSE Full</th><th class="num">RMSE 8Q</th><th class="num">Raport</th><th>MCS 90%</th><th>Status</th></tr></thead>
        <tbody>{drift_rows}</tbody>
      </table>
      <p class="note">{html.escape(drift['bvar_pit_warning'])}</p>
    </div>
    <div class="card">
      <h2>8. Registru Guvernanță — Expert Judgment Overlay</h2>
      <table>
        <thead><tr><th>ID</th><th>Trim.</th><th class="num">Delta</th><th>Cat.</th><th>Status</th><th>Justificare</th></tr></thead>
        <tbody>{overlay_rows}</tbody>
      </table>
      <p class="note">Audit ex-post Value-Added: eșantion evaluat n={report['overlay_value_added_audit']['n_evaluated']} trimestre.</p>
    </div>
  </section>
</div>
</body>
</html>
"""
    path = Path(out_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(html_doc, encoding="utf-8")
    return path


def build_markdown_bulletin(report: dict[str, Any], out_path: str | Path) -> Path:
    """Render concise Romanian executive forecast bulletin in Markdown."""
    ctx = report["context"]
    t0_q = ctx["forecast_quarter"]
    t0_row = next((r for r in report["forecast_table"] if r["quarter"] == t0_q), {})
    ann_final = report["annual_gdp"]["ensemble_final"]["annual_growth_pct"]
    carry_2027 = report["annual_gdp"]["ensemble_final"].get("carry_over_into_2027_pp")
    gar = report["growth_at_risk"]
    ov = report["overlay_summary"]
    drift = report["monitoring"]["drift"]
    vin = report["monitoring"]["vintage"]
    gar_q = gar.get("quantiles", {})

    md = f"""# Buletin Lunar de Prognoză a PIB-ului României — {t0_q}

**Run ID:** `{report.get('run_id', 'DRY-RUN')}` | **Vintage DB:** `{vin.get('latest_vintage_date')}` | **Etapă calendaristică:** `{ctx['inferred_stage']}`  
**Ultimul PIB realizat (INS):** `{ctx['last_actual_gdp_q']}` = `{_fmt(ctx['last_actual_gdp_val'], 2)}%` QoQ SCA

---

## 1. Semnal Sintetic și Prognoză Anuală

- **Nowcast `{t0_q}` (`Ensemble_Pure`):** **`{_fmt(t0_row.get('Ensemble_Pure'), 2)}%`** QoQ
- **Nowcast `{t0_q}` (`Ensemble_Final`):** **`{_fmt(t0_row.get('Ensemble_Final'), 2)}%`** QoQ (Overlay activ: `{float(t0_row.get('Overlay_Delta_pp', 0.0)):+.2f} pp`; `{len(ov['applied_overlays'])}` intervenții active)
- **Prognoză creștere anuală PIB (Ensemble Final):**
  - **2026:** **`{_fmt(ann_final.get('2026'), 2)}%`**
  - **2027:** **`{_fmt(ann_final.get('2027'), 2)}%`** *(Carry-Over statistic din 2026: `{_fmt(carry_2027, 2)} pp`)*
  - **2028:** **`{_fmt(ann_final.get('2028'), 2)}%`**
- **Risc de contracție (`Growth-at-Risk`, `{t0_q}`):** **`{_fmt(100.0 * float(gar.get('prob_contraction_lt_0', 0.0)), 1)}%`** (`P05 = {_fmt(gar_q.get('p05'), 2)}%`, `P50 = {_fmt(gar_q.get('p50'), 2)}%`, `P90 = {_fmt(gar_q.get('p90'), 2)}%`)

---

## 2. Traiectoria Trimestrială Completă

| Trimestru | `Ensemble_Pure` | `Ensemble_Final` | `Overlay_Delta_pp` | `BVAR_GLP` | `BVAR_P10..P90` | `AR1_Benchmark` |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
"""
    for r in report["forecast_table"]:
        md += (
            f"| `{r['quarter']}` | `{_fmt(r['Ensemble_Pure'], 4)}%` | `{_fmt(r['Ensemble_Final'], 4)}%` | "
            f"`{float(r.get('Overlay_Delta_pp', 0.0)):+.4f}` | `{_fmt(r.get('BVAR_GLP'), 4)}%` | "
            f"`{_fmt(r.get('BVAR_P10'), 2)}..{_fmt(r.get('BVAR_P90'), 2)}%` | `{_fmt(r.get('AR1_Benchmark'), 4)}%` |\n"
        )

    md += f"""
---

## 3. Stare Monitorizare, Drift și Guvernanță

- **Status global drift (`PRE_FLASH` / `M3`, ultimii 8Q vs Faza 5 Ex-COVID):** **`{drift['overall_drift_status']}`**
- **Alerte revizii istorice în `macro_vintage.sqlite`:** `{vin.get('revision_alert_count')}` alerte detectate (`{vin.get('total_observations')}` observații, `{vin.get('total_series')}` serii).
- **Dashboard vizual complet:** [dashboard_pib_romania.html](file:///Users/adicodirlasu/Library/CloudStorage/OneDrive-Personal/My%20Work/Professional/AI/GDP%20Model/Gemini/outputs/production/dashboard_pib_romania.html)
"""
    path = Path(out_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(md, encoding="utf-8")
    return path
