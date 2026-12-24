import assert from "node:assert/strict";
import { test } from "node:test";
import { CONDITIONS, DEFAULT_WIND, conditionOf, suggestWind, windAt, windProfile } from "../src/components/windModel.ts";

test("a project without wind numbers keeps the defaults", () => {
  assert.deepEqual(windProfile(undefined), DEFAULT_WIND);
  assert.equal(windProfile({ wind_sway: 7, wind_branch: "x" }).wind_sway, 7);
  assert.equal(windProfile({ wind_sway: 7, wind_branch: "x" }).wind_branch, DEFAULT_WIND.wind_branch);
});

test("gusts stay between nothing and twice the wind, and no gusts is a steady wind", () => {
  for (let s = 0; s < 60; s += 0.25) {
    assert.equal(windAt(s, 0.4, 0), 0.4);
    const v = windAt(s, 0.5, 1);
    assert.ok(v >= -1e-9 && v <= 1 + 1e-9);
  }
});

test("a condition is recognized from its numbers", () => {
  assert.equal(conditionOf(CONDITIONS.storm.windStrength, CONDITIONS.storm.windGust), "storm");
  assert.equal(conditionOf(0.33, 0.5), null);
});

test("the helper makes tall trees slower and stiff trees move less", () => {
  assert.ok(suggestWind("medium", 25).wind_sway_speed < suggestWind("medium", 4).wind_sway_speed);
  assert.ok(suggestWind("stiff", 12).wind_branch < suggestWind("supple", 12).wind_branch);
});
