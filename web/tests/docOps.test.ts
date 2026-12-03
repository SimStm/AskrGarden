// Graph edit rules of the editor (node --test runs TypeScript by type stripping; no build step).
import assert from "node:assert/strict";
import { test } from "node:test";
import { addNode, buildKey, connect, connectionProblem, newNodeId, removeNodes, setPositions } from "../src/docOps.ts";
import type { Catalog, TreeDoc } from "../src/types.ts";

const port = (name: string, type: string, multi = false) => ({ name, type, multi, optional: false, help: { en: "", pt: "" } });
const spec = (type: string, inputs: ReturnType<typeof port>[], outputs: ReturnType<typeof port>[]) => ({
  type,
  category: "generators",
  label: { en: type, pt: type },
  help: { en: "", pt: "" },
  unique: false,
  inputs,
  outputs,
  params: [{ name: "count", kind: "int" as const, default: 3, min: 0, max: 9, step: null, options: [], varying: false, group: "main", label: { en: "", pt: "" }, help: { en: "", pt: "" } }],
});

const catalog: Catalog = {
  format: "treegen-nodes",
  generator: "test",
  value_types: ["skeleton", "mesh"],
  nodes: [
    spec("trunk", [], [port("skeleton", "skeleton")]),
    spec("branches", [port("parent", "skeleton")], [port("skeleton", "skeleton")]),
    spec("bark_mesher", [port("skeleton", "skeleton")], [port("mesh", "mesh")]),
    spec("tree_output", [port("meshes", "mesh", true)], []),
  ],
};

const doc = (): TreeDoc => ({
  format: "treegen",
  schema_version: 1,
  name: "t",
  seed: 1,
  graph: {
    nodes: [
      { id: "trunk", type: "trunk", params: {} },
      { id: "boughs", type: "branches", params: {} },
      { id: "bark", type: "bark_mesher", params: {} },
      { id: "out", type: "tree_output", params: {} },
    ],
    edges: [
      { from: "trunk.skeleton", to: "boughs.parent" },
      { from: "boughs.skeleton", to: "bark.skeleton" },
    ],
  },
  editor: { positions: {} },
});

test("wrong value types are refused", () => {
  assert.equal(connectionProblem(doc(), catalog, "bark.mesh", "boughs.parent"), "mesh → skeleton");
  assert.equal(connectionProblem(doc(), catalog, "bark.mesh", "out.meshes"), null);
});

test("cycles are refused", () => {
  const d = addNode(doc(), catalog.nodes[1], [0, 0]).doc; // branches_2
  const d2 = connect(d, catalog, "boughs.skeleton", "branches.parent");
  assert.equal(connectionProblem(d2, catalog, "branches.skeleton", "trunk.skeleton"), "unknown port");
  assert.equal(connectionProblem(d2, catalog, "boughs.skeleton", "boughs.parent"), "a node cannot feed itself");
  const d3 = connect(d2, catalog, "branches.skeleton", "bark.skeleton");
  assert.equal(connectionProblem(d3, catalog, "bark.mesh", "out.meshes"), null);
  // boughs -> branches already exists; branches -> boughs would close a loop
  assert.equal(connectionProblem(d3, catalog, "branches.skeleton", "boughs.parent"), "cycle");
});

test("a single input keeps only the newest edge; a multi input keeps all", () => {
  let d = connect(doc(), catalog, "trunk.skeleton", "bark.skeleton");
  assert.deepEqual(d.graph.edges.filter((e) => e.to === "bark.skeleton").map((e) => e.from), ["trunk.skeleton"]);
  d = connect(d, catalog, "bark.mesh", "out.meshes");
  d = addNode(d, catalog.nodes[2], [0, 0]).doc;
  d = connect(d, catalog, "bark_mesher.mesh", "out.meshes");
  assert.equal(d.graph.edges.filter((e) => e.to === "out.meshes").length, 2);
});

test("new ids are unique and defaults are filled", () => {
  const r = addNode(doc(), catalog.nodes[1], [10, 20]);
  assert.equal(r.id, "branches");
  assert.deepEqual(r.doc.graph.nodes.at(-1)!.params, { count: 3 });
  assert.deepEqual(r.doc.editor!.positions[r.id], [10, 20]);
  assert.equal(newNodeId(r.doc, "branches"), "branches_2");
});

test("removing a node removes its edges and position", () => {
  const d = removeNodes(setPositions(doc(), { boughs: [1, 2] }), ["boughs"]);
  assert.equal(d.graph.edges.length, 0);
  assert.equal(d.editor!.positions.boughs, undefined);
});

test("moving nodes does not change the build key", () => {
  const d = doc();
  assert.equal(buildKey(d), buildKey(setPositions(d, { trunk: [100, 100] })));
  assert.notEqual(buildKey(d), buildKey({ ...d, seed: 2 }));
});
