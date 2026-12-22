"""Pure-Python ECMA-376 OOXML PowerPoint (.pptx) builder for the 14-slide Romania GDP deck.
Zero third-party PPTX dependencies required; embeds high-DPI PNG charts cleanly via IHDR dimensions.
"""

from __future__ import annotations

import datetime as dt
import json
import struct
import zipfile
from pathlib import Path
from typing import Any
from xml.sax.saxutils import escape

import pandas as pd

ROOT_DIR = Path(__file__).resolve().parents[1]
PROD_REPORT = ROOT_DIR / "outputs" / "production" / "latest_forecast_report.json"
P5_SUMMARY = ROOT_DIR / "outputs" / "phase5_backtest_summary.json"
P5_METRICS = ROOT_DIR / "outputs" / "phase5_metrics_table.csv"
CHARTS_DIR = ROOT_DIR / "outputs" / "presentation" / "charts"
PPTX_OUT = ROOT_DIR / "prezentare_model_pib_romania.pptx"

SLIDE_W = 12192000  # 13.333 in (16:9 widescreen) in EMU
SLIDE_H = 6858000   # 7.5 in in EMU
EMU_PER_PX = 9525   # 96 DPI approx


def _png_size(path: Path) -> tuple[int, int]:
    data = path.read_bytes()
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError(f"{path} is not a valid PNG")
    w, h = struct.unpack(">II", data[16:24])
    return int(w), int(h)


def _xml_header() -> str:
    return '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'


class _SlideBuilder:
    """Helper to compose OOXML shapes, cards, tables, and pictures for one slide."""

    def __init__(self, slide_idx: int) -> None:
        self.slide_idx = slide_idx
        self.shapes: list[str] = []
        self.images: list[tuple[str, Path]] = []  # (rId, png_path)
        self._id_counter = 2

    def _next_id(self) -> int:
        val = self._id_counter
        self._id_counter += 1
        return val

    def add_rect(
        self,
        x: int,
        y: int,
        w: int,
        h: int,
        fill_hex: str,
        line_hex: str | None = None,
        line_w: int = 12700,
        rounded: bool = False,
    ) -> None:
        sid = self._next_id()
        prst = "roundRect" if rounded else "rect"
        ln_xml = (
            f'<a:ln w="{line_w}"><a:solidFill><a:srgbClr val="{line_hex}"/></a:solidFill></a:ln>'
            if line_hex
            else '<a:ln><a:noFill/></a:ln>'
        )
        self.shapes.append(
            f'<p:sp>'
            f'<p:nvSpPr><p:cNvPr id="{sid}" name="Rect{sid}"/><p:cNvSpPr/><p:nvPr/></p:nvSpPr>'
            f'<p:spPr>'
            f'<a:xfrm><a:off x="{x}" y="{y}"/><a:ext cx="{w}" cy="{h}"/></a:xfrm>'
            f'<a:prstGeom prst="{prst}"><a:avLst/></a:prstGeom>'
            f'<a:solidFill><a:srgbClr val="{fill_hex}"/></a:solidFill>'
            f'{ln_xml}'
            f'</p:spPr>'
            f'<p:txBody><a:bodyPr/><a:lstStyle/><a:p/></p:txBody>'
            f'</p:sp>'
        )

    def add_textbox(
        self,
        x: int,
        y: int,
        w: int,
        h: int,
        paragraphs: list[dict[str, Any]],
        fill_hex: str | None = None,
        line_hex: str | None = None,
        rounded: bool = False,
        pad: tuple[int, int, int, int] = (91440, 68580, 91440, 68580),
        valign: str = "t",
    ) -> None:
        sid = self._next_id()
        prst = "roundRect" if rounded else "rect"
        fill_xml = (
            f'<a:solidFill><a:srgbClr val="{fill_hex}"/></a:solidFill>'
            if fill_hex
            else "<a:noFill/>"
        )
        ln_xml = (
            f'<a:ln w="12700"><a:solidFill><a:srgbClr val="{line_hex}"/></a:solidFill></a:ln>'
            if line_hex
            else "<a:ln><a:noFill/></a:ln>"
        )

        p_xmls = []
        for p in paragraphs:
            text = escape(str(p.get("text", "")))
            sz = int(p.get("size", 14) * 100)
            bold = ' b="1"' if p.get("bold", False) else ""
            italic = ' i="1"' if p.get("italic", False) else ""
            color = p.get("color", "0F172A")
            align = p.get("align", "l")
            spc_after = int(p.get("space_after", 4) * 100)
            font = p.get("font", "Calibri")
            bullet = p.get("bullet", False)
            if bullet:
                p_pr = (
                    f'<a:pPr algn="{align}" marL="228600" indent="-171450">'
                    f'<a:spcAft><a:spcPts val="{spc_after}"/></a:spcAft>'
                    f'<a:buClr><a:srgbClr val="{color}"/></a:buClr>'
                    f'<a:buChar char="•"/>'
                    f"</a:pPr>"
                )
            else:
                p_pr = (
                    f'<a:pPr algn="{align}">'
                    f'<a:spcAft><a:spcPts val="{spc_after}"/></a:spcAft>'
                    f'<a:buNone/>'
                    f"</a:pPr>"
                )
            p_xmls.append(
                f"<a:p>{p_pr}"
                f'<a:r><a:rPr lang="ro-RO" sz="{sz}"{bold}{italic} dirty="0">'
                f'<a:solidFill><a:srgbClr val="{color}"/></a:solidFill>'
                f'<a:latin typeface="{font}"/><a:ea typeface="{font}"/><a:cs typeface="{font}"/>'
                f"</a:rPr><a:t>{text}</a:t></a:r>"
                f"</a:p>"
            )

        l_ins, t_ins, r_ins, b_ins = pad
        self.shapes.append(
            f"<p:sp>"
            f'<p:nvSpPr><p:cNvPr id="{sid}" name="Txt{sid}"/><p:cNvSpPr txBox="1"/><p:nvPr/></p:nvSpPr>'
            f"<p:spPr>"
            f'<a:xfrm><a:off x="{x}" y="{y}"/><a:ext cx="{w}" cy="{h}"/></a:xfrm>'
            f'<a:prstGeom prst="{prst}"><a:avLst/></a:prstGeom>'
            f"{fill_xml}{ln_xml}"
            f"</p:spPr>"
            f"<p:txBody>"
            f'<a:bodyPr wrap="square" anchor="{valign}" lIns="{l_ins}" tIns="{t_ins}" rIns="{r_ins}" bIns="{b_ins}"/>'
            f"<a:lstStyle/>"
            f'{"".join(p_xmls)}'
            f"</p:txBody>"
            f"</p:sp>"
        )

    def add_kpi_card(
        self,
        x: int,
        y: int,
        w: int,
        h: int,
        label: str,
        value: str,
        sub: str,
        accent_hex: str = "1D4ED8",
    ) -> None:
        self.add_rect(x, y, w, h, fill_hex="FFFFFF", line_hex="CBD5E1", rounded=True)
        self.add_rect(x, y, w, 68000, fill_hex=accent_hex, line_hex=None, rounded=False)
        self.add_textbox(
            x + 40000,
            y + 95000,
            w - 80000,
            h - 120000,
            [
                {"text": label.upper(), "size": 9.5, "bold": True, "color": "475569", "space_after": 3},
                {"text": value, "size": 22, "bold": True, "color": accent_hex, "space_after": 3},
                {"text": sub, "size": 10, "color": "334155", "space_after": 0},
            ],
            pad=(45720, 22860, 45720, 22860),
        )

    def add_table(
        self,
        x: int,
        y: int,
        w: int,
        h: int,
        headers: list[str],
        rows: list[list[str]],
        col_widths: list[int] | None = None,
        font_pt: float = 10.0,
        right_align_cols: set[int] | None = None,
    ) -> None:
        sid = self._next_id()
        n_cols = len(headers)
        n_rows = 1 + len(rows)
        if col_widths is None:
            cw = w // n_cols
            col_widths = [cw] * (n_cols - 1) + [w - cw * (n_cols - 1)]
        row_h = max(h // max(n_rows, 1), 240000)
        ra = right_align_cols or set()

        grid_cols = "".join(f'<a:gridCol w="{cw}"/>' for cw in col_widths)

        def _cell(txt: str, is_hdr: bool, row_i: int, col_i: int) -> str:
            fill = "0F172A" if is_hdr else ("F8FAFC" if row_i % 2 == 1 else "FFFFFF")
            fg = "FFFFFF" if is_hdr else "0F172A"
            bold = ' b="1"' if is_hdr else ""
            algn = "r" if col_i in ra else "l"
            sz = int((font_pt - (0.3 if not is_hdr else 0.0)) * 100)
            return (
                '<a:tc>'
                '<a:txBody><a:bodyPr/><a:lstStyle/>'
                f'<a:p><a:pPr algn="{algn}"/><a:r><a:rPr lang="ro-RO" sz="{sz}"{bold} dirty="0">'
                f'<a:solidFill><a:srgbClr val="{fg}"/></a:solidFill>'
                f'<a:latin typeface="Calibri"/><a:ea typeface="Calibri"/>'
                f'</a:rPr><a:t>{escape(str(txt))}</a:t></a:r></a:p>'
                '</a:txBody>'
                f'<a:tcPr marL="68580" marR="68580" marT="40000" marB="40000" anchor="ctr">'
                '<a:lnB w="6350"><a:solidFill><a:srgbClr val="CBD5E1"/></a:solidFill></a:lnB>'
                f'<a:solidFill><a:srgbClr val="{fill}"/></a:solidFill>'
                '</a:tcPr>'
                '</a:tc>'
            )

        tr_xmls = [
            f'<a:tr h="{row_h}">' + "".join(_cell(hd, True, 0, ci) for ci, hd in enumerate(headers)) + "</a:tr>"
        ]
        for ri, r in enumerate(rows, start=1):
            tr_xmls.append(
                f'<a:tr h="{row_h}">' + "".join(_cell(val, False, ri, ci) for ci, val in enumerate(r)) + "</a:tr>"
            )

        self.shapes.append(
            "<p:graphicFrame>"
            f'<p:nvGraphicFramePr><p:cNvPr id="{sid}" name="Tbl{sid}"/><p:cNvGraphicFramePr><a:graphicFrameLocks noGrp="1"/></p:cNvGraphicFramePr><p:nvPr/></p:nvGraphicFramePr>'
            f'<p:xfrm><a:off x="{x}" y="{y}"/><a:ext cx="{w}" cy="{h}"/></p:xfrm>'
            '<a:graphic><a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/table">'
            '<a:tbl><a:tblPr firstRow="1" bandRow="1"/><a:tblGrid>'
            f"{grid_cols}</a:tblGrid>{''.join(tr_xmls)}</a:tbl>"
            "</a:graphicData></a:graphic>"
            "</p:graphicFrame>"
        )

    def add_image_fit(self, x: int, y: int, max_w: int, max_h: int, png_path: Path) -> None:
        pw, ph = _png_size(png_path)
        scale = min(max_w / pw, max_h / ph)
        cx = int(pw * scale)
        cy = int(ph * scale)
        off_x = x + (max_w - cx) // 2
        off_y = y + (max_h - cy) // 2

        rid = f"rIdImg{len(self.images) + 1}"
        self.images.append((rid, png_path))
        sid = self._next_id()
        self.shapes.append(
            "<p:pic>"
            f'<p:nvPicPr><p:cNvPr id="{sid}" name="{escape(png_path.name)}"/><p:cNvPicPr><a:picLocks noChangeAspect="1"/></p:cNvPicPr><p:nvPr/></p:nvPicPr>'
            "<p:blipFill>"
            f'<a:blip r:embed="{rid}"/>'
            "<a:stretch><a:fillRect/></a:stretch>"
            "</p:blipFill>"
            "<p:spPr>"
            f'<a:xfrm><a:off x="{off_x}" y="{off_y}"/><a:ext cx="{cx}" cy="{cy}"/></a:xfrm>'
            '<a:prstGeom prst="rect"><a:avLst/></a:prstGeom>'
            "</p:spPr>"
            "</p:pic>"
        )

    def add_chrome(self, title: str, subtitle: str, total_slides: int) -> None:
        """Apply consistent navy header bar and clean footer across content slides."""
        self.add_rect(0, 0, SLIDE_W, SLIDE_H, fill_hex="F8FAFC")
        self.add_rect(0, 0, SLIDE_W, 860000, fill_hex="0F172A")
        self.add_rect(0, 860000, SLIDE_W, 45000, fill_hex="1D4ED8")
        self.add_textbox(
            420000,
            95000,
            SLIDE_W - 840000,
            720000,
            [
                {"text": title, "size": 21, "bold": True, "color": "FFFFFF", "space_after": 2},
                {"text": subtitle, "size": 11.5, "color": "CBD5E1", "space_after": 0},
            ],
            pad=(0, 0, 0, 0),
        )
        # Footer
        self.add_rect(0, SLIDE_H - 360000, SLIDE_W, 360000, fill_hex="F1F5F9")
        self.add_textbox(
            420000,
            SLIDE_H - 320000,
            9000000,
            280000,
            [{"text": "Sistem Hibrid de Nowcasting & Prognoză PIB România (v6.0.0) | Vintage DB 2026-12-06", "size": 9.5, "color": "64748B"}],
            pad=(0, 0, 0, 0),
        )
        self.add_textbox(
            SLIDE_W - 1400000,
            SLIDE_H - 320000,
            980000,
            280000,
            [{"text": f"Slide {self.slide_idx} / {total_slides}", "size": 9.5, "bold": True, "color": "1E3A8A", "align": "r"}],
            pad=(0, 0, 0, 0),
        )

    def to_xml(self) -> str:
        return (
            _xml_header()
            + '<p:sld xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
            + 'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" '
            + 'xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main">'
            + "<p:cSld><p:spTree>"
            + '<p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr>'
            + '<p:grpSpPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="0" cy="0"/><a:chOff x="0" y="0"/><a:chExt cx="0" cy="0"/></a:xfrm></p:grpSpPr>'
            + "".join(self.shapes)
            + "</p:spTree></p:cSld>"
            + '<p:clrMapOvr><a:masterClrMapping/></p:clrMapOvr>'
            + "</p:sld>"
        )


def _fmt_ro(val: Any, digits: int = 2, sign: bool = False) -> str:
    fv = float(val)
    s = f"{fv:+.{digits}f}" if sign else f"{fv:.{digits}f}"
    return s.replace(".", ",")


def build_presentation(out_path: Path = PPTX_OUT) -> Path:
    with open(PROD_REPORT, "r", encoding="utf-8") as f:
        prod = json.load(f)
    with open(P5_SUMMARY, "r", encoding="utf-8") as f:
        p5_sum = json.load(f)
    p5_met = pd.read_csv(P5_METRICS)

    total_slides = 14
    slides: list[_SlideBuilder] = []

    # ------------------------------------------------------------------
    # SLIDE 1: Cover
    # ------------------------------------------------------------------
    s1 = _SlideBuilder(1)
    s1.add_rect(0, 0, SLIDE_W, SLIDE_H, fill_hex="0F172A")
    s1.add_rect(0, 4800000, SLIDE_W, 55000, fill_hex="1D4ED8")
    s1.add_textbox(
        700000,
        750000,
        SLIDE_W - 1400000,
        3600000,
        [
            {"text": "PROIECT END-TO-END DE MACROECONOMIE APLICATĂ (FAZELE 1–6)", "size": 12, "bold": True, "color": "93C5FD", "space_after": 12},
            {"text": "Sistem Hibrid Bitemporal de Nowcasting și Prognoză a PIB-ului României", "size": 31, "bold": True, "color": "FFFFFF", "space_after": 14},
            {"text": "Block-DFM · U-MIDAS · Bridge MinT · BVAR Lenza–Primiceri · ElasticNet · Panel CEE · Growth-at-Risk", "size": 15, "color": "CBD5E1", "space_after": 22},
            {"text": "Echipa de Prognoză Macroeconomică | Decembrie 2026 | Versiune Producție v6.0.0", "size": 12.5, "color": "94A3B8"},
        ],
        pad=(0, 0, 0, 0),
    )
    t0_q = prod["context"]["forecast_quarter"]
    t0_val = _fmt_ro(prod["overlay_summary"]["final_t0"], 2, sign=True)
    ann_f = prod["annual_gdp"]["ensemble_final"]["annual_growth_pct"]
    cards_s1 = [
        ("Depozit Bitemporal", "258.288 obs", "410 serii · 11 geografii · SHA-256"),
        ("Backtest Pseudo-Real-Time", "55Q × 4 Etape", "220 evaluări · -7,24% RMSE vs AR1"),
        (f"Nowcast Live {t0_q}", f"{t0_val}% QoQ", "Ensemble Pure=Final · Stage M2"),
        ("Prognoză Anuală 2027", f"{_fmt_ro(ann_f['2027'], 2, sign=True)}%", f"2026: {_fmt_ro(ann_f['2026'],2)}% | Carry-Over +1,39 pp"),
    ]
    cw = 2580000
    gap = 200000
    x0 = 700000
    for i, (lbl, val, sub) in enumerate(cards_s1):
        s1.add_kpi_card(x0 + i * (cw + gap), 5150000, cw, 1280000, lbl, val, sub, accent_hex="2563EB")
    slides.append(s1)

    # ------------------------------------------------------------------
    # SLIDE 2: Motivatie & Problema Ragged-Edge
    # ------------------------------------------------------------------
    s2 = _SlideBuilder(2)
    s2.add_chrome("1. Motivație Economică și Problema Ragged-Edge", "De ce prognoza PIB-ului României necesită o arhitectură hibridă multi-model", total_slides)
    s2.add_textbox(
        420000, 1120000, 5600000, 5150000,
        [
            {"text": "Provocări Structurale Specifice României", "size": 16, "bold": True, "color": "1E3A8A", "space_after": 10},
            {"text": "Decalaj publicare INS Semnal (T+45z) față de semnale lunare soft (T-2z..T+1z) și EA20/DE Flash (T+30z).", "size": 13, "bullet": True, "space_after": 8},
            {"text": "Asimetria capetelor de serie (ragged-edge): în luna M1 lipsesc atât PIB-ul Q-1, cât și datele hard pe 2 luni.", "size": 13, "bullet": True, "space_after": 8},
            {"text": "Volatilitate agricolă ridicată în T3: necesitatea monitorizării paralele a PIB Non-Agricol ca semnal ciclic curat.", "size": 13, "bullet": True, "space_after": 8},
            {"text": "Efecte mobile de Paște Ortodox și regim termic: cer corecție econometrică dedicată pe seriile brute NSA.", "size": 13, "bullet": True, "space_after": 8},
            {"text": "Ruptură pandemică 2020 Q2–Q4: distorsionează estimatorii OLS/VAR clasici dacă nu este scalată explicit.", "size": 13, "bullet": True, "space_after": 8},
        ],
        fill_hex="FFFFFF", line_hex="CBD5E1", rounded=True, pad=(180000, 180000, 180000, 150000),
    )
    s2.add_table(
        6250000, 1120000, 5520000, 3850000,
        ["Etapă Calendar", "Disponibilitate PIB", "Disponibilitate Lunară", "Orizont"],
        [
            ["M1 (sfârșitul lunii 1)", "RO PIB Q-2; EA20 Q-1", "Soft/Fin M1; Fast Q-1 M3; Hard Q-1 M2", "h = 2 vs Q-2"],
            ["M2 (sfârșitul lunii 2)", "RO Flash Q-1 (T+45z)", "Soft M2; Fast M1; Hard Q-1 M3", "h = 1 vs Q-1"],
            ["M3 (sfârșitul lunii 3)", "RO Q-1 complet", "Soft M3; Fast M2; Hard M1", "h = 1 vs Q-1"],
            ["PRE_FLASH (~T+42z)", "RO Q-1; EA20/DE Q (T+30z)", "Soft, Fast & Hard complete M1–M3", "Pre-Semnal INS"],
        ],
        col_widths=[1450000, 1450000, 1770000, 850000],
        font_pt=10.0,
    )
    s2.add_textbox(
        6250000, 5150000, 5520000, 1120000,
        [
            {"text": "Criterii Obiective de Validare (Faza 1 → Faza 5)", "size": 13, "bold": True, "color": "1D4ED8", "space_after": 4},
            {"text": "Testare strict cauzală pe 55 trimestre (2013-Q1 – 2026-Q3) × 4 etape folosind DM-HLN, Clark–West, MCS 90%, CRPS, PIT și Kupiec POF.", "size": 11.5, "color": "334155"},
        ],
        fill_hex="EFF6FF", line_hex="93C5FD", rounded=True, pad=(140000, 120000, 140000, 120000),
    )
    slides.append(s2)

    # ------------------------------------------------------------------
    # SLIDE 3: Arhitectura in 5 Straturi
    # ------------------------------------------------------------------
    s3 = _SlideBuilder(3)
    s3.add_chrome("2. Soluția Propusă: Arhitectura End-to-End în 5 Straturi", "Separare strictă între date istorice vintage, modele cantitative pure și judecată de expert", total_slides)
    layers = [
        ("1. Ingestie & QA", "1E3A8A", ["INS CON104Q / Eurostat", "BNR, MF, BCR PMI, OPCOM", "Open-Meteo HDD/CDD", "23/23 verificări SHA-256"]),
        ("2. Vintage DB", "1D4ED8", ["SQLite Bitemporal", "258.288 obs | 410 serii", "Fără suprascriere istoric", "Jurnal alerte revizii"]),
        ("3. Preprocesare", "15803D", ["Climă electricitate R²=0,90", "SA + Paște Ortodox", "ADF+KPSS (83,1% OK)", "Fără interpolări ragged"]),
        ("4. Suită 9 Modele", "B45309", ["AR(1)/SAR, U-MIDAS, Bridge", "Block-DFM EM + News", "BVAR GLP + Lenza-Primiceri", "ElasticNet, Panel CEE, GaR"]),
        ("5. Producție v6", "B91C1C", ["Ensemble Trimmed + InvMSE", "MinT & GaR risc de coadă", "Drift audit ultimii 8Q", "Overlay audit Pure/Final"]),
    ]
    lw = 2160000
    lgap = 140000
    lx0 = 420000
    for idx, (title, col, bullets) in enumerate(layers):
        bx = lx0 + idx * (lw + lgap)
        s3.add_rect(bx, 1180000, lw, 4150000, fill_hex="FFFFFF", line_hex=col, line_w=19050, rounded=True)
        s3.add_rect(bx, 1180000, lw, 460000, fill_hex=col)
        s3.add_textbox(bx + 60000, 1250000, lw - 120000, 340000, [{"text": title, "size": 14, "bold": True, "color": "FFFFFF", "align": "ctr"}], pad=(0, 0, 0, 0))
        s3.add_textbox(bx + 80000, 1780000, lw - 160000, 3400000, [{"text": b, "size": 12.2, "bullet": True, "color": "1E293B", "space_after": 12} for b in bullets], pad=(60000, 40000, 60000, 40000))
    s3.add_textbox(
        420000, 5540000, SLIDE_W - 840000, 740000,
        [{"text": "Principiu de Guvernanță: Codul modelelor cantitative (Ensemble_Pure) rămâne imun la intervenții manuale; orice ajustare de expert (Ensemble_Final) se aplică exclusiv declarativ în config/expert_overlays.yaml și este logată în SQLite.", "size": 12.5, "bold": True, "color": "0F172A", "align": "ctr"}],
        fill_hex="EFF6FF", line_hex="2563EB", rounded=True, valign="ctr",
    )
    slides.append(s3)

    # ------------------------------------------------------------------
    # SLIDE 4: Date & Preprocesare (Fazele 2-3)
    # ------------------------------------------------------------------
    s4 = _SlideBuilder(4)
    s4.add_chrome("3. Date, Preprocesare Econometrică și Analiză Exploratorie (Fazele 2–3)", "Calitatea datelor și selecția predictorilor exclusiv pe regim Ex-COVID", total_slides)
    s4.add_table(
        420000, 1120000, 6200000, 3700000,
        ["Serie NSA Ajustată", "Calendar", "F Pre-SA (p)", "F Post-SA (p)"],
        [
            ["RO_REAL_WAGE_BILL", "Mult + Paște", "40,543 (0,000)", "0,072 (0,999)"],
            ["RO_TOURISM_NIGHTS", "Mult + Paște", "38,107 (0,000)", "0,639 (0,794)"],
            ["RO_EXP_GOODS_REAL", "Multiplicativ", "17,974 (0,000)", "0,459 (0,926)"],
            ["RO_RE_TX_BUC_IF", "Mult + Paște", "16,775 (0,000)", "0,165 (0,999)"],
            ["RO_IND_NEW_ORDERS", "Multiplicativ", "15,280 (0,000)", "0,152 (0,999)"],
            ["RO_MF_TVA_REAL", "Mult + Paște", "13,662 (0,000)", "0,517 (0,891)"],
        ],
        col_widths=[2200000, 1300000, 1350000, 1350000],
        font_pt=10.5,
        right_align_cols={2, 3},
    )
    s4.add_textbox(
        6820000, 1120000, 4950000, 5150000,
        [
            {"text": "Concluzii EDA & Preprocesare", "size": 15.5, "bold": True, "color": "1E3A8A", "space_after": 8},
            {"text": "Reconciliere INS CON104Q vs Eurostat: corelație r = 0,99984.", "size": 12.5, "bullet": True, "space_after": 8},
            {"text": "Consum electric ajustat climatic (HDD18/CDD18): R² = 0,9013 (n=108).", "size": 12.5, "bullet": True, "space_after": 8},
            {"text": "Staționaritate (ADF + KPSS): 49/59 serii lunare (83,1%) strict staționare.", "size": 12.5, "bullet": True, "space_after": 8},
            {"text": "Top predictori Ex-COVID: RO_EXP_GOODS_REAL (r = +0,504), RO_UNEMP_SA (-0,508; M1 = -0,466), RO_REAL_WAGE_BILL (+0,403), EA20_IPI (+0,399).", "size": 12.5, "bullet": True, "space_after": 8},
            {"text": "PIB Non-Agricol amplifică semnalul ciclic al sentimentului industrial (RO_CONF_IND_LVL_Z: +0,298 → +0,420).", "size": 12.5, "bullet": True, "space_after": 0},
        ],
        fill_hex="FFFFFF", line_hex="CBD5E1", rounded=True, pad=(160000, 160000, 160000, 140000),
    )
    s4.add_textbox(
        420000, 5020000, 6200000, 1250000,
        [
            {"text": "4 Dataset-uri Exportate Fără Look-Ahead (data/processed/)", "size": 12.5, "bold": True, "color": "15803D", "space_after": 4},
            {"text": "features_monthly_stationary (323×75) · features_monthly_levels_sa (323×59) · features_quarterly_modeling (107×94) · panel_cee_quarterly_modeling (755×30, 7 țări ECE+EA/DE).", "size": 11.2, "color": "334155"},
        ],
        fill_hex="F0FDF4", line_hex="86EFAC", rounded=True, pad=(140000, 120000, 140000, 120000),
    )
    slides.append(s4)

    # ------------------------------------------------------------------
    # SLIDE 5: Suita Multi-Model & Ecuatii
    # ------------------------------------------------------------------
    s5 = _SlideBuilder(5)
    s5.add_chrome("4. Suita Multi-Model și Specificația Econometrică", "Nouă familii complementare pentru acumulare intra-trimestrială și orizont mediu", total_slides)
    s5.add_table(
        420000, 1120000, SLIDE_W - 840000, 5150000,
        ["Model", "Clasă Econometrică", "Ecuație / Mecanism Central", "Rol & Orizont"],
        [
            ["AR(1) & SAR(1,4)", "Benchmark univariat", "y_t = c + φ₁ y_{t-1} + φ₄ y_{t-4} + θ·D_COVID", "Etalon statistic obligatoriu"],
            ["U-MIDAS (RidgeCV)", "Frecvență mixtă directă", "y_t = ρ y_{t-1} + Σ β_{i,m} x_{i,t}^{(m)} + penalizare L2", "Nowcast T0 (mapează M1, M2, M3)"],
            ["Bridge Exp & GVA", "Bottom-Up + MinT", "Ecuații pe 5 utilizări / 5 VAB + proiecție MinT", "Decompoziție contabilă PIB"],
            ["Block-DFM (EM)", "Factori dinamici (32 ser.)", "z_m = Λ f_m + e_m ; f_m = A f_{m-1} + η_m (5 blocuri)", "Nowcast T0..T+1 + News Decomp."],
            ["BVAR GLP + LP", "VAR Bayesian ierarhic", "GLP marginal likelihood (λ*) + scalare Lenza-Primiceri", "Ancoră T+1..T+8 & scenarii EA20"],
            ["ElasticNetCV", "ML Regularizat L1/L2", "47 feature-uri staționare cu TimeSeriesSplit CV (5 fold)", "Selecție automată M2/M3 Post-COVID"],
            ["Panel CEE ML", "HistGB + Ridge (N=696)", "Pooling RO, PL, CZ, HU, BG, DE, EA20 cu efecte fixe", "Validare cross-country regională"],
            ["Growth-at-Risk", "Regresie cuantilică", "Q_τ(y_t | y_{t-1}, DFM_F1, FCI) + rearanjare monotonă", "Cozile VaR 5%/10% & P(PIB < 0)"],
            ["Ensemble Producție", "Trimmed + Causal InvMSE", "50% Trimmed + 50% InvMSE (ponderi ultimii 16Q ex-COVID)", "Prognoză oficială unificată"],
        ],
        col_widths=[2150000, 2100000, 4450000, 2652000],
        font_pt=10.2,
    )
    slides.append(s5)

    # ------------------------------------------------------------------
    # SLIDE 6: Block-DFM, BVAR GLP & Teste Statistice
    # ------------------------------------------------------------------
    s6 = _SlideBuilder(6)
    s6.add_chrome("5. Mecanisme Avansate: Block-DFM, BVAR Lenza–Primiceri și Teste Formale", "Estimare fără scurgeri informaționale și validare riguroasă a ipotezei nule", total_slides)
    s6.add_textbox(
        420000, 1120000, 5600000, 2500000,
        [
            {"text": "Block-DFM (EM + Kalman + News)", "size": 14.5, "bold": True, "color": "1D4ED8", "space_after": 6},
            {"text": "Extrage r=3 factori din 32 serii pe 5 blocuri (Soft, Hard, Muncă, Financiar, Extern), mascând 2020-03..06 în pasul EM.", "size": 11.8, "bullet": True, "space_after": 5},
            {"text": "News Decomposition cuantifică impactul aditiv (pp) al fiecărei noi observații între două repere lunare.", "size": 11.8, "bullet": True},
        ],
        fill_hex="FFFFFF", line_hex="BFDBFE", rounded=True, pad=(140000, 120000, 140000, 100000),
    )
    s6.add_textbox(
        420000, 3800000, 5600000, 2480000,
        [
            {"text": "BVAR(2) GLP + Lenza–Primiceri", "size": 14.5, "bold": True, "color": "0F766E", "space_after": 6},
            {"text": "6 variabile din 2007-Q1 cu ponderi w_t = 1/s_t² (s_t = 8,0 / 6,0 / 2,5 / 1,5 pe 2020-Q2..2021-Q1).", "size": 11.8, "bullet": True, "space_after": 5},
            {"text": "Selecție ierarhică λ* ∈ {0,08..0,65} prin maximizarea verosimilității marginale p(Y|λ).", "size": 11.8, "bullet": True},
        ],
        fill_hex="FFFFFF", line_hex="99F6E4", rounded=True, pad=(140000, 120000, 140000, 100000),
    )
    s6.add_textbox(
        6250000, 1120000, 5520000, 5160000,
        [
            {"text": "Protocol Formal de Validare Statistică (Faza 5)", "size": 15, "bold": True, "color": "0F172A", "space_after": 10},
            {"text": "Diebold–Mariano + HLN (1997): test bilateral & unilateral cu varianță Newey–West HAC pe diferențialul de pierdere SE/AE.", "size": 12.2, "bullet": True, "space_after": 8},
            {"text": "Clark–West (2007): corecție MSPE pentru comparația corectă a modelelor mari imbricate față de AR(1).", "size": 12.2, "bullet": True, "space_after": 8},
            {"text": "Model Confidence Set (Hansen et al. 2011): eliminare secvențială (α = 0,10) prin bootstrap circular pe blocuri de 4Q (B = 1.000).", "size": 12.2, "bullet": True, "space_after": 8},
            {"text": "Evaluare Probabilistică: CRPS empiric exact, uniformitatea PIT (test KS) și testul Kupiec POF pe VaR 5% și VaR 10%.", "size": 12.2, "bullet": True, "space_after": 0},
        ],
        fill_hex="FFFFFF", line_hex="CBD5E1", rounded=True, pad=(160000, 150000, 160000, 130000),
    )
    slides.append(s6)

    # ------------------------------------------------------------------
    # SLIDE 7: Backtesting Pseudo-Real-Time (Figura 2)
    # ------------------------------------------------------------------
    s7 = _SlideBuilder(7)
    s7.add_chrome("6. Rezultate Backtesting Pseudo-Real-Time (2013-Q1 – 2026-Q3)", "Convergența RMSE Ex-COVID (n = 52) pe etapele calendaristice M1 → PRE_FLASH", total_slides)
    s7.add_rect(420000, 1080000, 8100000, 5200000, fill_hex="FFFFFF", line_hex="CBD5E1", rounded=True)
    s7.add_image_fit(480000, 1140000, 7980000, 5080000, CHARTS_DIR / "fig2_phase5_rmse.png")
    s7.add_textbox(
        8720000, 1080000, 3050000, 5200000,
        [
            {"text": "Rezultate Cheie (Ex-COVID)", "size": 14, "bold": True, "color": "1D4ED8", "space_after": 8},
            {"text": "Ensemble_Trimmed scade monoton: 1,3056 (M1) → 1,2940 (M2) → 1,2782 (M3) → 1,2557 (PRE_FLASH).", "size": 11.8, "bullet": True, "space_after": 8},
            {"text": "Reducere eroare vs AR(1): -7,24% Ex-COVID (CW p=0,0111; DM p=0,0887) și -31,68% pe Full Sample.", "size": 11.8, "bullet": True, "space_after": 8},
            {"text": "Loc #1 în MCS 90% (p = 1,000) la M2, M3 și PRE_FLASH.", "size": 11.8, "bullet": True, "space_after": 8},
            {"text": "Acuratețe direcțională: 78,85% semn (InvMSE) și 82,69% accelerare la M2.", "size": 11.8, "bullet": True},
        ],
        fill_hex="FFFFFF", line_hex="CBD5E1", rounded=True, pad=(130000, 130000, 130000, 120000),
    )
    slides.append(s7)

    # ------------------------------------------------------------------
    # SLIDE 8: Subperioade & Regimul Post-COVID
    # ------------------------------------------------------------------
    s8 = _SlideBuilder(8)
    s8.add_chrome("7. Analiză pe Subperioade și Lecții Metodologice din Backtest", "Superioritatea puternică în regimul Post-COVID (2021–2026) și disciplina BVAR necondiționat", total_slides)
    sub_rows_specs = [
        ("Ex_COVID", "PRE_FLASH", "Ensemble_Trimmed"),
        ("Ex_COVID", "PRE_FLASH", "Ensemble_Causal_InvMSE"),
        ("Ex_COVID", "PRE_FLASH", "Block_DFM"),
        ("Pre_COVID", "M1", "Bridge_Exp"),
        ("Post_COVID", "M1", "Ensemble_Causal_InvMSE"),
        ("Post_COVID", "M2", "ElasticNet"),
        ("Post_COVID", "M3", "ElasticNet"),
        ("Post_COVID", "M3", "Ensemble_Trimmed"),
        ("Post_COVID", "M3", "AR1_Benchmark"),
        ("Full_Sample", "PRE_FLASH", "Ensemble_Trimmed"),
    ]
    t8_rows = []
    for sp, st, md in sub_rows_specs:
        r = p5_met[(p5_met["subperiod"] == sp) & (p5_met["stage"] == st) & (p5_met["model"] == md)].iloc[0]
        t8_rows.append([
            f"{sp} (n={int(r['n'])})",
            st,
            md,
            _fmt_ro(r["rmse"], 4),
            _fmt_ro(r["rel_rmse_vs_ar1"], 4),
            _fmt_ro(r["dm_se_p_one"], 4),
            _fmt_ro(r["cw_p_one"], 4),
            f"{'Da' if bool(r['in_mcs_90']) else 'Eliminat'} ({_fmt_ro(r['mcs_p_value'],3)})",
        ])
    s8.add_table(
        420000, 1120000, SLIDE_W - 840000, 3900000,
        ["Subperioadă", "Etapă", "Model", "RMSE", "Rel. AR(1)", "DM p₁", "CW p₁", "MCS 90% (p)"],
        t8_rows,
        col_widths=[1800000, 1150000, 2350000, 1000000, 1100000, 1000000, 1000000, 1952000],
        font_pt=10.0,
        right_align_cols={3, 4, 5, 6, 7},
    )
    s8.add_textbox(
        420000, 5200000, 5600000, 1080000,
        [
            {"text": "Validare Decisivă în Regimul Modern (2021–2026)", "size": 12.5, "bold": True, "color": "15803D", "space_after": 3},
            {"text": "Odată cu seriile moderne (Servicii B2B, Electricitate, Auto), ElasticNet și Ensemble elimină statistic benchmark-ul AR(1) din MCS 90% la M2 și M3.", "size": 11.2, "color": "1E293B"},
        ],
        fill_hex="F0FDF4", line_hex="86EFAC", rounded=True, pad=(120000, 100000, 120000, 100000),
    )
    s8.add_textbox(
        6220000, 5200000, 5550000, 1080000,
        [
            {"text": "Ajustare Arhitecturală din Faza 5 în Producție", "size": 12.5, "bold": True, "color": "B45309", "space_after": 3},
            {"text": "Condiționarea liniară BVAR pe gap-ul EA20 la PRE_FLASH adaugă bias (+0,51 pp); în producție BVAR rulează strict necondiționat.", "size": 11.2, "color": "1E293B"},
        ],
        fill_hex="FFFBEB", line_hex="FCD34D", rounded=True, pad=(120000, 100000, 120000, 100000),
    )
    slides.append(s8)

    # ------------------------------------------------------------------
    # SLIDE 9: Evaluare Probabilistica (CRPS, PIT, GaR)
    # ------------------------------------------------------------------
    s9 = _SlideBuilder(9)
    s9.add_chrome("8. Evaluare Probabilistică: Densitate BVAR vs. Growth-at-Risk OOS", "Calibrare excelentă a cozilor și a intervalelor de risc prin regresie cuantilică", total_slides)
    prob = p5_sum["probabilistic_evaluation"]
    gar_f = p5_sum["gar_oos_evaluation"]["results"]["Full_2015_2026"]
    gar_e = p5_sum["gar_oos_evaluation"]["results"]["Ex_COVID"]
    s9.add_table(
        420000, 1120000, SLIDE_W - 840000, 3200000,
        ["Model Probabilistic & Eșantion", "CRPS", "CRPS AR(1)", "Acop. 50%", "Acop. 80%", "Test Calibrare (KS / Kupiec)"],
        [
            ["BVAR_GLP (M1, Ex-COVID n=52)", _fmt_ro(prob["M1"]["Ex_COVID"]["bvar_crps_mean"],4), "—", "80,8%", "96,2%", "PIT std=0,185 (sub-dispersat)"],
            ["BVAR_GLP (M2/M3, Ex-COVID n=52)", _fmt_ro(prob["M2"]["Ex_COVID"]["bvar_crps_mean"],4), _fmt_ro(prob["M2"]["Ex_COVID"]["ar1_crps_mean"],4), "82,7%", "94,2%", f"KS p={_fmt_ro(prob['M2']['Ex_COVID']['bvar_pit']['ks_p_value'],3)}"],
            ["BVAR_GLP (PRE_FLASH, Ex-COVID n=52)", _fmt_ro(prob["PRE_FLASH"]["Ex_COVID"]["bvar_crps_mean"],4), _fmt_ro(prob["PRE_FLASH"]["Ex_COVID"]["ar1_crps_mean"],4), "46,2%", "76,9%", "PIT std=0,290 (țintă 0,289)"],
            ["Growth-at-Risk (Full 2015–2026, n=47)", _fmt_ro(gar_f["mean_gar_crps"],4), "—", "55,3%", "80,9%", f"Kupiec VaR5% p={_fmt_ro(gar_f['var_05_kupiec']['p_value'],3)}; VaR10% p={_fmt_ro(gar_f['var_10_kupiec']['p_value'],3)}"],
            ["Growth-at-Risk (Ex-COVID, n=44)", _fmt_ro(gar_e["mean_gar_crps"],4), "0,7944", "59,1%", "86,4%", f"Kupiec VaR5% p={_fmt_ro(gar_e['var_05_kupiec']['p_value'],3)}; VaR10% p={_fmt_ro(gar_e['var_10_kupiec']['p_value'],3)}"],
        ],
        col_widths=[3400000, 1100000, 1200000, 1100000, 1100000, 3452000],
        font_pt=10.5,
        right_align_cols={1, 2, 3, 4},
    )
    s9.add_kpi_card(420000, 4620000, 3620000, 1600000, "Acoperire P10–P90 (GaR Full)", "80,85%", "Țintă nominală exactă = 80,0% (47Q)", accent_hex="15803D")
    s9.add_kpi_card(4280000, 4620000, 3620000, 1600000, "Test Kupiec POF (VaR 5% / 10%)", "p = 0,810 / 0,885", "Rată empirică 4,26% și 10,64% (calibrare optimă)", accent_hex="1D4ED8")
    s9.add_kpi_card(8140000, 4620000, 3632000, 1600000, "CRPS GaR (Ex-COVID)", "0,7532", "Depășește AR(1) Gaussian (0,7944) și BVAR", accent_hex="7C3AED")
    slides.append(s9)

    # ------------------------------------------------------------------
    # SLIDE 10: Nowcast Live 2026-Q4 & News Decomposition (Figura 3)
    # ------------------------------------------------------------------
    s10 = _SlideBuilder(10)
    s10.add_chrome("9. Prognoza Live 2026-Q4 și Block-DFM News Decomposition", "Etapă curentă M2 (date lunare până la 2026-11; ultim PIB realizat 2026-Q3 = +2,10% QoQ)", total_slides)
    s10.add_rect(420000, 1080000, 7700000, 5200000, fill_hex="FFFFFF", line_hex="CBD5E1", rounded=True)
    s10.add_image_fit(480000, 1140000, 7580000, 5080000, CHARTS_DIR / "fig3_t0_models.png")

    w_c = prod["ensemble_weights_causal"]
    s10.add_textbox(
        8320000, 1080000, 3450000, 2650000,
        [
            {"text": "Ponderi Cauzale Faza 5 (PRE_FLASH)", "size": 13.5, "bold": True, "color": "1D4ED8", "space_after": 6},
            {"text": f"Block_DFM: {_fmt_ro(100*w_c['Block_DFM'],2)}% | U_MIDAS: {_fmt_ro(100*w_c['U_MIDAS'],2)}%", "size": 11.5, "bullet": True, "space_after": 4},
            {"text": f"ElasticNet: {_fmt_ro(100*w_c['ElasticNet'],2)}% | BVAR_GLP: {_fmt_ro(100*w_c['BVAR_GLP'],2)}%", "size": 11.5, "bullet": True, "space_after": 4},
            {"text": f"Bridge_Exp: {_fmt_ro(100*w_c['Bridge_Exp'],2)}% | Blend cu Trimmed 50/50.", "size": 11.5, "bullet": True, "space_after": 6},
            {"text": "Ensemble Pure = Ensemble Final = +0,47% QoQ.", "size": 12.2, "bold": True, "color": "0F172A"},
        ],
        fill_hex="FFFFFF", line_hex="BFDBFE", rounded=True, pad=(130000, 120000, 130000, 100000),
    )
    news_steps = prod.get("news_decomposition", [])
    news_tbl_rows = [
        [r["news_block"], str(r["indicators_updated_count"]), f"{_fmt_ro(r['impact_pp'], 4, sign=True)} pp"]
        for r in news_steps
    ] + [["TOTAL NEWS (09→11)", str(sum(r["indicators_updated_count"] for r in news_steps)), f"{_fmt_ro(prod['news_summary']['total_news_revision_pp'], 4, sign=True)} pp"]]
    s10.add_table(
        8320000, 3880000, 3450000, 2400000,
        ["Bloc Știri DFM", "Serii", "Impact"],
        news_tbl_rows,
        col_widths=[1900000, 650000, 900000],
        font_pt=9.5,
        right_align_cols={1, 2},
    )
    slides.append(s10)

    # ------------------------------------------------------------------
    # SLIDE 11: Traiectorie 2026-Q4 .. 2028-Q4 & Anual (Figura 4)
    # ------------------------------------------------------------------
    s11 = _SlideBuilder(11)
    s11.add_chrome("10. Traiectoria Trimestrială (2026-Q4 – 2028-Q4), Anual & Scenarii EA20", "Efectul de bază apasă anul 2026 (-0,20%), dar lasă un carry-over pozitiv (+1,39 pp) în 2027", total_slides)
    s11.add_rect(420000, 1080000, SLIDE_W - 840000, 3920000, fill_hex="FFFFFF", line_hex="CBD5E1", rounded=True)
    s11.add_image_fit(480000, 1120000, SLIDE_W - 960000, 3840000, CHARTS_DIR / "fig4_trajectory.png")

    ann_adv = prod["annual_gdp"]["adverse_ea20"]["annual_growth_pct"]
    ann_fav = prod["annual_gdp"]["favorable_ea20"]["annual_growth_pct"]
    s11.add_kpi_card(420000, 5140000, 2720000, 1180000, "PIB Anual 2026", f"{_fmt_ro(ann_f['2026'],2)}%", "Efect de bază 2025Q4 (-1,5%)", accent_hex="64748B")
    s11.add_kpi_card(3290000, 5140000, 2720000, 1180000, "PIB Anual 2027", f"{_fmt_ro(ann_f['2027'],2,sign=True)}%", f"Carry-Over: {_fmt_ro(prod['annual_gdp']['ensemble_final']['carry_over_into_2027_pp'],2,sign=True)} pp", accent_hex="1D4ED8")
    s11.add_kpi_card(6160000, 5140000, 2720000, 1180000, "PIB Anual 2028", f"{_fmt_ro(ann_f['2028'],2,sign=True)}%", "Convergență potențial BVAR+AR1", accent_hex="0F766E")
    s11.add_kpi_card(9030000, 5140000, 2742000, 1180000, "Coridor Scenarii 2027", f"{_fmt_ro(ann_adv['2027'],2)}% .. {_fmt_ro(ann_fav['2027'],2)}%", "Advers EA20 vs Favorabil EA20", accent_hex="B45309")
    slides.append(s11)

    # ------------------------------------------------------------------
    # SLIDE 12: Growth-at-Risk & MinT Reconciliation (Figura 5)
    # ------------------------------------------------------------------
    s12 = _SlideBuilder(12)
    s12.add_chrome("11. Growth-at-Risk și Reconciliere Ierarhică MinT (2026-Q4)", "Cuantificarea riscurilor asimetrice și coerența contabilă a componentelor de utilizări", total_slides)
    s12.add_rect(420000, 1080000, SLIDE_W - 840000, 4220000, fill_hex="FFFFFF", line_hex="CBD5E1", rounded=True)
    s12.add_image_fit(480000, 1120000, SLIDE_W - 960000, 4140000, CHARTS_DIR / "fig5_gar_mint.png")
    s12.add_textbox(
        420000, 5440000, SLIDE_W - 840000, 860000,
        [{"text": "Sinteză Risc & Structură: Distribuția GaR indică o probabilitate de contracție de 38,6% (VaR 5% = -3,39%, Mediană = +0,56%), iar reconcilierea MinT atribuie creșterea (+0,47% QoQ) investițiilor FBCF (+0,95 pp) și consumului gospodăriilor (+0,41 pp), parțial compensate de importuri (-0,87 pp).", "size": 12, "color": "0F172A"}],
        fill_hex="EFF6FF", line_hex="93C5FD", rounded=True, valign="ctr",
    )
    slides.append(s12)

    # ------------------------------------------------------------------
    # SLIDE 13: Operationalizare & Guvernanta (Faza 6)
    # ------------------------------------------------------------------
    s13 = _SlideBuilder(13)
    s13.add_chrome("12. Operaționalizare Automată, Monitorizare Drift și Expert Overlay (Faza 6)", "Sistem gata de producție cu o singură comandă CLI și trasabilitate SQLite completă", total_slides)
    s13.add_textbox(
        420000, 1120000, 5650000, 5150000,
        [
            {"text": "Pipeline de Producție & Automatizare", "size": 15, "bold": True, "color": "1D4ED8", "space_after": 8},
            {"text": "Orchestrator unic: python3 src/run_production_pipeline.py (execuție completă în 2,14s).", "size": 12.2, "bullet": True, "space_after": 7},
            {"text": "Detecție automată a etapei (M1..PRE_FLASH) și acoperirii pe blocuri.", "size": 12.2, "bullet": True, "space_after": 7},
            {"text": "Logging SQLite non-distructiv: forecast_runs, forecast_values și expert_overlays_audit (fără atingerea celor 258.288 observații).", "size": 12.2, "bullet": True, "space_after": 7},
            {"text": "Monitorizare drift: raport RMSE ultimii 8Q vs complet (status HEALTHY) + alerte revizii PIB >= 0,25 pp.", "size": 12.2, "bullet": True, "space_after": 7},
            {"text": "Suita de teste automate (unittest): 4/4 teste trecute în 0,024s; dashboard SVG offline (24 KB).", "size": 12.2, "bullet": True},
        ],
        fill_hex="FFFFFF", line_hex="CBD5E1", rounded=True, pad=(160000, 150000, 160000, 130000),
    )
    s13.add_table(
        6300000, 1120000, 5470000, 2800000,
        ["Overlay ID", "Trimestru", "Delta", "Status"],
        [
            [o["overlay_id"], o["target_quarter"], f"{float(o['delta_pp']):+.2f} pp", o["status"].upper()]
            for o in prod["overlay_summary"]["all_overlays"]
        ],
        col_widths=[1950000, 1200000, 1150000, 1170000],
        font_pt=10.5,
        right_align_cols={2},
    )
    s13.add_textbox(
        6300000, 4120000, 5470000, 2150000,
        [
            {"text": "Regulile Protocolului Expert Overlay", "size": 13.5, "bold": True, "color": "B91C1C", "space_after": 6},
            {"text": "1. Doar intrările cu status = active modifică Ensemble_Final.", "size": 11.8, "space_after": 4},
            {"text": "2. Limită maximă de siguranță ±3,0 pp (avertisment > ±1,5 pp).", "size": 11.8, "space_after": 4},
            {"text": "3. Audit semestrial ex-post Value-Added of Judgment (RMSE Final vs Pure).", "size": 11.8},
        ],
        fill_hex="FEF2F2", line_hex="FCA5A5", rounded=True, pad=(140000, 120000, 140000, 120000),
    )
    slides.append(s13)

    # ------------------------------------------------------------------
    # SLIDE 14: Concluzii & Roadmap
    # ------------------------------------------------------------------
    s14 = _SlideBuilder(14)
    s14.add_chrome("13. Concluzii Generale și Direcții Viitoare de Cercetare", "Un sistem validat statistic, transparent și pregătit pentru ciclul lunar de prognoză", total_slides)
    s14.add_textbox(
        420000, 1120000, 5600000, 5150000,
        [
            {"text": "Contribuții Demonstate Empiric", "size": 15.5, "bold": True, "color": "15803D", "space_after": 10},
            {"text": "Ansamblul Trimmed + InvMSE bate consistent AR(1) (CW p=0,011 Ex-COVID; -31,7% RMSE pe eșantion complet).", "size": 12.5, "bullet": True, "space_after": 8},
            {"text": "Validare decisivă post-COVID: ElasticNet (1,194 pp) și Ensemble elimină AR(1) din MCS 90%.", "size": 12.5, "bullet": True, "space_after": 8},
            {"text": "Growth-at-Risk livrează probabilități de recesiune și cuantile de coadă calibrate statistic (Kupiec p > 0,81).", "size": 12.5, "bullet": True, "space_after": 8},
            {"text": "Guvernanță completă Faza 6: lucrare de cercetare PDF, dashboard offline SVG și audit SQLite.", "size": 12.5, "bullet": True},
        ],
        fill_hex="FFFFFF", line_hex="86EFAC", rounded=True, pad=(160000, 160000, 160000, 140000),
    )
    s14.add_textbox(
        6220000, 1120000, 5550000, 5150000,
        [
            {"text": "Extensii Viitoare Recomandate (v7.0+)", "size": 15.5, "bold": True, "color": "1E3A8A", "space_after": 10},
            {"text": "Integrare nativă de înaltă frecvență (zilnic/săptămânal) pe seriile OPCOM & ROBOR prin sg-LASSO-MIDAS.", "size": 12.5, "bullet": True, "space_after": 8},
            {"text": "Evaluare duală pe vintage-uri reale INS Semnal (T+45z) vs. Definitiv (T+2Y) pe măsură ce baza SQLite acumulează descărcări lunare.", "size": 12.5, "bullet": True, "space_after": 8},
            {"text": "Density pooling între BVAR și Growth-at-Risk + calibrare conformală dinamică pentru îmbunătățirea CRPS pe termen mediu.", "size": 12.5, "bullet": True, "space_after": 12},
            {"text": "Comandă rapidă operațională:", "size": 12, "bold": True, "color": "0F172A", "space_after": 3},
            {"text": "python3 src/run_production_pipeline.py --run-ingest --run-preprocess", "size": 11.2, "font": "Courier New", "color": "1D4ED8"},
        ],
        fill_hex="EFF6FF", line_hex="93C5FD", rounded=True, pad=(160000, 160000, 160000, 140000),
    )
    slides.append(s14)

    # ------------------------------------------------------------------
    # Assemble ECMA-376 ZIP Archive
    # ------------------------------------------------------------------
    slide_overrides = "\n".join(
        f'  <Override PartName="/ppt/slides/slide{i}.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.slide+xml"/>'
        for i in range(1, total_slides + 1)
    )
    content_types = (
        _xml_header()
        + '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">\n'
        + '  <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>\n'
        + '  <Default Extension="xml" ContentType="application/xml"/>\n'
        + '  <Default Extension="png" ContentType="image/png"/>\n'
        + '  <Override PartName="/ppt/presentation.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.presentation.main+xml"/>\n'
        + '  <Override PartName="/ppt/slideMasters/slideMaster1.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.slideMaster+xml"/>\n'
        + '  <Override PartName="/ppt/slideLayouts/slideLayout1.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.slideLayout+xml"/>\n'
        + '  <Override PartName="/ppt/theme/theme1.xml" ContentType="application/vnd.openxmlformats-officedocument.theme+xml"/>\n'
        + '  <Override PartName="/ppt/presProps.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.presProps+xml"/>\n'
        + '  <Override PartName="/ppt/viewProps.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.viewProps+xml"/>\n'
        + '  <Override PartName="/ppt/tableStyles.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.tableStyles+xml"/>\n'
        + '  <Override PartName="/docProps/core.xml" ContentType="application/vnd.openxmlformats-package.core-properties+xml"/>\n'
        + '  <Override PartName="/docProps/app.xml" ContentType="application/vnd.openxmlformats-officedocument.extended-properties+xml"/>\n'
        + slide_overrides + "\n"
        + "</Types>"
    )

    root_rels = (
        _xml_header()
        + '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">\n'
        + '  <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="ppt/presentation.xml"/>\n'
        + '  <Relationship Id="rId2" Type="http://schemas.openxmlformats.org/package/2006/relationships/metadata/core-properties" Target="docProps/core.xml"/>\n'
        + '  <Relationship Id="rId3" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/extended-properties" Target="docProps/app.xml"/>\n'
        + "</Relationships>"
    )

    now_iso = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    core_xml = (
        _xml_header()
        + '<cp:coreProperties xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties" '
        + 'xmlns:dc="http://purl.org/dc/elements/1.1/" xmlns:dcterms="http://purl.org/dc/terms/" '
        + 'xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">'
        + "<dc:title>Nowcasting si Prognoza PIB Romania (v6.0.0)</dc:title>"
        + "<dc:creator>Macro Forecasting Team</dc:creator>"
        + f'<dcterms:created xsi:type="dcterms:W3CDTF">{now_iso}</dcterms:created>'
        + f'<dcterms:modified xsi:type="dcterms:W3CDTF">{now_iso}</dcterms:modified>'
        + "</cp:coreProperties>"
    )
    app_xml = (
        _xml_header()
        + '<Properties xmlns="http://schemas.openxmlformats.org/officeDocument/2006/extended-properties">'
        + "<Application>Romania GDP Forecasting OOXML Builder</Application>"
        + f"<Slides>{total_slides}</Slides>"
        + "</Properties>"
    )

    pres_rels_rows = [
        '  <Relationship Id="rIdMaster1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideMaster" Target="slideMasters/slideMaster1.xml"/>',
        '  <Relationship Id="rIdTheme1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/theme" Target="theme/theme1.xml"/>',
        '  <Relationship Id="rIdPresProps" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/presProps" Target="presProps.xml"/>',
        '  <Relationship Id="rIdViewProps" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/viewProps" Target="viewProps.xml"/>',
        '  <Relationship Id="rIdTblStyles" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/tableStyles" Target="tableStyles.xml"/>',
    ] + [
        f'  <Relationship Id="rIdSlide{i}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slide" Target="slides/slide{i}.xml"/>'
        for i in range(1, total_slides + 1)
    ]
    pres_rels = (
        _xml_header()
        + '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">\n'
        + "\n".join(pres_rels_rows) + "\n</Relationships>"
    )

    sld_id_xml = "\n".join(
        f'    <p:sldId id="{255 + i}" r:id="rIdSlide{i}"/>'
        for i in range(1, total_slides + 1)
    )
    pres_xml = (
        _xml_header()
        + '<p:presentation xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
        + 'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" '
        + 'xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main">'
        + '<p:sldMasterIdLst><p:sldMasterId id="2147483648" r:id="rIdMaster1"/></p:sldMasterIdLst>'
        + f"<p:sldIdLst>\n{sld_id_xml}\n  </p:sldIdLst>"
        + f'<p:sldSz cx="{SLIDE_W}" cy="{SLIDE_H}" type="screen16x9"/>'
        + f'<p:notesSz cx="{SLIDE_H}" cy="{SLIDE_W}"/>'
        + "</p:presentation>"
    )

    theme_xml = (
        _xml_header()
        + '<a:theme xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" name="MacroTheme">'
        + "<a:themeElements>"
        + '<a:clrScheme name="MacroPalette">'
        + '<a:dk1><a:srgbClr val="0F172A"/></a:dk1><a:lt1><a:srgbClr val="FFFFFF"/></a:lt1>'
        + '<a:dk2><a:srgbClr val="1E3A8A"/></a:dk2><a:lt2><a:srgbClr val="F8FAFC"/></a:lt2>'
        + '<a:accent1><a:srgbClr val="1D4ED8"/></a:accent1><a:accent2><a:srgbClr val="0284C7"/></a:accent2>'
        + '<a:accent3><a:srgbClr val="15803D"/></a:accent3><a:accent4><a:srgbClr val="B45309"/></a:accent4>'
        + '<a:accent5><a:srgbClr val="7C3AED"/></a:accent5><a:accent6><a:srgbClr val="DC2626"/></a:accent6>'
        + '<a:hlink><a:srgbClr val="1D4ED8"/></a:hlink><a:folHlink><a:srgbClr val="6D28D9"/></a:folHlink>'
        + "</a:clrScheme>"
        + '<a:fontScheme name="MacroFonts"><a:majorFont><a:latin typeface="Calibri"/><a:ea typeface=""/><a:cs typeface=""/></a:majorFont><a:minorFont><a:latin typeface="Calibri"/><a:ea typeface=""/><a:cs typeface=""/></a:minorFont></a:fontScheme>'
        + '<a:fmtScheme name="MacroFmt"><a:fillStyleLst><a:solidFill><a:schemeClr val="phClr"/></a:solidFill><a:solidFill><a:schemeClr val="phClr"/></a:solidFill><a:solidFill><a:schemeClr val="phClr"/></a:solidFill></a:fillStyleLst><a:lnStyleLst><a:ln w="9525"><a:solidFill><a:schemeClr val="phClr"/></a:solidFill></a:ln><a:ln w="9525"><a:solidFill><a:schemeClr val="phClr"/></a:solidFill></a:ln><a:ln w="9525"><a:solidFill><a:schemeClr val="phClr"/></a:solidFill></a:ln></a:lnStyleLst><a:effectStyleLst><a:effectStyle><a:effectLst/></a:effectStyle><a:effectStyle><a:effectLst/></a:effectStyle><a:effectStyle><a:effectLst/></a:effectStyle></a:effectStyleLst><a:bgFillStyleLst><a:solidFill><a:schemeClr val="phClr"/></a:solidFill><a:solidFill><a:schemeClr val="phClr"/></a:solidFill><a:solidFill><a:schemeClr val="phClr"/></a:solidFill></a:bgFillStyleLst></a:fmtScheme>'
        + "</a:themeElements></a:theme>"
    )

    slide_master_xml = (
        _xml_header()
        + '<p:sldMaster xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
        + 'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" '
        + 'xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main">'
        + '<p:cSld><p:bg><p:bgRef idx="1001"><a:schemeClr val="bg1"/></p:bgRef></p:bg><p:spTree>'
        + '<p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr>'
        + '<p:grpSpPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="0" cy="0"/><a:chOff x="0" y="0"/><a:chExt cx="0" cy="0"/></a:xfrm></p:grpSpPr>'
        + "</p:spTree></p:cSld>"
        + '<p:clrMap bg1="lt1" tx1="dk1" bg2="lt2" tx2="dk2" accent1="accent1" accent2="accent2" accent3="accent3" accent4="accent4" accent5="accent5" accent6="accent6" hlink="hlink" folHlink="folHlink"/>'
        + '<p:sldLayoutIdLst><p:sldLayoutId id="2147483649" r:id="rIdLayout1"/></p:sldLayoutIdLst>'
        + "</p:sldMaster>"
    )
    slide_master_rels = (
        _xml_header()
        + '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">\n'
        + '  <Relationship Id="rIdLayout1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideLayout" Target="../slideLayouts/slideLayout1.xml"/>\n'
        + '  <Relationship Id="rIdTheme1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/theme" Target="../theme/theme1.xml"/>\n'
        + "</Relationships>"
    )
    slide_layout_xml = (
        _xml_header()
        + '<p:sldLayout xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
        + 'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" '
        + 'xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main" type="blank" preserve="1">'
        + '<p:cSld name="Blank"><p:spTree>'
        + '<p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr>'
        + '<p:grpSpPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="0" cy="0"/><a:chOff x="0" y="0"/><a:chExt cx="0" cy="0"/></a:xfrm></p:grpSpPr>'
        + "</p:spTree></p:cSld>"
        + '<p:clrMapOvr><a:masterClrMapping/></p:clrMapOvr>'
        + "</p:sldLayout>"
    )
    slide_layout_rels = (
        _xml_header()
        + '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">\n'
        + '  <Relationship Id="rIdMaster1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideMaster" Target="../slideMasters/slideMaster1.xml"/>\n'
        + "</Relationships>"
    )
    pres_props_xml = _xml_header() + '<p:presPr xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main"/>'
    view_props_xml = _xml_header() + '<p:viewPr xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main"/>'
    table_styles_xml = _xml_header() + '<a:tblStyleLst xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" def="{5C22544A-7EE6-4342-B048-85BDC9FD1C3A}"/>'

    out_path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(out_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", content_types)
        zf.writestr("_rels/.rels", root_rels)
        zf.writestr("docProps/core.xml", core_xml)
        zf.writestr("docProps/app.xml", app_xml)
        zf.writestr("ppt/presentation.xml", pres_xml)
        zf.writestr("ppt/_rels/presentation.xml.rels", pres_rels)
        zf.writestr("ppt/theme/theme1.xml", theme_xml)
        zf.writestr("ppt/slideMasters/slideMaster1.xml", slide_master_xml)
        zf.writestr("ppt/slideMasters/_rels/slideMaster1.xml.rels", slide_master_rels)
        zf.writestr("ppt/slideLayouts/slideLayout1.xml", slide_layout_xml)
        zf.writestr("ppt/slideLayouts/_rels/slideLayout1.xml.rels", slide_layout_rels)
        zf.writestr("ppt/presProps.xml", pres_props_xml)
        zf.writestr("ppt/viewProps.xml", view_props_xml)
        zf.writestr("ppt/tableStyles.xml", table_styles_xml)

        media_written: dict[Path, str] = {}
        for sb in slides:
            zf.writestr(f"ppt/slides/slide{sb.slide_idx}.xml", sb.to_xml())
            rel_rows = [
                '  <Relationship Id="rIdLayout1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideLayout" Target="../slideLayouts/slideLayout1.xml"/>'
            ]
            for rid, img_p in sb.images:
                if img_p not in media_written:
                    media_name = f"image{len(media_written) + 1}.png"
                    media_written[img_p] = media_name
                    zf.write(img_p, f"ppt/media/{media_name}")
                else:
                    media_name = media_written[img_p]
                rel_rows.append(
                    f'  <Relationship Id="{rid}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/image" Target="../media/{media_name}"/>'
                )
            slide_rels_xml = (
                _xml_header()
                + '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">\n'
                + "\n".join(rel_rows) + "\n</Relationships>"
            )
            zf.writestr(f"ppt/slides/_rels/slide{sb.slide_idx}.xml.rels", slide_rels_xml)

    return out_path


if __name__ == "__main__":
    p = build_presentation()
    print(f"PowerPoint presentation written to {p} ({p.stat().st_size} bytes)")
