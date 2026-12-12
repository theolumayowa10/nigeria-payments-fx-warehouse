from datetime import date, datetime

import pytest

from ngpay.parsers.common import is_na, month_number, to_month, to_number, year_value


@pytest.mark.parametrize("v,expected", [
    (1107298, 1107298.0), ("1,558,905,734,175,560.00", 1558905734175560.0), ("  42 ", 42.0),
    ("n. a.", None), ("n.a.", None), ("-", None), ("", None), (None, None), ("text", None), (True, None),
])
def test_to_number(v, expected):
    assert to_number(v) == expected


@pytest.mark.parametrize("v", ["n. a.", "n.a.", "N.A", "-", " ", None])
def test_is_na(v):
    assert is_na(v)


@pytest.mark.parametrize("v,expected", [
    (datetime(2026, 3, 1), "2026-03"), (date(2003, 1, 1), "2003-01"), (37622, "2003-01"),
    (45294, "2024-01"), ("2025-01", "2025-01"), ("Jan", None), (2025, None), (None, None),
])
def test_to_month(v, expected):
    assert to_month(v) == expected


@pytest.mark.parametrize("v,expected", [("Jan", 1), ("January", 1), ("Sept", 9), ("December", 12),
                                        ("2025-02", 2), (datetime(2025, 7, 1), 7), ("Weights", None)])
def test_month_number(v, expected):
    assert month_number(v) == expected


def test_year_value():
    assert year_value(1995) == 1995 and year_value(1995.0) == 1995 and year_value("2024") == 2024
    assert year_value(45294) is None and year_value("Jan") is None
