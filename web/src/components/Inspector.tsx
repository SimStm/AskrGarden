import { ChevronDown, ChevronRight, CopyPlus, Dices, MousePointerClick, RotateCcw, Search, Trash2 } from "lucide-react";
import { useEffect, useMemo, useState, type ReactNode } from "react";
import { api } from "../api";
import { specOf } from "../docOps";
import { TYPE_COLORS, group, t, tr } from "../i18n";
import { setPrefs, usePrefs } from "../prefs";
import type { BuildInfo, Catalog, DocNode, Issue, Lang, NodeSpec, ParamSpec, TreeDoc } from "../types";
import { IconBtn, Info, Tabs } from "../ui";
import LodTable from "./LodTable";
import { problemOf } from "../validation";
import { Field } from "./Fields";
import PackImport from "./PackImport";

const GROUP_ORDER = ["main", "pose", "shape", "multi-stem", "textures", "season", "lod", "engine", "bones", "wind", "impostor", "advanced"];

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

interface ParamListProps {
  node: DocNode;
  spec: NodeSpec;
  lang: Lang;
  project: string | null;
  /** only these params (a search, one group) */
  params: ParamSpec[];
  /** all groups open, whatever the user folded */
  open?: boolean;
  onParam: (id: string, name: string, value: unknown, ownStep?: boolean) => void;
  onParams?: (id: string, patch: Record<string, unknown>) => void;
}

/** True when the value needs the whole width of the panel: a curve, a picture, a table. */
function needsRow(p: ParamSpec, value: unknown): boolean {
  if (p.varying) return typeof value !== "number";
  return p.kind === "texture" || p.kind === "object" || (p.kind === "list" && !p.name.includes("color"));
}

/** The params of a node in foldable groups. */
export function ParamList({ node, params, lang, project, open, onParam, onParams }: ParamListProps) {
  const prefs = usePrefs().inspector;
  const groups = GROUP_ORDER.filter((g) => params.some((p) => p.group === g)).concat(
    [...new Set(params.map((p) => p.group))].filter((g) => !GROUP_ORDER.includes(g)),
  );
  const baseColor = (node.params.base_color as { path?: string } | null)?.path;
  const image = baseColor ? api.fileUrl(baseColor, project) : undefined;
  const toggleGroup = (g: string) => setPrefs((p) => ({ inspector: { ...p.inspector, closed: { ...p.inspector.closed, [g]: !p.inspector.closed[g] } } }));
  return (
    <>
      {groups.map((g) => {
        const closed = !open && prefs.closed[g];
        const list = params.filter((p) => p.group === g);
        const changed = list.filter((p) => !same(node.params[p.name] ?? p.default, p.default)).length;
        return (
          <section key={g} className="pgroup" data-group={g}>
            <h3 onClick={() => toggleGroup(g)}>
              {group(lang, g)}
              {closed && changed > 0 && <span className="badge">{changed}</span>}
              <span className="spacer" />
              {closed ? <ChevronRight size={13} /> : <ChevronDown size={13} />}
            </h3>
            {!closed &&
              list.map((p) => {
                const value = node.params[p.name] ?? p.default;
                const modified = !same(value, p.default);
                const problem = problemOf(p, value);
                return (
                  <div key={p.name} className={`param${needsRow(p, value) ? " stacked" : ""}${problem ? " invalid" : ""}`} data-param={p.name}>
                    <div className="param-label">
                      <span className={modified ? "modified" : ""} title={modified ? t(lang, "modified") : tr(lang, p.label, p.name)}>
                        {tr(lang, p.label, p.name)}
                      </span>
                      {prefs.showKeys && <span className="pname">{p.name}</span>}
                      <span className="param-tools">
                        <ParamInfo p={p} lang={lang} />
                        {modified && (
                          <button
                            type="button"
                            className="reset-btn"
                            title={t(lang, "resetDefault")}
                            aria-label={t(lang, "resetDefault")}
                            data-reset={p.name}
                            onClick={() => onParam(node.id, p.name, structuredClone(p.default), true)}
                          >
                            <RotateCcw size={11} />
                          </button>
                        )}
                      </span>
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
    </>
  );
}

type TabId = "stem" | "wind" | "node" | "tree" | "output";

export interface InspectorProps {
  doc: TreeDoc;
  catalog: Catalog;
  lang: Lang;
  selection: string[];
  project: string | null;
  errors: Issue[];
  info?: BuildInfo;
  onParam: (id: string, name: string, value: unknown, ownStep?: boolean) => void;
  /** several params of one node in one undoable edit */
  onParams?: (id: string, patch: Record<string, unknown>) => void;
  onDelete: (ids: string[]) => void;
  onDuplicate: (ids: string[]) => void;
  onDoc: (patch: Partial<TreeDoc>, key: string) => void;
  onReroll: () => void;
  /** the LOD in the main 3D view, the triangles of those built, and how to show another */
  lods?: { shown: number; triangles: Record<number, number | undefined>; onShow: (lod: number) => void };
  /** the wind workspace puts the preview's wind on top of the tree's own, in a tab of its own */
  wind?: ReactNode;
  /** the branch being edited in the 3D view, in a tab of its own while one of those tools is on */
  stem?: ReactNode;
}

/** The selected node, the tree as a whole and what gets exported, each in its tab. */
export default function Inspector(props: InspectorProps) {
  const { doc, lang, selection, wind, stem } = props;
  const [tab, setTab] = useState<TabId>(wind ? "wind" : "node");
  // picking a node shows it, whatever tab was open
  const picked = selection.join();
  useEffect(() => {
    if (picked) setTab("node");
  }, [picked]);
  useEffect(() => setTab(wind ? "wind" : "node"), [!!wind]); // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => {
    if (stem) setTab("stem");
  }, [!!stem]); // eslint-disable-line react-hooks/exhaustive-deps
  const out = doc.graph.nodes.find((n) => n.type === "tree_output");
  const outSpec = specOf(props.catalog, "tree_output");
  const list = (params: ParamSpec[]) =>
    out && outSpec ? (
      <ParamList node={out} spec={outSpec} params={params} lang={lang} project={props.project} onParam={props.onParam} onParams={props.onParams} open={params.length < 10} />
    ) : (
      <p className="muted empty-note">{t(lang, "noOutputNode")}</p>
    );
  const tabs: { id: TabId; label: string; content: ReactNode }[] = [
    { id: "node", label: t(lang, "insp_node"), content: <NodeTab {...props} /> },
    { id: "tree", label: t(lang, "insp_tree"), content: <TreeTab {...props} /> },
    { id: "output", label: t(lang, "insp_output"), content: (
        <>
          {out && props.lods && props.onParams && <LodTable node={out} lang={lang} {...props.lods} onParams={props.onParams} />}
          {list((outSpec?.params ?? []).filter((p) => p.group !== "wind" && !(props.lods && p.group === "lod")))}
        </>
      ) },
  ];
  if (stem) tabs.unshift({ id: "stem", label: t(lang, "insp_stem"), content: stem });
  if (wind) {
    tabs.unshift({
      id: "wind",
      label: t(lang, "vpWind"),
      content: (
        <>
          {wind}
          {list((outSpec?.params ?? []).filter((p) => p.group === "wind"))}
        </>
      ),
    });
  }
  return (
    <div className="inspector" data-inspector={selection.length > 1 ? "multi" : (selection[0] ?? "")}>
      <Tabs<TabId> name="inspector" value={tabs.some((x) => x.id === tab) ? tab : "node"} onChange={setTab} tabs={tabs} />
    </div>
  );
}

function TreeTab({ doc, lang, info, onDoc, onReroll }: InspectorProps) {
  const s = info?.stats;
  const lod = s?.lods?.[0];
  const n = (v: unknown, digits = 0) => (typeof v === "number" ? v.toLocaleString(lang === "pt" ? "pt-BR" : "en", { maximumFractionDigits: digits }) : "—");
  const height = Math.max(0, ...(info?.skeleton ?? []).flatMap((x) => x.points.map((q) => q[1])));
  return (
    <>
      <section className="pgroup">
        <h3 className="static">{t(lang, "insp_tree")}</h3>
        <label className="param">
          <span className="param-label">{t(lang, "treeName")}</span>
          <input
            className="wide"
            value={doc.name}
            data-tree="name"
            onChange={(e) => onDoc({ name: e.target.value }, "name")}
          />
        </label>
        <div className="param">
          <span className="param-label">{t(lang, "seed")}</span>
          <span className="seed">
            <input
              type="number"
              value={doc.seed}
              aria-label={t(lang, "seed")}
              onChange={(e) => onDoc({ seed: Math.max(0, Math.floor(+e.target.value || 0)) }, "seed")}
            />
            <IconBtn label={t(lang, "reroll")} shortcut="R" onClick={onReroll} data-tree="reroll">
              <Dices size={15} />
            </IconBtn>
          </span>
        </div>
      </section>
      <section className="pgroup">
        <h3 className="static">{t(lang, "treeFacts")}</h3>
        <dl className="tree-facts">
          <dt>{t(lang, "treeHeight")}</dt>
          <dd>{height ? `${n(height, 1)} m` : "—"}</dd>
          <dt>{t(lang, "treeTriangles")}</dt>
          <dd>{n(lod?.triangles)}</dd>
          <dt>{t(lang, "treeStems")}</dt>
          <dd>{n(s?.stems)}</dd>
          <dt>{t(lang, "treeLeaves")}</dt>
          <dd>{n(s?.leaf_cards)}</dd>
          <dt>{t(lang, "treeBuild")}</dt>
          <dd>{s?.build_ms ? `${n(s.build_ms / 1000, 2)} s` : "—"}</dd>
        </dl>
      </section>
    </>
  );
}

function NodeTab({ doc, catalog, lang, selection, project, errors, onParam, onParams, onDelete, onDuplicate }: InspectorProps) {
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
      <div className="insp-empty">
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
      <div className="insp-empty">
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

  const nodeErrors = errors.filter((e) => e.node === node.id);
  return (
    <div data-node-props={node.id}>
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
      <ParamList node={node} spec={spec} params={shown} open={!!q} lang={lang} project={project} onParam={onParam} onParams={onParams} />
      {q && shown.length === 0 && <p className="muted empty-note">{t(lang, "noParams")}</p>}
    </div>
  );
}
