"""The generated Power BI project must match the CSV export and stay internally consistent."""
import importlib.util
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _build(tmp_path):
    spec = importlib.util.spec_from_file_location("build_pbip", ROOT / "powerbi" / "build_pbip.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    mod.write_model(tmp_path, r"C:\data")
    for theme in mod.REPORTS:
        mod.write_report(tmp_path, theme)
    return mod


def test_pbip_generates_and_references_resolve(tmp_path):
    mod = _build(tmp_path)
    tables = tmp_path / f"{mod.NAME}.SemanticModel" / "definition" / "tables"
    tmdl = {p.stem: p.read_text(encoding="utf-8") for p in tables.glob("*.tmdl")}
    # every CSV in the export has a table, with every CSV column
    for t in mod.TABLES:
        header = (mod.EXPORT / f"{t}.csv").read_text(encoding="utf-8").splitlines()[0].split(",")
        for c in header:
            assert f"\tcolumn {c}\n" in tmdl[t], (t, c)
    columns = {t: set(re.findall(r"^\tcolumn (\S+)", s, re.M)) for t, s in tmdl.items() if t != "_Measures"}
    measures = {a or b for a, b in re.findall(r"^\tmeasure (?:'([^']+)'|(\S+)) =", tmdl["_Measures"], re.M)}
    assert "Core Value 2025 Nominal" in measures
    # every field a visual uses exists in the model
    visuals = list((tmp_path / f"{mod.NAME}Blue.Report").rglob("visual.json"))
    assert len(visuals) >= 26
    for v in visuals:
        text = v.read_text(encoding="utf-8")
        json.loads(text)
        for kind, entity, prop in re.findall(
                r'"(Column|Measure)": \{\s*"Expression": \{\s*"SourceRef": \{\s*"Entity": "([^"]+)"\s*\}\s*\},\s*"Property": "([^"]+)"',
                text):
            if kind == "Measure":
                assert entity == "_Measures" and prop in measures, (v, prop)
            else:
                assert prop in columns[entity], (v, entity, prop)


def _spec_fields(node, used, made):
    if isinstance(node, dict):
        for k, v in node.items():
            if k == "as":
                made.update(v if isinstance(v, list) else [v])
            elif k == "pivot":  # pivot makes one field per value of the pivoted column (channel codes)
                made.update(["WEB", "MOBILE", "POS", "ATM", "CHEQUE"])
            elif k == "field" and isinstance(v, str):
                used.add(v)
            _spec_fields(v, used, made)
    elif isinstance(node, list):
        for v in node:
            _spec_fields(v, used, made)
    elif isinstance(node, str):
        used.update(re.findall(r"datum\.([A-Za-z_]\w*)", node))


def test_deneb_specs_only_use_fields_the_visual_receives(tmp_path):
    mod = _build(tmp_path)
    specs = mod.DV.page_specs()
    layout = json.loads((mod.DESIGN / "layout.json").read_text(encoding="utf-8"))
    slots = {k for page in layout.values() for k in page if k in specs}
    assert slots == set(specs) == set(mod.FIELDS)
    for slot, spec in specs.items():
        used, made = set(), set()
        _spec_fields(spec, used, made)
        given = {p["displayName"] for p in mod.FIELDS[slot]}
        missing = used - given - made - {"value", "label"}
        assert not missing, (slot, missing)


def test_slicers_are_real_and_report_uses_shared_model(tmp_path):
    mod = _build(tmp_path)
    for theme, name in mod.REPORTS.items():
        pbir = json.loads((tmp_path / f"{name}.Report" / "definition.pbir").read_text(encoding="utf-8"))
        assert pbir["datasetReference"]["byPath"]["path"] == f"../{mod.NAME}.SemanticModel"
        visuals = [json.loads(f.read_text(encoding="utf-8")) for f in (tmp_path / f"{name}.Report").rglob("visual.json")]
        slicers = [v for v in visuals if v["visual"]["visualType"] == "slicer"]
        assert len(slicers) == 6  # Year in focus, Channels, Trend window on each page
        assert all(v["visual"].get("syncGroup") for v in slicers)
    model = (tmp_path / f"{mod.NAME}.SemanticModel" / "definition" / "tables" / "_Measures.tmdl").read_text(encoding="utf-8")
    assert "SELECTEDVALUE ( 'Report Year'[Year], 2025 )" in model
    # no field a visual receives is pinned to a calendar year (2021 is the fixed base, so allowed)
    names = [p["queryRef"] for ps in mod.FIELDS.values() for p in ps]
    assert not [n for n in names if re.search(r"20(22|23|24|25)", n)]


def test_specs_have_hover_tooltips_and_no_hard_coded_year(tmp_path):
    mod = _build(tmp_path)
    for theme in ("green", "blue"):
        mod.DV.set_theme(theme)
        specs = json.dumps(mod.DV.page_specs())
        assert "'2025" not in specs and "2025'" not in specs and "vs 2024" not in specs
        for slot in ("a1", "b1", "e1", "f1", "a2", "b2", "d2", "e2", "f2", "d1"):
            assert '"tooltip"' in json.dumps(mod.DV.page_specs()[slot]), slot
    mod.DV.set_theme("green")
