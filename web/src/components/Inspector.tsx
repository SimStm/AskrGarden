import { useState } from "react";
import { specOf } from "../docOps";
import { group, t, tr } from "../i18n";
import type { Catalog, Issue, Lang, TreeDoc } from "../types";
import { Field } from "./Fields";

const GROUP_ORDER = ["main", "multi-stem", "textures", "lod", "engine", "impostor", "advanced"];

export default function Inspector({
  doc,
  catalog,
  lang,
  selected,
  project,
  errors,
  onParam,
  onDelete,
}: {
  doc: TreeDoc;
  catalog: Catalog;
  lang: Lang;
  selected: string | null;
  project: string | null;
  errors: Issue[];
  onParam: (id: string, name: string, value: unknown) => void;
  onDelete: (id: string) => void;
}) {
  const [closed, setClosed] = useState<Record<string, boolean>>({ advanced: true });
  const node = doc.graph.nodes.find((n) => n.id === selected);
  const spec = node ? specOf(catalog, node.type) : undefined;
  if (!node || !spec) {
    return (
      <div className="inspector empty">
        <h2>{t(lang, "inspector")}</h2>
        <p className="muted">{t(lang, "noSelection")}</p>
      </div>
    );
  }
  const groups = GROUP_ORDER.filter((g) => spec.params.some((p) => p.group === g)).concat(
    [...new Set(spec.params.map((p) => p.group))].filter((g) => !GROUP_ORDER.includes(g)),
  );
  const nodeErrors = errors.filter((e) => e.node === node.id);
  return (
    <div className="inspector" data-inspector={node.id}>
      <div className="insp-head">
        <div>
          <h2>{tr(lang, spec.label)}</h2>
          <code>{node.id}</code>
        </div>
        <div className="insp-actions">
          <button
            title={t(lang, "reroll")}
            onClick={() => onParam(node.id, "seed_offset", ((node.params.seed_offset as number) ?? 0) + 1)}
          >
            🎲
          </button>
          <button title={t(lang, "delete")} onClick={() => onDelete(node.id)}>
            🗑
          </button>
        </div>
      </div>
      <p className="muted help">{tr(lang, spec.help)}</p>
      {nodeErrors.map((e, i) => (
        <p key={i} className="error-line">
          {e.path ? <code>{e.path}</code> : null} {e.message}
        </p>
      ))}
      {groups.map((g) => (
        <section key={g} className="pgroup">
          <h3 onClick={() => setClosed({ ...closed, [g]: !closed[g] })}>
            {closed[g] ? "▸" : "▾"} {group(lang, g)}
          </h3>
          {!closed[g] &&
            spec.params
              .filter((p) => p.group === g)
              .map((p) => (
                <div key={p.name} className="param" data-param={p.name} title={tr(lang, p.help)}>
                  <label>
                    {tr(lang, p.label, p.name)}
                    <span className="pname">{p.name}</span>
                  </label>
                  <Field
                    spec={p}
                    value={node.params[p.name] ?? p.default}
                    lang={lang}
                    project={project}
                    onChange={(v) => onParam(node.id, p.name, v)}
                  />
                  <div className="phelp">{tr(lang, p.help)}</div>
                </div>
              ))}
        </section>
      ))}
    </div>
  );
}
