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

export const api = {
  nodes: () => call<Catalog>("GET", "/api/nodes"),
  presets: () => call<{ presets: string[]; version: string; root: string }>("GET", "/api/presets"),
  newDoc: (preset: string, name?: string) => call<{ doc: TreeDoc }>("POST", "/api/new", { preset, name }),
  projects: () => call<{ projects: string[] }>("GET", "/api/projects"),
  files: (ext: string, project?: string) =>
    call<{ files: string[]; base: string }>("GET", "/api/files" + q({ ext, project })),
  open: (path: string) => call<{ path: string; doc: TreeDoc }>("GET", "/api/project" + q({ path })),
  save: (path: string, doc: TreeDoc) => call<{ path: string; saved: boolean }>("POST", "/api/project", { path, doc }),
  validate: (doc: TreeDoc) => call<{ ok: boolean; errors: Issue[] }>("POST", "/api/validate", { doc }),
  build: (doc: TreeDoc, path: string | null, lod: number, signal?: AbortSignal) =>
    call<BuildInfo>("POST", "/api/build", { doc, path, lod }, signal),
  glbUrl: (id: string) => `/api/blob/${id}`,
  impostor: (doc: TreeDoc, path: string | null, signal?: AbortSignal) =>
    call<ImpostorInfo>("POST", "/api/impostor", { doc, path }, signal),
  blobUrl: (id: string) => `/api/blob/${id}`,
  exportTree: (doc: TreeDoc, path: string | null, formats: string[], outDir?: string) =>
    call<{ out_dir: string; files: string[]; warnings: Issue[] }>("POST", "/api/export", {
      doc,
      path,
      formats,
      out_dir: outDir || undefined,
    }),
  importFile: (path: string, project: string | null) =>
    call<Record<string, unknown>>("POST", "/api/import", { path, project }),
};
