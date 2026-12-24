"""Node registry: the single source of ports, params, defaults, ranges and bilingual help.

``askrgarden-cli nodes --json`` and ``GET /api/nodes`` publish ``catalog()``; the editor builds its panels from it
(knowledge/rules/node-registry.md).
"""

from __future__ import annotations

import copy
from dataclasses import dataclass, field
from typing import Any, Callable

from .. import params as P

VALUE_TYPES = ("skeleton", "foliage", "volume", "mesh", "material")
PARAM_KINDS = ("float", "int", "bool", "enum", "string", "path", "list", "vec3", "texture", "object")


@dataclass(frozen=True)
class Port:
    name: str
    type: str
    multi: bool = False
    optional: bool = False
    help: dict = field(default_factory=dict)


@dataclass(frozen=True)
class Param:
    name: str
    kind: str
    default: Any
    help: dict
    label: dict | None = None
    min: float | None = None
    max: float | None = None
    options: tuple = ()
    varying: bool = False
    group: str = "main"
    step: float | None = None
    # for kind "object": one entry per key, each {"name", "kind" (bool/int/float/enum), "label", "help", and
    # optionally "min", "max", "step", "options"}; the editor draws one labelled control per entry
    fields: tuple = ()


@dataclass
class EvalContext:
    """What a node may use besides its inputs and params."""

    node_id: str
    seed: int  # the node stream's 64-bit seed
    base_dir: str
    warnings: list
    options: dict = field(default_factory=dict)

    def warn(self, message: str) -> None:
        self.warnings.append({"node": self.node_id, "message": message})


@dataclass
class NodeSpec:
    type: str
    category: str
    label: dict
    help: dict
    inputs: list
    outputs: list
    params: list
    evaluate: Callable[[EvalContext, dict, dict], dict]
    unique: bool = False
    lod_aware: bool = False  # reads ctx.options["detail"]; only these nodes re-run per LOD
    season_aware: bool = False  # reads ctx.options["season"]

    def param(self, name: str) -> Param:
        for p in self.params:
            if p.name == name:
                return p
        raise KeyError(name)

    def input(self, name: str) -> Port | None:
        return next((p for p in self.inputs if p.name == name), None)

    def output(self, name: str) -> Port | None:
        return next((p for p in self.outputs if p.name == name), None)

    def defaults(self) -> dict:
        return {p.name: P.json_copy(p.default) for p in self.params}

    def full_params(self, given: dict | None) -> dict:
        """Every param: the given ones plus catalog defaults for missing names."""
        out = self.defaults()
        for k, v in (given or {}).items():
            out[k] = P.json_copy(v)
        out.setdefault("seed_offset", 0)
        return out


REGISTRY: dict[str, NodeSpec] = {}

SEED_OFFSET = Param(
    "seed_offset", "int", 0, min=0, max=1_000_000, group="advanced",
    label={"en": "Re-roll", "pt": "Sortear de novo"},
    help={"en": "Changes this node's random stream only; every other node keeps its result.",
          "pt": "Muda só o sorteio deste node; os outros nodes mantêm o resultado."},
)


def register(spec: NodeSpec) -> NodeSpec:
    if spec.type in REGISTRY:
        raise ValueError(f"node type {spec.type!r} registered twice")
    for port in spec.inputs + spec.outputs:
        if port.type not in VALUE_TYPES:
            raise ValueError(f"{spec.type}.{port.name}: unknown value type {port.type}")
    for p in spec.params:
        if p.kind not in PARAM_KINDS:
            raise ValueError(f"{spec.type}.{p.name}: unknown param kind {p.kind}")
        if not p.help.get("en") or not p.help.get("pt"):
            raise ValueError(f"{spec.type}.{p.name}: help needs 'en' and 'pt'")
    if not any(p.name == "seed_offset" for p in spec.params):
        spec.params.append(SEED_OFFSET)
    REGISTRY[spec.type] = spec
    return spec


# ---- param checking --------------------------------------------------------------------------------------------


def check_param(p: Param, value: Any) -> str | None:
    """Error message for one param value, or None when valid."""
    if p.kind in ("float", "int"):
        if p.varying and isinstance(value, dict):
            err = P.check_value(value)
            if err:
                return err
            nums = [value["value"]] if "value" in value else [pt[1] for pt in value.get("curve", [])]
        else:
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                return "expected a number" + (" or a varying value" if p.varying else "")
            if p.kind == "int" and int(value) != value:
                return "expected an integer"
            nums = [value]
        for n in nums:
            if p.min is not None and n < p.min:
                return f"{n} is below the minimum {p.min}"
            if p.max is not None and n > p.max:
                return f"{n} is above the maximum {p.max}"
        return None
    if p.kind == "bool":
        return None if isinstance(value, bool) else "expected true or false"
    if p.kind == "enum":
        return None if value in p.options else f"expected one of {list(p.options)}"
    if p.kind in ("string", "path"):
        if p.kind == "path" and value in (None, ""):
            return None
        return None if isinstance(value, str) else "expected a string"
    if p.kind == "vec3":
        ok = isinstance(value, list) and len(value) == 3 and all(
            isinstance(c, (int, float)) and not isinstance(c, bool) for c in value)
        return None if ok else "expected [x, y, z]"
    if p.kind == "list":
        return None if isinstance(value, list) else "expected a list"
    if p.kind == "texture":
        if value is None:
            return None
        if not isinstance(value, dict) or not isinstance(value.get("path", None), str):
            return "expected null or {path, color_space, channel}"
        return None
    if p.kind == "object":
        return None if isinstance(value, dict) else "expected an object"
    return None


# ---- JSON Schema of the catalog -------------------------------------------------------------------------------

_CURVE_SCHEMA = {"type": "array", "minItems": 1, "items": {"type": "array", "minItems": 2, "maxItems": 2,
                                                            "items": {"type": "number"}}}
_VARYING_SCHEMA = {
    "oneOf": [
        {"type": "number"},
        {"type": "object", "anyOf": [{"required": ["value"]}, {"required": ["curve"]}], "additionalProperties": False,
         "properties": {"value": {"type": "number"}, "curve": _CURVE_SCHEMA, "domain": {"enum": list(P.DOMAINS)},
                        "variance": {"type": "number", "minimum": 0}, "above": {"type": "array", "items": _CURVE_SCHEMA},
                        "even": {"type": "boolean"}}},
    ]
}


def param_schema(p: Param) -> dict:
    if p.kind in ("float", "int"):
        s: dict = {"type": "integer" if p.kind == "int" else "number"}
        if p.min is not None:
            s["minimum"] = p.min
        if p.max is not None:
            s["maximum"] = p.max
        if p.varying:
            s = copy.deepcopy(_VARYING_SCHEMA)
        return s
    return {
        "bool": {"type": "boolean"},
        "enum": {"enum": list(p.options)},
        "string": {"type": "string"},
        "path": {"type": ["string", "null"]},
        "vec3": {"type": "array", "items": {"type": "number"}, "minItems": 3, "maxItems": 3},
        "list": {"type": "array"},
        "texture": {"oneOf": [{"type": "null"}, {"type": "object", "required": ["path"],
                                                  "properties": {"path": {"type": "string"},
                                                                 "color_space": {"enum": ["srgb", "linear"]},
                                                                 "channel": {"enum": ["rgb", "rgba", "r", "g", "b", "a"]},
                                                                 "normal_convention": {"enum": ["opengl", "directx"]},
                                                                 "invert": {"type": "boolean"}}}]},
        "object": {"type": "object"},
    }[p.kind]


# What a number is measured in, for the editor's number boxes. "node.param" wins over "param"; what is not here has no
# unit (a factor, a share, a count) or says it in its help.
_DEG = "°"
UNITS = {
    **dict.fromkeys(("angle", "lean_angle", "lean_direction", "spread_angle", "roll_jitter", "up_bend", "gravity",
                     "angle_jitter", "tilt", "face", "pitch", "yaw", "spin", "turn", "stem_fork.twist", "bend.strength",
                     "wind_sway", "wind_branch"), _DEG),
    **dict.fromkeys(("length", "base_radius", "spread", "flare_height", "radius", "min_radius", "step", "tip_radius", "clearance",
                     "min_tip_radius", "leaves.size", "fins.size", "decals.size", "sink", "tile_size_m", "wind_flutter",
                     "wind_twist"), "m"),
    **dict.fromkeys(("wind_sway_speed", "wind_branch_speed", "wind_flutter_speed"), "Hz"),
}


def unit_of(node_type: str, param: Param) -> str:
    if param.kind not in ("float", "int"):
        return ""
    return UNITS.get(f"{node_type}.{param.name}", UNITS.get(param.name, ""))


def describe(spec: NodeSpec) -> dict:
    def port(p: Port) -> dict:
        return {"name": p.name, "type": p.type, "multi": p.multi, "optional": p.optional, "help": p.help}

    return {
        "type": spec.type,
        "category": spec.category,
        "label": spec.label,
        "help": spec.help,
        "unique": spec.unique,
        "inputs": [port(p) for p in spec.inputs],
        "outputs": [port(p) for p in spec.outputs],
        "params": [
            {"name": p.name, "kind": p.kind, "default": p.default, "min": p.min, "max": p.max, "step": p.step,
             "unit": unit_of(spec.type, p),
             "options": list(p.options), "varying": p.varying, "group": p.group,
             "label": p.label or {"en": p.name.replace("_", " "), "pt": p.name.replace("_", " ")},
             "help": p.help, **({"fields": list(p.fields)} if p.fields else {})}
            for p in spec.params
        ],
        "params_schema": {
            "type": "object",
            "additionalProperties": False,
            "properties": {p.name: param_schema(p) for p in spec.params},
        },
    }


def catalog() -> dict:
    from .. import __version__

    return {
        "format": "treegen-node-catalog",
        "generator": f"treegen {__version__}",
        "value_types": list(VALUE_TYPES),
        "nodes": [describe(REGISTRY[k]) for k in sorted(REGISTRY)],
    }


def H(en: str, pt: str) -> dict:
    """Bilingual help shorthand."""
    return {"en": en, "pt": pt}
