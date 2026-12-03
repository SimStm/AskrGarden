import {
  Background,
  BackgroundVariant,
  Controls,
  MiniMap,
  ReactFlow,
  useReactFlow,
  type Connection,
  type Edge,
  type EdgeChangeset,
  type NodeChangeset,
} from "@xyflow/react";
import { useCallback, useEffect, useMemo, useRef, useState, type DragEvent } from "react";
import { connectionProblem, edgeId, specOf, splitRef } from "../docOps";
import { TYPE_COLORS } from "../i18n";
import type { Catalog, Issue, Lang, TreeDoc } from "../types";
import TreeNode, { type TreeFlowNode } from "./TreeNode";

const nodeTypes = { tree: TreeNode };

interface Props {
  doc: TreeDoc;
  catalog: Catalog;
  lang: Lang;
  errors: Issue[];
  warnings: Issue[];
  selected: string | null;
  onSelect: (id: string | null) => void;
  onConnect: (from: string, to: string) => void;
  onRemoveNodes: (ids: string[]) => void;
  onRemoveEdges: (ids: string[]) => void;
  onMoved: (moved: Record<string, [number, number]>) => void;
  onDropNode: (type: string, pos: [number, number]) => void;
  onRefused: (why: string) => void;
  /** filled by the graph: where a node added from the library should go (centre of the visible area) */
  centerRef: { current: (() => [number, number]) | null };
}

/** A short line under the node title with its most telling params. */
function summary(params: Record<string, unknown>): string {
  const show = ["count", "length", "placement", "shape", "name", "card", "select"];
  const parts: string[] = [];
  for (const k of show) {
    const v = params[k];
    if (v === undefined || v === null || v === "") continue;
    if (typeof v === "number") {
      if (v !== 0) parts.push(`${k} ${+v.toFixed(3)}`);
    }
    else if (typeof v === "string") parts.push(v);
    else if (typeof v === "object" && "value" in (v as object)) parts.push(`${k} ${(v as { value: number }).value}`);
    else if (typeof v === "object" && "curve" in (v as object)) parts.push(`${k} ∿`);
    if (parts.length >= 2) break;
  }
  return parts.join(" · ");
}

export default function Graph(p: Props) {
  const { doc, catalog, lang, errors, warnings, selected } = p;
  const flow = useReactFlow();
  const box = useRef<HTMLDivElement>(null);
  p.centerRef.current = () => {
    const r = box.current?.getBoundingClientRect();
    if (!r) return [0, 0];
    const pt = flow.screenToFlowPosition({ x: r.left + r.width / 2, y: r.top + r.height / 2 });
    return [Math.round(pt.x - 85 + (Math.random() - 0.5) * 60), Math.round(pt.y - 40 + (Math.random() - 0.5) * 60)];
  };
  const errorOf = useMemo(() => {
    const m = new Map<string, string>();
    for (const e of errors) if (e.node && !m.has(e.node)) m.set(e.node, e.message);
    return m;
  }, [errors]);
  const warnOf = useMemo(() => {
    const m = new Map<string, string>();
    for (const w of warnings) if (w.node && !m.has(w.node)) m.set(w.node, w.message);
    return m;
  }, [warnings]);

  // React Flow keeps measured sizes on the node objects: keep our own list and merge document changes into it.
  const [nodes, setNodes] = useState<TreeFlowNode[]>([]);
  useEffect(() => {
    setNodes((prev) => {
      const old = new Map(prev.map((n) => [n.id, n]));
      return doc.graph.nodes
        .map((n): TreeFlowNode | null => {
          const spec = specOf(catalog, n.type);
          if (!spec) return null;
          const pos = doc.editor?.positions?.[n.id] ?? [0, 0];
          const before = old.get(n.id);
          const dragging = before?.dragging;
          return {
            ...(before ?? {}),
            id: n.id,
            type: "tree",
            position: dragging && before ? before.position : { x: pos[0], y: pos[1] },
            selected: n.id === selected,
            data: { spec, lang, error: errorOf.get(n.id), warning: warnOf.get(n.id), summary: summary(n.params) },
          };
        })
        .filter((n): n is TreeFlowNode => n !== null);
    });
  }, [doc.graph.nodes, doc.editor?.positions, catalog, lang, errorOf, warnOf, selected]);

  const edges: Edge[] = useMemo(
    () =>
      doc.graph.edges.map((e) => {
        const [fn, fp] = splitRef(e.from);
        const [tn, tp] = splitRef(e.to);
        const fromType = specOf(catalog, doc.graph.nodes.find((n) => n.id === fn)?.type ?? "")?.outputs.find(
          (o) => o.name === fp,
        )?.type;
        return {
          id: edgeId(e),
          source: fn,
          sourceHandle: fp,
          target: tn,
          targetHandle: tp,
          style: { stroke: TYPE_COLORS[fromType ?? ""] ?? "#888", strokeWidth: 2 },
        };
      }),
    [doc.graph.edges, doc.graph.nodes, catalog],
  );

  const onNodesChange = useCallback(
    (changes: NodeChangeset<TreeFlowNode>) => {
      setNodes((ns) => changes.applyTo(ns));
      const removed = changes.getByType("remove").map((c) => c.id);
      if (removed.length) p.onRemoveNodes(removed);
      const done: Record<string, [number, number]> = {};
      for (const c of changes.getByType("position")) {
        if (c.position && c.dragging === false) done[c.id] = [Math.round(c.position.x), Math.round(c.position.y)];
      }
      if (Object.keys(done).length) p.onMoved(done);
      for (const c of changes.getByType("select")) if (c.selected) p.onSelect(c.id);
    },
    [p],
  );

  const onEdgesChange = useCallback(
    (changes: EdgeChangeset<Edge>) => {
      const removed = changes.getByType("remove").map((c) => c.id);
      if (removed.length) p.onRemoveEdges(removed);
    },
    [p],
  );

  const toRef = (c: Connection) => [`${c.source}.${c.sourceHandle}`, `${c.target}.${c.targetHandle}`] as const;

  const isValidConnection = useCallback(
    (c: Connection | Edge) => {
      const [a, b] = toRef(c as Connection);
      return connectionProblem(doc, catalog, a, b) === null;
    },
    [doc, catalog],
  );

  const onConnect = useCallback(
    (c: Connection) => {
      const [a, b] = toRef(c);
      const why = connectionProblem(doc, catalog, a, b);
      if (why) p.onRefused(why);
      else p.onConnect(a, b);
    },
    [doc, catalog, p],
  );

  const onDrop = (ev: DragEvent) => {
    const type = ev.dataTransfer.getData("application/treegen-node");
    if (!type) return;
    ev.preventDefault();
    const pt = flow.screenToFlowPosition({ x: ev.clientX, y: ev.clientY });
    p.onDropNode(type, [Math.round(pt.x), Math.round(pt.y)]);
  };

  return (
    <div className="graph" ref={box} onDragOver={(e) => e.preventDefault()} onDrop={onDrop}>
      <ReactFlow<TreeFlowNode, Edge>
        nodes={nodes}
        edges={edges}
        nodeTypes={nodeTypes}
        onNodesChange={onNodesChange}
        onEdgesChange={onEdgesChange}
        onConnect={onConnect}
        isValidConnection={isValidConnection}
        onPaneClick={() => p.onSelect(null)}
        defaultViewport={doc.editor?.viewport ?? { x: 40, y: 40, zoom: 0.8 }}
        minZoom={0.2}
        maxZoom={2}
        deleteKeyCode={["Delete", "Backspace"]}
        forceColorMode="dark"
        fitView
        fitViewOptions={{ padding: 0.15 }}
        proOptions={{ hideAttribution: true }}
      >
        <Background variant={BackgroundVariant.Dots} gap={20} size={1} />
        <Controls showInteractive={false} />
        <MiniMap pannable zoomable nodeStrokeWidth={2} />
      </ReactFlow>
    </div>
  );
}
