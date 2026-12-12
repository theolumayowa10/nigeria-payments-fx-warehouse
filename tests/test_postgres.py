"""PostgreSQL backend: builds the warehouse from the same fixture landing data and checks that
every table and view matches the SQLite build. Runs only when NGPAY_PG_DSN points at a server
(the CI workflow starts a PostgreSQL service for this); otherwise skipped."""
import csv
import os

import pytest

from .test_warehouse import wh  # noqa: F401  (reuse the SQLite fixture warehouse)

DSN = os.environ.get("NGPAY_PG_DSN")
pytestmark = pytest.mark.skipif(not DSN, reason="set NGPAY_PG_DSN to run the PostgreSQL parity tests")


@pytest.fixture(scope="module")
def pgwh(wh, tmp_path_factory):  # noqa: F811
    from ngpay import decompose as dc
    from ngpay import pg
    lite, _ = wh
    schema = f"ngpay_test_{os.getpid()}"
    con = pg.PgConnection(DSN, schema)
    dq = pg.build(lite, con)
    out = tmp_path_factory.mktemp("dc")
    dc.write(con, dc.run(con), out / "pg")       # decomposition on each backend, from its own warehouse
    dc.write(lite, dc.run(lite), out / "lite")
    yield lite, con, {r["check_id"]: r for r in dq}
    con.raw.execute(f'DROP SCHEMA IF EXISTS "{schema}" CASCADE')
    con.commit()
    con.close()


def test_postgres_build_passes_quality_gate(pgwh):
    _, _, dq = pgwh
    assert [k for k, r in dq.items() if r["severity"] == "error" and r["status"] == "fail"] == []
    assert dq["recon_R5"]["status"] == "pass"


def test_every_warehouse_object_matches_sqlite(pgwh):
    from ngpay import pg
    lite, con, _ = pgwh
    objs = pg.warehouse_objects(lite)
    assert len(objs) >= 40 and {"fact_payments", "an_channel_monthly", "dc_total"} <= set(objs)
    assert pg.compare(lite, con) == {}


def test_headline_numbers_identical(pgwh):
    lite, con, _ = pgwh
    sql = "SELECT year, volume, value_ngn, value_ngn_real_2024, value_usd FROM an_core_total_annual ORDER BY year"
    a, b = lite.execute(sql).fetchall(), con.execute(sql).fetchall()
    assert len(a) == len(b) == 6
    for ra, rb in zip(a, b):
        assert ra[0] == rb[0] and all(abs(x - y) <= 1e-9 * abs(x) for x, y in zip(ra[1:], rb[1:]))


def test_powerbi_export_identical(pgwh, tmp_path):
    from ngpay.export import export_powerbi
    lite, con, _ = pgwh
    assert export_powerbi(lite, tmp_path / "s") == export_powerbi(con, tmp_path / "p")
    for f in sorted((tmp_path / "s").glob("*.csv")):
        if f.name == "data_quality.csv":       # message text embeds engine-formatted numbers
            continue
        a = list(csv.reader(open(f, encoding="utf-8")))
        b = list(csv.reader(open(tmp_path / "p" / f.name, encoding="utf-8")))
        assert len(a) == len(b) and a[0] == b[0], f.name
        for ra, rb in zip(a, b):
            for x, y in zip(ra, rb):
                if x != y:
                    assert abs(float(x) - float(y)) <= 1e-9 * max(abs(float(x)), 1.0), (f.name, ra[:3], x, y)
