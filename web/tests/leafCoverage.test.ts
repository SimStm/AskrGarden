import test from "node:test";
import assert from "node:assert/strict";
import { coverageFactors } from "../src/components/leafCoverage.ts";

const share = (a: ArrayLike<number>, k: number, cut: number) => Array.from(a).filter((x) => x * k >= cut).length / a.length;
const half = (a: Float32Array, n: number) => {
  const out = new Float32Array((n / 2) ** 2);
  for (let y = 0; y < n / 2; y++)
    for (let x = 0; x < n / 2; x++) out[(y * n) / 2 + x] = (a[2 * y * n + 2 * x] + a[2 * y * n + 2 * x + 1] + a[(2 * y + 1) * n + 2 * x] + a[(2 * y + 1) * n + 2 * x + 1]) / 4;
  return out;
};

test("thin needles keep their share of the picture in the smaller copies", () => {
  const n = 256;
  const alpha = new Float32Array(n * n);
  for (let y = 0; y < n; y++) for (let x = 0; x < n; x++) alpha[y * n + x] = (x * 3 + y) % 23 < 2 ? 1 : 0;
  const k = coverageFactors(alpha, n, n, 0.5);
  assert.equal(k[0], 1);
  const first = share(alpha, 1, 0.5);
  let [a, size] = [alpha, n];
  for (let level = 1; level < 3; level++) {
    [a, size] = [half(a, size), size / 2];
    assert.ok(share(a, 1, 0.5) < first * 0.9 || level === 1);
    assert.ok(share(a, k[level], 0.5) >= first * 0.95, `level ${level}`);
  }
});

test("a full or an empty picture is left alone", () => {
  for (const v of [0, 1]) assert.ok(coverageFactors(new Float32Array(64 * 64).fill(v), 64, 64, 0.5).every((k) => k === 1));
});
