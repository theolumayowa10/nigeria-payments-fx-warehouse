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


# ---------------------------------------------------------------- Step 4: analysis views

def test_analysis_views_build(wh):
    con, _ = wh
    n = q(con, "SELECT COUNT(*) FROM mart_payments_monthly")[0][0]
    assert q(con, "SELECT COUNT(*) FROM an_channel_monthly")[0][0] == n
    assert q(con, "SELECT COUNT(*) FROM an_value_by_basis")[0][0] == 3 * n
    assert q(con, "SELECT COUNT(*) FROM an_core_total_monthly")[0][0] == 63


def test_channel_shares_sum_to_one(wh):
    con, _ = wh
    bad = q(con, """SELECT date_key FROM an_channel_monthly WHERE in_core_total = 1
                    GROUP BY date_key HAVING ABS(SUM(share_value) - 1) > 1e-9 OR ABS(SUM(share_volume) - 1) > 1e-9""")
    assert bad == []
    assert q(con, "SELECT COUNT(*) FROM an_channel_monthly WHERE in_core_total = 0 AND share_value IS NOT NULL")[0][0] == 0


def test_yoy_matches_manual_join_and_respects_regimes(wh):
    con, _ = wh
    # every non-null YoY equals a hand-written self-join on the same channel definition, 12 months back
    diff = q(con, """SELECT a.channel_code, a.period_month FROM an_channel_monthly a
                     LEFT JOIN mart_payments_monthly p ON p.channel_code = a.channel_code
                          AND p.regime_code = a.regime_code AND p.date_key = a.date_key - 100
                     WHERE a.yoy_value_real IS NOT NULL
                       AND (p.date_key IS NULL OR ABS(a.yoy_value_real - (a.value_ngn_real_2024 / p.value_ngn_real_2024 - 1)) > 1e-9)""")
    assert diff == []
    # and every month that has a same-definition predecessor gets a YoY
    missing = q(con, """SELECT COUNT(*) FROM an_channel_monthly a JOIN mart_payments_monthly p
                        ON p.channel_code = a.channel_code AND p.regime_code = a.regime_code AND p.date_key = a.date_key - 100
                        WHERE a.yoy_volume IS NULL AND p.volume > 0""")[0][0]
    assert missing == 0
    # mobile changes definition in Jan 2021, so no YoY until Jan 2022
    yoy = dict(q(con, """SELECT period_month, yoy_volume IS NOT NULL FROM an_channel_monthly
                         WHERE channel_code = 'MOBILE' AND period_month IN ('2021-01', '2021-12', '2022-01')"""))
    assert yoy == {"2021-01": 0, "2021-12": 0, "2022-01": 1}


def test_rolling_windows_only_when_complete(wh):
    con, _ = wh
    r = dict((m, (a, s)) for m, a, s in q(con, """SELECT period_month, volume_3m_avg, volume_12m_sum FROM an_channel_monthly
                       WHERE channel_code = 'MOBILE' AND period_month IN ('2021-02', '2021-03', '2021-11', '2021-12')"""))
    assert r["2021-02"] == (None, None) and r["2021-03"][0] is not None and r["2021-11"][1] is None
    exp = q(con, """SELECT SUM(volume) FROM mart_payments_monthly WHERE channel_code = 'MOBILE'
                    AND regime_code = 'MOBILE_APP_BANK' AND period_month BETWEEN '2021-01' AND '2021-12'""")[0][0]
    assert r["2021-12"][1] == exp


def test_annual_views(wh):
    con, _ = wh
    rows = {y: (m, full, yoy) for y, m, full, yoy in q(con,
            "SELECT year, months, is_full_year, yoy_value_real FROM an_core_total_annual")}
    assert rows[2021][2] is None and rows[2022][2] is not None
    assert rows[2026][:2] == (3, 0) and rows[2026][2] is None          # partial year never compared
    # annual real value is the sum of monthly real values (each month deflated by its own CPI)
    a = q(con, "SELECT value_ngn_real_2024 FROM an_core_total_annual WHERE year = 2023")[0][0]
    m = q(con, "SELECT SUM(value_ngn_real_2024) FROM an_core_total_monthly WHERE year = 2023")[0][0]
    assert abs(a - m) < 1e-3
    mix = q(con, "SELECT year_from, year_to, COUNT(*), SUM(share_value_to) FROM an_channel_mix_shift GROUP BY 1, 2")[0]
    assert mix[:3] == (2021, 2025, 5) and abs(mix[3] - 1) < 1e-9


# ---------------------------------------------------------------- Step 5: decomposition

def test_decomposition_identities(wh, tmp_path):
    import math
    from ngpay import decompose as dc
    con, _ = wh
    res = dc.run(con)
    kinds = [r["kind"] for r in res["dc_total"]]
    assert kinds.count("annual") == 4 and kinds.count("span") == 1 and kinds[-1] == "latest_ytd"
    for r in res["dc_total"] + res["dc_channel"]:
        assert abs(r["nominal_log"] - (r["volume_log"] + r["real_ticket_log"] + r["inflation_log"])) < 1e-9
        assert abs(r["nominal_log"] - (r["volume_log"] + r["usd_ticket_log"] + r["fx_log"])) < 1e-9
        assert abs(r["nominal_mult"] - r["volume_mult"] * r["real_ticket_mult"] * r["inflation_mult"]) < 1e-9
    # span result agrees with the Step 4 annual view
    span = next(r for r in res["dc_total"] if r["kind"] == "span")
    y = dict(q(con, "SELECT year, value_ngn_real_2024 FROM an_core_total_annual"))
    assert abs(span["real_mult"] - y[2025] / y[2021]) < 1e-9
    # ticket mix split is exact and channel contributions add up to total real growth
    for m in res["dc_ticket_mix"]:
        assert abs(m["change_ngn"] - (m["within_ngn"] + m["mix_ngn"])) < 1e-6
    for p in {r["period"] for r in res["dc_total"]}:
        tot = next(r for r in res["dc_total"] if r["period"] == p)
        contrib = sum(c["contribution_to_real_growth"] for c in res["dc_channel_contribution"] if c["period"] == p)
        assert abs(contrib - (tot["real_mult"] - 1)) < 1e-9
    # shares of a near-zero nominal change are suppressed rather than shown as huge numbers
    for r in res["dc_total"]:
        assert (r["volume_share_of_nominal"] is None) == (abs(r["nominal_log"]) < dc.SHARE_MIN_NOMINAL_LOG)
    counts = dc.write(con, res, tmp_path)
    assert counts["dc_total"] == 6 and (tmp_path / "dc_total.csv").exists()
    assert q(con, "SELECT COUNT(*) FROM dc_channel")[0][0] == 30


# ---------------------------------------------------------------- Step 6: Power BI export

def test_powerbi_export(wh, tmp_path):
    import csv
    import json
    from ngpay.export import export_powerbi
    con, _ = wh
    counts = export_powerbi(con, tmp_path)
    read = lambda n: list(csv.DictReader(open(tmp_path / f"{n}.csv", encoding="utf-8")))
    for name, n in counts.items():
        assert len(read(name)) == n, name
    dates = {r["date_key"] for r in read("dim_date")}
    chans = {r["channel_key"] for r in read("dim_channel")}
    assert len(dates) == counts["dim_date"] and len(chans) == counts["dim_channel"]      # unique keys
    pay = read("fact_payments")
    assert len({(r["date_key"], r["channel_key"]) for r in pay}) == len(pay)              # unique grain
    for f in ("fact_payments", "fact_fx_monthly", "fact_fx_daily", "fact_cpi"):
        assert {r["date_key"] for r in read(f)} <= dates, f                               # no orphan rows
    assert {r["channel_key"] for r in pay} <= chans
    # plain numbers only: Power BI must never see scientific notation or thousands separators
    for f in ("fact_payments", "fact_cpi", "decomposition_total"):
        for r in read(f):
            for k, v in r.items():
                assert "e+" not in v and "e-" not in v.lower().replace("e-payment", ""), (f, k, v)
    # the export reproduces the analysis: core 2025 nominal and real totals from the CSV alone
    core = {r["channel_key"] for r in read("dim_channel") if r["in_core_total"] == "1"}
    win = {r["date_key"] for r in read("dim_date") if r["is_core_window"] == "1" and r["year"] == "2025"}
    nom = sum(float(r["value_ngn"]) for r in pay if r["channel_key"] in core and r["date_key"] in win)
    real = sum(float(r["value_ngn_real_2024"]) for r in pay if r["channel_key"] in core and r["date_key"] in win)
    exp = q(con, "SELECT value_ngn, value_ngn_real_2024 FROM an_core_total_annual WHERE year = 2025")[0]
    assert abs(nom - exp[0]) / exp[0] < 1e-12 and abs(real - exp[1]) / exp[1] < 1e-12
    # every column documented, manifest carries lineage
    assert all(r["description"] for r in read("data_dictionary"))
    m = json.loads((tmp_path / "manifest.json").read_text())
    assert m["data_quality"]["blocking_failures"] == 0 and len(m["raw_files"]) == 6
    assert all(len(f["sha256"]) == 64 for f in m["raw_files"])


# ---------------------------------------------------------------- several QSB vintages landed

def test_older_vintages_are_landed_but_never_used(tmp_path, qsb_xlsx, nbs_dec24_xlsx, nbs_oct26_zip):
    """`fetch` lands the latest bulletin plus Q4 2025 and Q4 2024. An older vintage may lack C.1.1b
    and may carry different (pre-revision) numbers; neither may reach the warehouse."""
    import json
    from .conftest import build_workbook
    cells = json.loads((FIX / "qsb_cells.json").read_text())
    old_a9 = [list(r) for r in cells["A9"]]
    for r in old_a9:                      # pretend every A.9 number was later revised
        for i, v in enumerate(r):
            if i > 0 and isinstance(v, (int, float)):
                r[i] = v * 2
    old = tmp_path / "Q4_2024_bulletin.xlsx"
    old.write_bytes(build_workbook({"Menu": cells["Menu"], "A9": old_a9, "D13 ": cells["D13 "]}))

    def make(with_old):
        d = tmp_path / ("multi" if with_old else "single")
        con = connect(d / "warehouse.db")
        files = [(FIX / "qsb_index.json", "cbn_qsb_index", None),
                 (qsb_xlsx, "cbn_qsb_tables", "stabull-2026-no2b"),
                 (FIX / "nfem_rates.json", "cbn_nfem_daily", None),
                 (FIX / "epayment_stats.html", "cbn_epayment_page", None),
                 (nbs_dec24_xlsx, "nbs_cpi_file", "December 2024 CPI Tables"),
                 (nbs_oct26_zip, "nbs_cpi_file", "October 2026 CPI Report")]
        if with_old:
            files.insert(1, (old, "cbn_qsb_tables", "stabull-2024-no4b"))   # landed first, so a lower id
        for path, sid, vintage in files:
            import_file(con, d / "raw", path=path, source_id=sid, source_url="test://fixture", vintage=vintage)
        run_parse(con, "t")
        return con, {r["check_id"]: r for r in build(con)}

    single, _ = make(False)
    multi, dq = make(True)
    assert q(multi, "SELECT COUNT(*) FROM land_qsb_cell")[0][0] > q(single, "SELECT COUNT(*) FROM land_qsb_cell")[0][0]
    assert q(multi, "SELECT detail FROM land_parse_warning WHERE code = 'table_not_found'") == \
        [("C1.1b not in vintage stabull-2024-no4b",)]
    assert q(multi, "SELECT DISTINCT vintage FROM fact_payments") == [("stabull-2026-no2b",)]
    for t in ("fact_payments", "fact_fx", "fact_cpi", "an_core_total_annual"):
        # identical apart from the lineage id, which differs because the old file was landed first
        cols = ", ".join(r[1] for r in multi.execute(f"PRAGMA table_info({t})") if r[1] != "raw_file_id")
        sql = f"SELECT {cols} FROM {t} ORDER BY 1, 2"
        assert q(multi, sql) == q(single, sql), t
    assert dq["qsb_vintage_used"]["detail"] == \
        "QSB workbooks landed: 2; warehouse built from stabull-2026-no2b only"
    assert not [k for k, r in dq.items() if r["severity"] == "error" and r["status"] == "fail"]
