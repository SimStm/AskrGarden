"""Varying parameter values.

A numeric param may be a constant (``0.5``), a constant with variance (``{"value": 0.5, "variance": 0.1}``) or a
curve over a 0-1 domain (``{"curve": [[0, 1], [1, 0.2]], "domain": "along_parent", "variance": 0.05}``).
With ``value`` and ``curve`` together the curve multiplies the value and its variance, so the spread fades with it;
with ``"even": true`` the curves of where the part stands leave the variance alone, and only a curve along the part
itself fades it.
Any of these objects may have ``"above": [curve, ...]``: factors read where the parent stands on its own parent, where
that one stands on its parent, and so on, so a crown can be shaped from the trunk down to the leaves.
See knowledge/product/node-catalog.md, "Parameters that vary".
"""

from __future__ import annotations

from typing import Any

import numpy as np

def json_copy(v: Any) -> Any:
    """A deep copy of JSON data (dicts, lists, scalars); several times faster than ``copy.deepcopy``."""
    if isinstance(v, dict):
        return {k: json_copy(x) for k, x in v.items()}
    if isinstance(v, (list, tuple)):
        if v and type(v[0]) in (float, int) and all(type(x) in (float, int) for x in v):
            return list(v)
        return [json_copy(x) for x in v]
    return v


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
    unknown = set(value) - {"value", "variance", "curve", "domain", "above", "even"}
    if unknown:
        return f"unknown keys {sorted(unknown)}"
    if not isinstance(value.get("even", False), bool):
        return "'even' must be true or false"
    above = value.get("above", [])
    if not isinstance(above, list):
        return "'above' must be a list of curves"
    for curve in above + ([value["curve"]] if "curve" in value else []):
        if not isinstance(curve, list) or len(curve) < 1:
            return "curve must be a non-empty list of [x, y] points"
        for pt in curve:
            if not (isinstance(pt, list) and len(pt) == 2 and all(isinstance(c, (int, float)) for c in pt)):
                return "curve points must be [x, y] numbers"
    if "curve" in value:
        if value.get("domain", "along_stem") not in DOMAINS:
            return f"domain must be one of {list(DOMAINS)}"
    elif "value" not in value:
        return "missing 'value'"
    if "value" in value and (not isinstance(value["value"], (int, float)) or isinstance(value["value"], bool)):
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


def _factors(value: dict, x, above):
    """Pairs of curve and place that multiply ``value`` (all of them when it has a ``value``, else those further up)."""
    own = [(value["curve"], x[value.get("domain", "along_stem")])] if "curve" in value and "value" in value else []
    return own + list(zip(value.get("above") or (), above))


def _along_itself(value: dict, curve) -> bool:
    return curve is value.get("curve") and value.get("domain", "along_stem") == "along_stem"


def base(value: Any, along_parent: float = 0.0, along_stem: float = 0.0, level: float = 0.0, above=()) -> float:
    """The value without variance. ``above``: where the parent stands on its parent (0-1), and so on upwards."""
    if not isinstance(value, dict):
        return float(value)
    return _parts(value, {"along_parent": along_parent, "along_stem": along_stem, "level": level}, above)[0]


def _parts(value: dict, x: dict, above) -> tuple[float, float]:
    """The value without variance, and the variance there."""
    v = float(value["value"]) if "value" in value else eval_curve(value["curve"], x[value.get("domain", "along_stem")])
    scale = spread = 1.0
    even = value.get("even", False) or "value" not in value
    for curve, at in _factors(value, x, above):
        y = eval_curve(curve, at)
        scale *= y
        spread *= 1.0 if even and not _along_itself(value, curve) else y
    return v * scale, float(value.get("variance", 0.0)) * spread


def sample(value: Any, rng: np.random.Generator | None, along_parent: float = 0.0, along_stem: float = 0.0,
           level: float = 0.0, above=()) -> float:
    """The value with a uniform draw in [-variance, +variance] from ``rng`` (no draw when variance is 0)."""
    if not isinstance(value, dict):
        return float(value)
    v, var = _parts(value, {"along_parent": along_parent, "along_stem": along_stem, "level": level}, above)
    if draws(value) and rng is not None:
        v += -var + (var - -var) * float(rng.random())
    return v


def draws(value: Any) -> int:
    """How many numbers ``sample`` takes from its stream: 1 with a variance, else 0."""
    return int(isinstance(value, dict) and float(value.get("variance", 0.0)) > 0)


def sample_many(value: Any, u: np.ndarray | None, along_parent=0.0, along_stem=0.0, level=0.0, count: int = 0,
                above=()) -> np.ndarray:
    """``sample`` for many places at once. ``u``: one number in 0-1 per place, used when ``draws(value)`` is 1.
    ``above``: arrays, one per step up from the parent."""
    if not isinstance(value, dict):
        return np.full(count, float(value))

    def read(curve, at):
        pts = sorted((float(a), float(b)) for a, b in curve)
        return np.interp(np.broadcast_to(at, (count,)), [a for a, _ in pts], [b for _, b in pts])

    x = {"along_parent": along_parent, "along_stem": along_stem, "level": level}
    v = np.full(count, float(value["value"])) if "value" in value else read(value["curve"],
                                                                           x[value.get("domain", "along_stem")])
    var = float(value.get("variance", 0.0))
    spread = (-var + (var - -var) * u) if draws(value) else 0.0
    even = value.get("even", False) or "value" not in value
    if not even:  # the curves scale the spread too
        v, spread = v + spread, 0.0
    for curve, at in _factors(value, x, above):
        y = read(curve, at)
        v = v * y
        if even and _along_itself(value, curve):
            spread = spread * y
    return v + spread


def along_stem_array(value: Any, t: np.ndarray, along_parent: float = 0.0, level: float = 0.0) -> np.ndarray:
    """Evaluate a value at many along-stem positions (no variance)."""
    if isinstance(value, dict) and "curve" in value and value.get("domain", "along_stem") == "along_stem":
        pts = sorted((float(a), float(b)) for a, b in value["curve"])
        return np.interp(t, [p[0] for p in pts], [p[1] for p in pts]) * float(value.get("value", 1.0))
    return np.full(np.shape(t), base(value, along_parent, 0.0, level))
