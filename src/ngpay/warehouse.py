"""Build step: run the SQL layers in order and report data quality.

    sql/00_reference.sql      curated mappings (channel regimes, e-payment label map)
    sql/10_staging.sql        typed, trimmed, de-duplicated, latest vintage
    sql/20_core.sql           dim_date, dim_channel, fact_payments, fact_fx, fact_fx_daily, fact_cpi
    sql/30_marts.sql          nominal / real / USD payments mart
    sql/40_data_quality.sql   dq_result
    sql/50_reconciliation.sql recon_* tables, appended to dq_result
    sql/60_analysis.sql       an_* analysis views (YoY, rolling, share, real and USD bases)
"""
from __future__ import annotations

import logging
import sqlite3
from pathlib import Path

from .logging_setup import log

logger = logging.getLogger("ngpay.warehouse")
SQL_DIR = Path(__file__).resolve().parents[2] / "sql"


def ensure_math_functions(con: sqlite3.Connection) -> None:
    """POWER() is only built into SQLite when compiled with math functions
    (most builds since 3.35). Register a Python fallback so the CAGR columns
    work on any Python install."""
    try:
        con.execute("SELECT power(2, 3)").fetchone()
    except sqlite3.OperationalError:
        con.create_function("power", 2, lambda x, y: None if x is None or y is None or x < 0 else x ** y,
                            deterministic=True)


def build(con: sqlite3.Connection, sql_dir: Path = SQL_DIR, step_logger=None) -> list[sqlite3.Row]:
    from datetime import datetime, timezone
    ensure_math_functions(con)
    for path in sorted(sql_dir.glob("[0-9][0-9]_*.sql")):
        started = datetime.now(timezone.utc).isoformat(timespec="seconds")
        con.executescript(path.read_text(encoding="utf-8"))
        con.commit()
        log(logger, logging.INFO, "sql layer built", file=path.name)
        if step_logger:
            step_logger(step=f"build:{path.name}", status="ok", rows_out=0, started_at=started)
    return con.execute("SELECT * FROM dq_result ORDER BY layer, check_id").fetchall()


def print_dq(rows) -> int:
    errors = 0
    print(f"\n{'check':<42} {'layer':<15} {'sev':<5} {'status':<6} observed")
    for r in rows:
        flag = r["status"] == "fail" and r["severity"] == "error"
        errors += flag
        print(f"{r['check_id']:<42} {r['layer']:<15} {r['severity']:<5} {r['status']:<6} {str(r['observed'])[:70]}")
    print(f"\n{errors} blocking failure(s)")
    return errors
