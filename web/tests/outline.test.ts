import assert from "node:assert/strict";
import { test } from "node:test";
import { outline, type OutlineRow } from "../src/outline.ts";
import type { NodeSpec, TreeDoc } from "../src/types.ts";

const port = (name: string, type: string) => ({ name, type, multi: false, optional: false, help: { en: "", pt: "" } });
const spec = (type: string, category: string, inputs: [string, string][]): NodeSpec => ({
  type, category, unique: false, label: { en: type, pt: type }, help: { en: "", pt: "" }, params: [], outputs: [],
  inputs: inputs.map(([n, t]) => port(n, t)),
});
const nodes = [
  spec("trunk", "generators", []),
  spec("branches", "generators", [["parent", "skeleton"]]),
  spec("leaves", "foliage", [["parent", "skeleton"]]),
  spec("bark_mesh", "meshers", [["skeleton", "skeleton"], ["material", "material"]]),
  spec("pbr_material", "materials", []),
  spec("tree_output", "output", [["meshes", "mesh"]]),
];
const doc = (ids: [string, string][], edges: [string, string][]): TreeDoc => ({
  format: "", schema_version: 1, name: "t", seed: 1,
  graph: { nodes: ids.map(([id, type]) => ({ id, type, params: {} })), edges: edges.map(([from, to]) => ({ from, to })) },
});
const show = (rows: OutlineRow[]): string => rows.map((r) => r.id + (r.children.length ? `(${show(r.children)})` : "")).join(" ");

test("parts stand under what they grow on; materials and the output are left out", () => {
  const d = doc(
    [["trunk", "trunk"], ["boughs", "branches"], ["roots", "branches"], ["leaves", "leaves"], ["bark", "bark_mesh"], ["mat", "pbr_material"], ["out", "tree_output"]],
    [["trunk.s", "boughs.parent"], ["trunk.s", "roots.parent"], ["boughs.s", "leaves.parent"], ["boughs.s", "bark.skeleton"], ["mat.m", "bark.material"], ["bark.mesh", "out.meshes"]],
  );
  assert.equal(show(outline(d, { nodes })), "trunk(boughs(leaves bark) roots)");
});

test("a loop in a broken file does not hide its nodes", () => {
  const d = doc([["a", "branches"], ["b", "branches"]], [["a.s", "b.parent"], ["b.s", "a.parent"]]);
  const text = show(outline(d, { nodes }));
  assert.ok(text.includes("a") && text.includes("b"));
});
