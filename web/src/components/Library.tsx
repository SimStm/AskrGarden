import { useDraggable } from "@dnd-kit/core";
import { Plus, Search } from "lucide-react";
import { useMemo, useState } from "react";
import { category, t, tr } from "../i18n";
import { CATEGORY_ICON, NodeIcon } from "../nodeIcons";
import type { Catalog, Lang, NodeSpec } from "../types";

const ORDER = ["generators", "modifiers", "foliage", "meshers", "materials", "output"];

function Item({ n, lang, onAdd }: { n: NodeSpec; lang: Lang; onAdd: (type: string) => void }) {
  // dragged with dnd-kit (pointer or keyboard) onto the graph; App places the node where it is dropped
  const d = useDraggable({ id: `lib:${n.type}`, data: { type: "lib-node", nodeType: n.type, label: tr(lang, n.label), category: n.category } });
  return (
    <div
      ref={d.setNodeRef}
      className={`lib-item cat-${n.category}${d.isDragging ? " dragging" : ""}`}
      data-node-type={n.type}
      title={tr(lang, n.help)}
      onDoubleClick={() => onAdd(n.type)}
      {...d.attributes}
      {...d.listeners}
    >
      <span className="lib-icon">
        <NodeIcon type={n.type} size={16} />
      </span>
      <span className="lib-label">{tr(lang, n.label)}</span>
      <button
        type="button"
        className="icon-btn small"
        title="+"
        aria-label={`+ ${tr(lang, n.label)}`}
        onPointerDown={(e) => e.stopPropagation()}
        onClick={() => onAdd(n.type)}
      >
        <Plus size={13} />
      </button>
    </div>
  );
}

export default function Library({ catalog, lang, onAdd }: { catalog: Catalog; lang: Lang; onAdd: (type: string) => void }) {
  const [query, setQuery] = useState("");
  const groups = useMemo(() => {
    const q = query.trim().toLowerCase();
    const hits = catalog.nodes.filter(
      (n) => !q || n.type.includes(q) || tr(lang, n.label).toLowerCase().includes(q) || tr(lang, n.help).toLowerCase().includes(q),
    );
    return ORDER.map((c) => [c, hits.filter((n) => n.category === c)] as const).filter(([, l]) => l.length);
  }, [catalog, lang, query]);

  return (
    <div className="library">
      <div className="insp-search">
        <Search size={13} />
        <input className="search" placeholder={t(lang, "search")} value={query} onChange={(e) => setQuery(e.target.value)} />
      </div>
      {groups.map(([cat, list]) => (
        <section key={cat}>
          <h3 className={`cat-${cat}`}>
            <NodeIcon type={CATEGORY_ICON[cat] ?? ""} size={13} />
            {category(lang, cat)}
          </h3>
          {list.map((n) => (
            <Item key={n.type} n={n} lang={lang} onAdd={onAdd} />
          ))}
        </section>
      ))}
      <p className="hint lib-hint">{t(lang, "libraryHint")}</p>
    </div>
  );
}
