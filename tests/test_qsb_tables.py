import re

import pytest

from ngpay.parsers.qsb_tables import parse_workbook
from ngpay.parsers.simple_sources import parse_epayment_html

from .conftest import FIX


@pytest.fixture(scope="module")
def parsed(qsb_xlsx):
    return parse_workbook(qsb_xlsx, raw_file_id=1, vintage="stabull-2026-no2b")


def cells(parsed, table, **kw):
    return [c for c in parsed.cells if c["table_code"] == table and all(c[k] == v for k, v in kw.items())]


def test_tables_found_by_title_not_sheet_name(parsed):
    assert parsed.found == {"A9": "A9", "C1.1b": "C1.1b", "D13": "D13 "}  # note trailing space


def test_a9_shape_and_lineage(parsed):
    a9 = cells(parsed, "A9", row_kind="period")
    periods = sorted({c["period_month"] for c in a9})
    assert periods[0] == "2003-01" and periods[-1] == "2026-03" and len(periods) == 279
    assert len(a9) == 279 * 24  # 12 channels x (Vol, Val) per month, every cell landed incl. 'n. a.'
    pos = cells(parsed, "A9", period_month="2023-12", header_1_raw="POS  ", header_2_raw="Vol ")
    assert len(pos) == 1 and pos[0]["value_num"] == 937716612 and pos[0]["excel_col"] == "F"


def test_a9_keeps_na_markers_verbatim(parsed):
    nip = cells(parsed, "A9", period_month="2020-05", header_1_raw="NIP", header_2_raw="Vol ")[0]
    assert nip["value_num"] is None and nip["is_na_marker"] == 1 and nip["value_raw"] in ("n. a.", "n.a.")


def test_a9_definition_footnotes_landed(parsed):
    notes = " | ".join(n["note_raw"] for n in parsed.notes if n["table_code"] == "A9")
    assert "From 2020 data captured includes intra-bank transactions." in notes
    assert "Effective October 2018" in notes


def test_a9_reconciles_to_epayment_page(parsed):
    """Cross-source check from the audit: 2023 annual sums of A.9 equal the e-payment page."""
    rows, _, _ = parse_epayment_html(FIX / "epayment_stats.html", raw_file_id=2)
    page = {r["channel_raw"]: r for r in rows if r["period_start"] == "2023-01"}
    mapping = {"POS TRANSACTIONS": "POS  ", "ATM TRANSACTIONS": "ATM", "Cheques": "Cheque"}
    for page_label, a9_label in mapping.items():
        vol = sum(c["value_num"] for c in cells(parsed, "A9", header_1_raw=a9_label, header_2_raw="Vol ")
                  if c["period_month"].startswith("2023"))
        val = sum(c["value_num"] for c in cells(parsed, "A9", header_1_raw=a9_label, header_2_raw="Val (N'Mil)")
                  if c["period_month"].startswith("2023"))
        assert vol == page[page_label]["volume_num"]
        assert abs(val * 1e6 - page[page_label]["value_num"]) / page[page_label]["value_num"] < 1e-9


def test_d13_fx(parsed):
    d = cells(parsed, "D13", period_month="2023-06", header_1_raw="Monthly Averages", header_2_raw="I&E /NFEM")
    assert len(d) == 1 and round(d[0]["value_num"], 4) == 610.7072
    end = cells(parsed, "D13", period_month="2026-06", header_1_raw="End-Period", header_2_raw="I&E /NFEM")
    assert round(end[0]["value_num"], 4) == 1379.6842
    dash = cells(parsed, "D13", period_month="2023-06", header_2_raw="WDAS/RDAS")
    assert all(c["value_raw"] == "-" and c["is_na_marker"] == 1 for c in dash)
    notes = " | ".join(n["note_raw"] for n in parsed.notes if n["table_code"] == "D13")
    assert "I&E Window was renamed NFEM in 2023" in notes


def test_c11b_cpi_and_weights(parsed):
    c = cells(parsed, "C1.1b", period_month="2025-01", header_1_raw="All Items Index", header_2_raw="Monthly")
    assert len(c) == 1 and c[0]["value_num"] == 110.68 and c[0]["weight_raw"] in ("100", "100.0")
    periods = sorted({x["period_month"] for x in cells(parsed, "C1.1b")})
    assert periods[0] == "2024-01" and periods[-1] == "2026-06"
    notes = " | ".join(n["note_raw"] for n in parsed.notes if n["table_code"] == "C1.1b")
    assert re.search(r"recomputed in January 2026", notes)


def test_no_unexpected_warnings(parsed):
    codes = {w["code"] for w in parsed.warnings}
    assert codes <= {"extra_header_rows_ignored"}, parsed.warnings[:5]


def test_d13_annual_average_rows_are_cells_not_notes(parsed):
    rows = cells(parsed, "D13", row_kind="summary", header_1_raw="Monthly Averages", header_2_raw="I&E /NFEM")
    years = {c["summary_year"] for c in rows}
    assert 2018 in years and 2025 in years
    assert all(c["period_month"] is None and c["period_raw"].startswith("Annual Average") for c in rows)
    assert not [n for n in parsed.notes if n["note_raw"].startswith("Annual Average")]
    # the published 2025 annual average equals the mean of the 12 published monthly averages
    months = [c["value_num"] for c in cells(parsed, "D13", row_kind="period", header_1_raw="Monthly Averages",
                                            header_2_raw="I&E /NFEM") if c["period_month"].startswith("2025")]
    pub = next(c["value_num"] for c in rows if c["summary_year"] == 2025)
    assert len(months) == 12 and abs(sum(months) / 12 - pub) < 0.01
