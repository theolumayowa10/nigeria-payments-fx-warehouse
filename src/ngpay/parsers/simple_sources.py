"""Parsers for the JSON and HTML sources: QSB catalogue, NFEM daily rates,
the e-Payment statistics page, and the NBS CPI release list."""
from __future__ import annotations

import json
import re
from datetime import datetime
from pathlib import Path

from bs4 import BeautifulSoup

from .common import to_number

# ---------------------------------------------------------------- QSB index

def parse_qsb_index(path: Path, *, raw_file_id: int) -> list[dict]:
    items = json.loads(Path(path).read_bytes().decode("utf-8-sig"))
    rows = []
    for it in items:
        title = it.get("title")
        dd = it.get("documentDate")
        iso = None
        if isinstance(dd, str):
            try:
                iso = datetime.strptime(dd.strip(), "%d/%m/%Y").date().isoformat()
            except ValueError:
                iso = None
        rows.append(dict(
            raw_file_id=raw_file_id, item_id=it.get("id"), ref_no_raw=it.get("refNo"), title_raw=title,
            document_date_raw=dd, document_date=iso, link_raw=it.get("link"), file_size_raw=it.get("filesize"),
            is_statistical_tables=int(bool(title and re.search(r"statistical\s+tables", title, re.I))),
        ))
    return rows


# ---------------------------------------------------------------- NFEM daily

NFEM_FIELDS = {
    "id": "id_raw",
    "ratedate": "ratedate_raw",
    "weightedAvgRate": "weighted_avg_rate_raw",
    "highestrate": "highest_rate_raw",
    "lowestrate": "lowest_rate_raw",
    "closingrate": "closing_rate_raw",
    "simpleAvgRate": "simple_avg_rate_raw",
    "noOfDeals": "no_of_deals_raw",
    "noOfDeals_InterBank": "no_of_deals_interbank_raw",
    "nfeM_Total_Turnover": "nfem_total_turnover_raw",
    "interBank_Total_Turnover": "interbank_total_turnover_raw",
}


def parse_nfem_date(s: str | None) -> str | None:
    """'December-02-2024' -> '2024-12-02'. 'May-' style abbreviations are handled too."""
    if not s:
        return None
    for fmt in ("%B-%d-%Y", "%b-%d-%Y"):
        try:
            return datetime.strptime(s.strip(), fmt).date().isoformat()
        except ValueError:
            continue
    return None


def parse_nfem(path: Path, *, raw_file_id: int) -> tuple[list[dict], list[dict]]:
    payload = json.loads(Path(path).read_bytes().decode("utf-8-sig"))
    rows, warnings, counts = [], [], {}
    unknown = set()
    for i, rec in enumerate(payload):
        unknown |= set(rec) - set(NFEM_FIELDS)
        d = parse_nfem_date(rec.get("ratedate"))
        if d is None:
            warnings.append(dict(code="unparsed_date", location=f"payload[{i}]", detail=repr(rec.get("ratedate"))))
        counts[d] = counts.get(d, 0) + 1
        row = dict(raw_file_id=raw_file_id, payload_index=i, rate_date=d, dup_rank_in_payload=counts[d])
        for k, col in NFEM_FIELDS.items():
            v = rec.get(k)
            row[col] = None if v is None else str(v)
        rows.append(row)
    for d, n in counts.items():
        if n > 1:
            warnings.append(dict(code="duplicate_date_in_payload", location=d, detail=f"{n} records"))
    if unknown:
        warnings.append(dict(code="unexpected_fields", location="payload", detail=",".join(sorted(unknown))))
    return rows, warnings


# ---------------------------------------------------------------- e-Payment page

CAPTION_RE = re.compile(r"(figures|data|e-?payment).*\b(19|20)\d{2}\b", re.I)
MONTHS_FULL = ["january", "february", "march", "april", "may", "june", "july", "august", "september",
               "october", "november", "december"]


def caption_period(caption: str | None) -> tuple[str | None, str | None]:
    """'... JANUARY TO JUNE 2024' -> ('2024-01','2024-06'); '... for 2018' -> ('2018-01','2018-12')."""
    if not caption:
        return None, None
    c = caption.lower()
    m = re.search(r"(" + "|".join(MONTHS_FULL) + r")\s+to\s+(" + "|".join(MONTHS_FULL) + r")\s+((?:19|20)\d{2})", c)
    if m:
        y = m.group(3)
        return f"{y}-{MONTHS_FULL.index(m.group(1)) + 1:02d}", f"{y}-{MONTHS_FULL.index(m.group(2)) + 1:02d}"
    m = re.search(r"\b((?:19|20)\d{2})\b", c)
    if m:
        return f"{m.group(1)}-01", f"{m.group(1)}-12"
    return None, None


def parse_epayment_html(path: Path, *, raw_file_id: int) -> tuple[list[dict], list[dict], list[dict]]:
    html = Path(path).read_bytes().decode("utf-8", errors="replace")
    soup = BeautifulSoup(html, "lxml")
    rows, notes, warnings = [], [], []
    for ti, table in enumerate(soup.find_all("table")):
        caption = None
        for s in table.find_all_previous(string=True, limit=60):
            t = " ".join(s.split())
            if CAPTION_RE.search(t) and not re.fullmatch(r"[\d,.\s]+", t):
                caption = t
                break
        if caption is None:
            warnings.append(dict(code="no_caption", location=f"table[{ti}]", detail=""))
        start, end = caption_period(caption)
        trs = table.find_all("tr")
        header = [" ".join(c.get_text(" ").split()) for c in trs[0].find_all(["th", "td"])] if trs else []
        if [h.lower() for h in header[:3]] != ["channels", "volume", "value"]:
            warnings.append(dict(code="unexpected_header", location=f"table[{ti}]", detail=repr(header)))
        for ri, tr in enumerate(trs[1:], start=1):
            cells = [c.get_text(" ") for c in tr.find_all(["th", "td"])]
            if not any(x.strip() for x in cells):
                continue
            cells += [None] * (3 - len(cells))
            ch, vol, val = (" ".join(x.split()) if x is not None else None for x in cells[:3])
            rows.append(dict(
                raw_file_id=raw_file_id, table_index=ti, caption_raw=caption, period_start=start, period_end=end,
                row_index=ri, channel_raw=ch, volume_raw=vol, value_raw=val, volume_num=to_number(vol),
                value_num=to_number(val), is_total_row=int(bool(ch and re.search(r"\btotal\b", ch, re.I))),
            ))
            if len(cells) > 3 and any((x or "").strip() for x in cells[3:]):
                warnings.append(dict(code="extra_cells", location=f"table[{ti}] row {ri}", detail=repr(cells[3:])))
        # The note paragraph that follows a table (e.g. which channels the total covers).
        nxt = table.find_next(string=re.compile(r"^\s*Note\s*:", re.I))
        if nxt:
            following_table = nxt.find_previous("table")
            if following_table is table:
                notes.append(dict(raw_file_id=raw_file_id, table_index=ti, note_raw=" ".join(nxt.split())))
    return rows, notes, warnings


# ---------------------------------------------------------------- NBS release list

def parse_nbs_release_list(html_bytes: bytes, *, raw_file_id: int | None = None) -> list[dict]:
    soup = BeautifulSoup(html_bytes.decode("utf-8", errors="replace"), "lxml")
    out = []
    for span in soup.select("span.resource-info"):
        block = span.find_parent(class_=re.compile(r"\bresource\b"))
        a = block.select_one("a[data-filename]") if block else None
        if not a:
            continue
        out.append(dict(
            raw_file_id=raw_file_id, resource_id=span.get("id"), title_raw=" ".join(span.get_text(" ").split()),
            filename_raw=a.get("data-filename"), extension=(a.get("data-extension") or "").lower(),
            href=a.get("href"),
        ))
    return out
