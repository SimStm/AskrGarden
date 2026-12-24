import assert from "node:assert/strict";
import { test } from "node:test";
import { changeOf, displaced, drawnPath, drawnRow, handlesOf, moveKnot, ownerOf, placeOn, removeStem, setChange, simplify, stemAt, stemName, type EditRow, type StemInfo } from "../src/stemEdit.ts";

const stem = (path: string, node: string, parent: number, level: number, points: number[], r = 0.1): StemInfo => ({
  path, node, parent, level, at: 0.5, points, radii: Array(points.length / 3).fill(r),
});
const TREE = [
  stem("trunk:0", "trunk", -1, 0, [0, 0, 0, 0, 5, 0, 0, 10, 0], 0.3),
  stem("trunk:0/boughs:0", "boughs", 0, 1, [0, 5, 0, 2, 6, 0, 4, 7, 0]),
  stem("trunk:0/boughs:1", "boughs", 0, 1, [0, 6, 0, -2, 7, 0]),
  stem("trunk:0/boughs:0/twigs:0", "twigs", 1, 2, [2, 6, 0, 2, 7, 1], 0.02),
];

test("numbers that change nothing are not kept", () => {
  let rows: EditRow[] = setChange([], "a:0", { turn: 20, length: 1 });
  assert.deepEqual(rows, [{ stem: "a:0", turn: 20 }]);
  rows = setChange(rows, "a:0", { turn: 0 });
  assert.deepEqual(rows, []);
});

test("a drawn stem is deleted, any other is hidden", () => {
  const rows: EditRow[] = [{ draw: 2, on: "trunk:0", points: [[1, 1, 1]] }, { stem: "trunk:0/boughs:1000002", turn: 5 }];
  assert.deepEqual(removeStem(rows, "trunk:0/boughs:1000002"), []);
  assert.equal(changeOf(removeStem(rows, "trunk:0/boughs:1"), "trunk:0/boughs:1").hide, true);
});

test("dragging a point keeps what the curve did there", () => {
  const one = moveKnot(undefined, 1, [0, 2, 0]);
  assert.deepEqual(one, [[1, 0, 2, 0]]);
  const mid = displaced(one, 0.5);
  const two = moveKnot(one, 0.5, [1, 0, 0]);
  assert.ok(Math.abs(two[0][2] - mid[1]) < 1e-3 && two[0][1] === 1);
  assert.deepEqual(displaced(two, 1), [0, 2, 0]);
  assert.deepEqual(displaced([[0.5, 0, 1, 0]], 0.9), [0, 1, 0]);
});

test("handles: the knots, and free places away from them", () => {
  assert.deepEqual(handlesOf(undefined), [0.3333, 0.6667, 1]);
  assert.deepEqual(handlesOf([[0.6, 0, 0, 0]]), [0.3333, 0.6, 1]);
});

test("a point on the bark finds its stem", () => {
  assert.equal(stemAt(TREE, [0.3, 2, 0])?.index, 0);
  const twig = stemAt(TREE, [2.02, 6.5, 0.5]);
  assert.ok(twig?.index === 3 && Math.abs(twig.t - 0.5) < 0.05);
  assert.deepEqual(placeOn(TREE[0], 0.75).at, [0, 7.5, 0]);
});

test("a drawn line becomes a few points and belongs to the node that grows there", () => {
  const line = Array.from({ length: 40 }, (_, i) => [i / 20, 5 + Math.sin(i / 12), 0] as [number, number, number]);
  const row = drawnRow([], "trunk:0", 0.5, line)!;
  assert.ok(row.points.length >= 2 && row.points.length < 8 && row.draw === 0);
  assert.equal(drawnRow([], "trunk:0", 0.5, line.slice(0, 1)), null);
  assert.ok(simplify(line, 100).length === 2);
  const nodes = [{ id: "trunk", type: "trunk" }, { id: "boughs", type: "branches" }, { id: "twigs", type: "branches" }];
  assert.equal(ownerOf(TREE, 0, nodes), "boughs");
  assert.equal(ownerOf(TREE, 1, nodes), "twigs");
  assert.equal(ownerOf(TREE, 3, nodes), "twigs");
  assert.equal(ownerOf(TREE, 1, nodes, "boughs"), "boughs"); // the chosen node, when it grows from there
  assert.equal(ownerOf(TREE, 0, nodes, "twigs"), "boughs"); // twigs do not grow on the trunk
  assert.deepEqual(stemName(drawnPath("trunk:0", "boughs", row)), { node: "boughs", number: 1, drawn: true });
});
