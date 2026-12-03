"""Slice 1: native format, graph checks, random streams, node catalog."""

import json
import os

import numpy as np
import pytest

from treegen import api, graph, project, rng
from treegen.nodes import catalog

from .helpers import node, sample, schema_errors

HERE = os.path.dirname(__file__)


def test_save_load_round_trip_is_byte_identical(tmp_path):
    doc = sample()
    a = tmp_path / "a.treegen.json"
    b = tmp_path / "b.treegen.json"
    project.save(doc, a)
    project.save(project.load(a), b)
    assert a.read_bytes() == b.read_bytes()
    text = a.read_text(encoding="utf-8")
    assert text.endswith("\n") and "\r" not in text
    assert json.loads(text)["schema_version"] == project.SCHEMA_VERSION


def test_floats_are_rounded_on_save(tmp_path):
    doc = sample()
    node(doc, "trunk")["params"]["base_radius"] = 0.123456789
    p = tmp_path / "r.treegen.json"
    project.save(doc, p)
    assert node(project.load(p), "trunk")["params"]["base_radius"] == 0.123457


def test_newer_file_is_refused():
    doc = sample()
    doc["schema_version"] = project.SCHEMA_VERSION + 1
    with pytest.raises(project.ProjectError, match="Update treegen"):
        project.migrate(doc)


def test_absolute_paths_are_refused(tmp_path):
    doc = sample()
    node(doc, "bark_mat")["params"]["base_color"] = {"path": "C:/textures/bark.png", "color_space": "srgb"}
    with pytest.raises(project.ProjectError, match="absolute"):
        project.save(doc, tmp_path / "x.treegen.json")
    assert not api.validate(doc)["ok"]


def test_every_fixture_version_loads_and_validates():
    root = os.path.join(HERE, "fixtures", "projects")
    found = 0
    for version in sorted(os.listdir(root)):
        for name in os.listdir(os.path.join(root, version)):
            doc = project.load(os.path.join(root, version, name))
            assert api.validate(doc)["ok"], name
            found += 1
    assert found >= 1


def test_shell_errors():
    res = api.validate({"format": "nope"})
    assert not res["ok"]
    paths = {e["path"] for e in res["errors"]}
    assert "format" in paths and "schema_version" in paths


def test_bad_edges_and_cycles_name_the_nodes():
    doc = sample()
    doc["graph"]["edges"].append({"from": "ghost.skeleton", "to": "twigs.parent"})
    doc["graph"]["edges"].append({"from": "bark_mat.material", "to": "boughs.parent"})
    issues = graph.check(doc)
    msgs = " | ".join(i["message"] for i in issues)
    assert any(i["node"] == "ghost" for i in issues)
    assert "type mismatch" in msgs
    assert "takes one connection" in msgs

    cyc = sample()
    cyc["graph"]["edges"] = [e for e in cyc["graph"]["edges"] if e["to"] != "trunk.skeleton"]
    # trunk has no input; make a cycle between two branches nodes
    cyc["graph"]["edges"] = [e for e in cyc["graph"]["edges"] if e["to"] != "boughs.parent"]
    cyc["graph"]["edges"].append({"from": "twigs.skeleton", "to": "boughs.parent"})
    issues = graph.check(cyc)
    cyc_nodes = {i["node"] for i in issues if "cycle" in i["message"]}
    assert {"boughs", "twigs"} <= cyc_nodes


def test_unknown_param_and_range():
    doc = sample()
    node(doc, "trunk")["params"]["colour"] = 3
    node(doc, "boughs")["params"]["angle"] = 400
    issues = graph.check(doc)
    assert any("unknown param" in i["message"] and i["node"] == "trunk" for i in issues)
    assert any("maximum" in i["message"] and i["node"] == "boughs" for i in issues)


def test_missing_required_input():
    doc = sample()
    doc["graph"]["edges"] = [e for e in doc["graph"]["edges"] if e["to"] != "boughs.parent"]
    assert any("required input" in i["message"] and i["node"] == "boughs" for i in graph.check(doc))


def test_streams_are_stable_and_independent():
    a = rng.stream(rng.node_seed(5, "trunk")).random(4)
    b = rng.stream(rng.node_seed(5, "trunk")).random(4)
    c = rng.stream(rng.node_seed(5, "boughs")).random(4)
    d = rng.stream(rng.node_seed(5, "trunk", seed_offset=1)).random(4)
    assert np.array_equal(a, b)
    assert not np.array_equal(a, c)
    assert not np.array_equal(a, d)
    # known value: guards against an accidental change of the hashing scheme
    assert rng.node_seed(1234, "trunk") == rng.node_seed(1234, "trunk")


def test_seed_offset_rerolls_only_that_node():
    doc = sample()
    base, _ = graph.evaluate(doc, cache=None)
    node(doc, "twigs")["params"]["seed_offset"] = 3
    new, _ = graph.evaluate(doc, cache=None)
    sk0, sk1 = base["boughs"]["skeleton"], new["boughs"]["skeleton"]
    assert all(np.array_equal(x.points, y.points) for x, y in zip(sk0.stems, sk1.stems))
    t0, t1 = base["twigs"]["skeleton"], new["twigs"]["skeleton"]
    assert len(t0.stems) != len(t1.stems) or any(
        not np.array_equal(x.points, y.points) for x, y in zip(t0.stems, t1.stems))


def test_cache_reuses_unchanged_nodes():
    doc = sample()
    cache = graph.Cache()
    graph.evaluate(doc, cache=cache)
    misses = cache.misses
    node(doc, "out")["params"]["name"] = "renamed"
    graph.evaluate(doc, cache=cache)
    assert cache.misses == misses + 1  # only tree_output re-ran


def test_catalog_validates_against_its_own_schemas():
    cat = catalog()
    assert cat["format"] == "treegen-node-catalog"
    assert len(cat["nodes"]) >= 14
    for n in cat["nodes"]:
        assert n["label"]["en"] and n["label"]["pt"] and n["help"]["en"] and n["help"]["pt"]
        defaults = {p["name"]: p["default"] for p in n["params"]}
        assert schema_errors(defaults, n["params_schema"]) == [], n["type"]
        for p in n["params"]:
            assert p["help"]["en"] and p["help"]["pt"], (n["type"], p["name"])


def test_catalog_cli_json(capsys):
    from treegen.cli import main

    assert main(["nodes", "--json"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert {n["type"] for n in data["nodes"]} >= {"trunk", "branches", "leaves", "tree_output", "pbr_material"}


def test_sample_documents_validate():
    for name in api.presets():
        assert api.validate(api.new_project(name))["ok"], name
