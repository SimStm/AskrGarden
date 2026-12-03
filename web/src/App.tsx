import { ReactFlowProvider } from "@xyflow/react";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { api, ApiError } from "./api";
import Graph from "./components/Graph";
import Inspector from "./components/Inspector";
import Library from "./components/Library";
import Viewport from "./components/Viewport";
import type { ImpostorView } from "./components/Viewport";
import type { ImpostorOptions } from "./impostor";
import { invalidateFiles } from "./components/Fields";
import * as ops from "./docOps";
import { t } from "./i18n";
import type { BuildInfo, Catalog, Issue, Lang, TreeDoc } from "./types";

const FORMATS = ["glb", "gltf", "fbx", "obj", "usda"];
type Status = "idle" | "building" | "ready" | "error";

export default function App() {
  const [catalog, setCatalog] = useState<Catalog | null>(null);
  const [presets, setPresets] = useState<string[]>([]);
  const [projects, setProjects] = useState<string[]>([]);
  const [doc, setDoc] = useState<TreeDoc | null>(null);
  const [path, setPath] = useState<string | null>(null);
  const [dirty, setDirty] = useState(false);
  const [lang, setLang] = useState<Lang>(() => (localStorage.getItem("treegen.lang") as Lang) || "pt");
  const [selected, setSelected] = useState<string | null>(null);
  const [lod, setLod] = useState(0); // -1 = impostor
  const [imp, setImp] = useState<ImpostorView | null>(null);
  const [impOpts, setImpOpts] = useState<ImpostorOptions>({ blend: true, parallax: true, frames: false, compare: false });
  const [baking, setBaking] = useState(false);
  const [wireframe, setWireframe] = useState(false);
  const [showSkeleton, setShowSkeleton] = useState(false);
  const [channel, setChannel] = useState("");
  const [status, setStatus] = useState<Status>("idle");
  const [info, setInfo] = useState<BuildInfo | null>(null);
  const [errors, setErrors] = useState<Issue[]>([]);
  const [toast, setToast] = useState<string | null>(null);
  const [exporting, setExporting] = useState(false);
  const [fatal, setFatal] = useState<string | null>(null);

  const centerRef = useRef<(() => [number, number]) | null>(null);
  const past = useRef<TreeDoc[]>([]);
  const future = useRef<TreeDoc[]>([]);
  const lastEdit = useRef<{ key: string; at: number } | null>(null);

  const say = (msg: string) => {
    setToast(msg);
    window.setTimeout(() => setToast((m) => (m === msg ? null : m)), 3500);
  };

  // ---- load ----------------------------------------------------------------------------------------------------
  useEffect(() => {
    (async () => {
      try {
        const [cat, pre] = await Promise.all([api.nodes(), api.presets()]);
        setCatalog(cat);
        setPresets(pre.presets);
        const want = new URLSearchParams(location.search).get("project");
        if (want) await openProject(want);
        else load((await api.newDoc("broadleaf")).doc, null);
        api.projects().then((r) => setProjects(r.projects));
      } catch (e) {
        setFatal(String(e));
      }
    })();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => {
    localStorage.setItem("treegen.lang", lang);
    document.documentElement.lang = lang === "pt" ? "pt-BR" : "en";
  }, [lang]);

  const load = (d: TreeDoc, p: string | null) => {
    past.current = [];
    future.current = [];
    setDoc(d);
    setPath(p);
    setDirty(false);
    setSelected(null);
    setLod(0);
    const u = new URL(location.href);
    if (p) u.searchParams.set("project", p);
    else u.searchParams.delete("project");
    history.replaceState(null, "", u);
  };

  const openProject = async (p: string) => {
    try {
      const r = await api.open(p);
      load(r.doc, r.path);
      invalidateFiles();
    } catch (e) {
      say(String((e as Error).message));
    }
  };

  // ---- edits with undo ---------------------------------------------------------------------------------------------
  /** Apply an edit. Edits with the same `key` within 800 ms merge into one undo step (typing, dragging a slider). */
  const docRef = useRef<TreeDoc | null>(null);
  docRef.current = doc;
  const edit = useCallback((fn: (d: TreeDoc) => TreeDoc, key?: string) => {
    const d = docRef.current;
    if (!d) return;
    const next = fn(d);
    if (next === d) return;
    const now = performance.now();
    const merge = key && lastEdit.current?.key === key && now - lastEdit.current.at < 800;
    if (!merge) {
      past.current.push(d);
      if (past.current.length > 200) past.current.shift();
    }
    lastEdit.current = key ? { key, at: now } : null;
    future.current = [];
    docRef.current = next; // several edits before the next render chain correctly
    setDoc(next);
    setDirty(true);
  }, []);

  const undo = () => {
    const prev = past.current.pop();
    if (!prev || !doc) return;
    future.current.push(doc);
    lastEdit.current = null;
    setDoc(prev);
    setDirty(true);
  };
  const redo = () => {
    const next = future.current.pop();
    if (!next || !doc) return;
    past.current.push(doc);
    lastEdit.current = null;
    setDoc(next);
    setDirty(true);
  };

  // ---- build (debounced; only when the tree-relevant part changes) ----------------------------------------------
  const key = useMemo(() => (doc ? ops.buildKey(doc) : ""), [doc]);
  const abort = useRef<AbortController | null>(null);
  useEffect(() => {
    if (!doc) return;
    const timer = window.setTimeout(async () => {
      abort.current?.abort();
      const ac = new AbortController();
      abort.current = ac;
      setStatus("building");
      try {
        const r = await api.build(doc, path, Math.max(lod, 0), ac.signal);
        if (ac.signal.aborted) return;
        if (!r.ok) {
          setErrors(r.errors ?? []);
          setStatus("error");
          return;
        }
        setErrors([]);
        setInfo(r);
        setStatus("ready");
      } catch (e) {
        if ((e as Error).name === "AbortError") return;
        setErrors(e instanceof ApiError && e.errors.length ? e.errors : [{ node: null, message: String((e as Error).message) }]);
        setStatus("error");
      }
    }, 150);
    return () => window.clearTimeout(timer);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [key, lod, path]);

  // ---- impostor preview: baked by the server only while "Impostor" is picked (a bake takes seconds) -------------
  const impAbort = useRef<AbortController | null>(null);
  useEffect(() => {
    if (!doc || lod !== -1) {
      setImp(null);
      return;
    }
    const timer = window.setTimeout(async () => {
      impAbort.current?.abort();
      const ac = new AbortController();
      impAbort.current = ac;
      setBaking(true);
      try {
        const r = await api.impostor(doc, path, ac.signal);
        if (ac.signal.aborted) return;
        if (r.ok) {
          setImp({ meta: r.metadata, colorUrl: api.blobUrl(r.base_color), normalDepthUrl: api.blobUrl(r.normal_depth) });
        } else {
          setErrors(r.errors ?? []);
        }
      } catch (e) {
        if ((e as Error).name !== "AbortError") say(String((e as Error).message));
      } finally {
        if (!ac.signal.aborted) setBaking(false);
      }
    }, 400);
    return () => window.clearTimeout(timer);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [key, lod, path]);

  // ---- files ---------------------------------------------------------------------------------------------------
  const save = async (as = false) => {
    if (!doc) return;
    let p = path;
    if (as || !p) {
      const suggestion = p ?? `projects/${doc.name.toLowerCase().replace(/[^a-z0-9]+/g, "_")}.treegen.json`;
      p = window.prompt(t(lang, "projectPath"), suggestion);
      if (!p) return;
      if (!p.endsWith(".treegen.json")) p += ".treegen.json";
    }
    try {
      const r = await api.save(p, doc);
      setPath(r.path);
      setDirty(false);
      const u = new URL(location.href);
      u.searchParams.set("project", r.path);
      history.replaceState(null, "", u);
      say(`${t(lang, "save")}: ${r.path}`);
      api.projects().then((x) => setProjects(x.projects));
      invalidateFiles();
    } catch (e) {
      const err = e as ApiError;
      if (err.errors?.length) setErrors(err.errors);
      say(err.message);
    }
  };

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      const typing = (e.target as HTMLElement)?.closest?.("input, textarea, select");
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "s") {
        e.preventDefault();
        save(e.shiftKey);
      } else if (!typing && (e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "z") {
        e.preventDefault();
        if (e.shiftKey) redo();
        else undo();
      } else if (!typing && (e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "y") {
        e.preventDefault();
        redo();
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  });

  useEffect(() => {
    const warn = (e: BeforeUnloadEvent) => {
      if (dirty) e.preventDefault();
    };
    window.addEventListener("beforeunload", warn);
    return () => window.removeEventListener("beforeunload", warn);
  }, [dirty]);

  // test hook for scripts/ui_smoke.mjs (read-only view of the state)
  useEffect(() => {
    (window as unknown as { __treegen: unknown }).__treegen = { doc, path, status, info, errors, dirty, lod };
  }, [doc, path, status, info, errors, dirty, lod]);

  if (fatal) return <div className="fatal">TreeGenerator: {fatal}</div>;
  if (!catalog || !doc) return <div className="loading">TreeGenerator…</div>;

  const out = doc.graph.nodes.find((n) => n.type === "tree_output");
  const lodCount = Array.isArray(out?.params.lods) ? (out!.params.lods as number[]).length : 1;
  const lodStats = info?.stats?.lods?.[0];
  const warnings = info?.warnings ?? [];

  const addNode = (type: string, pos?: [number, number]) => {
    const spec = ops.specOf(catalog, type);
    if (!spec) return;
    if (spec.unique && doc.graph.nodes.some((n) => n.type === type)) return say(`${type}: 1`);
    const at = pos ?? centerRef.current?.() ?? [0, 0];
    let newId = "";
    edit((d) => {
      const r = ops.addNode(d, spec, at);
      newId = r.id;
      return r.doc;
    });
    window.setTimeout(() => newId && setSelected(newId), 0);
  };

  return (
    <div className="app">
      <header className="topbar">
        <span className="brand">🌳 TreeGenerator</span>
        <input
          className="docname"
          value={doc.name}
          onChange={(e) => {
            const v = e.target.value;
            edit((d) => ({ ...d, name: v }), "name");
          }}
        />
        <span className={`path${dirty ? " dirty" : ""}`} title={path ?? ""}>
          {path ?? t(lang, "unsaved")}
          {dirty ? " •" : ""}
        </span>
        <select
          className="open"
          value=""
          onFocus={() => api.projects().then((r) => setProjects(r.projects))}
          onChange={(e) => e.target.value && openProject(e.target.value)}
        >
          <option value="">{t(lang, "open")}…</option>
          {projects.map((p) => (
            <option key={p}>{p}</option>
          ))}
        </select>
        <select
          className="new"
          value=""
          onChange={async (e) => {
            const preset = e.target.value;
            if (preset) load((await api.newDoc(preset)).doc, null);
          }}
        >
          <option value="">{t(lang, "new")}…</option>
          {presets.map((p) => (
            <option key={p}>{p}</option>
          ))}
        </select>
        <button onClick={() => save(false)}>{t(lang, "save")}</button>
        <button onClick={() => save(true)}>{t(lang, "saveAs")}</button>
        <button className="primary" onClick={() => setExporting(true)}>
          {t(lang, "export")}
        </button>
        <label className="seed">
          {t(lang, "seed")}
          <input
            type="number"
            value={doc.seed}
            onChange={(e) => {
              const v = Math.max(0, Math.floor(+e.target.value || 0));
              edit((d) => ({ ...d, seed: v }), "seed");
            }}
          />
          <button title={t(lang, "reroll")} onClick={() => edit((d) => ({ ...d, seed: Math.floor(Math.random() * 1e6) }))}>
            🎲
          </button>
        </label>
        <button
          title="treegen export …"
          onClick={() => {
            const cmd = `treegen export ${path ?? "<project>.treegen.json"} -f ${(doc.export?.default_format as string) ?? "glb"} -o out/exports`;
            navigator.clipboard?.writeText(cmd).then(() => say(`${t(lang, "copied")}: ${cmd}`), () => say(cmd));
          }}
        >
          {t(lang, "copyCli")}
        </button>
        <span className="spacer" />
        <button className="lang" onClick={() => setLang(lang === "pt" ? "en" : "pt")}>
          {lang === "pt" ? "EN" : "PT"}
        </button>
      </header>

      <Library catalog={catalog} lang={lang} onAdd={(type) => addNode(type)} />

      <main className="center">
        <ReactFlowProvider>
          <Graph
            doc={doc}
            catalog={catalog}
            lang={lang}
            errors={errors}
            warnings={warnings}
            selected={selected}
            onSelect={setSelected}
            onConnect={(a, b) => edit((d) => ops.connect(d, catalog, a, b))}
            onRemoveNodes={(ids) => {
              edit((d) => ops.removeNodes(d, ids));
              if (selected && ids.includes(selected)) setSelected(null);
            }}
            onRemoveEdges={(ids) => edit((d) => ops.removeEdges(d, ids))}
            onMoved={(moved) => {
              setDoc((d) => (d ? ops.setPositions(d, moved) : d));
              setDirty(true);
            }}
            onDropNode={(type, pos) => addNode(type, pos)}
            onRefused={(why) => say(why)}
            centerRef={centerRef}
          />
        </ReactFlowProvider>
      </main>

      <aside className="right">
        <section className="viewport" data-status={status}>
          <Viewport
            glbUrl={info?.glb ? api.glbUrl(info.glb) : null}
            skeleton={info?.skeleton}
            wireframe={wireframe}
            showSkeleton={showSkeleton}
            channel={channel}
            impostor={lod === -1 ? imp : null}
            impostorOptions={impOpts}
          />
          <div className="vp-bar">
            <span className={`status ${status}`}>
              {status === "building"
                ? t(lang, "building")
                : status === "error"
                  ? t(lang, "errors")
                  : baking
                    ? t(lang, "baking")
                    : t(lang, "ready")}
            </span>
            <select value={lod} onChange={(e) => setLod(+e.target.value)} title="LOD">
              {Array.from({ length: lodCount }, (_, i) => (
                <option key={i} value={i}>
                  LOD{i}
                </option>
              ))}
              <option value={-1}>{t(lang, "impostor")}</option>
            </select>
            {lod === -1 &&
              (["blend", "parallax", "frames", "compare"] as const).map((k) => (
                <label key={k}>
                  <input
                    type="checkbox"
                    data-imp={k}
                    checked={impOpts[k]}
                    onChange={(e) => setImpOpts({ ...impOpts, [k]: e.target.checked })}
                  />
                  {t(lang, ("imp" + k[0].toUpperCase() + k.slice(1)) as "impBlend")}
                </label>
              ))}
            <label>
              <input type="checkbox" checked={wireframe} onChange={(e) => setWireframe(e.target.checked)} />
              {t(lang, "wireframe")}
            </label>
            <label>
              <input type="checkbox" checked={showSkeleton} onChange={(e) => setShowSkeleton(e.target.checked)} />
              {t(lang, "skeleton")}
            </label>
            <select value={channel} onChange={(e) => setChannel(e.target.value)} title={t(lang, "vertexData")}>
              <option value="">{t(lang, "shaded")}</option>
              <option value="r">R · flutter</option>
              <option value="g">G · {t(lang, "phase")}</option>
              <option value="b">B · {t(lang, "bend")}</option>
              <option value="a">A · AO</option>
            </select>
          </div>
          {lod === -1 && imp && (
            <div className="stats impostor-stats" data-bake-ms={imp.meta.bake_ms}>
              {t(lang, "impostor")} {imp.meta.grid}×{imp.meta.grid} · {imp.meta.frame_px} px ·{" "}
              {imp.meta.card_triangles} {t(lang, "triangles")} (card) · {imp.meta.bake_ms} ms
            </div>
          )}
          {info?.stats && (
            <div className="stats" data-triangles={lodStats?.triangles ?? 0}>
              {lodStats?.vertices?.toLocaleString()} {t(lang, "vertices")} · {lodStats?.triangles?.toLocaleString()}{" "}
              {t(lang, "triangles")} · {info.stats.stems} {t(lang, "stems")} · {String(info.stats.leaf_cards ?? 0)}{" "}
              {t(lang, "leaves")} · {info.stats.build_ms} ms
            </div>
          )}
          {(errors.length > 0 || warnings.length > 0) && (
            <div className="issues">
              {errors.map((e, i) => (
                <div key={"e" + i} className="error-line" onClick={() => e.node && setSelected(e.node)}>
                  ✖ {e.node ? <code>{e.node}</code> : null} {e.path ? <code>{e.path}</code> : null} {e.message}
                </div>
              ))}
              {status !== "error" &&
                warnings.map((w, i) => (
                  <div key={"w" + i} className="warn-line" onClick={() => w.node && setSelected(w.node)}>
                    ⚠ {w.node ? <code>{w.node}</code> : null} {w.message}
                  </div>
                ))}
            </div>
          )}
        </section>
        <Inspector
          doc={doc}
          catalog={catalog}
          lang={lang}
          selected={selected}
          project={path}
          errors={errors}
          onParam={(id, name, value) => edit((d) => ops.setParam(d, id, name, value), `${id}.${name}`)}
          onDelete={(id) => {
            edit((d) => ops.removeNodes(d, [id]));
            setSelected(null);
          }}
        />
      </aside>

      {exporting && (
        <ExportDialog doc={doc} path={path} lang={lang} onClose={() => setExporting(false)} />
      )}
      {toast && <div className="toast">{toast}</div>}
    </div>
  );
}

function ExportDialog({ doc, path, lang, onClose }: { doc: TreeDoc; path: string | null; lang: Lang; onClose: () => void }) {
  const [formats, setFormats] = useState<string[]>([(doc.export?.default_format as string) ?? "glb"]);
  const [outDir, setOutDir] = useState("");
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState<{ out_dir: string; files: string[]; warnings: Issue[] } | null>(null);
  const [error, setError] = useState<string | null>(null);
  const run = async () => {
    setBusy(true);
    setError(null);
    try {
      setResult(await api.exportTree(doc, path, formats, outDir));
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  };
  return (
    <div className="modal-back" onClick={onClose}>
      <div className="modal" onClick={(e) => e.stopPropagation()}>
        <h2>{t(lang, "export")}</h2>
        <div className="formats">
          {t(lang, "formats")}:
          {FORMATS.map((f) => (
            <label key={f}>
              <input
                type="checkbox"
                checked={formats.includes(f)}
                onChange={(e) => setFormats(e.target.checked ? [...formats, f] : formats.filter((x) => x !== f))}
              />
              {f}
            </label>
          ))}
        </div>
        <label className="block">
          {t(lang, "folder")}
          <input value={outDir} onChange={(e) => setOutDir(e.target.value)} placeholder="out/exports/…" />
        </label>
        <div className="modal-actions">
          <button className="primary" disabled={busy || !formats.length} onClick={run}>
            {busy ? "…" : t(lang, "export")}
          </button>
          <button onClick={onClose}>{t(lang, "close")}</button>
        </div>
        {error && <p className="error-line">{error}</p>}
        {result && (
          <div className="export-result">
            <h3>
              {t(lang, "exported")} ({result.out_dir})
            </h3>
            <ul>
              {result.files.map((f) => (
                <li key={f}>
                  <code>{f}</code>
                </li>
              ))}
            </ul>
            {result.warnings.map((w, i) => (
              <p key={i} className="warn-line">
                ⚠ {w.message}
              </p>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
