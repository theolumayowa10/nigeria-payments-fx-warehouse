# Nigeria Payments & FX Warehouse

[![CI](https://github.com/theolumayowa10/nigeria-payments-fx-warehouse/actions/workflows/ci.yml/badge.svg)](https://github.com/theolumayowa10/nigeria-payments-fx-warehouse/actions/workflows/ci.yml)

**Business question:** after adjusting for inflation and naira devaluation, how have Nigerian payment volumes,
values and channel mix (NIP, POS, mobile, web, ATM, cheque) really changed?

**Answer in one line:** from 2021 to 2025 the number of payments tripled and naira value rose 4.6x, but real value
only doubled (×1.92) and dollar value rose a quarter (×1.25). Payments got smaller and moved to POS and mobile, and
real value has been falling year on year since October 2025.
→ **[One-page findings](docs/findings.md)**

![Decomposition of nominal growth](docs/img/decomposition.png)

Built only from public regulator publications, with no access requests and no Kaggle. Every number in the marts traces
back to a cell in a hashed, untouched raw file.

## Dashboard

A two-page Power BI report built on the warehouse, with year, channel and month-range slicers and live hover
tooltips, in a green and a blue theme. [How it is built and how to open it](powerbi/README.md).

**Growth overview:** is the payments boom real, or is it inflation?

![Growth overview page](docs/img/dashboard/growth_green.png)

**Channel mix:** where Nigerians pay, and how much each payment is really worth.

![Channel mix page](docs/img/dashboard/channels_green.png)

<table><tr>
<td width="50%"><img src="docs/img/dashboard/growth_blue_hover.png" alt="Blue theme with hover tooltip"><br><sub>Blue theme, hovering a month on the value trend</sub></td>
<td width="50%"><img src="docs/img/dashboard/channels_green_slicers_2023.png" alt="Channel page filtered to 2023"><br><sub>Year slicer set to 2023: every tile and highlight follows</sub></td>
</tr></table>

## Architecture

```mermaid
flowchart LR
    subgraph Sources
        A[CBN QSB workbook<br/>A.9 payments, D.13 FX, C.1.1b CPI]
        B[CBN NFEM daily API]
        C[CBN e-payment page]
        D[NBS CPI releases]
    end
    subgraph ETL[Python ETL]
        R[(raw store<br/>write-once, SHA-256)]
        L[(land_* tables<br/>one row per published cell)]
    end
    subgraph WH[SQL warehouse: SQLite, or PostgreSQL]
        S[stg_* staging<br/>typed, latest vintage, de-duplicated]
        F[dim_* / fact_*<br/>channel regimes, CPI splice]
        M[mart_* and an_* views<br/>real, USD, YoY, rolling, share]
        Q[dq_result and recon_*<br/>17 checks + 5 reconciliations]
    end
    A & B & C & D --> R --> L --> S --> F --> M
    F --> Q
    M --> P[Python decomposition<br/>dc_* tables + chart]
    M & P --> X[Power BI CSV export]
```

## Entity relationship diagram (core star schema)

```mermaid
erDiagram
    dim_date ||--o{ fact_payments : date_key
    dim_channel ||--o{ fact_payments : channel_key
    dim_date ||--o{ fact_fx : date_key
    dim_date ||--o{ fact_fx_daily : date_key
    dim_date ||--o{ fact_cpi : date_key
    dim_date {
        int date_key PK "YYYYMM"
        text period_month
        int is_core_window "Jan 2021 to Mar 2026"
        text fx_regime "pre_unification | unified"
        text payments_scope_regime "intra-bank included from 2020"
    }
    dim_channel {
        int channel_key PK
        text channel_code
        text regime_code "one row per definition period"
        text valid_from
        text valid_to
        int in_core_total "like-for-like five channels"
        text evidence "cbn_footnote reconciled inferred unverified"
    }
    fact_payments {
        int date_key FK
        int channel_key FK
        real volume
        real value_ngn
        text source_cell "e.g. A9!F256"
    }
    fact_fx {
        int date_key FK
        text fx_window "IE_NFEM INTERBANK WDAS_RDAS"
        real usd_ngn_avg
        real usd_ngn_eop
        int is_primary
    }
    fact_fx_daily {
        text rate_date PK
        int date_key FK
        real usd_ngn_wavg
    }
    fact_cpi {
        int date_key FK
        text cpi_series "HEADLINE FOOD CORE"
        real cpi_index_2024
        text cpi_source "2024 base or rescaled 2009 base"
    }
```

`mart_payments_monthly` joins these into one row per channel-month with nominal, real (2024 naira) and USD values.
The `an_*` analysis views and `dc_*` decomposition tables sit on top. See [the warehouse design](docs/step3_warehouse.md).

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

[`.github/workflows/ci.yml`](.github/workflows/ci.yml) runs on every push and pull request:

- the test suite on Ubuntu with Python 3.10 and 3.13, and on Windows with Python 3.12;
- PostgreSQL 13 and 17 service containers: the parity tests, then the CLI end to end
  ([`ci/pg_cli_smoke.py`](ci/pg_cli_smoke.py): land the fixtures, parse, build on both engines, compare, export).

CI cannot reach the CBN or NBS sites either, so it never downloads anything. It tests against the committed
fixtures, which are byte-identical captures (JSON, HTML) or cell-by-cell dumps (Excel) of the real files.

`fetch` lands three QSB workbooks: the latest bulletin plus the Q4 2025 and Q4 2024 editions, kept for checking
revisions. So `land_qsb_cell` holds about 26,600 cells, and the Q4 2024 edition logs one `table_not_found` warning,
because it predates table C.1.1b (CPI 2024 = 100). The warehouse reads only the newest edition, and the build's
`qsb_vintage_used` row says which one.

The machine running `fetch` must reach `www.cbn.gov.ng` and `microdata.nigerianstat.gov.ng`. If it can't, download
the files in a browser and register them with
`python -m ngpay import-raw PATH --source cbn_qsb_tables --url <original URL> --vintage <refNo>`.

## Repository

| Path | What it is |
|---|---|
| `src/ngpay/` | ETL (fetch, raw store, parsers, landing), warehouse runner, PostgreSQL backend, analysis export, decomposition, Power BI export |
| `sql/00…60_*.sql` | reference mappings, staging, core, marts, data quality, reconciliation, analysis views |
| `tests/` | 74 pytest tests (4 need PostgreSQL); fixtures are byte-identical captures or cell dumps of the real files |
| `.github/workflows/`, `ci/` | CI: tests on every push, PostgreSQL parity and CLI end-to-end check |
| `exports/powerbi/` | [Power BI-ready star schema](exports/powerbi/README.md), DAX measures, data dictionary, manifest |
| `powerbi/` | [Power BI report](powerbi/README.md) as a PBIP project (TMDL model + PBIR pages), generated by `build_pbip.py` |
| `docs/` | one write-up per step, plus the [findings](docs/findings.md) |

## How it was built

| Step | Write-up |
|---|---|
| 1. Source audit: formats, date ranges, terms, definition breaks | [step1_source_audit.md](docs/step1_source_audit.md) |
| 2. Python ETL into raw landing tables | [step2_etl.md](docs/step2_etl.md) |
| 3. SQL warehouse: staging, core, marts, data quality, reconciliation | [step3_warehouse.md](docs/step3_warehouse.md) |
| 4. SQL analysis: YoY, rolling, channel share, real and USD views | [step4_analysis.md](docs/step4_analysis.md) |
| 5. Python decomposition into volume, inflation and FX effects | [step5_decomposition.md](docs/step5_decomposition.md) |
| 6. Findings, ERD, Power BI export | this README, [findings.md](docs/findings.md), [exports/powerbi](exports/powerbi/README.md) |
| 7. Power BI report | [powerbi/](powerbi/README.md): 2 Deneb pages (growth, channels) with year, channel and month slicers and hover tooltips, in green and blue themes |

Each write-up explains the choices made and why each beats the alternative.

## Sources and terms

| Source | Publisher | What is used | Format |
|---|---|---|---|
| Quarterly Statistical Bulletin, Table A.9 | CBN | Monthly payment volume and value by channel, 2003 to Mar 2026 | Excel |
| Quarterly Statistical Bulletin, Table D.13 | CBN | Monthly ₦/US$ rates (I&E/NFEM from Apr 2017) | Excel |
| Quarterly Statistical Bulletin, Table C.1.1b | CBN (from NBS) | CPI, 2024 = 100 (cross-check) | Excel |
| NFEM daily rates | CBN | Daily official rate, Dec 2024 onward (cross-check) | JSON API |
| e-Payment statistics page | CBN | Annual channel totals 2018 to H1 2024 (reconciliation) | HTML |
| CPI releases | NBS | Old base (Nov 2009 = 100) to 2024, new base (2024 = 100) from 2023 | Excel, zip |

CBN's website terms allow reproduction with CBN stated as the source and no amendment of the content. NBS files are
labelled "Public use"; no other terms were found. Attribution: **Central Bank of Nigeria** and **National Bureau of
Statistics**. The cleaned layers and exports are derived data, not an official CBN or NBS series. Raw files are not
committed; `fetch` downloads them and `exports/powerbi/manifest.json` records their SHA-256.

## Assumptions (all signed off during review)

1. **Like-for-like total** = Cheque, ATM, POS, Web (incl. NIP) and mobile-app transfers, Jan 2021 to Mar 2026. NEFT
   and NIP after its 2025 return are excluded, because their overlap with Web is unknown.
2. **Primary FX series** = I&E/NFEM monthly average from Apr 2017, interbank before. USD values are converted monthly.
3. **CPI splice:** before 2023, the NBS Nov 2009 = 100 index is divided by a constant 7.618, which is the observed
   old/new ratio in every one of the 24 overlap months (2023 to 2024; identical to 12 decimal places, which suggests NBS rescaled the old series rather than re-estimating it).
4. **Real values** are in average-2024 naira, deflated monthly by headline CPI.
5. Nothing is imputed. `n.a.` months are absent, not zero.

## Known definition breaks (from the audit)

1. From 2020, NIP transfers appear to be reported under Web (NIP is `n.a.` from May 2020 to Dec 2024).
   This is inferred from the numbers, not stated by CBN.
2. Intra-bank transactions are included from 2020 (CBN footnote).
3. A.9 "Mobile Pay" equals mobile money in 2019 and 2020, then mobile-app bank transfers from 2021.
4. NIP returns in Jan 2025 without Web dropping. It is undocumented whether the two now overlap.
5. NEFT has gaps, and ends in Jun 2025.
6. The FX window was renamed from I&E to NFEM in 2023, and the windows were unified in Jun 2023.
7. CPI was rebased to 2024 = 100 in Jan 2025 and recomputed in Jan 2026.
