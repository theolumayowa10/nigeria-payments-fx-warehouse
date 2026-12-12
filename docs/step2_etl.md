# Step 2: Python ETL, raw and landing layers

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

## Landing tables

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

