"""Varying parameter values.

A numeric param may be a constant (``0.5``), a constant with variance (``{"value": 0.5, "variance": 0.1}``) or a
curve over a 0-1 domain (``{"curve": [[0, 1], [1, 0.2]], "domain": "along_parent", "variance": 0.05}``).
See knowledge/product/node-catalog.md, "Parameters that vary".
"""

from __future__ import annotations

from typing import Any

import numpy as np

DOMAINS = ("along_parent", "along_stem", "level")


def is_varying(value: Any) -> bool:
    return isinstance(value, dict) and ("curve" in value or "variance" in value or "value" in value)


def check_value(value: Any) -> str | None:
    """Return an error message if ``value`` is not a valid numeric/varying value, else None."""
    if isinstance(value, bool):
        return "expected a number, got a boolean"
    if isinstance(value, (int, float)):
        return None
    if not isinstance(value, dict):
        return "expected a number or a {value, variance} / {curve, domain} object"
    unknown = set(value) - {"value", "variance", "curve", "domain"}
    if unknown:
        return f"unknown keys {sorted(unknown)}"
    if "curve" in value:
        curve = value["curve"]
        if not isinstance(curve, list) or len(curve) < 1:
            return "curve must be a non-empty list of [x, y] points"
        for pt in curve:
            if not (isinstance(pt, list) and len(pt) == 2 and all(isinstance(c, (int, float)) for c in pt)):
                return "curve points must be [x, y] numbers"
        if value.get("domain", "along_stem") not in DOMAINS:
            return f"domain must be one of {list(DOMAINS)}"
        if "value" in value:
            return "use either 'value' or 'curve', not both"
    elif "value" not in value:
        return "missing 'value'"
    elif not isinstance(value["value"], (int, float)) or isinstance(value["value"], bool):
        return "'value' must be a number"
    var = value.get("variance", 0)
    if not isinstance(var, (int, float)) or var < 0:
        return "'variance' must be a number >= 0"
    return None


def eval_curve(curve: list, x: float) -> float:
    pts = sorted((float(a), float(b)) for a, b in curve)
    xs = np.array([p[0] for p in pts])
    ys = np.array([p[1] for p in pts])
    return float(np.interp(x, xs, ys))


def base(value: Any, along_parent: float = 0.0, along_stem: float = 0.0, level: float = 0.0) -> float:
    """The value without variance."""
    if not isinstance(value, dict):
        return float(value)
    if "curve" in value:
        x = {"along_parent": along_parent, "along_stem": along_stem, "level": level}[value.get("domain", "along_stem")]
        return eval_curve(value["curve"], x)
    return float(value["value"])


def sample(value: Any, rng: np.random.Generator | None, along_parent: float = 0.0, along_stem: float = 0.0,
           level: float = 0.0) -> float:
    """The value with a uniform draw in [-variance, +variance] from ``rng`` (no draw when variance is 0)."""
    v = base(value, along_parent, along_stem, level)
    if isinstance(value, dict):
        var = float(value.get("variance", 0.0))
        if var > 0 and rng is not None:
            v += float(rng.uniform(-var, var))
    return v


def along_stem_array(value: Any, t: np.ndarray, along_parent: float = 0.0, level: float = 0.0) -> np.ndarray:
    """Evaluate a value at many along-stem positions (no variance)."""
    if isinstance(value, dict) and "curve" in value and value.get("domain", "along_stem") == "along_stem":
        pts = sorted((float(a), float(b)) for a, b in value["curve"])
        return np.interp(t, [p[0] for p in pts], [p[1] for p in pts])
    return np.full(np.shape(t), base(value, along_parent, 0.0, level))
