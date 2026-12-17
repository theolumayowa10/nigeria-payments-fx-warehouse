"""Vega-Lite specs for the report (glass layout, green or blue theme). Shared by the HTML mockup and the
Deneb visuals in the PBIP. Every visual draws its own header/legend so it renders the same in Power BI and
in a browser. Positions are in pixels inside the visual.

Interactivity: line and area charts carry a nearest-month hover rule with a tooltip, bars, donut slices and
table rows highlight on hover and carry tooltips. Labels that name a year read the field `y` (the year picked
in the "Year in focus" slicer), so nothing on the page is hard-coded to 2025."""

FONT = "Segoe UI"   # Power BI's own font; weight 600 is drawn with Segoe UI Semibold
CHANNELS = ["WEB", "MOBILE", "POS", "ATM", "CHEQUE"]
CH_LABEL = {"WEB": "Web transfers", "MOBILE": "Mobile app", "POS": "POS", "ATM": "ATM", "CHEQUE": "Cheque"}
GOOD, BAD = "#17945F", "#E04F5F"

# Each theme names colours by the job they do, so a chart never picks a hex by itself.
THEMES = {
    "green": dict(
        INK="#14302C", MUTED="#76888A", FAINT="#A9B6B7", GRID="#EAF0F0",
        PRIMARY="#0D9488", SECOND="#6383E8",           # nominal series / real series
        BAR_UP="#3FBFB0", BAR_DOWN="#F08A95", ZERO="#B8C7C6", HOVER="#9FBFBB", BAND="rgba(13,148,136,0.06)",
        HERO=("#0B7D73", "#3FBFB0"), MULT=("#8FD6CD", "#F3A6AE", "#AFC0F4"), MULT_AXIS="#C9D6D5",
        CPI_C="#9C7DE8", FX_C="#6383E8", ROW_HOVER="#0D9488",
        CH_COLOR=["#0D9488", "#6383E8", "#3FBFB0", "#9C7DE8", "#D9A13B"],
        TINT={"teal": ("#DDF3F0", "#0D9488"), "blue": ("#E4EAFC", "#4F70DD"), "purple": ("#EEE7FC", "#8463DA"),
              "red": ("#FCE6E8", BAD), "amber": ("#FBF0DA", "#B7822A")}),
    # Blue: #F0F8FF is the canvas, #007FFF the one brand colour (nominal series, active states), #1E90FF the
    # growth bars and the FX line, #66CCFF only as the light end of gradients. A deep navy carries the second
    # series so the two lines never read as one.
    "blue": dict(
        INK="#0B1B33", MUTED="#6B7C93", FAINT="#A3B1C2", GRID="#E7EEF7",
        PRIMARY="#007FFF", SECOND="#264E99",
        BAR_UP="#1E90FF", BAR_DOWN="#F2848F", ZERO="#BCCADB", HOVER="#9DB8D9", BAND="rgba(0,127,255,0.06)",
        HERO=("#0062E6", "#3AA8FF"), MULT=("#9CCFFF", "#F6A9B0", "#B9C8F0"), MULT_AXIS="#C8D5E5",
        CPI_C="#264E99", FX_C="#1E90FF", ROW_HOVER="#007FFF",
        CH_COLOR=["#007FFF", "#264E99", "#47B5F0", "#8A7CF0", "#E0982B"],
        TINT={"teal": ("#E5F1FF", "#007FFF"), "blue": ("#E3EBF8", "#264E99"), "purple": ("#E0F4FF", "#0A84D6"),
              "red": ("#FDECEE", BAD), "amber": ("#FDF3E1", "#B7822A")}),
}
THEME = "green"
INK = MUTED = FAINT = GRID = PRIMARY = SECOND = BAR_UP = BAR_DOWN = ZERO = HOVER = BAND = ROW_HOVER = None
HERO = MULT = MULT_AXIS = CPI_C = FX_C = CH_COLOR = TINT = CONFIG = None
NEUTRAL = None

ICON = {
    "naira": "M-0.5,0.8L-0.5,-0.8L0.5,0.8L0.5,-0.8M-0.85,-0.18L0.85,-0.18M-0.85,0.18L0.85,0.18",
    "dollar": "M0.5,-0.48C0.35,-0.72 -0.5,-0.72 -0.5,-0.3C-0.5,0.05 0.5,-0.05 0.5,0.3C0.5,0.72 -0.35,0.72 -0.52,0.48M0,-0.92L0,0.92",
    "swap": "M-0.8,-0.35L0.8,-0.35M0.42,-0.72L0.8,-0.35L0.42,0.02M0.8,0.38L-0.8,0.38M-0.42,0.01L-0.8,0.38L-0.42,0.75",
    "receipt": "M-0.6,-0.85L0.6,-0.85L0.6,0.85L0.3,0.62L0,0.85L-0.3,0.62L-0.6,0.85ZM-0.3,-0.4L0.3,-0.4M-0.3,0L0.3,0",
    "up": "M-0.85,0.5L-0.25,-0.1L0.12,0.27L0.85,-0.46M0.35,-0.46L0.85,-0.46L0.85,0.04",
    "down": "M-0.85,-0.5L-0.25,0.1L0.12,-0.27L0.85,0.46M0.35,0.46L0.85,0.46L0.85,-0.04",
    "percent": "M-0.7,0.75L0.7,-0.75M-0.75,-0.45a0.25,0.25 0 1,0 0.5,0a0.25,0.25 0 1,0 -0.5,0M0.25,0.45a0.25,0.25 0 1,0 0.5,0a0.25,0.25 0 1,0 -0.5,0",
    "pie": "M-0.1,-0.75A0.8,0.8 0 1,0 0.75,0.1L-0.1,0.1ZM0.15,-0.95A0.8,0.8 0 0,1 0.95,-0.15L0.15,-0.15Z",
    "globe": "M0,-0.85a0.85,0.85 0 1,0 0.001,0M-0.85,0L0.85,0M0,-0.85C-0.5,-0.4 -0.5,0.4 0,0.85M0,-0.85C0.5,-0.4 0.5,0.4 0,0.85",
    "phone": "M-0.45,-0.85L0.45,-0.85L0.45,0.85L-0.45,0.85ZM-0.12,0.6L0.12,0.6",
    "card": "M-0.88,-0.58L0.88,-0.58L0.88,0.6L-0.88,0.6ZM-0.88,-0.22L0.88,-0.22M-0.55,0.28L-0.15,0.28",
    "cash": "M-0.88,-0.48L0.88,-0.48L0.88,0.48L-0.88,0.48ZM-0.22,0a0.22,0.22 0 1,0 0.44,0a0.22,0.22 0 1,0 -0.44,0",
    "doc": "M-0.6,-0.85L0.3,-0.85L0.6,-0.55L0.6,0.85L-0.6,0.85ZM-0.3,-0.2L0.3,-0.2M-0.3,0.15L0.3,0.15M-0.3,0.5L0.1,0.5",
    "pulse": "M-0.9,0L-0.45,0L-0.2,-0.6L0.2,0.6L0.45,0L0.9,0",
}
CH_ICON = {"WEB": "globe", "MOBILE": "phone", "POS": "card", "ATM": "cash", "CHEQUE": "doc"}


def set_theme(name):
    """Switch every colour constant (and CONFIG) to a theme. Specs read the module globals when built."""
    global THEME, NEUTRAL, CONFIG
    THEME = name
    globals().update(THEMES[name])
    NEUTRAL = MUTED
    CONFIG = {
        "font": FONT, "background": None, "view": {"stroke": None},
        "axis": {"labelColor": MUTED, "labelFontSize": 10.5, "domain": False, "ticks": False,
                 "gridColor": GRID, "title": None, "labelPadding": 6},
        "axisX": {"grid": False, "domain": True, "domainColor": GRID},
        "axisY": {"labelAlign": "left", "labelBaseline": "bottom", "labelPadding": 0, "tickSize": 0, "labelOffset": -2, "labelFontSize": 10},
        "legend": {"disable": True},
        "text": {"font": FONT, "color": INK},
    }


set_theme("green")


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
                {"mark": {"type": "rect", "color": BAND, "y": top, "y2": {"expr": "height"}, "cornerRadius": 6},
                 "encoding": {"x": dict(x, field="_b0", axis=None), "x2": {"field": "_b1"}}},
                {"mark": {"type": "text", "y": top + 9, "fontSize": 9.5, "fontWeight": 600, "color": PRIMARY, "opacity": 0.8},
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


# Tile sizes: the page's headline number is big, the other four are compact. (circle, icon, text x, label/value/delta font, y's)
TILE = {"big": dict(c=3000, i=520, cx=50, cy=58, tx=96, fl=12.5, fv=34, fd=13, yl=30, yv=66, yd=100),
        "small": dict(c=1100, i=200, cx=26, cy=44, tx=54, fl=10.5, fv=19, fd=11, yl=32, yv=56, yd=96)}


def kpi_tile(label_expr, icon, tint, value_expr, cmp_expr=f"'vs ' + {PY}", unit="pct", tone="up_good", size="small"):
    bg, fg = TINT[tint]
    t = TILE[size]
    return {"padding": 0, "transform": [{"calculate": label_expr, "as": "_l"}, {"calculate": cmp_expr, "as": "_c"},
                                        {"calculate": f"isValid(datum.v) ? {value_expr} : '–'", "as": "_v"}, {"calculate": _delta_text("d", unit), "as": "_d"}], "layer": [
        {"mark": {"type": "point", "filled": True, "shape": "circle", "size": t["c"], "color": bg, "x": t["cx"], "y": t["cy"]}},
        {"mark": {"type": "point", "filled": False, "shape": ICON[icon], "size": t["i"], "stroke": fg, "strokeWidth": 1.8, "x": t["cx"], "y": t["cy"], "strokeCap": "round", "strokeJoin": "round"}},
        {"mark": {"type": "text", "x": t["tx"], "y": t["yl"], "align": "left", "baseline": "middle", "fontSize": t["fl"], "color": MUTED, "fontWeight": 600 if size == "big" else 400},
         "encoding": {"text": {"field": "_l"}}},
        {"mark": {"type": "text", "x": t["tx"], "y": t["yv"], "align": "left", "baseline": "middle", "fontSize": t["fv"], "fontWeight": 600, "color": INK},
         "encoding": {"text": {"field": "_v"}}},
        {"mark": {"type": "text", "x": t["tx"], "y": t["yd"], "align": "left", "baseline": "middle", "fontSize": t["fd"], "fontWeight": 600, "color": _delta_color("d", tone)},
         "encoding": {"text": {"field": "_d"}}},
        {"mark": {"type": "text", "x": {"expr": "width - 14"}, "y": t["yd"], "align": "right", "baseline": "middle", "fontSize": 10.5, "color": FAINT},
         "encoding": {"text": {"field": "_c"}}},
    ]}


def _grad(color, a0=0.02, a1=0.30):
    r, g, b = int(color[1:3], 16), int(color[3:5], 16), int(color[5:7], 16)
    return {"x1": 1, "y1": 1, "x2": 1, "y2": 0, "gradient": "linear",
            "stops": [{"offset": 0, "color": f"rgba({r},{g},{b},{a0})"}, {"offset": 1, "color": f"rgba({r},{g},{b},{a1})"}]}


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
        legend=[("Nominal naira", PRIMARY), ("Real naira, 2024 prices", SECOND)]) + [
        _year_band(x, 62),
        {"mark": {"type": "area", "interpolate": "monotone", "color": _grad(PRIMARY)}, "encoding": {"x": x, "y": dict(y, field="nominal")}},
        {"mark": {"type": "line", "interpolate": "monotone", "color": SECOND, "strokeWidth": 2}, "encoding": {"x": x, "y": dict(y, field="real")}},
        {"mark": {"type": "line", "interpolate": "monotone", "color": PRIMARY, "strokeWidth": 2.6}, "encoding": {"x": x, "y": dict(y, field="nominal")}},
        _hover_rule("_tm", x, tip, 62),
        _hover_dot(x, dict(y, field="real"), SECOND),
        _hover_dot(x, dict(y, field="nominal"), PRIMARY),
    ]}


def _rank_rows(step, start):
    """Row position per channel that closes up when the channel slicer drops some channels."""
    return [{"calculate": f"indexof({CHANNELS}, datum.channel)", "as": "_o"},
            {"window": [{"op": "dense_rank", "as": "_i"}], "sort": [{"field": "_o"}]},
            {"joinaggregate": [{"op": "max", "field": "_i", "as": "_ni"}]},
            {"calculate": start.replace("N", "datum._ni") + f" + (datum._i - 1) * {step}", "as": "_y"}]


def donut(center_expr, note_expr, value_fmt, prev_fmt):
    """Fields: channel, v (year in focus), p (year before), y. center_expr uses datum._tot; value_fmt uses datum.v, prev_fmt datum.p."""
    tot = [{"joinaggregate": [{"op": "sum", "field": "v", "as": "_tot"}]}, {"calculate": "datum.v / datum._tot", "as": "_s"},
           {"calculate": _lookup("channel", CH_LABEL), "as": "_n"}, {"calculate": "datum.v / datum.p - 1", "as": "_g"},
           {"calculate": value_fmt, "as": "_tv"}, {"calculate": prev_fmt, "as": "_tp"},
           {"calculate": "format(datum._s, datum._s < 0.001 ? '.2%' : '.1%')", "as": "_ts"}, {"calculate": _signed_pct("_g"), "as": "_tg"},
           {"calculate": "'' + datum.y", "as": "_ty"}, {"calculate": "'' + (datum.y - 1)", "as": "_tpy"}]
    cx, cy = 60, {"expr": "height / 2"}
    tip = [{"field": "_n", "title": "Channel"}, {"field": "_tv", "title": "In the year in focus"}, {"field": "_ts", "title": "Share of the total"},
           {"field": "_tp", "title": "A year earlier"}, {"field": "_tg", "title": "Change"}]
    op = {"condition": {"param": "hs", "empty": True, "value": 1}, "value": 0.28}
    Y = {"field": "_y", "type": "quantitative", "scale": None}
    return {"padding": 0, "transform": _rank_rows(48, "height / 2 - (N - 1) * 24") + tot, "layer": [
        {"params": [{"name": "hs", "select": {"type": "point", "fields": ["channel"], "on": "mouseover", "clear": "mouseout"}}],
         "mark": {"type": "arc", "innerRadius": 42, "outerRadius": 60, "padAngle": 0.02, "cornerRadius": 4, "x": cx, "y": cy, "stroke": "white", "strokeWidth": 0},
         "encoding": {"theta": {"field": "v", "type": "quantitative", "stack": True}, "order": {"field": "_o"},
                      "color": {"field": "channel", "scale": _ch_scale()}, "opacity": op, "tooltip": tip}},
        _first({"mark": {"type": "text", "x": cx, "y": {"expr": "height / 2 - 7"}, "fontSize": 13, "fontWeight": 600, "baseline": "middle"},
                "encoding": {"text": {"field": "_c"}}, "transform": [{"calculate": center_expr, "as": "_c"}]}),
        _first({"mark": {"type": "text", "x": cx, "y": {"expr": "height / 2 + 12"}, "fontSize": 10.5, "color": MUTED, "baseline": "middle"},
                "encoding": {"text": {"field": "_c"}}, "transform": [{"calculate": note_expr, "as": "_c"}]}),
        {"mark": {"type": "rect", "x": 128, "x2": {"expr": "width"}, "cornerRadius": 8, "fill": ROW_HOVER},
         "encoding": {"y": {"field": "_y0", "type": "quantitative", "scale": None}, "y2": {"field": "_y1"},
                      "fillOpacity": {"condition": {"param": "hs", "empty": False, "value": 0.07}, "value": 0}, "tooltip": tip},
         "transform": [{"calculate": "datum._y - 22", "as": "_y0"}, {"calculate": "datum._y + 23", "as": "_y1"}]},
        {"mark": {"type": "point", "filled": True, "shape": "circle", "size": 60, "x": 136},
         "encoding": {"y": Y, "color": {"field": "channel", "scale": _ch_scale()}, "opacity": op}},
        {"mark": {"type": "text", "x": 146, "align": "left", "baseline": "middle", "fontSize": 12, "fontWeight": 600, "yOffset": -1},
         "encoding": {"y": Y, "text": {"field": "_n"}}},
        {"transform": [{"calculate": "datum._tv + '  ·  ' + datum._ts", "as": "_t"}],
         "mark": {"type": "text", "x": 146, "align": "left", "baseline": "middle", "fontSize": 10.5, "color": MUTED, "yOffset": 16},
         "encoding": {"y": Y, "text": {"field": "_t"}}},
    ]}


def icon_list(row_h=52, start=8):
    """List rows like a transactions feed. Fields: k (sort), icon, tint, title, sub, val, tone (good|bad|neutral)."""
    base = [{"filter": "isValid(datum.title)"},
            {"window": [{"op": "row_number", "as": "_r"}], "sort": [{"field": "k"}]},
            {"calculate": f"{start} + {row_h / 2} + (datum._r - 1) * {row_h}", "as": "_y"},
            {"calculate": _lookup("icon", ICON), "as": "_p"},
            {"calculate": _lookup("tint", {k: v[0] for k, v in TINT.items()}), "as": "_bg"},
            {"calculate": _lookup("tint", {k: v[1] for k, v in TINT.items()}), "as": "_fg"},
            {"calculate": _lookup("tone", {"good": GOOD, "bad": BAD}, f"'{INK}'"), "as": "_tc"}]
    Y = {"field": "_y", "type": "quantitative", "scale": None}
    return {"padding": 0, "transform": base, "layer": [
        {"transform": [{"joinaggregate": [{"op": "max", "field": "_r", "as": "_n"}]}, {"filter": "datum._r < datum._n"}],
         "mark": {"type": "rule", "color": GRID, "x": 0, "x2": {"expr": "width"}, "yOffset": row_h / 2}, "encoding": {"y": Y}},
        {"mark": {"type": "point", "filled": True, "shape": "circle", "size": 1300, "x": 20}, "encoding": {"y": Y, "fill": {"field": "_bg", "scale": None}}},
        {"mark": {"type": "point", "filled": False, "size": 210, "strokeWidth": 1.7, "x": 20, "strokeCap": "round", "strokeJoin": "round"},
         "encoding": {"y": Y, "shape": {"field": "_p", "scale": None}, "stroke": {"field": "_fg", "scale": None}}},
        {"mark": {"type": "text", "x": 50, "align": "left", "baseline": "middle", "fontSize": 12, "fontWeight": 600, "yOffset": -8},
         "encoding": {"y": Y, "text": {"field": "title"}}},
        {"mark": {"type": "text", "x": 50, "align": "left", "baseline": "middle", "fontSize": 11, "color": MUTED, "yOffset": 9},
         "encoding": {"y": Y, "text": {"field": "sub"}}},
        {"mark": {"type": "text", "x": {"expr": "width - 2"}, "align": "right", "baseline": "middle", "fontSize": 13, "fontWeight": 600, "yOffset": -8},
         "encoding": {"y": Y, "text": {"field": "val"}, "color": {"field": "_tc", "scale": None}}},
    ]}


def multipliers():
    """Hero gradient panel + chain of multipliers. Fields: k, step, kind (up|fx), mult, plus n, r, u, y on every row."""
    XS = {"type": "log", "domain": {"unionWith": [0.55, 4.7]}, "range": [{"expr": "width * 0.44"}, {"expr": "width - 56"}]}
    grad = {"x1": 0, "y1": 0, "x2": 1, "y2": 1, "gradient": "linear", "stops": [{"offset": 0, "color": HERO[0]}, {"offset": 1, "color": HERO[1]}]}
    yy = {"field": "step", "type": "nominal", "sort": {"field": "k"}, "scale": {"range": [122, {"expr": "height"}], "paddingInner": 0.3}, "axis": None}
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
        _first({"mark": {"type": "rect", "x": 0, "x2": {"expr": "width"}, "y": 0, "y2": 102, "cornerRadius": 14, "fill": grad}}),
        _first({"mark": {"type": "text", "x": 18, "y": 22, "align": "left", "baseline": "middle", "fontSize": 11, "color": "white", "opacity": 0.85},
                "encoding": {"text": {"field": "_h"}}, "transform": [{"calculate": "'Core value, ' + datum.y + ' vs 2021'", "as": "_h"}]}),
        _first({"mark": {"type": "text", "x": 18, "y": 56, "align": "left", "baseline": "middle", "fontSize": 32, "fontWeight": 600, "color": "white"},
                "encoding": {"text": {"field": "_n"}}, "transform": [{"calculate": "format(datum.n, '.2f') + 'x'", "as": "_n"}]}),
        _first({"mark": {"type": "text", "x": 18, "y": 86, "align": "left", "baseline": "middle", "fontSize": 11, "color": "white", "opacity": 0.85},
                "encoding": W("in nominal naira")}),
        _first({"mark": {"type": "text", "x": {"expr": "width - 14"}, "y": 36, "align": "right", "baseline": "middle", "fontSize": 18, "fontWeight": 600, "color": "white"},
                "encoding": {"text": {"field": "_r"}}, "transform": [{"calculate": "format(datum.r, '.2f') + 'x'", "as": "_r"}]}),
        _first({"mark": {"type": "text", "x": {"expr": "width - 14"}, "y": 54, "align": "right", "baseline": "middle", "fontSize": 10.5, "color": "white", "opacity": 0.85},
                "encoding": W("after inflation")}),
        _first({"mark": {"type": "text", "x": {"expr": "width - 14"}, "y": 76, "align": "right", "baseline": "middle", "fontSize": 18, "fontWeight": 600, "color": "white"},
                "encoding": {"text": {"field": "_u"}}, "transform": [{"calculate": "format(datum.u, '.2f') + 'x'", "as": "_u"}]}),
        _first({"mark": {"type": "text", "x": {"expr": "width - 14"}, "y": 94, "align": "right", "baseline": "middle", "fontSize": 10.5, "color": "white", "opacity": 0.85},
                "encoding": W("in US dollars")}),
        {"mark": {"type": "text", "x": 0, "align": "left", "baseline": "middle", "fontSize": 11.5, "color": INK}, "encoding": {"y": yy, "text": {"field": "step"}, "tooltip": tip}},
        {"mark": {"type": "rule", "color": MULT_AXIS, "y": 116, "y2": {"expr": "height"}}, "encoding": {"x": {"datum": 1, "type": "quantitative", "scale": XS}}},
        {"params": [{"name": "hm", "select": {"type": "point", "fields": ["k"], "on": "mouseover", "clear": "mouseout"}}],
         "mark": {"type": "bar", "cornerRadius": 4, "height": {"band": 0.56}},
         "encoding": {"y": yy, "x": xx, "x2": {"datum": 1}, "color": {"value": col}, "tooltip": tip,
                      "opacity": {"condition": {"param": "hm", "empty": True, "value": 1}, "value": 0.4}}},
        {"transform": [{"filter": "datum.mult >= 1"}],
         "mark": {"type": "text", "align": "left", "dx": 6, "fontSize": 11.5, "fontWeight": 600}, "encoding": {"y": yy, "x": xx, "text": {"field": "_tm"}}},
        {"transform": [{"filter": "datum.mult < 1"}],
         "mark": {"type": "text", "align": "left", "dx": 6, "fontSize": 11.5, "fontWeight": 600}, "encoding": {"y": yy, "x": {"datum": 1, "type": "quantitative", "scale": XS}, "text": {"field": "_tm"}}},
    ]}


def scorecard():
    """Per-channel table. Fields: channel, v (₦tn, year in focus), share, n (bn payments), yoy, tk (₦k real ticket), y."""
    base = _rank_rows(38, "48") + [
        {"calculate": _lookup("channel", CH_LABEL), "as": "_n"},
        {"calculate": _lookup("channel", {k: ICON[v] for k, v in CH_ICON.items()}), "as": "_p"},
        {"calculate": _lookup("channel", dict(zip(CHANNELS, CH_COLOR))), "as": "_c"},
        {"calculate": "'₦' + format(datum.v, ',.2f') + 'tn'", "as": "_tv"},
        {"calculate": "format(datum.share, '.1%')", "as": "_ts"},
        {"calculate": "(datum.n < 0.1 ? format(datum.n * 1000, ',.0f') + 'm' : format(datum.n, ',.2f') + 'bn')", "as": "_tn"},
        {"calculate": "'₦' + format(datum.tk, ',.1f') + 'k'", "as": "_tk"},
        {"calculate": _signed_pct("yoy"), "as": "_ty"}]
    Y = {"field": "_y", "type": "quantitative", "scale": None}
    tip = [{"field": "_n", "title": "Channel"}, {"field": "_tv", "title": "Value"}, {"field": "_ts", "title": "Share of core value"},
           {"field": "_tn", "title": "Payments"}, {"field": "_tk", "title": "Average payment, 2024 prices"}, {"field": "_ty", "title": "Value vs a year earlier"}]
    hdr = lambda e, x, a: _first({"mark": {"type": "text", "x": x, "y": 12, "align": a, "baseline": "middle", "fontSize": 10, "color": FAINT, "fontWeight": 600},
                                  "encoding": {"text": {"field": "_h"}}, "transform": [{"calculate": e, "as": "_h"}]})
    return {"padding": 0, "transform": base, "layer": [
        hdr("'CHANNEL'", 0, "left"), hdr(f"{YR} + ' VALUE'", {"expr": "width - 78"}, "right"), hdr(f"'VS ' + {PY}", {"expr": "width - 2"}, "right"),
        _first({"mark": {"type": "rule", "color": GRID, "x": 0, "x2": {"expr": "width"}}, "encoding": {"y": {"value": 27}}}),
        {"params": [{"name": "hr", "select": {"type": "point", "fields": ["channel"], "on": "mouseover", "clear": "mouseout"}}],
         "mark": {"type": "rect", "x": -6, "x2": {"expr": "width + 4"}, "cornerRadius": 8, "fill": ROW_HOVER},
         "encoding": {"y": {"field": "_y0", "type": "quantitative", "scale": None}, "y2": {"field": "_y1"}, "tooltip": tip,
                      "fillOpacity": {"condition": {"param": "hr", "empty": False, "value": 0.07}, "value": 0}},
         "transform": [{"calculate": "datum._y - 19", "as": "_y0"}, {"calculate": "datum._y + 19", "as": "_y1"}]},
        {"mark": {"type": "point", "filled": True, "shape": "circle", "size": 1000, "x": 16, "opacity": 0.14}, "encoding": {"y": Y, "fill": {"field": "_c", "scale": None}}},
        {"mark": {"type": "point", "filled": False, "size": 150, "strokeWidth": 1.6, "x": 16, "strokeCap": "round", "strokeJoin": "round"},
         "encoding": {"y": Y, "shape": {"field": "_p", "scale": None}, "stroke": {"field": "_c", "scale": None}}},
        {"mark": {"type": "text", "x": 42, "align": "left", "baseline": "middle", "fontSize": 12.5, "fontWeight": 600, "yOffset": -7}, "encoding": {"y": Y, "text": {"field": "_n"}}},
        {"transform": [{"calculate": "(datum.n < 0.1 ? format(datum.n * 1000, ',.0f') + 'm' : format(datum.n, ',.1f') + 'bn') + ' payments'", "as": "_t"}],
         "mark": {"type": "text", "x": 42, "align": "left", "baseline": "middle", "fontSize": 10.5, "color": MUTED, "yOffset": 9}, "encoding": {"y": Y, "text": {"field": "_t"}}},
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
         "mark": {"type": "bar", "cornerRadiusEnd": 3},
         "encoding": {"x": x, "y": y, "y2": {"datum": 0}, "tooltip": tip,
                      "color": {"condition": {"test": "datum.g >= 0", "value": BAR_UP}, "value": BAR_DOWN},
                      "opacity": {"condition": [{"param": "hb", "empty": False, "value": 1}, {"test": "datum._sel", "value": 0.95}], "value": 0.42}}},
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
        {"mark": {"type": "area", "interpolate": "monotone", "stroke": "white", "strokeWidth": 1.2, "opacity": 0.92},
         "encoding": {"x": x, "y": {"field": "_y0", "type": "quantitative", "scale": yscale, "axis": {"labelAlign": "right", "labelBaseline": "middle", "labelPadding": 6, "labelOffset": 0, "format": ".0%", "tickCount": 4}}, "y2": {"field": "_y1"},
                      "color": {"field": "channel", "scale": _ch_scale()}, "order": {"field": "_o"}}},
        {"transform": [{"joinaggregate": [{"op": "max", "field": "_tm", "as": "_last"}]},
                       {"filter": "datum._tm == datum._last && datum.channel != 'CHEQUE'"},
                       {"calculate": "(datum._y0 + datum._y1) / 2", "as": "_mid"},
                       {"calculate": _lookup("channel", CH_LABEL) + " + ' ' + format(datum._y1 - datum._y0, '.0%')", "as": "_t"}],
         "mark": {"type": "text", "align": "left", "dx": 8, "fontSize": 11, "fontWeight": 600},
         "encoding": {"x": x, "y": {"field": "_mid", "type": "quantitative", "scale": yscale}, "text": {"field": "_t"}, "color": {"field": "channel", "scale": _ch_scale()}}},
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
           {"calculate": "datum.channel == 'ATM' ? -7 : datum.channel == 'MOBILE' ? 7 : 0", "as": "_dy"}]
    piv = [{"pivot": "channel", "value": "t", "groupby": ["year"]},
           {"calculate": "datum.year == 2026 ? 'Jan–Mar 2026' : '' + datum.year", "as": "_tY"}] + [
           {"calculate": f"isValid(datum.{c}) ? '₦' + format(datum.{c}, ',.1f') + 'k' : '–'", "as": f"_t{c}"} for c in lines]
    tip = [{"field": "_tY", "title": "Year"}] + [{"field": f"_t{c}", "title": CH_LABEL[c]} for c in lines]
    return {"padding": {"left": 0, "right": 52, "top": 6, "bottom": 0}, "transform": [{"filter": "datum.channel != 'CHEQUE'"}], "layer": [
        _first({"mark": {"type": "rule", "color": PRIMARY, "opacity": 0.35, "strokeDash": [2, 3]}, "encoding": {"x": dict(x, field="y")}}),
        {"mark": {"type": "line", "interpolate": "monotone", "strokeWidth": 2.2}, "encoding": {"x": x, "y": y, "color": col}},
        {"mark": {"type": "point", "filled": True, "size": 34, "stroke": "white", "strokeWidth": 1.2, "opacity": 1}, "encoding": {"x": x, "y": y, "color": col}},
        {"transform": [{"filter": {"param": "hover", "empty": False}}],
         "mark": {"type": "point", "filled": True, "size": 90, "stroke": "white", "strokeWidth": 2, "opacity": 1}, "encoding": {"x": x, "y": y, "color": col}},
        {"transform": lab, "mark": {"type": "text", "align": "left", "dx": 8, "fontSize": 11, "fontWeight": 600},
         "encoding": {"x": x, "y": y, "text": {"field": "_t"}, "color": col, "yOffset": {"field": "_dy", "scale": None}}},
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
        {"mark": {"type": "area", "interpolate": "monotone", "color": _grad(color, 0.02, 0.28)}, "encoding": {"x": x, "y": y}},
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
        "k10": kpi_tile(L("Nominal value"), "naira", "teal", NTN),
        "k11": kpi_tile(L("Real value, in 2024 prices"), "naira", "purple", NTN, size="big"),
        "k12": kpi_tile(L("US dollar value"), "dollar", "blue", "'$' + format(datum.v, ',.1f') + 'bn'"),
        "k13": kpi_tile(L("Payments"), "swap", "teal", "format(datum.v, ',.1f') + 'bn'"),
        "k14": kpi_tile(L("Real avg payment"), "receipt", "purple", "'₦' + format(datum.v, ',.1f') + 'k'"),
        "k20": kpi_tile(L("Web share of value"), "pie", "teal", "format(datum.v, '.1%')", unit="pp", tone="neutral"),
        "k21": kpi_tile(L("POS + mobile share"), "card", "blue", "format(datum.v, '.1%')", unit="pp", size="big"),
        "k22": kpi_tile(L("POS payments"), "card", "teal", "format(datum.v, ',.1f') + 'bn'"),
        "k23": kpi_tile(L("Mobile payments"), "phone", "blue", "format(datum.v, ',.1f') + 'bn'"),
        "k24": kpi_tile(L("Naira per US dollar"), "dollar", "purple", "'₦' + format(datum.v, ',.0f')", f"'avg vs ' + {PY}", tone="up_bad"),
        "a1": value_area(),
        "b1": donut("'₦' + format(datum._tot, ',.1f') + 'tn'", f"{YR} + ' value'", NTN, "'₦' + format(datum.p, ',.1f') + 'tn'"),
        "c1": icon_list(),
        "d1": multipliers(),
        "e1": scorecard(),
        "f1": yoy_bars(),
        "a2": share_area(),
        "b2": donut("format(datum._tot, ',.1f') + 'bn'", f"{YR} + ' payments'", NBN, NBN.replace("datum.v", "datum.p")),
        "c2": icon_list(),
        "d2": ticket_lines(),
        "e2": mini_area("cpi", CPI_C, "format(datum.hv, ',.1f')", f"'Dec ' + {YR} + ' vs Dec ' + {PY}", "CPI (2024 = 100)",
                        "format(datum.cpi, ',.1f')", tone="up_bad"),
        "f2": mini_area("fx", FX_C, "'₦' + format(datum.hv, ',.0f')", f"{YR} + ' avg vs ' + {PY}", "Naira per US dollar",
                        "'₦' + format(datum.fx, ',.1f')", tone="up_bad", prefix="₦"),
    }
    for k, f in NULLSAFE.items():
        s[k] = dict(s[k], transform=[{"filter": f"isValid(datum.{f})"}] + s[k].get("transform", []))
    return s
