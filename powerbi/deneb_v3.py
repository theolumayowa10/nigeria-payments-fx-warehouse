"""Vega-Lite specs for the v3 report (glass teal look). Shared by the HTML mockup and the
Deneb visuals in the PBIP. Every visual draws its own header/legend so it renders the same
in Power BI and in a browser. Positions are in pixels inside the visual."""

FONT = "Segoe UI, Inter, Helvetica Neue, Arial, sans-serif"
INK, MUTED, FAINT, GRID = "#14302C", "#76888A", "#A9B6B7", "#EAF0F0"
TEAL, TEAL_2, BLUE, PURPLE = "#0D9488", "#3FBFB0", "#6383E8", "#9C7DE8"
GOOD, BAD, NEUTRAL = "#17945F", "#E04F5F", "#76888A"
CHANNELS = ["WEB", "MOBILE", "POS", "ATM", "CHEQUE"]
CH_LABEL = {"WEB": "Web transfers", "MOBILE": "Mobile app", "POS": "POS", "ATM": "ATM", "CHEQUE": "Cheque"}
CH_COLOR = ["#0D9488", "#6383E8", "#3FBFB0", "#9C7DE8", "#D9A13B"]
TINT = {"teal": ("#DDF3F0", TEAL), "blue": ("#E4EAFC", "#4F70DD"), "purple": ("#EEE7FC", "#8463DA"),
        "red": ("#FCE6E8", BAD), "amber": ("#FBF0DA", "#B7822A")}

# Line icons drawn in a [-1, 1] box (Vega custom symbol paths).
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

CONFIG = {
    "font": FONT, "background": None, "view": {"stroke": None},
    "axis": {"labelColor": MUTED, "labelFontSize": 10.5, "domain": False, "ticks": False,
             "gridColor": GRID, "title": None, "labelPadding": 6},
    "axisX": {"grid": False, "domain": True, "domainColor": GRID},
    "axisY": {"labelAlign": "left", "labelBaseline": "bottom", "labelPadding": 0, "tickSize": 0, "labelOffset": -2, "labelFontSize": 10},
    "legend": {"disable": True},
    "text": {"font": FONT, "color": INK},
}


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


def _delta_text(field, unit):
    if unit == "pp":
        num = f"format(abs(datum.{field}) * 100, '.1f') + ' pp'"
    elif unit == "x":
        num = f"format(datum.{field}, '.2f') + 'x'"
    else:
        num = f"format(abs(datum.{field}), '.1%')"
    return f"(datum.{field} >= 0 ? '↑ ' : '↓ ') + {num}"


def _delta_color(field, tone):
    if tone == "neutral":
        return NEUTRAL
    good, bad = (GOOD, BAD) if tone == "up_good" else (BAD, GOOD)
    return {"expr": f"datum.{field} >= 0 ? '{good}' : '{bad}'"}


def header(value_expr, delta_unit="pct", tone="up_good", note="", legend=None, y=14, hx=0):
    """Big number + delta + note at the top of a chart; dataset fields hv, hd (repeated measures)."""
    X = lambda f: {"field": f, "type": "quantitative", "scale": None}
    calc = [{"calculate": value_expr, "as": "_hv"}, {"calculate": _delta_text("hd", delta_unit), "as": "_hd"},
            {"calculate": f"length(datum._hv) * 13.6 + 12 + {hx}", "as": "_x1"}, {"calculate": "datum._x1 + length(datum._hd) * 7 + 12", "as": "_x2"}]
    sub = [
        {"mark": {"type": "text", "x": hx, "y": y, "align": "left", "baseline": "middle", "fontSize": 24, "fontWeight": 700, "color": INK},
         "encoding": {"text": {"field": "_hv"}}},
        {"mark": {"type": "text", "y": y + 1, "align": "left", "baseline": "middle", "fontSize": 12, "fontWeight": 600, "color": _delta_color("hd", tone)},
         "encoding": {"x": X("_x1"), "text": {"field": "_hd"}}},
    ]
    if note:
        sub.append({"mark": {"type": "text", "y": y + 1, "align": "left", "baseline": "middle", "fontSize": 11, "color": MUTED},
                    "encoding": {"x": X("_x2"), "text": {"value": note}}})
    if legend:
        off = 5
        for lab, col in legend:
            sub.append({"mark": {"type": "point", "filled": True, "size": 46, "shape": "circle", "color": col, "opacity": 1, "x": off, "y": y + 28}})
            sub.append({"mark": {"type": "text", "x": off + 9, "y": y + 28, "align": "left", "baseline": "middle", "fontSize": 11, "color": MUTED},
                        "encoding": {"text": {"value": lab}}})
            off += len(lab) * 6.2 + 30
    return [_first({"transform": calc, "layer": sub})]


def kpi_tile(label, icon, tint, value_expr, cmp="vs 2024", unit="pct", tone="up_good"):
    bg, fg = TINT[tint]
    return {"padding": 0, "layer": [
        {"mark": {"type": "point", "filled": True, "shape": "circle", "size": 2000, "color": bg, "x": 40, "y": 46}},
        {"mark": {"type": "point", "filled": False, "shape": ICON[icon], "size": 330, "stroke": fg, "strokeWidth": 1.8, "x": 40, "y": 46, "strokeCap": "round", "strokeJoin": "round"}},
        {"mark": {"type": "text", "x": 76, "y": 34, "align": "left", "baseline": "middle", "fontSize": 11.5, "color": MUTED}, "encoding": {"text": {"value": label}}},
        {"mark": {"type": "text", "x": 76, "y": 60, "align": "left", "baseline": "middle", "fontSize": 22, "fontWeight": 700, "color": INK},
         "encoding": {"text": {"field": "_v"}}, "transform": [{"calculate": value_expr, "as": "_v"}]},
        {"mark": {"type": "text", "x": 76, "y": 96, "align": "left", "baseline": "middle", "fontSize": 11.5, "fontWeight": 600, "color": _delta_color("d", tone)},
         "encoding": {"text": {"field": "_d"}}, "transform": [{"calculate": _delta_text("d", unit), "as": "_d"}]},
        {"mark": {"type": "text", "x": {"expr": "width - 16"}, "y": 96, "align": "right", "baseline": "middle", "fontSize": 10.5, "color": FAINT},
         "encoding": {"text": {"value": cmp}}},
    ]}


def value_area():
    """Monthly core value, nominal (area) and real 2024 naira (line). Fields: month, nominal, real (₦tn), hv, hd, hw."""
    x = {"field": "month", "type": "temporal", "axis": {"format": "%Y", "tickCount": "year", "labelColor": MUTED}}
    y = {"type": "quantitative", "scale": {"range": [{"expr": "height"}, 66]}, "axis": {"tickCount": 4, "labelExpr": "'₦' + datum.label + 'tn'"}}
    grad = {"x1": 1, "y1": 1, "x2": 1, "y2": 0, "gradient": "linear",
            "stops": [{"offset": 0, "color": "rgba(13,148,136,0.02)"}, {"offset": 1, "color": "rgba(13,148,136,0.30)"}]}
    pick = "datum.month == datetime(2025, 11, 1) || month(datum.month) == 11 && year(datum.month) == 2025"
    return {"padding": {"left": 2, "right": 8, "top": 2, "bottom": 2}, "layer": header(
        "'₦' + format(datum.hv, ',.1f') + 'tn'", note="2025 vs 2024",
        legend=[("Nominal naira", TEAL), ("Real naira, 2024 prices", BLUE)]) + [
        # invisible point stretches the y domain so the callout never leaves the plot
        {"transform": [{"joinaggregate": [{"op": "max", "field": "nominal", "as": "_m"}]}, {"calculate": "datum._m * 1.22", "as": "_top"}],
         "mark": {"type": "point", "opacity": 0}, "encoding": {"x": x, "y": dict(y, field="_top")}},
        {"mark": {"type": "area", "interpolate": "monotone", "color": grad}, "encoding": {"x": x, "y": dict(y, field="nominal")}},
        {"mark": {"type": "line", "interpolate": "monotone", "color": BLUE, "strokeWidth": 2}, "encoding": {"x": x, "y": dict(y, field="real")}},
        {"mark": {"type": "line", "interpolate": "monotone", "color": TEAL, "strokeWidth": 2.6}, "encoding": {"x": x, "y": dict(y, field="nominal")}},
        {"transform": [{"filter": pick}], "mark": {"type": "rule", "color": "#BFDCD8", "strokeDash": [3, 3]},
         "encoding": {"x": x, "y": dict(y, field="nominal"), "y2": {"datum": 0}}},
        {"transform": [{"filter": pick}], "mark": {"type": "point", "filled": True, "fill": "white", "stroke": TEAL, "strokeWidth": 2.6, "size": 80, "opacity": 1},
         "encoding": {"x": x, "y": dict(y, field="nominal")}},
        {"transform": [{"filter": pick}], "mark": {"type": "point", "filled": True, "fill": "white", "stroke": "#DCE8E7", "strokeWidth": 1, "opacity": 1, "size": 8100,
                                                 "shape": "M-1,-0.33Q-1,-0.45 -0.88,-0.45L0.88,-0.45Q1,-0.45 1,-0.33L1,0.33Q1,0.45 0.88,0.45L0.12,0.45L0,0.58L-0.12,0.45L-0.88,0.45Q-1,0.45 -1,0.33Z",
                                                 "yOffset": -40}, "encoding": {"x": x, "y": dict(y, field="nominal")}},
        {"transform": [{"filter": pick}], "mark": {"type": "text", "fontSize": 10, "color": MUTED, "yOffset": -49},
         "encoding": {"x": x, "y": dict(y, field="nominal"), "text": {"value": "Dec 2025"}}},
        {"transform": [{"filter": pick}, {"calculate": "'₦' + format(datum.nominal, ',.1f') + 'tn'", "as": "_t"}],
         "mark": {"type": "text", "fontSize": 12.5, "fontWeight": 700, "color": INK, "yOffset": -33},
         "encoding": {"x": x, "y": dict(y, field="nominal"), "text": {"field": "_t"}}},
    ]}


def donut(center_expr, center_note, value_fmt):
    """Fields: channel, v. center_expr uses datum._tot; value_fmt uses datum.v."""
    order = [{"calculate": f"indexof({CHANNELS}, datum.channel)", "as": "_o"}]
    tot = [{"joinaggregate": [{"op": "sum", "field": "v", "as": "_tot"}]}, {"calculate": "datum.v / datum._tot", "as": "_s"}]
    cx, cy = 72, {"expr": "height / 2"}
    rows = order + tot + [{"calculate": "height / 2 - 96 + datum._o * 48", "as": "_y"}]
    return {"padding": 0, "transform": order + tot, "layer": [
        {"mark": {"type": "arc", "innerRadius": 50, "outerRadius": 72, "padAngle": 0.02, "cornerRadius": 4, "x": cx, "y": cy},
         "encoding": {"theta": {"field": "v", "type": "quantitative", "stack": True}, "order": {"field": "_o"},
                      "color": {"field": "channel", "scale": _ch_scale()}}},
        _first({"mark": {"type": "text", "x": cx, "y": {"expr": "height / 2 - 7"}, "fontSize": 15, "fontWeight": 700, "baseline": "middle"},
                "encoding": {"text": {"field": "_c"}}, "transform": [{"calculate": center_expr, "as": "_c"}]}),
        _first({"mark": {"type": "text", "x": cx, "y": {"expr": "height / 2 + 12"}, "fontSize": 10.5, "color": MUTED, "baseline": "middle"},
                "encoding": {"text": {"value": center_note}}}),
        {"transform": rows[2:], "mark": {"type": "point", "filled": True, "shape": "circle", "size": 60, "x": 160},
         "encoding": {"y": {"field": "_y", "type": "quantitative", "scale": None}, "color": {"field": "channel", "scale": _ch_scale()}}},
        {"transform": rows[2:] + [{"calculate": _lookup("channel", CH_LABEL), "as": "_n"}],
         "mark": {"type": "text", "x": 170, "align": "left", "baseline": "middle", "fontSize": 12, "fontWeight": 600, "yOffset": -1},
         "encoding": {"y": {"field": "_y", "type": "quantitative", "scale": None}, "text": {"field": "_n"}}},
        {"transform": rows[2:] + [{"calculate": value_fmt + " + '  ·  ' + format(datum._s, datum._s < 0.001 ? '.2%' : '.1%')", "as": "_t"}],
         "mark": {"type": "text", "x": 170, "align": "left", "baseline": "middle", "fontSize": 10.5, "color": MUTED, "yOffset": 16},
         "encoding": {"y": {"field": "_y", "type": "quantitative", "scale": None}, "text": {"field": "_t"}}},
    ]}


def icon_list(row_h=52, start=8):
    """List rows like a transactions feed. Fields: k (sort), icon, tint, title, sub, val, tone (good|bad|neutral)."""
    base = [{"window": [{"op": "row_number", "as": "_r"}], "sort": [{"field": "k"}]},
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
        {"mark": {"type": "text", "x": {"expr": "width - 2"}, "align": "right", "baseline": "middle", "fontSize": 13, "fontWeight": 700},
         "encoding": {"y": Y, "text": {"field": "val"}, "color": {"field": "_tc", "scale": None}}},
    ]}


def multipliers():
    """Hero gradient panel + chain of multipliers. Fields: k, step, mult, kind (up|down|fx|total), plus hero fields n, r, u on every row."""
    XS = {"type": "log", "domain": [0.55, 4.7], "range": [{"expr": "width * 0.44"}, {"expr": "width - 56"}]}
    grad = {"x1": 0, "y1": 0, "x2": 1, "y2": 1, "gradient": "linear", "stops": [{"offset": 0, "color": "#0B7D73"}, {"offset": 1, "color": "#3FBFB0"}]}
    yy = {"field": "step", "type": "nominal", "sort": {"field": "k"}, "scale": {"range": [122, {"expr": "height"}], "paddingInner": 0.3}, "axis": None}
    xx = {"field": "mult", "type": "quantitative", "scale": XS, "axis": None}
    col = {"expr": f"datum.kind == 'down' ? '#F3A6AE' : datum.kind == 'fx' ? '#AFC0F4' : '#8FD6CD'"}
    return {"padding": {"left": 0, "right": 0, "top": 0, "bottom": 0}, "layer": [
        _first({"mark": {"type": "rect", "x": 0, "x2": {"expr": "width"}, "y": 0, "y2": 102, "cornerRadius": 14, "fill": grad}}),
        _first({"mark": {"type": "text", "x": 18, "y": 22, "align": "left", "baseline": "middle", "fontSize": 11, "color": "white", "opacity": 0.85},
                "encoding": {"text": {"value": "Core value, 2025 vs 2021"}}}),
        _first({"mark": {"type": "text", "x": 18, "y": 56, "align": "left", "baseline": "middle", "fontSize": 32, "fontWeight": 700, "color": "white"},
                "encoding": {"text": {"field": "_n"}}, "transform": [{"calculate": "format(datum.n, '.2f') + 'x'", "as": "_n"}]}),
        _first({"mark": {"type": "text", "x": 18, "y": 86, "align": "left", "baseline": "middle", "fontSize": 11, "color": "white", "opacity": 0.85},
                "encoding": {"text": {"value": "in nominal naira"}}}),
        _first({"mark": {"type": "text", "x": {"expr": "width - 14"}, "y": 36, "align": "right", "baseline": "middle", "fontSize": 18, "fontWeight": 700, "color": "white"},
                "encoding": {"text": {"field": "_r"}}, "transform": [{"calculate": "format(datum.r, '.2f') + 'x'", "as": "_r"}]}),
        _first({"mark": {"type": "text", "x": {"expr": "width - 14"}, "y": 54, "align": "right", "baseline": "middle", "fontSize": 10.5, "color": "white", "opacity": 0.85},
                "encoding": {"text": {"value": "after inflation"}}}),
        _first({"mark": {"type": "text", "x": {"expr": "width - 14"}, "y": 76, "align": "right", "baseline": "middle", "fontSize": 18, "fontWeight": 700, "color": "white"},
                "encoding": {"text": {"field": "_u"}}, "transform": [{"calculate": "format(datum.u, '.2f') + 'x'", "as": "_u"}]}),
        _first({"mark": {"type": "text", "x": {"expr": "width - 14"}, "y": 94, "align": "right", "baseline": "middle", "fontSize": 10.5, "color": "white", "opacity": 0.85},
                "encoding": {"text": {"value": "in US dollars"}}}),
        {"mark": {"type": "text", "x": 0, "align": "left", "baseline": "middle", "fontSize": 11.5, "color": INK}, "encoding": {"y": yy, "text": {"field": "step"}}},
        {"mark": {"type": "rule", "color": "#C9D6D5", "y": 116, "y2": {"expr": "height"}}, "encoding": {"x": {"datum": 1, "type": "quantitative", "scale": XS}}},
        {"mark": {"type": "bar", "cornerRadius": 4, "height": {"band": 0.56}}, "encoding": {"y": yy, "x": xx, "x2": {"datum": 1}, "color": {"value": col}}},
        {"transform": [{"calculate": "(datum.kind == 'fx' ? '÷ ' : '× ') + format(datum.mult, '.2f') + 'x'", "as": "_t"}, {"filter": "datum.mult >= 1"}],
         "mark": {"type": "text", "align": "left", "dx": 6, "fontSize": 11.5, "fontWeight": 600}, "encoding": {"y": yy, "x": xx, "text": {"field": "_t"}}},
        {"transform": [{"calculate": "'× ' + format(datum.mult, '.2f') + 'x'", "as": "_t"}, {"filter": "datum.mult < 1"}],
         "mark": {"type": "text", "align": "left", "dx": 6, "fontSize": 11.5, "fontWeight": 600}, "encoding": {"y": yy, "x": {"datum": 1, "type": "quantitative", "scale": XS}, "text": {"field": "_t"}}},
    ]}


def scorecard():
    """Per-channel table. Fields: channel, v (₦tn 2025), share, n (bn payments), yoy."""
    base = [{"calculate": f"indexof({CHANNELS}, datum.channel)", "as": "_o"},
            {"calculate": "30 + 21 + datum._o * 42", "as": "_y"},
            {"calculate": _lookup("channel", CH_LABEL), "as": "_n"},
            {"calculate": _lookup("channel", {k: ICON[v] for k, v in CH_ICON.items()}), "as": "_p"},
            {"calculate": _lookup("channel", dict(zip(CHANNELS, CH_COLOR))), "as": "_c"}]
    Y = {"field": "_y", "type": "quantitative", "scale": None}
    hdr = lambda t, x, a: _first({"mark": {"type": "text", "x": x, "y": 12, "align": a, "baseline": "middle", "fontSize": 10, "color": FAINT, "fontWeight": 600},
                                  "encoding": {"text": {"value": t}}})
    return {"padding": 0, "transform": base, "layer": [
        hdr("CHANNEL", 0, "left"), hdr("2025 VALUE", {"expr": "width - 78"}, "right"), hdr("VS 2024", {"expr": "width - 2"}, "right"),
        _first({"mark": {"type": "rule", "color": GRID, "x": 0, "x2": {"expr": "width"}}, "encoding": {"y": {"value": 27}}}),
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
    """Monthly real growth vs same month a year earlier. Fields: m ('YYYY-MM'), g, hv, hd."""
    x = {"field": "m", "type": "ordinal", "scale": {"paddingInner": 0.38, "paddingOuter": 0.1},
         "axis": {"labelExpr": "substring(datum.value, 5) == '01' ? substring(datum.value, 0, 4) : ''", "labelAngle": 0, "domain": False, "labelOverlap": False}}
    y = {"field": "g", "type": "quantitative", "scale": {"range": [{"expr": "height"}, 48]}, "axis": {"format": ".0%", "tickCount": 4}}
    return {"padding": {"left": 0, "right": 4, "top": 2, "bottom": 0}, "layer": [
        _first({"mark": {"type": "text", "x": 0, "y": 14, "align": "left", "baseline": "middle", "fontSize": 24, "fontWeight": 700},
                "encoding": {"text": {"field": "_t"}}, "transform": [{"calculate": "(datum.hv < 0 ? '−' : '+') + format(abs(datum.hv), '.1%')", "as": "_t"}]}),
        _first({"mark": {"type": "text", "x": 88, "y": 15, "align": "left", "baseline": "middle", "fontSize": 11, "color": MUTED},
                "encoding": {"text": {"value": "real growth in 2025"}}}),
        {"mark": {"type": "bar", "cornerRadiusEnd": 3}, "encoding": {"x": x, "y": y, "y2": {"datum": 0},
                                                                     "color": {"condition": {"test": "datum.g >= 0", "value": TEAL_2}, "value": "#F08A95"},
                                                                     "tooltip": [{"field": "m", "title": "Month"}, {"field": "g", "format": ".1%", "title": "Real growth vs a year earlier"}]}},
        {"mark": {"type": "rule", "color": "#B8C7C6"}, "encoding": {"y": {"datum": 0}}},
    ]}


def share_area():
    """Monthly share of core payments (count) by channel, 100% stacked. Fields: month, channel, n, hv, hd."""
    x = {"field": "month", "type": "temporal", "axis": {"format": "%Y", "tickCount": "year"}}
    st = [{"calculate": f"indexof({CHANNELS}, datum.channel)", "as": "_o"},
          {"calculate": "year(datum.month)", "as": "_yr"},
          {"calculate": "datum._yr == 2025 ? datum.n : 0", "as": "_a5"}, {"calculate": "datum._yr == 2024 ? datum.n : 0", "as": "_a4"},
          {"calculate": "(datum.channel == 'POS' || datum.channel == 'MOBILE') ? datum._a5 : 0", "as": "_p5"},
          {"calculate": "(datum.channel == 'POS' || datum.channel == 'MOBILE') ? datum._a4 : 0", "as": "_p4"},
          {"joinaggregate": [{"op": "sum", "field": f, "as": "_s" + f} for f in ["_a5", "_a4", "_p5", "_p4"]]},
          {"calculate": "datum._s_p5 / datum._s_a5", "as": "hv"}, {"calculate": "datum.hv - datum._s_p4 / datum._s_a4", "as": "hd"},
          {"stack": "n", "groupby": ["month"], "sort": [{"field": "_o", "order": "descending"}], "offset": "normalize", "as": ["_y0", "_y1"]}]
    return {"padding": {"left": 0, "right": 4, "top": 2, "bottom": 2}, "transform": st, "layer": header(
        "format(datum.hv, '.1%')", "pp", note="POS + mobile share, vs 2024", hx=-34) + [
        {"mark": {"type": "area", "interpolate": "monotone", "stroke": "white", "strokeWidth": 1.2, "opacity": 0.92},
         "encoding": {"x": x, "y": {"field": "_y0", "type": "quantitative", "scale": {"range": [{"expr": "height"}, 48]}, "axis": {"labelAlign": "right", "labelBaseline": "middle", "labelPadding": 6, "labelOffset": 0, "format": ".0%", "tickCount": 4}}, "y2": {"field": "_y1"},
                      "color": {"field": "channel", "scale": _ch_scale()}, "order": {"field": "_o"}}},
        {"transform": [{"calculate": "time(datum.month)", "as": "_tm"}, {"joinaggregate": [{"op": "max", "field": "_tm", "as": "_last"}]},
                       {"filter": "datum._tm == datum._last && datum.channel != 'CHEQUE'"},
                       {"calculate": "(datum._y0 + datum._y1) / 2", "as": "_mid"},
                       {"calculate": _lookup("channel", CH_LABEL) + " + ' ' + format(datum._y1 - datum._y0, '.0%')", "as": "_t"}],
         "mark": {"type": "text", "align": "left", "dx": 8, "fontSize": 11, "fontWeight": 600},
         "encoding": {"x": x, "y": {"field": "_mid", "type": "quantitative", "scale": {"range": [{"expr": "height"}, 48]}}, "text": {"field": "_t"}, "color": {"field": "channel", "scale": _ch_scale()}}},
    ]}


def ticket_lines():
    """Real average ticket by channel (₦k, 2024 prices). Fields: year, channel, t."""
    x = {"field": "year", "type": "ordinal", "axis": {"labelAngle": 0, "labelExpr": "datum.value == 2026 ? '26 Q1' : datum.value"}}
    y = {"field": "t", "type": "quantitative", "axis": {"labelAlign": "right", "labelBaseline": "middle", "labelPadding": 6, "labelOffset": 0, "tickCount": 4, "labelExpr": "'₦' + datum.label + 'k'"}}
    col = {"field": "channel", "scale": _ch_scale()}
    lab = [{"filter": "datum.year == 2026"}, {"calculate": _lookup("channel", {"WEB": "Web", "MOBILE": "Mobile", "POS": "POS", "ATM": "ATM"}), "as": "_t"},
           {"calculate": "datum.channel == 'ATM' ? -7 : datum.channel == 'MOBILE' ? 7 : 0", "as": "_dy"}]
    return {"padding": {"left": 0, "right": 52, "top": 6, "bottom": 0}, "transform": [{"filter": "datum.channel != 'CHEQUE'"}], "layer": [
        {"mark": {"type": "line", "interpolate": "monotone", "strokeWidth": 2.2}, "encoding": {"x": x, "y": y, "color": col}},
        {"mark": {"type": "point", "filled": True, "size": 34, "stroke": "white", "strokeWidth": 1.2, "opacity": 1}, "encoding": {"x": x, "y": y, "color": col}},
        {"transform": lab, "mark": {"type": "text", "align": "left", "dx": 8, "fontSize": 11, "fontWeight": 600},
         "encoding": {"x": x, "y": y, "text": {"field": "_t"}, "color": col, "yOffset": {"field": "_dy", "scale": None}}},
    ]}


def mini_area(field, color, value_expr, note, delta_unit="pct", tone="neutral", fmt="~s", prefix=""):
    """Context series with header. Fields: month, <field>, hv, hd."""
    r, g, b = int(color[1:3], 16), int(color[3:5], 16), int(color[5:7], 16)
    grad = {"x1": 1, "y1": 1, "x2": 1, "y2": 0, "gradient": "linear",
            "stops": [{"offset": 0, "color": f"rgba({r},{g},{b},0.02)"}, {"offset": 1, "color": f"rgba({r},{g},{b},0.28)"}]}
    x = {"field": "month", "type": "temporal", "axis": {"format": "%Y", "tickCount": "year"}}
    y = {"field": field, "type": "quantitative", "scale": {"range": [{"expr": "height"}, 46]}, "axis": {"tickCount": 3, "labelExpr": f"'{prefix}' + datum.label"}}
    return {"padding": {"left": 0, "right": 6, "top": 2, "bottom": 2}, "layer": header(value_expr, delta_unit, tone, note) + [
        {"mark": {"type": "area", "interpolate": "monotone", "color": grad}, "encoding": {"x": x, "y": y}},
        {"mark": {"type": "line", "interpolate": "monotone", "color": color, "strokeWidth": 2.2}, "encoding": {"x": x, "y": y}},
    ]}


NTN = "'₦' + format(datum.v, ',.1f') + 'tn'"
NULLSAFE = {  # visuals whose rows must carry this field (repeated header measures add empty rows in Power BI)
    "a1": "nominal", "f1": "g", "e1": "v", "b1": "v", "b2": "v", "d2": "t", "a2": "n", "e2": "cpi", "f2": "fx",
}


def page_specs():
    """Every Deneb visual on the two pages, keyed by the slot id used in the layout."""
    s = {
        "k10": kpi_tile("Nominal value, 2025", "naira", "teal", NTN),
        "k11": kpi_tile("Real value, 2024 prices", "naira", "purple", NTN),
        "k12": kpi_tile("US dollar value, 2025", "dollar", "blue", "'$' + format(datum.v, ',.1f') + 'bn'"),
        "k13": kpi_tile("Payments, 2025", "swap", "teal", "format(datum.v, ',.1f') + 'bn'"),
        "k14": kpi_tile("Real size of a payment", "receipt", "purple", "'₦' + format(datum.v, ',.1f') + 'k'"),
        "k20": kpi_tile("Web share of value", "pie", "teal", "format(datum.v, '.1%')", unit="pp", tone="neutral"),
        "k21": kpi_tile("POS + mobile share", "card", "blue", "format(datum.v, '.1%')", unit="pp"),
        "k22": kpi_tile("POS payments, 2025", "card", "teal", "format(datum.v, ',.1f') + 'bn'"),
        "k23": kpi_tile("Mobile payments, 2025", "phone", "blue", "format(datum.v, ',.1f') + 'bn'"),
        "k24": kpi_tile("Naira per US dollar, 2025", "dollar", "purple", "'₦' + format(datum.v, ',.0f')", cmp="avg vs 2024", tone="up_bad"),
        "a1": value_area(),
        "b1": donut("'₦' + format(datum._tot, ',.1f') + 'tn'", "2025 value", NTN),
        "c1": icon_list(),
        "d1": multipliers(),
        "e1": scorecard(),
        "f1": yoy_bars(),
        "a2": share_area(),
        "b2": donut("format(datum._tot, ',.1f') + 'bn'", "2025 payments",
                    "(datum.v < 0.1 ? format(datum.v * 1000, ',.0f') + 'm' : format(datum.v, ',.1f') + 'bn')"),
        "c2": icon_list(),
        "d2": ticket_lines(),
        "e2": mini_area("cpi", PURPLE, "format(datum.hv, ',.1f')", "vs Dec 2024", tone="up_bad"),
        "f2": mini_area("fx", BLUE, "'₦' + format(datum.hv, ',.0f')", "2025 avg vs 2024", tone="up_bad", prefix="₦"),
    }
    for k, f in NULLSAFE.items():
        s[k] = dict(s[k], transform=[{"filter": f"isValid(datum.{f})"}] + s[k].get("transform", []))
    return s
