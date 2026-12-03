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

export const FIXED_PANELS = ["library", "graph", "inspector", "problems"] as const;
export const isViewport = (id: string) => id.startsWith("viewport:");

export const PRESETS: Record<string, () => LayoutNode> = {
  /** nodes left, graph in the middle, preview over properties on the right */
  default: () =>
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

/** Add a panel that is not in the layout yet, beside (or as a tab of) a sensible neighbour. */
export function addPanel(root: LayoutNode, panel: string): LayoutNode {
  if (panelsOf(root).includes(panel)) return setActive(root, panel);
  const all = panelsOf(root);
  if (isViewport(panel)) {
    const other = all.filter(isViewport).pop();
    if (other) return dockPanel(root, panel, groupOf(root, other)!.id, "right");
  }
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

/** A stored layout, or the default when it is missing, malformed or lost the graph. */
export function loadLayout(stored: unknown): LayoutNode {
  const p = LayoutSchema.safeParse(stored);
  if (!p.success) return PRESETS.default();
  const n = normalize(p.data);
  if (!n) return PRESETS.default();
  const seen = new Set<string>();
  for (const id of panelsOf(n)) {
    if (seen.has(id)) return PRESETS.default(); // a panel can be in one place only
    seen.add(id);
  }
  return n;
}
