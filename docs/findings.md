# Findings: Nigerian payments after inflation and devaluation, 2021 to 2025

**Question.** After adjusting for inflation and naira devaluation, how have payment volumes, values and channel mix
really changed?

**Short answer.** The number of payments tripled, but most of the 4.6x rise in naira value is prices. In real terms
value roughly doubled, and in dollars it rose only a quarter. Payments got smaller and moved to POS and mobile. Real
value stopped growing in 2025 and has been falling year on year since October 2025.

| Five like-for-like channels* | 2021 | 2025 | Change |
|---|---|---|---|
| Transactions | 15.5 bn | 47.1 bn | **×3.03** |
| Value, nominal naira | ₦659.5 tn | ₦3,062.0 tn | ×4.64 |
| Value, real (2024 naira) | ₦1,297.5 tn | ₦2,492.9 tn | **×1.92** |
| Value, US dollars | $1,610.9 bn | $2,019.7 bn | **×1.25** |
| Average payment, real (2024 naira) | ₦83,630 | ₦52,954 | ×0.63 |

![Decomposition](img/decomposition.png)

## Five findings

1. **Prices explain more than half of nominal growth.** Nominal ×4.64 = volume ×3.03 × real average payment ×0.63 ×
   prices ×2.42. The naira-per-dollar rate rose ×3.70, which is 1.5x more than domestic prices, so dollar value grew
   least of all.
2. **Payments are more frequent and smaller.** The real average payment fell 37%. About two thirds of that happened
   inside channels and one third came from the shift to low-ticket POS and mobile.
3. **The channel mix moved to POS and mobile.** Their combined share of transactions went from 23% to 52%, and of
   value from 12% to 24%. Web (which includes NIP transfers) fell from 67% to 45% of transactions but still carries
   72% of value, and contributed 56 of the 92 points of real growth. ATM fell from 10% to 4% of transactions. Cheques
   are 0.7% of value.
4. **Each year had a different driver.** 2023 was volume (×1.78, with the real average payment ×0.67). 2024 was FX:
   the rate rose ×2.35, so dollar value fell 26% while real value rose 30%. 2025 was inflation, which explains all of
   that year's nominal growth.
5. **Real activity is now shrinking.** Real value fell 1.4% in 2025. Year on year it has been negative every month
   from Oct 2025 to Mar 2026. Jan to Mar 2026 vs a year earlier: transactions -8%, real value -14%. Dollar value was
   still up 9%, because the naira strengthened.

## Read with care

- **Definition breaks are modelled, not removed.** NIP is reported inside Web from 2020, intra-bank transactions are
  included from 2020, and "mobile" means bank-app transfers from 2021. So 2021 is the first like-for-like year.
- **Two unexplained moves are left as published.** The ATM average ticket nearly tripled during 2025, and in Feb 2026
  POS volume fell by a third while mobile jumped.
- **This is accounting, not causation.** "Prices explain X" means the identity splits that way, not that inflation
  caused anything. "FX beyond inflation" is not a real exchange rate, because US inflation is not used.
- **Published data has small inconsistencies, which are flagged rather than fixed.** For example, 2018 A.9 vs the
  e-payment page, one NFEM day where the average sits below the low, and a ₦1.00 end-of-month typo.

*Cheque, ATM, POS, Web (incl. NIP) and mobile-app transfers. NEFT and NIP after its 2025 return are excluded to avoid
double counting. Real = deflated monthly by headline CPI (2024 = 100). USD = converted monthly at the average I&E/NFEM
rate. Sources: Central Bank of Nigeria (QSB tables A.9, D.13, C.1.1b; NFEM daily rates; e-payment statistics) and
National Bureau of Statistics (CPI). Derived data, not an official series. Data to Mar 2026 (payments) and Oct 2026
(CPI); built 12 Dec 2026. Method: [warehouse](step3_warehouse.md), [SQL analysis](step4_analysis.md),
[decomposition](step5_decomposition.md).*
