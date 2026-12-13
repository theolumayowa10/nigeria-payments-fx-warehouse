"""Generate the Power BI Project (PBIP) for the Nigeria Payments & FX warehouse.

Writes NigeriaPaymentsDashboard.pbip, a TMDL semantic model that imports the CSVs in exports/powerbi, and a PBIR report
with two Deneb pages (specs in deneb_v3.py, page design in design/). Standard library only, deterministic output (ids are uuid5 of the object name), so a re-run after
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
for y in (2021, 2024, 2025):
    MEASURES += [
        (f"r Value {y}", R, "#,0", _at(y, "Core Value NGN")),
        (f"r Real {y}", R, "#,0", _at(y, "Core Value Real NGN")),
        (f"r USD {y}", R, "#,0", _at(y, "Core Value USD")),
        (f"r Tx {y}", R, "#,0", _at(y, "Core Transactions")),
        (f"r Share Value {y}", R, "0.0%", f"DIVIDE ( [r Value {y}], CALCULATE ( [r Value {y}], REMOVEFILTERS ( dim_channel ) ) )"),
        (f"r Share Tx {y}", R, "0.0%", f"DIVIDE ( [r Tx {y}], CALCULATE ( [r Tx {y}], REMOVEFILTERS ( dim_channel ) ) )"),
        (f"r Ticket Real {y}", R, "#,0", f"DIVIDE ( [r Real {y}], [r Tx {y}] )"),
    ]
WINDOW = "MAX ( dim_date[is_core_window] ) = 1"
CH = lambda *c: "dim_channel[channel_code] = \"" + c[0] + "\"" if len(c) == 1 else "dim_channel[channel_code] IN { " + ", ".join(f'"{x}"' for x in c) + " }"
MEASURES += [
    ("t Nominal 2025 tn", R, "#,0.0", "DIVIDE ( [r Value 2025], 1E12 )"),
    ("t Nominal YoY", R, "0.0%", _yoy("[r Value 2025]", "[r Value 2024]")),
    ("t Real 2025 tn", R, "#,0.0", "DIVIDE ( [r Real 2025], 1E12 )"),
    ("t Real YoY", R, "0.0%", _yoy("[r Real 2025]", "[r Real 2024]")),
    ("t USD 2025 bn", R, "#,0.0", "DIVIDE ( [r USD 2025], 1E9 )"),
    ("t USD YoY", R, "0.0%", _yoy("[r USD 2025]", "[r USD 2024]")),
    ("t Tx 2025 bn", R, "#,0.0", "DIVIDE ( [r Tx 2025], 1E9 )"),
    ("t Tx YoY", R, "0.0%", _yoy("[r Tx 2025]", "[r Tx 2024]")),
    ("t Ticket 2025 k", R, "#,0.0", "DIVIDE ( [r Ticket Real 2025], 1E3 )"),
    ("t Ticket YoY", R, "0.0%", _yoy("[r Ticket Real 2025]", "[r Ticket Real 2024]")),
    ("t Web Share Value", R, "0.0%", f"CALCULATE ( [r Share Value 2025], {CH('WEB')} )"),
    ("t Web Share Value Chg", R, "0.0%", f"[t Web Share Value] - CALCULATE ( [r Share Value 2024], {CH('WEB')} )"),
    ("t POS Mobile Share Tx", R, "0.0%", f"CALCULATE ( [r Share Tx 2025], {CH('POS', 'MOBILE')} )"),
    ("t POS Mobile Share Tx Chg", R, "0.0%", f"[t POS Mobile Share Tx] - CALCULATE ( [r Share Tx 2024], {CH('POS', 'MOBILE')} )"),
    ("t POS Tx bn", R, "#,0.0", f"CALCULATE ( [t Tx 2025 bn], {CH('POS')} )"),
    ("t POS Tx YoY", R, "0.0%", f"CALCULATE ( [t Tx YoY], {CH('POS')} )"),
    ("t Mobile Tx bn", R, "#,0.0", f"CALCULATE ( [t Tx 2025 bn], {CH('MOBILE')} )"),
    ("t Mobile Tx YoY", R, "0.0%", f"CALCULATE ( [t Tx YoY], {CH('MOBILE')} )"),
    ("t FX 2025", R, "#,0", _at(2025, "NGN per USD (avg)")),
    ("t FX YoY", R, "0.0%", _yoy("[t FX 2025]", _at(2024, "NGN per USD (avg)"))),
    ("t CPI Dec 2025", R, "#,0.0", "CALCULATE ( [CPI Headline (2024=100)], REMOVEFILTERS ( dim_date ), dim_date[date_key] = 202512 )"),
    ("t CPI YoY", R, "0.0%", _yoy("[t CPI Dec 2025]", "CALCULATE ( [CPI Headline (2024=100)], REMOVEFILTERS ( dim_date ), dim_date[date_key] = 202412 )")),
    ("r Real Growth LY", R, "0.0%", """VAR mi = MAX ( dim_date[month_index] )
VAR cur = [Core Value Real NGN]
VAR ly = CALCULATE ( [Value Real NGN 2024], REMOVEFILTERS ( dim_date ), dim_date[month_index] = mi - 12, dim_channel[in_core_total] = 1 )
RETURN
    IF ( MAX ( dim_date[year] ) >= 2023 && NOT ISBLANK ( cur ) && NOT ISBLANK ( ly ), DIVIDE ( cur, ly ) - 1 )"""),
    ("r Ticket k", R, "#,0.0", "DIVIDE ( [Core Avg Ticket Real NGN], 1E3 )"),
    ("r CPI", R, "#,0.0", f"IF ( {WINDOW}, [CPI Headline (2024=100)] )"),
    ("r FX", R, "#,0", f"IF ( {WINDOW}, [NGN per USD (avg)] )"),
]


# ------------------------------------------------------------------ small calculated tables for the list cards
def _fmt_signed(e, pattern):
    return f'SUBSTITUTE ( FORMAT ( {e}, "{pattern}" ), "-", "−" )'


def _x(e):
    return f'FORMAT ( {e}, "0.00" ) & "x"'


def _lk(c):
    return f'LOOKUPVALUE ( decomposition_total[{c}], decomposition_total[period], "2025 vs 2021" )'


def _row(**kv):
    parts = []
    for k, v in kv.items():
        parts.append(f'"{k}", {v}')
    return "ROW ( " + ", ".join(parts) + " )"


def _s(t):
    return '"' + t.replace('"', '""') + '"'


def _share(kind, y, ch):
    return f"CALCULATE ( [r Share {kind} {y}], {CH(ch)} )"


def _shift(kind, ch, label, title, icon, tint, tone, k):
    a, b = _share(kind, 2021, ch), _share(kind, 2025, ch)
    return _row(k=k, icon=_s(icon), tint=_s(tint), title=_s(title),
                sub=f'{_s(label + ": ")} & FORMAT ( {a}, "0.0%" ) & " → " & FORMAT ( {b}, "0.0%" )',
                val=_fmt_signed(f"( {b} - {a} ) * 100", "+0.0;-0.0") + ' & " pp"', tone=_s(tone))


def _tick(y, ch=None):
    m = f"[r Ticket Real {y}]"
    return f"CALCULATE ( {m}, {CH(ch)} )" if ch else m


CALC_TABLES = {
    "signals_growth": ([("k", "int64"), ("icon", "string"), ("tint", "string"), ("title", "string"), ("sub", "string"), ("val", "string"), ("tone", "string")], [
        _row(k=1, icon=_s("down"), tint=_s("red"), title=_s("Real value, 2025"), sub=_s("vs 2024, in 2024 prices"),
             val=_fmt_signed("[t Real YoY]", "+0.0%;-0.0%"), tone=_s("bad")),
        _row(k=2, icon=_s("swap"), tint=_s("teal"), title=_s("Number of payments"), sub=_s("2025 vs 2021"),
             val=_x("DIVIDE ( [r Tx 2025], [r Tx 2021] )"), tone=_s("good")),
        _row(k=3, icon=_s("receipt"), tint=_s("purple"), title=_s("Real size of a payment"),
             sub=f'"₦" & FORMAT ( {_tick(2021)} / 1E3, "0.0" ) & "k → ₦" & FORMAT ( {_tick(2025)} / 1E3, "0.0" ) & "k"',
             val=_fmt_signed(f"DIVIDE ( {_tick(2025)}, {_tick(2021)} ) - 1", "+0%;-0%"), tone=_s("bad")),
        _row(k=4, icon=_s("percent"), tint=_s("amber"), title=_s("Consumer prices"), sub=_s("2025 vs 2021"),
             val=_x(_lk("inflation_mult")), tone=_s("neutral")),
        _row(k=5, icon=_s("dollar"), tint=_s("blue"), title=_s("Naira per US dollar"), sub=_s("2025 vs 2021 average"),
             val=_x(_lk("fx_mult")), tone=_s("bad")),
    ]),
    "signals_channels": ([("k", "int64"), ("icon", "string"), ("tint", "string"), ("title", "string"), ("sub", "string"), ("val", "string"), ("tone", "string")], [
        _shift("Tx", "POS", "Payments", "POS share", "card", "teal", "good", 1),
        _shift("Tx", "MOBILE", "Payments", "Mobile share", "phone", "blue", "good", 2),
        _shift("Tx", "WEB", "Payments", "Web share", "globe", "teal", "neutral", 3),
        _shift("Value", "WEB", "Value", "Web share", "pie", "purple", "neutral", 4),
        _row(k=5, icon=_s("cash"), tint=_s("amber"), title=_s("ATM real ticket, 2025"),
             sub=f'"₦" & FORMAT ( {_tick(2024, "ATM")} / 1E3, "0.0" ) & "k → ₦" & FORMAT ( {_tick(2025, "ATM")} / 1E3, "0.0" ) & "k, flagged"',
             val=_fmt_signed(f'DIVIDE ( {_tick(2025, "ATM")}, {_tick(2024, "ATM")} ) - 1', "+0%;-0%"), tone=_s("neutral")),
    ]),
    "multiplier_chain": ([("k", "int64"), ("step", "string"), ("mult", "double"), ("kind", "string"), ("n", "double"), ("r", "double"), ("u", "double")], [
        _row(k=k, step=_s(step), mult=_lk(c), kind=_s(kind), n=_lk("nominal_mult"), r=_lk("real_mult"), u=_lk("usd_mult"))
        for k, step, c, kind in [(1, "Number of payments", "volume_mult", "up"), (2, "Real size of a payment", "real_ticket_mult", "down"),
                                 (3, "Prices (CPI)", "inflation_mult", "up"), (4, "Naira per US dollar", "fx_mult", "fx")]
    ]),
}


def calc_table_tmdl(name: str) -> str:
    cols, rows = CALC_TABLES[name]
    lines = [f"table {name}", "\tisHidden", f"\tlineageTag: {uid('table', name)}", ""]
    for c, kind in cols:
        lines += [f"\tcolumn {c}", f"\t\tdataType: {kind}", f"\t\tlineageTag: {uid('column', name, c)}", "\t\tsummarizeBy: none",
                  "\t\tisNameInferred", f"\t\tsourceColumn: [{c}]", "", "\t\tannotation SummarizationSetBy = Automatic", ""]
    expr = ["UNION ("] + [f"    {r}" + ("," if i < len(rows) - 1 else "") for i, r in enumerate(rows)] + [")"]
    lines += [f"\tpartition {name} = calculated", "\t\tmode: import", "\t\tsource ="] + ["\t\t\t\t" + x for x in expr]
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
    model += [f"ref table {t}" for t in all_tables] + [""]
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
LIST = ["k", "icon", "tint", "title", "sub", "val", "tone"]
FIELDS = {
    "k10": [M("t Nominal 2025 tn", "v"), M("t Nominal YoY", "d")],
    "k11": [M("t Real 2025 tn", "v"), M("t Real YoY", "d")],
    "k12": [M("t USD 2025 bn", "v"), M("t USD YoY", "d")],
    "k13": [M("t Tx 2025 bn", "v"), M("t Tx YoY", "d")],
    "k14": [M("t Ticket 2025 k", "v"), M("t Ticket YoY", "d")],
    "a1": [MONTH, M("r Nominal tn", "nominal"), M("r Real tn", "real"), M("t Nominal 2025 tn", "hv"), M("t Nominal YoY", "hd")],
    "b1": [CHAN, M("t Nominal 2025 tn", "v")],
    "c1": [C("signals_growth", c, c) for c in LIST],
    "d1": [C("multiplier_chain", c, c) for c in ["k", "step", "mult", "kind", "n", "r", "u"]],
    "e1": [CHAN, M("t Nominal 2025 tn", "v"), M("r Share Value 2025", "share"), M("t Tx 2025 bn", "n"), M("t Nominal YoY", "yoy")],
    "f1": [C("dim_date", "period_month", "m"), M("r Real Growth LY", "g"), M("t Real YoY", "hv")],
    "k20": [M("t Web Share Value", "v"), M("t Web Share Value Chg", "d")],
    "k21": [M("t POS Mobile Share Tx", "v"), M("t POS Mobile Share Tx Chg", "d")],
    "k22": [M("t POS Tx bn", "v"), M("t POS Tx YoY", "d")],
    "k23": [M("t Mobile Tx bn", "v"), M("t Mobile Tx YoY", "d")],
    "k24": [M("t FX 2025", "v"), M("t FX YoY", "d")],
    "a2": [MONTH, CHAN, M("Core Transactions", "n"), M("t POS Mobile Share Tx", "hv"), M("t POS Mobile Share Tx Chg", "hd")],
    "b2": [CHAN, M("t Tx 2025 bn", "v")],
    "c2": [C("signals_channels", c, c) for c in LIST],
    "d2": [C("dim_date", "year", "year"), CHAN, M("r Ticket k", "t")],
    "e2": [MONTH, M("r CPI", "cpi"), M("t CPI Dec 2025", "hv"), M("t CPI YoY", "hd")],
    "f2": [MONTH, M("r FX", "fx"), M("t FX 2025", "hv"), M("t FX YoY", "hd")],
}
PAGES = [("growth", "Growth", "pg1", "bg_growth.png"), ("channels", "Channels", "pg2", "bg_channels.png")]
OFF = [{"properties": {"show": lit(False)}}]


def deneb_visual(slot):
    spec = json.loads(json.dumps(DV.page_specs()[slot]))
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


def button(link):
    return {
        "visualType": "actionButton",
        "objects": {"icon": [{"properties": {"shapeType": lit("blank")}}], "outline": OFF, "text": OFF,
                    "fill": [{"properties": {"show": lit(True), "fillColor": {"solid": {"color": lit("#FFFFFF")}}, "transparency": lit(100)}}]},
        "visualContainerObjects": {"visualLink": [{"properties": {"show": lit(True), **link}}], "title": OFF, "background": OFF,
                                   "border": OFF, "dropShadow": OFF, "visualHeader": OFF},
        "drillFilterOtherVisuals": True,
    }


def page_visuals(key, slot_page, layout):
    out = []

    def add(name, box, visual):
        x, y, w, h = box
        out.append({"$schema": VC_SCHEMA, "name": vid(key, name),
                    "position": {"x": x, "y": y, "z": len(out) * 1000, "width": w, "height": h, "tabOrder": len(out) * 1000},
                    "visual": visual})

    for slot, box in layout[slot_page].items():
        if slot in FIELDS:
            add(slot, box, deneb_visual(slot))
    for i, (pkey, _, _, _) in enumerate(PAGES):
        add(f"nav{i}", layout[slot_page][f"nav{i}"], button({"type": lit("PageNavigation"), "navigationSection": lit(vid("page", pkey + "-v3"))}))
    add("github", layout[slot_page]["btn"], button({"type": lit("WebUrl"), "webUrl": lit(GITHUB)}))
    return out


THEME = {
    "name": "NGPay",
    "dataColors": DV.CH_COLOR + ["#5B7FE8", "#E04F5F", "#17945F"],
    "foreground": DV.INK, "background": "#FFFFFF", "tableAccent": DV.TEAL,
    "textClasses": {"label": {"fontFace": "Segoe UI", "color": DV.INK}},
}


def write_report(root: Path) -> None:
    rp = root / f"{NAME}.Report"
    d = rp / "definition"
    d.mkdir(parents=True)
    (rp / "definition.pbir").write_text(json.dumps({
        "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definitionProperties/2.0.0/schema.json",
        "version": "4.0", "datasetReference": {"byPath": {"path": f"../{NAME}.SemanticModel"}}}, indent=2) + "\n", encoding="utf-8")
    (d / "version.json").write_text(json.dumps({"$schema": f"{SCHEMA}/versionMetadata/1.0.0/schema.json", "version": "2.0.0"},
                                               indent=2) + "\n", encoding="utf-8")
    res = rp / "StaticResources" / "RegisteredResources"
    res.mkdir(parents=True)
    (res / "NGPay.json").write_text(json.dumps(THEME, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    items = [{"name": "NGPay.json", "path": "NGPay.json", "type": "CustomTheme"}]
    for *_, img in PAGES:
        shutil.copyfile(DESIGN / img, res / img)
        items.append({"name": img, "path": img, "type": "Image"})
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
        pdir = pd_ / pname
        (pdir / "visuals").mkdir(parents=True)
        image = {"image": {"name": lit(img),
                           "url": {"expr": {"ResourcePackageItem": {"PackageName": "RegisteredResources", "PackageType": 1, "ItemName": img}}},
                           "scaling": lit("Fit")}}
        (pdir / "page.json").write_text(json.dumps({
            "$schema": f"{SCHEMA}/page/2.0.0/schema.json", "name": pname, "displayName": display,
            "displayOption": "FitToPage", "height": PAGE_H, "width": PAGE_W,
            "objects": {"background": [{"properties": {"image": image, "transparency": lit(0)}}],
                        "outspace": [{"properties": {"color": {"solid": {"color": lit("#D6EBE8")}}, "transparency": lit(0)}}]},
        }, indent=2) + "\n", encoding="utf-8")
        for v in page_visuals(key, slot_page, layout):
            vdir = pdir / "visuals" / v["name"]
            vdir.mkdir()
            (vdir / "visual.json").write_text(json.dumps(v, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--csv-folder", default=r"C:\Users\DELL\Desktop\nigeria-payments-fx-warehouse-main\exports\powerbi",
                    help="Absolute Windows path of exports/powerbi on the machine that opens the project")
    ap.add_argument("--out", default=str(HERE))
    a = ap.parse_args()
    root = Path(a.out)
    for sub in (f"{NAME}.SemanticModel", f"{NAME}.Report"):
        shutil.rmtree(root / sub, ignore_errors=True)
    root.mkdir(parents=True, exist_ok=True)
    write_model(root, a.csv_folder)
    write_report(root)
    (root / f"{NAME}.pbip").write_text(json.dumps({
        "$schema": "https://developer.microsoft.com/json-schemas/fabric/pbip/pbipProperties/1.0.0/schema.json",
        "version": "1.0", "artifacts": [{"report": {"path": f"{NAME}.Report"}}],
        "settings": {"enableAutoRecovery": True}}, indent=2) + "\n", encoding="utf-8")
    print(f"wrote {root / (NAME + '.pbip')}")


if __name__ == "__main__":
    main()
