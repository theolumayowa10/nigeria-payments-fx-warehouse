"""Parse step: read every landed raw file and load the landing tables."""
from __future__ import annotations

import logging
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from .landing import clear_raw_file, insert_rows, transaction
from .logging_setup import log
from .parsers.nbs_cpi import parse_nbs_file
from .parsers.qsb_tables import parse_workbook
from .parsers.simple_sources import (parse_epayment_html, parse_nbs_release_list, parse_nfem,
                                     parse_qsb_index)
from .raw_store import latest_files, sha256_file

logger = logging.getLogger("ngpay.pipeline")


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _warn_rows(warnings, raw_file_id, parser, run_id):
    return [dict(run_id=run_id, raw_file_id=raw_file_id, parser=parser, code=w["code"],
                 location=w.get("location"), detail=w.get("detail")) for w in warnings]


def parse_one(con: sqlite3.Connection, m: sqlite3.Row, run_id: str) -> tuple[int, int]:
    """Parse one manifest row. Returns (rows_loaded, warnings)."""
    path, rid, sid = Path(m["local_path"]), m["raw_file_id"], m["source_id"]
    if sha256_file(path) != m["sha256"]:
        raise IOError(f"raw file changed on disk since it was landed: {path}")
    tables: dict[str, list[dict]] = {}
    warnings: list[dict] = []
    if sid == "cbn_qsb_index":
        tables["land_qsb_index"] = parse_qsb_index(path, raw_file_id=rid)
    elif sid == "cbn_qsb_tables":
        r = parse_workbook(path, raw_file_id=rid, vintage=m["vintage"])
        tables["land_qsb_cell"], tables["land_qsb_note"], warnings = r.cells, r.notes, r.warnings
    elif sid == "cbn_nfem_daily":
        tables["land_nfem_daily"], warnings = parse_nfem(path, raw_file_id=rid)
    elif sid == "cbn_epayment_page":
        tables["land_epayment_annual"], tables["land_epayment_note"], warnings = parse_epayment_html(path, raw_file_id=rid)
    elif sid == "nbs_cpi_catalog":
        tables["land_nbs_cpi_release"] = parse_nbs_release_list(path.read_bytes(), raw_file_id=rid)
    elif sid == "nbs_cpi_file":
        if path.suffix.lower() == ".pdf":
            log(logger, logging.INFO, "PDF kept as documentation, not parsed", path=str(path))
            return 0, 0
        r = parse_nbs_file(path, raw_file_id=rid)
        tables["land_nbs_cpi_cell"], warnings = r.cells, r.warnings
    else:
        raise ValueError(f"no parser for source {sid}")

    # Landing holds the current snapshot of each source and vintage. When a source is re-fetched and its
    # bytes changed (the NBS catalogue page and the NFEM feed change between runs), the older raw file
    # stays in the raw store for history, but its landed rows are replaced, so a re-run never stacks
    # a second copy of the same rows.
    superseded = [r[0] for r in con.execute(
        """SELECT raw_file_id FROM raw_file_manifest
           WHERE source_id = ? AND COALESCE(vintage, '') = COALESCE(?, '') AND raw_file_id < ?""",
        (sid, m["vintage"], rid))]
    with transaction(con):
        for old in superseded:
            clear_raw_file(con, old, list(tables) + ["land_parse_warning"])
        clear_raw_file(con, rid, list(tables) + ["land_parse_warning"])
        n = sum(insert_rows(con, t, rows) for t, rows in tables.items())
        insert_rows(con, "land_parse_warning", _warn_rows(warnings, rid, sid, run_id))
    return n, len(warnings)


def run_parse(con: sqlite3.Connection, run_id: str, source_ids=None, step_logger=None) -> dict:
    source_ids = source_ids or ["cbn_qsb_index", "cbn_qsb_tables", "cbn_nfem_daily", "cbn_epayment_page",
                                "nbs_cpi_catalog", "nbs_cpi_file"]
    summary = {}
    for sid in source_ids:
        files = latest_files(con, sid)
        if not files:
            log(logger, logging.WARNING, "no raw files for source", source_id=sid)
            if step_logger:
                step_logger(step="parse", source_id=sid, status="skipped", rows_out=0, started_at=_now(),
                            message="no raw files landed")
            continue
        for m in files:
            started = _now()
            try:
                n, w = parse_one(con, m, run_id)
                status = "warning" if w else "ok"
                log(logger, logging.INFO, "parsed", source_id=sid, raw_file_id=m["raw_file_id"],
                    vintage=m["vintage"], rows=n, warnings=w)
                summary[(sid, m["raw_file_id"])] = (n, w)
                if step_logger:
                    step_logger(step="parse", source_id=sid, raw_file_id=m["raw_file_id"], status=status,
                                rows_out=n, started_at=started, message=f"{w} warning(s)")
            except Exception as e:
                log(logger, logging.ERROR, "parse failed", source_id=sid, raw_file_id=m["raw_file_id"], error=repr(e))
                if step_logger:
                    step_logger(step="parse", source_id=sid, raw_file_id=m["raw_file_id"], status="failed",
                                rows_out=0, started_at=started, message=repr(e)[:500])
    return summary
