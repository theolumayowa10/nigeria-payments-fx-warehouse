"""Vega-Lite specs for the report (glass layout, green or blue theme). Shared by the HTML mockup and the
Deneb visuals in the PBIP. Every visual draws its own header/legend so it renders the same in Power BI and
in a browser. Positions are in pixels inside the visual.

Interactivity: line and area charts carry a nearest-month hover rule with a tooltip, bars and
table rows highlight on hover and carry tooltips. Labels that name a year read the field `y` (the year picked
in the "Year in focus" slicer), so nothing on the page is hard-coded to 2025."""

FONT = "Segoe UI"   # Power BI's own font; weight 600 is drawn with Segoe UI Semibold
CHANNELS = ["WEB", "MOBILE", "POS", "ATM", "CHEQUE"]
CH_LABEL = {"WEB": "Web transfers", "MOBILE": "Mobile app", "POS": "POS", "ATM": "ATM", "CHEQUE": "Cheque"}
GOOD, BAD = "#12804F", "#C62F3E"

# Each theme names colours by the job they do, so a chart never picks a hex by itself.
THEMES = {
    "green": dict(
        INK="#14302C", MUTED="#76888A", FAINT="#A9B6B7", GRID="#EAF0F0",
        PRIMARY="#0D9488", SECOND="#6383E8",           # nominal series / real series
        BAR_UP="#3FBFB0", BAR_DOWN="#F08A95", ZERO="#B8C7C6", HOVER="#9FBFBB", BAND="rgba(13,148,136,0.06)",
        MULT=("#8FD6CD", "#F3A6AE", "#AFC0F4"), MULT_AXIS="#C9D6D5",
        CPI_C="#9C7DE8", FX_C="#6383E8", ROW_HOVER="#0D9488",
        CARD="#FFFFFF", ACCENT="#D9A13B", ACCENT_TEXT="#B7822A",
        CH_COLOR=["#0D9488", "#6383E8", "#3FBFB0", "#9C7DE8", "#D9A13B"], CH_TEXT=["#0D9488", "#6383E8", "#3FBFB0", "#9C7DE8", "#D9A13B"]),
    # Blue (the report's theme), from Mayowa's Dark Blue palette: deep blue #00008B is the page and the main series,
    # #A3B5D9 and #DADAF2 are the cards and context, orange is the one accent (year in focus, active page).
    # Green and red only for up and down. Channels: mobile and POS (the story) in strong blues, the rest muted.
    "blue": dict(
        INK="#0B0B45", MUTED="#4A4F7A", FAINT="#6B7099", GRID="#C5C9E8", CARD="#DADAF2",
        PRIMARY="#00008B", SECOND="#8A93BF", ACCENT="#F28C28", ACCENT_TEXT="#B85A0E",
        BAR_UP="#00008B", BAR_DOWN="#C62F3E", ZERO="#9AA0C8", HOVER="#6B7099", BAND="rgba(242,140,40,0.13)",
        MULT=("#00008B", "#C62F3E", "#8A93BF"), MULT_AXIS="#9AA0C8",
        CPI_C="#00008B", FX_C="#00008B", ROW_HOVER="#00008B",
        CH_COLOR=["#A3B5D9", "#00008B", "#4F5FD0", "#6B7099", "#BCC2E4"],
        CH_TEXT=["#4A4F7A", "#00008B", "#3A48B8", "#4A4F7A", "#6B7099"]),
}
THEME = "blue"
INK = MUTED = FAINT = GRID = PRIMARY = SECOND = BAR_UP = BAR_DOWN = ZERO = HOVER = BAND = ROW_HOVER = None
MULT = MULT_AXIS = CPI_C = FX_C = CH_COLOR = CH_TEXT = CONFIG = None
CARD = ACCENT = ACCENT_TEXT = None
NEUTRAL = None



def set_theme(name):
    """Switch every colour constant (and CONFIG) to a theme. Specs read the module globals when built."""
    global THEME, NEUTRAL, CONFIG
    THEME = name
    globals().update(THEMES[name])
    NEUTRAL = MUTED
    CONFIG = {
        "font": FONT, "background": None, "view": {"stroke": None},
        "axis": {"labelColor": MUTED, "labelFontSize": 10.5, "domain": False, "ticks": False,
                 "gridColor": GRID, "title": None, "labelPadding": 6, "labelFontSize": 11},
        "axisX": {"grid": False, "domain": True, "domainColor": GRID},
        "axisY": {"labelAlign": "left", "labelBaseline": "bottom", "labelPadding": 0, "tickSize": 0, "labelOffset": -2, "labelFontSize": 10},
        "legend": {"disable": True},
        "text": {"font": FONT, "color": INK},
    }


set_theme("blue")


def _lookup(field, mapping, default="''"):
    """Nested-ternary expression mapping a field's values to strings."""
    e = default
    for k, v in reversed(list(mapping.items())):
        e = f"datum.{field} == '{k}' ? '{v}' : ({e})"
    return f"({e})"


def _ch_scale():
    return {"domain": CHANNELS, "range": CH_COLOR}


def _first(layer):
    """Restrict a layer to the dataset's first row (for header text driven by repeated measures)."""
    layer = dict(layer)
    layer["transform"] = [{"window": [{"op": "row_number", "as": "_r"}]}, {"filter": "datum._r == 1"}] + layer.get("transform", [])
    return layer


def _signed_pct(f, d=".1%"):
    return f"(isValid(datum.{f}) && isFinite(datum.{f}) ? (datum.{f} >= 0 ? '+' : '−') + format(abs(datum.{f}), '{d}') : 'n/a')"


def _delta_text(field, unit):
    if unit == "pp":
        num = f"format(abs(datum.{field}) * 100, '.1f') + ' pp'"
    elif unit == "x":
        num = f"format(datum.{field}, '.2f') + 'x'"
    else:
        num = f"format(abs(datum.{field}), '.1%')"
    return f"(isValid(datum.{field}) && isFinite(datum.{field}) ? (datum.{field} >= 0 ? '↑ ' : '↓ ') + {num} : '')"


def _delta_color(field, tone):
    if tone == "neutral":
        return NEUTRAL
    good, bad = (GOOD, BAD) if tone == "up_good" else (BAD, GOOD)
    return {"expr": f"datum.{field} >= 0 ? '{good}' : '{bad}'"}


def _month_tm():
    return {"calculate": "time(datum.month)", "as": "_tm"}


def _hover_rule(params_field, x, tooltip, top, name="hover"):
    """Nearest-point hover: an invisible full-height rule per x value that lights up and carries the tooltip."""
    return {"params": [{"name": name, "select": {"type": "point", "fields": [params_field], "nearest": True, "on": "mouseover", "clear": "mouseout"}}],
            "mark": {"type": "rule", "color": HOVER, "strokeWidth": 1, "strokeDash": [3, 3], "y": top, "y2": {"expr": "height"}},
            "encoding": {"x": x, "opacity": {"condition": {"param": name, "empty": False, "value": 1}, "value": 0}, "tooltip": tooltip}}


def _hover_dot(x, y, color, name="hover"):
    return {"transform": [{"filter": {"param": name, "empty": False}}],
            "mark": {"type": "point", "filled": True, "fill": "white", "stroke": color, "strokeWidth": 2.4, "size": 70, "opacity": 1},
            "encoding": {"x": x, "y": y}}


def _year_band(x, top):
    """Soft band behind the months of the year in focus (only when that year is on the axis)."""
    return {"transform": [{"calculate": "time(datum.month)", "as": "_tm"},
                          {"joinaggregate": [{"op": "min", "field": "_tm", "as": "_lo"}, {"op": "max", "field": "_tm", "as": "_hi"}]},
                          {"window": [{"op": "row_number", "as": "_r"}]}, {"filter": "datum._r == 1"},
                          {"calculate": "time(datetime(datum.y, 0, 1)) - 15 * 864e5", "as": "_b0"},
                          {"calculate": "time(datetime(datum.y, 11, 1)) + 15 * 864e5", "as": "_b1"},
                          {"filter": "datum._b1 > datum._lo && datum._b0 < datum._hi"},
                          {"calculate": "max(datum._b0, datum._lo)", "as": "_b0"}, {"calculate": "min(datum._b1, datum._hi)", "as": "_b1"},
                          {"calculate": "'' + datum.y", "as": "_yl"}],
            "layer": [
                {"mark": {"type": "rect", "color": BAND, "y": top, "y2": {"expr": "height"}},
                 "encoding": {"x": dict(x, field="_b0", axis=None), "x2": {"field": "_b1"}}},
                {"mark": {"type": "text", "y": top + 9, "fontSize": 10, "fontWeight": 600, "color": ACCENT_TEXT},
                 "encoding": {"x": dict(x, field="_b0", axis=None), "text": {"field": "_yl"}, "xOffset": {"value": 14}}}]}


def header(value_expr, delta_unit="pct", tone="up_good", note_expr="''", legend=None, y=14, hx=0):
    """Big number + delta + note at the top of a chart; dataset fields hv, hd (repeated measures), note uses datum.y."""
    X = lambda f: {"field": f, "type": "quantitative", "scale": None}
    calc = [{"calculate": f"isValid(datum.hv) ? {value_expr} : '–'", "as": "_hv"}, {"calculate": _delta_text("hd", delta_unit), "as": "_hd"},
            {"calculate": note_expr, "as": "_nt"},
            {"calculate": f"length(datum._hv) * 13.6 + 12 + {hx}", "as": "_x1"},
            {"calculate": "datum._x1 + (length(datum._hd) > 0 ? length(datum._hd) * 7 + 12 : 0)", "as": "_x2"}]
    sub = [
        {"mark": {"type": "text", "x": hx, "y": y, "align": "left", "baseline": "middle", "fontSize": 24, "fontWeight": 600, "color": INK},
         "encoding": {"text": {"field": "_hv"}}},
        {"mark": {"type": "text", "y": y + 1, "align": "left", "baseline": "middle", "fontSize": 12, "fontWeight": 600, "color": _delta_color("hd", tone)},
         "encoding": {"x": X("_x1"), "text": {"field": "_hd"}}},
        {"mark": {"type": "text", "y": y + 1, "align": "left", "baseline": "middle", "fontSize": 11, "color": MUTED},
         "encoding": {"x": X("_x2"), "text": {"field": "_nt"}}},
    ]
    if legend:
        off = 5
        for lab, col in legend:
            sub.append({"mark": {"type": "point", "filled": True, "size": 46, "shape": "circle", "color": col, "opacity": 1, "x": off, "y": y + 28}})
            sub.append({"mark": {"type": "text", "x": off + 9, "y": y + 28, "align": "left", "baseline": "middle", "fontSize": 11, "color": MUTED},
                        "encoding": {"text": {"value": lab}}})
            off += len(lab) * 6.2 + 30
    return [_first({"transform": calc, "layer": sub})]


YR = "datum.y"
PY = "(datum.y - 1)"


def kpi_tile(label_expr, value_expr, cmp_expr=f"'vs ' + {PY}", unit="pct", tone="up_good"):
    """One of the four smaller numbers: label, value, change vs the year before. No icon."""
    return {"padding": 0, "transform": [{"calculate": label_expr, "as": "_l"}, {"calculate": cmp_expr, "as": "_c"},
                                        {"calculate": f"isValid(datum.v) ? {value_expr} : '–'", "as": "_v"}, {"calculate": _delta_text("d", unit), "as": "_d"},
                                        {"calculate": "length(datum._d) * 7 + 10", "as": "_x"}], "layer": [
        {"mark": {"type": "text", "x": 0, "y": 8, "align": "left", "baseline": "middle", "fontSize": 12, "color": MUTED}, "encoding": {"text": {"field": "_l"}}},
        {"mark": {"type": "text", "x": 0, "y": 42, "align": "left", "baseline": "middle", "fontSize": 24, "fontWeight": 600, "color": INK},
         "encoding": {"text": {"field": "_v"}}},
        {"mark": {"type": "text", "x": 0, "y": 78, "align": "left", "baseline": "middle", "fontSize": 12, "fontWeight": 600, "color": _delta_color("d", tone)},
         "encoding": {"text": {"field": "_d"}}},
        {"mark": {"type": "text", "y": 78, "align": "left", "baseline": "middle", "fontSize": 12, "color": FAINT},
         "encoding": {"text": {"field": "_c"}, "x": {"field": "_x", "type": "quantitative", "scale": None}}},
    ]}


def headline_tile(label_expr, value_expr, note, cmp_expr=f"'vs ' + {PY}", unit="pct", tone="up_good"):
    """The page's one big number: what to read first. note is a fixed line under it."""
    return {"padding": 0, "transform": [{"calculate": label_expr, "as": "_l"}, {"calculate": cmp_expr, "as": "_c"},
                                        {"calculate": f"isValid(datum.v) ? {value_expr} : '–'", "as": "_v"}, {"calculate": _delta_text("d", unit), "as": "_d"},
                                        {"calculate": "length(datum._v) * 25 + 18", "as": "_x"}], "layer": [
        {"mark": {"type": "text", "x": 0, "y": 12, "align": "left", "baseline": "middle", "fontSize": 12.5, "fontWeight": 600, "color": INK}, "encoding": {"text": {"field": "_l"}}},
        {"mark": {"type": "text", "x": 0, "y": 56, "align": "left", "baseline": "middle", "fontSize": 44, "fontWeight": 600, "color": INK},
         "encoding": {"text": {"field": "_v"}}},
        {"mark": {"type": "text", "y": 50, "align": "left", "baseline": "middle", "fontSize": 14, "fontWeight": 600, "color": _delta_color("d", tone)},
         "encoding": {"text": {"field": "_d"}, "x": {"field": "_x", "type": "quantitative", "scale": None}}},
        {"mark": {"type": "text", "y": 68, "align": "left", "baseline": "middle", "fontSize": 12, "color": FAINT},
         "encoding": {"text": {"field": "_c"}, "x": {"field": "_x", "type": "quantitative", "scale": None}}},
        {"mark": {"type": "text", "x": 0, "y": 98, "align": "left", "baseline": "middle", "fontSize": 12, "color": MUTED}, "encoding": {"text": {"value": note}}},
    ]}


def value_area():
    """Monthly core value, nominal (area) and real 2024 naira (line). Fields: month, nominal, real (₦tn), hv, hd, y."""
    x = {"field": "month", "type": "temporal", "axis": {"format": "%Y", "tickCount": "year", "labelColor": MUTED}}
    y = {"type": "quantitative", "scale": {"range": [{"expr": "height"}, 66]}, "axis": {"tickCount": 4, "labelExpr": "'₦' + datum.label + 'tn'"}}
    tip = [{"field": "_tM", "title": "Month"}, {"field": "_tN", "title": "Nominal value"}, {"field": "_tYN", "title": "Nominal vs a year earlier"},
           {"field": "_tR", "title": "Real value, 2024 prices"}, {"field": "_tYR", "title": "Real vs a year earlier"},
           {"field": "_tP", "title": "Price level (2024 = 100)"}]
    prep = [_month_tm(),
            {"window": [{"op": "lag", "param": 12, "field": "nominal", "as": "_ln"}, {"op": "lag", "param": 12, "field": "real", "as": "_lr"}],
             "sort": [{"field": "_tm"}]},
            {"calculate": "datum.nominal / datum._ln - 1", "as": "_yn"}, {"calculate": "datum.real / datum._lr - 1", "as": "_yr"},
            {"calculate": "timeFormat(datum.month, '%B %Y')", "as": "_tM"},
            {"calculate": "'₦' + format(datum.nominal, ',.2f') + 'tn'", "as": "_tN"},
            {"calculate": "'₦' + format(datum.real, ',.2f') + 'tn'", "as": "_tR"},
            {"calculate": _signed_pct("_yn"), "as": "_tYN"}, {"calculate": _signed_pct("_yr"), "as": "_tYR"},
            {"calculate": "format(100 * datum.nominal / datum.real, '.0f')", "as": "_tP"}]
    return {"padding": {"left": 2, "right": 8, "top": 2, "bottom": 2}, "transform": prep, "layer": header(
        "'₦' + format(datum.hv, ',.1f') + 'tn'", note_expr=f"{YR} + ' vs ' + {PY}",
        legend=[("Real naira, 2024 prices", PRIMARY), ("Nominal naira", SECOND)]) + [
        _year_band(x, 62),
        {"mark": {"type": "line", "interpolate": "monotone", "color": SECOND, "strokeWidth": 1.8}, "encoding": {"x": x, "y": dict(y, field="nominal")}},
        {"mark": {"type": "line", "interpolate": "monotone", "color": PRIMARY, "strokeWidth": 2.4}, "encoding": {"x": x, "y": dict(y, field="real")}},
        _hover_rule("_tm", x, tip, 62),
        _hover_dot(x, dict(y, field="nominal"), SECOND),
        _hover_dot(x, dict(y, field="real"), PRIMARY),
    ]}


def _rank_rows(step, start):
    """Row position per channel that closes up when the channel slicer drops some channels."""
    return [{"calculate": f"indexof({CHANNELS}, datum.channel)", "as": "_o"},
            {"window": [{"op": "dense_rank", "as": "_i"}], "sort": [{"field": "_o"}]},
            {"joinaggregate": [{"op": "max", "field": "_i", "as": "_ni"}]},
            {"calculate": start.replace("N", "datum._ni") + f" + (datum._i - 1) * {step}", "as": "_y"}]


def channel_bars(total_expr, value_fmt, prev_fmt):
    """Channels as a sorted horizontal bar chart. Fields: channel, v (year in focus), p (year before), y.
    total_expr uses datum._tot; value_fmt uses datum.v, prev_fmt datum.p."""
    tot = [{"joinaggregate": [{"op": "sum", "field": "v", "as": "_tot"}]}, {"calculate": "datum.v / datum._tot", "as": "_s"},
           {"calculate": _lookup("channel", CH_LABEL), "as": "_n"}, {"calculate": "datum.v / datum.p - 1", "as": "_g"},
           {"calculate": value_fmt, "as": "_tv"}, {"calculate": prev_fmt, "as": "_tp"},
           {"calculate": "format(datum._s, datum._s < 0.001 ? '.2%' : '.1%')", "as": "_ts"}, {"calculate": _signed_pct("_g"), "as": "_tg"},
           {"window": [{"op": "row_number", "as": "_rk"}], "sort": [{"field": "v", "order": "descending"}]}]
    tip = [{"field": "_n", "title": "Channel"}, {"field": "_tv", "title": "In the year in focus"}, {"field": "_ts", "title": "Share of the total"},
           {"field": "_tp", "title": "A year earlier"}, {"field": "_tg", "title": "Change"}]
    yy = {"field": "_rk", "type": "ordinal", "axis": None,
          "scale": {"range": [34, {"expr": "height"}], "paddingInner": 0.42, "paddingOuter": 0.1}}
    xx = {"field": "v", "type": "quantitative", "axis": None, "scale": {"range": [0, {"expr": "width - 92"}]}}
    return {"padding": 0, "transform": tot, "layer": [
        _first({"mark": {"type": "text", "x": 0, "y": 8, "align": "left", "baseline": "middle", "fontSize": 12, "color": MUTED},
                "encoding": {"text": {"field": "_c"}}, "transform": [{"calculate": total_expr, "as": "_c"}]}),
        {"mark": {"type": "text", "x": 0, "align": "left", "baseline": "bottom", "fontSize": 12, "color": INK, "dy": -5},
         "encoding": {"y": yy, "text": {"field": "_n"}}},
        {"params": [{"name": "hs", "select": {"type": "point", "fields": ["channel"], "on": "mouseover", "clear": "mouseout"}}],
         "mark": {"type": "bar", "color": PRIMARY, "cornerRadiusEnd": 1, "height": {"band": 0.5}, "yOffset": 4},
         "encoding": {"y": yy, "x": xx, "tooltip": tip, "opacity": {"condition": {"param": "hs", "empty": True, "value": 1}, "value": 0.35}}},
        {"transform": [{"calculate": "datum._tv + '  ' + datum._ts", "as": "_t"}],
         "mark": {"type": "text", "align": "left", "baseline": "middle", "dx": 6, "fontSize": 11.5, "color": MUTED, "yOffset": 4},
         "encoding": {"y": yy, "x": xx, "text": {"field": "_t"}}},
    ]}


def signal_list(row_h=46, start=0):
    """Plain list rows: title, note, value. Fields: k (sort), title, sub, val, tone (good|bad|neutral); icon and tint are ignored."""
    base = [{"filter": "isValid(datum.title)"},
            {"window": [{"op": "row_number", "as": "_r"}], "sort": [{"field": "k"}]},
            {"calculate": f"{start} + {row_h / 2} + (datum._r - 1) * {row_h}", "as": "_y"},
            {"calculate": _lookup("tone", {"good": GOOD, "bad": BAD}, f"'{INK}'"), "as": "_tc"}]
    Y = {"field": "_y", "type": "quantitative", "scale": None}
    return {"padding": 0, "transform": base, "layer": [
        {"transform": [{"joinaggregate": [{"op": "max", "field": "_r", "as": "_n"}]}, {"filter": "datum._r < datum._n"}],
         "mark": {"type": "rule", "color": GRID, "x": 0, "x2": {"expr": "width"}, "yOffset": row_h / 2}, "encoding": {"y": Y}},
        {"mark": {"type": "text", "x": 0, "align": "left", "baseline": "middle", "fontSize": 12, "fontWeight": 600, "yOffset": -8},
         "encoding": {"y": Y, "text": {"field": "title"}}},
        {"mark": {"type": "text", "x": 0, "align": "left", "baseline": "middle", "fontSize": 11, "color": MUTED, "yOffset": 9},
         "encoding": {"y": Y, "text": {"field": "sub"}}},
        {"mark": {"type": "text", "x": {"expr": "width - 2"}, "align": "right", "baseline": "middle", "fontSize": 13, "fontWeight": 600},
         "encoding": {"y": Y, "text": {"field": "val"}, "color": {"field": "_tc", "scale": None}}},
    ]}


def multipliers():
    """Headline multipliers in plain text + chain of multipliers. Fields: k, step, kind (up|fx), mult, plus n, r, u, y on every row."""
    XS = {"type": "log", "domain": {"unionWith": [0.55, 4.7]}, "range": [{"expr": "width * 0.44"}, {"expr": "width - 56"}]}
    yy = {"field": "step", "type": "nominal", "sort": {"field": "k"}, "scale": {"range": [96, {"expr": "height"}], "paddingInner": 0.3}, "axis": None}
    xx = {"field": "mult", "type": "quantitative", "scale": XS, "axis": None}
    up, down, fx = MULT
    col = {"expr": f"datum.kind == 'fx' ? '{fx}' : datum.mult < 1 ? '{down}' : '{up}'"}
    W = lambda t: {"text": {"value": t}}
    explain = {"1": "Payments in the year ÷ payments in 2021", "2": "Average payment in 2024 prices, year ÷ 2021",
               "3": "Price level (nominal ÷ real value), year ÷ 2021", "4": "Average naira per dollar, year ÷ 2021. Divides, it does not multiply"}
    tip = [{"field": "step", "title": "Driver"}, {"field": "_tm", "title": "Multiplier"}, {"field": "_tx", "title": "How it is measured"}]
    return {"padding": 0, "transform": [{"filter": "isValid(datum.mult)"},
                                        {"calculate": "(datum.kind == 'fx' ? '÷ ' : '× ') + format(datum.mult, '.2f') + 'x'", "as": "_tm"},
                                        {"calculate": "'' + datum.k", "as": "_ks"}, {"calculate": _lookup("_ks", explain), "as": "_tx"}], "layer": [
        _first({"mark": {"type": "text", "x": 0, "y": 30, "align": "left", "baseline": "middle", "fontSize": 30, "fontWeight": 600, "color": INK},
                "encoding": {"text": {"field": "_n"}}, "transform": [{"calculate": "format(datum.n, '.2f') + 'x'", "as": "_n"}]}),
        _first({"mark": {"type": "text", "x": 0, "y": 60, "align": "left", "baseline": "middle", "fontSize": 11.5, "color": MUTED},
                "encoding": {"text": {"field": "_h"}}, "transform": [{"calculate": "'in nominal naira, ' + datum.y + ' vs 2021'", "as": "_h"}]}),
        _first({"mark": {"type": "text", "x": {"expr": "width * 0.5"}, "y": 30, "align": "left", "baseline": "middle", "fontSize": 18, "fontWeight": 600, "color": PRIMARY},
                "encoding": {"text": {"field": "_r"}}, "transform": [{"calculate": "format(datum.r, '.2f') + 'x'", "as": "_r"}]}),
        _first({"mark": {"type": "text", "x": {"expr": "width * 0.5"}, "y": 52, "align": "left", "baseline": "middle", "fontSize": 11.5, "color": MUTED},
                "encoding": W("after inflation")}),
        _first({"mark": {"type": "text", "x": {"expr": "width * 0.77"}, "y": 30, "align": "left", "baseline": "middle", "fontSize": 18, "fontWeight": 600, "color": INK},
                "encoding": {"text": {"field": "_u"}}, "transform": [{"calculate": "format(datum.u, '.2f') + 'x'", "as": "_u"}]}),
        _first({"mark": {"type": "text", "x": {"expr": "width * 0.77"}, "y": 52, "align": "left", "baseline": "middle", "fontSize": 11.5, "color": MUTED},
                "encoding": W("in US dollars")}),
        _first({"mark": {"type": "rect", "color": GRID, "x": 0, "x2": {"expr": "width"}, "y": 82, "y2": 83}}),
        {"mark": {"type": "text", "x": 0, "align": "left", "baseline": "middle", "fontSize": 11.5, "color": INK}, "encoding": {"y": yy, "text": {"field": "step"}, "tooltip": tip}},
        {"mark": {"type": "rule", "color": MULT_AXIS, "y": 94, "y2": {"expr": "height"}}, "encoding": {"x": {"datum": 1, "type": "quantitative", "scale": XS}}},
        {"params": [{"name": "hm", "select": {"type": "point", "fields": ["k"], "on": "mouseover", "clear": "mouseout"}}],
         "mark": {"type": "bar", "cornerRadius": 1, "height": {"band": 0.5}},
         "encoding": {"y": yy, "x": xx, "x2": {"datum": 1}, "color": {"value": col}, "tooltip": tip,
                      "opacity": {"condition": {"param": "hm", "empty": True, "value": 1}, "value": 0.4}}},
        {"transform": [{"filter": "datum.mult >= 1"}],
         "mark": {"type": "text", "align": "left", "dx": 6, "fontSize": 11.5, "fontWeight": 600}, "encoding": {"y": yy, "x": xx, "text": {"field": "_tm"}}},
        {"transform": [{"filter": "datum.mult < 1"}],
         "mark": {"type": "text", "align": "left", "dx": 6, "fontSize": 11.5, "fontWeight": 600}, "encoding": {"y": yy, "x": {"datum": 1, "type": "quantitative", "scale": XS}, "text": {"field": "_tm"}}},
    ]}


def scorecard():
    """Per-channel table. Fields: channel, v (₦tn, year in focus), share, n (bn payments), yoy, tk (₦k real ticket), y."""
    base = _rank_rows(35, "44") + [
        {"calculate": _lookup("channel", CH_LABEL), "as": "_n"},
        {"calculate": _lookup("channel", dict(zip(CHANNELS, CH_COLOR))), "as": "_c"},
        {"calculate": "'₦' + format(datum.v, ',.2f') + 'tn'", "as": "_tv"},
        {"calculate": "format(datum.share, '.1%')", "as": "_ts"},
        {"calculate": "(datum.n < 0.1 ? format(datum.n * 1000, ',.0f') + 'm' : format(datum.n, ',.2f') + 'bn')", "as": "_tn"},
        {"calculate": "'₦' + format(datum.tk, ',.1f') + 'k'", "as": "_tk"},
        {"calculate": _signed_pct("yoy"), "as": "_ty"}]
    Y = {"field": "_y", "type": "quantitative", "scale": None}
    tip = [{"field": "_n", "title": "Channel"}, {"field": "_tv", "title": "Value"}, {"field": "_ts", "title": "Share of core value"},
           {"field": "_tn", "title": "Payments"}, {"field": "_tk", "title": "Average payment, 2024 prices"}, {"field": "_ty", "title": "Value vs a year earlier"}]
    hdr = lambda e, x, a: _first({"mark": {"type": "text", "x": x, "y": 12, "align": a, "baseline": "middle", "fontSize": 10.5, "color": MUTED},
                                  "encoding": {"text": {"field": "_h"}}, "transform": [{"calculate": e, "as": "_h"}]})
    return {"padding": 0, "transform": base, "layer": [
        hdr("'Channel'", 0, "left"), hdr(f"'Value, ' + {YR}", {"expr": "width - 78"}, "right"), hdr(f"'vs ' + {PY}", {"expr": "width - 2"}, "right"),
        _first({"mark": {"type": "rule", "color": GRID, "x": 0, "x2": {"expr": "width"}}, "encoding": {"y": {"value": 27}}}),
        {"params": [{"name": "hr", "select": {"type": "point", "fields": ["channel"], "on": "mouseover", "clear": "mouseout"}}],
         "mark": {"type": "rect", "x": -6, "x2": {"expr": "width + 4"}, "fill": ROW_HOVER},
         "encoding": {"y": {"field": "_y0", "type": "quantitative", "scale": None}, "y2": {"field": "_y1"}, "tooltip": tip,
                      "fillOpacity": {"condition": {"param": "hr", "empty": False, "value": 0.07}, "value": 0}},
         "transform": [{"calculate": "datum._y - 18", "as": "_y0"}, {"calculate": "datum._y + 18", "as": "_y1"}]},
        {"mark": {"type": "point", "filled": True, "shape": "circle", "size": 44, "x": 5, "opacity": 1, "yOffset": -7}, "encoding": {"y": Y, "fill": {"field": "_c", "scale": None}}},
        {"mark": {"type": "text", "x": 16, "align": "left", "baseline": "middle", "fontSize": 12.5, "fontWeight": 600, "yOffset": -7}, "encoding": {"y": Y, "text": {"field": "_n"}}},
        {"transform": [{"calculate": "(datum.n < 0.1 ? format(datum.n * 1000, ',.0f') + 'm' : format(datum.n, ',.1f') + 'bn') + ' payments'", "as": "_t"}],
         "mark": {"type": "text", "x": 16, "align": "left", "baseline": "middle", "fontSize": 10.5, "color": MUTED, "yOffset": 9}, "encoding": {"y": Y, "text": {"field": "_t"}}},
        {"transform": [{"calculate": "'₦' + format(datum.v, ',.1f') + 'tn'", "as": "_t"}],
         "mark": {"type": "text", "x": {"expr": "width - 78"}, "align": "right", "baseline": "middle", "fontSize": 12.5, "fontWeight": 600, "yOffset": -7}, "encoding": {"y": Y, "text": {"field": "_t"}}},
        {"transform": [{"calculate": "format(datum.share, '.1%') + ' of value'", "as": "_t"}],
         "mark": {"type": "text", "x": {"expr": "width - 78"}, "align": "right", "baseline": "middle", "fontSize": 10.5, "color": MUTED, "yOffset": 9}, "encoding": {"y": Y, "text": {"field": "_t"}}},
        {"transform": [{"calculate": _delta_text("yoy", "pct"), "as": "_t"}],
         "mark": {"type": "text", "x": {"expr": "width - 2"}, "align": "right", "baseline": "middle", "fontSize": 12, "fontWeight": 600},
         "encoding": {"y": Y, "text": {"field": "_t"}, "color": {"condition": {"test": "datum.yoy >= 0", "value": GOOD}, "value": BAD}}},
    ]}


def yoy_bars():
    """Monthly real growth vs same month a year earlier. Fields: m ('YYYY-MM'), g, r, rl (₦tn real), hv, y."""
    x = {"field": "m", "type": "ordinal", "scale": {"paddingInner": 0.38, "paddingOuter": 0.1},
         "axis": {"labelExpr": "substring(datum.value, 5) == '01' ? substring(datum.value, 0, 4) : ''", "labelAngle": 0, "domain": False, "labelOverlap": False}}
    y = {"field": "g", "type": "quantitative", "scale": {"range": [{"expr": "height"}, 48]}, "axis": {"format": ".0%", "tickCount": 4}}
    tip = [{"field": "_tM", "title": "Month"}, {"field": "_tr", "title": "Real value, 2024 prices"},
           {"field": "_tl", "title": "Same month a year earlier"}, {"field": "_tg", "title": "Real growth"}]
    prep = [{"calculate": "utcFormat(toDate(datum.m + '-01T00:00:00Z'), '%B %Y')", "as": "_tM"},
            {"calculate": "'₦' + format(datum.r, ',.2f') + 'tn'", "as": "_tr"},
            {"calculate": "'₦' + format(datum.rl, ',.2f') + 'tn'", "as": "_tl"},
            {"calculate": _signed_pct("g"), "as": "_tg"},
            {"calculate": "toNumber(substring(datum.m, 0, 4)) == datum.y", "as": "_sel"}]
    return {"padding": {"left": 0, "right": 4, "top": 2, "bottom": 0}, "transform": prep, "layer": [
        _first({"mark": {"type": "text", "x": 0, "y": 14, "align": "left", "baseline": "middle", "fontSize": 24, "fontWeight": 600},
                "encoding": {"text": {"field": "_t"}},
                "transform": [{"calculate": "isValid(datum.hv) ? (datum.hv < 0 ? '−' : '+') + format(abs(datum.hv), '.1%') : '–'", "as": "_t"}]}),
        _first({"mark": {"type": "text", "y": 15, "align": "left", "baseline": "middle", "fontSize": 11, "color": MUTED},
                "encoding": {"text": {"field": "_n"}, "x": {"field": "_x", "type": "quantitative", "scale": None}},
                "transform": [{"calculate": "'real growth in ' + datum.y", "as": "_n"},
                              {"calculate": "isValid(datum.hv) ? length(format(abs(datum.hv), '.1%')) * 13.6 + 26 : 30", "as": "_x"}]}),
        {"params": [{"name": "hb", "select": {"type": "point", "fields": ["m"], "on": "mouseover", "clear": "mouseout"}}],
         "mark": {"type": "bar", "cornerRadiusEnd": 1},
         "encoding": {"x": x, "y": y, "y2": {"datum": 0}, "tooltip": tip,
                      "color": {"condition": {"test": "datum.g >= 0", "value": BAR_UP}, "value": BAR_DOWN},
                      "opacity": {"condition": [{"param": "hb", "empty": False, "value": 1}, {"test": "datum._sel", "value": 1}], "value": 0.3}}},
        {"mark": {"type": "rule", "color": ZERO}, "encoding": {"y": {"datum": 0}}},
    ]}


def share_area():
    """Monthly share of core payments (count) by channel, 100% stacked. Fields: month, channel, n, y."""
    x = {"field": "month", "type": "temporal", "axis": {"format": "%Y", "tickCount": "year"}}
    yscale = {"range": [{"expr": "height"}, 48]}
    st = [_month_tm(), {"calculate": f"indexof({CHANNELS}, datum.channel)", "as": "_o"},
          {"calculate": "year(datum.month)", "as": "_yr"},
          {"calculate": "datum._yr == datum.y ? datum.n : 0", "as": "_a5"}, {"calculate": "datum._yr == datum.y - 1 ? datum.n : 0", "as": "_a4"},
          {"calculate": "(datum.channel == 'POS' || datum.channel == 'MOBILE') ? datum._a5 : 0", "as": "_p5"},
          {"calculate": "(datum.channel == 'POS' || datum.channel == 'MOBILE') ? datum._a4 : 0", "as": "_p4"},
          {"joinaggregate": [{"op": "sum", "field": f, "as": "_s" + f} for f in ["_a5", "_a4", "_p5", "_p4"]]},
          {"calculate": "datum._s_a5 > 0 ? datum._s_p5 / datum._s_a5 : null", "as": "hv"},
          {"calculate": "datum._s_a4 > 0 && isValid(datum.hv) ? datum.hv - datum._s_p4 / datum._s_a4 : null", "as": "hd"},
          {"stack": "n", "groupby": ["month"], "sort": [{"field": "_o", "order": "descending"}], "offset": "normalize", "as": ["_y0", "_y1"]}]
    piv = [{"joinaggregate": [{"op": "sum", "field": "n", "as": "_mt"}], "groupby": ["_tm"]}, {"calculate": "datum.n / datum._mt", "as": "_sh"},
           {"pivot": "channel", "value": "_sh", "groupby": ["_tm", "month"]},
           {"calculate": "timeFormat(datum.month, '%B %Y')", "as": "_tM"}] + [
           {"calculate": f"isValid(datum.{c}) ? format(datum.{c}, '.1%') : '–'", "as": f"_t{c}"} for c in CHANNELS]
    tip = [{"field": "_tM", "title": "Month"}] + [{"field": f"_t{c}", "title": CH_LABEL[c]} for c in CHANNELS]
    return {"padding": {"left": 0, "right": 4, "top": 2, "bottom": 2}, "transform": st, "layer": header(
        "isValid(datum.hv) ? format(datum.hv, '.1%') : '–'", "pp", note_expr=f"'POS + mobile share, ' + {YR} + ' vs ' + {PY}", hx=-34) + [
        {"mark": {"type": "area", "interpolate": "monotone", "stroke": CARD, "strokeWidth": 1, "opacity": 1},
         "encoding": {"x": x, "y": {"field": "_y0", "type": "quantitative", "scale": yscale, "axis": {"labelAlign": "right", "labelBaseline": "middle", "labelPadding": 6, "labelOffset": 0, "format": ".0%", "tickCount": 4}}, "y2": {"field": "_y1"},
                      "color": {"field": "channel", "scale": _ch_scale()}, "order": {"field": "_o"}}},
        {"transform": [{"joinaggregate": [{"op": "max", "field": "_tm", "as": "_last"}]},
                       {"filter": "datum._tm == datum._last && datum.channel != 'CHEQUE'"},
                       {"calculate": "(datum._y0 + datum._y1) / 2", "as": "_mid"},
                       {"calculate": _lookup("channel", CH_LABEL) + " + ' ' + format(datum._y1 - datum._y0, '.0%')", "as": "_t"}, {"calculate": _lookup("channel", dict(zip(CHANNELS, CH_TEXT))), "as": "_lc"}],
         "mark": {"type": "text", "align": "left", "dx": 8, "fontSize": 11, "fontWeight": 600},
         "encoding": {"x": x, "y": {"field": "_mid", "type": "quantitative", "scale": yscale}, "text": {"field": "_t"},
                      "color": {"field": "_lc", "scale": None}}},
        {"transform": piv, "layer": [
            {"params": [{"name": "hover", "select": {"type": "point", "fields": ["_tm"], "nearest": True, "on": "mouseover", "clear": "mouseout"}}],
             "mark": {"type": "rule", "color": "white", "strokeWidth": 1.6, "y": 48, "y2": {"expr": "height"}},
             "encoding": {"x": x, "opacity": {"condition": {"param": "hover", "empty": False, "value": 1}, "value": 0}, "tooltip": tip}}]},
    ]}


def ticket_lines():
    """Real average ticket by channel (₦k, 2024 prices). Fields: year, channel, t, y."""
    x = {"field": "year", "type": "ordinal", "axis": {"labelAngle": 0, "labelExpr": "datum.value == 2026 ? '26 Q1' : datum.value"}}
    y = {"field": "t", "type": "quantitative", "axis": {"labelAlign": "right", "labelBaseline": "middle", "labelPadding": 6, "labelOffset": 0, "tickCount": 4, "labelExpr": "'₦' + datum.label + 'k'"}}
    col = {"field": "channel", "scale": _ch_scale()}
    lines = ["WEB", "MOBILE", "POS", "ATM"]
    lab = [{"joinaggregate": [{"op": "max", "field": "year", "as": "_my"}]}, {"filter": "datum.year == datum._my"},
           {"calculate": _lookup("channel", {"WEB": "Web", "MOBILE": "Mobile", "POS": "POS", "ATM": "ATM"}), "as": "_t"},
           {"calculate": "datum.channel == 'ATM' ? -7 : datum.channel == 'MOBILE' ? 7 : 0", "as": "_dy"},
           {"calculate": _lookup("channel", dict(zip(CHANNELS, CH_TEXT))), "as": "_lc"}]
    piv = [{"pivot": "channel", "value": "t", "groupby": ["year"]},
           {"calculate": "datum.year == 2026 ? 'Jan–Mar 2026' : '' + datum.year", "as": "_tY"}] + [
           {"calculate": f"isValid(datum.{c}) ? '₦' + format(datum.{c}, ',.1f') + 'k' : '–'", "as": f"_t{c}"} for c in lines]
    tip = [{"field": "_tY", "title": "Year"}] + [{"field": f"_t{c}", "title": CH_LABEL[c]} for c in lines]
    return {"padding": {"left": 0, "right": 52, "top": 6, "bottom": 0}, "transform": [{"filter": "datum.channel != 'CHEQUE'"}], "layer": [
        _first({"mark": {"type": "rule", "color": HOVER, "opacity": 0.6, "strokeDash": [2, 3]}, "encoding": {"x": dict(x, field="y")}}),
        {"mark": {"type": "line", "interpolate": "monotone", "strokeWidth": 2.2}, "encoding": {"x": x, "y": y, "color": col}},
        {"mark": {"type": "point", "filled": True, "size": 34, "stroke": "white", "strokeWidth": 1.2, "opacity": 1}, "encoding": {"x": x, "y": y, "color": col}},
        {"transform": [{"filter": {"param": "hover", "empty": False}}],
         "mark": {"type": "point", "filled": True, "size": 90, "stroke": "white", "strokeWidth": 2, "opacity": 1}, "encoding": {"x": x, "y": y, "color": col}},
        {"transform": lab, "mark": {"type": "text", "align": "left", "dx": 8, "fontSize": 11, "fontWeight": 600},
         "encoding": {"x": x, "y": y, "text": {"field": "_t"}, "color": {"field": "_lc", "scale": None}, "yOffset": {"field": "_dy", "scale": None}}},
        {"transform": piv, "params": [{"name": "hover", "select": {"type": "point", "fields": ["year"], "nearest": True, "on": "mouseover", "clear": "mouseout"}}],
         "mark": {"type": "rule", "color": HOVER, "strokeDash": [3, 3]},
         "encoding": {"x": x, "opacity": {"condition": {"param": "hover", "empty": False, "value": 1}, "value": 0}, "tooltip": tip}},
    ]}


def mini_area(field, color, value_expr, note_expr, tip_title, tip_expr, delta_unit="pct", tone="neutral", prefix=""):
    """Context series with header and hover. Fields: month, <field>, hv, hd, y."""
    x = {"field": "month", "type": "temporal", "axis": {"format": "%Y", "tickCount": "year"}}
    y = {"field": field, "type": "quantitative", "scale": {"range": [{"expr": "height"}, 46]}, "axis": {"tickCount": 3, "labelExpr": f"'{prefix}' + datum.label"}}
    prep = [_month_tm(), {"window": [{"op": "lag", "param": 12, "field": field, "as": "_l"}], "sort": [{"field": "_tm"}]},
            {"calculate": f"datum.{field} / datum._l - 1", "as": "_g"},
            {"calculate": "timeFormat(datum.month, '%B %Y')", "as": "_tM"}, {"calculate": tip_expr, "as": "_tv"},
            {"calculate": _signed_pct("_g"), "as": "_tg"}]
    tip = [{"field": "_tM", "title": "Month"}, {"field": "_tv", "title": tip_title}, {"field": "_tg", "title": "vs a year earlier"}]
    return {"padding": {"left": 0, "right": 6, "top": 2, "bottom": 2}, "transform": prep, "layer": header(value_expr, delta_unit, tone, note_expr) + [
        _year_band(x, 44),
        {"mark": {"type": "line", "interpolate": "monotone", "color": color, "strokeWidth": 2.2}, "encoding": {"x": x, "y": y}},
        _hover_rule("_tm", x, tip, 44),
        _hover_dot(x, y, color),
    ]}


NTN = "'₦' + format(datum.v, ',.1f') + 'tn'"
NBN = "(datum.v < 0.1 ? format(datum.v * 1000, ',.0f') + 'm' : format(datum.v, ',.1f') + 'bn')"
NULLSAFE = {  # visuals whose rows must carry this field (repeated header measures add empty rows in Power BI)
    "a1": "nominal", "f1": "g", "e1": "v", "b1": "v", "b2": "v", "d2": "t", "a2": "n", "e2": "cpi", "f2": "fx",
}


def page_specs():
    """Every Deneb visual on the two pages, keyed by the slot id used in the layout."""
    L = lambda t: f"'{t}, ' + {YR}"
    s = {
        "k10": kpi_tile(L("Nominal value"), NTN),
        "k11": headline_tile(L("Real value, in 2024 prices"), NTN, "Nominal value rose, but prices rose faster."),
        "k12": kpi_tile(L("US dollar value"), "'$' + format(datum.v, ',.1f') + 'bn'"),
        "k13": kpi_tile(L("Payments"), "format(datum.v, ',.1f') + 'bn'"),
        "k14": kpi_tile(L("Real average payment"), "'₦' + format(datum.v, ',.1f') + 'k'"),
        "k20": kpi_tile(L("Web share of value"), "format(datum.v, '.1%')", unit="pp", tone="neutral"),
        "k21": headline_tile(L("POS + mobile share of payments"), "format(datum.v, '.1%')", "More than half of all payments now go through POS or mobile.", unit="pp"),
        "k22": kpi_tile(L("POS payments"), "format(datum.v, ',.1f') + 'bn'"),
        "k23": kpi_tile(L("Mobile payments"), "format(datum.v, ',.1f') + 'bn'"),
        "k24": kpi_tile(L("Naira per US dollar"), "'₦' + format(datum.v, ',.0f')", f"'avg vs ' + {PY}", tone="up_bad"),
        "a1": value_area(),
        "b1": channel_bars("'₦' + format(datum._tot, ',.1f') + 'tn in total, ' + datum.y", NTN, "'₦' + format(datum.p, ',.1f') + 'tn'"),
        "c1": signal_list(),
        "d1": multipliers(),
        "e1": scorecard(),
        "f1": yoy_bars(),
        "a2": share_area(),
        "b2": channel_bars("format(datum._tot, ',.1f') + 'bn payments in total, ' + datum.y", NBN, NBN.replace("datum.v", "datum.p")),
        "c2": signal_list(),
        "d2": ticket_lines(),
        "e2": mini_area("cpi", CPI_C, "format(datum.hv, ',.1f')", f"'Dec ' + {YR} + ' vs Dec ' + {PY}", "CPI (2024 = 100)",
                        "format(datum.cpi, ',.1f')", tone="up_bad"),
        "f2": mini_area("fx", FX_C, "'₦' + format(datum.hv, ',.0f')", f"{YR} + ' avg vs ' + {PY}", "Naira per US dollar",
                        "'₦' + format(datum.fx, ',.1f')", tone="up_bad", prefix="₦"),
    }
    for k, f in NULLSAFE.items():
        s[k] = dict(s[k], transform=[{"filter": f"isValid(datum.{f})"}] + s[k].get("transform", []))
    return s
