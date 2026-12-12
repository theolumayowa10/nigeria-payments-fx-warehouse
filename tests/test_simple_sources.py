from ngpay.config import Settings
from ngpay.fetch import encode_url, select_nbs_files, select_qsb_vintages
from ngpay.parsers.simple_sources import (caption_period, parse_epayment_html, parse_nbs_release_list,
                                          parse_nfem, parse_nfem_date, parse_qsb_index)

from .conftest import FIX


def test_nfem_payload():
    rows, warnings = parse_nfem(FIX / "nfem_rates.json", raw_file_id=1)
    assert len(rows) == 509
    dates = sorted(r["rate_date"] for r in rows)
    assert dates[0] == "2024-12-02" and dates[-1] == "2026-12-11"
    dups = [r for r in rows if r["dup_rank_in_payload"] > 1]
    assert len(dups) == 6  # kept in landing, flagged; de-duplicated in staging
    assert sum(w["code"] == "duplicate_date_in_payload" for w in warnings) == 6
    r = next(r for r in rows if r["rate_date"] == "2026-12-10")
    assert r["weighted_avg_rate_raw"] == "1395.2853"  # verbatim string


def test_nfem_date_formats():
    assert parse_nfem_date("December-02-2024") == "2024-12-02"
    assert parse_nfem_date("May-23-2025") == "2025-05-23"
    assert parse_nfem_date("garbage") is None


def test_epayment_page():
    rows, notes, warnings = parse_epayment_html(FIX / "epayment_stats.html", raw_file_id=1)
    assert not warnings
    assert len({r["table_index"] for r in rows}) == 7
    h1 = [r for r in rows if r["table_index"] == 0]
    assert (h1[0]["period_start"], h1[0]["period_end"]) == ("2024-01", "2024-06")
    tot = next(r for r in rows if r["period_start"] == "2023-01" and r["is_total_row"])
    assert tot["volume_num"] == 38730537534 and tot["value_raw"] == "2,240,794,454,444,110.00"
    assert any("Note: E-payment includes ATM" in n["note_raw"] for n in notes)
    # 2018 and 2019 tables have no total row
    assert not [r for r in rows if r["period_start"] in ("2018-01", "2019-01") and r["is_total_row"]]


def test_caption_period():
    assert caption_period("Industry E-Payment Figures for 2018") == ("2018-01", "2018-12")
    assert caption_period("INDUSTRY DATA ... FOR JANUARY TO JUNE 2024") == ("2024-01", "2024-06")


def test_qsb_index_and_vintage_selection():
    rows = parse_qsb_index(FIX / "qsb_index.json", raw_file_id=1)
    assert len(rows) == 103
    chosen = select_qsb_vintages(rows, ("stabull-2025-no4b", "stabull-2024-no4b"))
    refs = [c["ref_no_raw"].strip() for c in chosen]
    assert refs[0] == "stabull-2026-no2b" and set(refs[1:]) == {"stabull-2025-no4b", "stabull-2024-no4b"}
    assert encode_url("https://www.cbn.gov.ng/Out/2026/STD/Q2 2026 bulletin_Combine.xlsx").endswith(
        "/Out/2026/STD/Q2%202026%20bulletin_Combine.xlsx")


def test_nbs_release_list_and_selection():
    rel = parse_nbs_release_list((FIX / "nbs_cpi_related_materials.html").read_bytes())
    titles = {r["title_raw"] for r in rel}
    assert "December 2024 CPI Tables" in titles and "October 2026 CPI Report" in titles
    chosen = select_nbs_files(rel, Settings())
    assert [c["title_raw"] for c in chosen] == [
        "December 2024 CPI Tables", "Highlights of 2024 CPI Rebasing Results", "October 2026 CPI Report"]
    assert chosen[-1]["extension"] == "zip"
