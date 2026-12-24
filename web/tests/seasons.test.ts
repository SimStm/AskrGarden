import assert from "node:assert/strict";
import { test } from "node:test";
import { SUGGESTED, hasSeasons, patchRow } from "../src/seasons.ts";

test("a season keeps only what it says", () => {
  const a = patchRow({}, "autumn", { color: [1, 0.5, 0], keep: 1 });
  assert.deepEqual(a, { autumn: { color: [1, 0.5, 0] } });
  const b = patchRow({ ...a, winter: { keep: 0 } }, "autumn", { color: undefined, amount: 0.4 });
  assert.deepEqual(b, { winter: { keep: 0 } });
  assert.equal(hasSeasons(b), true);
  assert.equal(hasSeasons(patchRow(b, "winter", { keep: 1 })), false);
  assert.deepEqual(patchRow(SUGGESTED, "summer", {}), SUGGESTED);
});
