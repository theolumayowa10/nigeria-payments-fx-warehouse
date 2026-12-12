import os
import stat

from ngpay.landing import connect
from ngpay.pipeline import run_parse
from ngpay.raw_store import import_file, store_bytes

from .conftest import FIX


def test_write_once_and_dedup(tmp_path):
    con = connect(tmp_path / "l.db")
    a = store_bytes(con, tmp_path / "raw", source_id="s", source_url="u", filename="f.json", data=b"v1")
    b = store_bytes(con, tmp_path / "raw", source_id="s", source_url="u", filename="f.json", data=b"v1")
    c = store_bytes(con, tmp_path / "raw", source_id="s", source_url="u", filename="f.json", data=b"v2")
    assert a.is_new and not b.is_new and b.raw_file_id == a.raw_file_id
    assert c.is_new and c.path != a.path and a.path.read_bytes() == b"v1"  # old vintage untouched
    assert not os.stat(a.path).st_mode & stat.S_IWUSR  # read-only on disk


def test_end_to_end_parse(tmp_path, qsb_xlsx, nbs_dec24_xlsx, nbs_oct26_zip):
    con = connect(tmp_path / "landing.db")
    raw = tmp_path / "raw"
    for path, sid, vintage in [
        (FIX / "qsb_index.json", "cbn_qsb_index", None),
        (qsb_xlsx, "cbn_qsb_tables", "stabull-2026-no2b"),
        (FIX / "nfem_rates.json", "cbn_nfem_daily", None),
        (FIX / "epayment_stats.html", "cbn_epayment_page", None),
        (FIX / "nbs_cpi_related_materials.html", "nbs_cpi_catalog", None),
        (nbs_dec24_xlsx, "nbs_cpi_file", "December 2024 CPI Tables"),
        (nbs_oct26_zip, "nbs_cpi_file", "October 2026 CPI Report"),
    ]:
        import_file(con, raw, path=path, source_id=sid, source_url="test://fixture", vintage=vintage)
    run_parse(con, "test-run")
    n = lambda t: con.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
    assert n("land_qsb_cell") > 6000 and n("land_nfem_daily") == 509 and n("land_epayment_annual") > 60
    assert n("land_nbs_cpi_cell") > 1000 and n("land_qsb_index") == 103
    # idempotent: parsing again does not duplicate
    before = n("land_qsb_cell")
    run_parse(con, "test-run-2")
    assert n("land_qsb_cell") == before
    # lineage: every landed cell points at a manifest row with a hash
    orphan = con.execute("""SELECT COUNT(*) FROM land_qsb_cell c LEFT JOIN raw_file_manifest m
                            USING (raw_file_id) WHERE m.sha256 IS NULL""").fetchone()[0]
    assert orphan == 0


def test_refetched_snapshot_replaces_landed_rows(tmp_path):
    """The NBS catalogue page is dynamic, so every fetch stores a new raw file. Parsing again must
    replace the landed rows, not add a second copy (31 releases, not 62)."""
    from ngpay.landing import connect
    from ngpay.pipeline import run_parse
    from ngpay.raw_store import import_file
    from .conftest import FIX
    con = connect(tmp_path / "w.db")
    page = (FIX / "nbs_cpi_related_materials.html").read_bytes()
    snap2 = tmp_path / "snapshot2.html"
    snap2.write_bytes(page + b"\n<!-- rendered again: different bytes, same releases -->\n")
    import_file(con, tmp_path / "raw", path=FIX / "nbs_cpi_related_materials.html", source_id="nbs_cpi_catalog",
                source_url="test://fixture")
    run_parse(con, "r1", source_ids=["nbs_cpi_catalog"])
    once = con.execute("SELECT COUNT(*) FROM land_nbs_cpi_release").fetchone()[0]
    import_file(con, tmp_path / "raw", path=snap2, source_id="nbs_cpi_catalog", source_url="test://fixture")
    run_parse(con, "r2", source_ids=["nbs_cpi_catalog"])
    run_parse(con, "r3", source_ids=["nbs_cpi_catalog"])
    assert once > 0
    assert con.execute("SELECT COUNT(*) FROM land_nbs_cpi_release").fetchone()[0] == once
    assert con.execute("SELECT COUNT(DISTINCT raw_file_id) FROM land_nbs_cpi_release").fetchone()[0] == 1
    assert con.execute("SELECT COUNT(*) FROM raw_file_manifest WHERE source_id = 'nbs_cpi_catalog'").fetchone()[0] == 2
