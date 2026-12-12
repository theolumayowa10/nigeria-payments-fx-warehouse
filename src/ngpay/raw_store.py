"""Write-once raw file store.

Raw files are saved exactly as received (no decoding, no re-encoding), made
read-only, hashed with SHA-256 and registered in ``raw_file_manifest``.
If the publisher serves identical bytes again, the existing file is reused;
if the bytes changed, a new file is stored next to the old one, so earlier
vintages are never overwritten.
"""
from __future__ import annotations

import hashlib
import logging
import os
import re
import sqlite3
import stat
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from .logging_setup import log

logger = logging.getLogger("ngpay.raw_store")


@dataclass
class RawFile:
    raw_file_id: int
    source_id: str
    path: Path
    sha256: str
    vintage: str | None
    is_new: bool


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def safe_filename(name: str) -> str:
    name = name.strip().replace("\\", "/").split("/")[-1]
    name = re.sub(r"[^A-Za-z0-9._ -]+", "_", name).strip().replace(" ", "_")
    return name or "download.bin"


def store_bytes(
    con: sqlite3.Connection,
    raw_dir: Path,
    *,
    source_id: str,
    source_url: str,
    filename: str,
    data: bytes,
    http_status: int | None = None,
    content_type: str | None = None,
    last_modified: str | None = None,
    etag: str | None = None,
    vintage: str | None = None,
    acquisition: str = "http",
    notes: str | None = None,
    fetched_at: datetime | None = None,
) -> RawFile:
    digest = sha256_bytes(data)
    existing = con.execute(
        "SELECT raw_file_id, local_path, vintage FROM raw_file_manifest WHERE source_id = ? AND sha256 = ?",
        (source_id, digest),
    ).fetchone()
    if existing:
        log(logger, logging.INFO, "raw file unchanged, reusing", source_id=source_id, sha256=digest[:12],
            raw_file_id=existing["raw_file_id"])
        return RawFile(existing["raw_file_id"], source_id, Path(existing["local_path"]), digest,
                       existing["vintage"], False)

    fetched_at = fetched_at or datetime.now(timezone.utc)
    target_dir = raw_dir / source_id / fetched_at.strftime("%Y-%m-%d")
    target_dir.mkdir(parents=True, exist_ok=True)
    base = safe_filename(filename)
    target = target_dir / base
    n = 1
    while target.exists():  # never overwrite: suffix with the hash prefix
        stem, dot, ext = base.rpartition(".")
        target = target_dir / (f"{stem}__{digest[:8]}_{n}.{ext}" if dot else f"{base}__{digest[:8]}_{n}")
        n += 1
    tmp = target.with_suffix(target.suffix + ".part")
    with open(tmp, "wb") as f:
        f.write(data)
    os.replace(tmp, target)
    os.chmod(target, stat.S_IREAD | stat.S_IRGRP | stat.S_IROTH)  # read-only on disk
    if sha256_file(target) != digest:  # paranoia: verify what landed on disk
        raise IOError(f"hash mismatch after writing {target}")

    cur = con.execute(
        """INSERT INTO raw_file_manifest (source_id, source_url, local_path, sha256, size_bytes, http_status,
               content_type, last_modified, etag, fetched_at_utc, vintage, acquisition, notes)
           VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)""",
        (source_id, source_url, str(target), digest, len(data), http_status, content_type, last_modified, etag,
         fetched_at.isoformat(timespec="seconds"), vintage, acquisition, notes),
    )
    con.commit()
    log(logger, logging.INFO, "raw file stored", source_id=source_id, path=str(target), bytes=len(data),
        sha256=digest[:12], vintage=vintage)
    return RawFile(cur.lastrowid, source_id, target, digest, vintage, True)


def import_file(con: sqlite3.Connection, raw_dir: Path, *, path: Path, source_id: str, source_url: str,
                vintage: str | None = None, notes: str | None = None) -> RawFile:
    """Register a file obtained outside the HTTP fetcher (e.g. saved from a browser
    where the pipeline host cannot reach the publisher). Bytes are copied unchanged."""
    data = Path(path).read_bytes()
    return store_bytes(con, raw_dir, source_id=source_id, source_url=source_url, filename=Path(path).name,
                       data=data, vintage=vintage, acquisition="manual_import", notes=notes)


def latest_files(con: sqlite3.Connection, source_id: str) -> list[sqlite3.Row]:
    """Latest stored file per vintage for a source."""
    return con.execute(
        """SELECT m.* FROM raw_file_manifest m
           WHERE m.source_id = ?
             AND m.raw_file_id = (SELECT MAX(raw_file_id) FROM raw_file_manifest m2
                                  WHERE m2.source_id = m.source_id
                                    AND COALESCE(m2.vintage,'') = COALESCE(m.vintage,''))
           ORDER BY m.raw_file_id""",
        (source_id,),
    ).fetchall()
