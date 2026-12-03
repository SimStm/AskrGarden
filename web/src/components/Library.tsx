import { useMemo, useState } from "react";
import { category, t, tr } from "../i18n";
import type { Catalog, Lang } from "../types";

const ORDER = ["generators", "modifiers", "foliage", "meshers", "materials", "output"];

export default function Library({
  catalog,
  lang,
  onAdd,
}: {
  catalog: Catalog;
  lang: Lang;
  onAdd: (type: string) => void;
}) {
  const [query, setQuery] = useState("");
  const groups = useMemo(() => {
    const q = query.trim().toLowerCase();
    const hits = catalog.nodes.filter(
      (n) =>
        !q ||
        n.type.includes(q) ||
        tr(lang, n.label).toLowerCase().includes(q) ||
        tr(lang, n.help).toLowerCase().includes(q),
    );
    return ORDER.map((c) => [c, hits.filter((n) => n.category === c)] as const).filter(([, l]) => l.length);
  }, [catalog, lang, query]);

  return (
    <aside className="library">
      <h2>{t(lang, "library")}</h2>
      <input className="search" placeholder={t(lang, "search")} value={query} onChange={(e) => setQuery(e.target.value)} />
      {groups.map(([cat, list]) => (
        <section key={cat}>
          <h3 className={`cat-${cat}`}>{category(lang, cat)}</h3>
          {list.map((n) => (
            <div
              key={n.type}
              className="lib-item"
              draggable
              data-node-type={n.type}
              title={tr(lang, n.help)}
              onDragStart={(e) => {
                e.dataTransfer.setData("application/treegen-node", n.type);
                e.dataTransfer.effectAllowed = "copy";
              }}
              onDoubleClick={() => onAdd(n.type)}
            >
              <span>{tr(lang, n.label)}</span>
              <button className="ghost" title="+" onClick={() => onAdd(n.type)}>
                +
              </button>
            </div>
          ))}
        </section>
      ))}
    </aside>
  );
}
