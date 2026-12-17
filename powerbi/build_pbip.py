"""Generate the Power BI Project (PBIP) for the Nigeria Payments & FX warehouse.

Writes a Power BI Project: a TMDL semantic model that imports the CSVs in exports/powerbi, and a PBIR report
with two Deneb pages (specs in deneb_v3.py, page design in design/), saved as
NigeriaPaymentsDashboardBlue.pbip. Standard library only, deterministic output (ids are uuid5 of the object name), so a re-run after
`python -m ngpay export-powerbi` gives a clean git diff.

    python powerbi/build_pbip.py [--csv-folder "C:\\path\\to\\exports\\powerbi"]

The CSV folder is a Power Query parameter (CsvFolder). Change it later in Power BI Desktop under
Home > Transform data > Edit parameters, then Refresh.
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import shutil
import uuid
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
EXPORT = REPO / "exports" / "powerbi"
NAME = "NigeriaPaymentsDashboard"
NS = uuid.UUID("6f1c2a52-7d0e-4c8e-9a51-3b0a0c1e2d11")
SOURCE_NOTE = ("Source: Central Bank of Nigeria; National Bureau of Statistics. "
               "Derived data, not an official series. Core = like-for-like Cheque, ATM, POS, Web, Mobile, Jan 2021 to Mar 2026.")


def uid(*parts: str) -> str:
    return str(uuid.uuid5(NS, "/".join(parts)))


def vid(*parts: str) -> str:
    return uid(*parts).replace("-", "")[:20]


# --------------------------------------------------------------------------------------------- semantic model
TABLES = [
    "dim_date", "dim_channel", "fact_payments", "fact_fx_monthly", "fact_fx_daily", "fact_cpi",
    "value_basis", "decomposition_total", "decomposition_channel", "decomposition_channel_contribution",
    "decomposition_ticket_mix", "data_quality",
]
HIDDEN = {
    "fact_payments": {"date_key", "channel_key", "cpi_index_2024", "usd_ngn_avg", "raw_file_id"},
    "fact_fx_monthly": {"date_key", "raw_file_id"},
    "fact_fx_daily": {"date_key", "raw_file_id"},
    "fact_cpi": {"date_key", "raw_file_id"},
    "dim_channel": {"channel_key", "sort_order"},
    "value_basis": {"sort_order"},
}
NO_SUM = {"date_key", "channel_key", "year", "quarter", "month", "month_index", "is_core_window", "in_core_total",
          "sort_order", "raw_file_id", "months", "is_primary", "cpi_index_2024", "usd_ngn_avg", "usd_ngn_eop",
          "usd_ngn_wavg", "usd_ngn_close", "usd_ngn_high", "usd_ngn_low", "yoy_pct_published", "observed", "expected"}
SORT_BY = {("dim_channel", "channel_code"): "sort_order", ("dim_channel", "channel_name"): "sort_order",
           ("dim_date", "period_month"): "date_key", ("value_basis", "value_basis_label"): "sort_order"}
RELATIONSHIPS = [  # (many table, column, one table, column)
    ("fact_payments", "date_key", "dim_date", "date_key"),
    ("fact_payments", "channel_key", "dim_channel", "channel_key"),
    ("fact_fx_monthly", "date_key", "dim_date", "date_key"),
    ("fact_fx_daily", "date_key", "dim_date", "date_key"),
    ("fact_cpi", "date_key", "dim_date", "date_key"),
]
PERIOD_ORDER_TABLES = {"decomposition_total", "decomposition_channel", "decomposition_channel_contribution", "decomposition_ticket_mix"}
ISO_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def infer_types(path: Path) -> list[tuple[str, str]]:
    with path.open(newline="", encoding="utf-8") as f:
        rows = list(csv.reader(f))
    header, body = rows[0], rows[1:]
    out = []
    for i, col in enumerate(header):
        vals = [r[i] for r in body if i < len(r) and r[i] != ""]
        kind = "string"
        if vals and all(ISO_DATE.match(v) for v in vals):
            kind = "date"
        elif vals and all(re.fullmatch(r"-?\d+", v) for v in vals):
            kind = "int64"
        elif vals and all(re.fullmatch(r"-?\d+(\.\d+)?([eE][-+]?\d+)?", v) for v in vals):
            kind = "double"
        out.append((col, kind))
    return out


def q(name: str) -> str:
    return f"'{name}'" if re.search(r"[^A-Za-z0-9_]", name) else name


M_TYPE = {"string": "type text", "date": "type date", "int64": "Int64.Type", "double": "type number"}
TMDL_TYPE = {"string": "string", "date": "dateTime", "int64": "int64", "double": "double"}


def col_format(table: str, col: str, kind: str) -> str | None:
    if kind == "date":
        return "yyyy-mm-dd"
    if col.endswith("_mult"):
        return r'0.000\x'
    if col.endswith("_share_of_nominal") or col.startswith("contribution") or col.endswith("_contribution"):
        return "0.0%"
    if col.endswith("_log"):
        return "0.000"
    if kind == "int64" and col not in NO_SUM:
        return "#,0"
    if kind == "double":
        return "#,0.00"
    return None


def table_tmdl(table: str) -> str:
    cols = infer_types(EXPORT / f"{table}.csv")
    lines = [f"table {table}", f"\tlineageTag: {uid('table', table)}", ""]
    for col, kind in cols:
        lines.append(f"\tcolumn {q(col)}")
        lines.append(f"\t\tdataType: {TMDL_TYPE[kind]}")
        fmt = col_format(table, col, kind)
        if fmt:
            lines.append(f"\t\tformatString: {fmt}")
        if col in HIDDEN.get(table, set()):
            lines.append("\t\tisHidden")
        lines.append(f"\t\tlineageTag: {uid('column', table, col)}")
        summ = "none" if (kind in ("string", "date") or col in NO_SUM) else "sum"
        lines.append(f"\t\tsummarizeBy: {summ}")
        lines.append(f"\t\tsourceColumn: {col}")
        if table in PERIOD_ORDER_TABLES and col == "period":
            lines.append("\t\tsortByColumn: period_order")
        if (table, col) in SORT_BY:
            lines.append(f"\t\tsortByColumn: {SORT_BY[(table, col)]}")
        lines.append("")
        lines.append("\t\tannotation SummarizationSetBy = Automatic")
        lines.append("")
    if table in PERIOD_ORDER_TABLES:  # added in Power Query: a DAX calc column would be circular with sortByColumn
        lines += ["\tcolumn period_order", "\t\tdataType: int64", "\t\tisHidden",
                  f"\t\tlineageTag: {uid('column', table, 'period_order')}", "\t\tsummarizeBy: none",
                  "\t\tsourceColumn: period_order", "", "\t\tannotation SummarizationSetBy = Automatic", ""]
    types = ", ".join(f'{{"{c}", {M_TYPE[k]}}}' for c, k in cols)
    m = [
        "let",
        f'    Source = Csv.Document(File.Contents(CsvFolder & "\\{table}.csv"), [Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]),',
        "    Promoted = Table.PromoteHeaders(Source, [PromoteAllScalars = true]),",
        f'    Typed = Table.TransformColumnTypes(Promoted, {{{types}}}, "en-US")',
        "in",
        "    Typed",
    ]
    if table in PERIOD_ORDER_TABLES:
        m = m[:3] + [m[3] + ",",
                     '    Ordered = Table.AddColumn(Typed, "period_order", each if [kind] = "annual" then '
                     'Number.FromText(Text.Start([period], 4)) else if [kind] = "latest_ytd" then 3000 else 4000, Int64.Type)',
                     "in", "    Ordered"]
    lines.append(f"\tpartition {table} = m")
    lines.append("\t\tmode: import")
    lines.append("\t\tsource =")
    lines += ["\t\t\t\t" + x for x in m]
    lines.append("")
    lines.append("\tannotation PBI_ResultType = Table")
    lines.append("")
    return "\n".join(lines)


CORE = "dim_channel[in_core_total] = 1, dim_date[is_core_window] = 1"
MEASURES: list[tuple[str, str, str, str]] = [  # name, folder, format, expression
    ("Transactions", "Base", "#,0", "SUM ( fact_payments[volume] )"),
    ("Value NGN", "Base", "#,0", "SUM ( fact_payments[value_ngn] )"),
    ("Value Real NGN 2024", "Base", "#,0", "SUM ( fact_payments[value_ngn_real_2024] )"),
    ("Value USD", "Base", "#,0", "SUM ( fact_payments[value_usd] )"),
    ("Value", "Base", "#,0",
     'VAR b = SELECTEDVALUE ( value_basis[value_basis], "nominal_ngn" )\nRETURN\n    SWITCH ( b, "real_ngn_2024", [Value Real NGN 2024], "usd", [Value USD], [Value NGN] )'),
    ("Core Transactions", "Core", "#,0", f"CALCULATE ( [Transactions], {CORE} )"),
    ("Core Value", "Core", "#,0", f"CALCULATE ( [Value], {CORE} )"),
    ("Core Value NGN", "Core", "#,0", f"CALCULATE ( [Value NGN], {CORE} )"),
    ("Core Value Real NGN", "Core", "#,0", f"CALCULATE ( [Value Real NGN 2024], {CORE} )"),
    ("Core Value USD", "Core", "#,0", f"CALCULATE ( [Value USD], {CORE} )"),
    ("Core Avg Ticket", "Core", "#,0", "DIVIDE ( [Core Value], [Core Transactions] )"),
    ("Core Avg Ticket Real NGN", "Core", "#,0", "DIVIDE ( [Core Value Real NGN], [Core Transactions] )"),
    ("Value Share", "Core", "0.0%", "DIVIDE ( [Core Value], CALCULATE ( [Core Value], REMOVEFILTERS ( dim_channel ) ) )"),
    ("Volume Share", "Core", "0.0%",
     "DIVIDE ( [Core Transactions], CALCULATE ( [Core Transactions], REMOVEFILTERS ( dim_channel ) ) )"),
    ("Core Months", "Core", "0",
     f"CALCULATE ( DISTINCTCOUNT ( fact_payments[date_key] ), {CORE} )"),
]
# headline cards: fixed year, fixed basis, scaled for reading
for basis, measure, div, fmt in [("Nominal", "Core Value NGN", "1e12", r'\₦#,0.0\t\n'),
                                 ("Real", "Core Value Real NGN", "1e12", r'\₦#,0.0\t\n'),
                                 ("USD", "Core Value USD", "1e9", r'\$#,0.0\b\n')]:
    for y in (2021, 2025):
        MEASURES.append((f"Core Value {y} {basis}", "Headline", fmt,
                         f"DIVIDE ( CALCULATE ( [{measure}], REMOVEFILTERS ( dim_date ), dim_date[year] = {y} ), {div} )"))
    MEASURES.append((f"Growth 2025 vs 2021 {basis}", "Headline", r'0.00\x',
                     f"DIVIDE ( [Core Value 2025 {basis}], [Core Value 2021 {basis}] )"))
    MEASURES.append((f"Index {basis} (2021=100)", "Headline", "0",
                     f"VAR base = CALCULATE ( [{measure}], REMOVEFILTERS ( dim_date ), dim_date[year] = 2021 )\n"
                     f"RETURN\n    IF ( [Core Months] = 12, DIVIDE ( [{measure}], base ) * 100 )"))
MEASURES += [
    ("Core Value LY", "Year on year", "#,0", """VAR months = FILTER ( VALUES ( dim_date[month_index] ), NOT ISBLANK ( [Core Transactions] ) )
VAR lo = MINX ( months, dim_date[month_index] )
VAR hi = MAXX ( months, dim_date[month_index] )
VAR n = COUNTROWS ( months )
VAR ly =
    CALCULATE ( [Core Value], REMOVEFILTERS ( dim_date ), dim_date[month_index] >= lo - 12, dim_date[month_index] <= hi - 12 )
VAR nly =
    CALCULATE (
        COUNTROWS ( FILTER ( VALUES ( dim_date[month_index] ), NOT ISBLANK ( [Core Transactions] ) ) ),
        REMOVEFILTERS ( dim_date ),
        dim_date[month_index] >= lo - 12,
        dim_date[month_index] <= hi - 12
    )
RETURN
    IF ( n > 0 && nly = n, ly )"""),
    ("Core Value YoY %", "Year on year", "0.0%", "DIVIDE ( [Core Value] - [Core Value LY], [Core Value LY] )"),
    ("Core Value R12M", "Year on year", "#,0", """VAR hi = MAXX ( FILTER ( VALUES ( dim_date[month_index] ), NOT ISBLANK ( [Core Transactions] ) ), dim_date[month_index] )
VAR win =
    CALCULATETABLE (
        FILTER ( VALUES ( dim_date[month_index] ), NOT ISBLANK ( [Core Transactions] ) ),
        REMOVEFILTERS ( dim_date ),
        dim_date[month_index] > hi - 12,
        dim_date[month_index] <= hi
    )
RETURN
    IF (
        COUNTROWS ( win ) = 12,
        CALCULATE ( [Core Value], REMOVEFILTERS ( dim_date ), dim_date[month_index] > hi - 12, dim_date[month_index] <= hi )
    )"""),
    ("CPI Headline (2024=100)", "Context", "#,0.0",
     'CALCULATE ( AVERAGE ( fact_cpi[cpi_index_2024] ), fact_cpi[cpi_series] = "HEADLINE" )'),
    ("NGN per USD (avg)", "Context", "#,0.00",
     "CALCULATE ( AVERAGE ( fact_fx_monthly[usd_ngn_avg] ), fact_fx_monthly[is_primary] = 1 )"),
    ("Data Quality Fails", "Context", "0", 'COUNTROWS ( FILTER ( data_quality, data_quality[status] = "fail" ) )'),
]



# ------------------------------------------------------------------ measures behind the two-page Deneb report
def _at(y, m):
    return f"CALCULATE ( [{m}], REMOVEFILTERS ( dim_date ), dim_date[year] = {y} )"


R = "Report"


def _yoy(a, b):
    return f"VAR a = {a}\nVAR b = {b}\nRETURN\n    IF ( NOT ISBLANK ( a ) && NOT ISBLANK ( b ), DIVIDE ( a, b ) - 1 )"
MEASURES += [("r Nominal tn", R, "#,0.0", "DIVIDE ( [Core Value NGN], 1E12 )"),
             ("r Real tn", R, "#,0.0", "DIVIDE ( [Core Value Real NGN], 1E12 )")]
MEASURES.append(("Sel Year", R, "0", "SELECTEDVALUE ( 'Report Year'[Year], 2025 )"))


def _aty(off, m):
    """[m] in the year in focus (off=0) or the year before it (off=1), whatever the trend-window slicer says."""
    return f"VAR y = [Sel Year] - {off}\nRETURN\n    CALCULATE ( [{m}], REMOVEFILTERS ( dim_date ), dim_date[year] = y )"


PER = {"CY": lambda m: _aty(0, m), "PY": lambda m: _aty(1, m), "2021": lambda m: _at(2021, m)}
for p, f in PER.items():
    MEASURES += [
        (f"r Value {p}", R, "#,0", f("Core Value NGN")),
        (f"r Real {p}", R, "#,0", f("Core Value Real NGN")),
        (f"r USD {p}", R, "#,0", f("Core Value USD")),
        (f"r Tx {p}", R, "#,0", f("Core Transactions")),
        (f"r Share Value {p}", R, "0.0%", f"DIVIDE ( [r Value {p}], CALCULATE ( [r Value {p}], REMOVEFILTERS ( dim_channel ) ) )"),
        (f"r Share Tx {p}", R, "0.0%", f"DIVIDE ( [r Tx {p}], CALCULATE ( [r Tx {p}], REMOVEFILTERS ( dim_channel ) ) )"),
        (f"r Ticket Real {p}", R, "#,0", f"DIVIDE ( [r Real {p}], [r Tx {p}] )"),
    ]
WINDOW = "MAX ( dim_date[is_core_window] ) = 1"
CH = lambda *c: "dim_channel[channel_code] = \"" + c[0] + "\"" if len(c) == 1 else "dim_channel[channel_code] IN { " + ", ".join(f'"{x}"' for x in c) + " }"


def _cpi_dec(off):
    return (f"VAR k = ( [Sel Year] - {off} ) * 100 + 12\nRETURN\n"
            "    CALCULATE ( [CPI Headline (2024=100)], REMOVEFILTERS ( dim_date ), dim_date[date_key] = k )")


MEASURES += [
    ("t Nominal CY tn", R, "#,0.0", "DIVIDE ( [r Value CY], 1E12 )"),
    ("t Nominal PY tn", R, "#,0.0", "DIVIDE ( [r Value PY], 1E12 )"),
    ("t Nominal YoY", R, "0.0%", _yoy("[r Value CY]", "[r Value PY]")),
    ("t Real CY tn", R, "#,0.0", "DIVIDE ( [r Real CY], 1E12 )"),
    ("t Real YoY", R, "0.0%", _yoy("[r Real CY]", "[r Real PY]")),
    ("t USD CY bn", R, "#,0.0", "DIVIDE ( [r USD CY], 1E9 )"),
    ("t USD YoY", R, "0.0%", _yoy("[r USD CY]", "[r USD PY]")),
    ("t Tx CY bn", R, "#,0.0", "DIVIDE ( [r Tx CY], 1E9 )"),
    ("t Tx PY bn", R, "#,0.0", "DIVIDE ( [r Tx PY], 1E9 )"),
    ("t Tx YoY", R, "0.0%", _yoy("[r Tx CY]", "[r Tx PY]")),
    ("t Ticket CY k", R, "#,0.0", "DIVIDE ( [r Ticket Real CY], 1E3 )"),
    ("t Ticket YoY", R, "0.0%", _yoy("[r Ticket Real CY]", "[r Ticket Real PY]")),
    ("t Web Share Value", R, "0.0%", f"CALCULATE ( [r Share Value CY], {CH('WEB')} )"),
    ("t Web Share Value Chg", R, "0.0%", f"[t Web Share Value] - CALCULATE ( [r Share Value PY], {CH('WEB')} )"),
    ("t POS Mobile Share Tx", R, "0.0%", f"CALCULATE ( [r Share Tx CY], {CH('POS', 'MOBILE')} )"),
    ("t POS Mobile Share Tx Chg", R, "0.0%", f"[t POS Mobile Share Tx] - CALCULATE ( [r Share Tx PY], {CH('POS', 'MOBILE')} )"),
    ("t POS Tx bn", R, "#,0.0", f"CALCULATE ( [t Tx CY bn], {CH('POS')} )"),
    ("t POS Tx YoY", R, "0.0%", f"CALCULATE ( [t Tx YoY], {CH('POS')} )"),
    ("t Mobile Tx bn", R, "#,0.0", f"CALCULATE ( [t Tx CY bn], {CH('MOBILE')} )"),
    ("t Mobile Tx YoY", R, "0.0%", f"CALCULATE ( [t Tx YoY], {CH('MOBILE')} )"),
    ("t FX CY", R, "#,0", _aty(0, "NGN per USD (avg)")),
    ("t FX YoY", R, "0.0%", _yoy("[t FX CY]", "[t FX PY]")),
    ("t FX PY", R, "#,0", _aty(1, "NGN per USD (avg)")),
    ("t CPI Dec CY", R, "#,0.0", _cpi_dec(0)),
    ("t CPI YoY", R, "0.0%", _yoy("[t CPI Dec CY]", "[t CPI Dec PY]")),
    ("t CPI Dec PY", R, "#,0.0", _cpi_dec(1)),
    ("r Real Growth LY", R, "0.0%", """VAR mi = MAX ( dim_date[month_index] )
VAR cur = [Core Value Real NGN]
VAR ly = CALCULATE ( [Value Real NGN 2024], REMOVEFILTERS ( dim_date ), dim_date[month_index] = mi - 12, dim_channel[in_core_total] = 1 )
RETURN
    IF ( MAX ( dim_date[year] ) >= 2023 && NOT ISBLANK ( cur ) && NOT ISBLANK ( ly ), DIVIDE ( cur, ly ) - 1 )"""),
    ("r Real LY tn", R, "#,0.00", """VAR mi = MAX ( dim_date[month_index] )
RETURN
    DIVIDE ( CALCULATE ( [Value Real NGN 2024], REMOVEFILTERS ( dim_date ), dim_date[month_index] = mi - 12, dim_channel[in_core_total] = 1 ), 1E12 )"""),
    ("r Ticket k", R, "#,0.0", "DIVIDE ( [Core Avg Ticket Real NGN], 1E3 )"),
    ("r CPI", R, "#,0.0", f"IF ( {WINDOW}, [CPI Headline (2024=100)] )"),
    ("r FX", R, "#,0", f"IF ( {WINDOW}, [NGN per USD (avg)] )"),
    # Multipliers, year in focus vs 2021. An exact split: nominal = payments x real ticket x prices, and
    # dollars = nominal / naira-per-dollar, so they match Step 5's decomposition and follow the channel slicer.
    ("m Nominal", R, r'0.00\x', "DIVIDE ( [r Value CY], [r Value 2021] )"),
    ("m Volume", R, r'0.00\x', "DIVIDE ( [r Tx CY], [r Tx 2021] )"),
    ("m Real Ticket", R, r'0.00\x', "DIVIDE ( [r Ticket Real CY], [r Ticket Real 2021] )"),
    ("m Prices", R, r'0.00\x', "DIVIDE ( DIVIDE ( [r Value CY], [r Real CY] ), DIVIDE ( [r Value 2021], [r Real 2021] ) )"),
    ("m FX", R, r'0.00\x', "DIVIDE ( DIVIDE ( [r Value CY], [r USD CY] ), DIVIDE ( [r Value 2021], [r USD 2021] ) )"),
    ("m Real", R, r'0.00\x', "DIVIDE ( [r Real CY], [r Real 2021] )"),
    ("m USD", R, r'0.00\x', "DIVIDE ( [r USD CY], [r USD 2021] )"),
    ("c Mult", R, r'0.00\x', "SWITCH ( SELECTEDVALUE ( multiplier_chain[k] ), 1, [m Volume], 2, [m Real Ticket], 3, [m Prices], 4, [m FX] )"),
]


# ------------------------------------------------------------------ list cards: static rows (k, icon, tint) + text measures
def _fmt_signed(e, pattern):
    return f'SUBSTITUTE ( FORMAT ( {e}, "{pattern}" ), "-", "−" )'


def _x(e):
    return f'FORMAT ( {e}, "0.00" ) & "x"'


def _row(**kv):
    return "ROW ( " + ", ".join(f'"{k}", {v}' for k, v in kv.items()) + " )"


def _s(t):
    return '"' + t.replace('"', '""') + '"'


def _switch(table, cases):
    body = ",\n".join(f"    {k}, {v}" for k, v in cases)
    return (f"VAR k = SELECTEDVALUE ( {table}[k] )\nVAR y = FORMAT ( [Sel Year], \"0\" )\nVAR py = FORMAT ( [Sel Year] - 1, \"0\" )\n"
            f"RETURN\nSWITCH (\n    k,\n{body}\n)")


def _k(e):
    return f'"₦" & FORMAT ( {e} / 1E3, "0.0" ) & "k"'


def _sh(kind, p, ch):
    return f"CALCULATE ( [r Share {kind} {p}], {CH(ch)} )"


def _shift_sub(kind, ch, label):
    return f'{_s(label + ": ")} & FORMAT ( {_sh(kind, "2021", ch)}, "0.0%" ) & " → " & FORMAT ( {_sh(kind, "CY", ch)}, "0.0%" )'


def _shift_val(kind, ch):
    return _fmt_signed(f'( {_sh(kind, "CY", ch)} - {_sh(kind, "2021", ch)} ) * 100', "+0.0;-0.0") + ' & " pp"'


def _up(e, good="good", bad="bad"):
    return f'IF ( {e}, "{good}", "{bad}" )'


ATM = lambda p: f'CALCULATE ( [r Ticket Real {p}], {CH("ATM")} )'
SG, SC = "signals_growth", "signals_channels"
MEASURES += [
    ("sg Title", R, "", _switch(SG, [(1, '"Real value, " & y'), (2, '"Number of payments"'), (3, '"Real size of a payment"'),
                                     (4, '"Consumer prices"'), (5, '"Naira per US dollar"')])),
    ("sg Sub", R, "", _switch(SG, [(1, '"vs " & py & ", in 2024 prices"'), (2, 'y & " vs 2021"'),
                                   (3, f'{_k("[r Ticket Real 2021]")} & " → " & {_k("[r Ticket Real CY]")}'),
                                   (4, 'y & " vs 2021"'), (5, 'y & " vs 2021 average"')])),
    ("sg Val", R, "", _switch(SG, [(1, _fmt_signed("[t Real YoY]", "+0.0%;-0.0%")), (2, _x("[m Volume]")),
                                   (3, _fmt_signed("[m Real Ticket] - 1", "+0%;-0%")), (4, _x("[m Prices]")), (5, _x("[m FX]"))])),
    ("sg Tone", R, "", _switch(SG, [(1, _up("[t Real YoY] >= 0")), (2, _up("[m Volume] >= 1")), (3, _up("[m Real Ticket] >= 1")),
                                    (4, '"neutral"'), (5, _up("[m FX] > 1", "bad", "good"))])),
    ("sc Title", R, "", _switch(SC, [(1, '"POS share"'), (2, '"Mobile share"'), (3, '"Web share"'), (4, '"Web share"'),
                                     (5, '"ATM real ticket, " & y')])),
    ("sc Sub", R, "", _switch(SC, [(1, _shift_sub("Tx", "POS", "Payments")), (2, _shift_sub("Tx", "MOBILE", "Payments")),
                                   (3, _shift_sub("Tx", "WEB", "Payments")), (4, _shift_sub("Value", "WEB", "Value")),
                                   (5, f'{_k(ATM("PY"))} & " → " & {_k(ATM("CY"))} & IF ( [Sel Year] = 2025, ", flagged", ", vs " & py )')])),
    ("sc Val", R, "", _switch(SC, [(1, _shift_val("Tx", "POS")), (2, _shift_val("Tx", "MOBILE")), (3, _shift_val("Tx", "WEB")),
                                   (4, _shift_val("Value", "WEB")), (5, _fmt_signed(f'DIVIDE ( {ATM("CY")}, {ATM("PY")} ) - 1', "+0%;-0%"))])),
    ("sc Tone", R, "", _switch(SC, [(1, _up(f'{_sh("Tx", "CY", "POS")} >= {_sh("Tx", "2021", "POS")}')),
                                    (2, _up(f'{_sh("Tx", "CY", "MOBILE")} >= {_sh("Tx", "2021", "MOBILE")}')),
                                    (3, '"neutral"'), (4, '"neutral"'), (5, '"neutral"')])),
]

LIST_COLS = [("k", "int64"), ("icon", "string"), ("tint", "string")]
CALC_TABLES = {  # name: (columns, rows, hidden)
    "Report Year": ([("Year", "int64")], [_row(Year=y) for y in (2022, 2023, 2024, 2025)], False),
    "signals_growth": (LIST_COLS, [_row(k=k, icon=_s(i), tint=_s(t)) for k, i, t in
                                   [(1, "down", "red"), (2, "swap", "teal"), (3, "receipt", "purple"), (4, "percent", "amber"), (5, "dollar", "blue")]], True),
    "signals_channels": (LIST_COLS, [_row(k=k, icon=_s(i), tint=_s(t)) for k, i, t in
                                     [(1, "card", "teal"), (2, "phone", "blue"), (3, "globe", "teal"), (4, "pie", "purple"), (5, "cash", "amber")]], True),
    "multiplier_chain": ([("k", "int64"), ("step", "string"), ("kind", "string")], [
        _row(k=k, step=_s(step), kind=_s(kind)) for k, step, kind in
        [(1, "Number of payments", "up"), (2, "Real size of a payment", "up"), (3, "Prices (CPI)", "up"), (4, "Naira per US dollar", "fx")]], True),
}


def calc_table_tmdl(name: str) -> str:
    cols, rows, hidden = CALC_TABLES[name]
    lines = [f"table {q(name)}"] + (["\tisHidden"] if hidden else []) + [f"\tlineageTag: {uid('table', name)}", ""]
    for c, kind in cols:
        lines += [f"\tcolumn {c}", f"\t\tdataType: {kind}"] + (["\t\tformatString: 0"] if kind == "int64" else []) + [
                  f"\t\tlineageTag: {uid('column', name, c)}", "\t\tsummarizeBy: none",
                  "\t\tisNameInferred", f"\t\tsourceColumn: [{c}]", "", "\t\tannotation SummarizationSetBy = Automatic", ""]
    expr = ["UNION ("] + [f"    {r}" + ("," if i < len(rows) - 1 else "") for i, r in enumerate(rows)] + [")"]
    lines += [f"\tpartition {q(name)} = calculated", "\t\tmode: import", "\t\tsource ="] + ["\t\t\t\t" + x for x in expr]
    lines += [""]
    return "\n".join(lines)


def measures_tmdl() -> str:
    lines = ["table _Measures", f"\tlineageTag: {uid('table', 'Measures')}", ""]
    for name, folder, fmt, expr in MEASURES:
        ex = expr.split("\n")
        if len(ex) == 1:
            lines.append(f"\tmeasure {q(name)} = {ex[0]}")
        else:
            lines.append(f"\tmeasure {q(name)} =")
            lines += ["\t\t\t" + x for x in ex]
        if fmt:
            lines.append(f"\t\tformatString: {fmt}")
        lines.append(f"\t\tdisplayFolder: {folder}")
        lines.append(f"\t\tlineageTag: {uid('measure', name)}")
        lines.append("")
    lines += ["\tcolumn Dummy", "\t\tdataType: string", "\t\tisHidden", f"\t\tlineageTag: {uid('column', 'Measures', 'Dummy')}",
              "\t\tsummarizeBy: none", "\t\tsourceColumn: Dummy", "",
              "\t\tannotation SummarizationSetBy = Automatic", "",
              "\tpartition _Measures = m", "\t\tmode: import", "\t\tsource =",
              "\t\t\t\tlet", "\t\t\t\t    Source = #table(type table [Dummy = text], {})", "\t\t\t\tin", "\t\t\t\t    Source",
              "", "\tannotation PBI_ResultType = Table", ""]
    return "\n".join(lines)


def write_model(root: Path, csv_folder: str) -> None:
    sm = root / f"{NAME}.SemanticModel"
    d = sm / "definition"
    (d / "tables").mkdir(parents=True)
    (sm / "definition.pbism").write_text(json.dumps({
        "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/semanticModel/definitionProperties/1.0.0/schema.json",
        "version": "4.2", "settings": {}}, indent=2) + "\n", encoding="utf-8")
    (d / "database.tmdl").write_text("database\n\tcompatibilityLevel: 1600\n\n", encoding="utf-8")
    all_tables = TABLES + list(CALC_TABLES) + ["_Measures"]
    order = json.dumps(["CsvFolder"] + TABLES + ["_Measures"])
    model = ["model Model", "\tculture: en-US", "\tdefaultPowerBIDataSourceVersion: powerBI_V3",
             "\tdiscourageImplicitMeasures", "\tsourceQueryCulture: en-US", "\tdataAccessOptions",
             "\t\tlegacyRedirects", "\t\treturnErrorValuesAsNull", "",
             f"annotation PBI_QueryOrder = {order}", "",
             "annotation __PBI_TimeIntelligenceEnabled = 0", "",
             'annotation PBI_ProTooling = ["DevMode"]', ""]
    model += [f"ref table {q(t)}" for t in all_tables] + [""]
    (d / "model.tmdl").write_text("\n".join(model), encoding="utf-8")
    (d / "expressions.tmdl").write_text(
        f'expression CsvFolder = "{csv_folder}" meta [IsParameterQuery = true, Type = "Text", IsParameterQueryRequired = true]\n'
        f"\tlineageTag: {uid('expr', 'CsvFolder')}\n\n"
        "\tannotation PBI_ResultType = Text\n\n", encoding="utf-8")
    rel = []
    for mt, mc, ot, oc in RELATIONSHIPS:
        rel += [f"relationship {uid('rel', mt, mc, ot, oc)}", f"\tfromColumn: {mt}.{mc}", f"\ttoColumn: {ot}.{oc}", ""]
    (d / "relationships.tmdl").write_text("\n".join(rel), encoding="utf-8")
    for t in TABLES:
        (d / "tables" / f"{t}.tmdl").write_text(table_tmdl(t), encoding="utf-8")
    for t in CALC_TABLES:
        (d / "tables" / f"{t}.tmdl").write_text(calc_table_tmdl(t), encoding="utf-8")
    (d / "tables" / "_Measures.tmdl").write_text(measures_tmdl(), encoding="utf-8")


# --------------------------------------------------------------------------------------------- report
# Two pages, drawn as a designed background (powerbi/design/bg_*.png, rendered from the same HTML as the mockup)
# with transparent Deneb visuals placed in its card slots. Specs live in deneb_v3.py.
import sys  # noqa: E402

sys.path.insert(0, str(HERE))
import deneb_v3 as DV  # noqa: E402

SCHEMA = "https://developer.microsoft.com/json-schemas/fabric/item/report/definition"
VC_SCHEMA = f"{SCHEMA}/visualContainer/2.4.0/schema.json"
PAGE_W, PAGE_H = 1440, 960
DESIGN = HERE / "design"
DENEB = "deneb7E15AEF80B9E4D4F8E12924291ECE89A"
GITHUB = "https://github.com/theolumayowa10/nigeria-payments-fx-warehouse"


def lit(v):
    if isinstance(v, bool):
        s = "true" if v else "false"
    elif isinstance(v, (int, float)):
        s = f"{v}D"
    else:
        s = "'" + str(v).replace("'", "''") + "'"
    return {"expr": {"Literal": {"Value": s}}}


def col(table, column):
    return {"Column": {"Expression": {"SourceRef": {"Entity": table}}, "Property": column}}


def meas(table, name):
    return {"Measure": {"Expression": {"SourceRef": {"Entity": table}}, "Property": name}}


def C(table, column, display):
    return {"field": col(table, column), "queryRef": f"{table}.{column}", "nativeQueryRef": display, "displayName": display}


def M(name, display):
    return {"field": meas("_Measures", name), "queryRef": f"_Measures.{name}", "nativeQueryRef": display, "displayName": display}


MONTH, CHAN = C("dim_date", "month_start", "month"), C("dim_channel", "channel_code", "channel")
Y = M("Sel Year", "y")
LIST = ["k", "icon", "tint"]
TXT = ["Title", "Sub", "Val", "Tone"]
FIELDS = {
    "k10": [M("t Nominal CY tn", "v"), M("t Nominal YoY", "d"), Y],
    "k11": [M("t Real CY tn", "v"), M("t Real YoY", "d"), Y],
    "k12": [M("t USD CY bn", "v"), M("t USD YoY", "d"), Y],
    "k13": [M("t Tx CY bn", "v"), M("t Tx YoY", "d"), Y],
    "k14": [M("t Ticket CY k", "v"), M("t Ticket YoY", "d"), Y],
    "a1": [MONTH, M("r Nominal tn", "nominal"), M("r Real tn", "real"), M("t Nominal CY tn", "hv"), M("t Nominal YoY", "hd"), Y],
    "b1": [CHAN, M("t Nominal CY tn", "v"), M("t Nominal PY tn", "p"), Y],
    "c1": [C("signals_growth", c, c) for c in LIST] + [M(f"sg {t}", t.lower()) for t in TXT],
    "d1": [C("multiplier_chain", c, c) for c in ["k", "step", "kind"]] + [M("c Mult", "mult"), M("m Nominal", "n"), M("m Real", "r"), M("m USD", "u"), Y],
    "e1": [CHAN, M("t Nominal CY tn", "v"), M("r Share Value CY", "share"), M("t Tx CY bn", "n"), M("t Nominal YoY", "yoy"), M("t Ticket CY k", "tk"), Y],
    "f1": [C("dim_date", "period_month", "m"), M("r Real Growth LY", "g"), M("r Real tn", "r"), M("r Real LY tn", "rl"), M("t Real YoY", "hv"), Y],
    "k20": [M("t Web Share Value", "v"), M("t Web Share Value Chg", "d"), Y],
    "k21": [M("t POS Mobile Share Tx", "v"), M("t POS Mobile Share Tx Chg", "d"), Y],
    "k22": [M("t POS Tx bn", "v"), M("t POS Tx YoY", "d"), Y],
    "k23": [M("t Mobile Tx bn", "v"), M("t Mobile Tx YoY", "d"), Y],
    "k24": [M("t FX CY", "v"), M("t FX YoY", "d"), Y],
    "a2": [MONTH, CHAN, M("Core Transactions", "n"), Y],
    "b2": [CHAN, M("t Tx CY bn", "v"), M("t Tx PY bn", "p"), Y],
    "c2": [C("signals_channels", c, c) for c in LIST] + [M(f"sc {t}", t.lower()) for t in TXT],
    "d2": [C("dim_date", "year", "year"), CHAN, M("r Ticket k", "t"), Y],
    "e2": [MONTH, M("r CPI", "cpi"), M("t CPI Dec CY", "hv"), M("t CPI YoY", "hd"), Y],
    "f2": [MONTH, M("r FX", "fx"), M("t FX CY", "hv"), M("t FX YoY", "hd"), Y],
}
PAGES = [("growth", "Growth", "pg1", "bg_growth"), ("channels", "Channels", "pg2", "bg_channels")]
OFF = [{"properties": {"show": lit(False)}}]
REPORTS = {"blue": NAME + "Blue"}
OUTSPACE = {"blue": "#E3EFFC"}


def deneb_visual(slot, specs):
    spec = json.loads(json.dumps(specs[slot]))
    spec = {"$schema": "https://vega.github.io/schema/vega-lite/v5.json", "data": {"name": "dataset"},
            "autosize": {"type": "fit", "contains": "padding"}, **spec}
    return {
        "visualType": DENEB,
        "query": {"queryState": {"dataset": {"projections": FIELDS[slot]}}},
        "objects": {"vega": [{"properties": {
            "provider": lit("vegaLite"), "jsonSpec": lit(json.dumps(spec, ensure_ascii=False, indent=1)),
            "jsonConfig": lit(json.dumps(DV.CONFIG, ensure_ascii=False, indent=1)), "renderMode": lit("svg"),
            "enableTooltips": lit(True), "enableContextMenu": lit(True), "enableSelection": lit(False), "enableHighlight": lit(False)}}]},
        "visualContainerObjects": {"background": OFF, "border": OFF, "title": OFF, "dropShadow": OFF, "visualHeader": OFF,
                                   "padding": [{"properties": {k: lit(0) for k in ("top", "bottom", "left", "right")}}]},
        "drillFilterOtherVisuals": True,
    }


def _solid(c):
    return {"solid": {"color": lit(c)}}


def _in_filter(entity, column, literal):
    return {"Version": 2, "From": [{"Name": "t", "Entity": entity, "Type": 0}],
            "Where": [{"Condition": {"In": {"Expressions": [{"Column": {"Expression": {"SourceRef": {"Source": "t"}}, "Property": column}}],
                                            "Values": [[{"Literal": {"Value": literal}}]]}}}]}


# Three native slicers sit in the header panels drawn on the background. They are real filters:
#   Year in focus  -> 'Report Year'[Year], a disconnected table read by [Sel Year]; every card, list and header follows it
#   Channels       -> dim_channel[channel_code] (core channels only); filters every visual, single-channel cards keep their channel
#   Trend window   -> dim_date[month_start] between two dates; zooms the monthly charts, cards stay on full years
SLICERS = {
    "s_year": ("Report Year", "Year", "Dropdown", None, True),
    "s_chan": ("dim_channel", "channel_code", "Dropdown", ("dim_channel", "in_core_total", "1L"), False),
    "s_months": ("dim_date", "month_start", "Between", ("dim_date", "is_core_window", "1L"), False),
}


def slicer_visual(slot):
    entity, column, mode, vfilter, single = SLICERS[slot]
    objects = {
        "data": [{"properties": {"mode": lit(mode)}}],
        "header": OFF,
        "items": [{"properties": {"fontColor": _solid(DV.INK), "textSize": lit(10), "fontFamily": lit("'Segoe UI'"),
                                  "background": _solid("#FFFFFF"), "outline": lit("None")}}],
        "date": [{"properties": {"fontColor": _solid(DV.INK), "textSize": lit(9), "fontFamily": lit("'Segoe UI'"), "background": _solid("#FFFFFF")}}],
        "slider": [{"properties": {"show": lit(True), "color": _solid(DV.PRIMARY)}}],
        "selection": [{"properties": {"strictSingleSelect": lit(single), "singleSelect": lit(single), "selectAllCheckboxEnabled": lit(not single)}}],
    }
    if single:  # default selection: the latest full year
        objects["general"] = [{"properties": {"filter": {"filter": _in_filter(entity, column, "2025L")}}}]
    v = {
        "visualType": "slicer",
        "query": {"queryState": {"Values": {"projections": [
            {"field": col(entity, column), "queryRef": f"{entity}.{column}", "nativeQueryRef": column, "active": True}]}}},
        "objects": objects,
        "visualContainerObjects": {"background": OFF, "border": OFF, "title": OFF, "dropShadow": OFF, "visualHeader": OFF,
                                   "padding": [{"properties": {k: lit(0) for k in ("top", "bottom", "left", "right")}}]},
        "syncGroup": {"groupName": slot, "fieldChanges": True, "filterChanges": True},
        "drillFilterOtherVisuals": True,
    }
    if vfilter:
        e, c, val = vfilter
        v["_filter"] = {"filters": [{"name": vid("filter", slot), "field": col(e, c), "type": "Categorical",
                                     "filter": _in_filter(e, c, val), "howCreated": "User"}]}
    return v


def button(link):
    return {
        "visualType": "actionButton",
        "objects": {"icon": [{"properties": {"shapeType": lit("blank")}}], "outline": OFF, "text": OFF,
                    "fill": [{"properties": {"show": lit(True), "fillColor": _solid("#FFFFFF"), "transparency": lit(100)}}]},
        "visualContainerObjects": {"visualLink": [{"properties": {"show": lit(True), **link}}], "title": OFF, "background": OFF,
                                   "border": OFF, "dropShadow": OFF, "visualHeader": OFF},
        "drillFilterOtherVisuals": True,
    }


# Power BI's own fonts, as Desktop writes them when you pick one in the font menu.
PBI_FONT = {"regular": "'Segoe UI', wf_segoe-ui_normal, helvetica, arial, sans-serif",
            "semibold": "'Segoe UI Semibold', wf_segoe-ui_semibold, helvetica, arial, sans-serif"}


def textbox_visual(t):
    """A native text box for one piece of page text measured from the design (see design/render_design.js)."""
    size = max(8, round(t["size"] * 0.75 * 2) / 2)   # CSS px -> pt; 8pt is the smallest size worth reading
    style = {"fontFamily": PBI_FONT["semibold" if t["weight"] >= 600 else "regular"], "fontSize": f"{size:g}pt", "color": t["color"]}
    return {
        "visualType": "textbox",
        "objects": {"general": [{"properties": {"paragraphs": [
            {"textRuns": [{"value": t["text"], "textStyle": style}], "horizontalTextAlignment": t["align"]}]}}]},
        "visualContainerObjects": {"background": OFF, "border": OFF, "title": OFF, "dropShadow": OFF, "visualHeader": OFF,
                                   "padding": [{"properties": {k: lit(0) for k in ("top", "bottom", "left", "right")}}]},
        "drillFilterOtherVisuals": True,
    }


def textbox_box(t):
    """Box for a text box: a little wider and taller than the measured text, since Segoe UI sets wider than the
    browser font the design is measured in, and a text box adds line spacing."""
    x, y, w, h = t["box"]
    if t["align"] == "center":
        return [x, y + (h - t["size"] * 1.5) / 2, w, round(t["size"] * 1.5 + 2, 1)]
    lines = t["lines"]
    return [round(x - 1, 1), round(y - t["size"] * 0.2, 1), round(w + (8 if lines > 1 else 24), 1), round(lines * t["size"] * 1.4 + 4, 1)]


def page_visuals(key, slot_page, layout, specs):
    out = []

    def add(name, box, visual):
        x, y, w, h = box
        filt = visual.pop("_filter", None)
        v = {"$schema": VC_SCHEMA, "name": vid(key, name),
             "position": {"x": x, "y": y, "z": len(out) * 1000, "width": w, "height": h, "tabOrder": len(out) * 1000},
             "visual": visual}
        if filt:
            v["filterConfig"] = filt
        out.append(v)

    for slot, box in layout[slot_page].items():
        if slot in FIELDS:
            add(slot, box, deneb_visual(slot, specs))
        elif slot in SLICERS:
            add(slot, box, slicer_visual(slot))
    for i, t in enumerate(layout[slot_page].get("texts", [])):
        add(f"text{i}", textbox_box(t), textbox_visual(t))
    for i, (pkey, _, _, _) in enumerate(PAGES):
        add(f"nav{i}", layout[slot_page][f"nav{i}"], button({"type": lit("PageNavigation"), "navigationSection": lit(vid("page", pkey + "-v3"))}))
    add("github", layout[slot_page]["btn"], button({"type": lit("WebUrl"), "webUrl": lit(GITHUB)}))
    return out


def theme_json():
    return {"name": "NGPay", "dataColors": DV.CH_COLOR + [DV.SECOND, DV.BAD, "#17945F"],
            "foreground": DV.INK, "background": "#FFFFFF", "tableAccent": DV.PRIMARY,
            "textClasses": {"callout": {"fontFace": "DIN", "color": DV.INK},
                            "title": {"fontFace": "Segoe UI Semibold", "color": DV.INK},
                            "header": {"fontFace": "Segoe UI Semibold", "color": DV.INK},
                            "label": {"fontFace": "Segoe UI", "color": DV.INK}}}


def write_report(root: Path, theme: str = "blue") -> None:
    DV.set_theme(theme)
    specs = DV.page_specs()
    name = REPORTS[theme]
    suffix = "" if theme == "green" else "_" + theme
    rp = root / f"{name}.Report"
    d = rp / "definition"
    d.mkdir(parents=True)
    (rp / "definition.pbir").write_text(json.dumps({
        "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definitionProperties/2.0.0/schema.json",
        "version": "4.0", "datasetReference": {"byPath": {"path": f"../{NAME}.SemanticModel"}}}, indent=2) + "\n", encoding="utf-8")
    (d / "version.json").write_text(json.dumps({"$schema": f"{SCHEMA}/versionMetadata/1.0.0/schema.json", "version": "2.0.0"},
                                               indent=2) + "\n", encoding="utf-8")
    res = rp / "StaticResources" / "RegisteredResources"
    res.mkdir(parents=True)
    (res / "NGPay.json").write_text(json.dumps(theme_json(), indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    items = [{"name": "NGPay.json", "path": "NGPay.json", "type": "CustomTheme"}]
    for *_, img in PAGES:
        f = f"{img}{suffix}.png"
        shutil.copyfile(DESIGN / f, res / f)
        items.append({"name": f, "path": f, "type": "Image"})
    report = {
        "$schema": f"{SCHEMA}/report/3.0.0/schema.json",
        "themeCollection": {"customTheme": {"name": "NGPay.json",
                                            "reportVersionAtImport": {"visual": "2.4.0", "report": "3.0.0", "page": "2.0.0"},
                                            "type": "RegisteredResources"}},
        "publicCustomVisuals": [DENEB],
        "resourcePackages": [{"name": "RegisteredResources", "type": "RegisteredResources", "items": items}],
        "settings": {"useStylableVisualContainerHeader": True, "defaultDrillFilterOtherVisuals": True,
                     "allowChangeFilterTypes": True, "useEnhancedTooltips": True},
    }
    (d / "report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    layout = json.loads((DESIGN / "layout.json").read_text(encoding="utf-8"))
    pd_ = d / "pages"
    pd_.mkdir()
    names = [vid("page", k + "-v3") for k, *_ in PAGES]
    (pd_ / "pages.json").write_text(json.dumps({"$schema": f"{SCHEMA}/pagesMetadata/1.0.0/schema.json",
                                                "pageOrder": names, "activePageName": names[0]}, indent=2) + "\n", encoding="utf-8")
    for (key, display, slot_page, img), pname in zip(PAGES, names):
        f = f"{img}{suffix}.png"
        pdir = pd_ / pname
        (pdir / "visuals").mkdir(parents=True)
        image = {"image": {"name": lit(f),
                           "url": {"expr": {"ResourcePackageItem": {"PackageName": "RegisteredResources", "PackageType": 1, "ItemName": f}}},
                           "scaling": lit("Fit")}}
        (pdir / "page.json").write_text(json.dumps({
            "$schema": f"{SCHEMA}/page/2.0.0/schema.json", "name": pname, "displayName": display,
            "displayOption": "FitToPage", "height": PAGE_H, "width": PAGE_W,
            "objects": {"background": [{"properties": {"image": image, "transparency": lit(0)}}],
                        "outspace": [{"properties": {"color": _solid(OUTSPACE[theme]), "transparency": lit(0)}}]},
        }, indent=2) + "\n", encoding="utf-8")
        for v in page_visuals(key, slot_page, layout, specs):
            vdir = pdir / "visuals" / v["name"]
            vdir.mkdir()
            (vdir / "visual.json").write_text(json.dumps(v, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    DV.set_theme("green")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--csv-folder", default=r"C:\nigeria-payments-fx-warehouse\exports\powerbi",
                    help="Absolute Windows path of exports/powerbi on the machine that opens the project")
    ap.add_argument("--out", default=str(HERE))
    a = ap.parse_args()
    root = Path(a.out)
    for sub in [f"{NAME}.SemanticModel"] + [f"{n}.Report" for n in REPORTS.values()]:
        shutil.rmtree(root / sub, ignore_errors=True)
    root.mkdir(parents=True, exist_ok=True)
    write_model(root, a.csv_folder)
    for theme, name in REPORTS.items():
        write_report(root, theme)
        (root / f"{name}.pbip").write_text(json.dumps({
            "$schema": "https://developer.microsoft.com/json-schemas/fabric/pbip/pbipProperties/1.0.0/schema.json",
            "version": "1.0", "artifacts": [{"report": {"path": f"{name}.Report"}}],
            "settings": {"enableAutoRecovery": True}}, indent=2) + "\n", encoding="utf-8")
        print(f"wrote {root / (name + '.pbip')}")


if __name__ == "__main__":
    main()
