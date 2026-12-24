// Resolution of the moving preview: it follows the GPU time and settles.
import assert from "node:assert/strict";
import test from "node:test";
import { costFromPace, nextScale } from "../src/components/viewportPace.ts";

/** Runs the controller on a card that needs `full` ms for a full-size frame. */
const settle = (full: number, start = 1): number[] => {
  const seen = [start];
  for (let i = 0; i < 40; i++) seen.push(nextScale(seen[seen.length - 1], full * seen[seen.length - 1] ** 2));
  return seen;
};

test("a fast card keeps the full resolution", () => {
  assert.deepEqual(new Set(settle(3)), new Set([1]));
});

test("a slow card gets a smaller picture that no longer changes", () => {
  for (const ms of [10, 14, 20, 30]) {
    const seen = settle(ms);
    const last = seen[seen.length - 1];
    assert.ok(last < 1 && last >= 0.5, `${ms} ms -> ${last}`);
    assert.ok(ms * last ** 2 <= 9, `${ms} ms still takes ${ms * last ** 2}`);
    assert.equal(new Set(seen.slice(-10)).size, 1);
  }
});

test("the scale never goes below a half and comes back when the scene gets light", () => {
  assert.equal(settle(500).at(-1), 0.5);
  assert.equal(settle(3, 0.5).at(-1), 1);
});

test("without a GPU timer a slow pace lowers the resolution and a normal one never raises it", () => {
  assert.ok(nextScale(1, costFromPace(60)) < 1);
  assert.equal(nextScale(1, costFromPace(16.7)), 1);
  assert.equal(nextScale(0.6, costFromPace(16.7)), 0.6);
});
