"""Pure-Python XLSX reader using zipfile and xml.etree.ElementTree.

Handles sparse Excel rows accurately by mapping cell coordinate letters (e.g. 'AB12')
to exact zero-based column indices so empty cells never shift subsequent columns.
"""

from __future__ import annotations

import datetime as dt
import re
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path
from typing import Any

import pandas as pd

_NS_MAIN = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
_NS_REL = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
_NS = {"m": _NS_MAIN, "r": _NS_REL}
_CELL_REF_RE = re.compile(r"^([A-Za-z]+)\d+$")


def col_ref_to_index(cell_ref: str) -> int:
    """Convert an Excel cell reference (e.g. 'AB12') to a 0-based column index."""
    m = _CELL_REF_RE.match(cell_ref)
    if not m:
        raise ValueError(f"Invalid Excel cell reference: {cell_ref}")
    col_str = m.group(1).upper()
    idx = 0
    for ch in col_str:
        idx = idx * 26 + (ord(ch) - ord("A") + 1)
    return idx - 1


def excel_serial_to_date(val: Any) -> str | None:
    """Convert an Excel serial date number (1900 date system) to ISO YYYY-MM-DD."""
    if val is None or val == "":
        return None
    if isinstance(val, str):
        s = val.strip()
        if re.match(r"^\d{4}-\d{2}-\d{2}", s):
            return s[:10]
        try:
            num = float(s)
        except ValueError:
            return s
    else:
        num = float(val)
    base = dt.date(1899, 12, 30)
    return (base + dt.timedelta(days=int(round(num)))).isoformat()


def _load_shared_strings(zf: zipfile.ZipFile) -> list[str]:
    if "xl/sharedStrings.xml" not in zf.namelist():
        return []
    root = ET.fromstring(zf.read("xl/sharedStrings.xml"))
    out: list[str] = []
    for si in root.findall("m:si", _NS):
        parts = [t.text or "" for t in si.findall(".//m:t", _NS)]
        out.append("".join(parts))
    return out


def _sheet_target_map(zf: zipfile.ZipFile) -> dict[str, str]:
    wb = ET.fromstring(zf.read("xl/workbook.xml"))
    rels = ET.fromstring(zf.read("xl/_rels/workbook.xml.rels"))
    rel_map = {r.attrib["Id"]: r.attrib["Target"] for r in rels}
    sheets: dict[str, str] = {}
    for sheet in wb.findall(".//m:sheet", _NS):
        name = sheet.attrib["name"]
        rid = sheet.attrib[f"{{{_NS_REL}}}id"]
        target = rel_map[rid].lstrip("/")
        if not target.startswith("xl/"):
            target = "xl/" + target
        sheets[name] = target
    return sheets


def list_sheets(xlsx_path: str | Path) -> list[str]:
    """Return the ordered list of worksheet names in an XLSX file."""
    with zipfile.ZipFile(xlsx_path) as zf:
        return list(_sheet_target_map(zf).keys())


def read_sheet_rows(
    xlsx_path: str | Path,
    sheet_name: str,
    max_rows: int | None = None,
) -> list[list[str]]:
    """Read rows from a worksheet, preserving exact column positions via cell refs."""
    with zipfile.ZipFile(xlsx_path) as zf:
        targets = _sheet_target_map(zf)
        if sheet_name not in targets:
            raise KeyError(f"Sheet '{sheet_name}' not found in {xlsx_path}. Available: {list(targets)}")
        shared_strings = _load_shared_strings(zf)
        sroot = ET.fromstring(zf.read(targets[sheet_name]))
        row_elems = sroot.findall(".//m:sheetData/m:row", _NS)
        if max_rows is not None:
            row_elems = row_elems[:max_rows]

        parsed_rows: list[tuple[int, dict[int, str]]] = []
        max_col = 0
        for row_el in row_elems:
            row_vals: dict[int, str] = {}
            seq_idx = 0
            for cell in row_el.findall("m:c", _NS):
                ref = cell.attrib.get("r")
                cidx = col_ref_to_index(ref) if ref else seq_idx
                seq_idx = cidx + 1
                if cidx > max_col:
                    max_col = cidx

                ctype = cell.attrib.get("t", "")
                val_el = cell.find("m:v", _NS)
                is_el = cell.find("m:is", _NS)

                if ctype == "s" and val_el is not None and val_el.text is not None:
                    val = shared_strings[int(val_el.text)]
                elif ctype == "inlineStr" and is_el is not None:
                    val = "".join(t.text or "" for t in is_el.findall(".//m:t", _NS))
                elif val_el is not None and val_el.text is not None:
                    val = val_el.text
                else:
                    val = ""
                row_vals[cidx] = val
            parsed_rows.append((len(row_vals), row_vals))

        width = max_col + 1
        dense: list[list[str]] = []
        for _, rmap in parsed_rows:
            arr = [""] * width
            for cidx, val in rmap.items():
                arr[cidx] = val
            dense.append(arr)
        return dense


def read_sheet_df(
    xlsx_path: str | Path,
    sheet_name: str,
    header_row: int = 0,
    max_rows: int | None = None,
) -> pd.DataFrame:
    """Read a worksheet into a pandas DataFrame using the specified 0-based header row."""
    rows = read_sheet_rows(xlsx_path, sheet_name, max_rows=max_rows)
    if len(rows) <= header_row:
        return pd.DataFrame()
    raw_headers = rows[header_row]
    # Trim trailing entirely empty columns
    last_non_empty = len(raw_headers) - 1
    while last_non_empty >= 0 and raw_headers[last_non_empty].strip() == "":
        last_non_empty -= 1
    width = last_non_empty + 1
    headers: list[str] = []
    seen: dict[str, int] = {}
    for idx in range(width):
        h = raw_headers[idx].strip() or f"col_{idx}"
        if h in seen:
            seen[h] += 1
            h = f"{h}_{seen[h]}"
        else:
            seen[h] = 0
        headers.append(h)

    data = [r[:width] + [""] * max(0, width - len(r)) for r in rows[header_row + 1 :]]
    df = pd.DataFrame(data, columns=headers)
    return df
