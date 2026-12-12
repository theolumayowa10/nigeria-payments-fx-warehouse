"""End-to-end CLI check used by CI: land the fixture files through `import-raw`, parse, build the
warehouse on SQLite and on PostgreSQL, then require `compare-backends` to report every table and view
identical and the PostgreSQL Power BI export to run. Needs NGPAY_PG_DSN."""
import json
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tests.conftest import FIX, build_workbook  # noqa: E402


def ngpay(data, *args):
    cmd = [sys.executable, "-m", "ngpay", "--data-dir", str(data), "--log-dir", str(data / "logs"), *args]
    print("+", " ".join(cmd[1:]), flush=True)
    subprocess.run(cmd, check=True, cwd=ROOT)


def main():
    tmp = Path(tempfile.mkdtemp())
    q, n = json.loads((FIX / "qsb_cells.json").read_text()), json.loads((FIX / "nbs_cells.json").read_text())
    qsb = tmp / "Q2_2026_bulletin_Combine.xlsx"
    qsb.write_bytes(build_workbook({k: q[k] for k in ["Menu", "A9", "C1.1a", "C1.1b", "D13 "]}))
    dec = tmp / "CPI_Tables_Dec2024.xlsx"
    dec.write_bytes(build_workbook({"Table1": n["dec24_Table1"]}, date_col0=False))
    octz = tmp / "CPI_OCTOBER_2026.zip"
    with zipfile.ZipFile(octz, "w") as z:
        z.writestr("cpi_1New_October2026.xlsx", build_workbook({"Table1": n["oct26_Table1"]}, date_col0=False))
    data = tmp / "data"
    for path, src, vintage in [
        (FIX / "qsb_index.json", "cbn_qsb_index", None),
        (qsb, "cbn_qsb_tables", "stabull-2026-no2b"),
        (FIX / "nfem_rates.json", "cbn_nfem_daily", None),
        (FIX / "epayment_stats.html", "cbn_epayment_page", None),
        (dec, "nbs_cpi_file", "December 2024 CPI Tables"),
        (octz, "nbs_cpi_file", "October 2026 CPI Report"),
    ]:
        ngpay(data, "import-raw", str(path), "--source", src, "--url", "ci://fixture",
              *(["--vintage", vintage] if vintage else []))
    ngpay(data, "parse")
    ngpay(data, "build")
    ngpay(data, "--backend", "postgres", "build")
    ngpay(data, "compare-backends")
    ngpay(data, "--backend", "postgres", "export-powerbi", "--out", str(tmp / "powerbi_pg"))
    assert (tmp / "powerbi_pg" / "fact_payments.csv").stat().st_size > 0


if __name__ == "__main__":
    main()
