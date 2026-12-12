"""SQLite landing layer.

Design rules for landing tables (Step 2 scope):
- One table per source table, long format, one row per published cell.
- Keep the publisher's labels and the cell text verbatim (``*_raw`` columns),
  plus a parsed number where the cell is numeric. No trimming, renaming,
  unit conversion, de-duplication or imputation happens here; that is the
  staging layer's job in Step 3.
- Every row carries ``raw_file_id`` (lineage to the untouched file and its
  SHA-256) and, for spreadsheets, the Excel row/column it came from.
- Loads are idempotent per raw file: re-parsing a file replaces its rows.
"""
from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterable, Sequence

DDL = """
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS raw_file_manifest (
    raw_file_id     INTEGER PRIMARY KEY,
    source_id       TEXT NOT NULL,
    source_url      TEXT NOT NULL,
    local_path      TEXT NOT NULL UNIQUE,
    sha256          TEXT NOT NULL,
    size_bytes      INTEGER NOT NULL,
    http_status     INTEGER,
    content_type    TEXT,
    last_modified   TEXT,
    etag            TEXT,
    fetched_at_utc  TEXT NOT NULL,
    vintage         TEXT,            -- e.g. QSB refNo, NBS release title
    acquisition     TEXT NOT NULL,   -- 'http' or 'manual_import'
    notes           TEXT,
    UNIQUE (source_id, sha256)
);

CREATE TABLE IF NOT EXISTS etl_run (
    run_id        TEXT PRIMARY KEY,
    command       TEXT NOT NULL,
    started_at    TEXT NOT NULL,
    finished_at   TEXT,
    status        TEXT,
    log_path      TEXT
);

CREATE TABLE IF NOT EXISTS etl_step_log (
    step_log_id   INTEGER PRIMARY KEY,
    run_id        TEXT NOT NULL REFERENCES etl_run(run_id),
    step          TEXT NOT NULL,
    source_id     TEXT,
    raw_file_id   INTEGER,
    status        TEXT NOT NULL,     -- ok | skipped | warning | failed
    rows_out      INTEGER,
    started_at    TEXT NOT NULL,
    finished_at   TEXT NOT NULL,
    message       TEXT
);

-- Things a parser noticed but deliberately did not fix.
CREATE TABLE IF NOT EXISTS land_parse_warning (
    warning_id    INTEGER PRIMARY KEY,
    run_id        TEXT,
    raw_file_id   INTEGER NOT NULL REFERENCES raw_file_manifest(raw_file_id),
    parser        TEXT NOT NULL,
    code          TEXT NOT NULL,
    location      TEXT,
    detail        TEXT
);

CREATE TABLE IF NOT EXISTS land_qsb_index (
    raw_file_id        INTEGER NOT NULL REFERENCES raw_file_manifest(raw_file_id),
    item_id            INTEGER,
    ref_no_raw         TEXT,
    title_raw          TEXT,
    document_date_raw  TEXT,
    document_date      TEXT,        -- ISO, parsed from dd/mm/yyyy
    link_raw           TEXT,
    file_size_raw      TEXT,
    is_statistical_tables INTEGER NOT NULL
);

-- Generic long table for CBN QSB sheets (A.9 payments, D.13 FX, C.1.1b CPI).
CREATE TABLE IF NOT EXISTS land_qsb_cell (
    raw_file_id    INTEGER NOT NULL REFERENCES raw_file_manifest(raw_file_id),
    vintage        TEXT,
    table_code     TEXT NOT NULL,     -- A9 | D13 | C1.1b
    sheet_name     TEXT NOT NULL,
    table_title    TEXT,
    excel_row      INTEGER NOT NULL,
    excel_col      TEXT NOT NULL,
    period_raw     TEXT,
    row_kind       TEXT NOT NULL,     -- 'period' (one month) | 'summary' (published aggregate row)
    summary_year   INTEGER,           -- for summary rows: the year of the months above it
    period_month   TEXT,              -- YYYY-MM, NULL for summary rows
    header_1_raw   TEXT,              -- e.g. channel, or 'Monthly Averages'
    header_2_raw   TEXT,              -- e.g. 'Vol ', 'Val (N''Mil)', 'I&E /NFEM'
    weight_raw     TEXT,              -- C.1.1b basket weight row, if any
    value_raw      TEXT,
    value_num      REAL,
    is_na_marker   INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS land_qsb_note (
    raw_file_id  INTEGER NOT NULL REFERENCES raw_file_manifest(raw_file_id),
    table_code   TEXT NOT NULL,
    sheet_name   TEXT NOT NULL,
    excel_row    INTEGER NOT NULL,
    note_raw     TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS land_nfem_daily (
    raw_file_id                 INTEGER NOT NULL REFERENCES raw_file_manifest(raw_file_id),
    payload_index               INTEGER NOT NULL,
    id_raw                      TEXT,
    ratedate_raw                TEXT,
    rate_date                   TEXT,     -- ISO date parsed from 'December-02-2024'
    weighted_avg_rate_raw       TEXT,
    highest_rate_raw            TEXT,
    lowest_rate_raw             TEXT,
    closing_rate_raw            TEXT,
    simple_avg_rate_raw         TEXT,
    no_of_deals_raw             TEXT,
    no_of_deals_interbank_raw   TEXT,
    nfem_total_turnover_raw     TEXT,
    interbank_total_turnover_raw TEXT,
    dup_rank_in_payload         INTEGER NOT NULL  -- 1 = first occurrence of that date
);

CREATE TABLE IF NOT EXISTS land_epayment_annual (
    raw_file_id    INTEGER NOT NULL REFERENCES raw_file_manifest(raw_file_id),
    table_index    INTEGER NOT NULL,
    caption_raw    TEXT,
    period_start   TEXT,      -- YYYY-MM
    period_end     TEXT,      -- YYYY-MM
    row_index      INTEGER NOT NULL,
    channel_raw    TEXT,
    volume_raw     TEXT,
    value_raw      TEXT,
    volume_num     REAL,
    value_num      REAL,
    is_total_row   INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS land_epayment_note (
    raw_file_id  INTEGER NOT NULL REFERENCES raw_file_manifest(raw_file_id),
    table_index  INTEGER,
    note_raw     TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS land_nbs_cpi_cell (
    raw_file_id      INTEGER NOT NULL REFERENCES raw_file_manifest(raw_file_id),
    archive_member   TEXT,            -- file inside a zip, else NULL
    sheet_name       TEXT NOT NULL,
    table_title      TEXT,
    base_label_raw   TEXT,
    excel_row        INTEGER NOT NULL,
    excel_col        TEXT NOT NULL,
    year_raw         TEXT,
    month_raw        TEXT,
    period_month     TEXT,
    year_source      TEXT NOT NULL,   -- 'printed' | 'carried' (same year as a printed label) | 'inferred' (rollover, no label)
    header_1_raw     TEXT,            -- e.g. 'All Items Index', 'Food '
    header_2_raw     TEXT,            -- e.g. 'Monthly', 'Year-on change (%)'
    weight_raw       TEXT,
    value_raw        TEXT,
    value_num        REAL
);

CREATE TABLE IF NOT EXISTS land_nbs_cpi_release (
    raw_file_id  INTEGER NOT NULL REFERENCES raw_file_manifest(raw_file_id),
    resource_id  TEXT,
    title_raw    TEXT,
    filename_raw TEXT,
    extension    TEXT,
    href         TEXT
);
"""

LAND_TABLES_BY_RAW_FILE = [
    "land_parse_warning",
    "land_qsb_index",
    "land_qsb_cell",
    "land_qsb_note",
    "land_nfem_daily",
    "land_epayment_annual",
    "land_epayment_note",
    "land_nbs_cpi_cell",
    "land_nbs_cpi_release",
]


def connect(db_path: Path) -> sqlite3.Connection:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(db_path)
    con.row_factory = sqlite3.Row
    con.executescript(DDL)
    return con


@contextmanager
def transaction(con: sqlite3.Connection):
    try:
        con.execute("BEGIN")
        yield con
        con.execute("COMMIT")
    except Exception:
        con.execute("ROLLBACK")
        raise


def clear_raw_file(con: sqlite3.Connection, raw_file_id: int, tables: Iterable[str]) -> None:
    for t in tables:
        con.execute(f"DELETE FROM {t} WHERE raw_file_id = ?", (raw_file_id,))


def insert_rows(con: sqlite3.Connection, table: str, rows: Sequence[dict]) -> int:
    if not rows:
        return 0
    cols = list(rows[0].keys())
    sql = f"INSERT INTO {table} ({', '.join(cols)}) VALUES ({', '.join('?' for _ in cols)})"
    con.executemany(sql, [tuple(r[c] for c in cols) for r in rows])
    return len(rows)
