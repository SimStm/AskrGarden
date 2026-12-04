import { ChevronDown, ChevronRight, CopyPlus, Dices, MousePointerClick, RotateCcw, Search, Trash2 } from "lucide-react";
import { useMemo, useState } from "react";
import { api } from "../api";
import { specOf } from "../docOps";
import { TYPE_COLORS, group, t, tr } from "../i18n";
import { setPrefs, usePrefs } from "../prefs";
import type { Catalog, Issue, Lang, NodeSpec, ParamSpec, TreeDoc } from "../types";
import { IconBtn, Info } from "../ui";
import { problemOf } from "../validation";
import { Field } from "./Fields";
import PackImport from "./PackImport";

const GROUP_ORDER = ["main", "multi-stem", "textures", "lod", "engine", "impostor", "advanced"];

const same = (a: unknown, b: unknown) => JSON.stringify(a) === JSON.stringify(b);

function short(v: unknown): string {
  if (v === null || v === undefined) return "—";
  const s = typeof v === "string" ? v : JSON.stringify(v);
  return s.length > 60 ? s.slice(0, 57) + "…" : s;
}

/** The ⓘ card of a parameter: its help (from the catalog) and the facts a curious user asks next. */
function ParamInfo({ p, lang }: { p: ParamSpec; lang: Lang }) {
  return (
    <Info title={tr(lang, p.label, p.name)} label={t(lang, "info")}>
      <p>{tr(lang, p.help)}</p>
      <dl className="facts">
        <dt>{t(lang, "factKey")}</dt>
        <dd>
          <code>{p.name}</code>
        </dd>
        <dt>{t(lang, "factType")}</dt>
        <dd>
          {p.kind}
          {p.varying ? ` · ${t(lang, "factVarying")}` : ""}
        </dd>
        {(p.min !== null || p.max !== null) && (
          <>
            <dt>{t(lang, "factRange")}</dt>
            <dd>
              {p.min ?? "−∞"} … {p.max ?? "∞"}
            </dd>
          </>
        )}
        {p.options.length > 0 && (
          <>
            <dt>{t(lang, "factOptions")}</dt>
            <dd>{p.options.join(", ")}</dd>
          </>
        )}
        <dt>{t(lang, "factDefault")}</dt>
        <dd>
          <code>{short(p.default)}</code>
        </dd>
      </dl>
      {p.varying && <p className="muted">{t(lang, "varyingHelp")}</p>}
    </Info>
  );
}

function NodeInfo({ spec, lang }: { spec: NodeSpec; lang: Lang }) {
  return (
    <Info title={tr(lang, spec.label)} label={t(lang, "info")}>
      <p>{tr(lang, spec.help)}</p>
      {spec.inputs.length > 0 && (
        <>
          <h5>{t(lang, "inputs")}</h5>
          <ul className="ports">
            {spec.inputs.map((i) => (
              <li key={i.name}>
                <span className="dot" style={{ background: TYPE_COLORS[i.type] }} />
                <code>{i.name}</code> <em>{i.type}</em>
                {i.optional ? ` (${t(lang, "optional")})` : ""} — {tr(lang, i.help)}
              </li>
            ))}
          </ul>
        </>
      )}
      {spec.outputs.length > 0 && (
        <>
          <h5>{t(lang, "outputs")}</h5>
          <ul className="ports">
            {spec.outputs.map((o) => (
              <li key={o.name}>
                <span className="dot" style={{ background: TYPE_COLORS[o.type] }} />
                <code>{o.name}</code> <em>{o.type}</em> — {tr(lang, o.help)}
              </li>
            ))}
          </ul>
        </>
      )}
    </Info>
  );
}

export default function Inspector({
  doc,
  catalog,
  lang,
  selection,
  project,
  errors,
  onParam,
  onParams,
  onDelete,
  onDuplicate,
}: {
  doc: TreeDoc;
  catalog: Catalog;
  lang: Lang;
  selection: string[];
  project: string | null;
  errors: Issue[];
  onParam: (id: string, name: string, value: unknown) => void;
  /** several params of one node in one undoable edit */
  onParams?: (id: string, patch: Record<string, unknown>) => void;
  onDelete: (ids: string[]) => void;
  onDuplicate: (ids: string[]) => void;
}) {
  const prefs = usePrefs().inspector;
  const [query, setQuery] = useState("");
  const node = selection.length === 1 ? doc.graph.nodes.find((n) => n.id === selection[0]) : undefined;
  const spec = node ? specOf(catalog, node.type) : undefined;
  const q = query.trim().toLowerCase();
  const shown = useMemo(
    () =>
      (spec?.params ?? []).filter(
        (p) => !q || p.name.includes(q) || tr(lang, p.label).toLowerCase().includes(q) || tr(lang, p.help).toLowerCase().includes(q),
      ),
    [spec, q, lang],
  );

  if (selection.length > 1) {
    return (
      <div className="inspector empty" data-inspector="multi">
        <div className="empty-state">
          <MousePointerClick size={26} />
          <h3>
            {selection.length} {t(lang, "selectedNodes")}
          </h3>
          <p className="muted">{t(lang, "multiHelp")}</p>
          <div className="row-actions">
            <button type="button" onClick={() => onDuplicate(selection)}>
              <CopyPlus size={14} /> {t(lang, "duplicate")}
            </button>
            <button type="button" className="danger" onClick={() => onDelete(selection)}>
              <Trash2 size={14} /> {t(lang, "delete")}
            </button>
          </div>
        </div>
      </div>
    );
  }
  if (!node || !spec) {
    return (
      <div className="inspector empty">
        <div className="empty-state">
          <MousePointerClick size={26} />
          <h3>{t(lang, "inspector")}</h3>
          <p className="muted">{t(lang, "noSelection")}</p>
          <ul className="tips">
            <li>{t(lang, "tipDrag")}</li>
            <li>{t(lang, "tipShift")}</li>
            <li>{t(lang, "tipRight")}</li>
            <li>{t(lang, "tipPalette")}</li>
          </ul>
        </div>
      </div>
    );
  }

  const groups = GROUP_ORDER.filter((g) => shown.some((p) => p.group === g)).concat(
    [...new Set(shown.map((p) => p.group))].filter((g) => !GROUP_ORDER.includes(g)),
  );
  const nodeErrors = errors.filter((e) => e.node === node.id);
  const baseColor = (node.params.base_color as { path?: string } | null)?.path;
  const image = baseColor ? api.fileUrl(baseColor, project) : undefined;
  const toggleGroup = (g: string) => setPrefs((p) => ({ inspector: { ...p.inspector, closed: { ...p.inspector.closed, [g]: !p.inspector.closed[g] } } }));

  return (
    <div className="inspector" data-inspector={node.id}>
      <div className={`insp-head cat-${spec.category}`}>
        <div className="insp-title">
          <h2>{tr(lang, spec.label)}</h2>
          <code>{node.id}</code>
        </div>
        <div className="insp-actions">
          <NodeInfo spec={spec} lang={lang} />
          <IconBtn label={t(lang, "reroll")} onClick={() => onParam(node.id, "seed_offset", ((node.params.seed_offset as number) ?? 0) + 1)} data-insp="reroll">
            <Dices size={14} />
          </IconBtn>
          <IconBtn label={t(lang, "duplicate")} onClick={() => onDuplicate([node.id])} data-insp="duplicate">
            <CopyPlus size={14} />
          </IconBtn>
          <IconBtn label={t(lang, "delete")} onClick={() => onDelete([node.id])} data-insp="delete">
            <Trash2 size={14} />
          </IconBtn>
        </div>
      </div>
      <p className="muted help">{tr(lang, spec.help)}</p>
      {spec.params.length > 8 && (
        <div className="insp-search">
          <Search size={13} />
          <input placeholder={t(lang, "searchParams")} value={query} onChange={(e) => setQuery(e.target.value)} data-insp="search" />
        </div>
      )}
      {nodeErrors.map((e, i) => (
        <p key={i} className="error-line">
          {e.path ? <code>{e.path}</code> : null} {e.message}
        </p>
      ))}
      {groups.map((g) => {
        const closed = !q && prefs.closed[g];
        const list = shown.filter((p) => p.group === g);
        const changed = list.filter((p) => !same(node.params[p.name] ?? p.default, p.default)).length;
        return (
          <section key={g} className="pgroup" data-group={g}>
            <h3 onClick={() => toggleGroup(g)}>
              {closed ? <ChevronRight size={13} /> : <ChevronDown size={13} />} {group(lang, g)}
              {changed > 0 && <span className="badge">{changed}</span>}
            </h3>
            {!closed &&
              list.map((p) => {
                const value = node.params[p.name] ?? p.default;
                const modified = !same(value, p.default);
                const problem = problemOf(p, value);
                const stacked = p.kind === "texture" || p.kind === "object" || (p.kind === "list" && !p.name.includes("color")) || p.varying;
                return (
                  <div key={p.name} className={`param${stacked ? " stacked" : ""}${problem ? " invalid" : ""}`} data-param={p.name}>
                    <div className="param-label">
                      <span className={modified ? "modified" : ""} title={modified ? t(lang, "modified") : undefined}>
                        {tr(lang, p.label, p.name)}
                      </span>
                      {prefs.showKeys && <span className="pname">{p.name}</span>}
                      <ParamInfo p={p} lang={lang} />
                      {modified && (
                        <button
                          type="button"
                          className="reset-btn"
                          title={t(lang, "resetDefault")}
                          aria-label={t(lang, "resetDefault")}
                          data-reset={p.name}
                          onClick={() => onParam(node.id, p.name, structuredClone(p.default))}
                        >
                          <RotateCcw size={11} />
                        </button>
                      )}
                    </div>
                    <div className="param-field">
                      <Field spec={p} value={value} lang={lang} project={project} image={image} onChange={(v) => onParam(node.id, p.name, v)} />
                      {p.name === "pbrgen_manifest" && (
                        <PackImport nodeId={node.id} lang={lang} project={project} onParams={onParams ?? ((id, patch) => Object.entries(patch).forEach(([k, v]) => onParam(id, k, v)))} />
                      )}
                      {problem && (
                        <div className="field-error" role="alert">
                          {problem}
                        </div>
                      )}
                      {prefs.inlineHelp && <div className="phelp">{tr(lang, p.help)}</div>}
                    </div>
                  </div>
                );
              })}
          </section>
        );
      })}
      {q && shown.length === 0 && <p className="muted empty-note">{t(lang, "noParams")}</p>}
    </div>
  );
}
