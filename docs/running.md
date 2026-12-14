# Running the project

## Run it

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate    macOS/Linux: source .venv/bin/activate
pip install -e ".[dev]"
python -m ngpay all             # fetch, parse, build warehouse, DQ, reconciliation, decomposition
python -m ngpay analyze         # export the an_* views to CSV and print the headline tables
python -m ngpay decompose       # print the decomposition and draw the chart
python -m ngpay export-powerbi  # refresh exports/powerbi/
python -m ngpay status          # what was landed, row counts, parser warnings
pytest                          # 70 tests on fixtures captured from the real files (+4 PostgreSQL tests)
```

### Optional: PostgreSQL warehouse

SQLite is the default because it needs no server. To build the same warehouse in PostgreSQL (13 or later):

```bash
pip install -e ".[postgres]"
export NGPAY_PG_DSN="postgresql://user:password@localhost:5432/ngpay"   # Windows: set NGPAY_PG_DSN=...
python -m ngpay --backend postgres build            # copies landing into schema "ngpay", runs sql/00..60
python -m ngpay --backend postgres analyze          # analyze / decompose / export-powerbi read from PostgreSQL
python -m ngpay compare-backends                    # every table and view must match the SQLite build
```

How it works, and why:

- **One set of SQL files for both engines.** The SQL avoids engine-specific functions (for example, `dim_date` is
  generated from an integer month counter instead of SQLite's `strftime` or PostgreSQL's `generate_series`). The two
  functions PostgreSQL lacks, `round(double, int)` and `group_concat`, are added as small functions in the schema.
  Maintaining two copies of 900 lines of SQL would let them drift apart.
- **Landing stays in SQLite; the warehouse is rebuilt in PostgreSQL** by copying the landing tables, then running
  the layers in one transaction inside a freshly recreated schema. A failed build leaves the previous one intact.
- **Proved, not assumed.** `compare-backends` (and the CI job) compares all 42 warehouse tables and views row by
  row, to a relative tolerance of 1e-9, plus the Power BI export. On the real data all 42 are identical. The only
  difference is the wording of data quality messages, which embed formatted numbers (`1398.0` vs `1398`).
- Every denominator is wrapped in `NULLIF(…, 0)`: SQLite quietly returns NULL on division by zero, PostgreSQL stops
  with an error, and this keeps both returning NULL.

### Continuous integration

[`.github/workflows/ci.yml`](../.github/workflows/ci.yml) runs on every push and pull request:

- the test suite on Ubuntu with Python 3.10 and 3.13, and on Windows with Python 3.12;
- PostgreSQL 13 and 17 service containers: the parity tests, then the CLI end to end
  ([`ci/pg_cli_smoke.py`](../ci/pg_cli_smoke.py): land the fixtures, parse, build on both engines, compare, export).

CI cannot reach the CBN or NBS sites either, so it never downloads anything. It tests against the committed
fixtures, which are byte-identical captures (JSON, HTML) or cell-by-cell dumps (Excel) of the real files.

`fetch` lands three QSB workbooks: the latest bulletin plus the Q4 2025 and Q4 2024 editions, kept for checking
revisions. So `land_qsb_cell` holds about 26,600 cells, and the Q4 2024 edition logs one `table_not_found` warning,
because it predates table C.1.1b (CPI 2024 = 100). The warehouse reads only the newest edition, and the build's
`qsb_vintage_used` row says which one.

The machine running `fetch` must reach `www.cbn.gov.ng` and `microdata.nigerianstat.gov.ng`. If it can't, download
the files in a browser and register them with
`python -m ngpay import-raw PATH --source cbn_qsb_tables --url <original URL> --vintage <refNo>`.

