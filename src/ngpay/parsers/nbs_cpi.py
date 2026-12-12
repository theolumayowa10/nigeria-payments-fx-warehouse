"""Parser for NBS CPI release workbooks (Table 1: composite CPI).

NBS workbooks are hand-maintained and the layout drifts between releases
(observed in the Step 1 audit):
- a stale hidden title ('Base September 1985 = 100') above the real one;
- the year is written only on January rows, and at least once it is missing
  (Dec 2024 file, row 354), so a naive forward-fill shifts a whole year;
- month cells mix 'Jan', 'January', '2025-01' and real dates.

The parser derives the year from the month sequence, records where the year
was inferred rather than printed, and raises a warning wherever the printed
and derived years disagree. Zip releases are read in memory; the zip itself
stays untouched in the raw store.
"""
from __future__ import annotations

import io
import re
import zipfile
from dataclasses import dataclass, field
from pathlib import Path

from openpyxl import load_workbook

from .common import cell_text, col_letter, month_number, text_or_none, to_month, to_number, year_value

SHEETS = re.compile(r"^\s*Table\s*1\s*$", re.I)


@dataclass
class NbsParseResult:
    cells: list[dict] = field(default_factory=list)
    warnings: list[dict] = field(default_factory=list)


def _ffill(row):
    out, last = [], None
    for v in row:
        if text_or_none(v) is not None:
            last = v
        out.append(last)
    return out


def parse_table1(rows: list[tuple], *, sheet_name: str, raw_file_id: int, archive_member: str | None) -> NbsParseResult:
    res = NbsParseResult()
    loc = f"{archive_member + ':' if archive_member else ''}{sheet_name}"
    width = max((len(r) for r in rows), default=0)
    rows = [tuple(r) + (None,) * (width - len(r)) for r in rows]

    def is_data(r):
        return month_number(r[1]) is not None and any(to_number(v) is not None for v in r[2:])

    first = next((i for i, r in enumerate(rows) if is_data(r)), None)
    if first is None:
        res.warnings.append(dict(code="no_data_rows", location=loc, detail=""))
        return res

    titles = [(i, str(r[0]).strip()) for i, r in enumerate(rows[:first])
              if isinstance(r[0], str) and re.match(r"\s*Table\s*\d", r[0], re.I)]
    bases = [t for _, t in titles if re.search(r"base", t, re.I)]
    title = bases[-1] if bases else (titles[-1][1] if titles else None)
    m = re.search(r"\((?:Base[^)]*)\)", title or "", re.I)
    base_label = m.group(0) if m else None
    if len({re.sub(r"\s+", " ", b) for b in bases}) > 1:
        res.warnings.append(dict(code="conflicting_titles", location=loc,
                                 detail=" | ".join(bases) + f" -> using '{title}'"))

    last_title_idx = titles[-1][0] if titles else -1
    weight_row, header_rows = None, []
    for i in range(last_title_idx + 1, first):
        r = rows[i]
        if not any(text_or_none(v) is not None for v in r):
            continue
        if any(isinstance(v, str) and re.search(r"weight", v, re.I) for v in r[:2]):
            weight_row = r
        else:
            header_rows.append(r)
    if not header_rows:
        res.warnings.append(dict(code="no_header_rows", location=loc, detail=""))
        return res
    h2 = list(header_rows[-1])
    h1 = _ffill(list(header_rows[-2])) if len(header_rows) >= 2 else [None] * width
    value_cols = [c for c in range(2, width) if text_or_none(h2[c]) is not None]

    year = None
    prev_month = None
    basis = "carried"
    for i in range(first, len(rows)):
        r = rows[i]
        if not is_data(r):
            continue
        mon = month_number(r[1])
        full = to_month(r[1])
        printed = year_value(r[0])
        if full:
            printed_from_month = int(full[:4])
            if printed and printed != printed_from_month:
                res.warnings.append(dict(code="year_label_conflict", location=f"{loc}!A{i + 1}",
                                         detail=f"col A {printed} vs month cell {r[1]!r}"))
            printed = printed_from_month
        if year is None:
            if printed is None:
                res.warnings.append(dict(code="first_row_without_year", location=f"{loc}!A{i + 1}", detail=""))
                return res
            expected = printed
        else:
            expected = year + 1 if mon <= prev_month else year
            if mon != (prev_month % 12) + 1:
                res.warnings.append(dict(code="month_sequence_break", location=f"{loc}!B{i + 1}",
                                         detail=f"month {mon} after {prev_month}"))
        if printed is not None and printed != expected:
            res.warnings.append(dict(code="printed_year_disagrees", location=f"{loc}!A{i + 1}",
                                     detail=f"printed {printed}, sequence implies {expected}; using printed"))
            expected = printed
        if printed is not None:
            source, basis = "printed", "carried"
        elif year is not None and expected != year:  # rolled into a new year with no label
            source = basis = "inferred"
            res.warnings.append(dict(code="missing_year_label", location=f"{loc}!A{i + 1}",
                                     detail=f"year rolled over without a label; inferred {expected}"))
        else:
            source = basis
        year, prev_month = expected, mon
        period = f"{year:04d}-{mon:02d}"
        for c in value_cols:
            v = r[c]
            res.cells.append(dict(
                raw_file_id=raw_file_id, archive_member=archive_member, sheet_name=sheet_name, table_title=title,
                base_label_raw=base_label, excel_row=i + 1, excel_col=col_letter(c), year_raw=cell_text(r[0]),
                month_raw=cell_text(r[1]), period_month=period, year_source=source,
                header_1_raw=cell_text(h1[c]), header_2_raw=cell_text(h2[c]),
                weight_raw=cell_text(weight_row[c]) if weight_row else None,
                value_raw=cell_text(v), value_num=to_number(v),
            ))
    return res


def _parse_xlsx_bytes(data: bytes, *, raw_file_id: int, archive_member: str | None) -> NbsParseResult:
    out = NbsParseResult()
    wb = load_workbook(io.BytesIO(data), read_only=True, data_only=True)
    try:
        sheets = [ws for ws in wb.worksheets if SHEETS.match(ws.title)]
        if not sheets:
            out.warnings.append(dict(code="table1_not_found", location=archive_member or "workbook",
                                     detail=",".join(wb.sheetnames)))
        for ws in sheets:
            r = parse_table1(list(ws.iter_rows(values_only=True)), sheet_name=ws.title,
                             raw_file_id=raw_file_id, archive_member=archive_member)
            out.cells += r.cells
            out.warnings += r.warnings
    finally:
        wb.close()
    return out


def parse_nbs_file(path: Path, *, raw_file_id: int) -> NbsParseResult:
    data = Path(path).read_bytes()
    if data[:2] == b"PK" and zipfile.is_zipfile(io.BytesIO(data)):
        z = zipfile.ZipFile(io.BytesIO(data))
        names = z.namelist()
        # An .xlsx is itself a zip: tell them apart by the OOXML content-types part.
        if "[Content_Types].xml" in names:
            return _parse_xlsx_bytes(data, raw_file_id=raw_file_id, archive_member=None)
        out = NbsParseResult()
        members = [n for n in names if n.lower().endswith(".xlsx") and not n.startswith("__MACOSX")]
        if not members:
            out.warnings.append(dict(code="no_xlsx_in_zip", location=Path(path).name, detail=",".join(names)))
        for name in members:
            r = _parse_xlsx_bytes(z.read(name), raw_file_id=raw_file_id, archive_member=name)
            out.cells += r.cells
            out.warnings += r.warnings
        return out
    out = NbsParseResult()
    out.warnings.append(dict(code="unsupported_format", location=Path(path).name,
                             detail="not an xlsx or zip; kept in raw store only"))
    return out
