"""The published JSON Schemas, and a small validator for them (P233).

The schemas in ``nousviz_sdk/schemas/`` are the definition of each file's
format: the plugin builder and editors read them without Python, and this
module checks files against the same documents, so there is one definition.

The validator covers the keywords those schemas use (type, enum, required,
properties, additionalProperties, items, anyOf, pattern, minLength,
minItems). It is not a general JSON Schema implementation; the SDK takes no
dependency for one.
"""

from __future__ import annotations

import json
import re
from functools import lru_cache
from pathlib import Path
from typing import Any

SCHEMA_DIR = Path(__file__).resolve().parent.parent / "schemas"
NAMES = ("questions", "metrics", "semantics", "insights", "dataset", "inventory", "ai")

_TYPES = {
    "string": lambda v: isinstance(v, str),
    "integer": lambda v: isinstance(v, int) and not isinstance(v, bool),
    "number": lambda v: isinstance(v, (int, float)) and not isinstance(v, bool),
    "boolean": lambda v: isinstance(v, bool),
    "array": lambda v: isinstance(v, list),
    "object": lambda v: isinstance(v, dict),
    "null": lambda v: v is None,
}


@lru_cache(maxsize=None)
def schema(name: str) -> dict[str, Any]:
    """One published schema by name (``questions``, ``metrics``, …)."""
    if name not in NAMES:
        raise KeyError(f"unknown schema {name!r}; one of {', '.join(NAMES)}")
    return json.loads((SCHEMA_DIR / f"{name}.schema.json").read_text())


def check(value: Any, sch: dict[str, Any], path: str = "") -> list[tuple[str, str]]:
    """Every way ``value`` breaks ``sch``, as (path, message) pairs."""
    out: list[tuple[str, str]] = []
    here = path or "(top level)"

    if "anyOf" in sch:
        if not any(not check(value, option, path) for option in sch["anyOf"]):
            out.append((here, "is not one of the allowed forms"))
        return out

    if "enum" in sch and value not in sch["enum"]:
        out.append((here, f"must be one of {', '.join(map(str, sch['enum']))}; got {value!r}"))
        return out

    want = sch.get("type")
    if want:
        wants = want if isinstance(want, list) else [want]
        if not any(_TYPES[t](value) for t in wants):
            out.append((here, f"must be {' or '.join(wants)}; got {type(value).__name__}"))
            return out

    if isinstance(value, str):
        if len(value.strip()) < sch.get("minLength", 0):
            out.append((here, "must not be empty"))
        if "pattern" in sch and not re.search(sch["pattern"], value):
            out.append((here, f"{value!r} does not match {sch['pattern']}"))

    if isinstance(value, list):
        if len(value) < sch.get("minItems", 0):
            out.append((here, f"needs at least {sch['minItems']} item(s)"))
        if "items" in sch:
            for i, item in enumerate(value):
                out += check(item, sch["items"], f"{path}[{i}]")

    if isinstance(value, dict):
        for key in sch.get("required", []):
            if key not in value or value[key] is None:
                out.append((f"{path}.{key}" if path else key, "is required"))
        props = sch.get("properties", {})
        extra = sch.get("additionalProperties", True)
        for key, item in value.items():
            sub = f"{path}.{key}" if path else str(key)
            if key in props:
                if item is not None or key in sch.get("required", []):
                    out += check(item, props[key], sub)
            elif extra is False:
                out.append((sub, f"is not a known field (known: {', '.join(props)})"))
            elif isinstance(extra, dict) and item is not None:
                out += check(item, extra, sub)
    return out
