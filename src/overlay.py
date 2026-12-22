"""Expert Judgment Overlay protocol & SQLite bitemporal production audit logging."""

from __future__ import annotations

import datetime as dt
import json
import sqlite3
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import yaml

ALLOWED_STATUSES = {"active", "draft", "expired"}
ALLOWED_CATEGORIES = {"fiscal", "agriculture", "pnrr", "external", "monetary", "other"}
MAX_OVERLAY_ABS_PP = 3.0
WARN_OVERLAY_ABS_PP = 1.5

PRODUCTION_SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS forecast_runs (
    run_id INTEGER PRIMARY KEY AUTOINCREMENT,
    run_timestamp TEXT NOT NULL,
    vintage_date TEXT NOT NULL,
    forecast_quarter TEXT NOT NULL,
    inferred_stage TEXT NOT NULL,
    n_active_overlays INTEGER NOT NULL DEFAULT 0,
    model_version TEXT NOT NULL DEFAULT '6.0.0',
    summary_json TEXT
);

CREATE TABLE IF NOT EXISTS forecast_values (
    run_id INTEGER NOT NULL,
    quarter TEXT NOT NULL,
    model_name TEXT NOT NULL,
    pure_value REAL,
    final_value REAL,
    overlay_delta_pp REAL NOT NULL DEFAULT 0.0,
    PRIMARY KEY (run_id, quarter, model_name),
    FOREIGN KEY (run_id) REFERENCES forecast_runs (run_id)
);

CREATE TABLE IF NOT EXISTS expert_overlays_audit (
    audit_id INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id INTEGER NOT NULL,
    overlay_id TEXT NOT NULL,
    target_quarter TEXT NOT NULL,
    delta_pp REAL NOT NULL,
    category TEXT NOT NULL,
    author TEXT,
    created_at TEXT,
    rationale TEXT,
    status TEXT NOT NULL,
    FOREIGN KEY (run_id) REFERENCES forecast_runs (run_id)
);
"""


def ensure_production_tables(conn: sqlite3.Connection) -> None:
    """Create Phase 6 audit tables non-destructively (preserving all historical vintage data)."""
    conn.executescript(PRODUCTION_SCHEMA_SQL)
    conn.commit()


def load_overlays(yaml_path: str | Path) -> list[dict[str, Any]]:
    """Load and validate overlay entries from YAML."""
    path = Path(yaml_path)
    if not path.exists():
        return []
    with open(path, "r", encoding="utf-8") as f:
        raw = yaml.safe_load(f) or {}

    entries = raw.get("overlays", []) or []
    validated: list[dict[str, Any]] = []
    required = {"overlay_id", "target_quarter", "delta_pp", "category", "status", "rationale"}

    for idx, entry in enumerate(entries):
        missing = required - set(entry.keys())
        if missing:
            raise ValueError(f"Overlay #{idx} missing required fields: {sorted(missing)}")

        status = str(entry["status"]).strip().lower()
        if status not in ALLOWED_STATUSES:
            raise ValueError(f"Overlay {entry['overlay_id']} has invalid status '{status}'. Allowed: {ALLOWED_STATUSES}")

        category = str(entry["category"]).strip().lower()
        if category not in ALLOWED_CATEGORIES:
            raise ValueError(
                f"Overlay {entry['overlay_id']} has invalid category '{category}'. Allowed: {ALLOWED_CATEGORIES}"
            )

        delta = float(entry["delta_pp"])
        if not np.isfinite(delta) or abs(delta) > MAX_OVERLAY_ABS_PP:
            raise ValueError(
                f"Overlay {entry['overlay_id']} delta_pp={delta} exceeds safety bound +/-{MAX_OVERLAY_ABS_PP} pp."
            )

        validated.append(
            {
                "overlay_id": str(entry["overlay_id"]),
                "target_quarter": str(entry["target_quarter"]),
                "delta_pp": round(delta, 4),
                "category": category,
                "author": str(entry.get("author", "Unknown")),
                "created_at": str(entry.get("created_at", dt.date.today().isoformat())),
                "rationale": str(entry["rationale"]),
                "status": status,
            }
        )
    return validated


def apply_overlays(
    pure_path: dict[str, float],
    overlays: list[dict[str, Any]],
) -> dict[str, Any]:
    """Apply active overlays additively to a copy of pure_path without mutating the pure series."""
    pure_copy = {q: round(float(v), 4) for q, v in pure_path.items()}
    delta_by_quarter: dict[str, float] = {q: 0.0 for q in pure_copy}
    applied: list[dict[str, Any]] = []
    warnings: list[str] = []

    for ov in overlays:
        if ov["status"] != "active":
            continue
        q = ov["target_quarter"]
        delta = float(ov["delta_pp"])
        if abs(delta) > WARN_OVERLAY_ABS_PP:
            warnings.append(
                f"Overlay {ov['overlay_id']} ({q}) has large magnitude {delta:+.2f} pp (> {WARN_OVERLAY_ABS_PP} pp)."
            )
        if q in delta_by_quarter:
            delta_by_quarter[q] = round(delta_by_quarter[q] + delta, 4)
            applied.append(dict(ov))
        else:
            warnings.append(f"Active overlay {ov['overlay_id']} targets '{q}' outside forecast horizon; ignored.")

    final_path = {
        q: round(pure_copy[q] + delta_by_quarter[q], 4)
        for q in pure_copy
    }

    return {
        "pure_path": pure_copy,
        "final_path": final_path,
        "delta_by_quarter": delta_by_quarter,
        "applied_overlays": applied,
        "all_overlays": overlays,
        "warnings": warnings,
    }


def log_forecast_run(
    db_path: str | Path,
    run_meta: dict[str, Any],
    pure_path: dict[str, float],
    final_path: dict[str, float],
    model_paths: dict[str, dict[str, float]],
    applied_overlays: list[dict[str, Any]],
) -> int:
    """Persist run header, per-model/ensemble forecasts, and active overlays to macro_vintage.sqlite."""
    conn = sqlite3.connect(str(db_path))
    try:
        ensure_production_tables(conn)
        cur = conn.cursor()
        run_ts = run_meta.get("run_timestamp") or dt.datetime.now().isoformat(timespec="seconds")
        cur.execute(
            """
            INSERT INTO forecast_runs (
                run_timestamp, vintage_date, forecast_quarter, inferred_stage,
                n_active_overlays, model_version, summary_json
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                run_ts,
                str(run_meta["vintage_date"]),
                str(run_meta["forecast_quarter"]),
                str(run_meta["inferred_stage"]),
                int(len(applied_overlays)),
                str(run_meta.get("model_version", "6.0.0")),
                json.dumps(run_meta, ensure_ascii=False),
            ),
        )
        run_id = int(cur.lastrowid)

        rows_val: list[tuple[int, str, str, float | None, float | None, float]] = []
        for q, p_val in sorted(pure_path.items()):
            f_val = float(final_path.get(q, p_val))
            d_pp = round(f_val - float(p_val), 4)
            rows_val.append((run_id, q, "Ensemble_Production", float(p_val), f_val, d_pp))

        for m_name, m_path in model_paths.items():
            for q, val in sorted(m_path.items()):
                if val is not None and np.isfinite(val):
                    rows_val.append((run_id, q, m_name, float(val), float(val), 0.0))

        cur.executemany(
            """
            INSERT INTO forecast_values (
                run_id, quarter, model_name, pure_value, final_value, overlay_delta_pp
            ) VALUES (?, ?, ?, ?, ?, ?)
            """,
            rows_val,
        )

        if applied_overlays:
            rows_ov = [
                (
                    run_id,
                    ov["overlay_id"],
                    ov["target_quarter"],
                    float(ov["delta_pp"]),
                    ov["category"],
                    ov.get("author"),
                    ov.get("created_at"),
                    ov.get("rationale"),
                    ov["status"],
                )
                for ov in applied_overlays
            ]
            cur.executemany(
                """
                INSERT INTO expert_overlays_audit (
                    run_id, overlay_id, target_quarter, delta_pp, category,
                    author, created_at, rationale, status
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                rows_ov,
            )

        conn.commit()
        return run_id
    finally:
        conn.close()


def audit_overlay_value_added(db_path: str | Path, actual_gdp: pd.Series) -> dict[str, Any]:
    """Compare historical RMSE of logged Final vs Pure forecasts on settled quarters."""
    path = Path(db_path)
    if not path.exists():
        return {"n_evaluated": 0, "n_with_nonzero_overlay": 0, "rmse_pure": None, "rmse_final": None, "value_added_pp": None}

    conn = sqlite3.connect(str(path))
    try:
        ensure_production_tables(conn)
        df = pd.read_sql_query(
            """
            SELECT run_id, quarter, pure_value, final_value, overlay_delta_pp
            FROM forecast_values
            WHERE model_name = 'Ensemble_Production'
            """,
            conn,
        )
    finally:
        conn.close()

    if df.empty:
        return {"n_evaluated": 0, "n_with_nonzero_overlay": 0, "rmse_pure": None, "rmse_final": None, "value_added_pp": None}

    actual_map = actual_gdp.dropna().to_dict()
    df["actual"] = df["quarter"].map(actual_map)
    settled = df.dropna(subset=["actual", "pure_value", "final_value"]).copy()
    if settled.empty:
        return {"n_evaluated": 0, "n_with_nonzero_overlay": 0, "rmse_pure": None, "rmse_final": None, "value_added_pp": None}

    err_pure = settled["pure_value"] - settled["actual"]
    err_final = settled["final_value"] - settled["actual"]
    rmse_pure = float(np.sqrt(np.mean(err_pure ** 2)))
    rmse_final = float(np.sqrt(np.mean(err_final ** 2)))
    return {
        "n_evaluated": int(len(settled)),
        "n_with_nonzero_overlay": int((settled["overlay_delta_pp"].abs() > 1e-6).sum()),
        "rmse_pure": round(rmse_pure, 4),
        "rmse_final": round(rmse_final, 4),
        "value_added_pp": round(rmse_pure - rmse_final, 4),
    }
