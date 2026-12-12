# Step 1: source audit (12 Dec 2026)

Every source was checked live by reading the actual files and APIs.

| Source | Endpoint | Format | Frequency | Coverage seen | Notes |
|---|---|---|---|---|---|
| e-Payment statistics | `cbn.gov.ng/PaymentsSystem/ePaymentStatistics.html` | HTML | Annual (plus H1 2024) | 2018 to H1 2024 | Not updated since H1 2024. The total excludes Cheques and MMOs (checked arithmetically). Only source for USSD, RTGS and Direct Debit. |
| QSB catalogue | `cbn.gov.ng/api/GetQtrlyStatBulletin` | JSON | Quarterly | Vintages 2012 to Q2 2026 | File names are inconsistent, so take links from the API. |
| QSB Table A.9 | Combined workbook, sheet A9 | XLSX | Monthly | 2003-01 to 2026-03 | Value unit is ₦ million. NIP is n.a. from 2020-05 to 2024-12. NEFT is n.a. from 2018-10 to 2020-12 and ends 2025-06. |
| QSB Table D.13 | sheet `D13 ` | XLSX | Monthly | I&E/NFEM 2017-04 to 2026-06; Interbank 2000 to 2021-06 | Monthly average = mean of daily NFEM weighted-average rate. End-period = last day's weighted-average rate. |
| QSB Table C.1.1b | sheet C1.1b | XLSX | Monthly | 2024-01 to 2026-06 | Base 2024 = 100. Avoid C.1.1a, which is internally inconsistent. |
| NFEM daily | `cbn.gov.ng/api/GetAllNFEM_Rates` | JSON | Daily | 2024-12-02 to 2026-12-11 | 6 duplicate dates. Turnover fields are blank until 2026-03-10. |
| NBS CPI | `microdata.nigerianstat.gov.ng/index.php/catalog/154` | XLSX, or ZIP of PDF and XLSX | Monthly | Old base 1995 to 2024; new base 2023 to 2026-10 | 2023 to 2024 new-base values = old ÷ 7.618 exactly. Jan 2025 YoY was revised from 24.48% to 27.61%. |

Terms: CBN permits copying with CBN stated as the source and no amendment. For NBS, no terms page
was found; files are labelled "Public use", and we attribute them to NBS.

The full audit, including definition breaks and assumptions, is in the project's Step 1 audit document.
