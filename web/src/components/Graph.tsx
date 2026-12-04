import { useDroppable } from "@dnd-kit/core";
import {
  Background,
  BackgroundVariant,
  Controls,
  MiniMap,
  Panel,
  ReactFlow,
  SelectionMode,
  useReactFlow,
  type Connection,
  type Edge,
  type EdgeChangeset,
  type NodeChangeset,
} from "@xyflow/react";
import { ChevronDown, ChevronRight, ClipboardPaste, Copy, CopyPlus, LayoutGrid, Map as MapIcon, Maximize, MousePointerSquareDashed, Plus, Trash2, Unplug } from "lucide-react";
import { ContextMenu } from "radix-ui";
import { useCallback, useEffect, useMemo, useRef, useState, type DragEvent } from "react";
import { api } from "../api";
import { linearToHex } from "../color";
import { connectionProblem, edgeId, reachesOutput, specOf, splitRef } from "../docOps";
import { TYPE_COLORS, category, t, tr } from "../i18n";
import { CATEGORY_ICON, NodeIcon } from "../nodeIcons";
import { setPrefs, type Prefs } from "../prefs";
import type { Catalog, DocNode, Issue, Lang, TreeDoc } from "../types";
import { IconBtn, Spinner } from "../ui";
import TreeNode, { type NodeActions, type NodePreview, type TreeFlowNode } from "./TreeNode";

const nodeTypes = { tree: TreeNode };
const CATEGORY_ORDER = ["generators", "modifiers", "foliage", "meshers", "materials", "output"];
const GRID = 10;

export interface GraphApi {
  center: () => [number, number];
  screenToFlow: (x: number, y: number) => [number, number];
  /** is this screen point over the graph pane? */
  contains: (x: number, y: number) => boolean;
  fit: () => void;
  layout: () => Promise<void>;
  selectAll: () => void;
  zoom: (dir: 1 | -1) => void;
}

interface Props {
  doc: TreeDoc;
  catalog: Catalog;
  lang: Lang;
  errors: Issue[];
  warnings: Issue[];
  project: string | null;
  busy: boolean;
  prefs: Prefs["graph"];
  selection: string[];
  /** bump `n` to select `ids` from outside (an error line, a pasted group) */
  selectRequest: { ids: string[]; n: number };
  canPaste: boolean;
  onSelection: (ids: string[]) => void;
  onConnect: (from: string, to: string) => void;
  onReconnect: (oldId: string, from: string, to: string) => void;
  onRemoveNodes: (ids: string[]) => void;
  onRemoveEdges: (ids: string[]) => void;
  onMoved: (moved: Record<string, [number, number]>, undoable?: boolean) => void;
  onAddNode: (type: string, pos: [number, number]) => void;
  onCopy: (ids: string[]) => void;
  onPaste: (at?: [number, number]) => void;
  onDuplicate: (ids: string[]) => void;
  onDisconnect: (ids: string[]) => void;
  onReroll: (id: string) => void;
  onDropFile: (file: File, nodeId: string | null) => void;
  onRefused: (why: string) => void;
  apiRef: { current: GraphApi | null };
}

/** What a node shows under its ports: a texture thumbnail, a colour, a few telling values, a curve. */
function previewOf(n: DocNode, project: string | null): NodePreview {
  const p = n.params;
  const out: NodePreview = { chips: [] };
  const num = (v: unknown): number | null =>
    typeof v === "number" ? v : v && typeof v === "object" && "value" in v ? (v as { value: number }).value : null;
  for (const v of Object.values(p)) {
    if (v && typeof v === "object" && "curve" in v && Array.isArray((v as { curve: unknown }).curve)) {
      out.curve = (v as { curve: [number, number][] }).curve;
      break;
    }
  }
  const chip = (s: string | null | false | undefined) => s && out.chips!.length < 3 && out.chips!.push(s);
  if (n.type === "pbr_material") {
    const f = p.base_color_factor as number[] | undefined;
    if (Array.isArray(f) && f.length >= 3) out.color = linearToHex(f);
    const tex = p.base_color as { path?: string } | null;
    if (tex?.path) out.image = api.fileUrl(tex.path, project);
    chip(typeof p.name === "string" && p.name);
    chip(p.pbrgen_manifest ? "manifest" : null);
    chip(p.alpha_mode === "mask" ? "mask" : null);
    return out;
  }
  if (n.type === "tree_output") {
    chip(typeof p.name === "string" && p.name);
    chip(Array.isArray(p.lods) ? `${p.lods.length} LOD` : null);
    chip((p.impostor as { enabled?: boolean } | undefined)?.enabled ? "impostor" : null);
    return out;
  }
  const count = num(p.count);
  const length = num(p.length);
  chip(count ? `× ${+count.toFixed(1)}` : null);
  chip(n.type === "trunk" && length ? `${+length.toFixed(1)} m` : null);
  for (const k of ["placement", "shape", "card", "select", "direction"]) {
    if (typeof p[k] === "string" && p[k] !== "newest_level" && p[k] !== "all") chip(p[k] as string);
  }
  const size = num(p.size);
  chip(n.type === "leaves" && size ? `${+size.toFixed(2)} m` : null);
  chip(typeof p.attractors === "number" ? `${p.attractors} pts` : null);
  return out;
}

export default function Graph(p: Props) {
  const { doc, catalog, lang, errors, warnings, project, busy, prefs } = p;
  const flow = useReactFlow<TreeFlowNode, Edge>();
  const box = useRef<HTMLDivElement>(null);
  const drop = useDroppable({ id: "graph", data: { type: "graph" } });
  const [laying, setLaying] = useState(false);
  const [menu, setMenu] = useState<{ kind: "pane" | "node"; ids: string[]; at: [number, number] }>({ kind: "pane", ids: [], at: [0, 0] });
  const live = useRef(p);
  live.current = p;

  const toFlow = (x: number, y: number): [number, number] => {
    const pt = flow.screenToFlowPosition({ x, y });
    return [Math.round(pt.x), Math.round(pt.y)];
  };

  const layout = useCallback(async () => {
    setLaying(true);
    try {
      const ELK = (await import("elkjs/lib/elk.bundled.js")).default;
      const d = live.current.doc;
      const sizes = new Map(flow.getNodes().map((n) => [n.id, n.measured]));
      const res = await new ELK().layout({
        id: "root",
        layoutOptions: {
          "elk.algorithm": "layered",
          "elk.direction": "RIGHT",
          "elk.layered.spacing.nodeNodeBetweenLayers": "64",
          "elk.spacing.nodeNode": "28",
          "elk.layered.nodePlacement.strategy": "NETWORK_SIMPLEX",
          "elk.layered.considerModelOrder.strategy": "NODES_AND_EDGES",
          "elk.separateConnectedComponents": "true",
          "elk.spacing.componentComponent": "60",
        },
        children: d.graph.nodes.map((n) => ({
          id: n.id,
          width: sizes.get(n.id)?.width ?? 190,
          height: sizes.get(n.id)?.height ?? 96,
        })),
        edges: d.graph.edges.map((e) => ({ id: edgeId(e), sources: [splitRef(e.from)[0]], targets: [splitRef(e.to)[0]] })),
      });
      const moved: Record<string, [number, number]> = {};
      for (const c of res.children ?? []) moved[c.id] = [Math.round((c.x ?? 0) / GRID) * GRID, Math.round((c.y ?? 0) / GRID) * GRID];
      live.current.onMoved(moved, true);
      window.setTimeout(() => flow.fitView({ padding: 0.15, duration: 300 }), 60);
    } finally {
      setLaying(false);
    }
  }, [flow]);

  p.apiRef.current = {
    center: () => {
      const r = box.current?.getBoundingClientRect();
      if (!r) return [0, 0];
      const [x, y] = toFlow(r.left + r.width / 2, r.top + r.height / 2);
      return [Math.round(x - 85 + (Math.random() - 0.5) * 60), Math.round(y - 40 + (Math.random() - 0.5) * 60)];
    },
    screenToFlow: toFlow,
    contains: (x, y) => {
      const r = box.current?.getBoundingClientRect();
      return !!r && x >= r.left && x <= r.right && y >= r.top && y <= r.bottom;
    },
    fit: () => flow.fitView({ padding: 0.15, duration: 300 }),
    layout,
    selectAll: () => setNodes((ns) => ns.map((n) => ({ ...n, selected: true }))),
    zoom: (dir) => (dir > 0 ? flow.zoomIn({ duration: 150 }) : flow.zoomOut({ duration: 150 })),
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
  const reach = useMemo(() => reachesOutput(doc), [doc.graph]); // eslint-disable-line react-hooks/exhaustive-deps

  const actions: NodeActions = useMemo(
    () => ({
      duplicate: (id) => live.current.onDuplicate([id]),
      reroll: (id) => live.current.onReroll(id),
      disconnect: (id) => live.current.onDisconnect([id]),
      remove: (id) => live.current.onRemoveNodes([id]),
      labels: {
        duplicate: t(lang, "duplicate"),
        reroll: t(lang, "reroll"),
        disconnect: t(lang, "disconnect"),
        remove: t(lang, "delete"),
      },
    }),
    [lang],
  );

  // React Flow keeps measured sizes and the selection on the node objects: keep our own list and merge document
  // changes into it.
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
            data: {
              spec,
              lang,
              error: errorOf.get(n.id),
              warning: warnOf.get(n.id),
              preview: prefs.previews ? previewOf(n, project) : {},
              live: reach.has(n.id),
              busy,
              actions,
            },
          };
        })
        .filter((n): n is TreeFlowNode => n !== null);
    });
  }, [doc.graph.nodes, doc.editor?.positions, catalog, lang, errorOf, warnOf, reach, busy, project, prefs.previews, actions]);

  useEffect(() => {
    if (!p.selectRequest.n) return;
    const want = new Set(p.selectRequest.ids);
    setNodes((ns) => ns.map((n) => (n.selected === want.has(n.id) ? n : { ...n, selected: want.has(n.id) })));
  }, [p.selectRequest.n]); // eslint-disable-line react-hooks/exhaustive-deps

  const edges: Edge[] = useMemo(
    () =>
      doc.graph.edges.map((e) => {
        const [fn, fp] = splitRef(e.from);
        const [tn, tp] = splitRef(e.to);
        const fromType = specOf(catalog, doc.graph.nodes.find((n) => n.id === fn)?.type ?? "")?.outputs.find(
          (o) => o.name === fp,
        )?.type;
        const on = reach.has(tn);
        return {
          id: edgeId(e),
          source: fn,
          sourceHandle: fp,
          target: tn,
          targetHandle: tp,
          type: prefs.edges === "bezier" ? "default" : prefs.edges,
          animated: busy && prefs.animated && on,
          reconnectable: true,
          style: { stroke: TYPE_COLORS[fromType ?? ""] ?? "#888", strokeWidth: 2, opacity: on ? 1 : 0.45 },
        };
      }),
    [doc.graph.edges, doc.graph.nodes, catalog, prefs.edges, prefs.animated, busy, reach],
  );

  const onNodesChange = useCallback((changes: NodeChangeset<TreeFlowNode>) => {
    setNodes((ns) => changes.applyTo(ns));
    const removed = changes.getByType("remove").map((c) => c.id);
    if (removed.length) live.current.onRemoveNodes(removed);
    const done: Record<string, [number, number]> = {};
    for (const c of changes.getByType("position")) {
      if (c.position && c.dragging === false) done[c.id] = [Math.round(c.position.x), Math.round(c.position.y)];
    }
    if (Object.keys(done).length) live.current.onMoved(done);
  }, []);

  const onEdgesChange = useCallback((changes: EdgeChangeset<Edge>) => {
    const removed = changes.getByType("remove").map((c) => c.id);
    if (removed.length) live.current.onRemoveEdges(removed);
  }, []);

  const onSelectionChange = useCallback(({ nodes: sel }: { nodes: TreeFlowNode[] }) => live.current.onSelection(sel.map((n) => n.id)), []);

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
      if (why) live.current.onRefused(why);
      else live.current.onConnect(a, b);
    },
    [doc, catalog],
  );

  const onDrop = (ev: DragEvent) => {
    const file = ev.dataTransfer.files?.[0];
    if (!file) return;
    ev.preventDefault();
    const node = (ev.target as HTMLElement).closest?.("[data-node-id]")?.getAttribute("data-node-id") ?? null;
    p.onDropFile(file, node);
  };

  const byCategory = useMemo(
    () => CATEGORY_ORDER.map((c) => [c, catalog.nodes.filter((n) => n.category === c)] as const).filter(([, l]) => l.length),
    [catalog],
  );
  const menuIds = menu.kind === "node" ? menu.ids : [];

  return (
    <ContextMenu.Root>
      <ContextMenu.Trigger asChild>
        <div
          className={`graph${drop.isOver ? " drop-over" : ""}`}
          ref={(el) => {
            box.current = el;
            drop.setNodeRef(el);
          }}
          onDragOver={(e) => e.dataTransfer.types.includes("Files") && e.preventDefault()}
          onDrop={onDrop}
        >
          <ReactFlow<TreeFlowNode, Edge>
            nodes={nodes}
            edges={edges}
            nodeTypes={nodeTypes}
            onNodesChange={onNodesChange}
            onEdgesChange={onEdgesChange}
            onConnect={onConnect}
            onReconnect={(old, c) => {
              const [a, b] = toRef(c);
              const without = { ...doc, graph: { ...doc.graph, edges: doc.graph.edges.filter((e) => edgeId(e) !== old.id) } };
              const why = connectionProblem(without, catalog, a, b);
              if (why) p.onRefused(why);
              else p.onReconnect(old.id, a, b);
            }}
            isValidConnection={isValidConnection}
            onSelectionChange={onSelectionChange}
            onNodeContextMenu={(e, n) => {
              const sel = nodes.filter((x) => x.selected).map((x) => x.id);
              setMenu({ kind: "node", ids: sel.includes(n.id) ? sel : [n.id], at: toFlow(e.clientX, e.clientY) });
            }}
            onSelectionContextMenu={(e, ns) => setMenu({ kind: "node", ids: ns.map((n) => n.id), at: toFlow(e.clientX, e.clientY) })}
            onPaneContextMenu={(e) => setMenu({ kind: "pane", ids: [], at: toFlow(e.clientX, e.clientY) })}
            defaultViewport={doc.editor?.viewport ?? { x: 40, y: 40, zoom: 0.8 }}
            minZoom={0.15}
            maxZoom={2.5}
            deleteKeyCode={["Delete", "Backspace"]}
            selectionKeyCode="Shift"
            multiSelectionKeyCode={["Control", "Meta", "Shift"]}
            selectionMode={SelectionMode.Partial}
            panOnDrag={[0, 1]}
            snapToGrid={prefs.snap}
            snapGrid={[GRID, GRID]}
            edgesReconnectable
            connectionRadius={28}
            elevateNodesOnSelect
            fitView
            fitViewOptions={{ padding: 0.15 }}
            proOptions={{ hideAttribution: true }}
          >
            {prefs.background !== "none" && (
              <Background
                variant={
                  prefs.background === "lines"
                    ? BackgroundVariant.Lines
                    : prefs.background === "cross"
                      ? BackgroundVariant.Cross
                      : BackgroundVariant.Dots
                }
                gap={prefs.background === "lines" ? 40 : 20}
                size={prefs.background === "cross" ? 3 : 1}
              />
            )}
            <Controls showInteractive={false} />
            {prefs.minimap && !prefs.minimapCollapsed && <MiniMap pannable zoomable nodeStrokeWidth={2} />}
            {prefs.minimap && (
              <Panel position="bottom-right" className={`minimap-toggle${prefs.minimapCollapsed ? " folded" : ""}`}>
                <IconBtn
                  side="left"
                  label={t(lang, prefs.minimapCollapsed ? "showMinimap" : "hideMinimap")}
                  data-graph="minimap-toggle"
                  aria-expanded={!prefs.minimapCollapsed}
                  onClick={() => setPrefs((p) => ({ graph: { ...p.graph, minimapCollapsed: !p.graph.minimapCollapsed } }))}
                >
                  {prefs.minimapCollapsed ? <MapIcon size={15} /> : <ChevronDown size={14} />}
                </IconBtn>
              </Panel>
            )}
            <Panel position="top-right" className="graph-panel">
              <button type="button" onClick={layout} disabled={laying} data-graph="layout" title={t(lang, "autoLayout")}>
                {laying ? <Spinner size={13} /> : <LayoutGrid size={13} />}
                {t(lang, "autoLayout")}
              </button>
              <button type="button" onClick={() => flow.fitView({ padding: 0.15, duration: 300 })} data-graph="fit" title={t(lang, "fitView")}>
                <Maximize size={13} />
              </button>
            </Panel>
            <Panel position="bottom-center" className="graph-hint">
              {p.selection.length > 1 ? `${p.selection.length} ${t(lang, "selectedNodes")}` : t(lang, "graphHint")}
            </Panel>
          </ReactFlow>
        </div>
      </ContextMenu.Trigger>
      <ContextMenu.Portal>
        <ContextMenu.Content className="menu" data-menu="graph">
          {menu.kind === "node" ? (
            <>
              <ContextMenu.Item className="menu-item" onSelect={() => p.onDuplicate(menuIds)}>
                <CopyPlus size={14} /> {t(lang, "duplicate")} <kbd>Ctrl+D</kbd>
              </ContextMenu.Item>
              <ContextMenu.Item className="menu-item" onSelect={() => p.onCopy(menuIds)}>
                <Copy size={14} /> {t(lang, "copy")} <kbd>Ctrl+C</kbd>
              </ContextMenu.Item>
              <ContextMenu.Item className="menu-item" onSelect={() => p.onDisconnect(menuIds)}>
                <Unplug size={14} /> {t(lang, "disconnect")}
              </ContextMenu.Item>
              <ContextMenu.Separator className="menu-sep" />
              <ContextMenu.Item className="menu-item danger" onSelect={() => p.onRemoveNodes(menuIds)}>
                <Trash2 size={14} /> {t(lang, "delete")} <kbd>Del</kbd>
              </ContextMenu.Item>
            </>
          ) : (
            <>
              <ContextMenu.Sub>
                <ContextMenu.SubTrigger className="menu-item">
                  <Plus size={14} /> {t(lang, "addNode")}
                  <ChevronRight size={13} className="menu-chev" />
                </ContextMenu.SubTrigger>
                <ContextMenu.Portal>
                  <ContextMenu.SubContent className="menu">
                    {byCategory.map(([cat, list]) => (
                      <ContextMenu.Sub key={cat}>
                        <ContextMenu.SubTrigger className={`menu-item cat-${cat}`} data-add-category={cat}>
                          <NodeIcon type={CATEGORY_ICON[cat] ?? ""} size={15} />
                          {category(lang, cat)}
                          <ChevronRight size={13} className="menu-chev" />
                        </ContextMenu.SubTrigger>
                        <ContextMenu.Portal>
                          <ContextMenu.SubContent className="menu">
                            {list.map((n) => (
                              <ContextMenu.Item key={n.type} className={`menu-item cat-${cat}`} data-add={n.type} onSelect={() => p.onAddNode(n.type, menu.at)}>
                                <NodeIcon type={n.type} size={15} />
                                {tr(lang, n.label)}
                              </ContextMenu.Item>
                            ))}
                          </ContextMenu.SubContent>
                        </ContextMenu.Portal>
                      </ContextMenu.Sub>
                    ))}
                  </ContextMenu.SubContent>
                </ContextMenu.Portal>
              </ContextMenu.Sub>
              <ContextMenu.Item className="menu-item" disabled={!p.canPaste} onSelect={() => p.onPaste(menu.at)}>
                <ClipboardPaste size={14} /> {t(lang, "paste")} <kbd>Ctrl+V</kbd>
              </ContextMenu.Item>
              <ContextMenu.Separator className="menu-sep" />
              <ContextMenu.Item className="menu-item" onSelect={() => p.apiRef.current?.selectAll()}>
                <MousePointerSquareDashed size={14} /> {t(lang, "selectAll")} <kbd>Ctrl+A</kbd>
              </ContextMenu.Item>
              <ContextMenu.Item className="menu-item" onSelect={layout}>
                <LayoutGrid size={14} /> {t(lang, "autoLayout")} <kbd>L</kbd>
              </ContextMenu.Item>
              <ContextMenu.Item className="menu-item" onSelect={() => flow.fitView({ padding: 0.15, duration: 300 })}>
                <Maximize size={14} /> {t(lang, "fitView")} <kbd>F</kbd>
              </ContextMenu.Item>
            </>
          )}
        </ContextMenu.Content>
      </ContextMenu.Portal>
    </ContextMenu.Root>
  );
}
