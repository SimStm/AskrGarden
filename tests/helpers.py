"""Shared test helpers: a tiny JSON Schema checker for the subset our schemas use."""

from __future__ import annotations

import copy

from treegen import api


def schema_errors(value, schema, path="$") -> list[str]:
    errs: list[str] = []
    if "oneOf" in schema:
        ok = [s for s in schema["oneOf"] if not schema_errors(value, s, path)]
        if len(ok) != 1:
            errs.append(f"{path}: matches {len(ok)} of oneOf")
        return errs
    t = schema.get("type")
    types = t if isinstance(t, list) else ([t] if t else [])
    if types:
        py = {"number": (int, float), "integer": (int,), "string": (str,), "boolean": (bool,), "array": (list,),
              "object": (dict,), "null": (type(None),)}
        good = False
        for name in types:
            if name in ("number", "integer") and isinstance(value, bool):
                continue
            if isinstance(value, py[name]):
                good = True
        if not good:
            return [f"{path}: expected {types}, got {type(value).__name__}"]
    if "enum" in schema and value not in schema["enum"]:
        errs.append(f"{path}: {value!r} not in enum")
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        if "minimum" in schema and value < schema["minimum"]:
            errs.append(f"{path}: below minimum")
        if "maximum" in schema and value > schema["maximum"]:
            errs.append(f"{path}: above maximum")
    if isinstance(value, dict):
        for r in schema.get("required", []):
            if r not in value:
                errs.append(f"{path}: missing {r}")
        props = schema.get("properties", {})
        for k, v in value.items():
            if k in props:
                errs += schema_errors(v, props[k], f"{path}.{k}")
            elif schema.get("additionalProperties") is False:
                errs.append(f"{path}: unexpected key {k}")
    if isinstance(value, list):
        if "minItems" in schema and len(value) < schema["minItems"]:
            errs.append(f"{path}: too few items")
        if "maxItems" in schema and len(value) > schema["maxItems"]:
            errs.append(f"{path}: too many items")
        if "items" in schema:
            for i, v in enumerate(value):
                errs += schema_errors(v, schema["items"], f"{path}[{i}]")
    return errs


def sample(preset: str = "broadleaf") -> dict:
    return copy.deepcopy(api.new_project(preset))


def node(doc: dict, nid: str) -> dict:
    return next(n for n in doc["graph"]["nodes"] if n["id"] == nid)
