"""Validate the PBIR JSON files against Microsoft's published JSON schemas (local clone of microsoft/json-schemas)."""
import json
import sys
from pathlib import Path

from jsonschema import Draft7Validator
from referencing import Registry, Resource

SCHEMAS = Path(sys.argv[1])          # path to microsoft/json-schemas/fabric
ROOT = Path(sys.argv[2])             # path to powerbi/
PREFIX = "https://developer.microsoft.com/json-schemas/fabric/"


def retrieve(uri: str):
    path = SCHEMAS / uri.removeprefix(PREFIX).split("#")[0]
    return Resource.from_contents(json.loads(path.read_text(encoding="utf-8")))


registry = Registry(retrieve=retrieve)
errors = checked = 0
for f in sorted(ROOT.rglob("*.json")) + sorted(ROOT.rglob("*.pbir")) + sorted(ROOT.rglob("*.pbism")) + sorted(ROOT.rglob("*.pbip")):
    doc = json.loads(f.read_text(encoding="utf-8"))
    uri = doc.get("$schema")
    if not uri or not uri.startswith(PREFIX):
        continue
    try:
        schema = retrieve(uri).contents
    except FileNotFoundError:
        print(f"SKIP (schema not in clone): {f.relative_to(ROOT)} -> {uri}")
        continue
    v = Draft7Validator(schema, registry=registry)
    errs = sorted(v.iter_errors(doc), key=lambda e: list(e.path))
    checked += 1
    for e in errs[:5]:
        errors += 1
        print(f"ERROR {f.relative_to(ROOT)} at {'/'.join(map(str, e.path))}: {e.message[:300]}")
print(f"Checked {checked} files, {errors} errors")
sys.exit(1 if errors else 0)
