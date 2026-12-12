"""Step 6: Power BI-ready export.

Writes a star schema as plain CSV (UTF-8, ISO dates, '.' decimals, no thousands
separators), plus a data dictionary and a manifest that ties every export back to
the raw files it came from. Power BI loads these with Get Data > Text/CSV; the
model, relationships and DAX measures are described in exports/powerbi/README.md
and exports/powerbi/measures.dax.

Nothing here computes new numbers: every column is read from the warehouse.
"""
from __future__ import annotations

import csv
import json
from decimal import Decimal
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

# table name -> (SQL, {column: description})
TABLES: dict[str, tuple[str, dict[str, str]]] = {
    "dim_date": ("""
        SELECT date_key, month_start, month_end, period_month, year, quarter, month, year_quarter,
               year * 12 + month AS month_index, is_core_window, fx_regime, payments_scope_regime
        FROM dim_date ORDER BY date_key""", {
        "date_key": "Month key YYYYMM. Primary key.",
        "month_start": "First day of the month (date). Use as the axis.",
        "month_end": "Last day of the month (date).",
        "period_month": "Month as text YYYY-MM.",
        "year": "Calendar year.",
        "quarter": "Calendar quarter 1-4.",
        "month": "Month number 1-12.",
        "year_quarter": "Year and quarter as text, e.g. 2025-Q3.",
        "month_index": "year*12+month. Consecutive integer used by the YoY measures (12 back = same month last year).",
        "is_core_window": "1 for Jan 2021 to Mar 2026, the like-for-like analysis window.",
        "fx_regime": "pre_unification before Jun 2023, unified from Jun 2023.",
        "payments_scope_regime": "Whether A9 includes intra-bank transactions (from 2020).",
    }),
    "dim_channel": ("""
        SELECT channel_key, channel_code, channel_name, channel_group, regime_code, valid_from, valid_to,
               in_core_total, evidence, definition_note, sort_order, a9_label
        FROM dim_channel ORDER BY channel_key""", {
        "channel_key": "Surrogate key, one per channel definition period. Primary key.",
        "channel_code": "Channel (ATM, CHEQUE, MOBILE, POS, WEB, NIP, NEFT, ...). Not unique: one row per definition.",
        "channel_name": "Display name.",
        "channel_group": "Reporting group.",
        "regime_code": "Definition period, e.g. MOBILE_MONEY (2019-20) vs MOBILE_APP_BANK (2021+). Unique.",
        "valid_from": "First month (YYYY-MM) of this definition.",
        "valid_to": "Last month of this definition, blank if current.",
        "in_core_total": "1 if part of the like-for-like five-channel total (Cheque, ATM, POS, Web incl. NIP, Mobile app).",
        "evidence": "How the definition break is known: cbn_footnote, reconciled, inferred or unverified.",
        "definition_note": "Plain-language note on the definition.",
        "sort_order": "Display order for channel_code. Use 'Sort by column'.",
        "a9_label": "Row label as printed in CBN QSB table A.9.",
    }),
    "fact_payments": ("""
        SELECT f.date_key, f.channel_key, f.volume, f.value_ngn, m.value_ngn_real_2024, m.value_usd,
               m.cpi_index_2024, m.usd_ngn_avg, f.source_cell, f.vintage, f.raw_file_id
        FROM fact_payments f
        JOIN mart_payments_monthly m ON m.date_key = f.date_key AND m.channel_code = f.channel_code
        ORDER BY f.date_key, f.channel_key""", {
        "date_key": "FK to dim_date.",
        "channel_key": "FK to dim_channel.",
        "volume": "Number of transactions (CBN A.9).",
        "value_ngn": "Value in naira (A.9 publishes N million; multiplied by 1e6).",
        "value_ngn_real_2024": "value_ngn x 100 / headline CPI (2024=100) for the same month. Average-2024 naira. Additive.",
        "value_usd": "value_ngn / that month's average primary NGN per USD rate. Additive.",
        "cpi_index_2024": "Headline CPI used for the month (2024=100). Do not sum.",
        "usd_ngn_avg": "NGN per USD used for the month. Do not sum.",
        "source_cell": "Workbook cell the value came from, e.g. A9!F256.",
        "vintage": "QSB edition the value came from.",
        "raw_file_id": "Row in manifest.json raw_files (lineage).",
    }),
    "fact_fx_monthly": ("""
        SELECT date_key, fx_window, usd_ngn_avg, usd_ngn_eop, is_primary, vintage, raw_file_id
        FROM fact_fx ORDER BY date_key, fx_window""", {
        "date_key": "FK to dim_date.",
        "fx_window": "IE_NFEM (I&E / NFEM), INTERBANK or WDAS_RDAS (CBN D.13).",
        "usd_ngn_avg": "Monthly average NGN per USD.",
        "usd_ngn_eop": "End-of-period NGN per USD.",
        "is_primary": "1 for the series used in conversions: IE_NFEM from Apr 2017, INTERBANK before.",
        "vintage": "QSB edition.",
        "raw_file_id": "Lineage.",
    }),
    "fact_fx_daily": ("""
        SELECT rate_date, date_key, usd_ngn_wavg, usd_ngn_close, usd_ngn_high, usd_ngn_low, nfem_turnover_usd,
               raw_file_id
        FROM fact_fx_daily ORDER BY rate_date""", {
        "rate_date": "Trading day (date).",
        "date_key": "FK to dim_date (month of the day).",
        "usd_ngn_wavg": "NFEM weighted average rate (CBN daily API, Dec 2024 on).",
        "usd_ngn_close": "Closing rate.",
        "usd_ngn_high": "Day high.",
        "usd_ngn_low": "Day low.",
        "nfem_turnover_usd": "NFEM turnover in USD as published.",
        "raw_file_id": "Lineage.",
    }),
    "fact_cpi": ("""
        SELECT date_key, cpi_series, cpi_index_2024, cpi_source, yoy_pct_published, raw_file_id
        FROM fact_cpi ORDER BY date_key, cpi_series""", {
        "date_key": "FK to dim_date.",
        "cpi_series": "HEADLINE, FOOD or CORE.",
        "cpi_index_2024": "Index, 2024=100. Before 2023: NBS Nov2009=100 series divided by the constant splice factor.",
        "cpi_source": "nbs_2024_base or nbs_nov2009_base_rescaled.",
        "yoy_pct_published": "Year-on-year inflation as published by NBS (not recomputed).",
        "raw_file_id": "Lineage.",
    }),
    "decomposition_total": ("SELECT * FROM dc_total", {
        "period": "Comparison, e.g. '2025 vs 2021'.",
        "kind": "annual, span (first to last full year) or latest_ytd (same months, latest year vs prior).",
        "months": "Months in each side of the comparison.",
        "*_log": "Effect in log points (ln ratio). volume + real_ticket + inflation = nominal; volume + usd_ticket + fx = nominal.",
        "*_mult": "exp(log): the multiplier. Multipliers multiply to the nominal multiplier.",
        "*_share_of_nominal": "Effect / nominal log growth. Blank when |nominal| < 0.05 log points.",
    }),
    "decomposition_channel": ("SELECT * FROM dc_channel", {
        "channel_code": "Join to dim_channel[channel_code] is many-to-many; use as its own table or slice by code.",
        "*": "Same columns as decomposition_total, per channel.",
    }),
    "decomposition_ticket_mix": ("SELECT * FROM dc_ticket_mix", {
        "real_ticket_base": "Real average ticket (2024 naira) in the base period.",
        "real_ticket_comp": "Real average ticket in the comparison period.",
        "change_ngn": "Difference = within_ngn + mix_ngn (exact, midpoint shift-share).",
        "within_ngn": "Part due to tickets changing inside each channel.",
        "mix_ngn": "Part due to volume moving between channels with different ticket sizes.",
        "within_log": "Real-ticket log effect attributed to within, pro rata.",
        "mix_log": "Real-ticket log effect attributed to mix, pro rata.",
    }),
    "decomposition_channel_contribution": ("SELECT * FROM dc_channel_contribution", {
        "contribution_to_real_growth": "(channel real value comp - base) / total real value base. Sums to total real growth.",
        "usd_contribution": "Same in USD.",
        "volume_contribution": "Same for transaction volume.",
    }),
    "data_quality": ("SELECT * FROM dq_result ORDER BY layer, check_id", {
        "check_id": "Check name.", "layer": "Warehouse layer checked.", "severity": "error blocks the build; warn and info do not.",
        "status": "pass or fail.", "observed": "What was found.", "expected": "What the check expects.",
        "detail": "Extra detail.",
    }),
}

# fallback descriptions for columns shared by several decomposition tables
COMMON = {
    "period": "Comparison, e.g. '2025 vs 2021'.",
    "kind": "annual, span (first to last full year) or latest_ytd (same months, latest year vs prior).",
    "channel_code": "Channel code (matches dim_channel[channel_code], which is not unique).",
    "real_base": "Channel real value (2024 naira) in the base period.",
    "real_comp": "Channel real value (2024 naira) in the comparison period.",
}

VALUE_BASIS = [("nominal_ngn", "Nominal naira", 1), ("real_ngn_2024", "Real naira (2024 prices)", 2),
               ("usd", "US dollars", 3)]


def export_powerbi(con: sqlite3.Connection, out_dir: Path) -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)
    counts, dictionary = {}, []
    for name, (sql, docs) in TABLES.items():
        cur = con.execute(sql)
        cols = [d[0] for d in cur.description]
        rows = cur.fetchall()
        _write(out_dir / f"{name}.csv", cols, rows)
        counts[name] = len(rows)
        for c in cols:
            desc = (docs.get(c) or COMMON.get(c)
                    or next((v for k, v in docs.items() if k.startswith("*") and c.endswith(k[1:])), ""))
            dictionary.append((name, c, desc))
    # disconnected slicer table for switching every visual between nominal, real and USD
    _write(out_dir / "value_basis.csv", ["value_basis", "value_basis_label", "sort_order"], VALUE_BASIS)
    counts["value_basis"] = len(VALUE_BASIS)
    for c, d in [("value_basis", "Key used by the [Value] measure."), ("value_basis_label", "Slicer label."),
                 ("sort_order", "Display order.")]:
        dictionary.append(("value_basis", c, d))
    _write(out_dir / "data_dictionary.csv", ["table", "column", "description"], dictionary)

    raw = [dict(r) for r in con.execute(
        """SELECT raw_file_id, source_id, source_url, sha256, size_bytes, vintage, acquisition, fetched_at_utc
           FROM raw_file_manifest ORDER BY raw_file_id""")]
    dq = con.execute("""SELECT SUM(CASE WHEN severity = 'error' AND status = 'fail' THEN 1 ELSE 0 END),
                               SUM(CASE WHEN severity = 'warn' AND status = 'fail' THEN 1 ELSE 0 END)
                        FROM dq_result""").fetchone()
    manifest = {
        "exported_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "row_counts": counts,
        "data_quality": {"blocking_failures": dq[0], "warnings": dq[1]},
        "core_window": "2021-01 to 2026-03",
        "sources": "Central Bank of Nigeria (QSB tables A.9, C.1.1b, D.13; NFEM daily rates; e-payment page) and "
                   "National Bureau of Statistics (CPI). Derived data, not an official CBN or NBS series.",
        "raw_files": raw,
    }
    (out_dir / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return counts


def _write(path: Path, cols, rows) -> None:
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(cols)
        for r in rows:
            w.writerow(["" if v is None else (_num(v) if isinstance(v, float) else v) for v in tuple(r)])


def _num(v: float) -> str:
    """Plain decimal text, never scientific notation, at full float precision."""
    t = format(Decimal(repr(v)), "f")
    return t.rstrip("0").rstrip(".") if "." in t else t
