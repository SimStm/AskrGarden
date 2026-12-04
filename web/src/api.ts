// Thin client for treegen/server.py. All geometry is made by the server (knowledge/rules/one-pipeline.md).
import type { ImpostorMeta } from "./impostor";
import type { BuildInfo, Catalog, Issue, TreeDoc } from "./types";

export interface ImpostorInfo {
  ok: boolean;
  errors?: Issue[];
  metadata: ImpostorMeta;
  base_color: string;
  normal_depth: string;
  server_ms: number;
}

export class ApiError extends Error {
  errors: Issue[];
  constructor(message: string, errors: Issue[] = []) {
    super(message);
    this.errors = errors;
  }
}

async function call<T>(method: "GET" | "POST", url: string, body?: unknown, signal?: AbortSignal): Promise<T> {
  const res = await fetch(url, {
    method,
    headers: body === undefined ? undefined : { "Content-Type": "application/json" },
    body: body === undefined ? undefined : JSON.stringify(body),
    signal,
  });
  const data = await res.json().catch(() => ({ error: `HTTP ${res.status}` }));
  if (!res.ok) throw new ApiError(data.error ?? `HTTP ${res.status}`, data.errors ?? []);
  return data as T;
}

const q = (o: Record<string, string | undefined>) =>
  "?" + new URLSearchParams(Object.entries(o).filter(([, v]) => v !== undefined) as [string, string][]).toString();

export interface GalleryProject {
  path: string;
  name: string;
  file: string;
  folder: string;
  species: string;
  modified: number;
  bytes: number;
  nodes: number;
  error?: string;
  /** one of the app's examples: opened as a starting point, saved elsewhere */
  example?: boolean;
}
export interface Gallery {
  /** the user's library folder (full path); `folder` of a project is relative to it */
  root: string;
  folders: string[];
  projects: GalleryProject[];
  examples: GalleryProject[];
  exists: boolean;
}
export interface Browse {
  dir: string;
  parent: string | null;
  /** the asked folder when it does not exist (then `dir` is its nearest existing parent) */
  missing: string | null;
  dirs: string[];
  files: { name: string; modified: number; bytes: number }[];
  places: { id: string; path: string; label?: string }[];
}
export interface ServerSettings {
  library: string;
  library_default: string;
  library_exists: boolean;
  library_fixed: boolean;
  root: string;
  examples: string | null;
  settings_file: string;
}
export interface ExportResult {
  delivery: "folder" | "download";
  out_dir?: string;
  files: string[];
  warnings: Issue[];
  download?: string;
  filename?: string;
  bytes?: number;
}
export interface ExportOptions {
  formats: string[];
  outDir?: string;
  textures: boolean;
  delivery: "folder" | "download";
  archive: "auto" | "zip";
  /** pack every material's maps into one texture set, with the UVs remapped */
  atlas?: boolean;
  /** crossed vegetation cards drawn from the tree: 0 = none, 1-4 planes */
  cards?: number;
  cardPx?: number;
  cardsOnly?: boolean;
}

export const api = {
  nodes: () => call<Catalog>("GET", "/api/nodes"),
  presets: () =>
    call<{ presets: string[]; version: string; root: string; library: string; categories?: Record<string, string> }>("GET", "/api/presets"),
  settings: () => call<ServerSettings>("GET", "/api/settings"),
  /** the folder where trees are saved and exported; "" = back to the default (Documents/AskrGarden) */
  setLibrary: (library: string) => call<ServerSettings>("POST", "/api/settings", { library }),
  /** one folder of this computer, for the file dialogs; `ext`: the files to list ("" = folders only) */
  browse: (dir: string, ext: string) => call<Browse>("GET", "/api/browse" + q({ dir: dir || undefined, ext: ext || undefined })),
  /** show a folder in the system's file manager */
  reveal: (path: string) => call<{ ok: boolean; path: string }>("POST", "/api/reveal", { path }),
  newDoc: (preset: string, name?: string) => call<{ doc: TreeDoc }>("POST", "/api/new", { preset, name }),
  projects: () => call<{ projects: string[] }>("GET", "/api/projects"),
  gallery: () => call<Gallery>("GET", "/api/gallery"),
  /** a rendered picture of a saved project; `v` (its modified time) busts the browser cache */
  thumbUrl: (path: string, v: number, size = 256) => "/api/thumb" + q({ path, size: String(size), v: String(Math.round(v)) }),
  presetThumbUrl: (preset: string, size = 256) => "/api/thumb" + q({ preset, size: String(size) }),
  fs: (op: "rename" | "move" | "duplicate" | "delete" | "mkdir", path: string, to?: string) =>
    call<{ ok: boolean; path: string; trashed?: string }>("POST", "/api/fs", { op, path, to }),
  files: (ext: string, project?: string) =>
    call<{ files: string[]; base: string }>("GET", "/api/files" + q({ ext, project })),
  /** URL of a file of the working folder; with `project`, the path is relative to that project's folder */
  fileUrl: (path: string, project?: string | null) => "/api/file" + q({ path, project: project ?? undefined }),
  upload: async (data: Blob, name: string, project: string | null, kind: "texture" | "mesh" | "manifest") => {
    const res = await fetch("/api/upload" + q({ name, project: project ?? "", kind }), { method: "POST", body: data });
    const out = await res.json().catch(() => ({ error: `HTTP ${res.status}` }));
    if (!res.ok) throw new ApiError(out.error ?? `HTTP ${res.status}`);
    return out as { path: string; root_path: string; bytes: number; reused: boolean };
  },
  open: (path: string) => call<{ path: string; doc: TreeDoc; example?: boolean }>("GET", "/api/project" + q({ path })),
  /** `from`: the file the document came from (null: never saved). Relative file paths are rewritten when the folder changes. */
  save: (path: string, doc: TreeDoc, from: string | null) =>
    call<{ path: string; saved: boolean; rewritten: number; copied?: string[]; doc?: TreeDoc }>("POST", "/api/project", { path, doc, from }),
  validate: (doc: TreeDoc) => call<{ ok: boolean; errors: Issue[] }>("POST", "/api/validate", { doc }),
  build: (doc: TreeDoc, path: string | null, lod: number, signal?: AbortSignal) =>
    call<BuildInfo>("POST", "/api/build", { doc, path, lod }, signal),
  glbUrl: (id: string) => `/api/blob/${id}`,
  impostor: (doc: TreeDoc, path: string | null, signal?: AbortSignal) =>
    call<ImpostorInfo>("POST", "/api/impostor", { doc, path }, signal),
  blobUrl: (id: string) => `/api/blob/${id}`,
  downloadUrl: (id: string, name: string) => `/api/blob/${id}` + q({ name }),
  exportTree: (doc: TreeDoc, path: string | null, o: ExportOptions) =>
    call<ExportResult>("POST", "/api/export", {
      doc,
      path,
      formats: o.formats,
      out_dir: o.outDir || undefined,
      textures: o.textures,
      delivery: o.delivery,
      archive: o.archive,
      atlas: !!o.atlas && o.textures,
      cards: o.cards && o.textures ? { planes: o.cards, px: o.cardPx ?? 512, only: !!o.cardsOnly } : undefined,
    }),
  importFile: (path: string, project: string | null) =>
    call<Record<string, unknown>>("POST", "/api/import", { path, project }),
};
