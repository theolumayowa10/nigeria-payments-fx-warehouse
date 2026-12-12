"""Builds spreadsheet fixtures from cell values captured from the real files.

The JSON fixtures were read cell-by-cell from the live CBN Q2 2026 bulletin
and NBS Dec 2024 / Oct 2026 CPI workbooks on 12 Dec 2026 (see
tests/fixtures/README.md). Here they are written back into .xlsx files with
the same sheet names, titles and cell positions, so parsers are tested
against the real layouts. Dates are written as real dates, as openpyxl reads
them from the publisher's date-formatted cells.
"""
from __future__ import annotations

import io
import json
import zipfile
from pathlib import Path

import pytest
from openpyxl import Workbook

from ngpay.parsers.common import excel_serial_to_date

FIX = Path(__file__).parent / "fixtures"


def _write_sheet(ws, rows, date_col0=True):
    for r, row in enumerate(rows, start=1):
        for c, v in enumerate(row, start=1):
            if v is None:
                continue
            if c == 1 and date_col0 and isinstance(v, (int, float)) and 30000 <= v <= 60000:
                ws.cell(r, c, excel_serial_to_date(v)).number_format = "mmm-yy"
            else:
                ws.cell(r, c, v)


def build_workbook(sheets: dict, date_col0=True) -> bytes:
    wb = Workbook()
    wb.remove(wb.active)
    for name, rows in sheets.items():
        _write_sheet(wb.create_sheet(name), rows, date_col0)
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


@pytest.fixture(scope="session")
def qsb_xlsx(tmp_path_factory) -> Path:
    cells = json.loads((FIX / "qsb_cells.json").read_text())
    order = ["Menu", "A9", "C1.1a", "C1.1b", "D13 "]
    p = tmp_path_factory.mktemp("qsb") / "Q2_2026_bulletin_Combine.xlsx"
    p.write_bytes(build_workbook({k: cells[k] for k in order}))
    return p


@pytest.fixture(scope="session")
def nbs_dec24_xlsx(tmp_path_factory) -> Path:
    cells = json.loads((FIX / "nbs_cells.json").read_text())
    p = tmp_path_factory.mktemp("nbs") / "CPI_Tables_Dec2024.xlsx"
    p.write_bytes(build_workbook({"Table1": cells["dec24_Table1"]}, date_col0=False))
    return p


@pytest.fixture(scope="session")
def nbs_oct26_zip(tmp_path_factory) -> Path:
    cells = json.loads((FIX / "nbs_cells.json").read_text())
    x = build_workbook({"Table1": cells["oct26_Table1"], "Table1 (2)": [["empty copy"]]}, date_col0=False)
    p = tmp_path_factory.mktemp("nbs") / "CPI_OCTOBER_2026.zip"
    with zipfile.ZipFile(p, "w") as z:
        z.writestr("CPI_OCTOBER_2026.pdf", b"%PDF-1.4 placeholder")
        z.writestr("cpi_1New_October2026.xlsx", x)
    return p
