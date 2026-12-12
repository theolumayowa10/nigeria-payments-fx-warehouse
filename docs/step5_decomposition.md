# Step 5: Decomposing nominal growth into volume, inflation and FX effects

Code: [`src/ngpay/decompose.py`](../src/ngpay/decompose.py). Run `python -m ngpay decompose` (it also runs automatically
at the end of every clean `build`). Results go to warehouse tables `dc_*` and CSVs in `data/analysis/`. All inputs are
the Step 4 views. Nothing is estimated, smoothed or imputed. Figures below are from the real-data run of 12 Dec 2026.

![Decomposition chart](img/decomposition.png)

## Method in one paragraph

Nominal value is an identity: **value = transactions × real average ticket × price level**, where the real average
ticket is in 2024 naira and the price level is the CPI that was actually applied (value-weighted, 2024 = 100). Taking
logs turns the product into a sum, so between two periods **nominal growth = volume effect + real-ticket effect +
inflation effect**, exactly, with no residual. The dollar lens uses the same identity with a USD ticket and the
naira-per-dollar rate: **nominal growth = volume + USD ticket + FX effect**. Every effect is reported as log points,
a multiplier (the multipliers multiply to the nominal multiplier) and a share of nominal growth.

Two follow-ups use the same data:
- **Ticket mix split.** The real average ticket is a volume-weighted mix of channel tickets. A midpoint shift-share
  splits its change into *within* (tickets changing inside channels) and *mix* (transactions moving between channels
  with different ticket sizes). The split is exact.
- **Channel contributions.** Each channel's change in real value over the base-period total. They add up to total real
  growth.

## Choices, and why each beats the alternative

1. **Log (multiplicative) decomposition instead of an additive "volume × old price" split.** The additive versions
   (Laspeyres or Paasche) leave an interaction residual that is large when prices and volumes both move a lot, which is
   exactly Nigeria's case, and the answer depends on which factor you hold fixed first. Logs add up exactly, are
   symmetric, and the multipliers are easy to say out loud ("volume tripled, prices rose 2.4x").
2. **Inflation and FX are two lenses, not two effects added together.** Domestic inflation and naira depreciation are
   both "price" movements, and they overlap. Adding both to volume would count the same price rise twice. So the
   domestic lens answers "how much was real growth?" and the dollar lens answers "how much was it worth to a dollar
   investor?". The gap between them is reported separately as **FX beyond inflation**.
3. **The price level and exchange rate used are the value-weighted ones implied by the monthly conversions**, so the
   decomposition reconciles exactly to the Step 4 real and USD totals. Using simple annual averages would not.
4. **Shares of nominal growth are left blank when nominal growth is under 5 log points.** In Jan to Mar 2026 nominal
   growth was -1%, and a share of that gives silly numbers like +808%. The multipliers are still shown.
5. **Midpoint weights for the mix split.** Using base-year or end-year weights leaves a residual and changes the answer
   with the choice of year. Midpoint weights are exact and order-free.
6. **Simple identities instead of a regression or index-number package.** Every number can be checked with a
   calculator from the CSVs, which matters more here than sophistication.

## Results: like-for-like core total (Cheque, ATM, POS, Web incl. NIP, Mobile app)

Domestic lens: nominal = volume × real ticket × prices. Dollar lens: nominal = volume × USD ticket × FX
(naira per dollar). Shares are of nominal log growth.

| Period | Nominal | Volume | Real ticket | Prices | USD ticket | FX | Real value | USD value | Volume share | Ticket share | Inflation share | FX beyond inflation |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 2022 vs 2021 | ×1.49 | ×1.38 | ×0.91 | ×1.19 | ×1.04 | ×1.04 | ×1.26 | ×1.43 | +80% | -23% | +43% | ×0.88 |
| 2023 vs 2022 | ×1.50 | ×1.78 | ×0.67 | ×1.25 | ×0.57 | ×1.47 | ×1.19 | ×1.02 | +143% | -99% | +56% | ×1.17 |
| 2024 vs 2023 | ×1.73 | ×1.21 | ×1.07 | ×1.33 | ×0.61 | ×2.35 | ×1.30 | ×0.74 | +35% | +13% | +52% | ×1.77 |
| 2025 vs 2024 | ×1.20 | ×1.03 | ×0.96 | ×1.22 | ×1.14 | ×1.03 | ×0.99 | ×1.17 | +14% | -22% | +108% | ×0.84 |
| **2025 vs 2021** | **×4.64** | **×3.03** | **×0.63** | **×2.42** | ×0.41 | ×3.70 | **×1.92** | **×1.25** | +72% | -30% | +57% | ×1.53 |
| Jan-Mar 2026 vs Jan-Mar 2025 | ×0.99 | ×0.92 | ×0.93 | ×1.15 | ×1.18 | ×0.91 | ×0.86 | ×1.09 | | | | ×0.79 |

### What it says

- **2021 to 2025:** nominal value rose 4.6x. Volume did most of the work (3.0x) and prices added 2.4x. The real
  average ticket fell by more than a third (₦83,630 to ₦52,954 in 2024 naira), which took back part of the volume
  gain. So real value rose 1.9x. In dollars it rose only 1.25x, because the naira-per-dollar rate rose 3.7x, which is
  1.5x more than domestic prices rose.
- **2023 was a volume year:** transactions rose 1.78x while the real ticket fell to 0.67x. That is many more,
  smaller payments.
- **2024 was an FX year:** the naira-per-dollar rate rose 2.35x, so dollar value fell 26% even though real value
  rose 30%.
- **2025 was an inflation year:** prices explain all of nominal growth (+108% of it). Volume was nearly flat (×1.03)
  and real value slipped 1%.
- **Latest three months:** Jan to Mar 2026 vs a year earlier, volume fell 8%, the real ticket fell 7% and real value
  fell 14%. Dollar value still rose 9%, because the naira strengthened about 9% against the dollar.

### Why the average ticket fell (2021 to 2025)

| | ₦ (2024 prices) | Share of the change |
|---|---|---|
| Real average ticket 2021 | 83,630 | |
| Real average ticket 2025 | 52,954 | |
| Change | -30,677 | 100% |
| Within channels (tickets shrank inside each channel) | -19,932 | 65% |
| Mix (shift toward low-ticket POS and mobile) | -10,745 | 35% |

In 2025 alone the mix effect (-₦4,073) outweighed a small rise within channels (+₦1,923), so the whole 2025 fall in
the average ticket came from the shift toward smaller-ticket channels.

### Which channels drove real growth (2021 to 2025, total real growth +92%)

| Channel | Contribution to real growth | Volume | Real ticket | Real value |
|---|---|---|---|---|
| Web (incl. NIP) | +56.3 pts | ×2.04 | ×0.82 | ×1.68 |
| Mobile app | +19.2 pts | ×10.39 | ×0.32 | ×3.38 |
| POS | +15.4 pts | ×5.71 | ×0.90 | ×5.16 |
| ATM | +2.4 pts | ×1.04 | ×1.68 | ×1.74 |
| Cheque | -1.1 pts | ×0.77 | ×0.71 | ×0.55 |

Web is the biggest contributor because it is so large, even though POS and mobile grew much faster.

## Assumptions and limits to flag

1. **FX beyond inflation is not a real exchange rate.** A real rate would also need US inflation. That is not a
   Nigerian regulator source, so I left it out rather than bring in another dataset. The column is described as
   "naira-per-dollar change relative to Nigerian CPI change", and nothing more.
2. **The decomposition is accounting, not causation.** It says how much of the growth is volume, ticket and prices.
   It does not say why.
3. **The ATM and POS flags from Step 4 carry through.** ATM's real ticket ×1.68 over 2021 to 2025 rests on the 2025
   ticket jump, which is unexplained. The Feb 2026 POS-to-mobile swing affects the latest-three-months mix numbers.
4. **2021 is the base for everything** because it is the first year with all five channels on a stable definition.

## Tests added (67 pass in total)

- Both identities hold to 1e-9 for every period and every channel, and the multipliers multiply out.
- The 2021 to 2025 real multiplier matches the Step 4 annual view.
- The mix split is exact, and channel contributions add up to total real growth for every period.
- Shares are blank exactly when nominal growth is under the threshold.
- Results are written to `dc_*` tables and CSVs.
