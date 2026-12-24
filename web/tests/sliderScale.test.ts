import assert from "node:assert/strict";
import { test } from "node:test";
import { sliderScale } from "../src/sliderScale.ts";

test("a wide range gives its everyday values room and still reaches both ends", () => {
  const s = sliderScale({ kind: "int", min: 0, max: 500, default: 8 }, 1);
  assert.ok(s.toSlider(8) > 0.2 && s.toSlider(8) < 0.5);
  assert.equal(s.toValue(0), 0);
  assert.equal(s.toValue(1), 500);
});

test("there and back is the same value", () => {
  for (const spec of [{ kind: "float", min: 0.1, max: 80, default: 7 }, { kind: "float", min: 0, max: 1, default: 0.3 }, { kind: "float", min: -180, max: 180, default: 0 }]) {
    const s = sliderScale(spec, 0.01);
    for (const v of [spec.min, 0.25, 0.5, spec.max]) assert.ok(Math.abs(s.toValue(s.toSlider(v)) - v) < 0.006, `${v}`);
  }
});

test("a range around zero stays even", () => {
  assert.equal(sliderScale({ kind: "float", min: -180, max: 180, default: 30 }, 1).toSlider(0), 0.5);
});
