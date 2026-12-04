// Dockable panels: a tree of resizable splits whose leaves are tab groups. Tabs are dnd-kit sortables (dropping on a
// tab or a tab bar joins that group). While a tab is dragged over a panel body the dock works out the drop from the
// pointer position (layout.ts dropTargetAt: a band along the window edges = a new column / row at the root; the outer
// 28% of a group = split it on that side; the middle = join as a tab) and shows the area the panel would take as one
// large translucent highlight. The DndContext lives in App.
import { useDndContext, useDroppable, type DragEndEvent } from "@dnd-kit/core";
import { SortableContext, arrayMove, horizontalListSortingStrategy, useSortable } from "@dnd-kit/sortable";
import { CSS } from "@dnd-kit/utilities";
import { Maximize2, Minimize2, X } from "lucide-react";
import { useEffect, useRef, useState, type ReactNode } from "react";
import {
  dockPanel,
  dockPanelAtEdge,
  dropRect,
  dropTargetAt,
  findGroup,
  resizeAt,
  setActive,
  setSizes,
  type DropTarget,
  type LayoutNode,
  type Rect,
  type Split,
  type TabGroup,
} from "../layout";

export interface DockProps {
  layout: LayoutNode;
  onLayout: (l: LayoutNode) => void;
  render: (panel: string) => ReactNode;
  title: (panel: string) => string;
  icon: (panel: string) => ReactNode;
  onClose: (panel: string) => void;
  maximized: string | null;
  onMaximize: (panel: string | null) => void;
  labels: { close: string; maximize: string; restore: string };
}

/** The drop the pointer is over right now (set by the mounted Dock while a tab is dragged; read when it is released). */
let pendingDrop: DropTarget | null = null;

/** The layout after a tab was dropped (on another tab, a tab bar or a body zone / window edge), or null for no change. */
export function layoutAfterDrop(layout: LayoutNode, e: DragEndEvent): LayoutNode | null {
  const a = e.active.data.current as { type?: string; panel?: string; group?: string } | undefined;
  const o = e.over?.data.current as { type?: string; panel?: string; group?: string } | undefined;
  if (a?.type !== "tab" || !a.panel) return null;
  if (!o?.group) {
    const t = pendingDrop;
    if (!t) return null;
    if (t.kind === "edge") return dockPanelAtEdge(layout, a.panel, t.zone);
    if (t.zone === "center" && a.group === t.group) return null;
    return dockPanel(layout, a.panel, t.group, t.zone);
  }
  if (o.type === "tab" && o.panel) {
    const g = findGroup(layout, o.group);
    if (!g) return null;
    const to = g.tabs.indexOf(o.panel);
    if (a.group === o.group) {
      const from = g.tabs.indexOf(a.panel);
      if (from === to) return null;
      const tabs = arrayMove(g.tabs, from, to);
      return mapGroup(layout, g.id, { ...g, tabs, active: a.panel });
    }
    return dockPanel(layout, a.panel, o.group, "center", to);
  }
  if (o.type === "bar") return a.group === o.group ? null : dockPanel(layout, a.panel, o.group, "center");
  return null;
}

function mapGroup(n: LayoutNode, id: string, next: TabGroup): LayoutNode {
  if (n.kind === "tabs") return n.id === id ? next : n;
  return { ...n, children: n.children.map((c) => mapGroup(c, id, next)) };
}

interface Hint {
  target: DropTarget;
  rect: Rect;
}

/** The rects (screen coordinates) of the dock and its groups, with each tab bar's height. */
function measure(el: HTMLElement) {
  const r = el.getBoundingClientRect();
  const groups = Array.from(el.querySelectorAll<HTMLElement>(".dock-group")).map((g) => {
    const b = g.getBoundingClientRect();
    return { id: g.dataset.group ?? "", rect: { x: b.x, y: b.y, w: b.width, h: b.height }, header: g.querySelector(".dock-tabs")?.getBoundingClientRect().height ?? 0 };
  });
  return { dock: { x: r.x, y: r.y, w: r.width, h: r.height } as Rect, groups };
}

export default function Dock(p: DockProps) {
  const box = useRef<HTMLDivElement>(null);
  const { active, activatorEvent } = useDndContext();
  const ad = active?.data.current as { type?: string; panel?: string; group?: string } | undefined;
  const tabDrag = ad?.type === "tab" && !p.maximized;
  const [hint, setHint] = useState<Hint | null>(null);
  const live = useRef(p.layout);
  live.current = p.layout;
  const dragged = tabDrag ? { panel: ad?.panel, group: ad?.group } : null;

  useEffect(() => {
    if (!dragged || !box.current) return;
    const el = box.current;
    let key = "";
    const update = (x: number, y: number) => {
      const m = measure(el);
      let t = dropTargetAt(x, y, m.dock, m.groups);
      if (t?.kind === "group") {
        // nothing would change: the panel's own group, as a tab or as a split of its only tab
        const g = findGroup(live.current, t.group);
        if (g && g.tabs.includes(dragged.panel ?? "") && (t.zone === "center" || g.tabs.length === 1)) t = null;
      }
      pendingDrop = t;
      const rect = t ? dropRect(t, m.dock, m.groups) : null;
      const k = t && rect ? `${JSON.stringify(t)}${Math.round(rect.x)},${Math.round(rect.y)},${Math.round(rect.w)},${Math.round(rect.h)}` : "";
      if (k === key) return;
      key = k;
      setHint(t && rect ? { target: t, rect: { x: rect.x - m.dock.x, y: rect.y - m.dock.y, w: rect.w, h: rect.h } } : null);
    };
    const ev = activatorEvent as Partial<PointerEvent> | null;
    if (typeof ev?.clientX === "number" && typeof ev?.clientY === "number") update(ev.clientX, ev.clientY);
    const move = (e: PointerEvent) => update(e.clientX, e.clientY);
    window.addEventListener("pointermove", move, true);
    return () => {
      window.removeEventListener("pointermove", move, true);
      pendingDrop = null;
      setHint(null);
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [dragged?.panel, dragged?.group]);

  const overlay = hint && (
    <div
      className="dock-drop"
      data-drop-zone={hint.target.zone}
      data-drop-kind={hint.target.kind}
      style={{ left: hint.rect.x, top: hint.rect.y, width: hint.rect.w, height: hint.rect.h }}
    />
  );
  if (p.maximized) {
    const g: TabGroup = { kind: "tabs", id: "max", tabs: [p.maximized], active: p.maximized };
    return (
      <div className="dock" ref={box}>
        <Group g={g} p={p} />
      </div>
    );
  }
  return (
    <div className="dock" ref={box}>
      <Node n={p.layout} p={p} />
      {overlay}
    </div>
  );
}

function Node({ n, p }: { n: LayoutNode; p: DockProps }) {
  return n.kind === "split" ? <SplitView s={n} p={p} /> : <Group g={n} p={p} />;
}

function SplitView({ s, p }: { s: Split; p: DockProps }) {
  const box = useRef<HTMLDivElement>(null);
  const startDrag = (i: number, ev: React.PointerEvent) => {
    ev.preventDefault();
    const el = box.current!;
    const rect = el.getBoundingClientRect();
    const total = s.dir === "row" ? rect.width : rect.height;
    const sum = s.sizes.reduce((a, b) => a + b, 0);
    const start = s.dir === "row" ? ev.clientX : ev.clientY;
    const start0 = [...s.sizes];
    const move = (m: PointerEvent) => {
      // block i follows the pointer; the blocks after the gutter are pushed from the last one back (layout.ts resizeAt)
      const d = (((s.dir === "row" ? m.clientX : m.clientY) - start) / total) * sum;
      p.onLayout(setSizes(p.layout, s.id, resizeAt(start0, i, d)));
    };
    const up = () => {
      window.removeEventListener("pointermove", move);
      window.removeEventListener("pointerup", up);
      document.body.classList.remove("resizing", `resizing-${s.dir}`);
    };
    document.body.classList.add("resizing", `resizing-${s.dir}`);
    window.addEventListener("pointermove", move);
    window.addEventListener("pointerup", up);
  };
  const nudge = (i: number, d: number) => {
    p.onLayout(setSizes(p.layout, s.id, resizeAt(s.sizes, i, d)));
  };
  return (
    <div className={`dock-split ${s.dir}`} ref={box} data-split={s.id}>
      {s.children.map((c, i) => (
        <div key={c.id} className="dock-cell" style={{ flex: `${s.sizes[i] ?? 1} 1 0` }}>
          <Node n={c} p={p} />
          {i < s.children.length - 1 && (
            <div
              className="dock-gutter"
              role="separator"
              tabIndex={0}
              aria-orientation={s.dir === "row" ? "vertical" : "horizontal"}
              data-gutter={s.id}
              onPointerDown={(e) => startDrag(i, e)}
              onDoubleClick={() => {
                const sizes = [...s.sizes];
                const half = (sizes[i] + sizes[i + 1]) / 2;
                sizes[i] = sizes[i + 1] = half;
                p.onLayout(setSizes(p.layout, s.id, sizes));
              }}
              onKeyDown={(e) => {
                const back = s.dir === "row" ? "ArrowLeft" : "ArrowUp";
                const fwd = s.dir === "row" ? "ArrowRight" : "ArrowDown";
                if (e.key === back) nudge(i, -2);
                if (e.key === fwd) nudge(i, 2);
              }}
            />
          )}
        </div>
      ))}
    </div>
  );
}

function Group({ g, p }: { g: TabGroup; p: DockProps }) {
  const bar = useDroppable({ id: `bar:${g.id}`, data: { type: "bar", group: g.id } });
  const isMax = p.maximized !== null;
  return (
    <section className="dock-group" data-group={g.id} data-active={g.active}>
      <header className={`dock-tabs${bar.isOver ? " over" : ""}`} ref={bar.setNodeRef}>
        <SortableContext items={g.tabs.map((t) => `tab:${t}`)} strategy={horizontalListSortingStrategy}>
          {g.tabs.map((t) => (
            <Tab key={t} panel={t} g={g} p={p} />
          ))}
        </SortableContext>
        <span className="dock-fill" onDoubleClick={() => p.onMaximize(isMax ? null : g.active)} />
        <button
          type="button"
          className="icon-btn small"
          title={isMax ? p.labels.restore : p.labels.maximize}
          aria-label={isMax ? p.labels.restore : p.labels.maximize}
          data-dock="maximize"
          onClick={() => p.onMaximize(isMax ? null : g.active)}
        >
          {isMax ? <Minimize2 size={13} /> : <Maximize2 size={13} />}
        </button>
      </header>
      <div className="dock-bodies">
        {g.tabs.map((t) => (
          <div key={t} className="dock-body" data-panel={t} hidden={t !== g.active}>
            {p.render(t)}
          </div>
        ))}
      </div>
    </section>
  );
}

function Tab({ panel, g, p }: { panel: string; g: TabGroup; p: DockProps }) {
  const s = useSortable({ id: `tab:${panel}`, data: { type: "tab", panel, group: g.id }, disabled: p.maximized !== null });
  return (
    <div
      ref={s.setNodeRef}
      className={`dock-tab${panel === g.active ? " active" : ""}${s.isDragging ? " dragging" : ""}`}
      style={{ transform: CSS.Translate.toString(s.transform), transition: s.transition }}
      data-tab={panel}
      {...s.attributes}
      {...s.listeners}
      onClick={() => panel !== g.active && p.onLayout(setActive(p.layout, panel))}
      onDoubleClick={() => p.onMaximize(p.maximized ? null : panel)}
      onAuxClick={(e) => e.button === 1 && p.onClose(panel)}
    >
      {p.icon(panel)}
      <span>{p.title(panel)}</span>
      <button
        type="button"
        className="tab-close"
        title={p.labels.close}
        aria-label={p.labels.close}
        onPointerDown={(e) => e.stopPropagation()}
        onClick={(e) => {
          e.stopPropagation();
          p.onClose(panel);
        }}
      >
        <X size={12} />
      </button>
    </div>
  );
}
