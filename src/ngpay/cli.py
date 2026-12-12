"""Command line entry point.

    python -m ngpay run                 # fetch everything, then parse into landing
    python -m ngpay fetch [--only cbn]  # download and land raw files only
    python -m ngpay parse               # re-parse landed raw files (offline)
    python -m ngpay import-raw PATH --source cbn_qsb_tables --url URL [--vintage REF]
    python -m ngpay build               # run the SQL layers + data quality + reconciliation
    python -m ngpay all                 # fetch, parse and build
    python -m ngpay analyze             # export the an_* analysis views to CSV, print headline tables
    python -m ngpay decompose           # split nominal growth into volume, inflation and FX effects
    python -m ngpay export-powerbi      # star-schema CSVs + data dictionary + manifest for Power BI

Optional PostgreSQL warehouse (landing stays in SQLite):
    python -m ngpay --backend postgres --pg-dsn "postgresql://user@host/db" build
    python -m ngpay --backend postgres analyze | decompose | export-powerbi
    python -m ngpay --pg-dsn ... compare-backends   # SQLite and PostgreSQL warehouses must match
    python -m ngpay status              # what is landed, row counts, warnings
"""
from __future__ import annotations

import argparse
import logging
import os
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path

from .analysis import export_csv, print_headline
from .config import SOURCES, Settings
from .fetch import run_fetch
from .landing import connect
from .logging_setup import log, setup_logging
from .pipeline import run_parse
from .raw_store import import_file
from .warehouse import build, print_dq

logger = logging.getLogger("ngpay.cli")


def _now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def make_step_logger(con, run_id):
    def step_logger(*, step, status, rows_out=0, started_at, source_id=None, raw_file_id=None, message=None):
        con.execute(
            """INSERT INTO etl_step_log (run_id, step, source_id, raw_file_id, status, rows_out, started_at,
                   finished_at, message) VALUES (?,?,?,?,?,?,?,?,?)""",
            (run_id, step, source_id, raw_file_id, status, rows_out, started_at, _now(), message))
        con.commit()
    return step_logger


def status(con) -> None:
    print("\nRaw files landed:")
    for r in con.execute("""SELECT raw_file_id, source_id, vintage, size_bytes, substr(sha256,1,12) sha, acquisition,
                                   fetched_at_utc FROM raw_file_manifest ORDER BY raw_file_id"""):
        print(f"  #{r['raw_file_id']:<3} {r['source_id']:<18} {str(r['vintage'] or ''):<42.42} "
              f"{r['size_bytes']:>10,} B  {r['sha']}  {r['acquisition']}  {r['fetched_at_utc']}")
    print("\nLanding row counts:")
    for t in ["land_qsb_index", "land_qsb_cell", "land_qsb_note", "land_nfem_daily", "land_epayment_annual",
              "land_epayment_note", "land_nbs_cpi_release", "land_nbs_cpi_cell", "land_parse_warning"]:
        n = con.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
        print(f"  {t:<24} {n:>8,}")
    print("\nParse warnings by code:")
    for r in con.execute("""SELECT parser, code, COUNT(*) n FROM land_parse_warning GROUP BY 1,2 ORDER BY 1,3 DESC"""):
        print(f"  {r['parser']:<18} {r['code']:<28} {r['n']:>5}")


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="ngpay", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--data-dir", type=Path)
    p.add_argument("--log-dir", type=Path)
    p.add_argument("--backend", choices=["sqlite", "postgres"], default=os.environ.get("NGPAY_BACKEND", "sqlite"),
                   help="where the warehouse layers are built and read (landing is always SQLite)")
    p.add_argument("--pg-dsn", default=os.environ.get("NGPAY_PG_DSN"),
                   help="PostgreSQL connection string (or set NGPAY_PG_DSN)")
    p.add_argument("--pg-schema", default=os.environ.get("NGPAY_PG_SCHEMA", "ngpay"))
    sub = p.add_subparsers(dest="cmd", required=True)
    for name in ("run", "fetch"):
        sp = sub.add_parser(name)
        sp.add_argument("--only", choices=["cbn", "nbs"], action="append")
    sub.add_parser("parse")
    sub.add_parser("build")
    ap = sub.add_parser("all")
    ap.add_argument("--only", choices=["cbn", "nbs"], action="append")
    sub.add_parser("status")
    sub.add_parser("analyze")
    sub.add_parser("decompose")
    sub.add_parser("compare-backends")
    ep = sub.add_parser("export-powerbi")
    ep.add_argument("--out", type=Path, default=Path("exports/powerbi"))
    ip = sub.add_parser("import-raw")
    ip.add_argument("path", type=Path)
    ip.add_argument("--source", required=True, choices=sorted(SOURCES))
    ip.add_argument("--url", required=True, help="the URL the file was downloaded from (lineage)")
    ip.add_argument("--vintage")
    ip.add_argument("--notes")
    a = p.parse_args(argv)

    settings = Settings()
    if a.data_dir:
        settings.data_dir = a.data_dir
    if a.log_dir:
        settings.log_dir = a.log_dir
    con = connect(settings.db_path)
    if a.cmd == "status":
        status(con)
        return 0

    pgcon = None
    if a.backend == "postgres" or a.cmd == "compare-backends":
        if not a.pg_dsn:
            p.error("PostgreSQL needs --pg-dsn or NGPAY_PG_DSN")
        from . import pg
        pgcon = pg.PgConnection(a.pg_dsn, a.pg_schema)
    wh = pgcon if a.backend == "postgres" else con   # the connection the warehouse is read from

    if a.cmd == "compare-backends":
        problems = pg.compare(con, pgcon)
        n = len(pg.warehouse_objects(con))
        for obj, msg in problems.items():
            print(f"  DIFF {obj}: {msg}")
        print(f"\n{n - len(problems)} of {n} warehouse tables and views identical in SQLite and PostgreSQL")
        return 1 if problems else 0
    if a.cmd == "analyze":
        out = settings.data_dir / "analysis"
        for v, n in export_csv(wh, out).items():
            print(f"  {v:<24} {n:>6,} rows -> {out / (v + '.csv')}")
        print_headline(wh)
        return 0
    if a.cmd == "export-powerbi":
        from .export import export_powerbi
        for t, n in export_powerbi(wh, a.out).items():
            print(f"  {t:<36} {n:>6,} rows")
        print(f"\nWritten to {a.out.resolve()}")
        return 0
    if a.cmd == "decompose":
        from . import decompose as dc
        res = dc.run(wh)
        out = settings.data_dir / "analysis"
        for t, n in dc.write(wh, res, out).items():
            print(f"  {t:<26} {n:>4} rows -> table {t} and {out / (t + '.csv')}")
        dc.print_summary(res)
        png = dc.chart(res, out / "decomposition.png")
        print(f"\nChart: {png}" if png else "\nChart skipped (pip install matplotlib)")
        return 0

    run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ") + "_" + uuid.uuid4().hex[:6]
    log_path = setup_logging(settings.log_dir, run_id)
    con.execute("INSERT INTO etl_run (run_id, command, started_at, log_path) VALUES (?,?,?,?)",
                (run_id, " ".join(sys.argv[1:]) or a.cmd, _now(), str(log_path)))
    con.commit()
    step = make_step_logger(con, run_id)
    log(logger, logging.INFO, "run started", run_id=run_id, cmd=a.cmd, db=str(settings.db_path))
    try:
        if a.cmd == "import-raw":
            rf = import_file(con, settings.raw_dir, path=a.path, source_id=a.source, source_url=a.url,
                             vintage=a.vintage, notes=a.notes)
            step(step="import-raw", source_id=a.source, raw_file_id=rf.raw_file_id, status="ok", rows_out=1,
                 started_at=_now(), message=str(rf.path))
        if a.cmd in ("run", "fetch", "all"):
            run_fetch(con, settings, tuple(a.only or ("cbn", "nbs")), step_logger=step)
        if a.cmd in ("run", "parse", "all"):
            run_parse(con, run_id, step_logger=step)
        if a.cmd in ("build", "all"):
            if a.backend == "postgres":
                dq_errors = print_dq(pg.build(con, pgcon, step_logger=step))
            else:
                dq_errors = print_dq(build(con, step_logger=step))
            if dq_errors:
                step(step="build:dq", status="failed", rows_out=dq_errors, started_at=_now(),
                     message=f"{dq_errors} blocking data quality failure(s)")
            else:
                # keep the dc_* decomposition tables in step with the facts they are computed from
                from . import decompose as dc
                started = _now()
                n = dc.write(wh, dc.run(wh), settings.data_dir / "analysis")
                step(step="build:decompose", status="ok", rows_out=sum(n.values()), started_at=started)
        failed = con.execute("SELECT COUNT(*) FROM etl_step_log WHERE run_id=? AND status='failed'",
                             (run_id,)).fetchone()[0]
        final = "failed" if failed else "ok"
    except Exception as e:
        log(logger, logging.ERROR, "run crashed", error=repr(e))
        final = "crashed"
        raise
    finally:
        con.execute("UPDATE etl_run SET finished_at=?, status=? WHERE run_id=?",
                    (_now(), locals().get("final", "crashed"), run_id))
        con.commit()
        log(logger, logging.INFO, "run finished", run_id=run_id, status=locals().get("final", "crashed"))
    status(con)
    return 0 if final == "ok" else 1


if __name__ == "__main__":
    sys.exit(main())
