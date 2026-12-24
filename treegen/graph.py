"""Typed node graph: parse, check, order and evaluate with a content-hash cache.

Edges are ``{"from": "<node>.<port>", "to": "<node>.<port>"}``. Only nodes upstream of the evaluated target run.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from typing import Any

from . import rng
from .nodes.base import REGISTRY, EvalContext, NodeSpec, check_param


class GraphError(Exception):
    def __init__(self, issues: list[dict]):
        super().__init__("; ".join(f"{i.get('node') or ''}: {i['message']}" for i in issues))
        self.issues = issues


class BuildCancelled(Exception):
    """Raised when a caller (an editor preview build) abandons a build in progress."""


@dataclass(frozen=True)
class Edge:
    src: str
    src_port: str
    dst: str
    dst_port: str


def _split(ref: Any) -> tuple[str, str] | None:
    if not isinstance(ref, str) or ref.count(".") < 1:
        return None
    node, port = ref.rsplit(".", 1)
    return (node, port) if node and port else None


def parse_edges(doc: dict) -> tuple[list[Edge], list[dict]]:
    edges, issues = [], []
    for i, e in enumerate(doc.get("graph", {}).get("edges", [])):
        a = _split(e.get("from")) if isinstance(e, dict) else None
        b = _split(e.get("to")) if isinstance(e, dict) else None
        if not a or not b:
            issues.append({"node": None, "path": f"graph.edges[{i}]", "message": "edge needs 'from' and 'to' as node.port"})
            continue
        edges.append(Edge(a[0], a[1], b[0], b[1]))
    return edges, issues


def check(doc: dict) -> list[dict]:
    """Type-check the graph: node types, params, ports, value types, multiplicity, cycles."""
    issues: list[dict] = []
    nodes = doc.get("graph", {}).get("nodes", [])
    by_id: dict[str, dict] = {}
    for i, n in enumerate(nodes):
        nid = n.get("id")
        if not isinstance(nid, str) or not nid:
            issues.append({"node": None, "path": f"graph.nodes[{i}].id", "message": "node id must be a non-empty string"})
            continue
        if nid in by_id:
            issues.append({"node": nid, "path": f"graph.nodes[{i}].id", "message": f"duplicate node id {nid!r}"})
            continue
        if "." in nid:
            issues.append({"node": nid, "path": f"graph.nodes[{i}].id", "message": "node id must not contain '.'"})
        by_id[nid] = n
        spec = REGISTRY.get(n.get("type"))
        if spec is None:
            issues.append({"node": nid, "path": f"graph.nodes[{i}].type", "message": f"unknown node type {n.get('type')!r}"})
            continue
        params = n.get("params", {}) or {}
        if not isinstance(params, dict):
            issues.append({"node": nid, "path": f"graph.nodes[{i}].params", "message": "params must be an object"})
            continue
        names = {p.name for p in spec.params}
        for k, v in params.items():
            if k not in names:
                issues.append({"node": nid, "path": f"graph.nodes[{i}].params.{k}", "message": f"unknown param {k!r}"})
                continue
            err = check_param(spec.param(k), v)
            if err:
                issues.append({"node": nid, "path": f"graph.nodes[{i}].params.{k}", "message": err})

    for t, spec in REGISTRY.items():
        if spec.unique:
            count = sum(1 for n in nodes if n.get("type") == t)
            if count > 1:
                issues.append({"node": None, "path": "graph.nodes", "message": f"only one {t!r} node is allowed"})

    edges, edge_issues = parse_edges(doc)
    issues += edge_issues
    seen_inputs: dict[tuple[str, str], int] = {}
    for i, e in enumerate(edges):
        path = f"graph.edges[{i}]"
        src, dst = by_id.get(e.src), by_id.get(e.dst)
        if src is None or dst is None:
            missing = e.src if src is None else e.dst
            issues.append({"node": missing, "path": path, "message": f"edge refers to a missing node {missing!r}"})
            continue
        s_spec, d_spec = REGISTRY.get(src.get("type")), REGISTRY.get(dst.get("type"))
        if not s_spec or not d_spec:
            continue
        out = s_spec.output(e.src_port)
        inp = d_spec.input(e.dst_port)
        if out is None:
            issues.append({"node": e.src, "path": path, "message": f"{s_spec.type} has no output {e.src_port!r}"})
            continue
        if inp is None:
            issues.append({"node": e.dst, "path": path, "message": f"{d_spec.type} has no input {e.dst_port!r}"})
            continue
        if out.type != inp.type:
            issues.append({"node": e.dst, "path": path,
                           "message": f"type mismatch: {e.src}.{e.src_port} is {out.type}, {e.dst}.{e.dst_port} wants {inp.type}"})
        key = (e.dst, e.dst_port)
        seen_inputs[key] = seen_inputs.get(key, 0) + 1
        if seen_inputs[key] > 1 and not inp.multi:
            issues.append({"node": e.dst, "path": path, "message": f"input {e.dst_port!r} takes one connection"})

    for nid, n in by_id.items():
        spec = REGISTRY.get(n.get("type"))
        if not spec:
            continue
        for p in spec.inputs:
            if not p.optional and (nid, p.name) not in seen_inputs:
                issues.append({"node": nid, "path": f"node {nid}", "message": f"required input {p.name!r} is not connected"})

    try:
        topo_order(list(by_id), edges)
    except GraphError as err:
        issues += err.issues
    return issues


def topo_order(node_ids: list[str], edges: list[Edge]) -> list[str]:
    """Kahn's algorithm, stable by document order."""
    index = {n: i for i, n in enumerate(node_ids)}
    deps = {n: set() for n in node_ids}
    for e in edges:
        if e.src in deps and e.dst in deps:
            deps[e.dst].add(e.src)
    order: list[str] = []
    ready = sorted([n for n, d in deps.items() if not d], key=index.get)
    remaining = {n: set(d) for n, d in deps.items()}
    while ready:
        n = ready.pop(0)
        order.append(n)
        for m in node_ids:
            if n in remaining[m]:
                remaining[m].discard(n)
                if not remaining[m] and m not in order and m not in ready:
                    ready.append(m)
                    ready.sort(key=index.get)
    if len(order) != len(node_ids):
        cyc = sorted(set(node_ids) - set(order), key=index.get)
        raise GraphError([{"node": c, "path": f"node {c}", "message": "node is part of a cycle"} for c in cyc])
    return order


def split_issues(doc: dict, issues: list[dict]) -> tuple[list[dict], list[dict]]:
    """``(blocking, detached)``: issues of nodes that do not feed any ``tree_output`` do not change the tree, so
    they are reported as warnings (the editor keeps building while a new branch of the graph is being wired)."""
    try:
        edges, _ = parse_edges(doc)
        outs = [n.get("id") for n in doc.get("graph", {}).get("nodes", []) if n.get("type") == "tree_output"]
    except Exception:  # noqa: BLE001 - a broken document: everything blocks
        return issues, []
    if not outs:
        return issues, []
    needed: set[str] = set()
    for o in outs:
        needed |= upstream(o, edges)
    blocking = [i for i in issues if i.get("node") is None or i.get("node") in needed]
    detached = [{**i, "message": "not connected to the output: " + i["message"]}
                for i in issues if i.get("node") is not None and i.get("node") not in needed]
    return blocking, detached


def upstream(target: str, edges: list[Edge]) -> set[str]:
    need, stack = {target}, [target]
    while stack:
        n = stack.pop()
        for e in edges:
            if e.dst == n and e.src not in need:
                need.add(e.src)
                stack.append(e.src)
    return need


class Cache:
    """Content-hash cache of node outputs, shared across builds (the editor rebuilds on every change)."""

    def __init__(self, limit: int = 256):
        self.data: dict[str, dict] = {}
        self.limit = limit
        self.hits = 0
        self.misses = 0

    def get(self, key: str):
        v = self.data.get(key)
        if v is None:
            self.misses += 1
        else:
            self.hits += 1
        return v

    def put(self, key: str, value: dict) -> None:
        if len(self.data) >= self.limit:
            self.data.pop(next(iter(self.data)))
        self.data[key] = value


def _hash(obj: Any) -> str:
    return hashlib.sha1(json.dumps(obj, sort_keys=True, separators=(",", ":"), default=str).encode()).hexdigest()


def evaluate(doc: dict, target: str | None = None, base_dir: str = ".", cache: Cache | None = None,
             options: dict | None = None, cancel=None) -> tuple[dict[str, dict], list[dict]]:
    """Evaluate the nodes upstream of ``target`` (default: the ``tree_output`` node).

    Returns ``(outputs by node id, warnings)``. Raises ``GraphError`` when the graph does not check.
    ``cancel``: callable returning True to abandon the build (raises ``BuildCancelled`` between nodes).
    """
    blocking, detached = split_issues(doc, check(doc))
    if blocking:
        raise GraphError(blocking)
    nodes = {n["id"]: n for n in doc["graph"]["nodes"]}
    edges, _ = parse_edges(doc)
    if target is None:
        outs = [n["id"] for n in doc["graph"]["nodes"] if n["type"] == "tree_output"]
        if not outs:
            raise GraphError([{"node": None, "path": "graph.nodes", "message": "the graph needs a tree_output node"}])
        target = outs[0]
    needed = upstream(target, edges)
    order = topo_order([n for n in nodes if n in needed], edges)
    seed = int(doc.get("seed", 0))
    results: dict[str, dict] = {}
    hashes: dict[str, str] = {}
    warnings: list[dict] = list(detached)
    options = options or {}
    for nid in order:
        if cancel is not None and cancel():
            raise BuildCancelled()
        node = nodes[nid]
        spec: NodeSpec = REGISTRY[node["type"]]
        params = spec.full_params(node.get("params"))
        inputs: dict[str, Any] = {}
        in_hashes: dict[str, Any] = {}
        for p in spec.inputs:
            srcs = [e for e in edges if e.dst == nid and e.dst_port == p.name]
            if p.multi:
                inputs[p.name] = [results[e.src][e.src_port] for e in srcs]
                in_hashes[p.name] = [hashes[e.src] + "." + e.src_port for e in srcs]
            elif srcs:
                e = srcs[0]
                inputs[p.name] = results[e.src][e.src_port]
                in_hashes[p.name] = hashes[e.src] + "." + e.src_port
            else:
                inputs[p.name] = None
                in_hashes[p.name] = None
        node_seed = rng.node_seed(seed, nid, int(params.get("seed_offset", 0)))
        node_options = {k: v for k, v in options.items() if (spec.season_aware if k == "season" else spec.lod_aware)}
        key = _hash({"type": spec.type, "params": params, "in": in_hashes, "seed": node_seed, "base": base_dir,
                     "opt": node_options})
        hashes[nid] = key
        cached = cache.get(key) if cache else None
        if cached is not None:
            results[nid] = cached["out"]
            warnings += cached["warnings"]
            continue
        ctx = EvalContext(node_id=nid, seed=node_seed, base_dir=base_dir, warnings=[], options=node_options)
        out = spec.evaluate(ctx, inputs, params)
        results[nid] = out
        warnings += ctx.warnings
        if cache is not None:
            cache.put(key, {"out": out, "warnings": ctx.warnings})
    return results, warnings
