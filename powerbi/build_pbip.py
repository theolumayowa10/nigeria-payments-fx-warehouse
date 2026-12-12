"""Generate the Power BI Project (PBIP) for the Nigeria Payments & FX warehouse.

Writes NigeriaPaymentsFX.pbip, a TMDL semantic model that imports the CSVs in exports/powerbi, and a PBIR report
with five pages. Standard library only, deterministic output (ids are uuid5 of the object name), so a re-run after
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
NAME = "NigeriaPaymentsFX"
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
    all_tables = TABLES + ["_Measures"]
    order = json.dumps(["CsvFolder"] + all_tables)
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
    (d / "tables" / "Measures.tmdl").write_text(measures_tmdl(), encoding="utf-8")


# --------------------------------------------------------------------------------------------- report
SCHEMA = "https://developer.microsoft.com/json-schemas/fabric/item/report/definition"
VC_SCHEMA = f"{SCHEMA}/visualContainer/2.4.0/schema.json"
PAGE_W, PAGE_H = 1280, 720
INK, MUTED = "#1F2937", "#6B7280"
COLORS = ["#1B6CA8", "#E07A2E", "#2A9D8F", "#8E5EA2", "#C0392B", "#7F8C8D", "#D4A017", "#34495E"]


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


def proj_col(table, column, display=None):
    p = {"field": col(table, column), "queryRef": f"{table}.{column}", "nativeQueryRef": column}
    if display:
        p["displayName"] = display
    return p


def proj_sum(table, column, display=None):
    p = {"field": {"Aggregation": {"Expression": col(table, column), "Function": 0}},
         "queryRef": f"Sum({table}.{column})", "nativeQueryRef": f"Sum of {column}"}
    if display:
        p["displayName"] = display
    return p


def proj_m(name, display=None):
    p = {"field": meas("_Measures", name), "queryRef": f"_Measures.{name}", "nativeQueryRef": name}
    if display:
        p["displayName"] = display
    return p


def container_objects(title=None, subtitle=None):
    o = {}
    if title:
        o["title"] = [{"properties": {"show": lit(True), "text": lit(title), "fontColor": {"solid": {"color": lit(INK)}},
                                      "fontSize": lit(12), "bold": lit(True)}}]
    else:
        o["title"] = [{"properties": {"show": lit(False)}}]
    if subtitle:
        o["subTitle"] = [{"properties": {"show": lit(True), "text": lit(subtitle), "fontColor": {"solid": {"color": lit(MUTED)}}}}]
    o["border"] = [{"properties": {"show": lit(True), "color": {"solid": {"color": lit("#E5E7EB")}}, "radius": lit(6)}}]
    o["padding"] = [{"properties": {"top": lit(8), "bottom": lit(8), "left": lit(10), "right": lit(10)}}]
    return o


class Page:
    def __init__(self, key, display):
        self.key, self.display, self.visuals = key, display, []

    def add(self, name, x, y, w, h, visual):
        self.visuals.append({"$schema": VC_SCHEMA, "name": vid(self.key, name),
                             "position": {"x": x, "y": y, "z": len(self.visuals) * 1000, "width": w, "height": h,
                                          "tabOrder": len(self.visuals) * 1000},
                             "visual": visual})

    def text(self, name, x, y, w, h, runs):
        paragraphs = []
        for text, size, bold, color in runs:
            style = {"fontSize": f"{size}pt", "color": color}
            if bold:
                style["fontWeight"] = "bold"
            paragraphs.append({"textRuns": [{"value": text, "textStyle": style}]})
        self.add(name, x, y, w, h, {"visualType": "textbox",
                                    "objects": {"general": [{"properties": {"paragraphs": paragraphs}}]},
                                    "visualContainerObjects": {"title": [{"properties": {"show": lit(False)}}]},
                                    "drillFilterOtherVisuals": True})

    def header(self, title, question):
        self.text("header", 20, 10, 1240, 70, [(title, 20, True, INK), (question, 11, False, MUTED)])
        self.text("source", 20, 690, 1240, 26, [(SOURCE_NOTE, 8, False, MUTED)])

    def card(self, name, x, y, w, h, measure, label):
        self.add(name, x, y, w, h, {
            "visualType": "card",
            "query": {"queryState": {"Values": {"projections": [proj_m(measure, label)]}}},
            "objects": {"labels": [{"properties": {"labelDisplayUnits": lit(1), "fontSize": lit(20),
                                                   "color": {"solid": {"color": lit(INK)}}}}],
                        "categoryLabels": [{"properties": {"show": lit(True), "fontSize": lit(10)}}]},
            "visualContainerObjects": container_objects(),
            "drillFilterOtherVisuals": True})

    def chart(self, name, x, y, w, h, vtype, roles, title, subtitle=None, sort=None, objects=None):
        query = {"queryState": {r: {"projections": p} for r, p in roles.items()}}
        if sort:
            field, direction = sort
            query["sortDefinition"] = {"sort": [{"field": field, "direction": direction}], "isDefaultSort": True}
        v = {"visualType": vtype, "query": query, "visualContainerObjects": container_objects(title, subtitle),
             "drillFilterOtherVisuals": True}
        if objects:
            v["objects"] = objects
        self.add(name, x, y, w, h, v)


def series_colors(names):
    return [{"properties": {"fill": {"solid": {"color": lit(COLORS[i % len(COLORS)])}}},
             "selector": {"metadata": n}} for i, n in enumerate(names)]


def build_pages() -> list[Page]:
    pages = []

    # 1. Overview
    p = Page("overview", "1 Overview")
    p.header("Did digital payments really grow? Nominal vs real vs USD",
             "Core payments value grew 4.6x in naira from 2021 to 2025, but only 1.9x after inflation and 1.25x in dollars.")
    cards = [("Nominal naira", "Nominal"), ("Real naira (2024 prices)", "Real"), ("US dollars", "USD")]
    for i, (label, b) in enumerate(cards):
        x = 20 + i * 420
        p.text(f"lbl_{b}", x, 86, 400, 30, [(label, 12, True, COLORS[i])])
        p.card(f"c2025_{b}", x, 116, 150, 96, f"Core Value 2025 {b}", "Core Value 2025")
        p.card(f"c2021_{b}", x + 155, 116, 140, 96, f"Core Value 2021 {b}", "Core Value 2021")
        p.card(f"g_{b}", x + 300, 116, 100, 96, f"Growth 2025 vs 2021 {b}", "2025 vs 2021")
    p.chart("index", 20, 224, 600, 456, "clusteredColumnChart",
            {"Category": [proj_col("dim_date", "year")],
             "Y": [proj_m("Index Nominal (2021=100)", "Nominal naira"),
                   proj_m("Index Real (2021=100)", "Real naira (2024 prices)"),
                   proj_m("Index USD (2021=100)", "US dollars")]},
            "Core payments value, index 2021 = 100", "Full years only. The gap between bars is inflation and naira depreciation.",
            sort=(col("dim_date", "year"), "Ascending"),
            objects={"dataPoint": series_colors(["_Measures.Index Nominal (2021=100)", "_Measures.Index Real (2021=100)",
                                                 "_Measures.Index USD (2021=100)"]),
                     "labels": [{"properties": {"show": lit(True)}}],
                     "legend": [{"properties": {"show": lit(True), "position": lit("Top")}}]})
    p.add("basis", 640, 224, 620, 70, {
        "visualType": "slicer",
        "query": {"queryState": {"Values": {"projections": [proj_col("value_basis", "value_basis_label", "Value basis")]}},
                  "sortDefinition": {"sort": [{"field": col("value_basis", "value_basis_label"), "direction": "Ascending"}],
                                     "isDefaultSort": True}},
        "objects": {"data": [{"properties": {"mode": lit("Dropdown")}}],
                    "selection": [{"properties": {"singleSelect": lit(True)}}]},
        "visualContainerObjects": container_objects(),
        "drillFilterOtherVisuals": True})
    p.chart("trend", 640, 300, 620, 380, "lineChart",
            {"Category": [proj_col("dim_date", "month_start", "Month")], "Y": [proj_m("Core Value")]},
            "Core payments value by month (pick a basis above)", "No selection = nominal naira.",
            sort=(col("dim_date", "month_start"), "Ascending"),
            objects={"dataPoint": [{"properties": {"fill": {"solid": {"color": lit(COLORS[0])}}}}]})
    pages.append(p)

    # 2. Channel mix
    p = Page("channels", "2 Channel mix")
    p.header("Where the money moves: channel mix",
             "Web transfers carry about three quarters of core value and half the transactions; POS and mobile have gained transaction share since 2021.")
    p.chart("valmix", 20, 86, 620, 300, "hundredPercentStackedAreaChart",
            {"Category": [proj_col("dim_date", "month_start", "Month")], "Series": [proj_col("dim_channel", "channel_code", "Channel")],
             "Y": [proj_m("Core Value NGN", "Value")]},
            "Share of core value (nominal naira)", sort=(col("dim_date", "month_start"), "Ascending"))
    p.chart("volmix", 650, 86, 610, 300, "hundredPercentStackedAreaChart",
            {"Category": [proj_col("dim_date", "month_start", "Month")], "Series": [proj_col("dim_channel", "channel_code", "Channel")],
             "Y": [proj_m("Core Transactions", "Transactions")]},
            "Share of core transactions", sort=(col("dim_date", "month_start"), "Ascending"))
    p.chart("ticket", 20, 396, 620, 284, "lineChart",
            {"Category": [proj_col("dim_date", "year")], "Series": [proj_col("dim_channel", "channel_code", "Channel")],
             "Y": [proj_m("Core Avg Ticket Real NGN", "Avg ticket (2024 naira)")]},
            "Average ticket by channel, real 2024 naira",
            "Cheque excluded (about N1.2m to N1.7m per cheque would flatten the rest). 2026 is January to March only.",
            sort=(col("dim_date", "year"), "Ascending"))
    p.visuals[-1]["filterConfig"] = {"filters": [{
        "name": vid("channels", "ticket", "nocheque"), "field": col("dim_channel", "channel_code"), "type": "Categorical",
        "filter": {"Version": 2, "From": [{"Name": "d", "Entity": "dim_channel", "Type": 0}],
                   "Where": [{"Condition": {"Not": {"Expression": {"In": {
                       "Expressions": [{"Column": {"Expression": {"SourceRef": {"Source": "d"}}, "Property": "channel_code"}}],
                       "Values": [[{"Literal": {"Value": "'CHEQUE'"}}]]}}}}}]}}]}
    p.chart("chantable", 650, 396, 610, 284, "pivotTable",
            {"Rows": [proj_col("dim_channel", "channel_code", "Channel")], "Columns": [proj_col("dim_date", "year")],
             "Values": [proj_m("Value Share", "Value share")]},
            "Value share by channel and year")
    pages.append(p)

    # 3. Decomposition
    p = Page("decomposition", "3 Decomposition")
    p.header("What drove nominal growth: volume, ticket size, inflation",
             "Exact log split: nominal growth = volume x real ticket x prices. Bars add up to nominal log growth.")
    T = "decomposition_total"
    p.chart("decomp", 20, 86, 620, 330, "barChart",
            {"Category": [proj_col(T, "period", "Period")],
             "Y": [proj_sum(T, "volume_log", "Volume"), proj_sum(T, "real_ticket_log", "Real ticket"),
                   proj_sum(T, "inflation_log", "Inflation")]},
            "Contribution to nominal growth (log points)", "Negative real ticket = average payment got smaller in real terms.",
            sort=(col(T, "period"), "Ascending"),
            objects={"dataPoint": series_colors([f"Sum({T}.volume_log)", f"Sum({T}.real_ticket_log)", f"Sum({T}.inflation_log)"]),
                     "legend": [{"properties": {"show": lit(True), "position": lit("Top")}}]})
    p.chart("usdlens", 650, 86, 610, 330, "barChart",
            {"Category": [proj_col(T, "period", "Period")],
             "Y": [proj_sum(T, "volume_log", "Volume"), proj_sum(T, "usd_ticket_log", "USD ticket")]},
            "USD lens: dollar growth = volume x USD ticket (log points)",
            sort=(col(T, "period"), "Ascending"),
            objects={"dataPoint": series_colors([f"Sum({T}.volume_log)", f"Sum({T}.usd_ticket_log)"]),
                     "legend": [{"properties": {"show": lit(True), "position": lit("Top")}}]})
    p.chart("mults", 20, 426, 820, 254, "tableEx",
            {"Values": [proj_col(T, "period", "Period"), proj_sum(T, "nominal_mult", "Nominal"),
                        proj_sum(T, "volume_mult", "Volume"), proj_sum(T, "real_ticket_mult", "Real ticket"),
                        proj_sum(T, "inflation_mult", "Inflation"), proj_sum(T, "real_mult", "Real value"),
                        proj_sum(T, "fx_mult", "FX (NGN per USD)"), proj_sum(T, "usd_mult", "USD value")]},
            "Growth multipliers (Nominal = Volume x Real ticket x Inflation)", sort=(col(T, "period"), "Ascending"),
            objects={"total": [{"properties": {"totals": lit(False)}}]})
    C = "decomposition_channel_contribution"
    p.chart("chancontrib", 850, 426, 410, 254, "barChart",
            {"Category": [proj_col(C, "period", "Period")], "Series": [proj_col(C, "channel_code", "Channel")],
             "Y": [proj_sum(C, "contribution_to_real_growth", "Contribution to real growth")]},
            "Which channels drove real growth", sort=(col(C, "period"), "Ascending"))
    pages.append(p)

    # 4. Context
    p = Page("context", "4 Inflation and FX")
    p.header("The two deflators: inflation and the naira",
             "Headline CPI rebased to 2024 = 100 (NBS) and the official NGN per USD monthly average (CBN). Shown separately on purpose.")
    p.chart("cpi", 20, 86, 1240, 290, "lineChart",
            {"Category": [proj_col("dim_date", "month_start", "Month")], "Y": [proj_m("CPI Headline (2024=100)")]},
            "Headline CPI (2024 = 100)", sort=(col("dim_date", "month_start"), "Ascending"),
            objects={"dataPoint": [{"properties": {"fill": {"solid": {"color": lit(COLORS[1])}}}}]})
    p.chart("fx", 20, 386, 1240, 294, "lineChart",
            {"Category": [proj_col("dim_date", "month_start", "Month")], "Y": [proj_m("NGN per USD (avg)")]},
            "Naira per US dollar, monthly average (official window)", "June 2023 unification and the 2024 slide drive the USD gap.",
            sort=(col("dim_date", "month_start"), "Ascending"),
            objects={"dataPoint": [{"properties": {"fill": {"solid": {"color": lit(COLORS[2])}}}}]})
    pages.append(p)

    # 5. Data quality
    p = Page("quality", "5 Data quality")
    p.header("Data quality checks behind the numbers",
             "Every check the SQL warehouse runs. Errors block the build; warnings stay visible here instead of being hidden.")
    p.card("fails", 20, 86, 220, 100, "Data Quality Fails", "Checks not passing (warnings)")
    p.chart("dq", 20, 196, 1240, 484, "tableEx",
            {"Values": [proj_col("data_quality", "status", "Status"), proj_col("data_quality", "severity", "Severity"),
                        proj_col("data_quality", "layer", "Layer"), proj_col("data_quality", "check_id", "Check"),
                        proj_col("data_quality", "observed", "Observed"), proj_col("data_quality", "expected", "Expected"),
                        proj_col("data_quality", "detail", "Detail")]},
            "Checks (fails first)", sort=(col("data_quality", "status"), "Ascending"))
    pages.append(p)
    return pages


THEME = {
    "name": "NGPay",
    "dataColors": COLORS,
    "foreground": INK, "background": "#FFFFFF", "tableAccent": COLORS[0],
    "textClasses": {"label": {"fontFace": "Segoe UI", "color": INK}},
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
    theme_dir = rp / "StaticResources" / "RegisteredResources"
    theme_dir.mkdir(parents=True)
    (theme_dir / "NGPay.json").write_text(json.dumps(THEME, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    report = {
        "$schema": f"{SCHEMA}/report/3.0.0/schema.json",
        "themeCollection": {"customTheme": {"name": "NGPay.json",
                                            "reportVersionAtImport": {"visual": "2.4.0", "report": "3.0.0", "page": "2.0.0"},
                                            "type": "RegisteredResources"}},
        "resourcePackages": [{"name": "RegisteredResources", "type": "RegisteredResources",
                              "items": [{"name": "NGPay.json", "path": "NGPay.json", "type": "CustomTheme"}]}],
        "settings": {"useStylableVisualContainerHeader": True, "defaultDrillFilterOtherVisuals": True,
                     "allowChangeFilterTypes": True, "useEnhancedTooltips": True},
    }
    (d / "report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    pages = build_pages()
    pd_ = d / "pages"
    pd_.mkdir()
    (pd_ / "pages.json").write_text(json.dumps({"$schema": f"{SCHEMA}/pagesMetadata/1.0.0/schema.json",
                                                "pageOrder": [vid("page", p.key) for p in pages],
                                                "activePageName": vid("page", pages[0].key)}, indent=2) + "\n", encoding="utf-8")
    for p in pages:
        pname = vid("page", p.key)
        pdir = pd_ / pname
        (pdir / "visuals").mkdir(parents=True)
        (pdir / "page.json").write_text(json.dumps({
            "$schema": f"{SCHEMA}/page/2.0.0/schema.json", "name": pname, "displayName": p.display,
            "displayOption": "FitToPage", "height": PAGE_H, "width": PAGE_W}, indent=2) + "\n", encoding="utf-8")
        for v in p.visuals:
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
