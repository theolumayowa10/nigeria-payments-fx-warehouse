"""Runs the real fetch code against a fake HTTP layer serving the captured fixtures,
so URL discovery, vintage selection and raw landing are tested without network."""
from ngpay.config import Settings
from ngpay.fetch import Response, run_fetch
from ngpay.landing import connect

from .conftest import FIX


class FakeHttp:
    def __init__(self, files):
        self.files, self.calls = files, []

    def get(self, url):
        self.calls.append(url)
        for key, data in self.files.items():
            if url.endswith(key):
                return Response(url, 200, data, {"Content-Type": "application/octet-stream"})
        raise AssertionError(f"unexpected URL {url}")


def test_fetch_discovers_and_lands_everything(tmp_path, monkeypatch, qsb_xlsx, nbs_dec24_xlsx, nbs_oct26_zip):
    files = {
        "/api/GetAllNFEM_Rates": (FIX / "nfem_rates.json").read_bytes(),
        "/PaymentsSystem/ePaymentStatistics.html": (FIX / "epayment_stats.html").read_bytes(),
        "/api/GetQtrlyStatBulletin": (FIX / "qsb_index.json").read_bytes(),
        "Q2%202026%20bulletin_Combine.xlsx": qsb_xlsx.read_bytes(),
        "Q4%202025%20bulletin_Combined.xlsx": b"older vintage bytes",
        "catalog/154/related-materials": (FIX / "nbs_cpi_related_materials.html").read_bytes(),
        "/download/1127": nbs_dec24_xlsx.read_bytes(),
        "/download/1156": b"%PDF-1.4 rebasing note",
        "/download/1441": nbs_oct26_zip.read_bytes(),
    }
    # the Q4 2024 vintage link is whatever the catalogue says; serve it generically
    import json
    idx = json.loads(files["/api/GetQtrlyStatBulletin"])
    q4_24 = next(i for i in idx if i["refNo"].strip() == "stabull-2024-no4b")["link"]
    from ngpay.fetch import encode_url
    files[encode_url("https://x" + q4_24).split("https://x", 1)[1]] = b"2024 vintage bytes"
    fake = FakeHttp(files)
    monkeypatch.setattr("ngpay.fetch.Http", lambda settings: fake)
    settings = Settings(data_dir=tmp_path, log_dir=tmp_path / "logs")
    con = connect(settings.db_path)
    stored = run_fetch(con, settings)
    by_source = {}
    for s in stored:
        by_source.setdefault(s.source_id, []).append(s)
    assert len(by_source["cbn_qsb_tables"]) == 3
    assert {s.vintage for s in by_source["cbn_qsb_tables"]} == {"stabull-2026-no2b", "stabull-2025-no4b",
                                                                 "stabull-2024-no4b"}
    assert len(by_source["nbs_cpi_file"]) == 3
    for s in stored:  # landed bytes are exactly what the server sent for that URL
        url = con.execute("SELECT source_url FROM raw_file_manifest WHERE raw_file_id=?", (s.raw_file_id,)).fetchone()[0]
        served = next(v for k, v in fake.files.items() if url.endswith(k))
        assert s.path.read_bytes() == served
    rows = con.execute("SELECT COUNT(*) FROM raw_file_manifest").fetchone()[0]
    assert rows == len(stored) == 10
    # second fetch with identical bytes lands nothing new
    stored2 = run_fetch(con, settings)
    assert not any(s.is_new for s in stored2)
