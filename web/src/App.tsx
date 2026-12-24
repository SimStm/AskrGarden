// The application shell: title bar with menus, dockable panels, status bar, dialogs and the document state.
import {
  DndContext,
  DragOverlay,
  KeyboardSensor,
  PointerSensor,
  TouchSensor,
  pointerWithin,
  rectIntersection,
  useSensor,
  useSensors,
  type CollisionDetection,
  type DragEndEvent,
  type DragStartEvent,
} from "@dnd-kit/core";
import { restrictToWindowEdges } from "@dnd-kit/modifiers";
import { sortableKeyboardCoordinates } from "@dnd-kit/sortable";
import { ReactFlowProvider } from "@xyflow/react";
import {
  AlertTriangle,
  Box,
  Boxes,
  Dices,
  Download,
  FileInput,
  FolderOpen,
  Languages,
  LayoutGrid,
  Moon,
  Redo2,
  Save,
  Search,
  History,
  Sparkles,
  SlidersHorizontal,
  Undo2,
  Workflow,
  Shapes,
  MessageSquareHeart,
} from "lucide-react";
import { Bone, ChartLine, Images, Scissors, ListTree, Paintbrush, Palette, TreeDeciduous, Wind } from "lucide-react";
import { PROJECT_EXTS, projectStem } from "./projectFile";
import { useCallback, useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { api, ApiError, GPU_NOTICE, type GpuNotice, type ImportedInfo } from "./api";
import { AboutDialog, ExportDialog, PrefsDialog, ShortcutsDialog } from "./components/Dialogs";
import EngineDialog from "./components/EngineDialog";
import FeedbackDialog from "./components/FeedbackDialog";
import ImportDialog from "./components/ImportDialog";
import Dock, { layoutAfterDrop } from "./components/Dock";
import { invalidateFiles } from "./components/Fields";
import { dirName, isAbsPath, joinDir, pickPath } from "./components/FileDialog";
import { askSaveTree } from "./components/SaveDialog";
import Gallery from "./components/Gallery";
import Graph, { type GraphApi } from "./components/Graph";
import Inspector from "./components/Inspector";
import Library from "./components/Library";
import { MapsPanel, MaterialsPanel, materialsOf } from "./components/MaterialPanels";
import CutoutPanel from "./components/CutoutPanel";
import ScenePanel from "./components/ScenePanel";
import { CommandPalette, MenuBar, Problems, StatusBar, type Command, type Menu, type MenuEntry } from "./components/Shell";
import type { ImpostorView } from "./components/Viewport";
import type { SeasonControl } from "./components/ViewportBar";
import ViewportPanel from "./components/ViewportPanel";
import Welcome from "./components/Welcome";
import BonesPanel from "./components/BonesPanel";
import { ConditionsPanel, GustsPanel, SceneWind } from "./components/WindPanels";
import { conditionOf, windProfile } from "./components/windModel";
import type { StemEvents, StemState } from "./components/viewportStems";
import * as ops from "./docOps";
import { t, type StringKey } from "./i18n";
import { isTexturePack, packParams, toastPackApplied, uploadTexturePack } from "./texpack";
import {
  FIXED_PANELS,
  PRESETS,
  WORKSPACES,
  WORKSPACE_LAYOUT,
  addPanel,
  groupOf,
  isViewport,
  layoutFile,
  loadLayout,
  nextViewportId,
  panelsOf,
  parseLayoutFile,
  removePanel,
  setActive,
  type LayoutDoc,
  type LayoutNode,
  type Workspace,
} from "./layout";
import { defaultViewport, getPrefs, pushRecent, setPrefs, usePrefs, type ViewportCfg } from "./prefs";
import StemPanel from "./components/StemPanel";
import { SUGGESTED, hasSeasons } from "./seasons";
import { changeOf, drawnPath, drawnRow, ownerOf, removeStem, setChange, type EditRow, type StemInfo, type ToolMode } from "./stemEdit";
import type { BuildInfo, Catalog, Issue, TreeDoc } from "./types";
import { IconBtn, confirmBox, promptBox, toast } from "./ui";
import { isImage, uploadTexture } from "./upload";
import { setValidationLang } from "./validation";

type Status = "idle" | "building" | "ready" | "error";
type DialogName = "export" | "import" | "engines" | "feedback" | "prefs" | "shortcuts" | "about" | "palette" | "welcome" | "gallery-projects" | "gallery-examples" | "gallery-templates";

const MAX_VIEWPORTS = 6;
/** the automatic draft is written this long after the last edit (ms) */
const DRAFT_DELAY = 4000;
const NO_ISSUES: Issue[] = [];
const CLIP_KEY = "treegen.clip";
/** half the size of a node as drawn (flow units, any zoom): a dropped node is centred on the pointer with it */
const NODE_HALF: [number, number] = [88, 28];
const QUAD_VIEWS: Record<string, ViewportCfg["view"]> = { "viewport:2": "front", "viewport:3": "right", "viewport:4": "top" };

/** Tabs are found under the pointer only (a body drop is worked out by the dock from the pointer, see Dock.tsx); a
 * keyboard drag has no pointer, so it uses overlap. */
const collision: CollisionDetection = (args) => (args.pointerCoordinates ? pointerWithin(args) : rectIntersection(args));

function readClip(): ops.Clip | null {
  try {
    const c = JSON.parse(localStorage.getItem(CLIP_KEY) ?? "null");
    return c && Array.isArray(c.nodes) ? (c as ops.Clip) : null;
  } catch {
    return null;
  }
}

export default function App() {
  const prefs = usePrefs();
  const lang = prefs.lang;
  const T = (k: StringKey) => t(lang, k);

  const [catalog, setCatalog] = useState<Catalog | null>(null);
  const [server, setServer] = useState({ version: "", root: "", library: "" });
  const [doc, setDoc] = useState<TreeDoc | null>(null);
  const [path, setPath] = useState<string | null>(null);
  /** the open file is one of the app's examples: "Save" asks where to keep the user's own copy */
  const [example, setExample] = useState(false);
  const [dirty, setDirty] = useState(false);
  const [selection, setSelection] = useState<string[]>([]);
  const [selectRequest, setSelectRequest] = useState<{ ids: string[]; n: number }>({ ids: [], n: 0 });
  const [builds, setBuilds] = useState<Record<number, BuildInfo>>({});
  const [status, setStatus] = useState<Status>("idle");
  const [errors, setErrors] = useState<Issue[]>([]);
  const [imp, setImp] = useState<ImpostorView | null>(null);
  const [baking, setBaking] = useState(false);
  const [busyText, setBusyText] = useState<string | null>(null);
  const [dialog, setDialog] = useState<DialogName | null>(null);
  const [fatal, setFatal] = useState<string | null>(null);
  const [layout, setLayoutState] = useState<LayoutNode>(() => loadLayout(getPrefs().layouts[getPrefs().workspace], getPrefs().workspace));
  const [maximized, setMaximized] = useState<string | null>(null);
  /** editing branches in the 3D view: the tool, the chosen stem, and the stems of the tree with the document they are from */
  const [tool, setTool] = useState<ToolMode>("rules");
  const [bone, setBone] = useState<number | null>(null);
  const [stemPath, setStemPath] = useState<string | null>(null);
  const [stemList, setStemList] = useState<{ stems: StemInfo[]; doc: TreeDoc | null }>({ stems: [], doc: null });
  const [toolLeaves, setToolLeaves] = useState(false);
  const [clip, setClip] = useState<ops.Clip | null>(readClip);
  const [drag, setDrag] = useState<{ type: string; label: string } | null>(null);
  /** the dock layouts saved in the library folder (`<library>/layouts/*.json`), valid ones only */
  const [savedLayouts, setSavedLayouts] = useState<{ name: string; doc: LayoutDoc }[]>([]);
  /** the pointer's last real position (client px) while a library node is dragged */
  const pointer = useRef<[number, number] | null>(null);

  const graphApi = useRef<GraphApi | null>(null);
  const past = useRef<TreeDoc[]>([]);
  const future = useRef<TreeDoc[]>([]);
  const lastEdit = useRef<{ key: string; at: number } | null>(null);
  const docRef = useRef<TreeDoc | null>(null);
  docRef.current = doc;

  const setLayout = useCallback((l: LayoutNode) => {
    setLayoutState(l);
    setPrefs((p) => ({ layouts: { ...p.layouts, [p.workspace]: l } }));
  }, []);
  const workspace = prefs.workspace;
  /** one more for every tree opened: the previews frame it */
  const [opened, setOpened] = useState(0);
  const setWorkspace = (w: Workspace) => {
    if (w === getPrefs().workspace) return;
    setMaximized(null);
    if (w !== "model") setTool("rules");
    setPrefs({ workspace: w });
    setLayoutState(loadLayout(getPrefs().layouts[w], w));
    const d = docRef.current;
    if (w !== "materials" || !d) return;
    // the maps and the properties are about a material: have one chosen
    const mats = materialsOf(d);
    const cut = mats.find((m) => m.params.alpha_mode === "mask"); // leaves first: they have a cutout to look at
    if (mats.length && !mats.some((m) => selection.includes(m.id))) select([(cut ?? mats[0]).id]);
  };

  // ---- look: theme, accent, density, language ---------------------------------------------------------------------
  useEffect(() => {
    const media = window.matchMedia("(prefers-color-scheme: light)");
    const apply = () => {
      const root = document.documentElement;
      root.dataset.theme = prefs.theme === "system" ? (media.matches ? "light" : "dark") : prefs.theme;
      root.dataset.accent = prefs.accent;
      root.dataset.density = prefs.density;
      root.lang = lang === "pt" ? "pt-BR" : "en";
    };
    apply();
    media.addEventListener("change", apply);
    return () => media.removeEventListener("change", apply);
  }, [prefs.theme, prefs.accent, prefs.density, lang]);
  useEffect(() => setValidationLang(lang), [lang]);

  // ---- load ----------------------------------------------------------------------------------------------------------
  const importedNotice = (imp: ImportedInfo) => {
    const r = imp.report;
    const g = r.generators?.length ?? 0;
    const s = r.skipped?.length ?? 0;
    const w = r.warnings?.length ?? 0;
    return `${T("speedtreeOpened")}: ${g} ${T("speedtreeMapped")}, ${s} ${T("speedtreeSkipped")}${w ? `, ${w} ${T("speedtreeWarnings")}` : ""}`;
  };
  const toastImported = (imp?: ImportedInfo) => {
    if (imp?.kind === "speedtree") toast(importedNotice(imp), "info");
  };

  const load = (d: TreeDoc, p: string | null, isExample = false) => {
    setExample(isExample);
    past.current = [];
    future.current = [];
    lastEdit.current = null;
    docRef.current = d;
    setDoc(d);
    setPath(p);
    setDirty(false);
    setSelection([]);
    setBuilds({});
    setErrors([]);
    setTool("rules");
    setStemPath(null);
    setStemList({ stems: [], doc: null });
    setOpened((n) => n + 1);
    const u = new URL(location.href);
    if (p) u.searchParams.set("project", p);
    else u.searchParams.delete("project");
    history.replaceState(null, "", u);
    if (p) pushRecent(p);
    invalidateFiles();
    window.setTimeout(() => graphApi.current?.fit(), 120); // another tree: frame its nodes
  };

  // Presence: the desktop program (askrgarden) stops its server once no window has sent a heartbeat for a while, or
  // shortly after the last window says goodbye (treegen/server.py, Presence). A plain `askrgarden-cli serve` ignores both.
  useEffect(() => {
    const beat = () => void fetch("/api/heartbeat", { method: "POST" }).catch(() => {});
    const bye = () => navigator.sendBeacon?.("/api/bye");
    beat();
    const timer = window.setInterval(beat, 15000);
    window.addEventListener("pagehide", bye);
    return () => {
      window.clearInterval(timer);
      window.removeEventListener("pagehide", bye);
    };
  }, []);

  // No graphics card to draw impostors with: the server already went back to the cores and saved it; say so once.
  const gpuAsked = useRef(false);
  useEffect(() => {
    const onNotice = (e: Event) => {
      if (gpuAsked.current) return;
      gpuAsked.current = true;
      const { kind, reason } = (e as CustomEvent<GpuNotice>).detail;
      const L = getPrefs().lang;
      void confirmBox({
        title: t(L, kind === "missing" ? "gpuMissingTitle" : "gpuFailedTitle"),
        message: `${t(L, kind === "missing" ? "gpuMissing" : "gpuFailed")} (${reason})`,
        ok: t(L, "gpuOpenPrefs"),
        cancel: t(L, "gpuUnderstood"), // closing with X or Esc is this one
      }).then((open) => {
        gpuAsked.current = false;
        void api.gpuNoticeRead().catch(() => {});
        if (open) setDialog("prefs");
      });
    };
    window.addEventListener(GPU_NOTICE, onNotice);
    return () => window.removeEventListener(GPU_NOTICE, onNotice);
  }, []);

  useEffect(() => {
    (async () => {
      try {
        const [cat, pre] = await Promise.all([api.nodes(), api.presets()]);
        setCatalog(cat);
        setServer({ version: pre.version, root: pre.root, library: pre.library });
        const want = new URLSearchParams(location.search).get("project");
        if (want) {
          try {
            const r = await api.open(want);
            load(r.doc, r.path, !!r.example);
            toastImported(r.imported);
            return;
          } catch (e) {
            toast(String((e as Error).message), "error");
          }
        }
        load((await api.newDoc(pre.presets.includes("broadleaf") ? "broadleaf" : pre.presets[0])).doc, null);
        if (getPrefs().welcome) setDialog("welcome");
      } catch (e) {
        setFatal(String(e));
      }
    })();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  /** true when it is fine to replace the current document */
  const guard = async () => {
    if (!dirty || !getPrefs().confirmUnsaved) return true;
    return confirmBox({ title: T("unsavedTitle"), message: T("unsavedMessage"), ok: T("discard"), cancel: T("cancel"), danger: true });
  };

  const openProject = async (p: string) => {
    if (!(await guard())) return;
    try {
      const r = await api.open(p);
      load(r.doc, r.path, !!r.example);
      toastImported(r.imported);
      setDialog(null);
    } catch (e) {
      toast(String((e as Error).message), "error");
      setPrefs((x) => ({ recent: x.recent.filter((r) => r !== p) }));
    }
  };

  const newProject = async (preset: string) => {
    if (!(await guard())) return;
    try {
      load((await api.newDoc(preset)).doc, null);
      setDialog(null);
    } catch (e) {
      toast(String((e as Error).message), "error");
    }
  };

  /** Bring back the automatic draft (treegen/draft.py): the tree as it was a few seconds after the last edit. */
  const recoverDraft = async () => {
    if (!(await guard())) return;
    try {
      const d = await api.draft(true);
      if (!d.exists || !d.doc) return toast(T("noDraft"), "info");
      load(d.doc, d.path ?? null, !!d.example);
      setDirty(true); // it was never saved
      setDialog(null);
      toast(d.name || T("unsaved"), "ok", { title: T("draftRecovered"), detail: d.path ?? undefined });
    } catch (e) {
      toast(String((e as Error).message), "error");
    }
  };

  // ---- edits with undo -----------------------------------------------------------------------------------------------
  /** Apply an edit. Edits with the same `key` within 800 ms merge into one undo step (typing, dragging a slider). */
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
    const d = docRef.current;
    if (!prev || !d) return;
    future.current.push(d);
    lastEdit.current = null;
    docRef.current = prev;
    setDoc(prev);
    setDirty(true);
  };
  const redo = () => {
    const next = future.current.pop();
    const d = docRef.current;
    if (!next || !d) return;
    past.current.push(d);
    lastEdit.current = null;
    docRef.current = next;
    setDoc(next);
    setDirty(true);
  };

  const select = (ids: string[]) => {
    setSelection(ids);
    setSelectRequest((r) => ({ ids, n: r.n + 1 }));
  };

  // ---- viewports -----------------------------------------------------------------------------------------------------
  const panels = useMemo(() => panelsOf(layout), [layout]);
  const viewports = useMemo(() => panels.filter(isViewport), [panels]);
  const cfgOf = (id: string): ViewportCfg => prefs.viewports[id] ?? defaultViewport();
  const lods = useMemo(() => {
    const set = new Set<number>(viewports.map((v) => Math.max((prefs.viewports[v] ?? defaultViewport()).lod, 0)));
    if (!set.size) set.add(0); // statistics and errors still need one build
    return [...set].sort((a, b) => a - b);
  }, [viewports, prefs.viewports]);
  const wantsImpostor = viewports.some((v) => (prefs.viewports[v] ?? defaultViewport()).lod === -1);

  // ---- build (debounced; only when the tree-relevant part changes), one build per LOD a preview shows -------------
  // Two phases: while editing an already-built tree a fast low-detail draft appears first, then the full build
  // replaces it once the user pauses. Superseded requests are aborted; the server cancels its previous build too.
  const key = useMemo(() => (doc ? ops.buildKey(doc) : ""), [doc]);
  const draftAbort = useRef<AbortController | null>(null);
  const fullAbort = useRef<AbortController | null>(null);
  const built = useRef<{ key: string; path: string; lods: Record<number, BuildInfo> }>({ key: "", path: "", lods: {} });
  const lastFullMs = useRef(0);
  const lodsKey = lods.join(",");
  useEffect(() => {
    if (!doc) return;
    const id = `${key}|${path ?? ""}`;
    const have = built.current.key === id ? built.current.lods : {};
    const missing = lods.filter((l) => !have[l]);
    if (!missing.length) {
      // an undone/reverted edit (or a new preview LOD already built): nothing to wait for, drop any draft view
      if (built.current.key === id) {
        setBuilds({ ...built.current.lods });
        setErrors([]);
        setStatus("ready");
      }
      return;
    }
    setStatus("building");
    const prev = built.current;
    // draft only on an edit to an already-built tree of this project, and only when the full build is not instant
    const useDraft = prefs.livePreview && !!prev.key && prev.key !== id && prev.path === (path ?? "") && lastFullMs.current >= 60;
    let draftTimer = 0;
    const runDraft = async () => {
      const ac = new AbortController();
      draftAbort.current = ac;
      try {
        for (const l of missing) {
          const r = await api.build(doc, path, l, ac.signal, { draft: true });
          if (ac.signal.aborted || docRef.current !== doc) return;
          if (!r.ok || r.cancelled) return;
          // never replace a full build of the current key, and never write to `built`
          if (built.current.key === id && built.current.lods[l]) continue;
          setBuilds((p) => ({ ...p, [l]: { ...r, draft: true } }));
        }
      } catch {
        /* the draft is best-effort: the full build reports errors */
      }
    };
    const runFull = async () => {
      draftAbort.current?.abort();
      const ac = new AbortController();
      fullAbort.current = ac;
      const out: Record<number, BuildInfo> = { ...have };
      let lastMs = 0;
      try {
        for (const l of missing) {
          const r = await api.build(doc, path, l, ac.signal);
          if (ac.signal.aborted || r.cancelled) return;
          if (!r.ok) {
            setErrors(r.errors ?? []);
            setStatus("error");
            return;
          }
          out[l] = r;
          lastMs = r.server_ms ?? r.stats?.build_ms ?? 0;
          built.current = { key: id, path: path ?? "", lods: { ...out } };
          setBuilds({ ...out });
        }
        lastFullMs.current = lastMs;
        setErrors([]);
        setStatus("ready");
      } catch (e) {
        if ((e as Error).name === "AbortError") return;
        setErrors(e instanceof ApiError && e.errors.length ? e.errors : [{ node: null, message: String((e as Error).message) }]);
        setStatus("error");
      }
    };
    if (useDraft) draftTimer = window.setTimeout(() => void runDraft(), Math.min(40, prefs.rebuildDelay));
    const fullTimer = window.setTimeout(() => void runFull(), built.current.key === id ? 0 : prefs.rebuildDelay);
    return () => {
      window.clearTimeout(draftTimer);
      window.clearTimeout(fullTimer);
      draftAbort.current?.abort();
      fullAbort.current?.abort();
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [key, lodsKey, path]);

  // ---- editing branches by hand (stemEdit.ts, viewportStems.ts) ------------------------------------------------------
  const editing = tool !== "rules";
  useEffect(() => {
    if (!doc || !editing || stemList.doc === doc) return;
    const ac = new AbortController();
    const timer = window.setTimeout(
      () =>
        void api.stems(doc, path, ac.signal).then(
          (r) => r.ok && r.stems && !ac.signal.aborted && setStemList({ stems: r.stems, doc }),
          () => {}, // the build reports what is wrong with the document
        ),
      stemList.doc ? 80 : 0,
    );
    return () => {
      window.clearTimeout(timer);
      ac.abort();
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [key, path, editing]);
  const rowsOf = (d: TreeDoc | null, node: string | undefined): EditRow[] => (d?.graph.nodes.find((n) => n.id === node)?.params.edits as EditRow[] | undefined) ?? [];
  const takesEdits = (node: string | undefined) => {
    const n = doc?.graph.nodes.find((x) => x.id === node);
    return !!n && !!catalog && !!ops.specOf(catalog, n.type)?.params.some((p) => p.name === "edits");
  };
  const stem = stemPath ? stemList.stems.find((s) => s.path === stemPath) : undefined;
  const editStem = (fn: (rows: EditRow[]) => EditRow[], key?: string) => {
    if (!stem) return;
    if (!takesEdits(stem.node)) return toast(T("stemFixed"), "info");
    edit((d) => ops.setParam(d, stem.node, "edits", fn(rowsOf(d, stem.node))), key && `${stem.path}.${key}`);
  };
  const dropStem = () => {
    if (!stem) return;
    editStem((rows) => removeStem(rows, stem.path));
    if (stem.drawn) setStemPath(null);
  };
  const bendOf = (d: TreeDoc | null) => (stem ? changeOf(rowsOf(d, stem.node), stem.path).bend : undefined);
  const bend = bendOf(doc);
  const builtBend = bendOf(stemList.doc);
  const stemState = useMemo<StemState>(
    () => ({ tool, stems: stemList.stems, stem: stemPath, bend, built: JSON.stringify(bend) === JSON.stringify(builtBend) ? bend : builtBend, leaves: toolLeaves }),
    [tool, stemList, stemPath, bend, builtBend, toolLeaves],
  );
  const stemEvents: StemEvents = {
    onPick: setStemPath,
    onBend: (_, next) => editStem((rows) => setChange(rows, stemPath!, { bend: next })),
    onDraw: (on, at, line) => {
      if (!doc) return;
      const node = ownerOf(stemList.stems, stemList.stems.findIndex((s) => s.path === on), doc.graph.nodes.filter((n) => takesEdits(n.id)), selection[0]);
      if (!node) return toast(T("drawNoNode"), "error");
      const row = drawnRow(rowsOf(doc, node), on, at, line);
      if (!row) return;
      edit((d) => ops.setParam(d, node, "edits", [...rowsOf(d, node), row]));
      setStemPath(drawnPath(on, node, row));
    },
  };
  const editTotal = doc ? doc.graph.nodes.reduce((sum, n) => sum + (Array.isArray(n.params.edits) ? n.params.edits.length : 0), 0) : 0;
  const clearEdits = () => {
    edit((d) => d.graph.nodes.filter((n) => Array.isArray(n.params.edits) && n.params.edits.length).reduce((acc, n) => ops.setParam(acc, n.id, "edits", []), d));
    setStemPath(null);
  };
  const stemKeys = useRef({ editing, stem, dropStem });
  stemKeys.current = { editing, stem, dropStem };
  useEffect(() => {
    // before the graph's own Delete, which would take the selected nodes away
    const onKey = (e: KeyboardEvent) => {
      const { editing, stem, dropStem } = stemKeys.current;
      const el = e.target as HTMLElement | null;
      if (!editing || el?.closest?.("input, textarea, select, [contenteditable=true], .react-flow, [role=dialog], [role=menu]")) return;
      if (e.key === "Escape") {
        if (stem) setStemPath(null);
        else setTool("rules");
      } else if (stem && (e.key === "Delete" || e.key === "Backspace")) dropStem();
      else return;
      e.preventDefault();
      e.stopImmediatePropagation();
    };
    window.addEventListener("keydown", onKey, true);
    return () => window.removeEventListener("keydown", onKey, true);
  }, []);

  // ---- impostor: baked by the server only while a preview shows it (a bake takes seconds) -------------------------
  // The server keeps each bake on disk: an edit only marks the shown impostor as stale, and "Bake impostor" in the
  // preview bakes again (a tree with no bake yet is baked once).
  const impAbort = useRef<AbortController | null>(null);
  const loadImpostor = async (bake: boolean) => {
    const d = docRef.current;
    if (!d) return;
    impAbort.current?.abort();
    const ac = new AbortController();
    impAbort.current = ac;
    setBaking(true);
    try {
      const r = await api.impostor(d, path, bake, ac.signal);
      if (ac.signal.aborted) return;
      if (r.ok) {
        const next = { meta: r.metadata, colorUrl: api.blobUrl(r.base_color), normalDepthUrl: api.blobUrl(r.normal_depth), stale: !!r.stale };
        // the same atlases again (only the stale mark changed): keep the object, so the preview does not reload them
        setImp((old) => (old && old.colorUrl === next.colorUrl && old.normalDepthUrl === next.normalDepthUrl && old.stale === next.stale ? old : next));
      } else setErrors(r.errors ?? []);
    } catch (e) {
      if ((e as Error).name !== "AbortError") toast(String((e as Error).message), "error");
    } finally {
      if (!ac.signal.aborted) setBaking(false);
    }
  };
  useEffect(() => {
    if (!doc || !wantsImpostor) {
      setImp(null);
      return;
    }
    const timer = window.setTimeout(() => void loadImpostor(false), 400);
    return () => window.clearTimeout(timer);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [key, wantsImpostor, path]);

  // ---- files ---------------------------------------------------------------------------------------------------------
  const save = async (as = false, quiet = false) => {
    const d = docRef.current;
    if (!d) return;
    let p = path;
    if (as || !p || example) {
      // a new tree and an example go to the user's folder (the dialog opens there); "save as" starts beside the file
      const own = p && !example ? p.replace(/\\/g, "/") : null;
      const slug = d.name.toLowerCase().replace(/[^a-z0-9]+/g, "_").replace(/^_+|_+$/g, "") || "tree";
      const appRoot = server.root.replace(/\\/g, "/");
      // the Save dialog files it in the library (kind, category); "Other folder…" opens the free file dialog
      p = await askSaveTree({
        title: own ? T("saveAs") : T("saveTree"),
        doc: d,
        name: own ? projectStem(own.split("/").pop()!) : slug,
        own: own ? (isAbsPath(own) ? own : joinDir(appRoot, own)) : null,
        otherDir: own ? (isAbsPath(own) ? dirName(own) : dirName(own) ? joinDir(appRoot, dirName(own)) : appRoot) : "",
      });
      if (!p) return;
    }
    if (!quiet) setBusyText(T("saving"));
    try {
      const r = await api.save(p, d, path);
      setPath(r.path);
      setExample(false);
      if (docRef.current === d) {
        if (r.doc) {
          // saved into another folder: the server rewrote the relative texture paths
          docRef.current = r.doc;
          setDoc(r.doc);
        }
        setDirty(false);
        void api.clearDraft().catch(() => {});
      }
      const u = new URL(location.href);
      u.searchParams.set("project", r.path);
      history.replaceState(null, "", u);
      pushRecent(r.path);
      if (!quiet) toast(`${d.name}${r.copied?.length ? ` (${r.copied.length} ${T("texturesCopied")})` : ""}`, "ok", { title: T("saved"), detail: r.path });
      invalidateFiles();
    } catch (e) {
      const err = e as ApiError;
      if (err.errors?.length) setErrors(err.errors);
      toast(err.message, "error");
    } finally {
      if (!quiet) setBusyText(null);
    }
  };

  // autosave: a little after the last change, only for a project that already has a file
  useEffect(() => {
    if (!prefs.autosave || !dirty || !path || example) return;
    const timer = window.setTimeout(() => save(false, true), 1200);
    return () => window.clearTimeout(timer);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [doc, dirty, path, example, prefs.autosave]);

  // draft: every unsaved change is kept apart from the project, so a crash or a closed window loses a few seconds at most
  useEffect(() => {
    if (!dirty || !doc) return;
    const timer = window.setTimeout(() => void api.saveDraft(doc, path, example).catch(() => {}), DRAFT_DELAY);
    return () => window.clearTimeout(timer);
  }, [doc, dirty, path, example]);

  useEffect(() => {
    const warn = (e: BeforeUnloadEvent) => {
      if (dirty) e.preventDefault();
    };
    window.addEventListener("beforeunload", warn);
    return () => window.removeEventListener("beforeunload", warn);
  }, [dirty]);

  // ---- graph actions -------------------------------------------------------------------------------------------------
  const addNode = (type: string, pos?: [number, number]) => {
    if (!catalog || !docRef.current) return;
    const spec = ops.specOf(catalog, type);
    if (!spec) return;
    if (spec.unique && docRef.current.graph.nodes.some((n) => n.type === type)) return toast(`${type}: 1`, "info");
    const at = pos ?? graphApi.current?.center() ?? [0, 0];
    let newId = "";
    edit((d) => {
      const r = ops.addNode(d, spec, at);
      newId = r.id;
      return r.doc;
    });
    window.setTimeout(() => newId && select([newId]), 0);
  };

  const removeNodes = (ids: string[]) => {
    if (!ids.length) return;
    edit((d) => ops.removeNodes(d, ids));
    setSelection((s) => s.filter((x) => !ids.includes(x)));
  };

  const copy = (ids: string[]) => {
    const d = docRef.current;
    if (!d || !ids.length) return;
    const c = ops.extractClip(d, ids);
    setClip(c);
    try {
      localStorage.setItem(CLIP_KEY, JSON.stringify(c));
    } catch {
      /* the clipboard still works for this session */
    }
    toast(`${T("copy")}: ${ids.length}`, "info");
  };

  const paste = (c: ops.Clip | null, at?: [number, number]) => {
    if (!c || !catalog) return;
    let ids: string[] = [];
    edit((d) => {
      const r = ops.pasteClip(d, catalog, c, at);
      ids = r.ids;
      return r.doc;
    });
    window.setTimeout(() => ids.length && select(ids), 0);
  };

  const duplicate = (ids: string[]) => {
    const d = docRef.current;
    if (d && ids.length) paste(ops.extractClip(d, ids));
  };

  const reroll = (id: string) =>
    edit((d) => {
      const n = d.graph.nodes.find((x) => x.id === id);
      return n ? ops.setParam(d, id, "seed_offset", ((n.params.seed_offset as number) ?? 0) + 1) : d;
    });

  /** A picture dropped on a material node becomes its base colour texture. */
  const dropFile = async (file: File, nodeId: string | null) => {
    const d = docRef.current;
    if (!d || !catalog) return;
    if (isTexturePack(file)) {
      const mat = d.graph.nodes.find((n) => n.id === nodeId && n.type === "pbr_material");
      if (!mat) return toast(T("dropOnMaterialPack"), "info");
      setBusyText(T("uploading"));
      try {
        const pack = await uploadTexturePack(file, path);
        if (!pack) return;
        edit((x) => Object.entries(packParams(pack)).reduce((acc, [k, v]) => ops.setParam(acc, mat.id, k, v), x));
        toastPackApplied(prefs.lang, mat.id, pack);
        select([mat.id]);
      } finally {
        setBusyText(null);
      }
      return;
    }
    if (!isImage(file)) return toast(T("notAnImage"), "error");
    const node = d.graph.nodes.find((n) => n.id === nodeId);
    const slot = node && ops.specOf(catalog, node.type)?.params.find((p) => p.kind === "texture");
    if (!node || !slot) return toast(T("dropOnMaterial"), "info");
    setBusyText(T("uploading"));
    try {
      const rel = await uploadTexture(file, file.name, path);
      const old = node.params[slot.name];
      edit((x) => ops.setParam(x, node.id, slot.name, { ...(old && typeof old === "object" ? old : {}), path: rel }));
      invalidateFiles();
      toast(`${T("textureSet")} ${node.id}`, "ok");
      select([node.id]);
    } catch (e) {
      toast(String((e as Error).message), "error");
    } finally {
      setBusyText(null);
    }
  };

  // ---- panels --------------------------------------------------------------------------------------------------------
  const showPanel = (panel: string) => {
    setMaximized(null);
    setLayout(addPanel(layout, panel));
  };
  const closePanel = (panel: string) => {
    const next = removePanel(layout, panel);
    if (!next) return; // the last panel stays
    if (maximized === panel) setMaximized(null);
    setLayout(next);
  };
  const togglePanel = (panel: string) => (panels.includes(panel) ? closePanel(panel) : showPanel(panel));
  const addViewport = () => {
    if (viewports.length >= MAX_VIEWPORTS) return toast(T("maxViewports"), "info");
    const id = nextViewportId(layout);
    // a new preview starts as a copy of the last one, so "same tree, another angle" is one click away
    const last = viewports[viewports.length - 1];
    setPrefs((p) => ({ viewports: { ...p.viewports, [id]: { ...(last ? (p.viewports[last] ?? defaultViewport()) : defaultViewport()) } } }));
    showPanel(id);
  };
  const resetLayout = () => {
    setMaximized(null);
    setLayout(WORKSPACE_LAYOUT[workspace]());
  };
  /** the settings of every preview at once (the wind workspace) */
  const patchViews = (patch: Partial<ViewportCfg>) =>
    setPrefs((p) => ({ viewports: { ...p.viewports, ...Object.fromEntries(viewports.map((v) => [v, { ...(p.viewports[v] ?? defaultViewport()), ...patch }])) } }));
  const applyPreset = (name: string) => {
    setMaximized(null);
    if (name === "quad") {
      setPrefs((p) => {
        const v = { ...p.viewports };
        for (const [id, view] of Object.entries(QUAD_VIEWS)) v[id] = { ...(v[id] ?? defaultViewport()), view };
        return { viewports: v };
      });
    }
    setLayout(PRESETS[name]());
  };

  // ---- saved layouts (<library>/layouts/<name>.json; format in layout.ts) ----------------------------------------------
  const refreshLayouts = useCallback(async () => {
    try {
      const r = await api.layouts();
      setSavedLayouts(
        r.layouts.flatMap((x) => {
          const p = parseLayoutFile(x.data);
          return p.ok ? [{ name: x.name, doc: p.doc }] : [];
        }),
      );
    } catch {
      /* no server yet: no saved layouts */
    }
  }, []);
  useEffect(() => {
    void refreshLayouts();
  }, [refreshLayouts]);
  const applyLayoutDoc = (d: LayoutDoc) => {
    setMaximized(null);
    if (Object.keys(d.viewports).length) {
      setPrefs((p) => {
        const v = { ...p.viewports };
        for (const [id, raw] of Object.entries(d.viewports)) {
          try {
            v[id] = defaultViewport(raw as Partial<ViewportCfg>);
          } catch {
            /* a broken preview setting keeps the current one */
          }
        }
        return { viewports: v };
      });
    }
    setLayout(d.layout);
  };
  const storeLayout = async (name: string, tree: LayoutNode, viewports: Record<string, unknown>) => {
    try {
      if (
        savedLayouts.some((l) => l.name.toLowerCase() === name.toLowerCase()) &&
        !(await confirmBox({ title: T("saveLayoutAs"), message: T("layoutReplace"), ok: T("save"), cancel: T("cancel") }))
      )
        return;
      const r = await api.saveLayout(name, layoutFile(name, tree, viewports));
      toast(`${T("layoutSaved")}: ${r.name}`, "ok");
      await refreshLayouts();
    } catch (e) {
      toast(String((e as Error).message), "error");
    }
  };
  const saveLayoutAs = async () => {
    const name = await promptBox({ title: T("saveLayoutAs"), message: T("layoutName"), value: "", ok: T("save"), cancel: T("cancel") });
    if (name?.trim()) await storeLayout(name.trim(), layout, prefs.viewports);
  };
  const importLayout = () => {
    const input = document.createElement("input");
    input.type = "file";
    input.accept = ".json,application/json";
    input.onchange = async () => {
      const f = input.files?.[0];
      if (!f) return;
      let raw: unknown;
      try {
        if (f.size > 1_000_000) throw new Error("too large");
        raw = JSON.parse(await f.text());
      } catch {
        return toast(T("layoutBadJson"), "error");
      }
      const r = parseLayoutFile(raw);
      if (!r.ok) return toast(T(r.error === "version" ? "layoutBadVersion" : r.error === "layout" ? "layoutBadLayout" : "layoutBadFormat"), "error");
      applyLayoutDoc(r.doc);
      await storeLayout(r.doc.name, r.doc.layout, r.doc.viewports);
    };
    input.click();
  };
  const exportLayout = () => {
    const url = URL.createObjectURL(new Blob([JSON.stringify(layoutFile("Layout", layout, prefs.viewports), null, 2) + "\n"], { type: "application/json" }));
    const a = document.createElement("a");
    a.href = url;
    a.download = "askrgarden.layout.json";
    a.click();
    window.setTimeout(() => URL.revokeObjectURL(url), 1000);
  };
  const renameLayout = async (name: string) => {
    const to = await promptBox({ title: T("renameLayout"), message: T("layoutName"), value: name, ok: T("ok"), cancel: T("cancel") });
    if (!to?.trim() || to.trim() === name) return;
    try {
      await api.renameLayout(name, to.trim());
      toast(T("layoutRenamed"), "ok");
      await refreshLayouts();
    } catch (e) {
      toast(String((e as Error).message), "error");
    }
  };
  const deleteLayout = async (name: string) => {
    if (!(await confirmBox({ title: `${T("deleteLayout")}: ${name}`, message: T("layoutDeleteAsk"), ok: T("delete"), cancel: T("cancel"), danger: true }))) return;
    try {
      await api.deleteLayout(name);
      toast(T("layoutDeleted"), "ok");
      await refreshLayouts();
    } catch (e) {
      toast(String((e as Error).message), "error");
    }
  };

  const sensors = useSensors(
    useSensor(PointerSensor, { activationConstraint: { distance: 6 } }),
    useSensor(TouchSensor, { activationConstraint: { delay: 180, tolerance: 8 } }),
    useSensor(KeyboardSensor, { coordinateGetter: sortableKeyboardCoordinates }),
  );

  const panelTitle = (panel: string) =>
    isViewport(panel) ? `${T("panel_viewport")}${viewports.length > 1 ? " " + panel.split(":")[1] : ""}` : T(`panel_${panel}` as StringKey);

  const onDragStart = (e: DragStartEvent) => {
    const d = e.active.data.current as { type?: string; panel?: string; label?: string } | undefined;
    if (d?.type === "tab" && d.panel) setDrag({ type: "tab", label: panelTitle(d.panel) });
    else if (d?.type === "lib-node") setDrag({ type: "lib-node", label: d.label ?? "" });
  };
  const onDragEnd = (e: DragEndEvent) => {
    setDrag(null);
    const d = e.active.data.current as { type?: string; nodeType?: string } | undefined;
    if (d?.type === "tab") {
      const next = layoutAfterDrop(layout, e);
      if (next) setLayout(next);
      return;
    }
    if (d?.type === "lib-node" && d.nodeType && graphApi.current) {
      // The pointer's real position, tracked by the pointermove listener below. `e.delta` is not used: dnd-kit adds the
      // scroll its auto-scroll did to the library list (and any ancestor) to it, which moved the drop away from the
      // pointer. A keyboard drag has no pointer: the dragged item's centre is used.
      const r = e.active.rect.current.translated;
      const [x, y] = pointer.current ?? (r ? [r.left + r.width / 2, r.top + r.height / 2] : [-1, -1]);
      if (graphApi.current.contains(x, y)) {
        const [fx, fy] = graphApi.current.screenToFlow(x, y);
        addNode(d.nodeType, [fx - NODE_HALF[0], fy - NODE_HALF[1]]); // the node's centre (about 176 x 56 px) under the pointer
      }
    }
  };
  useEffect(() => {
    const move = (e: PointerEvent) => (pointer.current = [e.clientX, e.clientY]);
    window.addEventListener("pointermove", move, true);
    window.addEventListener("pointerdown", move, true);
    return () => {
      window.removeEventListener("pointermove", move, true);
      window.removeEventListener("pointerdown", move, true);
    };
  }, []);

  // ---- commands (menus, palette, shortcuts) ------------------------------------------------------------------------
  const toggleTheme = () => setPrefs({ theme: document.documentElement.dataset.theme === "light" ? "dark" : "light" });
  const copyCli = () => {
    const cmd = `askrgarden-cli export "${path ?? "<project>.askrgarden"}" -f ${(doc?.export?.default_format as string) ?? "glb"} -o exports`;
    navigator.clipboard?.writeText(cmd).then(
      () => toast(`${T("copied")}: ${cmd}`, "ok"),
      () => toast(cmd, "info"),
    );
  };
  const G = { file: T("menuFile"), edit: T("menuEdit"), view: T("menuView"), help: T("menuHelp") };
  const c: Record<string, Command> = {
    new: { id: "new", group: G.file, label: T("newFromTemplate"), icon: <Shapes size={14} />, run: () => setDialog("gallery-templates") },
    open: { id: "open", group: G.file, label: T("openProject"), shortcut: "Ctrl+O", icon: <FolderOpen size={14} />, run: () => setDialog("gallery-projects") },
    openFile: {
      id: "openFile",
      group: G.file,
      label: T("openFromComputer") + "…",
      shortcut: "Ctrl+Shift+O",
      run: async () => {
        const p = await pickPath({ mode: "open", native: true, title: T("openFromComputer"), ext: PROJECT_EXTS });
        if (p) void openProject(p);
      },
    },
    welcome: { id: "welcome", group: G.file, label: T("welcomeTitle") + "…", icon: <Sparkles size={14} />, run: () => setDialog("welcome") },
    recoverDraft: { id: "recoverDraft", group: G.file, label: T("recoverDraft"), icon: <History size={14} />, run: () => void recoverDraft() },
    importFile: {
      id: "importFile",
      group: G.file,
      label: T("importFile") + "…",
      icon: <FileInput size={14} />,
      run: () => setDialog("import"),
    },
    save: { id: "save", group: G.file, label: T("save"), shortcut: "Ctrl+S", icon: <Save size={14} />, run: () => save(false) },
    saveAs: { id: "saveAs", group: G.file, label: T("saveAs") + "…", shortcut: "Ctrl+Shift+S", run: () => save(true) },
    export: { id: "export", group: G.file, label: T("export") + "…", shortcut: "Ctrl+E", icon: <Download size={14} />, run: () => setDialog("export") },
    engines: { id: "engines", group: G.file, label: T("engineInstall") + "…", icon: <Boxes size={14} />, run: () => setDialog("engines") },
    copyCli: { id: "copyCli", group: G.file, label: T("copyCli"), run: copyCli },
    prefs: { id: "prefs", group: G.file, label: T("preferences") + "…", shortcut: "Ctrl+,", icon: <SlidersHorizontal size={14} />, run: () => setDialog("prefs") },
    undo: { id: "undo", group: G.edit, label: T("undo"), shortcut: "Ctrl+Z", icon: <Undo2 size={14} />, run: undo, disabled: !past.current.length },
    redo: { id: "redo", group: G.edit, label: T("redo"), shortcut: "Ctrl+Y", icon: <Redo2 size={14} />, run: redo, disabled: !future.current.length },
    copy: { id: "copy", group: G.edit, label: T("copy"), shortcut: "Ctrl+C", run: () => copy(selection), disabled: !selection.length },
    paste: { id: "paste", group: G.edit, label: T("paste"), shortcut: "Ctrl+V", run: () => paste(clip), disabled: !clip },
    duplicate: { id: "duplicate", group: G.edit, label: T("duplicate"), shortcut: "Ctrl+D", run: () => duplicate(selection), disabled: !selection.length },
    delete: { id: "delete", group: G.edit, label: T("delete"), shortcut: "Del", run: () => removeNodes(selection), disabled: !selection.length },
    selectAll: { id: "selectAll", group: G.edit, label: T("selectAll"), shortcut: "Ctrl+A", run: () => graphApi.current?.selectAll() },
    rerollSeed: {
      id: "rerollSeed",
      group: G.edit,
      label: `${T("reroll")} (${T("seed")})`,
      shortcut: "R",
      icon: <Dices size={14} />,
      run: () => edit((d) => ({ ...d, seed: Math.floor(Math.random() * 1e6) })),
    },
    addViewport: { id: "addViewport", group: G.view, label: T("addViewport"), icon: <Box size={14} />, run: addViewport },
    resetLayout: { id: "resetLayout", group: G.view, label: T("resetLayout"), run: resetLayout },
    saveLayout: { id: "saveLayout", group: T("layout"), label: T("saveLayoutAs") + "…", run: () => void saveLayoutAs() },
    importLayout: { id: "importLayout", group: T("layout"), label: T("importLayout") + "…", run: importLayout },
    exportLayout: { id: "exportLayout", group: T("layout"), label: T("exportLayout"), run: exportLayout },
    autoLayout: { id: "autoLayout", group: G.view, label: `${T("autoLayout")} (${T("graph")})`, shortcut: "L", icon: <LayoutGrid size={14} />, run: () => graphApi.current?.layout() },
    fitView: { id: "fitView", group: G.view, label: `${T("fitView")} (${T("graph")})`, shortcut: "F", run: () => graphApi.current?.fit() },
    zoomIn: { id: "zoomIn", group: G.view, label: T("zoomIn"), shortcut: "+", run: () => graphApi.current?.zoom(1) },
    zoomOut: { id: "zoomOut", group: G.view, label: T("zoomOut"), shortcut: "-", run: () => graphApi.current?.zoom(-1) },
    theme: { id: "theme", group: G.view, label: T("toggleTheme"), icon: <Moon size={14} />, run: toggleTheme },
    lang: { id: "lang", group: G.view, label: lang === "pt" ? "English" : "Português", icon: <Languages size={14} />, run: () => setPrefs({ lang: lang === "pt" ? "en" : "pt" }) },
    palette: { id: "palette", group: G.help, label: T("commandPalette"), shortcut: "Ctrl+K", icon: <Search size={14} />, run: () => setDialog("palette"), menuOnly: true },
    shortcuts: { id: "shortcuts", group: G.help, label: T("shortcuts"), shortcut: "F1", run: () => setDialog("shortcuts") },
    feedback: { id: "feedback", group: G.help, label: T("feedback") + "…", icon: <MessageSquareHeart size={14} />, run: () => setDialog("feedback") },
    about: { id: "about", group: G.help, label: T("about"), run: () => setDialog("about") },
  };
  const panelCmds: Command[] = [...FIXED_PANELS, ...viewports].map((p) => ({
    id: `panel:${p}`,
    group: T("panels"),
    label: panelTitle(p),
    checked: panels.includes(p),
    run: () => togglePanel(p),
  }));
  const workspaceCmds: Command[] = WORKSPACES.map((w, i) => ({
    id: `workspace:${w}`,
    group: T("workspace"),
    label: T(`ws_${w}` as StringKey),
    shortcut: String(i + 1),
    checked: w === workspace,
    run: () => setWorkspace(w),
  }));
  const previous = prefs.layout ? loadLayout(prefs.layout, "model") : null;
  const layoutCmds: Command[] = Object.keys(PRESETS).map((name) => ({
    id: `layout:${name}`,
    group: T("layout"),
    label: T(`layout_${name}` as StringKey),
    run: () => applyPreset(name),
  }));
  if (previous) layoutCmds.push({ id: "layout:previous", group: T("layout"), label: T("layoutPrevious"), run: () => setLayout(previous) });
  const userLayoutCmds: Command[] = savedLayouts.map((l) => ({
    id: `layout:user:${l.name}`,
    group: T("layout"),
    label: l.name,
    run: () => applyLayoutDoc(l.doc),
  }));
  const renameLayoutCmds: Command[] = savedLayouts.map((l) => ({
    id: `layoutRename:${l.name}`,
    group: T("layout"),
    label: `${T("renameLayout")}: ${l.name}`,
    run: () => void renameLayout(l.name),
  }));
  const deleteLayoutCmds: Command[] = savedLayouts.map((l) => ({
    id: `layoutDelete:${l.name}`,
    group: T("layout"),
    label: `${T("deleteLayout")}: ${l.name}`,
    run: () => void deleteLayout(l.name),
  }));
  const recentCmds: Command[] = prefs.recent.map((p) => ({ id: `recent:${p}`, group: T("openRecent"), label: p, run: () => openProject(p), menuOnly: true }));
  const commands: Command[] = [...Object.values(c), ...workspaceCmds, ...panelCmds, ...layoutCmds, ...userLayoutCmds, ...renameLayoutCmds, ...deleteLayoutCmds, ...recentCmds];
  const menus: Menu[] = [
    {
      id: "file",
      label: G.file,
      items: [
        c.welcome,
        c.new,
        c.open,
        c.openFile,
        { label: T("openRecent"), items: recentCmds as MenuEntry[] },
        c.recoverDraft,
        "sep",
        c.importFile,
        "sep",
        c.save,
        c.saveAs,
        "sep",
        c.export,
        c.copyCli,
        "sep",
        c.engines,
        c.prefs,
      ],
    },
    { id: "edit", label: G.edit, items: [c.undo, c.redo, "sep", c.copy, c.paste, c.duplicate, c.delete, c.selectAll, "sep", c.rerollSeed] },
    {
      id: "view",
      label: G.view,
      items: [
        ...workspaceCmds,
        "sep",
        { label: T("panels"), items: panelCmds },
        c.addViewport,
        {
          label: T("layout"),
          items: [
            ...layoutCmds,
            ...(userLayoutCmds.length ? (["sep", ...userLayoutCmds] as MenuEntry[]) : []),
            "sep",
            c.saveLayout,
            c.importLayout,
            c.exportLayout,
            ...(userLayoutCmds.length
              ? ([
                  { label: T("renameLayout"), items: renameLayoutCmds },
                  { label: T("deleteLayout"), items: deleteLayoutCmds },
                ] as MenuEntry[])
              : []),
          ],
        },
        c.resetLayout,
        "sep",
        c.autoLayout,
        c.fitView,
        c.zoomIn,
        c.zoomOut,
        "sep",
        c.theme,
        c.lang,
      ],
    },
    { id: "help", label: G.help, items: [c.palette, c.shortcuts, "sep", c.feedback, "sep", c.about] },
  ];

  const live = useRef({ c, dialog, workspaceCmds });
  live.current = { c, dialog, workspaceCmds };
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      const { c, dialog, workspaceCmds } = live.current;
      const el = e.target as HTMLElement | null;
      const typing = !!el?.closest?.("input, textarea, select, [contenteditable=true]");
      const mod = e.ctrlKey || e.metaKey;
      const k = e.key.toLowerCase();
      const run = (cmd: Command) => {
        e.preventDefault();
        if (!cmd.disabled) cmd.run();
      };
      if (mod && k === "k") return run(c.palette);
      if (mod && k === "s") return run(e.shiftKey ? c.saveAs : c.save);
      if (dialog) return; // the rest belongs to the editor behind the dialog
      if (mod && k === "o") return run(e.shiftKey ? c.openFile : c.open);
      if (mod && k === "e") return run(c.export);
      if (mod && k === ",") return run(c.prefs);
      if (e.key === "F1") return run(c.shortcuts);
      if (typing) return;
      if (mod && k === "z") return run(e.shiftKey ? c.redo : c.undo);
      if (mod && k === "y") return run(c.redo);
      if (mod && k === "d") return run(c.duplicate);
      if (mod && k === "a") return run(c.selectAll);
      if (mod && k === "c") {
        // leave the browser's own copy alone when the user selected text (a path, an error message)
        const sel = window.getSelection();
        if (!sel || sel.isCollapsed || !sel.toString().trim()) run(c.copy);
        return;
      }
      if (mod && k === "v") return run(c.paste);
      if (mod || e.altKey) return;
      if (k >= "1" && k <= String(workspaceCmds.length)) return run(workspaceCmds[+k - 1]);
      if (k === "f") return run(c.fitView);
      if (k === "l") return run(c.autoLayout);
      if (k === "r") return run(c.rerollSeed);
      if (k === "+" || k === "=") return run(c.zoomIn);
      if (k === "-") return run(c.zoomOut);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  // ---- test hook for scripts/ui_smoke.mjs --------------------------------------------------------------------------
  const primaryLod = Math.max(cfgOf(viewports[0] ?? "").lod, 0);
  const info = builds[primaryLod] ?? builds[lods[0]];
  useEffect(() => {
    (window as unknown as { __treegen: unknown }).__treegen = {
      doc,
      path,
      example,
      server,
      status,
      info,
      builds,
      errors,
      dirty,
      lod: cfgOf(viewports[0] ?? "").lod,
      selection,
      layout,
      panels,
      prefs,
      workspace,
      tool,
      stem: stemPath,
      stems: stemList.stems,
      view: (id: string, patch: Partial<ViewportCfg>) => setPrefs((p) => ({ viewports: { ...p.viewports, [id]: { ...(p.viewports[id] ?? defaultViewport()), ...patch } } })),
      run: (id: string) => commands.find((x) => x.id === id)?.run(),
    };
  });

  if (fatal) return <div className="fatal">AskrGarden: {fatal}</div>;
  if (!catalog || !doc) {
    return (
      <div className="loading">
        <img className="loading-logo" src="/brand/askrgarden-icon.png" alt="AskrGarden" draggable={false} />
        AskrGarden…
      </div>
    );
  }

  const out = doc.graph.nodes.find((n) => n.type === "tree_output");
  const lodCount = Array.isArray(out?.params.lods) ? (out!.params.lods as number[]).length : 1;
  const wind = windProfile(out?.params);
  const leafMats = materialsOf(doc).filter((n) => n.params.alpha_mode === "mask" || hasSeasons(n.params.seasons));
  const seasonal = leafMats.filter((n) => hasSeasons(n.params.seasons));
  const season: SeasonControl = {
    value: typeof out?.params.season === "string" ? out.params.season : "none",
    ready: seasonal.length > 0,
    onPick: (s) => out && edit((d) => ops.setParam(d, out.id, "season", s), `${out.id}.season`),
    onEdit: leafMats.length
      ? () => {
          if (!seasonal.length) edit((d) => leafMats.reduce((acc, n) => ops.setParam(acc, n.id, "seasons", structuredClone(SUGGESTED)), d));
          else {
            select([seasonal[0].id]);
            window.setTimeout(() => document.querySelector('[data-param="seasons"]')?.scrollIntoView({ block: "center" }), 80);
          }
        }
      : undefined,
  };
  const height = Math.max(0, ...(info?.skeleton ?? []).flatMap((x) => x.points.map((q) => q[1])));
  const mainView = cfgOf(viewports[0] ?? "viewport:1");
  const condition = conditionOf(mainView.windStrength, mainView.windGust);
  const warnings = info?.warnings ?? NO_ISSUES;
  const building = status === "building";
  const working = building || baking || !!busyText;

  const bones = info?.metadata?.bones;
  const boning = !!layout && groupOf(layout, "bones")?.active === "bones";
  const windNote = mainView.wind ? (condition ? T(`wind_${condition}` as StringKey) : `${T("vpWind")} ${Math.round(mainView.windStrength * 100)}%`) : T("windOff");

  const ICONS: Record<string, ReactNode> = {
    scene: <ListTree size={13} />,
    materials: <Palette size={13} />,
    maps: <Images size={13} />,
    cutout: <Scissors size={13} />,
    conditions: <Wind size={13} />,
    gusts: <ChartLine size={13} />,
    bones: <Bone size={13} />,
  };
  const icon = (panel: string): ReactNode =>
    ICONS[panel] ? (
      ICONS[panel]
    ) : isViewport(panel) ? (
      <Box size={13} />
    ) : panel === "graph" ? (
      <Workflow size={13} />
    ) : panel === "library" ? (
      <Shapes size={13} />
    ) : panel === "inspector" ? (
      <SlidersHorizontal size={13} />
    ) : (
      <AlertTriangle size={13} className={errors.length ? "err" : warnings.length ? "warn" : ""} />
    );

  const render = (panel: string): ReactNode => {
    if (panel === "library") return <Library catalog={catalog} lang={lang} onAdd={(type) => addNode(type)} />;
    if (panel === "scene") return <ScenePanel doc={doc} catalog={catalog} lang={lang} selection={selection} onSelect={select} />;
    if (panel === "materials") {
      return <MaterialsPanel season={season} doc={doc} catalog={catalog} lang={lang} project={path} selection={selection} onSelect={select} onAdd={() => addNode("pbr_material")} used={info?.materials} />;
    }
    if (panel === "maps") {
      const mats = materialsOf(doc);
      return (
        <MapsPanel
          node={mats.find((m) => selection.includes(m.id)) ?? mats[0]}
          catalog={catalog}
          lang={lang}
          project={path}
          used={info?.materials}
          onParam={(id, name, value) => edit((d) => ops.setParam(d, id, name, value))}
        />
      );
    }
    if (panel === "cutout") {
      const mats = materialsOf(doc);
      return (
        <CutoutPanel
          doc={doc}
          node={mats.find((m) => selection.includes(m.id)) ?? mats[0]}
          lang={lang}
          project={path}
          used={info?.materials}
          onParam={(id, name, value) => edit((d) => ops.setParam(d, id, name, value))}
        />
      );
    }
    if (panel === "conditions") {
      return (
        <ConditionsPanel
          cfg={mainView}
          lang={lang}
          height={height}
          onCfg={patchViews}
          onProfile={(p) => out && edit((d) => Object.entries(p).reduce((acc, [k, v]) => ops.setParam(acc, out.id, k, v), d))}
        />
      );
    }
    if (panel === "bones") {
      const spec = ops.specOf(catalog, "tree_output");
      return out && spec ? (
        <BonesPanel node={out} spec={spec} bones={bones} picked={bone} lang={lang} project={path} onPick={setBone} onParam={(id, name, value) => edit((d) => ops.setParam(d, id, name, value), `${id}.${name}`)} />
      ) : null;
    }
    if (panel === "gusts") return <GustsPanel cfg={mainView} lang={lang} view={viewports[0] ?? "viewport:1"} />;
    if (panel === "graph") {
      return (
        <ReactFlowProvider>
          <Graph
            doc={doc}
            catalog={catalog}
            lang={lang}
            errors={errors}
            warnings={warnings}
            project={path}
            used={info?.materials}
            busy={building}
            prefs={prefs.graph}
            selection={selection}
            selectRequest={selectRequest}
            canPaste={!!clip}
            onSelection={(ids) => setSelection((s) => (s.length === ids.length && s.every((x, i) => x === ids[i]) ? s : ids))}
            onConnect={(a, b) => edit((d) => ops.connect(d, catalog, a, b))}
            onReconnect={(old, a, b) => edit((d) => ops.reconnect(d, catalog, old, a, b))}
            onRemoveNodes={removeNodes}
            onRemoveEdges={(ids) => edit((d) => ops.removeEdges(d, ids))}
            onMoved={(moved, undoable) => {
              if (undoable) return edit((d) => ops.setPositions(d, moved));
              const d = docRef.current;
              if (!d) return;
              docRef.current = ops.setPositions(d, moved);
              setDoc(docRef.current);
              setDirty(true);
            }}
            onAddNode={addNode}
            onCopy={copy}
            onPaste={(at) => paste(clip, at)}
            onDuplicate={duplicate}
            onDisconnect={(ids) => edit((d) => ops.disconnect(d, ids))}
            onReroll={reroll}
            onDropFile={dropFile}
            onRefused={(why) => toast(why, "error")}
            apiRef={graphApi}
          />
        </ReactFlowProvider>
      );
    }
    if (panel === "inspector") {
      return (
        <Inspector
          doc={doc}
          catalog={catalog}
          lang={lang}
          selection={selection}
          project={path}
          errors={errors}
          info={info}
          onDoc={(patch, key) => edit((d) => ({ ...d, ...patch }), key)}
          onReroll={c.rerollSeed.run}
          stem={
            editing ? (
              <StemPanel
                lang={lang}
                stem={stem}
                rows={stem && takesEdits(stem.node) ? rowsOf(doc, stem.node) : null}
                label={stem && ops.specOf(catalog, doc.graph.nodes.find((n) => n.id === stem.node)?.type ?? "")?.label}
                total={editTotal}
                onChange={(patch, k) => stem && editStem((rows) => setChange(rows, stem.path, patch), k)}
                onRemove={dropStem}
                onClear={clearEdits}
                onNode={(id) => select([id])}
              />
            ) : undefined
          }
          wind={workspace === "wind" ? <SceneWind cfg={mainView} lang={lang} onCfg={patchViews} /> : undefined}
          onParam={(id, name, value, ownStep) => edit((d) => ops.setParam(d, id, name, value), ownStep ? undefined : `${id}.${name}`)}
          lods={{
            shown: mainView.lod,
            triangles: Object.fromEntries(Object.entries(builds).map(([k, b]) => [k, b?.stats?.lods?.[0]?.triangles])),
            onShow: (lod) => patchViews({ lod }),
          }}
          onParams={(id, patch) => edit((d) => Object.entries(patch).reduce((acc, [k, v]) => ops.setParam(acc, id, k, v), d))}
          onDelete={removeNodes}
          onDuplicate={duplicate}
        />
      );
    }
    if (panel === "problems") return <Problems lang={lang} errors={errors} warnings={status === "error" ? [] : warnings} onPick={(id) => select([id])} />;
    if (isViewport(panel)) {
      const cfg = cfgOf(panel);
      const lod = Math.max(cfg.lod, 0);
      return (
        <ViewportPanel
          id={panel}
          cfg={cfg}
          onCfg={(patch) => setPrefs((p) => ({ viewports: { ...p.viewports, [panel]: { ...(p.viewports[panel] ?? defaultViewport()), ...patch } } }))}
          info={builds[lod]}
          busy={building}
          failed={status === "error"}
          impostor={imp}
          baking={baking}
          onBake={() => void loadImpostor(true)}
          lodCount={lodCount}
          lang={lang}
          name={doc.name}
          edit={stemState}
          editEvents={stemEvents}
          onTool={(next) => {
            setTool(next);
            // the lines and handles are those of the full tree
            if (next !== "rules" && cfg.lod !== 0) setPrefs((p) => ({ viewports: { ...p.viewports, [panel]: { ...(p.viewports[panel] ?? defaultViewport()), lod: 0 } } }));
          }}
          season={season}
          onLeaves={setToolLeaves}
          treeKey={String(opened)}
          wind={wind}
          bones={boning ? bones : undefined}
          bone={bone}
          fileLight={doc.source?.spm?.light}
          note={workspace === "wind" ? `${windNote}${bones ? ` · ${bones.length} ${T(bones.length === 1 ? "bonesOne" : "bonesMany")}` : ""}` : undefined}
        />
      );
    }
    return null;
  };

  return (
    <DndContext
      sensors={sensors}
      collisionDetection={collision}
      autoScroll={drag?.type !== "lib-node"}
      onDragStart={onDragStart}
      onDragEnd={onDragEnd}
      onDragCancel={() => setDrag(null)}
      accessibility={{
        screenReaderInstructions: { draggable: T("mouseTab") },
        announcements: {
          onDragStart: () => (drag ? drag.label : undefined),
          onDragOver: ({ over }) => (over ? String((over.data.current as { zone?: string; panel?: string } | undefined)?.zone ?? (over.data.current as { panel?: string } | undefined)?.panel ?? "") : undefined),
          onDragEnd: () => T("ok"),
          onDragCancel: () => T("cancel"),
        },
      }}
    >
      <div className="app" data-working={working || undefined}>
        <header className="titlebar">
          <span className="brand" title="AskrGarden">
            <img className="brand-icon" src="/brand/askrgarden-icon.png" alt="" draggable={false} />
            <img className="brand-word" src="/brand/askrgarden-wordmark.png" alt="AskrGarden" draggable={false} />
          </span>
          <MenuBar menus={menus} />
          <div className="ws-switch" role="tablist" aria-label={T("workspace")}>
            {WORKSPACES.map((w) => (
              <button
                key={w}
                type="button"
                role="tab"
                aria-selected={w === workspace}
                className={w === workspace ? "on" : ""}
                title={T(`ws_${w}` as StringKey)}
                data-workspace={w}
                onClick={() => setWorkspace(w)}
              >
                {w === "model" ? <TreeDeciduous size={15} /> : w === "materials" ? <Paintbrush size={15} /> : <Wind size={15} />}
                <span>{T(`ws_${w}` as StringKey)}</span>
              </button>
            ))}
          </div>
          <IconBtn label={T("undo")} shortcut="Ctrl+Z" disabled={!past.current.length} onClick={undo} data-tb="undo">
            <Undo2 size={16} />
          </IconBtn>
          <IconBtn label={T("redo")} shortcut="Ctrl+Y" disabled={!future.current.length} onClick={redo} data-tb="redo">
            <Redo2 size={16} />
          </IconBtn>
          <IconBtn label={T("save")} shortcut="Ctrl+S" onClick={() => save(false)} data-tb="save">
            <Save size={16} />
          </IconBtn>
          <span className="tb-doc">
            <input
              className="docname"
              value={doc.name}
              size={Math.max(6, Math.min(doc.name.length + 1, 34))}
              aria-label={T("treeName")}
              onChange={(e) => {
                const v = e.target.value;
                edit((d) => ({ ...d, name: v }), "name");
              }}
            />
            <span className={`path${dirty ? " dirty" : ""}`} title={path ?? ""} data-dirty={dirty || undefined}>
              {example ? T("exampleTag") : dirty ? T("stateDirty") : path ? T("stateSaved") : T("unsaved")}
            </span>
          </span>
          <IconBtn label={T("commandPalette")} shortcut="Ctrl+K" onClick={() => setDialog("palette")} data-tb="palette">
            <Search size={16} />
          </IconBtn>
          <IconBtn label={T("preferences")} shortcut="Ctrl+," onClick={() => setDialog("prefs")} data-tb="prefs">
            <SlidersHorizontal size={16} />
          </IconBtn>
          <button type="button" className="primary tb-export" onClick={() => setDialog("export")} data-tb="export" title={T("export")}>
            <Download size={14} />
            <span>{T("export")}</span>
          </button>
          <div className="progress" data-on={working || undefined} role="progressbar" aria-hidden={!working} />
        </header>

        <Dock
          layout={layout}
          onLayout={setLayout}
          render={render}
          title={panelTitle}
          icon={icon}
          onClose={closePanel}
          maximized={maximized && panels.includes(maximized) ? maximized : null}
          onMaximize={setMaximized}
          labels={{ close: T("closePanel"), maximize: T("maximize"), restore: T("restore") }}
        />

        <StatusBar
          lang={lang}
          status={status}
          baking={baking}
          busyText={busyText}
          info={info}
          errors={errors.length}
          warnings={status === "error" ? 0 : warnings.length}
          root={server.library || server.root}
          version={server.version}
          selection={selection.length}
          onProblems={() => {
            showPanel("problems");
            setLayoutState((l) => setActive(l, "problems"));
          }}
        />
      </div>

      <DragOverlay modifiers={[restrictToWindowEdges]} dropAnimation={null}>
        {drag ? <div className={`drag-chip ${drag.type}`}>{drag.label}</div> : null}
      </DragOverlay>

      <Gallery
        open={!!dialog?.startsWith("gallery-")}
        examples={dialog === "gallery-examples"}
        tab={dialog === "gallery-templates" ? "templates" : "projects"}
        lang={lang}
        current={path}
        onClose={() => setDialog(null)}
        onOpen={openProject}
        onNew={newProject}
        onBrowse={() => void c.openFile.run()}
      />
      <Welcome
        open={dialog === "welcome"}
        lang={lang}
        onClose={() => setDialog((d) => (d === "welcome" ? null : d))}
        onNew={() => void newProject("broadleaf")}
        onOpenFile={() => void c.openFile.run()}
        onOpen={(p) => void openProject(p)}
        onImport={() => setDialog("import")}
        onRecover={() => void recoverDraft()}
        onPreset={(p) => void newProject(p)}
        onTemplates={() => setDialog("gallery-templates")}
        onProjects={() => setDialog("gallery-projects")}
        onExamples={() => setDialog("gallery-examples")}
      />
      <ImportDialog open={dialog === "import"} lang={lang} onClose={() => setDialog(null)} onOpen={(p) => void openProject(p)} />
      <ExportDialog open={dialog === "export"} doc={doc} path={path} library={server.library} lang={lang} onClose={() => setDialog(null)} onBusy={setBusyText} />
      <EngineDialog open={dialog === "engines"} library={server.library} lang={lang} onClose={() => setDialog(null)} />
      <PrefsDialog
        open={dialog === "prefs"}
        lang={lang}
        onClose={() => setDialog(null)}
        onResetLayout={resetLayout}
        onLibrary={(library) => setServer((x) => ({ ...x, library }))}
      />
      <ShortcutsDialog open={dialog === "shortcuts"} lang={lang} onClose={() => setDialog(null)} commands={commands} />
      <FeedbackDialog open={dialog === "feedback"} lang={lang} onClose={() => setDialog(null)} />
      <AboutDialog open={dialog === "about"} lang={lang} onClose={() => setDialog(null)} version={server.version} root={server.root} />
      <CommandPalette open={dialog === "palette"} onClose={() => setDialog((d) => (d === "palette" ? null : d))} commands={commands} lang={lang} />
    </DndContext>
  );
}
