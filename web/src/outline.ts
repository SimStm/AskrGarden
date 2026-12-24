// The graph read as a tree of parts for the Scene panel: every node stands under the first node that feeds it. Pure.
import type { Catalog, TreeDoc } from "./types";

export interface OutlineRow {
  id: string;
  children: OutlineRow[];
}

/** Ports that say "this grows on that"; a mesh or a material only dresses a part, so those links do not nest. */
const GROWS = new Set(["skeleton", "foliage", "volume"]);

/** Generators, forces and foliage nested by what they grow on; meshes under what they cover. Materials and the output are left out. */
export function outline(doc: TreeDoc, catalog: Pick<Catalog, "nodes">): OutlineRow[] {
  const specs = new Map(catalog.nodes.map((n) => [n.type, n]));
  const shown = doc.graph.nodes.filter((n) => !["materials", "output"].includes(specs.get(n.type)?.category ?? "output"));
  const rows = new Map(shown.map((n) => [n.id, { id: n.id, children: [] } as OutlineRow]));
  const parent = new Map<string, string>();
  for (const n of shown) {
    // the first connected growing input, in the order the node declares them
    for (const port of specs.get(n.type)?.inputs ?? []) {
      if (!GROWS.has(port.type)) continue;
      const e = doc.graph.edges.find((x) => x.to === `${n.id}.${port.name}`);
      const from = e?.from.slice(0, e.from.lastIndexOf(".")); // "node.port"
      if (from && rows.has(from)) {
        parent.set(n.id, from);
        break;
      }
    }
  }
  const roots: OutlineRow[] = [];
  for (const n of shown) {
    const row = rows.get(n.id)!;
    // a loop in a broken file must not hide its nodes
    const seen = new Set([n.id]);
    let up = parent.get(n.id);
    while (up && !seen.has(up)) {
      seen.add(up);
      up = parent.get(up);
    }
    const p = parent.get(n.id);
    if (p && up === undefined) rows.get(p)!.children.push(row);
    else roots.push(row);
  }
  return roots;
}
