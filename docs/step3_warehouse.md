# Step 3: SQL warehouse

The warehouse is one SQLite file, `data/warehouse.db`. It is built by `python -m ngpay build`, which runs
`sql/00` to `sql/50` in order. Every build drops and recreates the downstream layers, so it is
idempotent. The landing tables from Step 2 are never modified.

```
land_*  (Step 2, verbatim)
  └─ 10 staging   stg_*        typed, trimmed, one row per natural key, latest vintage, NFEM duplicates dropped
       └─ 20 core  dim_date, dim_channel, fact_payments, fact_fx, fact_fx_daily, fact_cpi (+ core_cpi_splice)
            └─ 30 marts  mart_payments_monthly, mart_payments_core_total
40 data quality -> dq_result      50 reconciliation -> recon_* (+ rows in dq_result)
00 reference    -> ref_channel, ref_channel_regime, ref_epayment_channel_map, ref_settings
```

## Model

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
        text channel_group "Cheque ATM POS Web Mobile NIP Other"
        text regime_code "one row per definition regime"
        text valid_from
        text valid_to
        int in_core_total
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
        real usd_ngn_close
    }
    fact_cpi {
        int date_key FK
        text cpi_series "HEADLINE FOOD CORE"
        real cpi_index_2024
        text cpi_source "2024 base or rescaled 2009 base"
    }
```

## Key design choices

- **The channel dimension is keyed on definition, not on load time.** `dim_channel` has one row per
  channel *regime*. For example, Mobile is `MOBILE_MONEY` in 2019–2020 and `MOBILE_APP_BANK` from 2021.
  Each fact row joins to the regime valid in its month. A query that groups by `regime_code` cannot
  silently compare unlike series. The `evidence` column says how we know about each break: a CBN
  footnote, a reconciliation to the e-payment page, inference from the numbers, or unverified.
- **The like-for-like total is explicit.** `in_core_total = 1` marks Cheque, ATM, POS, Web (incl. NIP)
  and Mobile app from Jan 2021 onward. NIP after its 2025 return is excluded, because its overlap with Web
  is undocumented. NEFT is also excluded: it isn't one of the six channels and it ends in Jun 2025.
  `mart_payments_core_total` sums only those five channels, within Jan 2021 to Mar 2026.
- **Missing stays missing.** The 1,799 published `n. a.` channel-months are left out of
  `fact_payments`, not loaded as zero. Nothing is imputed.
- **The CPI splice is derived, not hard-coded.** `core_cpi_splice` computes old ÷ new over the overlap
  months. A blocking check fails the build if that ratio is not constant. Headline is 7.618304, food
  9.586202 and core 5.853642, each constant to about 1e-15 over 24 months. From Jan 2023 we use the NBS
  2024 base directly. Before that, the old base is divided by the factor.
- **One primary FX rate per month.** I&E/NFEM is used from Apr 2017, Inter-Bank before that, and
  WDAS/RDAS as a last resort. `dim_date.fx_regime` flags months before Jun 2023. In those months the
  I&E rate was not the only official rate, so USD values then are at the investors' window rate.
- **Real values are in average-2024 naira:** `value_ngn × 100 / cpi_index_2024`. **USD values** use the
  month's average primary rate.

## Data quality results (real data, 12 Dec 2026)

0 blocking failures. Warnings, all kept as published and listed for review:

| Check | Result | Reading |
|---|---|---|
| `fx_daily_wavg_within_high_low` | 1 day | 2026-03-06: CBN's weighted average (1393.26) is below its own published low (1398.00). This is a publisher inconsistency. |
| `fx_monthly_jump_over_20pct` | 5 months | 2016-07 (+27%), 2017-04 (+23%, switch to I&E), 2023-06 (+32%) and 2023-07 (+26%) (unification), 2024-02 (+59%). These are real devaluation events, not errors. |
| `recon_R1` | 3 of 50 mismatch | All three are in 2018: NIP volume (+10.0%), Mobile (+8.7%) and Web value (+67%). They fall before the core window and the reason is undocumented. Every channel-year from 2019 to H1 2024 matches. |
| `recon_R3_end_period` | 1 month | Aug 2025: D.13 end-period is 1530.5703, but the last daily rate is 1531.5703. The difference is exactly ₦1.00, which looks like a typo in the bulletin. |

## Reconciliation (my totals vs published totals)

| | What is compared | Result |
|---|---|---|
| R1 | A.9 monthly sums vs the e-payment page annual totals, by channel, 2018 to H1 2024 | 47 match (max diff 0.2%, H1 2024 cheque value revision), 3 mismatch (2018) |
| R2 | E-payment page TOTAL vs the sum of its rows excluding Cheques and MMOs | 5 of 5 years match |
| R3 | D.13 monthly NFEM average vs the mean of the daily API rates | 18 of 18 months within ₦0.07 |
| R4 | D.13 published annual averages vs the mean of their 12 months | 43 match (max diff ₦0.008), 3 partial years |
| R5 | NBS headline CPI vs CBN's republication (QSB C.1.1b) | 30 of 30 months identical |

R1 also proves the channel regimes. A.9 "Mobile Pay" equals the page's mobile money row in 2019–2020
and its mobile-app row from 2021.

## Assumptions to sign off

1. Web from 2020 includes NIP transfers. This is inferred from the numbers; CBN does not state it.
2. NIP from 2025 is kept out of all totals until its overlap with Web is documented.
3. USD conversion before Jun 2023 uses the I&E/NFEM rate.
4. CPI before 2023 is the old base rescaled at a constant factor. This reproduces NBS's own 2023–24 back-series exactly.
5. Real values use headline CPI. Food and core are in `fact_cpi` for sensitivity checks in Step 5.
