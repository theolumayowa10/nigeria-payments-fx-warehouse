"""Small, well-tested helpers shared by the parsers.

They only *read* what the publisher wrote. Anything ambiguous returns None
and the caller records a warning instead of guessing.
"""
from __future__ import annotations

import re
from datetime import date, datetime, timedelta
from typing import Any

from openpyxl.utils import get_column_letter

MONTHS = {m: i for i, m in enumerate(
    ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"], start=1)}

# Strings CBN/NBS use for "not available" (seen: 'n. a.', 'n.a.', '-', '').
NA_PATTERN = re.compile(r"^\s*(n\.?\s*a\.?|na|-+|–|—|\.\.|\*)?\s*$", re.IGNORECASE)

EXCEL_EPOCH = datetime(1899, 12, 30)


def col_letter(idx0: int) -> str:
    return get_column_letter(idx0 + 1)


def cell_text(v: Any) -> str | None:
    """Verbatim text form of a cell, for *_raw columns."""
    if v is None:
        return None
    if isinstance(v, datetime):
        return v.isoformat(sep=" ")
    if isinstance(v, date):
        return v.isoformat()
    if isinstance(v, float) and v.is_integer():
        return repr(v)  # keep '1107298.0' style so the raw type is visible
    return str(v)


def is_na(v: Any) -> bool:
    return v is None or (isinstance(v, str) and bool(NA_PATTERN.match(v)))


def to_number(v: Any) -> float | None:
    """Parse a numeric cell. Accepts numbers and numeric strings with thousands
    separators ('1,558,905,734,175,560.00'). Returns None for NA markers or text."""
    if v is None or isinstance(v, bool):
        return None
    if isinstance(v, (int, float)):
        return float(v)
    if isinstance(v, str):
        s = v.strip().replace(",", "").replace(" ", "")
        if not s or NA_PATTERN.match(s):
            return None
        if re.fullmatch(r"[-+]?\d+(\.\d+)?([eE][-+]?\d+)?", s):
            return float(s)
    return None


def excel_serial_to_date(x: float) -> date:
    return (EXCEL_EPOCH + timedelta(days=float(x))).date()


def to_month(v: Any) -> str | None:
    """Period cell -> 'YYYY-MM' when the cell itself carries a full date.

    Handles datetime/date (openpyxl date-formatted cells), Excel serial numbers
    in a plausible range (1982-2064), and ISO-like strings ('2025-01').
    Month-name-only cells ('Jan') return None: the year must come from context.
    """
    if isinstance(v, datetime):
        return f"{v.year:04d}-{v.month:02d}"
    if isinstance(v, date):
        return f"{v.year:04d}-{v.month:02d}"
    if isinstance(v, (int, float)) and not isinstance(v, bool) and 30000 <= v <= 60000:
        d = excel_serial_to_date(v)
        return f"{d.year:04d}-{d.month:02d}"
    if isinstance(v, str):
        m = re.fullmatch(r"\s*(\d{4})-(\d{1,2})(-\d{1,2})?\s*", v)
        if m and 1 <= int(m.group(2)) <= 12:
            return f"{int(m.group(1)):04d}-{int(m.group(2)):02d}"
    return None


def month_number(v: Any) -> int | None:
    """Month from a cell that may be 'Jan', 'January', 'Sept', '2025-01' or a date."""
    full = to_month(v)
    if full:
        return int(full[5:7])
    if isinstance(v, str):
        key = v.strip().lower()[:3]
        return MONTHS.get(key)
    return None


def year_value(v: Any) -> int | None:
    if isinstance(v, (int, float)) and not isinstance(v, bool) and float(v).is_integer() and 1900 <= v <= 2100:
        return int(v)
    if isinstance(v, str) and re.fullmatch(r"\s*(19|20)\d{2}\s*", v):
        return int(v)
    return None


def text_or_none(v: Any) -> str | None:
    if v is None:
        return None
    s = str(v)
    return s if s.strip() else None
