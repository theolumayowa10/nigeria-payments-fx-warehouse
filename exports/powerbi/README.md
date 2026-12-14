# Power BI-ready export

**Ready-made report:** open [`../../powerbi/NigeriaPaymentsDashboardBlue.pbip`](../../powerbi/NigeriaPaymentsDashboardBlue.pbip), which loads these CSVs with the
relationships, measures and two report pages already built. The manual steps further down are only needed to rebuild it by hand.

Plain CSV star schema, regenerated with `python -m ngpay export-powerbi` after `python -m ngpay all`.
UTF-8, ISO dates, `.` as decimal separator, no thousands separators, no scientific notation.
`manifest.json` records row counts, the data quality status and the SHA-256 of every raw file used.
`data_dictionary.csv` describes every column.

## Load (about 10 minutes)

1. Power BI Desktop > File > Options > Current file > Data load: turn **off** Auto date/time.
2. Get Data > Text/CSV, load every CSV in this folder. Check that `month_start`, `month_end` and `rate_date` are typed
   as Date, and `*_key` as Whole number.
3. Model view: create these relationships (one to many, single direction, from the dimension):

| From (one) | To (many) |
|---|---|
| `dim_date[date_key]` | `fact_payments[date_key]` |
| `dim_date[date_key]` | `fact_fx_monthly[date_key]` |
| `dim_date[date_key]` | `fact_fx_daily[date_key]` |
| `dim_date[date_key]` | `fact_cpi[date_key]` |
| `dim_channel[channel_key]` | `fact_payments[channel_key]` |

   `value_basis`, `decomposition_*` and `data_quality` stay **disconnected** on purpose.
4. Sort `dim_channel[channel_code]` by `sort_order`, and `dim_date[period_month]` by `date_key`.
5. Paste the measures from [`measures.dax`](measures.dax).
6. Hide the key columns and the `cpi_index_2024` / `usd_ngn_avg` columns on `fact_payments`
   (they are rates, so summing them is meaningless; use the context measures).

```mermaid
erDiagram
    dim_date ||--o{ fact_payments : date_key
    dim_channel ||--o{ fact_payments : channel_key
    dim_date ||--o{ fact_fx_monthly : date_key
    dim_date ||--o{ fact_fx_daily : date_key
    dim_date ||--o{ fact_cpi : date_key
```

## Why it is shaped this way

- **Star schema, not one flat table.** Slicers on date and channel filter every fact consistently, and the CPI and FX
  facts sit beside payments instead of being repeated on every payment row.
- **Real and USD values are precomputed columns.** Each month is converted with its own CPI and rate in the
  warehouse, so the columns are additive and a plain SUM in Power BI is correct. Converting in DAX from summed
  nominal values would apply one average rate to a whole year, which is wrong when values quadruple in the window.
- **A disconnected `value_basis` slicer** switches every visual between nominal naira, real naira and USD through one
  `[Value]` measure, instead of three copies of every chart.
- **`dim_channel` has one row per definition period.** Slice by `regime_code` to see breaks; the `Core` measures
  only ever add like-for-like rows.
- **YoY uses `month_index` arithmetic, not time intelligence.** The calendar is monthly; DAX time intelligence
  expects a contiguous daily date table. The measures also blank YoY when the two sides have different month counts,
  so Jan to Mar 2026 is compared with Jan to Mar 2025, never with all of 2025.

## Suggested pages

1. **Overview:** cards for Core Value on each basis (2021 vs 2025); line of Core Value by `month_start` with the
   basis slicer.
2. **Channel mix:** 100% stacked area of `[Value Share]` and `[Volume Share]` by month and `channel_code`.
3. **Decomposition:** stacked bar of `volume_log`, `real_ticket_log`, `inflation_log` by `period` from
   `decomposition_total`, with `nominal_log` as a marker; table of the multipliers.
4. **Context:** `[CPI Headline (2024=100)]` and `[NGN per USD (avg)]` as two separate line charts (never one chart
   with two axes).
5. **Data quality:** the `data_quality` table, filtered to `status = fail`.

Source attribution required on every page: *Central Bank of Nigeria; National Bureau of Statistics. Derived data,
not an official series.*
