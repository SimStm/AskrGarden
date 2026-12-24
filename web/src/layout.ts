// The dock layout: a tree of splits (rows/columns) whose leaves are tab groups of panels. Pure functions only.
import { z } from "zod";

export type Zone = "left" | "right" | "top" | "bottom" | "center";
export interface TabGroup {
  kind: "tabs";
  id: string;
  tabs: string[];
  active: string;
}
export interface Split {
  kind: "split";
  id: string;
  dir: "row" | "col";
  sizes: number[];
  children: LayoutNode[];
}
export type LayoutNode = TabGroup | Split;

const TabGroupSchema = z.object({
  kind: z.literal("tabs"),
  id: z.string(),
  tabs: z.array(z.string()).min(1),
  active: z.string(),
});
const LayoutSchema: z.ZodType<LayoutNode> = z.lazy(() =>
  z.union([
    TabGroupSchema,
    z.object({
      kind: z.literal("split"),
      id: z.string(),
      dir: z.enum(["row", "col"]),
      sizes: z.array(z.number().positive()),
      children: z.array(LayoutSchema).min(1),
    }),
  ]),
);

let counter = 0;
const uid = (p: string) => `${p}${Date.now().toString(36)}${(counter++).toString(36)}`;
const group = (tabs: string[], active = tabs[0]): TabGroup => ({ kind: "tabs", id: uid("g"), tabs, active });
const split = (dir: "row" | "col", sizes: number[], children: LayoutNode[]): Split => ({
  kind: "split",
  id: uid("s"),
  dir,
  sizes,
  children,
});

export const FIXED_PANELS = ["library", "scene", "graph", "inspector", "problems", "materials", "maps", "cutout", "conditions", "gusts", "bones"] as const;
export const isViewport = (id: string) => id.startsWith("viewport:");

/** The editor's three workspaces. Each keeps its own dock layout; the tree and the previews are the same in all. */
export const WORKSPACES = ["model", "materials", "wind"] as const;
export type Workspace = (typeof WORKSPACES)[number];
export const WORKSPACE_LAYOUT: Record<Workspace, () => LayoutNode> = {
  model: () => PRESETS.default(),
  /** the materials | the leaf cutout and the tree over the maps of the chosen material | its properties */
  materials: () =>
    split("row", [16, 62, 22], [
      group(["materials"]),
      split("col", [62, 38], [group(["cutout", "viewport:1"]), group(["maps"])]),
      group(["inspector"]),
    ]),
  /** wind conditions | the tree over the gusts in time and the bones | wind properties */
  wind: () =>
    split("row", [16, 62, 22], [
      group(["conditions"]),
      split("col", [68, 32], [group(["viewport:1"]), group(["gusts", "bones"])]),
      group(["inspector"]),
    ]),
};

export const PRESETS: Record<string, () => LayoutNode> = {
  /** nodes + scene | the preview over the graph + problems | properties */
  default: () =>
    split("row", [16, 62, 22], [
      group(["library", "scene"], "library"),
      split("col", [62, 38], [group(["viewport:1"]), group(["graph", "problems"], "graph")]),
      group(["inspector"]),
    ]),
  /** a tall graph: preview on the left | properties + nodes in the middle | graph + problems on the right */
  graph: () =>
    split("row", [28, 18, 54], [
      group(["viewport:1"]),
      group(["inspector", "library"], "inspector"),
      group(["graph", "problems"], "graph"),
    ]),
  /** the first default: nodes left, graph in the middle, preview over properties on the right */
  classic: () =>
    split("row", [15, 51, 34], [
      group(["library"]),
      group(["graph"]),
      split("col", [54, 46], [group(["viewport:1"]), group(["inspector", "problems"])]),
    ]),
  /** a big preview, the graph and the properties below it */
  preview: () =>
    split("col", [62, 38], [
      split("row", [78, 22], [group(["viewport:1"]), group(["inspector", "problems"])]),
      split("row", [18, 82], [group(["library"]), group(["graph"])]),
    ]),
  /** library, graph, preview and properties side by side */
  columns: () =>
    split("row", [13, 37, 28, 22], [
      group(["library"]),
      group(["graph"]),
      group(["viewport:1"]),
      group(["inspector", "problems"]),
    ]),
  /** four previews (perspective, front, side, top) beside the graph */
  quad: () =>
    split("row", [14, 36, 50], [
      group(["library"]),
      split("col", [58, 42], [group(["graph"]), group(["inspector", "problems"])]),
      split("col", [50, 50], [
        split("row", [50, 50], [group(["viewport:1"]), group(["viewport:2"])]),
        split("row", [50, 50], [group(["viewport:3"]), group(["viewport:4"])]),
      ]),
    ]),
};

export function panelsOf(n: LayoutNode): string[] {
  return n.kind === "tabs" ? n.tabs : n.children.flatMap(panelsOf);
}

export function groupOf(n: LayoutNode, panel: string): TabGroup | null {
  if (n.kind === "tabs") return n.tabs.includes(panel) ? n : null;
  for (const c of n.children) {
    const g = groupOf(c, panel);
    if (g) return g;
  }
  return null;
}

export function findGroup(n: LayoutNode, id: string): TabGroup | null {
  if (n.kind === "tabs") return n.id === id ? n : null;
  for (const c of n.children) {
    const g = findGroup(c, id);
    if (g) return g;
  }
  return null;
}

/** Drop empty groups, unwrap one-child splits and merge a split into a parent of the same direction. */
export function normalize(n: LayoutNode): LayoutNode | null {
  if (n.kind === "tabs") {
    if (!n.tabs.length) return null;
    return n.tabs.includes(n.active) ? n : { ...n, active: n.tabs[0] };
  }
  const kids: LayoutNode[] = [];
  const sizes: number[] = [];
  n.children.forEach((c, i) => {
    const k = normalize(c);
    if (!k) return;
    const size = n.sizes[i] ?? 1;
    if (k.kind === "split" && k.dir === n.dir) {
      const total = k.sizes.reduce((a, b) => a + b, 0) || 1;
      k.children.forEach((g, j) => {
        kids.push(g);
        sizes.push((size * k.sizes[j]) / total);
      });
    } else {
      kids.push(k);
      sizes.push(size);
    }
  });
  if (!kids.length) return null;
  if (kids.length === 1) return kids[0];
  const total = sizes.reduce((a, b) => a + b, 0) || 1;
  return { ...n, children: kids, sizes: sizes.map((s) => +((s * 100) / total).toFixed(3)) };
}

function mapNode(n: LayoutNode, fn: (n: LayoutNode) => LayoutNode): LayoutNode {
  const m = n.kind === "split" ? { ...n, children: n.children.map((c) => mapNode(c, fn)) } : n;
  return fn(m);
}

export function removePanel(root: LayoutNode, panel: string): LayoutNode | null {
  return normalize(
    mapNode(root, (n) => (n.kind === "tabs" && n.tabs.includes(panel) ? { ...n, tabs: n.tabs.filter((t) => t !== panel) } : n)),
  );
}

export function setActive(root: LayoutNode, panel: string): LayoutNode {
  return mapNode(root, (n) => (n.kind === "tabs" && n.tabs.includes(panel) ? { ...n, active: panel } : n));
}

export function setSizes(root: LayoutNode, splitId: string, sizes: number[]): LayoutNode {
  return mapNode(root, (n) => (n.kind === "split" && n.id === splitId ? { ...n, sizes } : n));
}

/** Put `panel` (removed from wherever it is) into the group `targetId`: as a tab (centre) or as a new split. */
export function dockPanel(root: LayoutNode, panel: string, targetId: string, zone: Zone, index?: number): LayoutNode {
  const target = findGroup(root, targetId);
  if (!target) return root;
  if (zone !== "center" && target.tabs.length === 1 && target.tabs[0] === panel) return root; // onto itself
  const without = mapNode(root, (n) =>
    n.kind === "tabs" && n.tabs.includes(panel) ? { ...n, tabs: n.tabs.filter((t) => t !== panel) } : n,
  );
  const placed = mapNode(without, (n) => {
    if (n.kind !== "tabs" || n.id !== targetId) return n;
    if (zone === "center") {
      const tabs = [...n.tabs];
      tabs.splice(index ?? tabs.length, 0, panel);
      return { ...n, tabs, active: panel };
    }
    const fresh = group([panel]);
    const first = zone === "left" || zone === "top";
    return split(zone === "left" || zone === "right" ? "row" : "col", [50, 50], first ? [fresh, n] : [n, fresh]);
  });
  return normalize(placed) ?? root;
}

/** The share of the dock a panel dropped on a window edge takes: a column (left / right) or a row (top / bottom). */
export const EDGE_SHARE = { row: 0.25, col: 0.3 } as const;

/** Put `panel` (removed from wherever it is) in a new full-height column or full-width row at the root. */
export function dockPanelAtEdge(root: LayoutNode, panel: string, edge: Exclude<Zone, "center">): LayoutNode {
  const without = normalize(
    mapNode(root, (n) => (n.kind === "tabs" && n.tabs.includes(panel) ? { ...n, tabs: n.tabs.filter((t) => t !== panel) } : n)),
  );
  if (!without) return root; // the panel was the only one
  const dir = edge === "left" || edge === "right" ? "row" : "col";
  const share = EDGE_SHARE[dir] * 100;
  const first = edge === "left" || edge === "top";
  const fresh = group([panel]);
  return normalize(split(dir, first ? [share, 100 - share] : [100 - share, share], first ? [fresh, without] : [without, fresh])) ?? root;
}

/**
 * Drag a gutter: block `i` of a split changes by `delta` (the same unit as `sizes`, positive = grows) and the space
 * comes from, or goes to, the LAST block; when that one is at its minimum the next one before it gives (cascade), so
 * the blocks between the gutter and the end keep their size as long as the last ones can absorb it. `sizes` are the
 * sizes at the start of the drag; a block already below `min` is never pushed further down.
 */
export function resizeAt(sizes: number[], i: number, delta: number, min = 8): number[] {
  const n = sizes.length;
  if (i < 0 || i >= n - 1) return sizes;
  const floor = (j: number) => Math.min(min, sizes[j]);
  const out = [...sizes];
  if (delta >= 0) {
    let room = 0;
    for (let j = i + 1; j < n; j++) room += sizes[j] - floor(j);
    let left = Math.min(delta, room);
    out[i] += left;
    for (let j = n - 1; j > i && left > 1e-9; j--) {
      const take = Math.min(left, sizes[j] - floor(j));
      out[j] -= take;
      left -= take;
    }
  } else {
    const give = Math.min(-delta, sizes[i] - floor(i));
    out[i] -= give;
    out[n - 1] += give;
  }
  return out.map((v) => +v.toFixed(3));
}

export interface Rect {
  x: number;
  y: number;
  w: number;
  h: number;
}
export type DropTarget =
  | { kind: "group"; group: string; zone: Zone }
  | { kind: "edge"; zone: Exclude<Zone, "center"> };

/** Outer share of a group (per side) that splits it on that side; the middle joins as a tab. */
export const GROUP_EDGE = 0.28;

/**
 * Where a tab dropped at the point (px, py) goes, or null (outside the dock, on a tab bar: the sortable tabs take
 * that). Priority: a band along the dock's own edges (a new column / row at the root), then the group under the
 * point: its outer 28% per side splits it on that side (the nearest side wins in corners), the middle joins.
 * `groups` give each group's rect and the height of its tab bar.
 */
export function dropTargetAt(px: number, py: number, dock: Rect, groups: { id: string; rect: Rect; header: number }[]): DropTarget | null {
  if (px < dock.x || py < dock.y || px > dock.x + dock.w || py > dock.y + dock.h) return null;
  const inside = (c: { rect: Rect }) => px >= c.rect.x && px <= c.rect.x + c.rect.w && py >= c.rect.y && py <= c.rect.y + c.rect.h;
  if (groups.some((c) => inside(c) && py < c.rect.y + c.header)) return null; // a tab bar: tabs take it
  const band = (len: number) => Math.min(72, Math.max(36, len * 0.08));
  const bx = band(dock.w);
  const by = band(dock.h);
  // the top band starts under the tab bars of the groups along the top edge, so it never covers them
  const topInset = Math.max(0, ...groups.filter((c) => c.rect.y - dock.y < 8).map((c) => c.header));
  const edges: [Exclude<Zone, "center">, number][] = [
    ["left", (px - dock.x) / bx],
    ["right", (dock.x + dock.w - px) / bx],
    ["top", (py - dock.y - topInset) / by],
    ["bottom", (dock.y + dock.h - py) / by],
  ];
  const near = edges.filter(([, d]) => d <= 1).sort((a, b) => a[1] - b[1])[0];
  if (near) return { kind: "edge", zone: near[0] };
  const g = groups.find(inside);
  if (!g) return null;
  const r = g.rect;
  const bodyH = Math.max(1, r.h - g.header);
  const rx = (px - r.x) / r.w;
  const ry = (py - r.y - g.header) / bodyH;
  const sides: [Zone, number][] = [
    ["left", rx],
    ["right", 1 - rx],
    ["top", ry],
    ["bottom", 1 - ry],
  ];
  const side = sides.sort((a, b) => a[1] - b[1])[0];
  return { kind: "group", group: g.id, zone: side[1] < GROUP_EDGE ? side[0] : "center" };
}

/** The screen area a drop would give the panel (what the dock highlights). */
export function dropRect(t: DropTarget, dock: Rect, groups: { id: string; rect: Rect; header: number }[]): Rect | null {
  if (t.kind === "edge") {
    const horizontal = t.zone === "left" || t.zone === "right";
    const share = EDGE_SHARE[horizontal ? "row" : "col"];
    if (horizontal) return { x: t.zone === "left" ? dock.x : dock.x + dock.w * (1 - share), y: dock.y, w: dock.w * share, h: dock.h };
    return { x: dock.x, y: t.zone === "top" ? dock.y : dock.y + dock.h * (1 - share), w: dock.w, h: dock.h * share };
  }
  const g = groups.find((c) => c.id === t.group);
  if (!g) return null;
  const { x, y, w, h } = g.rect;
  switch (t.zone) {
    case "left":
      return { x, y, w: w / 2, h };
    case "right":
      return { x: x + w / 2, y, w: w / 2, h };
    case "top":
      return { x, y, w, h: h / 2 };
    case "bottom":
      return { x, y: y + h / 2, w, h: h / 2 };
    default:
      return { x, y: y + g.header, w, h: h - g.header };
  }
}

/** Add a panel that is not in the layout yet, beside (or as a tab of) a sensible neighbour. */
export function addPanel(root: LayoutNode, panel: string): LayoutNode {
  if (panelsOf(root).includes(panel)) return setActive(root, panel);
  const all = panelsOf(root);
  if (isViewport(panel)) {
    const other = all.filter(isViewport).pop();
    if (other) return dockPanel(root, panel, groupOf(root, other)!.id, "right");
  }
  // panels that share a place come back as tabs of each other
  const side = ["library", "scene", "materials", "conditions"];
  const below = ["graph", "problems", "maps", "gusts", "bones"];
  if (panel === "cutout") {
    const view = all.find(isViewport);
    if (view) return dockPanel(root, panel, groupOf(root, view)!.id, "center");
  }
  const mates = [side, below].find((l) => l.includes(panel))?.find((m) => m !== panel && all.includes(m));
  if (mates) return dockPanel(root, panel, groupOf(root, mates)!.id, "center");
  const partner = { inspector: "problems", problems: "inspector", library: "graph", graph: "library" }[panel];
  if (partner && all.includes(partner)) {
    const zone: Zone = panel === "library" ? "left" : panel === "graph" ? "right" : "center";
    return dockPanel(root, panel, groupOf(root, partner)!.id, zone);
  }
  return normalize(split("row", [70, 30], [root, group([panel])])) ?? root;
}

export function nextViewportId(root: LayoutNode): string {
  const used = new Set(panelsOf(root));
  for (let i = 1; ; i++) if (!used.has(`viewport:${i}`)) return `viewport:${i}`;
}

/** A panel id the editor knows: one of the fixed panels or `viewport:<n>`. */
export const isKnownPanel = (id: string) => (FIXED_PANELS as readonly string[]).includes(id) || /^viewport:[1-9]\d*$/.test(id);

/** Most previews one layout may hold. */
export const MAX_VIEWPORTS = 6;

/** A well-formed layout (known panels, each in one place, at most six previews), normalised, or null. */
export function checkLayout(stored: unknown): LayoutNode | null {
  const p = LayoutSchema.safeParse(stored);
  if (!p.success) return null;
  const n = normalize(p.data);
  if (!n) return null;
  const seen = new Set<string>();
  for (const id of panelsOf(n)) {
    if (seen.has(id) || !isKnownPanel(id)) return null; // a panel can be in one place only
    seen.add(id);
  }
  if ([...seen].filter(isViewport).length > MAX_VIEWPORTS) return null;
  return n;
}

/** A stored layout, or the workspace's own when it is missing or malformed. */
export function loadLayout(stored: unknown, workspace: Workspace = "model"): LayoutNode {
  return checkLayout(stored) ?? WORKSPACE_LAYOUT[workspace]();
}

// ---- layout files ---------------------------------------------------------------------------------------------------
// A saved layout as a file (`<library>/layouts/<name>.json`, or one picked from the computer):
//
//   { "format": "treegen-layout", "version": 1, "name": "My layout",
//     "layout": <the dock tree above>,
//     "viewports": { "viewport:1": { "view": "front", ... } }   // optional: each preview's own settings
//   }
//
// `version` is bumped only when an older reader would misread the file; a newer version is refused.

export const LAYOUT_FORMAT = "treegen-layout";
export const LAYOUT_VERSION = 1;

const LayoutFile = z.object({
  format: z.literal(LAYOUT_FORMAT),
  version: z.number().int().min(1),
  name: z.string().trim().min(1).max(80),
  layout: z.unknown(),
  viewports: z.record(z.string(), z.record(z.string(), z.unknown())).optional(),
});

export interface LayoutDoc {
  name: string;
  layout: LayoutNode;
  /** raw per-preview settings; the caller parses them with its own schema */
  viewports: Record<string, Record<string, unknown>>;
}

export type LayoutFileError = "format" | "version" | "layout";

/** The file's JSON for this layout (`viewports` only for the previews the layout holds). */
export function layoutFile(name: string, layout: LayoutNode, viewports: Record<string, unknown> = {}) {
  const ids = new Set(panelsOf(layout).filter(isViewport));
  const own = Object.fromEntries(Object.entries(viewports).filter(([id]) => ids.has(id)));
  return { format: LAYOUT_FORMAT, version: LAYOUT_VERSION, name: name.trim(), layout, viewports: own };
}

/** Validate a parsed JSON value as a layout file. */
export function parseLayoutFile(raw: unknown): { ok: true; doc: LayoutDoc } | { ok: false; error: LayoutFileError } {
  const p = LayoutFile.safeParse(raw);
  if (!p.success) return { ok: false, error: "format" };
  if (p.data.version > LAYOUT_VERSION) return { ok: false, error: "version" };
  const layout = checkLayout(p.data.layout);
  if (!layout) return { ok: false, error: "layout" };
  return { ok: true, doc: { name: p.data.name, layout, viewports: p.data.viewports ?? {} } };
}
