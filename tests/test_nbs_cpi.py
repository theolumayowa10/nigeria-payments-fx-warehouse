import pytest

from ngpay.parsers.nbs_cpi import parse_nbs_file


def headline(res):
    return {c["period_month"]: c for c in res.cells
            if c["header_1_raw"] == "All Items Index" and c["header_2_raw"] == "Monthly"}


@pytest.fixture(scope="module")
def old(nbs_dec24_xlsx):
    return parse_nbs_file(nbs_dec24_xlsx, raw_file_id=1)


@pytest.fixture(scope="module")
def new(nbs_oct26_zip):
    return parse_nbs_file(nbs_oct26_zip, raw_file_id=2)


def test_old_base_history(old):
    h = headline(old)
    assert min(h) == "1995-01" and max(h) == "2024-12" and len(h) == 360
    assert round(h["2024-12"]["value_num"], 2) == 867.79
    assert h["2024-12"]["base_label_raw"] == "(Base November 2009 = 100)"


def test_missing_year_label_is_inferred_and_flagged(old):
    """Row 354 (January 2024) has no year in column A; a forward-fill would call it 2023."""
    w = [x for x in old.warnings if x["code"] == "missing_year_label"]
    assert len(w) == 1 and w[0]["location"].endswith("!A354")
    h = headline(old)
    assert h["2024-01"]["year_source"] == "inferred" and h["2024-01"]["excel_row"] == 354
    assert h["1995-01"]["year_source"] == "printed"


def test_stale_title_is_flagged_not_used(old):
    assert any(x["code"] == "conflicting_titles" for x in old.warnings)


def test_new_base_from_zip(new):
    h = headline(new)
    assert min(h) == "2023-01" and max(h) == "2026-10"
    assert h["2025-01"]["value_num"] == 110.68
    assert {c["archive_member"] for c in new.cells} == {"cpi_1New_October2026.xlsx"}
    assert not [x for x in new.warnings if x["code"] != "conflicting_titles"]


def test_overlap_ratio_is_constant(old, new):
    """Audit finding the Step 3 splice relies on: 2023-2024 new-base values are the old series / 7.618."""
    o, n = headline(old), headline(new)
    ratios = [o[k]["value_num"] / n[k]["value_num"] for k in o if k in n]
    assert len(ratios) == 24
    assert max(ratios) - min(ratios) < 1e-6 and round(ratios[0], 3) == 7.618
