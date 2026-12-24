// "Open / New" dialog: a file-explorer gallery of saved tree projects (with rendered thumbnails) and of templates.
import {
  DndContext,
  DragOverlay,
  KeyboardSensor,
  PointerSensor,
  useDraggable,
  useDroppable,
  useSensor,
  useSensors,
  type DragEndEvent,
  type DragStartEvent,
} from "@dnd-kit/core";
import {
  AlertTriangle,
  ChevronDown,
  ChevronRight,
  Clock,
  BookOpen,
  HardDrive,
  Folder,
  FolderOpen,
  FolderPlus,
  LayoutGrid,
  List,
  MoreHorizontal,
  RefreshCw,
  Search,
  TreePine,
} from "lucide-react";
import { PROJECT_EXT, projectStem } from "../projectFile";
import { ContextMenu, DropdownMenu } from "radix-ui";
import { useCallback, useEffect, useMemo, useRef, useState, type KeyboardEvent, type ReactNode } from "react";
import { api, type Gallery as GalleryData, type GalleryProject } from "../api";
import { setPrefs, usePrefs } from "../prefs";
import type { Lang } from "../types";
import { IconBtn, Modal, Segmented, Spinner, confirmBox, promptBox, toast } from "../ui";
import "../gallery.css";

const S = {
  title: { pt: "Abrir / Novo", en: "Open / New" },
  projects: { pt: "Projetos", en: "Projects" },
  templates: { pt: "Modelos", en: "Templates" },
  all: { pt: "Todos os projetos", en: "All projects" },
  recent: { pt: "Recentes", en: "Recent" },
  root: { pt: "Pasta raiz", en: "Root folder" },
  search: { pt: "Buscar projetos…", en: "Search projects…" },
  sortName: { pt: "Nome", en: "Name" },
  sortModified: { pt: "Modificado", en: "Modified" },
  sortFolder: { pt: "Pasta", en: "Folder" },
  sortBy: { pt: "Ordenar por", en: "Sort by" },
  grid: { pt: "Grade", en: "Grid" },
  list: { pt: "Lista", en: "List" },
  size: { pt: "Tamanho das miniaturas", en: "Thumbnail size" },
  newFolder: { pt: "Nova pasta", en: "New folder" },
  folderName: { pt: "Nome da nova pasta", en: "New folder name" },
  refresh: { pt: "Atualizar", en: "Refresh" },
  loading: { pt: "Carregando projetos…", en: "Loading projects…" },
  loadingTpl: { pt: "Carregando modelos…", en: "Loading templates…" },
  retry: { pt: "Tentar de novo", en: "Retry" },
  empty: { pt: "Nenhum projeto aqui ainda.", en: "No projects here yet." },
  noHits: { pt: "Nada encontrado para essa busca.", en: "Nothing matches this search." },
  open: { pt: "Abrir", en: "Open" },
  rename: { pt: "Renomear", en: "Rename" },
  duplicate: { pt: "Duplicar", en: "Duplicate" },
  moveTo: { pt: "Mover para pasta…", en: "Move to folder…" },
  del: { pt: "Excluir", en: "Delete" },
  more: { pt: "Mais ações", en: "More actions" },
  cancel: { pt: "Cancelar", en: "Cancel" },
  ok: { pt: "OK", en: "OK" },
  newName: { pt: "Novo nome do arquivo", en: "New file name" },
  copyName: { pt: "Nome da cópia", en: "Copy name" },
  delTitle: { pt: "Excluir projeto?", en: "Delete project?" },
  delMsg: {
    pt: "O arquivo vai para a pasta .trash da pasta de trabalho. Ele não é apagado de vez.",
    en: "The file goes to the .trash folder of the working folder. It is not erased.",
  },
  done: { pt: "Pronto.", en: "Done." },
  nodes: { pt: "nós", en: "nodes" },
  nProjects: { pt: "projetos", en: "projects" },
  nFolders: { pt: "pastas", en: "folders" },
  workdir: { pt: "pasta das árvores", en: "trees folder" },
  examples: { pt: "Exemplos", en: "Examples" },
  browse: { pt: "Abrir do computador…", en: "Open from the computer…" },
  emptyLib: {
    pt: "Nenhuma árvore salva ainda. Comece por um modelo ou por um exemplo e salve: ela aparece aqui.",
    en: "No saved trees yet. Start from a template or an example and save: it shows up here.",
  },
  noTpl: { pt: "Nenhum modelo disponível.", en: "No templates available." },
  other: { pt: "Outros", en: "Other" },
  folders: { pt: "Pastas", en: "Folders" },
} as const;
const s = (lang: Lang, k: keyof typeof S) => S[k][lang];

const ALL = "*";
const RECENT = "@recent";
const EXAMPLES = "@examples";

type Props = {
  open: boolean;
  /** start in the folder of the app's examples */
  examples?: boolean;
  tab: "projects" | "templates";
  lang: Lang;
  current: string | null;
  onClose: () => void;
  onOpen: (path: string) => void;
  onNew: (preset: string) => void;
  /** open a tree from any folder of the computer */
  onBrowse: () => void;
};

const errMsg = (e: unknown) => (e instanceof Error ? e.message : String(e));
const baseName = projectStem;
const joinPath = (folder: string, file: string) => (folder ? `${folder}/${file}` : file);
const inFolder = (p: GalleryProject, f: string) => p.folder === f || p.folder.startsWith(f + "/");
// the library's kind folders (trees, bushes, grass) get a translated name; any other folder shows as it is named
const KIND_LABELS: Record<string, Record<Lang, string>> = {
  trees: { pt: "Árvores", en: "Trees" },
  bushes: { pt: "Arbustos", en: "Bushes" },
  grass: { pt: "Gramas", en: "Grass" },
};
const folderLabel = (lang: Lang, f: string) => {
  const [head, ...rest] = f.split("/");
  const k = KIND_LABELS[head];
  return k ? [k[lang], ...rest].join("/") : f;
};

function fileFrom(input: string): string | null {
  const clean = input.trim().replace(/\s+/g, "_").replace(/[^A-Za-z0-9._-]/g, "");
  const stem = projectStem(clean);
  return stem ? stem + PROJECT_EXT : null;
}

type FolderNode = { name: string; path: string; children: FolderNode[] };
function buildTree(folders: string[]): FolderNode[] {
  const roots: FolderNode[] = [];
  const byPath = new Map<string, FolderNode>();
  for (const f of [...new Set(folders)].sort((a, b) => a.localeCompare(b))) {
    let parent: FolderNode[] = roots;
    let acc = "";
    for (const part of f.split("/").filter(Boolean)) {
      acc = acc ? `${acc}/${part}` : part;
      let node = byPath.get(acc);
      if (!node) {
        node = { name: part, path: acc, children: [] };
        byPath.set(acc, node);
        parent.push(node);
      }
      parent = node.children;
    }
  }
  return roots;
}

const fmtDate = (m: number, lang: Lang) =>
  new Date(m < 1e12 ? m * 1000 : m).toLocaleString(lang === "pt" ? "pt-BR" : "en-US", { dateStyle: "short", timeStyle: "short" });

// ---- thumbnail with skeleton / error placeholder --------------------------------------------------------------------

function Thumb({ src, error }: { src: string; error?: string }) {
  const [state, setState] = useState<"loading" | "ok" | "fail">("loading");
  useEffect(() => setState("loading"), [src]);
  return (
    <div className={`gal-thumb ${state}`}>
      {error ? (
        <AlertTriangle size={28} className="gal-ph warn" />
      ) : (
        <>
          {state === "loading" && <span className="gal-skel" />}
          {state === "fail" ? (
            <TreePine size={28} className="gal-ph" />
          ) : (
            <img src={src} alt="" loading="lazy" draggable={false} onLoad={() => setState("ok")} onError={() => setState("fail")} />
          )}
        </>
      )}
    </div>
  );
}

// ---- project item menu (shared by right-click and the "..." button) ------------------------------------------------

type Menu = typeof DropdownMenu;
type Actions = {
  open: (p: GalleryProject) => void;
  rename: (p: GalleryProject) => void;
  duplicate: (p: GalleryProject) => void;
  move: (p: GalleryProject, folder: string) => void;
  remove: (p: GalleryProject) => void;
};

function MenuItems({ M, p, lang, folders, isCurrent, act }: { M: Menu; p: GalleryProject; lang: Lang; folders: string[]; isCurrent: boolean; act: Actions }) {
  return (
    <>
      <M.Item className="menu-item" onSelect={() => act.open(p)}>
        {s(lang, "open")}
      </M.Item>
      <M.Item className="menu-item" disabled={isCurrent || p.example} onSelect={() => act.rename(p)}>
        {s(lang, "rename")}
      </M.Item>
      <M.Item className="menu-item" onSelect={() => act.duplicate(p)}>
        {s(lang, "duplicate")}
      </M.Item>
      <M.Sub>
        <M.SubTrigger className="menu-item" disabled={p.example}>
          {s(lang, "moveTo")}
          <ChevronRight size={12} className="gal-sub-arrow" />
        </M.SubTrigger>
        <M.Portal>
          <M.SubContent className="menu gal-submenu" sideOffset={4}>
            {["", ...folders].map((f) => (
              <M.Item key={f || "/"} className="menu-item" disabled={f === p.folder} onSelect={() => act.move(p, f)}>
                {f ? folderLabel(lang, f) : s(lang, "root")}
              </M.Item>
            ))}
          </M.SubContent>
        </M.Portal>
      </M.Sub>
      <M.Separator className="menu-sep" />
      <M.Item className="menu-item danger" disabled={isCurrent || p.example} onSelect={() => act.remove(p)}>
        {s(lang, "del")}
      </M.Item>
    </>
  );
}

// ---- one project: card (grid) or row (list), draggable --------------------------------------------------------------

function Item({
  p, view, lang, folders, selected, isCurrent, act, onSelect,
}: {
  p: GalleryProject; view: "grid" | "list"; lang: Lang; folders: string[]; selected: boolean; isCurrent: boolean; act: Actions; onSelect: () => void;
}) {
  const { attributes, listeners, setNodeRef, isDragging } = useDraggable({ id: p.path });
  const src = api.thumbUrl(p.path, p.modified, view === "grid" ? 256 : 64);
  const cls = ["gal-item", view, selected ? "selected" : "", isCurrent ? "current" : "", isDragging ? "dragging" : ""].join(" ");
  return (
    <ContextMenu.Root onOpenChange={(o) => o && onSelect()}>
      <ContextMenu.Trigger asChild>
        <div
          ref={setNodeRef}
          {...attributes}
          {...listeners}
          role="option"
          aria-selected={selected}
          tabIndex={selected ? 0 : -1}
          className={cls}
          data-project={p.path}
          title={p.error ?? p.path}
          onClick={onSelect}
          onDoubleClick={() => act.open(p)}
        >
          <Thumb src={src} error={p.error} />
          <div className="gal-meta">
            <span className="gal-name">
              {p.error && <AlertTriangle size={12} className="warn" aria-hidden />}
              {p.name}
            </span>
            {view === "grid" ? (
              <>
                <span className="gal-sub">{p.folder ? folderLabel(lang, p.folder) : "/"}</span>
                {p.species && <span className="gal-chip">{p.species}</span>}
              </>
            ) : (
              <>
                <span className="gal-sub">{p.folder ? folderLabel(lang, p.folder) : "/"}</span>
                <span className="gal-sub">{p.species}</span>
                <span className="gal-sub">{fmtDate(p.modified, lang)}</span>
                <span className="gal-sub num">{Math.max(1, Math.round(p.bytes / 1024))} KB</span>
                <span className="gal-sub num">
                  {p.nodes} {s(lang, "nodes")}
                </span>
              </>
            )}
          </div>
          <DropdownMenu.Root>
            <DropdownMenu.Trigger asChild>
              <button type="button" className="icon-btn gal-more" aria-label={s(lang, "more")} onClick={(e) => e.stopPropagation()} onDoubleClick={(e) => e.stopPropagation()} onPointerDown={(e) => e.stopPropagation()}>
                <MoreHorizontal size={14} />
              </button>
            </DropdownMenu.Trigger>
            <DropdownMenu.Portal>
              <DropdownMenu.Content className="menu" align="end" sideOffset={4}>
                <MenuItems M={DropdownMenu} p={p} lang={lang} folders={folders} isCurrent={isCurrent} act={act} />
              </DropdownMenu.Content>
            </DropdownMenu.Portal>
          </DropdownMenu.Root>
        </div>
      </ContextMenu.Trigger>
      <ContextMenu.Portal>
        <ContextMenu.Content className="menu">
          {/* ContextMenu and DropdownMenu expose the same item parts; one renderer serves both. */}
          <MenuItems M={ContextMenu as unknown as Menu} p={p} lang={lang} folders={folders} isCurrent={isCurrent} act={act} />
        </ContextMenu.Content>
      </ContextMenu.Portal>
    </ContextMenu.Root>
  );
}

// ---- sidebar --------------------------------------------------------------------------------------------------------

function SideRow({ id, drop, active, depth = 0, icon, label, count, toggle, onClick }: {
  id: string; drop?: string; active: boolean; depth?: number; icon: ReactNode; label: string; count: number;
  toggle?: ReactNode; onClick: () => void;
}) {
  const { setNodeRef, isOver } = useDroppable({ id: `drop:${drop ?? id}`, disabled: drop === undefined });
  return (
    <div
      ref={setNodeRef}
      role="treeitem"
      aria-selected={active}
      tabIndex={0}
      className={`gal-side-row${active ? " active" : ""}${isOver ? " over" : ""}`}
      style={{ paddingLeft: 6 + depth * 14 }}
      data-gallery-folder={id}
      onClick={onClick}
      onKeyDown={(e) => (e.key === "Enter" || e.key === " ") && (e.preventDefault(), onClick())}
    >
      <span className="gal-tog">{toggle}</span>
      {icon}
      <span className="gal-side-label">{label}</span>
      <span className="gal-count">{count}</span>
    </div>
  );
}

// ---- the dialog -----------------------------------------------------------------------------------------------------

export default function Gallery({ open, tab: tabProp, examples: startAtExamples, lang, current, onClose, onOpen, onNew, onBrowse }: Props) {
  const prefs = usePrefs();
  const { view, sort, size } = prefs.gallery;
  const [tab, setTab] = useState(tabProp);
  const [data, setData] = useState<GalleryData | null>(null);
  const [presets, setPresets] = useState<{ presets: string[]; categories?: Record<string, string> } | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [query, setQuery] = useState("");
  const [folder, setFolder] = useState(ALL);
  const [collapsed, setCollapsed] = useState<Set<string>>(new Set());
  const [selected, setSelected] = useState<string | null>(null);
  const [dragging, setDragging] = useState<GalleryProject | null>(null);
  const area = useRef<HTMLDivElement>(null);

  const sensors = useSensors(
    useSensor(PointerSensor, { activationConstraint: { distance: 6 } }),
    useSensor(KeyboardSensor, { keyboardCodes: { start: ["Space"], cancel: ["Escape"], end: ["Space"] } }),
  );

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [g, p] = await Promise.all([api.gallery(), api.presets()]);
      setData(g);
      if (!g.examples.length) setFolder((f) => (f === EXAMPLES ? ALL : f)); // the examples are part of the library itself
      setPresets({ presets: p.presets, categories: p.categories });
    } catch (e) {
      setError(errMsg(e));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    if (open) {
      setTab(tabProp);
      if (startAtExamples) setFolder(EXAMPLES);
      void load();
    } else {
      setQuery("");
    }
  }, [open, tabProp, startAtExamples, load]);

  const projects = data?.projects ?? [];
  const examples = useMemo(() => data?.examples ?? [], [data]);
  /** full path of something inside the library (the server takes full paths for files outside the app folder) */
  const full = (rel: string) => (data ? (rel ? `${data.root.replace(/\/$/, "")}/${rel}` : data.root) : rel);
  const folders = useMemo(() => data?.folders ?? [], [data]);
  const tree = useMemo(() => buildTree(folders), [folders]);

  const recentPaths = prefs.recent;
  const visible = useMemo(() => {
    const needle = query.trim().toLowerCase();
    let list = projects;
    if (folder === RECENT) {
      const byPath = new Map(projects.map((p) => [p.path, p]));
      list = recentPaths.map((r) => byPath.get(r)).filter((p): p is GalleryProject => !!p);
    } else if (folder === EXAMPLES) {
      list = examples;
    } else if (folder !== ALL) {
      list = projects.filter((p) => inFolder(p, folder));
    }
    if (needle) list = list.filter((p) => [p.name, p.file, p.species, p.folder].some((v) => v.toLowerCase().includes(needle)));
    if (folder === RECENT) return list;
    const sorted = [...list];
    if (sort === "modified") sorted.sort((a, b) => b.modified - a.modified);
    else if (sort === "folder") sorted.sort((a, b) => a.folder.localeCompare(b.folder) || a.name.localeCompare(b.name));
    else sorted.sort((a, b) => a.name.localeCompare(b.name));
    return sorted;
  }, [projects, examples, folder, query, sort, recentPaths]);

  const recentCount = useMemo(() => {
    const set = new Set(projects.map((p) => p.path));
    return recentPaths.filter((r) => set.has(r)).length;
  }, [projects, recentPaths]);

  // ---- actions ----
  const run = useCallback(
    async (op: "rename" | "move" | "duplicate" | "delete" | "mkdir", path: string, to?: string) => {
      try {
        await api.fs(op, path, to);
        toast(s(lang, "done"), "ok");
        await load();
      } catch (e) {
        toast(errMsg(e), "error");
      }
    },
    [lang, load],
  );

  const askName = useCallback(
    async (title: string, value: string): Promise<string | null> => {
      const v = await promptBox({ title, value, ok: s(lang, "ok"), cancel: s(lang, "cancel") });
      return v === null ? null : fileFrom(v);
    },
    [lang],
  );

  const act: Actions = {
    open: (p) => onOpen(p.path),
    rename: async (p) => {
      if (p.path === current || p.example) return;
      const file = await askName(s(lang, "newName"), baseName(p.file));
      if (file && file !== p.file) void run("rename", p.path, full(joinPath(p.folder, file)));
    },
    duplicate: async (p) => {
      // the copy of an example lands in the user's folder
      const file = await askName(s(lang, "copyName"), baseName(p.file) + (p.example ? "" : "_copy"));
      if (file) void run("duplicate", p.path, full(joinPath(p.example ? "" : p.folder, file)));
    },
    move: (p, f) => {
      if (!p.example && f !== p.folder) void run("move", p.path, full(joinPath(f, p.file)));
    },
    remove: async (p) => {
      if (p.path === current || p.example) return;
      const ok = await confirmBox({ title: s(lang, "delTitle"), message: `${p.name}. ${s(lang, "delMsg")}`, ok: s(lang, "del"), cancel: s(lang, "cancel"), danger: true });
      if (ok) void run("delete", p.path);
    },
  };

  const newFolder = async () => {
    const v = await promptBox({ title: s(lang, "newFolder"), message: s(lang, "folderName"), value: "", ok: s(lang, "ok"), cancel: s(lang, "cancel") });
    const name = v?.trim().replace(/\s+/g, "_").replace(/[^A-Za-z0-9._-]/g, "");
    if (!name) return;
    void run("mkdir", full(joinPath(folder.startsWith("@") || folder === ALL ? "" : folder, name)));
  };

  const onDragStart = (e: DragStartEvent) => setDragging(projects.find((p) => p.path === e.active.id) ?? null);
  const onDragEnd = (e: DragEndEvent) => {
    setDragging(null);
    const p = projects.find((x) => x.path === e.active.id);
    const over = e.over ? String(e.over.id) : "";
    if (p && over.startsWith("drop:")) act.move(p, over.slice(5));
  };

  // ---- keyboard in the items area ----
  const onKeyDown = (e: KeyboardEvent<HTMLDivElement>) => {
    if ((e.target as HTMLElement).closest("input, select")) return;
    const idx = visible.findIndex((p) => p.path === selected);
    const cur = idx >= 0 ? visible[idx] : undefined;
    const cols =
      view === "grid" && area.current
        ? Math.max(1, getComputedStyle(area.current.querySelector(".gal-grid") ?? area.current).gridTemplateColumns.split(" ").length)
        : 1;
    const step: Record<string, number> = { ArrowRight: view === "grid" ? 1 : 0, ArrowLeft: view === "grid" ? -1 : 0, ArrowDown: cols, ArrowUp: -cols };
    if (e.key in step && step[e.key] !== 0 && visible.length) {
      e.preventDefault();
      const next = visible[Math.min(visible.length - 1, Math.max(0, (idx < 0 ? 0 : idx + step[e.key]!)))]!;
      setSelected(next.path);
      requestAnimationFrame(() => area.current?.querySelector<HTMLElement>(`[data-project="${CSS.escape(next.path)}"]`)?.focus());
    } else if (cur && e.key === "Enter") {
      e.preventDefault();
      act.open(cur);
    } else if (cur && e.key === "F2") {
      e.preventDefault();
      void act.rename(cur);
    } else if (cur && e.key === "Delete") {
      e.preventDefault();
      void act.remove(cur);
    }
  };

  // ---- sidebar rendering ----
  const countOf = (f: string) => projects.filter((p) => inFolder(p, f)).length;
  const renderNode = (n: FolderNode, depth: number): ReactNode => {
    const isClosed = collapsed.has(n.path);
    const toggle = n.children.length ? (
      <button type="button" className="gal-tog-btn" aria-label={n.name} onClick={(e) => { e.stopPropagation(); setCollapsed((c) => { const x = new Set(c); if (x.has(n.path)) x.delete(n.path); else x.add(n.path); return x; }); }}>
        {isClosed ? <ChevronRight size={12} /> : <ChevronDown size={12} />}
      </button>
    ) : null;
    return (
      <div key={n.path}>
        <SideRow id={n.path} drop={n.path} depth={depth} active={folder === n.path} label={depth === 0 ? folderLabel(lang, n.name) : n.name} count={countOf(n.path)} toggle={toggle}
          icon={folder === n.path ? <FolderOpen size={14} /> : <Folder size={14} />} onClick={() => setFolder(n.path)} />
        {!isClosed && n.children.map((c) => renderNode(c, depth + 1))}
      </div>
    );
  };

  // ---- main area ----
  const renderProjects = () => {
    if (!data && loading) {
      return (
        <div className="gal-center">
          <Spinner size={22} />
          <span>{s(lang, "loading")}</span>
        </div>
      );
    }
    if (!data && error) return null;
    return (
      <DndContext sensors={sensors} onDragStart={onDragStart} onDragEnd={onDragEnd} onDragCancel={() => setDragging(null)}>
        <div className="gal-body">
          <aside className="gal-side" role="tree" aria-label={s(lang, "folders")}>
            <SideRow id={ALL} drop="" active={folder === ALL} label={s(lang, "all")} count={projects.length} icon={<TreePine size={14} />} onClick={() => setFolder(ALL)} />
            <SideRow id={RECENT} active={folder === RECENT} label={s(lang, "recent")} count={recentCount} icon={<Clock size={14} />} onClick={() => setFolder(RECENT)} />
            {examples.length > 0 && (
              <SideRow id={EXAMPLES} active={folder === EXAMPLES} label={s(lang, "examples")} count={examples.length} icon={<BookOpen size={14} />} onClick={() => setFolder(EXAMPLES)} />
            )}
            <div className="gal-side-sep" />
            {tree.map((n) => renderNode(n, 0))}
          </aside>
          <section className="gal-main">
            <div className="gal-toolbar">
              <label className="gal-search">
                <Search size={14} aria-hidden />
                <input data-gallery="search" value={query} placeholder={s(lang, "search")} aria-label={s(lang, "search")} onChange={(e) => setQuery(e.target.value)} />
              </label>
              <select aria-label={s(lang, "sortBy")} value={sort} onChange={(e) => setPrefs((p) => ({ gallery: { ...p.gallery, sort: e.target.value as typeof sort } }))}>
                <option value="name">{s(lang, "sortName")}</option>
                <option value="modified">{s(lang, "sortModified")}</option>
                <option value="folder">{s(lang, "sortFolder")}</option>
              </select>
              <Segmented
                value={view}
                onChange={(v) => setPrefs((p) => ({ gallery: { ...p.gallery, view: v } }))}
                options={[
                  { value: "grid", label: <LayoutGrid size={14} aria-label={s(lang, "grid")} />, title: s(lang, "grid") },
                  { value: "list", label: <List size={14} aria-label={s(lang, "list")} />, title: s(lang, "list") },
                ]}
              />
              {view === "grid" && (
                <input type="range" className="gal-size" min={96} max={320} step={8} value={size} aria-label={s(lang, "size")} title={s(lang, "size")}
                  onChange={(e) => setPrefs((p) => ({ gallery: { ...p.gallery, size: Number(e.target.value) } }))} />
              )}
              <span className="gal-grow" />
              <button type="button" onClick={onBrowse} data-gallery="browse">
                <HardDrive size={14} /> {s(lang, "browse")}
              </button>
              <IconBtn label={s(lang, "newFolder")} onClick={() => void newFolder()}>
                <FolderPlus size={15} />
              </IconBtn>
              <IconBtn label={s(lang, "refresh")} onClick={() => void load()} disabled={loading}>
                {loading ? <Spinner size={15} /> : <RefreshCw size={15} />}
              </IconBtn>
            </div>
            {error && (
              <div className="gal-error" role="alert">
                <AlertTriangle size={14} />
                <span>{error}</span>
                <button type="button" onClick={() => void load()}>
                  {s(lang, "retry")}
                </button>
              </div>
            )}
            <div className="gal-scroll" ref={area} onKeyDown={onKeyDown}>
              {visible.length === 0 ? (
                <div className="gal-center">
                  <TreePine size={34} className="gal-ph" />
                  <span>{s(lang, query ? "noHits" : projects.length || folder === EXAMPLES ? "empty" : "emptyLib")}</span>
                </div>
              ) : (
                <div className={view === "grid" ? "gal-grid" : "gal-list"} role="listbox" style={{ "--gal-size": `${size}px` } as React.CSSProperties}>
                  {visible.map((p) => (
                    <Item key={p.path} p={p} view={view} lang={lang} folders={folders} selected={selected === p.path} isCurrent={p.path === current} act={act} onSelect={() => setSelected(p.path)} />
                  ))}
                </div>
              )}
            </div>
          </section>
        </div>
        <DragOverlay dropAnimation={null}>
          {dragging && (
            <div className="gal-drag">
              <TreePine size={14} /> {dragging.name}
            </div>
          )}
        </DragOverlay>
      </DndContext>
    );
  };

  const renderTemplates = () => {
    if (!presets) {
      return error ? null : (
        <div className="gal-center">
          <Spinner size={22} />
          <span>{s(lang, "loadingTpl")}</span>
        </div>
      );
    }
    if (!presets.presets.length) return <div className="gal-center">{s(lang, "noTpl")}</div>;
    const groups = new Map<string, string[]>();
    for (const name of presets.presets) {
      const g = presets.categories ? (presets.categories[name] ?? s(lang, "other")) : "";
      groups.set(g, [...(groups.get(g) ?? []), name]);
    }
    return (
      <div className="gal-scroll gal-tpl">
        {[...groups].map(([g, names]) => (
          <section key={g || "all"}>
            {g && <h4 className="gal-group">{g}</h4>}
            <div className="gal-grid" style={{ "--gal-size": `${size}px` } as React.CSSProperties}>
              {names.map((name) => (
                <button key={name} type="button" className="gal-item grid gal-tpl-card" data-template={name} onClick={() => onNew(name)}>
                  <Thumb src={api.presetThumbUrl(name, 256)} />
                  <div className="gal-meta">
                    <span className="gal-name">{name}</span>
                  </div>
                </button>
              ))}
            </div>
          </section>
        ))}
      </div>
    );
  };

  return (
    <Modal open={open} onClose={onClose} title={s(lang, "title")} wide="xl" name="gallery">
      <div className="gal">
        <div className="gal-tabs" role="tablist">
          {(["projects", "templates"] as const).map((t) => (
            <button key={t} type="button" role="tab" aria-selected={tab === t} className={tab === t ? "on" : ""} data-gallery-tab={t} onClick={() => setTab(t)}>
              {s(lang, t)}
            </button>
          ))}
        </div>
        {tab === "projects" ? renderProjects() : renderTemplates()}
        {tab === "templates" && error && (
          <div className="gal-error" role="alert">
            <AlertTriangle size={14} />
            <span>{error}</span>
            <button type="button" onClick={() => void load()}>
              {s(lang, "retry")}
            </button>
          </div>
        )}
        {tab === "projects" && !data && error && (
          <div className="gal-error" role="alert">
            <AlertTriangle size={14} />
            <span>{error}</span>
            <button type="button" onClick={() => void load()}>
              {s(lang, "retry")}
            </button>
          </div>
        )}
        <div className="gal-status">
          {data ? `${projects.length} ${s(lang, "nProjects")} · ${folders.length} ${s(lang, "nFolders")} · ${s(lang, "workdir")}: ${data.root}` : ""}
        </div>
      </div>
    </Modal>
  );
}
