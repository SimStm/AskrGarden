// The tree as an outline: what grows out of what, from the graph's connections, with the main number of each part. One
// click selects the node (its properties show on the right), so a tree can be edited without looking at the graph.
import { ChevronDown, ChevronRight } from "lucide-react";
import { Fragment, useMemo, useState, type ReactNode } from "react";
import { specOf } from "../docOps";
import { t, tr } from "../i18n";
import { NodeIcon } from "../nodeIcons";
import { outline, type OutlineRow } from "../outline";
import type { Catalog, Lang, TreeDoc } from "../types";
import { factOf } from "../nodeFacts";

export default function ScenePanel({
  doc,
  catalog,
  lang,
  selection,
  onSelect,
}: {
  doc: TreeDoc;
  catalog: Catalog;
  lang: Lang;
  selection: string[];
  onSelect: (ids: string[]) => void;
}) {
  const [closed, setClosed] = useState<Record<string, boolean>>({});
  const roots = useMemo(() => outline(doc, catalog), [doc.graph, catalog]); // eslint-disable-line react-hooks/exhaustive-deps
  if (!roots.length) return <div className="list-panel muted empty-note">{t(lang, "sceneEmpty")}</div>;

  const draw = (row: OutlineRow, depth: number): ReactNode => {
    const node = doc.graph.nodes.find((n) => n.id === row.id);
    const spec = node && specOf(catalog, node.type);
    if (!node || !spec) return null;
    const open = !closed[row.id];
    return (
      <Fragment key={row.id}>
        <div className={`ol-row cat-${spec.category}${selection.includes(row.id) ? " on" : ""}`} style={{ paddingLeft: 2 + depth * 11 }}>
          {row.children.length ? (
            <button
              type="button"
              className="ol-fold"
              aria-expanded={open}
              aria-label={tr(lang, spec.label)}
              onClick={() => setClosed((c) => ({ ...c, [row.id]: open }))}
            >
              {open ? <ChevronDown size={13} /> : <ChevronRight size={13} />}
            </button>
          ) : (
            <span className="ol-fold" />
          )}
          <button type="button" className="ol-main" data-scene-node={row.id} onClick={() => onSelect([row.id])} title={row.id}>
            <NodeIcon type={node.type} size={15} />
            <span className="ol-label">{tr(lang, spec.label)}</span>
            <span className="ol-fact">{spec.category === "meshers" ? "" : factOf(node, lang)}</span>
          </button>
        </div>
        {open && row.children.map((c) => draw(c, depth + 1))}
      </Fragment>
    );
  };
  return (
    <div className="list-panel" data-scene-panel>
      {roots.map((r) => draw(r, 0))}
    </div>
  );
}
