import assert from "node:assert/strict";
import { test } from "node:test";
import { addLod, removeLod, setDetail, setSize, suggestedSizes } from "../src/lods.ts";

test("suggested sizes are those of the server", () => {
  assert.deepEqual(suggestedSizes(3, false), [0.5, 0.225, 0.02]);
  assert.deepEqual(suggestedSizes(1, false), [0.02]);
  assert.deepEqual(suggestedSizes(3, true), [0.5, 0.2449, 0.12]);
});

test("the chain never goes up", () => {
  const c = { lods: [1, 0.5, 0.2], sizes: [] as number[] };
  assert.deepEqual(addLod(c), { lods: [1, 0.5, 0.2, 0.1], sizes: [] });
  assert.deepEqual(setDetail(c, 1, 0.1).lods, [1, 0.2, 0.2]);
  assert.deepEqual(setDetail(c, 2, 0.9).lods, [1, 0.5, 0.5]);
  const own = setSize(c, [0.5, 0.225, 0.02], 1, 0.9);
  assert.deepEqual(own.sizes, [0.5, 0.5, 0.02]);
  assert.deepEqual(removeLod(own, 0), { lods: [0.5, 0.2], sizes: [0.5, 0.02] });
  assert.equal(addLod(own).sizes.length, 4);
});
