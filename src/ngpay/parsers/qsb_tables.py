"""Parser for CBN Quarterly Statistical Bulletin workbooks.

Lands three tables, found by their printed title rather than sheet name
(sheet names drift between vintages, e.g. 'D13 ' with a trailing space):

- A.9  Selected Payments System Statistics (monthly volume and value by channel)
- D.13 Exchange Rates of the Naira (monthly average and end-period, by window)
- C.1.1b Composite CPI, base year 2024 = 100

Layout assumption, checked against the Q2 2026 vintage: a title row, one or
two header rows (top row merged across its sub-columns), an optional
'weights' row, then one row per month with the period in column A, then
footnotes. Anything that does not fit is logged as a warning, never coerced.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from openpyxl import load_workbook

from .common import cell_text, col_letter, is_na, text_or_none, to_month, to_number

TABLES = {
    "A9": re.compile(r"Table\s*A\.?\s*9\s*:.*payment", re.I),
    "D13": re.compile(r"Table\s*D\.?\s*13\s*:.*exchange\s+rate", re.I),
    "C1.1b": re.compile(r"Table\s*C\.?\s*1\.?\s*1\s*b\b", re.I),
}
TITLE_SCAN_ROWS = 4


@dataclass
class QsbParseResult:
    cells: list[dict] = field(default_factory=list)
    notes: list[dict] = field(default_factory=list)
    warnings: list[dict] = field(default_factory=list)
    found: dict[str, str] = field(default_factory=dict)  # table_code -> sheet name


def _row_text(row: tuple) -> str:
    return " ".join(str(v) for v in row if isinstance(v, str))


def find_tables(wb) -> dict[str, tuple[str, int, str]]:
    """table_code -> (sheet_name, title_row_index0, title_text)."""
    found: dict[str, tuple[str, int, str]] = {}
    for ws in wb.worksheets:
        head = list(ws.iter_rows(min_row=1, max_row=TITLE_SCAN_ROWS, values_only=True))
        for i, row in enumerate(head):
            text = _row_text(row)
            for code, pat in TABLES.items():
                if code not in found and pat.search(text):
                    found[code] = (ws.title, i, text.strip())
    return found


def _ffill(row: list[Any]) -> list[Any]:
    out, last = [], None
    for v in row:
        if text_or_none(v) is not None:
            last = v
        out.append(last)
    return out


def parse_sheet(rows: list[tuple], *, table_code: str, sheet_name: str, title_idx: int, title: str,
                raw_file_id: int, vintage: str | None) -> QsbParseResult:
    res = QsbParseResult()
    width = max((len(r) for r in rows), default=0)
    rows = [tuple(r) + (None,) * (width - len(r)) for r in rows]

    first_data = next((i for i in range(title_idx + 1, len(rows)) if to_month(rows[i][0])), None)
    if first_data is None:
        res.warnings.append(dict(code="no_data_rows", location=sheet_name, detail="no period in column A"))
        return res

    header_rows, weight_row = [], None
    for i in range(title_idx + 1, first_data):
        r = rows[i]
        if not any(text_or_none(v) is not None for v in r):
            continue
        if isinstance(r[0], str) and re.search(r"weight", r[0], re.I):
            weight_row = r
        else:
            header_rows.append(r)
    if not header_rows:
        res.warnings.append(dict(code="no_header_rows", location=sheet_name, detail=""))
        return res
    h2 = list(header_rows[-1])
    h1 = _ffill(list(header_rows[-2])) if len(header_rows) >= 2 else [None] * width
    if len(header_rows) > 2:
        res.warnings.append(dict(code="extra_header_rows_ignored", location=sheet_name,
                                 detail=f"{len(header_rows) - 2} header row(s) above the two used"))
    value_cols = [c for c in range(1, width) if text_or_none(h2[c]) is not None]

    seen_periods: dict[str, int] = {}
    prev_period = None
    for i in range(first_data, len(rows)):
        r = rows[i]
        period = to_month(r[0])
        row_kind = "period"
        if period is None:
            has_numbers = any(to_number(r[c]) is not None for c in value_cols)
            if has_numbers and text_or_none(r[0]) is not None and prev_period:
                # A published aggregate row inside the table, e.g. D.13 'Annual Average'.
                # Landed as cells (useful for reconciliation), tagged with the year it closes.
                row_kind = "summary"
            else:
                texts = [str(v) for v in r if text_or_none(v) is not None and isinstance(v, str)]
                if texts:
                    res.notes.append(dict(raw_file_id=raw_file_id, table_code=table_code, sheet_name=sheet_name,
                                          excel_row=i + 1, note_raw=" ".join(texts)))
                continue
        if row_kind == "summary":
            pass
        elif period in seen_periods:
            res.warnings.append(dict(code="duplicate_period", location=f"{sheet_name}!A{i + 1}",
                                     detail=f"{period} also at row {seen_periods[period]}"))
        if row_kind == "period":
            seen_periods[period] = i + 1
            if prev_period and period <= prev_period:
                res.warnings.append(dict(code="period_not_increasing", location=f"{sheet_name}!A{i + 1}",
                                         detail=f"{period} after {prev_period}"))
            prev_period = period
        for c in value_cols:
            v = r[c]
            num = to_number(v)
            res.cells.append(dict(
                raw_file_id=raw_file_id, vintage=vintage, table_code=table_code, sheet_name=sheet_name,
                table_title=title, excel_row=i + 1, excel_col=col_letter(c), period_raw=cell_text(r[0]),
                row_kind=row_kind, summary_year=int(prev_period[:4]) if row_kind == "summary" else None,
                period_month=period, header_1_raw=cell_text(h1[c]), header_2_raw=cell_text(h2[c]),
                weight_raw=cell_text(weight_row[c]) if weight_row else None, value_raw=cell_text(v),
                value_num=num, is_na_marker=int(num is None and is_na(v)),
            ))
            if num is None and not is_na(v):
                res.warnings.append(dict(code="non_numeric_value", location=f"{sheet_name}!{col_letter(c)}{i + 1}",
                                         detail=repr(v)))
    return res


def parse_workbook(path: Path, *, raw_file_id: int, vintage: str | None) -> QsbParseResult:
    path = Path(path)
    out = QsbParseResult()
    if path.suffix.lower() != ".xlsx":
        out.warnings.append(dict(code="unsupported_format", location=path.name,
                                 detail="only .xlsx vintages are parsed; file kept in raw store"))
        return out
    wb = load_workbook(path, read_only=True, data_only=True)
    try:
        found = find_tables(wb)
        for code in TABLES:
            if code not in found:
                # Older vintages can predate a table (C.1.1b, CPI 2024=100, first appears in 2025 bulletins).
                # Only the latest vintage feeds the warehouse, so this matters only if it is the latest file.
                out.warnings.append(dict(code="table_not_found", location=path.name,
                                         detail=f"{code} not in vintage {vintage or '?'}"))
        for code, (sheet, title_idx, title) in found.items():
            rows = list(wb[sheet].iter_rows(values_only=True))
            r = parse_sheet(rows, table_code=code, sheet_name=sheet, title_idx=title_idx, title=title,
                            raw_file_id=raw_file_id, vintage=vintage)
            out.cells += r.cells
            out.notes += r.notes
            out.warnings += [dict(w, location=w.get("location") or sheet) for w in r.warnings]
            out.found[code] = sheet
    finally:
        wb.close()
    return out
