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
}
export interface Gallery {
  root: string;
  folders: string[];
  projects: GalleryProject[];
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
}

export const api = {
  nodes: () => call<Catalog>("GET", "/api/nodes"),
  presets: () =>
    call<{ presets: string[]; version: string; root: string; categories?: Record<string, string> }>("GET", "/api/presets"),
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
  open: (path: string) => call<{ path: string; doc: TreeDoc }>("GET", "/api/project" + q({ path })),
  /** `from`: the file the document came from (null: never saved). Relative file paths are rewritten when the folder changes. */
  save: (path: string, doc: TreeDoc, from: string | null) =>
    call<{ path: string; saved: boolean; rewritten: number; doc?: TreeDoc }>("POST", "/api/project", { path, doc, from }),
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
    }),
  importFile: (path: string, project: string | null) =>
    call<Record<string, unknown>>("POST", "/api/import", { path, project }),
};
