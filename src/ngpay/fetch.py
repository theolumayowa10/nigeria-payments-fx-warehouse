"""Fetch step: download every source and land the bytes untouched.

Order matters only where one source tells us where another lives:
the QSB catalogue gives the workbook URLs, and the NBS catalogue page gives
the CPI file URLs. Everything else is a fixed endpoint.
"""
from __future__ import annotations

import logging
import re
import sqlite3
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote, urljoin, urlsplit, urlunsplit

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from .config import CBN_BASE, SOURCES, Settings
from .logging_setup import log
from .parsers.simple_sources import parse_nbs_release_list, parse_qsb_index
from .raw_store import RawFile, store_bytes

logger = logging.getLogger("ngpay.fetch")


@dataclass
class Response:
    url: str
    status: int
    content: bytes
    headers: dict


class Http:
    def __init__(self, settings: Settings):
        self.s = requests.Session()
        self.s.headers["User-Agent"] = settings.user_agent
        retry = Retry(total=4, backoff_factor=2, status_forcelist=(429, 500, 502, 503, 504),
                      allowed_methods=("GET",))
        self.s.mount("https://", HTTPAdapter(max_retries=retry))
        self.timeout = settings.timeout_s
        self.pause = settings.request_pause_s
        self._last = 0.0

    def get(self, url: str) -> Response:
        wait = self.pause - (time.monotonic() - self._last)
        if wait > 0:
            time.sleep(wait)  # be polite to small government servers
        t0 = time.monotonic()
        r = self.s.get(url, timeout=self.timeout)
        self._last = time.monotonic()
        log(logger, logging.INFO, "GET", url=url, status=r.status_code, bytes=len(r.content),
            secs=round(self._last - t0, 2))
        r.raise_for_status()
        return Response(r.url, r.status_code, r.content, dict(r.headers))


def encode_url(url: str) -> str:
    """CBN links contain spaces ('/Out/2026/STD/Q2 2026 bulletin_Combine.xlsx')."""
    parts = urlsplit(url)
    return urlunsplit((parts.scheme, parts.netloc, quote(parts.path, safe="/%"), parts.query, parts.fragment))


def _store(con, settings, http, *, source_id, url, filename, vintage=None) -> RawFile:
    r = http.get(url)
    return store_bytes(con, settings.raw_dir, source_id=source_id, source_url=url, filename=filename,
                       data=r.content, http_status=r.status, content_type=r.headers.get("Content-Type"),
                       last_modified=r.headers.get("Last-Modified"), etag=r.headers.get("ETag"), vintage=vintage)


def fetch_cbn_simple(con, settings, http) -> list[RawFile]:
    out = []
    for sid, fname in [("cbn_nfem_daily", "GetAllNFEM_Rates.json"),
                       ("cbn_epayment_page", "ePaymentStatistics.html")]:
        out.append(_store(con, settings, http, source_id=sid, url=SOURCES[sid].url, filename=fname))
    return out


def select_qsb_vintages(index_rows: list[dict], extra_refnos: tuple[str, ...]) -> list[dict]:
    tables = [r for r in index_rows if r["is_statistical_tables"] and r["link_raw"]]
    if not tables:
        return []
    dated = [r for r in tables if r["document_date"]]
    latest = max(dated, key=lambda r: (r["document_date"], r["item_id"] or 0))
    chosen = [latest]
    wanted = {x.strip().lower() for x in extra_refnos}
    for r in tables:
        if (r["ref_no_raw"] or "").strip().lower() in wanted and r is not latest:
            chosen.append(r)
    return chosen


def fetch_qsb(con, settings, http) -> list[RawFile]:
    idx = _store(con, settings, http, source_id="cbn_qsb_index", url=SOURCES["cbn_qsb_index"].url,
                 filename="GetQtrlyStatBulletin.json")
    rows = parse_qsb_index(idx.path, raw_file_id=idx.raw_file_id)
    chosen = select_qsb_vintages(rows, settings.qsb_extra_vintages)
    found = {(r["ref_no_raw"] or "").strip().lower() for r in chosen}
    for ref in settings.qsb_extra_vintages:
        if ref.lower() not in found:
            log(logger, logging.WARNING, "requested QSB vintage not in catalogue", ref_no=ref)
    out = [idx]
    for r in chosen:
        url = encode_url(urljoin(CBN_BASE + "/", r["link_raw"].lstrip("/")))
        vintage = (r["ref_no_raw"] or "").strip()
        out.append(_store(con, settings, http, source_id="cbn_qsb_tables", url=url,
                          filename=r["link_raw"].split("/")[-1], vintage=vintage))
    return out


MONTH_RE = re.compile(r"(January|February|March|April|May|June|July|August|September|October|November|December)\s+(\d{4})", re.I)


def _release_month(title: str) -> str | None:
    m = MONTH_RE.search(title or "")
    if not m:
        return None
    return datetime.strptime(f"{m.group(1)} {m.group(2)}", "%B %Y").strftime("%Y-%m")


def select_nbs_files(releases: list[dict], settings: Settings) -> list[dict]:
    """Old-base history workbook, the rebasing note, and the newest release."""
    chosen = []
    by_title = {r["title_raw"].strip().lower(): r for r in releases}
    for t in (settings.nbs_old_base_title, settings.nbs_rebase_doc_title):
        if t.lower() in by_title:
            chosen.append(by_title[t.lower()])
        else:
            log(logger, logging.WARNING, "NBS release not found in catalogue", title=t)
    newest = [r for r in releases if _release_month(r["title_raw"]) and r["extension"] in ("zip", "xlsx")
              and re.search(r"CPI (Report|Tables)", r["title_raw"], re.I)]
    if newest:
        top = max(newest, key=lambda r: (_release_month(r["title_raw"]), r["extension"] == "zip"))
        if top not in chosen:
            chosen.append(top)
    return chosen


def fetch_nbs(con, settings, http) -> list[RawFile]:
    page = _store(con, settings, http, source_id="nbs_cpi_catalog", url=SOURCES["nbs_cpi_catalog"].url,
                  filename="catalog_154_related_materials.html")
    releases = parse_nbs_release_list(Path(page.path).read_bytes(), raw_file_id=page.raw_file_id)
    out = [page]
    for r in select_nbs_files(releases, settings):
        out.append(_store(con, settings, http, source_id="nbs_cpi_file", url=r["href"],
                          filename=r["filename_raw"] or f"nbs_{r['resource_id']}.{r['extension']}",
                          vintage=r["title_raw"]))
    return out


FETCHERS = {
    "cbn": [fetch_cbn_simple, fetch_qsb],
    "nbs": [fetch_nbs],
}


def run_fetch(con: sqlite3.Connection, settings: Settings, publishers=("cbn", "nbs"), step_logger=None) -> list[RawFile]:
    http = Http(settings)
    stored: list[RawFile] = []
    for pub in publishers:
        for fn in FETCHERS[pub]:
            started = datetime.now(timezone.utc).isoformat(timespec="seconds")
            try:
                got = fn(con, settings, http)
                stored += got
                if step_logger:
                    step_logger(step=f"fetch:{fn.__name__}", status="ok", rows_out=len(got), started_at=started,
                                message=f"{sum(g.is_new for g in got)} new file(s)")
            except Exception as e:  # keep going: one publisher down should not block the other
                log(logger, logging.ERROR, "fetch failed", fetcher=fn.__name__, error=repr(e))
                if step_logger:
                    step_logger(step=f"fetch:{fn.__name__}", status="failed", rows_out=0, started_at=started,
                                message=repr(e)[:500])
    return stored
