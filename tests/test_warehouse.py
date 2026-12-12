"""Builds the SQL warehouse on the fixture-backed landing data and checks the
layers, the data quality gate and the reconciliations."""
import pytest

from ngpay.landing import connect
from ngpay.pipeline import run_parse
from ngpay.raw_store import import_file
from ngpay.warehouse import build

from .conftest import FIX


@pytest.fixture(scope="module")
def wh(tmp_path_factory, qsb_xlsx, nbs_dec24_xlsx, nbs_oct26_zip):
    d = tmp_path_factory.mktemp("wh")
    con = connect(d / "warehouse.db")
    for path, sid, vintage in [
        (FIX / "qsb_index.json", "cbn_qsb_index", None),
        (qsb_xlsx, "cbn_qsb_tables", "stabull-2026-no2b"),
        (FIX / "nfem_rates.json", "cbn_nfem_daily", None),
        (FIX / "epayment_stats.html", "cbn_epayment_page", None),
        (nbs_dec24_xlsx, "nbs_cpi_file", "December 2024 CPI Tables"),
        (nbs_oct26_zip, "nbs_cpi_file", "October 2026 CPI Report"),
    ]:
        import_file(con, d / "raw", path=path, source_id=sid, source_url="test://fixture", vintage=vintage)
    run_parse(con, "t")
    dq = build(con)
    return con, {r["check_id"]: r for r in dq}


def q(con, sql, *a):
    return [tuple(r) for r in con.execute(sql, a).fetchall()]


def test_no_blocking_dq_failures(wh):
    _, dq = wh
    blocking = [k for k, r in dq.items() if r["severity"] == "error" and r["status"] == "fail"]
    assert blocking == []


def test_build_is_idempotent(wh):
    con, _ = wh
    before = q(con, "SELECT COUNT(*) FROM fact_payments")[0][0]
    build(con)
    assert q(con, "SELECT COUNT(*) FROM fact_payments")[0][0] == before


def test_cpi_splice(wh):
    con, _ = wh
    f = q(con, "SELECT splice_factor, overlap_months FROM core_cpi_splice WHERE cpi_series='HEADLINE'")[0]
    assert round(f[0], 6) == 7.618304 and f[1] == 24
    src = dict(q(con, """SELECT d.period_month, c.cpi_source FROM fact_cpi c JOIN dim_date d USING (date_key)
                         WHERE cpi_series='HEADLINE' AND d.period_month IN ('2022-12','2023-01')"""))
    assert src == {"2022-12": "nbs_nov2009_base_rescaled", "2023-01": "nbs_2024_base"}


def test_channel_regimes_applied(wh):
    con, _ = wh
    reg = dict(q(con, """SELECT d.period_month, c.regime_code FROM fact_payments f JOIN dim_date d USING (date_key)
                         JOIN dim_channel c USING (channel_key) WHERE f.channel_code='MOBILE'
                         AND d.period_month IN ('2020-12','2021-01')"""))
    assert reg == {"2020-12": "MOBILE_MONEY", "2021-01": "MOBILE_APP_BANK"}
    # NIP after its return is never counted in like-for-like totals
    assert q(con, "SELECT MAX(in_core_total) FROM fact_payments WHERE channel_code='NIP'")[0][0] == 0


def test_core_total_and_conversions(wh):
    con, _ = wh
    rows = q(con, "SELECT COUNT(*), MIN(channels_reported), MAX(channels_reported) FROM mart_payments_core_total")[0]
    assert rows == (63, 5, 5)  # Jan 2021 to Mar 2026, five like-for-like channels every month
    r = q(con, """SELECT value_ngn, value_ngn_real_2024, cpi_index_2024, value_usd, usd_ngn_avg
                  FROM mart_payments_monthly WHERE channel_code='POS' AND period_month='2023-12'""")[0]
    assert abs(r[1] - r[0] * 100 / r[2]) < 1e-3 and abs(r[3] - r[0] / r[4]) < 1e-3


def test_reconciliations(wh):
    con, dq = wh
    for k in ("recon_R2", "recon_R3", "recon_R4", "recon_R5"):
        assert dq[k]["status"] == "pass", (k, dq[k]["observed"])
    # R1: every 2019-2024 channel-year matches; the only mismatches are 2018 (pre-window, documented)
    bad = q(con, "SELECT DISTINCT year FROM recon_payments_a9_vs_epayment WHERE status='mismatch'")
    assert bad in ([], [(2018,)])
