# Nigeria Payments & FX Warehouse

**Business question:** after adjusting for inflation and naira devaluation, how have Nigerian payment
volumes, values and channel mix (NIP, POS, mobile, web, ATM, cheque) really changed?

The project uses only public regulator publications, with no access requests and no Kaggle:

| Source | Publisher | What we use | Format |
|---|---|---|---|
| Quarterly Statistical Bulletin, Table A.9 | CBN | Monthly payment volume and value by channel, 2003 to Mar 2026 | Excel (one workbook per quarter) |
| Quarterly Statistical Bulletin, Table D.13 | CBN | Monthly ₦/US$ rates (I&E/NFEM from Apr 2017) | Excel |
| Quarterly Statistical Bulletin, Table C.1.1b | CBN (from NBS) | CPI, base 2024 = 100 | Excel |
| NFEM daily rates | CBN | Daily official rate, Dec 2024 onward | JSON API behind the rates page |
| e-Payment statistics page | CBN | Annual totals incl. USSD, RTGS, Direct Debit, 2018 to H1 2024 | HTML |
| CPI releases | NBS | Old base (Nov 2009 = 100) 1995 to 2024, new base (2024 = 100) 2023 onward | Excel, zip of Excel and PDF |

Source attribution: **Central Bank of Nigeria** and **National Bureau of Statistics**. Everything in this
repository's cleaned layers is derived from their publications and is not an official CBN or NBS series.

## Project status

| Step | Status |
|---|---|
| 1. Source audit | Done ([audit notes](docs/step1_source_audit.md)) |
| 2. Python ETL to raw landing tables | Done |
| 3. SQL warehouse (staging, cleaned, marts, DQ, reconciliation) | Approved ([design and results](docs/step3_warehouse.md)) |
| 4. SQL analysis (YoY, rolling, channel share, real and USD views) | Approved ([views, choices and results](docs/step4_analysis.md)) |
| 5. Python decomposition of nominal growth | Built; awaiting review ([method, choices and results](docs/step5_decomposition.md)) |
| 6. Findings, ERD, Power BI export | Not started |

## Running the ETL

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate    macOS/Linux: source .venv/bin/activate
pip install -e ".[dev]"
python -m ngpay all          # fetch, parse into landing, build the SQL warehouse, run DQ + reconciliation
python -m ngpay status       # what was landed, row counts, parser warnings
python -m ngpay analyze      # export the an_* analysis views to CSV and print the headline tables
python -m ngpay decompose    # split nominal growth into volume, inflation and FX effects (+ chart)
pytest                       # 67 tests against fixtures captured from the real files
```

The machine running `fetch` must be able to reach `www.cbn.gov.ng` and `microdata.nigerianstat.gov.ng`.
If it can't, save the files some other way and register them with
`python -m ngpay import-raw PATH --source cbn_qsb_tables --url <original URL> --vintage <refNo>`. The file
is copied byte for byte, with its origin recorded as `manual_import`.

## Step 2 design: raw and landing layers

```
fetch ──> data/raw/<source_id>/<fetch date>/<original file name>   (write-once, read-only, SHA-256)
            │
            └─> raw_file_manifest (url, sha256, size, HTTP headers, vintage, fetched_at)
parse ──> land_* tables in data/warehouse.db (SQLite), one row per published cell
            └─> etl_run, etl_step_log, land_parse_warning, plus a JSON-lines log in logs/
```

The choices, and why:

- **Raw files are never modified.** Bytes are written once, set read-only and hashed. A changed file from
  the publisher becomes a new file next to the old one, so earlier bulletin vintages survive. Before
  parsing, each file's hash is checked again.
- **Landing is long and verbatim.** Each published cell becomes a row that keeps the publisher's labels
  and cell text (`header_1_raw`, `value_raw`, ...), plus a parsed number. Each row also carries the Excel
  row and column and a `raw_file_id`, so any number in a later mart can be traced back to its source cell.
  Landing does no renaming, unit conversion, de-duplication or imputation. That work belongs to staging
  in Step 3, where it can be reviewed in SQL.
- **Tables are found by printed title, not sheet name.** Sheet names drift between vintages (`D13 ` has a
  trailing space). The parser finds "Table A.9: Selected Payments System Statistics" wherever it sits.
- **Problems are recorded, not fixed.** Duplicate NFEM days, `n. a.` markers, a stale workbook title and a
  missing year label in the NBS file each produce a row in `land_parse_warning`, and the data is kept as
  published.
- **Footnotes are data.** Table footnotes (for example "From 2020 data captured includes intra-bank
  transactions") land in `land_qsb_note`. They document the definition breaks the warehouse has to model.
- **SQLite for landing.** It is one portable file with no server to run, which keeps the portfolio easy
  to reproduce. The SQL in Steps 3 and 4 will stay ANSI-leaning so it ports to PostgreSQL.
- **PDFs are kept, not parsed.** Every series we need has an Excel, JSON or HTML original, which is more
  faithful than extracting tables from a PDF. The NBS PDFs (the rebasing note, and the monthly reports
  inside the zips) stay in the raw store as documentation.

### Landing tables

| Table | Grain | Source |
|---|---|---|
| `raw_file_manifest` | one landed file | all |
| `land_qsb_index` | one bulletin catalogue entry | CBN QSB API |
| `land_qsb_cell` | one cell of A.9, D.13 or C.1.1b, per vintage | CBN QSB workbooks |
| `land_qsb_note` | one footnote line | CBN QSB workbooks |
| `land_nfem_daily` | one record of the NFEM payload (duplicates kept, ranked) | CBN NFEM API |
| `land_epayment_annual` | one row of an annual e-payment table | CBN e-payment page |
| `land_epayment_note` | one note under a table | CBN e-payment page |
| `land_nbs_cpi_release` | one file in the NBS CPI catalogue | NBS NADA |
| `land_nbs_cpi_cell` | one cell of NBS CPI Table 1, per release | NBS CPI workbooks |
| `land_parse_warning` | one anomaly a parser saw and left alone | all |
| `etl_run`, `etl_step_log` | one run, one step | pipeline |

## Known definition breaks (from the audit)

1. From 2020, NIP transfers appear to be reported under Web (NIP is `n.a.` from May 2020 to Dec 2024).
   This is inferred from the numbers, not stated by CBN.
2. Intra-bank transactions are included from 2020 (CBN footnote).
3. A.9 "Mobile Pay" equals mobile money in 2019 and 2020, then mobile-app bank transfers from 2021.
4. NIP returns in Jan 2025 without Web dropping. It is undocumented whether the two now overlap.
5. NEFT has gaps, and ends in Jun 2025.
6. The FX window was renamed from I&E to NFEM in 2023, and the windows were unified in Jun 2023.
7. CPI was rebased to 2024 = 100 in Jan 2025 and recomputed in Jan 2026.
