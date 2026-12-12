# Step 4: SQL analysis

Everything in this step is SQL in [`sql/60_analysis.sql`](../sql/60_analysis.sql): nine read-only `an_*` views over the
marts, which are rebuilt with every `python -m ngpay build`. `python -m ngpay analyze` exports them to CSV
(`data/analysis/`) and prints the headline tables below. All figures here come from the real-data run of 12 Dec 2026
(QSB 2026 Q2 vintage, NFEM to Dec 2026, NBS CPI to Oct 2026). Nothing is estimated or imputed in this step.

## The views

| View | Grain | What it answers | SQL techniques |
|---|---|---|---|
| `an_channel_monthly` | channel x month | share of the like-for-like total, YoY (volume, nominal, real, USD), 3-month average, 12-month rolling sums | CTEs, `SUM() FILTER … OVER (PARTITION BY month)`, `LAG(…,12)` with gap guard, `RANGE` frames |
| `an_core_total_monthly` | month | the five-channel total: YoY on all bases, CPI and FX YoY alongside, index Jan 2021 = 100 | `LAG`, `FIRST_VALUE`, `RANGE` frame |
| `an_channel_annual` | channel x year | annual totals, shares, rank, YoY between full years, share change in percentage points | `RANK()`, `LAG` with full-year guard |
| `an_core_total_annual` | year | nominal vs real vs USD growth with CPI and FX change over the same months (Step 5 input) | aggregation + `LAG` |
| `an_channel_mix_shift` | channel | first full year (2021) vs last full year (2025): share change and CAGR on each basis | CTE self-join, `POWER` |
| `an_value_by_basis` | channel x month x basis | one long table with `value_basis` = nominal_ngn, real_ngn_2024, usd | `UNION ALL` unpivot |
| `an_payments_real_2024`, `an_payments_usd` | channel x month | the real-value and USD-value views, as filters of the long table | view on view |
| `an_fx_monthly` | month | naira per USD: MoM and YoY depreciation, 3-month average | `LAG`, `RANGE` frame |

## Choices, and why each beats the alternative

These are the lines to use when defending the design.

1. **YoY with `LAG(…,12)` plus a guard (`lagged date_key = date_key - 100`), partitioned by channel *and* definition.**
   A bare `LAG(12)` counts rows, not months, so one missing month silently compares March with February of last year.
   Partitioning by definition means a series never gets a YoY across a definition break (for example Mobile, which
   changes from mobile money to bank-app transfers in Jan 2021, gets its first YoY in Jan 2022).
2. **Rolling windows use `RANGE` over a month index, and are NULL unless the window is complete.**
   `ROWS BETWEEN 11 PRECEDING` would happily average fewer months at the start of a series or across a gap and still
   label it "12-month". A partial window shown as NULL is honest; a partial window shown as a number is wrong.
3. **Shares are of the like-for-like five-channel total (Cheque, ATM, POS, Web incl. NIP, Mobile app).**
   Shares of "everything A9 publishes" would double count, because NIP is already inside Web and returned NIP since
   2025 overlaps it by an unknown amount. Using the agreed core set, shares add to exactly 100% every month (tested).
4. **Annual real and USD values are sums of monthly converted values.**
   Dividing the annual nominal total by the annual average CPI or exchange rate weights every month equally, even
   though payment values more than quadrupled within the window. Converting month by month uses the price level and
   rate that actually applied to each month's flows. The view also shows the implied value-weighted deflator and
   exchange rate so the difference is visible.
5. **Annual YoY only between two full calendar years; 2026 (three months) is shown but never compared.**
   Comparing Q1 2026 with full-year 2025 would look like a 75% collapse. Monthly YoY covers the latest months properly.
6. **Analysis as views, not tables.** A view can never go stale against the facts it reads, costs nothing at this
   data size (about 1,500 channel-months), and the test suite checks it on every build. If this moved to PostgreSQL
   with much more data, the heavy ones would become materialised views.
7. **One long `an_value_by_basis` table instead of three wide copies of every measure.** In Power BI a single
   "basis" slicer then switches every visual between nominal naira, real naira and USD, with one set of measures.
8. **CAGR uses `POWER()`, with a Python fallback registered for SQLite builds that lack math functions**, so the
   project runs on a stock Anaconda install without changes.

## Headline results (like-for-like core total, real = average-2024 naira)

| Year | Months | Transactions | Nominal | Real (2024 ₦) | USD | Volume YoY | Nominal YoY | Real YoY | USD YoY | CPI YoY | ₦ per $ YoY |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 2021 | 12 | 15.51 bn | ₦659.5 tn | ₦1,297.5 tn | $1,610.9 bn | | | | | | |
| 2022 | 12 | 21.33 bn | ₦983.7 tn | ₦1,629.4 tn | $2,304.7 bn | +37.5% | +49.2% | +25.6% | +43.1% | +18.8% | +4.2% |
| 2023 | 12 | 37.89 bn | ₦1,471.0 tn | ₦1,945.7 tn | $2,349.6 bn | +77.6% | +49.5% | +19.4% | +1.9% | +24.7% | +51.5% |
| 2024 | 12 | 45.87 bn | ₦2,544.8 tn | ₦2,527.7 tn | $1,728.8 bn | +21.1% | +73.0% | +29.9% | -26.4% | +33.2% | +129.2% |
| 2025 | 12 | 47.08 bn | ₦3,062.0 tn | ₦2,492.9 tn | $2,019.7 bn | +2.6% | +20.3% | -1.4% | +16.8% | +23.0% | +2.7% |
| 2026 | 3 | 10.75 bn | ₦732.6 tn | ₦559.5 tn | $529.4 bn | partial | | | | | |

CPI YoY and ₦/$ YoY are changes in the simple annual averages of the monthly index and rate.

### Channel mix, 2021 vs 2025

| Channel | Volume share | Change | Value share | Change | Real CAGR | USD CAGR |
|---|---|---|---|---|---|---|
| Web (incl. NIP) | 66.5% → 44.8% | -21.7 pp | 82.6% → 72.3% | -10.4 pp | +13.9% | +2.3% |
| Mobile app | 5.4% → 18.3% | +13.0 pp | 8.1% → 14.2% | +6.1 pp | +35.5% | +21.9% |
| POS | 17.7% → 33.3% | +15.6 pp | 3.7% → 9.9% | +6.2 pp | +50.7% | +35.4% |
| ATM | 10.3% → 3.5% | -6.8 pp | 3.2% → 2.9% | -0.3 pp | +14.8% | +3.6% |
| Cheque | 0.1% → 0.0% | -0.1 pp | 2.4% → 0.7% | -1.7 pp | -14.0% | -22.6% |

### What the numbers say (descriptive only; the formal split is Step 5)

- **Nominal growth overstates real growth heavily.** From 2021 to 2025 nominal value rose 4.6x, real value 1.9x and
  USD value 1.25x. Most of the nominal story is price level and devaluation.
- **Real value stopped growing in 2025** (-1.4%), and monthly YoY has been negative in real terms every month from
  Oct 2025 to Mar 2026 (between -7% and -22%), while volume YoY is also negative in five of those six months.
  USD value rose in the same months because the naira strengthened.
- **2024 is the clearest case of measures disagreeing:** +73% nominal, +30% real, -26% in USD after the naira lost
  more than half its value.
- **2023 volume jumped 78%**, with March 2023 volume up 159% YoY. This lines up in time with the early-2023 naira
  redesign and cash shortage; that is context I am adding, not something this data proves.
- **Mix:** POS and mobile app took 29 points of volume share and 12 points of value share from Web and ATM. Web still
  carries 72% of value. Cheques are near zero by volume but still 0.7% of value.

## Things I noticed that need a flag, not a fix

1. **ATM average ticket nearly tripled within 2025:** ₦28,909 in Dec 2024, ₦44,764 in Jun 2025, ₦78,116 in Oct 2025,
   then ₦54,064 in Mar 2026. ATM value YoY in 2025 is +151% real. This could be a real change in withdrawal behaviour
   or limits, or a reporting change in A9. I have not found a CBN note that explains it, so the numbers stay as
   published and this is flagged.
2. **POS volume fell from 1.20 bn (Jan 2026) to 0.80 bn (Feb 2026) while mobile rose from 0.63 bn to 0.95 bn.**
   One month of data cannot show whether this is behaviour or reclassification. It drives the 2026 mix change, so the
   2026 shares should be read with care.
3. **2021 YoY is missing by design** for the core total and for Mobile, because 2020 is a different definition.

## Tests added (66 pass in total)

- Shares add to 100% every month, and non-core rows carry no share.
- Every YoY equals a hand-written self-join 12 months back on the same definition, and every month that has such a
  predecessor gets a YoY. Mobile has no YoY until Jan 2022.
- Rolling windows are NULL until complete, and the 12-month sum equals a direct `SUM` over the same months.
- Annual real value equals the sum of monthly real values; 2026 is flagged partial and never compared.
- The mix-shift view covers 2021 to 2025 for all five channels and shares add to 100%.
