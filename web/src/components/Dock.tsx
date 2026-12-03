// Dockable panels: a tree of resizable splits whose leaves are tab groups. Tabs are dnd-kit sortables; while a tab
// is dragged every group shows five drop zones (left, right, top, bottom, centre). The DndContext lives in App.
import { useDndContext, useDroppable, type DragEndEvent } from "@dnd-kit/core";
import { SortableContext, arrayMove, horizontalListSortingStrategy, useSortable } from "@dnd-kit/sortable";
import { CSS } from "@dnd-kit/utilities";
import { Maximize2, Minimize2, X } from "lucide-react";
import { useRef, type ReactNode } from "react";
import { dockPanel, findGroup, setActive, setSizes, type LayoutNode, type Split, type TabGroup, type Zone } from "../layout";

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

/** The layout after a tab was dropped (on another tab, a tab bar or a zone), or null when nothing changes. */
export function layoutAfterDrop(layout: LayoutNode, e: DragEndEvent): LayoutNode | null {
  const a = e.active.data.current as { type?: string; panel?: string; group?: string } | undefined;
  const o = e.over?.data.current as { type?: string; panel?: string; group?: string; zone?: Zone } | undefined;
  if (a?.type !== "tab" || !a.panel || !o?.group) return null;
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
  if (o.type === "zone" && o.zone) {
    if (o.zone === "center" && a.group === o.group) return null;
    return dockPanel(layout, a.panel, o.group, o.zone);
  }
  return null;
}

function mapGroup(n: LayoutNode, id: string, next: TabGroup): LayoutNode {
  if (n.kind === "tabs") return n.id === id ? next : n;
  return { ...n, children: n.children.map((c) => mapGroup(c, id, next)) };
}

export default function Dock(p: DockProps) {
  if (p.maximized) {
    const g: TabGroup = { kind: "tabs", id: "max", tabs: [p.maximized], active: p.maximized };
    return (
      <div className="dock">
        <Group g={g} p={p} />
      </div>
    );
  }
  return (
    <div className="dock">
      <Node n={p.layout} p={p} />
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
    const [a0, b0] = [s.sizes[i], s.sizes[i + 1]];
    const min = Math.min(8, (a0 + b0) / 4);
    const move = (m: PointerEvent) => {
      const d = (((s.dir === "row" ? m.clientX : m.clientY) - start) / total) * sum;
      const a = Math.min(a0 + b0 - min, Math.max(min, a0 + d));
      const sizes = [...s.sizes];
      sizes[i] = +a.toFixed(3);
      sizes[i + 1] = +(a0 + b0 - a).toFixed(3);
      p.onLayout(setSizes(p.layout, s.id, sizes));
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
    const sizes = [...s.sizes];
    const a = Math.min(sizes[i] + sizes[i + 1] - 8, Math.max(8, sizes[i] + d));
    sizes[i + 1] = sizes[i] + sizes[i + 1] - a;
    sizes[i] = a;
    p.onLayout(setSizes(p.layout, s.id, sizes));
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
  const { active } = useDndContext();
  const dragging = (active?.data.current as { type?: string } | undefined)?.type === "tab";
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
        {dragging && !isMax && (
          <div className="dock-zones">
            {(["left", "right", "top", "bottom", "center"] as Zone[]).map((z) => (
              <DropZone key={z} group={g.id} zone={z} />
            ))}
          </div>
        )}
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

function DropZone({ group, zone }: { group: string; zone: Zone }) {
  const d = useDroppable({ id: `zone:${group}:${zone}`, data: { type: "zone", group, zone } });
  return <div ref={d.setNodeRef} className={`dock-zone ${zone}${d.isOver ? " over" : ""}`} data-zone={zone} />;
}
