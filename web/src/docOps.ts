// Pure edits of the project document. Each returns a new document; nothing here builds geometry.
import type { Catalog, DocEdge, DocNode, NodeSpec, TreeDoc } from "./types";

export const splitRef = (ref: string): [string, string] => {
  const i = ref.lastIndexOf(".");
  return [ref.slice(0, i), ref.slice(i + 1)];
};

export function specOf(catalog: Catalog, type: string): NodeSpec | undefined {
  return catalog.nodes.find((n) => n.type === type);
}

export function defaults(spec: NodeSpec): Record<string, unknown> {
  return Object.fromEntries(spec.params.map((p) => [p.name, structuredClone(p.default)]));
}

export function newNodeId(doc: TreeDoc, type: string): string {
  const used = new Set(doc.graph.nodes.map((n) => n.id));
  for (let i = 1; ; i++) {
    const id = i === 1 ? type : `${type}_${i}`;
    if (!used.has(id)) return id;
  }
}

function withGraph(doc: TreeDoc, nodes: DocNode[], edges: DocEdge[]): TreeDoc {
  return { ...doc, graph: { nodes, edges } };
}

export function addNode(doc: TreeDoc, spec: NodeSpec, pos: [number, number]): { doc: TreeDoc; id: string } {
  const id = newNodeId(doc, spec.type);
  const node: DocNode = { id, type: spec.type, params: defaults(spec) };
  const editor = doc.editor ?? { positions: {} };
  return {
    id,
    doc: {
      ...withGraph(doc, [...doc.graph.nodes, node], doc.graph.edges),
      editor: { ...editor, positions: { ...editor.positions, [id]: pos } },
    },
  };
}

export function removeNodes(doc: TreeDoc, ids: string[]): TreeDoc {
  const gone = new Set(ids);
  const positions = { ...(doc.editor?.positions ?? {}) };
  ids.forEach((id) => delete positions[id]);
  return {
    ...withGraph(
      doc,
      doc.graph.nodes.filter((n) => !gone.has(n.id)),
      doc.graph.edges.filter((e) => !gone.has(splitRef(e.from)[0]) && !gone.has(splitRef(e.to)[0])),
    ),
    editor: { ...(doc.editor ?? {}), positions },
  };
}

export function setParam(doc: TreeDoc, id: string, name: string, value: unknown): TreeDoc {
  return withGraph(
    doc,
    doc.graph.nodes.map((n) => (n.id === id ? { ...n, params: { ...n.params, [name]: value } } : n)),
    doc.graph.edges,
  );
}

export function setPositions(doc: TreeDoc, moved: Record<string, [number, number]>): TreeDoc {
  const editor = doc.editor ?? { positions: {} };
  return { ...doc, editor: { ...editor, positions: { ...editor.positions, ...moved } } };
}

export const edgeId = (e: DocEdge) => `${e.from}->${e.to}`;

/** Why a connection is refused, or null when it is allowed. */
export function connectionProblem(doc: TreeDoc, catalog: Catalog, from: string, to: string): string | null {
  const [fn, fp] = splitRef(from);
  const [tn, tp] = splitRef(to);
  if (fn === tn) return "a node cannot feed itself";
  const fs = specOf(catalog, doc.graph.nodes.find((n) => n.id === fn)?.type ?? "");
  const ts = specOf(catalog, doc.graph.nodes.find((n) => n.id === tn)?.type ?? "");
  const out = fs?.outputs.find((p) => p.name === fp);
  const inp = ts?.inputs.find((p) => p.name === tp);
  if (!out || !inp) return "unknown port";
  if (out.type !== inp.type) return `${out.type} → ${inp.type}`;
  // refuse cycles: is `fn` reachable downstream of `tn`?
  const down = new Map<string, string[]>();
  for (const e of doc.graph.edges) {
    const a = splitRef(e.from)[0];
    down.set(a, [...(down.get(a) ?? []), splitRef(e.to)[0]]);
  }
  const stack = [tn];
  const seen = new Set<string>();
  while (stack.length) {
    const cur = stack.pop()!;
    if (cur === fn) return "cycle";
    if (seen.has(cur)) continue;
    seen.add(cur);
    stack.push(...(down.get(cur) ?? []));
  }
  return null;
}

/** Connect; a single (non-multi) input keeps only the newest edge. */
export function connect(doc: TreeDoc, catalog: Catalog, from: string, to: string): TreeDoc {
  const [tn, tp] = splitRef(to);
  const ts = specOf(catalog, doc.graph.nodes.find((n) => n.id === tn)?.type ?? "");
  const multi = ts?.inputs.find((p) => p.name === tp)?.multi ?? false;
  let edges = doc.graph.edges.filter((e) => !(e.from === from && e.to === to));
  if (!multi) edges = edges.filter((e) => e.to !== to);
  return withGraph(doc, doc.graph.nodes, [...edges, { from, to }]);
}

export function removeEdges(doc: TreeDoc, ids: string[]): TreeDoc {
  const gone = new Set(ids);
  return withGraph(doc, doc.graph.nodes, doc.graph.edges.filter((e) => !gone.has(edgeId(e))));
}

/** The part of the document that changes the tree (editor layout excluded): a rebuild key. */
export function buildKey(doc: TreeDoc): string {
  const { editor: _editor, ...rest } = doc;
  return JSON.stringify(rest);
}
