# Data model, sources and assumptions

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
The `an_*` analysis views and `dc_*` decomposition tables sit on top. See [the warehouse design](step3_warehouse.md).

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

## How it was built

| Step | Write-up |
|---|---|
| 1. Source audit: formats, date ranges, terms, definition breaks | [step1_source_audit.md](step1_source_audit.md) |
| 2. Python ETL into raw landing tables | [step2_etl.md](step2_etl.md) |
| 3. SQL warehouse: staging, core, marts, data quality, reconciliation | [step3_warehouse.md](step3_warehouse.md) |
| 4. SQL analysis: YoY, rolling, channel share, real and USD views | [step4_analysis.md](step4_analysis.md) |
| 5. Python decomposition into volume, inflation and FX effects | [step5_decomposition.md](step5_decomposition.md) |
| 6. Findings, ERD, Power BI export | [data_model.md](data_model.md), [findings.md](findings.md), [exports/powerbi](../exports/powerbi/README.md) |
| 7. Power BI report | [powerbi/](../powerbi/README.md): 2 Deneb pages (Payments growth vs inflation, Where Nigerians pay) with year, channel and month slicers and hover tooltips |

Each write-up explains the choices made and why each beats the alternative.

