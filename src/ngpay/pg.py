"""Optional PostgreSQL backend for the warehouse (SQLite stays the default).

The ETL always lands into SQLite (one portable file). `build --backend postgres`
then copies the landing tables into a PostgreSQL schema and runs the very same
sql/[0-9][0-9]_*.sql files there. The SQL is written to run unchanged on both
engines; the two things PostgreSQL lacks are added as small functions in the
schema:

    round(double precision, integer)   SQLite's ROUND works on floats; PostgreSQL's only on numeric
    group_concat(text, text)           SQLite's string aggregate (PostgreSQL calls it string_agg)

Every build drops and recreates the schema, so a build is atomic (one transaction)
and never depends on what an earlier build left behind.

Requires `pip install "psycopg[binary]"` (the `postgres` extra).
"""
from __future__ import annotations

import logging
import sqlite3
from decimal import Decimal
from pathlib import Path

from .logging_setup import log

logger = logging.getLogger("ngpay.pg")

SHIMS = """
CREATE FUNCTION round(double precision, integer) RETURNS double precision
    LANGUAGE sql IMMUTABLE PARALLEL SAFE
    AS $$ SELECT round($1::numeric, $2)::double precision $$;

CREATE FUNCTION _group_concat_step(acc text, val text, sep text) RETURNS text
    LANGUAGE sql IMMUTABLE PARALLEL SAFE
    AS $$ SELECT CASE WHEN val IS NULL THEN acc WHEN acc IS NULL THEN val ELSE acc || sep || val END $$;

CREATE AGGREGATE group_concat(text, text) (SFUNC = _group_concat_step, STYPE = text);
"""

_TYPE_MAP = {"INTEGER": "BIGINT", "INT": "BIGINT", "REAL": "DOUBLE PRECISION", "TEXT": "TEXT", "BLOB": "BYTEA"}


def _psycopg():
    try:
        import psycopg
    except ImportError as e:  # pragma: no cover - depends on the environment
        raise SystemExit('PostgreSQL backend needs psycopg: pip install "psycopg[binary]"') from e
    return psycopg


class Row(tuple):
    """A tuple that also answers row["column"], like sqlite3.Row. NUMERIC values come back as float."""

    def __new__(cls, values, names):
        r = super().__new__(cls, (float(v) if isinstance(v, Decimal) else v for v in values))
        r._names = names
        return r

    def keys(self):
        return list(self._names)

    def __getitem__(self, k):
        if isinstance(k, str):
            return tuple.__getitem__(self, self._names.index(k))
        return tuple.__getitem__(self, k)


def _row_factory(cursor):
    names = [c.name for c in cursor.description] if cursor.description else []
    return lambda values: Row(values, names)


class PgConnection:
    """Just enough of the sqlite3.Connection interface for the analysis, decomposition and export code:
    execute / executemany with '?' placeholders, rows readable by index or by name, commit."""

    def __init__(self, dsn: str, schema: str = "ngpay"):
        psycopg = _psycopg()
        self.schema = schema
        self.raw = psycopg.connect(dsn)
        self.raw.execute(f'SET search_path TO "{schema}", public')

    @staticmethod
    def _sql(sql, params):
        return sql.replace("%", "%%").replace("?", "%s") if params else sql

    def execute(self, sql, params=()):
        cur = self.raw.cursor(row_factory=_row_factory)
        cur.execute(self._sql(sql, params), params or None)
        return cur

    def executemany(self, sql, seq):
        cur = self.raw.cursor()
        cur.executemany(sql.replace("%", "%%").replace("?", "%s"), list(seq))
        return cur

    def commit(self):
        self.raw.commit()

    def close(self):
        self.raw.close()


def landing_tables(lite: sqlite3.Connection) -> list[str]:
    return [r[0] for r in lite.execute(
        "SELECT name FROM sqlite_master WHERE type = 'table' AND (name LIKE 'land_%' OR name = 'raw_file_manifest') "
        "ORDER BY name")]


def copy_landing(lite: sqlite3.Connection, pg: PgConnection) -> dict[str, int]:
    """Copy raw_file_manifest and every land_* table from the SQLite landing DB, preserving declared types."""
    counts = {}
    for t in landing_tables(lite):
        cols = [(r[1], _TYPE_MAP.get((r[2] or "TEXT").upper().split("(")[0], "TEXT"))
                for r in lite.execute(f"PRAGMA table_info({t})")]
        pg.raw.execute(f'CREATE TABLE "{t}" ({", ".join(f"{c} {ty}" for c, ty in cols)})')
        names = ", ".join(c for c, _ in cols)
        with pg.raw.cursor().copy(f'COPY "{t}" ({names}) FROM STDIN') as cp:
            n = 0
            for row in lite.execute(f"SELECT {names} FROM {t}"):
                cp.write_row(row)
                n += 1
        counts[t] = n
    return counts


def build(lite: sqlite3.Connection, pg: PgConnection, sql_dir: Path | None = None, step_logger=None):
    """Rebuild the warehouse in PostgreSQL from the SQLite landing tables. One transaction."""
    from datetime import datetime, timezone

    from .warehouse import SQL_DIR
    sql_dir = sql_dir or SQL_DIR
    s = pg.schema
    pg.raw.execute(f'DROP SCHEMA IF EXISTS "{s}" CASCADE')
    pg.raw.execute(f'CREATE SCHEMA "{s}"')
    pg.raw.execute(f'SET search_path TO "{s}", public')
    pg.raw.execute(SHIMS)
    counts = copy_landing(lite, pg)
    log(logger, logging.INFO, "landing copied to postgres", schema=s, rows=sum(counts.values()))
    for path in sorted(sql_dir.glob("[0-9][0-9]_*.sql")):
        started = datetime.now(timezone.utc).isoformat(timespec="seconds")
        try:
            pg.raw.execute(path.read_text(encoding="utf-8"))
        except Exception as e:
            pg.raw.rollback()
            raise RuntimeError(f"{path.name} failed on PostgreSQL: {e}") from e
        log(logger, logging.INFO, "sql layer built (postgres)", file=path.name)
        if step_logger:
            step_logger(step=f"build-pg:{path.name}", status="ok", rows_out=0, started_at=started)
    pg.commit()
    return pg.execute("SELECT * FROM dq_result ORDER BY layer, check_id").fetchall()


# ---------------------------------------------------------------- parity check

def _norm(v):
    if isinstance(v, float):
        return (1, float(f"{v:.9g}"))
    if v is None:
        return (0, 0)
    return (2, str(v))


def _close(a, b, rel=1e-9):
    if isinstance(a, (int, float)) and isinstance(b, (int, float)) and not isinstance(a, bool):
        return a == b or abs(a - b) <= rel * max(abs(a), abs(b), 1e-300)
    return a == b


def warehouse_objects(lite: sqlite3.Connection) -> list[str]:
    """Every table and view the SQL layers and the decomposition create (not landing or run logs)."""
    return [r[0] for r in lite.execute(
        """SELECT name FROM sqlite_master WHERE type IN ('table', 'view')
           AND name NOT LIKE 'land_%' AND name NOT LIKE 'etl_%' AND name NOT LIKE 'sqlite_%'
           AND name <> 'raw_file_manifest' ORDER BY name""")]


def compare(lite: sqlite3.Connection, pg: PgConnection, rel: float = 1e-9) -> dict[str, str]:
    """Compare every warehouse object row by row. Returns {object: problem}; empty means identical.

    Numbers must agree to `rel` relative tolerance (the engines round floats in the last digit
    differently). dq_result message text is excluded: it embeds formatted numbers ('1398.0' in
    SQLite, '1398' in PostgreSQL); its check_id, severity and status must match exactly."""
    problems = {}
    for name in warehouse_objects(lite):
        cols = [r[1] for r in lite.execute(f"PRAGMA table_info({name})")]
        if name == "dq_result":
            cols = ["check_id", "layer", "severity", "status"]
        sel = f"SELECT {', '.join(cols)} FROM {name}"
        try:
            b = [tuple(r) for r in pg.execute(sel).fetchall()]
        except Exception as e:
            pg.raw.rollback()
            problems[name] = f"missing or unreadable in PostgreSQL: {e}"
            continue
        a = [tuple(r) for r in lite.execute(sel).fetchall()]
        if len(a) != len(b):
            problems[name] = f"row count {len(a)} (SQLite) vs {len(b)} (PostgreSQL)"
            continue
        key = lambda r: tuple(_norm(v) for v in r)
        for ra, rb in zip(sorted(a, key=key), sorted(b, key=key)):
            bad = [c for c, x, y in zip(cols, ra, rb) if not _close(x, y, rel)]
            if bad:
                problems[name] = f"first differing row on {bad}: {ra} vs {rb}"
                break
    return problems
