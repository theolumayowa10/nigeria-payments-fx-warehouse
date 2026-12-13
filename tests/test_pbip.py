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
    mod.write_report(tmp_path)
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
    visuals = list((tmp_path / f"{mod.NAME}.Report").rglob("visual.json"))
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
