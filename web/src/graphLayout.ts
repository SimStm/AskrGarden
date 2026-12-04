// Automatic graph layout, shared by the editor ("Organizar" / L) and scripts/layout_samples.mjs, which tidies the
// sample documents. Pure: no DOM, no React. Positions only ever move nodes in the editor; they never change geometry.

/** Grid the editor snaps node positions to. */
export const GRID = 10;

/** ELK options of the automatic layout (left to right, layered). */
export const ELK_OPTIONS: Record<string, string> = {
  "elk.algorithm": "layered",
  "elk.direction": "RIGHT",
  "elk.layered.spacing.nodeNodeBetweenLayers": "64",
  "elk.spacing.nodeNode": "28",
  "elk.layered.nodePlacement.strategy": "NETWORK_SIMPLEX",
  "elk.layered.considerModelOrder.strategy": "NODES_AND_EDGES",
  "elk.separateConnectedComponents": "true",
  "elk.spacing.componentComponent": "60",
};

export interface LayoutItem {
  id: string;
  width: number;
  height: number;
}
export interface LayoutEdge {
  /** "node" or "node.port" */
  from: string;
  to: string;
}
interface ElkLike {
  layout(graph: unknown): Promise<{ children?: { id: string; x?: number; y?: number }[] }>;
}

const nodeOf = (ref: string) => ref.split(".")[0];

/** Snapped [x, y] of every node. Edge order and node order matter (the options consider the model order). */
export async function layoutGraph(elk: ElkLike, items: LayoutItem[], edges: LayoutEdge[]): Promise<Record<string, [number, number]>> {
  const res = await elk.layout({
    id: "root",
    layoutOptions: ELK_OPTIONS,
    children: items.map((n) => ({ id: n.id, width: n.width, height: n.height })),
    edges: edges.map((e) => ({ id: `${e.from}->${e.to}`, sources: [nodeOf(e.from)], targets: [nodeOf(e.to)] })),
  });
  const out: Record<string, [number, number]> = {};
  for (const c of res.children ?? []) out[c.id] = [Math.round((c.x ?? 0) / GRID) * GRID, Math.round((c.y ?? 0) / GRID) * GRID];
  return out;
}

// ---- size estimate (scripts only: the editor measures the real DOM nodes) ---------------------------------------
// Mirrors TreeNode.tsx and the .tnode rules in styles.css: header 26 px, ports 22 px per row plus 8 px margin,
// a preview strip (chips, swatch or the 44 px texture thumbnail) and a 2 px border. Generous on purpose.

export interface SizeSpec {
  type: string;
  category: string;
  label: { en: string; pt?: string };
  inputs: { name: string; optional?: boolean }[];
  outputs: { name: string }[];
}

const CHAR = 7; // px per character of 11-12 px UI text, rounded up

/** Estimated width and height of a node card. */
export function estimateSize(spec: SizeSpec, id: string): { width: number; height: number } {
  const title = Math.max(spec.label.en.length, spec.label.pt?.length ?? 0);
  const head = 16 + 19 + title * CHAR + 8 + id.length * 5.8 + 8;
  const wide = (names: string[]) => Math.max(0, ...names.map((n) => n.length)) * 6.4;
  const ports = wide(spec.inputs.map((p) => p.name + (p.optional ? "?" : ""))) + wide(spec.outputs.map((p) => p.name)) + 10 + 10 + 11 + 11 + 28;
  const material = spec.type === "pbr_material";
  const width = Math.ceil(Math.max(176, head, ports, material ? 230 : 0) + 8);
  const rows = Math.max(spec.inputs.length, spec.outputs.length, 1);
  const preview = material ? 62 : 36;
  const height = Math.ceil(26 + 8 + rows * 22 + preview + 2 + 8);
  return { width, height };
}
