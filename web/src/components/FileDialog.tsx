// Open / save / choose-folder dialog over the folders of this computer. The server lists them (GET /api/browse): the
// editor runs on the user's own machine, so this plays the part of the system's file dialog.
import { ArrowUp, Clock, FileText, Folder, FolderPlus, HardDrive, Home, Monitor, Download, Library, Sprout, FolderOpen } from "lucide-react";
import { useCallback, useEffect, useRef, useState, useSyncExternalStore, type ReactNode } from "react";
import { api, type Browse } from "../api";
import { getPrefs } from "../prefs";
import type { Lang } from "../types";
import { IconBtn, Modal, Spinner, confirmBox, promptBox } from "../ui";

const S = {
  folderLabel: { pt: "Pasta", en: "Folder" },
  name: { pt: "Nome do arquivo", en: "File name" },
  up: { pt: "Pasta acima", en: "Up one folder" },
  newFolder: { pt: "Nova pasta", en: "New folder" },
  folderName: { pt: "Nome da nova pasta", en: "New folder name" },
  empty: { pt: "Pasta vazia.", en: "Empty folder." },
  noFiles: { pt: "Nenhuma árvore nesta pasta.", en: "No trees in this folder." },
  cancel: { pt: "Cancelar", en: "Cancel" },
  save: { pt: "Salvar", en: "Save" },
  open: { pt: "Abrir", en: "Open" },
  choose: { pt: "Usar esta pasta", en: "Use this folder" },
  replaceTitle: { pt: "Substituir o arquivo?", en: "Replace the file?" },
  replaceMsg: { pt: "Já existe um arquivo com este nome nesta pasta.", en: "A file with this name already exists in this folder." },
  replace: { pt: "Substituir", en: "Replace" },
  willCreate: { pt: "Esta pasta será criada:", en: "This folder will be created:" },
  library: { pt: "Minhas árvores", en: "My trees" },
  documents: { pt: "Documentos", en: "Documents" },
  desktop: { pt: "Área de trabalho", en: "Desktop" },
  downloads: { pt: "Downloads", en: "Downloads" },
  home: { pt: "Pasta pessoal", en: "Home" },
  examples: { pt: "Exemplos", en: "Examples" },
  ok: { pt: "OK", en: "OK" },
} as const;
const s = (lang: Lang, k: keyof typeof S) => S[k][lang];

export type PickOptions = {
  mode: "save" | "open" | "folder";
  title: string;
  /** folder to start in (full path); empty: the user's library */
  dir?: string;
  /** suggested file name (save) */
  name?: string;
  /** file extensions to list, for example ".askrgarden,.treegen.json"; a saved name with none of them gets the first */
  ext?: string;
  /** try the system's own file dialog first (POST /api/pick); falls back to the editor's dialog when it is not available */
  native?: boolean;
};
type Pick = PickOptions & { id: number; resolve: (v: string | null) => void };

let picks: Pick[] = [];
const listeners = new Set<() => void>();
const emit = () => listeners.forEach((l) => l());
let pickId = 0;

/** Ask for a file or a folder of this computer; resolves with its full path (forward slashes) or null.
 * With `native`, the operating system's own picker is tried first; if the server cannot show one (HTTP 501) the
 * editor's dialog takes over. */
export function pickPath(o: PickOptions): Promise<string | null> {
  if (!o.native) return pickPathInApp(o);
  const { native: _native, ...req } = o;
  return api
    .pickNative(req)
    .then((r) => (r.path ? r.path.replace(/\\/g, "/") : null))
    .catch(() => pickPathInApp(o));
}

/** The editor's own file dialog over GET /api/browse (the fallback when the system's picker is not available). */
export function pickPathInApp(o: PickOptions): Promise<string | null> {
  return new Promise((resolve) => {
    picks = [...picks, { ...o, id: ++pickId, resolve }];
    emit();
  });
}

export const isAbsPath = (p: string) => /^([A-Za-z]:[\\/]|[\\/])/.test(p);
export const joinDir = (dir: string, name: string) => (dir.endsWith("/") ? dir + name : `${dir}/${name}`);
export const dirName = (p: string) => {
  const x = p.replace(/\\/g, "/");
  const i = x.lastIndexOf("/");
  return i < 0 ? "" : /^[A-Za-z]:$/.test(x.slice(0, i)) ? x.slice(0, i + 1) : x.slice(0, i) || "/";
};

const PLACE_ICONS: Record<string, ReactNode> = {
  library: <Sprout size={14} />,
  documents: <Library size={14} />,
  desktop: <Monitor size={14} />,
  downloads: <Download size={14} />,
  home: <Home size={14} />,
  examples: <Clock size={14} />,
  drive: <HardDrive size={14} />,
};

export function FileDialogHost() {
  const list = useSyncExternalStore(
    (l) => {
      listeners.add(l);
      return () => listeners.delete(l);
    },
    () => picks,
  );
  const a = list[0];
  return a ? <FileDialog key={a.id} pick={a} /> : null;
}

function FileDialog({ pick }: { pick: Pick }) {
  const lang = getPrefs().lang;
  const ext = pick.ext ?? "";
  const [data, setData] = useState<Browse | null>(null);
  const [dirText, setDirText] = useState(pick.dir ?? "");
  const [name, setName] = useState(pick.name ?? "");
  const [selected, setSelected] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const nameInput = useRef<HTMLInputElement>(null);

  const go = useCallback(
    async (dir: string) => {
      setLoading(true);
      setError(null);
      try {
        const list = () => api.browse(dir, pick.mode === "folder" ? "" : ext);
        // one retry: a kept-alive connection can go stale between two requests (for example right after a failed pick)
        const r = await list().catch(list);
        setData(r);
        setDirText(r.missing ?? r.dir);
        setSelected(null);
      } catch (e) {
        setError((e as Error).message);
      } finally {
        setLoading(false);
      }
    },
    [ext, pick.mode],
  );

  useEffect(() => {
    void go(pick.dir ?? "");
    if (pick.mode === "save") window.setTimeout(() => nameInput.current?.select(), 60);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const done = (v: string | null) => {
    picks = picks.filter((x) => x.id !== pick.id);
    emit();
    pick.resolve(v);
  };

  /** the folder the dialog is "in": what was typed when it does not exist yet (it is created on save) */
  const here = data ? (data.missing ?? data.dir) : dirText;

  const accept = async (fileName?: string) => {
    if (!data) return;
    if (pick.mode === "folder") return done(here);
    let n = (fileName ?? name).trim();
    if (!n) return;
    if (pick.mode === "open") {
      return done(isAbsPath(n) ? n.replace(/\\/g, "/") : joinDir(data.dir, n));
    }
    const exts = ext.toLowerCase().split(",").filter(Boolean);
    if (exts.length && !exts.some((e) => n.toLowerCase().endsWith(e))) n += exts[0];
    if (isAbsPath(n)) return done(n.replace(/\\/g, "/")); // a full path typed in the name box
    n = n.replace(/[\\/:*?"<>|]/g, "_");
    if (!data.missing && data.files.some((f) => f.name.toLowerCase() === n.toLowerCase())) {
      const ok = await confirmBox({ title: s(lang, "replaceTitle"), message: `${n}. ${s(lang, "replaceMsg")}`, ok: s(lang, "replace"), cancel: s(lang, "cancel"), danger: true });
      if (!ok) return;
    }
    done(joinDir(here, n));
  };

  const newFolder = async () => {
    if (!data) return;
    const v = await promptBox({ title: s(lang, "newFolder"), message: s(lang, "folderName"), value: "", ok: s(lang, "ok"), cancel: s(lang, "cancel") });
    const clean = v?.trim().replace(/[\\/:*?"<>|]/g, "_");
    if (!clean) return;
    try {
      const r = await api.fs("mkdir", joinDir(here, clean));
      await go(isAbsPath(r.path) ? r.path : joinDir(here, clean));
    } catch (e) {
      setError((e as Error).message);
    }
  };

  const okLabel = pick.mode === "save" ? s(lang, "save") : pick.mode === "open" ? s(lang, "open") : s(lang, "choose");
  const canAccept = !!data && (pick.mode === "folder" || !!(pick.mode === "open" ? selected : name.trim()));

  return (
    <Modal
      open
      name="file"
      wide="lg"
      onClose={() => done(null)}
      title={pick.title}
      footer={
        <>
          {pick.mode === "save" && (
            <label className="fd-name">
              <span>{s(lang, "name")}</span>
              <input
                ref={nameInput}
                value={name}
                data-file="name"
                onChange={(e) => setName(e.target.value)}
                onKeyDown={(e) => e.key === "Enter" && void accept()}
              />
            </label>
          )}
          {pick.mode !== "save" && <span className="spacer" />}
          <button type="button" onClick={() => done(null)} data-file="cancel">
            {s(lang, "cancel")}
          </button>
          <button type="button" className="primary" disabled={!canAccept} onClick={() => void accept(pick.mode === "open" ? (selected ?? undefined) : undefined)} data-file="ok">
            {okLabel}
          </button>
        </>
      }
    >
      <div className="fd">
        <aside className="fd-places">
          {(data?.places ?? []).map((p) => (
            <button key={p.id + p.path} type="button" className={`fd-place${here === p.path ? " on" : ""}`} onClick={() => void go(p.path)} title={p.path} data-place={p.id}>
              {PLACE_ICONS[p.id] ?? <Folder size={14} />}
              <span>{p.label ?? s(lang, p.id as keyof typeof S)}</span>
            </button>
          ))}
        </aside>
        <section className="fd-main">
          <div className="fd-bar">
            <IconBtn label={s(lang, "up")} disabled={!data?.parent} onClick={() => data?.parent && void go(data.parent)}>
              <ArrowUp size={15} />
            </IconBtn>
            <input
              className="fd-dir"
              value={dirText}
              aria-label={s(lang, "folderLabel")}
              data-file="dir"
              spellCheck={false}
              onChange={(e) => setDirText(e.target.value)}
              onKeyDown={(e) => e.key === "Enter" && isAbsPath(dirText.trim()) && void go(dirText.trim())}
            />
            {loading && <Spinner />}
            <IconBtn label={s(lang, "newFolder")} onClick={() => void newFolder()} disabled={!data}>
              <FolderPlus size={15} />
            </IconBtn>
          </div>
          {error && <p className="error-line">{error}</p>}
          {data?.missing && (
            <p className="muted fd-note">
              {s(lang, "willCreate")} <code>{data.missing}</code>
            </p>
          )}
          <div className="fd-list" role="listbox">
            {data && !data.missing && (
              <>
                {data.dirs.map((d) => (
                  <div key={"d:" + d} role="option" aria-selected={false} tabIndex={0} className="fd-row dir" data-dir={d} onDoubleClick={() => void go(joinDir(data.dir, d))} onKeyDown={(e) => e.key === "Enter" && void go(joinDir(data.dir, d))}>
                    <Folder size={15} />
                    <span>{d}</span>
                  </div>
                ))}
                {pick.mode !== "folder" &&
                  data.files.map((f) => (
                    <div
                      key={"f:" + f.name}
                      role="option"
                      aria-selected={selected === f.name}
                      tabIndex={0}
                      className={`fd-row file${selected === f.name ? " on" : ""}`}
                      data-file-row={f.name}
                      onClick={() => {
                        setSelected(f.name);
                        if (pick.mode === "save") setName(f.name);
                      }}
                      onDoubleClick={() => void accept(f.name)}
                      onKeyDown={(e) => e.key === "Enter" && void accept(f.name)}
                    >
                      <FileText size={15} />
                      <span>{f.name}</span>
                      <small>{new Date(f.modified * 1000).toLocaleDateString(lang === "pt" ? "pt-BR" : "en-US")}</small>
                    </div>
                  ))}
                {!data.dirs.length && (pick.mode === "folder" || !data.files.length) && (
                  <div className="fd-empty">
                    <FolderOpen size={26} />
                    {s(lang, pick.mode === "open" ? "noFiles" : "empty")}
                  </div>
                )}
              </>
            )}
          </div>
        </section>
      </div>
    </Modal>
  );
}
