"""Bitemporal SQLite Vintage Data Warehouse for Romania GDP forecasting."""

from __future__ import annotations

import datetime as dt
import json
import sqlite3
from pathlib import Path
from typing import Iterable, Sequence

import pandas as pd

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS series_metadata (
    series_id TEXT NOT NULL,
    geo TEXT NOT NULL DEFAULT 'RO',
    block TEXT,
    indicator_name TEXT,
    frequency TEXT NOT NULL,
    unit TEXT,
    s_adj TEXT,
    source_institution TEXT,
    source_code TEXT,
    PRIMARY KEY (series_id, geo)
);

CREATE TABLE IF NOT EXISTS observations_vintage (
    series_id TEXT NOT NULL,
    geo TEXT NOT NULL DEFAULT 'RO',
    frequency TEXT NOT NULL,
    reference_period TEXT NOT NULL,
    vintage_date TEXT NOT NULL,
    value REAL NOT NULL,
    unit TEXT,
    s_adj TEXT,
    release_type TEXT,
    source_code TEXT,
    source_file TEXT,
    PRIMARY KEY (series_id, geo, reference_period, vintage_date)
);

CREATE TABLE IF NOT EXISTS ingestion_runs (
    run_id INTEGER PRIMARY KEY AUTOINCREMENT,
    run_timestamp TEXT NOT NULL,
    vintage_date TEXT NOT NULL,
    files_processed INTEGER NOT NULL DEFAULT 0,
    rows_inserted INTEGER NOT NULL DEFAULT 0,
    revisions_detected INTEGER NOT NULL DEFAULT 0,
    qa_status TEXT NOT NULL DEFAULT 'RUNNING',
    summary_json TEXT
);

CREATE TABLE IF NOT EXISTS revisions_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id INTEGER NOT NULL,
    series_id TEXT NOT NULL,
    geo TEXT NOT NULL,
    reference_period TEXT NOT NULL,
    old_vintage TEXT NOT NULL,
    new_vintage TEXT NOT NULL,
    old_value REAL,
    new_value REAL,
    abs_diff REAL,
    severity TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_obs_lookup
    ON observations_vintage (geo, frequency, reference_period, vintage_date);

CREATE INDEX IF NOT EXISTS idx_obs_series_vintage
    ON observations_vintage (series_id, geo, vintage_date);
"""


def connect_db(db_path: str | Path) -> sqlite3.Connection:
    """Open SQLite connection and ensure bitemporal schema exists."""
    path = Path(db_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(path))
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA synchronous=NORMAL;")
    conn.executescript(SCHEMA_SQL)
    return conn


def start_run(conn: sqlite3.Connection, vintage_date: str) -> int:
    """Record the start of an ingestion run and return its run_id."""
    ts = dt.datetime.now(dt.timezone.utc).isoformat()
    cur = conn.execute(
        "INSERT INTO ingestion_runs (run_timestamp, vintage_date, qa_status) VALUES (?, ?, 'RUNNING')",
        (ts, vintage_date),
    )
    conn.commit()
    return int(cur.lastrowid)


def finish_run(
    conn: sqlite3.Connection,
    run_id: int,
    files_processed: int,
    rows_inserted: int,
    revisions_detected: int,
    qa_status: str,
    summary: dict,
) -> None:
    """Finalize an ingestion run record with summary statistics."""
    conn.execute(
        """
        UPDATE ingestion_runs
        SET files_processed = ?, rows_inserted = ?, revisions_detected = ?,
            qa_status = ?, summary_json = ?
        WHERE run_id = ?
        """,
        (files_processed, rows_inserted, revisions_detected, qa_status, json.dumps(summary), run_id),
    )
    conn.commit()


def upsert_metadata(conn: sqlite3.Connection, metadata_rows: Iterable[tuple]) -> None:
    """Upsert series metadata tuples:
    (series_id, geo, block, indicator_name, frequency, unit, s_adj, source_institution, source_code)
    """
    conn.executemany(
        """
        INSERT INTO series_metadata (
            series_id, geo, block, indicator_name, frequency, unit, s_adj, source_institution, source_code
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(series_id, geo) DO UPDATE SET
            block = COALESCE(excluded.block, series_metadata.block),
            indicator_name = COALESCE(excluded.indicator_name, series_metadata.indicator_name),
            frequency = COALESCE(excluded.frequency, series_metadata.frequency),
            unit = COALESCE(excluded.unit, series_metadata.unit),
            s_adj = COALESCE(excluded.s_adj, series_metadata.s_adj),
            source_institution = COALESCE(excluded.source_institution, series_metadata.source_institution),
            source_code = COALESCE(excluded.source_code, series_metadata.source_code)
        """,
        list(metadata_rows),
    )
    conn.commit()


def upsert_observations(
    conn: sqlite3.Connection,
    records: Sequence[tuple],
    run_id: int,
    vintage_date: str,
) -> tuple[int, int]:
    """Insert observations for a vintage_date and log revisions against prior vintages.

    Each tuple in records must be:
    (series_id, geo, frequency, reference_period, value, unit, s_adj, release_type, source_code, source_file)
    """
    if not records:
        return 0, 0

    # Fetch latest prior values before this vintage_date for touched (series_id, geo)
    touched_pairs = {(r[0], r[1]) for r in records}
    prior_map: dict[tuple[str, str, str], tuple[str, float]] = {}
    for sid, geo in touched_pairs:
        cur = conn.execute(
            """
            SELECT o.reference_period, o.vintage_date, o.value
            FROM observations_vintage o
            INNER JOIN (
                SELECT reference_period, MAX(vintage_date) AS max_v
                FROM observations_vintage
                WHERE series_id = ? AND geo = ? AND vintage_date < ?
                GROUP BY reference_period
            ) m ON o.reference_period = m.reference_period AND o.vintage_date = m.max_v
            WHERE o.series_id = ? AND o.geo = ?
            """,
            (sid, geo, vintage_date, sid, geo),
        )
        for ref_p, old_v, old_val in cur.fetchall():
            prior_map[(sid, geo, ref_p)] = (old_v, float(old_val))

    revisions: list[tuple] = []
    insert_rows: list[tuple] = []
    for rec in records:
        sid, geo, freq, ref_p, val, unit, s_adj, rel_type, src_code, src_file = rec
        fval = float(val)
        insert_rows.append((sid, geo, freq, ref_p, vintage_date, fval, unit, s_adj, rel_type, src_code, src_file))
        key = (sid, geo, ref_p)
        if key in prior_map:
            old_v, old_val = prior_map[key]
            diff = fval - old_val
            if abs(diff) > 1e-9:
                is_gdp_qoq = "GDP" in sid and ("PCH_PRE" in sid or "QOQ" in sid)
                severity = "HIGH" if (is_gdp_qoq and abs(diff) >= 0.25) else "NORMAL"
                revisions.append((run_id, sid, geo, ref_p, old_v, vintage_date, old_val, fval, abs(diff), severity))

    conn.executemany(
        """
        INSERT OR REPLACE INTO observations_vintage (
            series_id, geo, frequency, reference_period, vintage_date,
            value, unit, s_adj, release_type, source_code, source_file
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        insert_rows,
    )
    if revisions:
        conn.executemany(
            """
            INSERT INTO revisions_log (
                run_id, series_id, geo, reference_period, old_vintage, new_vintage,
                old_value, new_value, abs_diff, severity
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            revisions,
        )
    conn.commit()
    return len(insert_rows), len(revisions)


def get_as_of(
    conn: sqlite3.Connection,
    as_of_date: str,
    frequency: str,
    geo: str | Sequence[str] = "RO",
    series_ids: Sequence[str] | None = None,
) -> pd.DataFrame:
    """Return a wide DataFrame (index=reference_period) strictly as known on as_of_date."""
    geos = [geo] if isinstance(geo, str) else list(geo)
    geo_ph = ",".join("?" for _ in geos)
    params: list = [frequency, *geos, as_of_date]
    sid_clause = ""
    if series_ids:
        sid_ph = ",".join("?" for _ in series_ids)
        sid_clause = f" AND o.series_id IN ({sid_ph})"
        params.extend(series_ids)

    sql = f"""
        SELECT o.reference_period, o.geo, o.series_id, o.value
        FROM observations_vintage o
        INNER JOIN (
            SELECT series_id, geo, reference_period, MAX(vintage_date) AS max_v
            FROM observations_vintage
            WHERE frequency = ? AND geo IN ({geo_ph}) AND vintage_date <= ?
            GROUP BY series_id, geo, reference_period
        ) m
        ON o.series_id = m.series_id
        AND o.geo = m.geo
        AND o.reference_period = m.reference_period
        AND o.vintage_date = m.max_v
        WHERE 1=1 {sid_clause}
        ORDER BY o.reference_period, o.geo, o.series_id
    """
    df = pd.read_sql_query(sql, conn, params=params)
    if df.empty:
        return pd.DataFrame()
    if len(geos) == 1:
        wide = df.pivot(index="reference_period", columns="series_id", values="value")
    else:
        df["col"] = df["geo"] + "__" + df["series_id"]
        wide = df.pivot(index="reference_period", columns="col", values="value")
    return wide.sort_index()
