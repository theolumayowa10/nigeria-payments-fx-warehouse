# Test fixtures

Captured on 12 Dec 2026 from the live publisher sites (through a desktop browser,
because the CI sandbox cannot reach cbn.gov.ng or nigerianstat.gov.ng).

| File | What it is | Fidelity |
|---|---|---|
| `nfem_rates.json` | Full response of `https://www.cbn.gov.ng/api/GetAllNFEM_Rates` | Exact response text |
| `qsb_index.json` | Full response of `https://www.cbn.gov.ng/api/GetQtrlyStatBulletin` | Exact response text |
| `epayment_stats.html` | `https://www.cbn.gov.ng/PaymentsSystem/ePaymentStatistics.html` | Exact page text |
| `nbs_cpi_related_materials.html` | NBS NADA catalogue 154, related materials page | Exact page text |
| `qsb_cells.json` | Cell values of sheets Menu, A9, C1.1a, C1.1b and `D13 ` of *Q2 2026 bulletin_Combine.xlsx* (SHA-256 `60349b7f2d58…`) | Values and positions only; formatting dropped |
| `nbs_cells.json` | Cell values of sheet Table1 from NBS *December 2024 CPI Tables* and from `cpi_1New_October2026.xlsx` inside *CPI_OCTOBER_2026.zip* | Values and positions only |

The spreadsheet fixtures are rebuilt into `.xlsx` files at test time (see `tests/conftest.py`).
They are test inputs only. The pipeline itself always lands the publisher's original bytes.
Source: Central Bank of Nigeria; National Bureau of Statistics.
