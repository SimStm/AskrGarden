// Dock layout rules (node --test runs TypeScript by type stripping; no build step).
import assert from "node:assert/strict";
import { test } from "node:test";
import {
  PRESETS,
  WORKSPACES,
  WORKSPACE_LAYOUT,
  checkLayout,
  dockPanelAtEdge,
  dropRect,
  dropTargetAt,
  layoutFile,
  loadLayout,
  panelsOf,
  parseLayoutFile,
  resizeAt,
  type LayoutNode,
  type Split,
} from "../src/layout.ts";

const sum = (a: number[]) => a.reduce((x, y) => x + y, 0);
const near = (a: number[], b: number[]) => a.forEach((v, i) => assert.ok(Math.abs(v - b[i]) < 1e-6, `${a} vs ${b}`));

test("gutter drag grows the block and takes the space from the last one", () => {
  near(resizeAt([30, 30, 40], 0, 10), [40, 30, 30]);
  near(resizeAt([30, 30, 40], 1, 10), [30, 40, 30]);
});

test("gutter drag back gives the space to the last block", () => {
  near(resizeAt([30, 30, 40], 0, -10), [20, 30, 50]);
});

test("when the last block reaches its minimum the one before it gives space", () => {
  near(resizeAt([30, 30, 40], 0, 36), [66, 26, 8]);
  near(resizeAt([30, 30, 40], 0, 60), [30 + 54, 8, 8]);
});

test("the drag stops when nothing after the gutter can give more; sizes keep their sum", () => {
  const r = resizeAt([30, 30, 40], 0, 500);
  near(r, [84, 8, 8]);
  assert.ok(Math.abs(sum(r) - 100) < 1e-6);
});

test("a block cannot shrink below the minimum, and two blocks behave as before", () => {
  near(resizeAt([30, 30, 40], 0, -100), [8, 30, 62]);
  near(resizeAt([50, 50], 0, 20), [70, 30]);
  near(resizeAt([50, 50], 0, 100), [92, 8]);
  near(resizeAt([50, 50], 0, -100), [8, 92]);
});

test("a block already below the minimum is not pushed further", () => {
  near(resizeAt([5, 5, 90], 0, 10), [15, 5, 80]);
});

const rect = (x: number, y: number, w: number, h: number) => ({ x, y, w, h });
const dock = rect(0, 0, 1000, 600);
const groups = [
  { id: "a", rect: rect(4, 4, 490, 592), header: 30 },
  { id: "b", rect: rect(500, 4, 496, 592), header: 30 },
];

test("drop targets: tab bars, window edges, group sides and centre", () => {
  assert.equal(dropTargetAt(200, 15, dock, groups), null); // tab bar of a: the tabs take it
  assert.deepEqual(dropTargetAt(10, 300, dock, groups), { kind: "edge", zone: "left" });
  assert.deepEqual(dropTargetAt(990, 300, dock, groups), { kind: "edge", zone: "right" });
  assert.deepEqual(dropTargetAt(250, 595, dock, groups), { kind: "edge", zone: "bottom" });
  assert.deepEqual(dropTargetAt(250, 70, dock, groups), { kind: "edge", zone: "top" }); // under the tab bar: top band
  assert.deepEqual(dropTargetAt(300, 300, dock, groups), { kind: "group", group: "a", zone: "center" });
  assert.deepEqual(dropTargetAt(450, 300, dock, groups), { kind: "group", group: "a", zone: "right" });
  assert.deepEqual(dropTargetAt(560, 300, dock, groups), { kind: "group", group: "b", zone: "left" });
  assert.deepEqual(dropTargetAt(250, 500, dock, groups), { kind: "group", group: "a", zone: "bottom" });
  assert.equal(dropTargetAt(-5, 10, dock, groups), null);
});

test("the highlight is half a group, the whole body, or the edge band", () => {
  assert.deepEqual(dropRect({ kind: "group", group: "a", zone: "right" }, dock, groups), rect(249, 4, 245, 592));
  assert.deepEqual(dropRect({ kind: "group", group: "a", zone: "center" }, dock, groups), rect(4, 34, 490, 562));
  assert.deepEqual(dropRect({ kind: "edge", zone: "left" }, dock, groups), rect(0, 0, 250, 600));
  assert.deepEqual(dropRect({ kind: "edge", zone: "bottom" }, dock, groups), rect(0, 420, 1000, 180));
});

test("an edge drop makes a full-height column or full-width row at the root", () => {
  const l = PRESETS.default();
  const left = dockPanelAtEdge(l, "problems", "left") as Split;
  assert.equal(left.kind, "split");
  assert.equal(left.dir, "row");
  assert.equal(left.children.length, 4); // merged into the root row, not nested
  assert.deepEqual(panelsOf(left.children[0]), ["problems"]);
  assert.ok(Math.abs(left.sizes[0] - 25) < 0.01 && Math.abs(sum(left.sizes) - 100) < 0.1);
  const bottom = dockPanelAtEdge(l, "problems", "bottom") as Split;
  assert.equal(bottom.dir, "col");
  assert.deepEqual(panelsOf(bottom.children[1]), ["problems"]);
  assert.equal(panelsOf(bottom).length, panelsOf(l).length);
  assert.equal(new Set(panelsOf(bottom)).size, panelsOf(bottom).length);
});

test("the default: nodes + scene | preview over graph + problems | properties; the earlier ones are kept", () => {
  const d = PRESETS.default() as Split;
  assert.equal(d.dir, "row");
  near(d.sizes, [16, 62, 22]);
  assert.deepEqual(d.children.map(panelsOf), [["library", "scene"], ["viewport:1", "graph", "problems"], ["inspector"]]);
  near((PRESETS.graph() as Split).sizes, [28, 18, 54]);
  const c = PRESETS.classic() as Split;
  assert.equal(c.children.length, 3);
  assert.deepEqual(panelsOf(c.children[0]), ["library"]);
  for (const k of Object.keys(PRESETS)) assert.ok(checkLayout(PRESETS[k]()), k);
});

test("loadLayout keeps a stored layout and falls back to the default for a bad one", () => {
  const mine: LayoutNode = PRESETS.classic();
  assert.deepEqual(panelsOf(loadLayout(JSON.parse(JSON.stringify(mine)))), panelsOf(mine));
  assert.deepEqual(panelsOf(loadLayout({ kind: "nope" })), panelsOf(PRESETS.default()));
  assert.equal(checkLayout({ kind: "tabs", id: "g", tabs: ["graph", "graph"], active: "graph" }), null); // twice
  assert.equal(checkLayout({ kind: "tabs", id: "g", tabs: ["mystery"], active: "mystery" }), null); // unknown panel
});

test("layout files: round trip, viewports kept only for the previews present, bad files refused", () => {
  const l = PRESETS.quad();
  const f = layoutFile("  Quad ", l, { "viewport:1": { view: "front" }, "viewport:9": { view: "top" } });
  assert.equal(f.name, "Quad");
  assert.deepEqual(Object.keys(f.viewports), ["viewport:1"]);
  const r = parseLayoutFile(JSON.parse(JSON.stringify(f)));
  assert.ok(r.ok);
  if (r.ok) assert.deepEqual(panelsOf(r.doc.layout), panelsOf(l));
  assert.deepEqual(parseLayoutFile({ ...f, format: "x" }), { ok: false, error: "format" });
  assert.deepEqual(parseLayoutFile({ ...f, version: 99 }), { ok: false, error: "version" });
  assert.deepEqual(parseLayoutFile({ ...f, layout: { kind: "tabs", id: "g", tabs: [], active: "" } }), { ok: false, error: "layout" });
  assert.deepEqual(parseLayoutFile({ ...f, name: "" }), { ok: false, error: "format" });
  assert.deepEqual(parseLayoutFile(null), { ok: false, error: "format" });
});

test("every workspace has a valid layout with a preview and the properties, and keeps its own stored one", () => {
  for (const w of WORKSPACES) {
    const l = WORKSPACE_LAYOUT[w]();
    assert.ok(checkLayout(l), w);
    assert.ok(panelsOf(l).includes("viewport:1") && panelsOf(l).includes("inspector"), w);
    assert.deepEqual(panelsOf(loadLayout(undefined, w)), panelsOf(l));
  }
  assert.deepEqual(panelsOf(loadLayout(PRESETS.columns(), "wind")), panelsOf(PRESETS.columns()));
});
