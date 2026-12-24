import assert from "node:assert/strict";
import { test } from "node:test";
import { addPoint, movePoint, nearestEdge, pointsOf, removePoint, setRow, type CutRow } from "../src/cutout.ts";

const SQUARE: CutRow = { outline: [[0, 0], [1, 0], [1, 1], [0, 1]] };

test("a point on the outline is a corner, any other one goes inside", () => {
  const edge = addPoint(SQUARE, [0.98, 0.5], 0.05);
  assert.deepEqual(edge.row.outline![2], [0.98, 0.5]);
  assert.equal(edge.index, 2);
  const inside = addPoint(edge.row, [0.5, 0.5], 0.05);
  assert.equal(inside.index, 5);
  assert.equal(pointsOf(inside.row).length, 6);
  assert.deepEqual(pointsOf(movePoint(inside.row, 5, [2, 0.4]))[5], [1, 0.4]); // kept in the picture
});

test("a wide picture measures its edges as it looks", () => {
  assert.equal(nearestEdge(SQUARE.outline!, [0.1, 0.2], 1).i, 3);
  assert.equal(nearestEdge(SQUARE.outline!, [0.1, 0.2], 4).i, 0);
});

test("a cutout keeps three corners", () => {
  let row = SQUARE;
  for (let i = 0; i < 4; i++) row = removePoint(row, 0);
  assert.equal(row.outline!.length, 3);
});

test("regions without a cutout are kept in place, and none at all is an empty list", () => {
  assert.deepEqual(setRow([], 1, 3, SQUARE), [null, SQUARE, null]);
  assert.deepEqual(setRow([null, SQUARE, null], 1, 3, null), []);
});
