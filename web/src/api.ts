// Thin client for treegen/server.py. All geometry is made by the server (knowledge/rules/one-pipeline.md).
import type { CutAnswer, CutRow } from "./cutout";
import type { StemInfo } from "./stemEdit";
import type { ImpostorMeta } from "./impostor";
import type { BuildInfo, Catalog, Issue, TreeDoc } from "./types";

export interface ImpostorInfo {
  ok: boolean;
  errors?: Issue[];
  metadata: ImpostorMeta;
  base_color: string;
  normal_depth: string;
  server_ms: number;
  /** true: this is the previous bake of the project; the document changed since */
  stale?: boolean;
  /** true: baked now (false = read from the cache) */
  baked?: boolean;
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
  if (data.gpu_notice) window.dispatchEvent(new CustomEvent<GpuNotice>(GPU_NOTICE, { detail: data.gpu_notice }));
  return data as T;
}

/** Impostors left the graphics card for the cores: there is no card to use ("missing") or it stopped ("failed"). */
export interface GpuNotice {
  kind: "missing" | "failed";
  reason: string;
}
export const GPU_NOTICE = "askr:gpu-notice";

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
/** one file the pickers offer: `path` is what a document may store (relative to the project folder), null when the
 * project cannot reach it (it is then copied in by `adopt`); `abs` is its full path (previews, adopt) */
export interface PickerFile {
  path: string | null;
  abs: string;
}
export interface PickerGroup {
  id: "project" | "library" | "app";
  files: PickerFile[];
}
export type LibraryKind = "trees" | "bushes" | "grass";
export interface LibraryInfo {
  root: string;
  exists: boolean;
  kinds: Record<LibraryKind, { categories: { name: string; files: string[] }[]; files: string[]; suggestions: string[] }>;
}
/** Another SIMSDEV Forge app found on this computer (treegen/interop.py). */
export interface ForgeApp {
  slug: string;
  name: string;
  kind: string;
  root: string;
  found_by: string;
  version: string | null;
  /** answers the Forge app contract; null = not asked yet */
  contract: boolean | null;
  features: string[];
  problem: string | null;
}
export interface ForgeApps {
  registry: string;
  linked: Record<string, string>;
  apps: ForgeApp[];
}
/** The automatic backup of the open tree (treegen/draft.py). */
export interface Draft {
  exists: boolean;
  /** seconds since 1970 */
  saved?: number;
  name?: string;
  path?: string | null;
  example?: boolean;
  doc?: TreeDoc;
}
export interface ServerSettings {
  library: string;
  library_default: string;
  library_exists: boolean;
  library_fixed: boolean;
  root: string;
  examples: string | null;
  settings_file: string;
  /** processes that may draw impostors: what the person chose (0 = the app decides), what is used, what the machine has */
  cores: number;
  cores_used: number;
  cores_all: number;
  /** whether the graphics card draws the impostors */
  gpu: boolean;
  /** the saved PBrokkR location ("" = auto-detect) and what the server found with it */
  pbrgen: string;
  pbrgen_status: PbrgenStatus;
}
/** `GET /api/engines`: one engine support package. */
export interface EngineInfo {
  id: string;
  title: string;
  available: boolean;
  reason: string | null;
  files: number;
  project_path: string;
  detects: string;
}
/** `POST /api/engine-package`: where the package went. */
export interface EngineInstall {
  engine: string;
  mode: "project" | "folder" | "zip";
  path: string;
  files: number;
  detected_project: boolean;
  hint: string;
}
/** `GET /api/pbrgen`: is PBrokkR (installed program or source folder) found, and is a run in progress. */
export interface PbrgenStatus {
  found: boolean;
  path: string | null;
  source: "setting" | "env" | "sibling" | null;
  version: string | null;
  command: string | null;
  error: string | null;
  /** name of the environment variable that also points to it */
  env: string;
  kinds: string[];
  input_kinds: string[];
  kind_defaults: Record<string, Record<string, unknown>>;
  busy?: boolean;
  job?: { name: string; elapsed: number; tail: string } | null;
}
export interface PbrgenOption {
  key: string;
  type: "int" | "float" | "str";
  default: unknown;
  choices?: string[] | null;
  range?: [number, number] | null;
  help_en: string;
  help_pt: string;
  tip_en: string;
  tip_pt: string;
}
export interface PbrgenRunBody {
  project: string | null;
  source: string;
  kind: string;
  input_kind: string;
  name: string;
  preset?: string;
  options: Record<string, unknown>;
}
/** a failed PBrokkR run: the message and what it printed */
export class PbrgenRunError extends Error {
  log: string;
  constructor(message: string, log = "") {
    super(message);
    this.log = log;
  }
}
/** What a file opened from another format (for example SpeedTree) reported about the conversion. */
export type ImportedInfo = {
  kind: string;
  source: string;
  report: {
    generators?: unknown[];
    skipped?: unknown[];
    warnings?: string[];
    approximations?: string[];
  };
};

/** Body of `POST /api/pick`: the system's own open / save / choose-folder dialog. */
export interface PickNativeOptions {
  mode: "open" | "save" | "folder";
  title: string;
  /** folder to start in (full path) */
  dir?: string;
  /** suggested file name (save) */
  name?: string;
  /** file types: ".spm,.stt" style list or a single extension */
  ext?: string;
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
  /** render the back of each card plane as its own frame instead of mirroring the front */
  cardBack?: boolean;
  /** true / false: export the impostor or not, whatever the output node says; left out: as the node says */
  impostor?: boolean;
  /** how sharp to bake it: light, standard, high or max; left out: as the node says */
  impostorQuality?: string;
  /** how many trees of each size class to write; left out: the tree as it is */
  variants?: Record<string, number>;
  /** with format "spm": overwrite the original .spm file the tree was imported from (false / left out: new file) */
  spm_write_back?: boolean;
}

/** What `POST /api/texpack` answers: the unpacked pack and how to bind it (paths relative to the project folder). */
export interface TexturePack {
  name: string;
  kind: "bark" | "leaf" | "ground" | "generic";
  manifest: string;
  params: Record<string, unknown>;
  files: string[];
  folder: string;
  reused: boolean;
  notes: string[];
  skipped: string[];
}
export type PbrgenResult = TexturePack & { log: string; seconds: number; pbrgen: { version: string | null; path: string } };

/** Identifies this editor tab: the server cancels its previous preview build when a new one arrives. */
const CLIENT = Math.random().toString(36).slice(2) + Date.now().toString(36);

export const api = {
  nodes: () => call<Catalog>("GET", "/api/nodes"),
  presets: () =>
    call<{ presets: string[]; version: string; root: string; library: string; categories?: Record<string, string> }>("GET", "/api/presets"),
  settings: () => call<ServerSettings>("GET", "/api/settings"),
  /** the folder where trees are saved and exported; "" = back to the default (Documents/AskrGarden) */
  setCores: (cores: number) => call<ServerSettings>("POST", "/api/settings", { cores }),
  gpuNoticeRead: () => call<ServerSettings>("POST", "/api/settings", { gpu_notice_read: true }),
  setGpu: (gpu: boolean) => call<ServerSettings>("POST", "/api/settings", { gpu }),
  setLibrary: (library: string) => call<ServerSettings>("POST", "/api/settings", { library }),
  /** the other Forge apps of this computer; `probe` also asks each one its version (slower) */
  apps: (probe = false) => call<ForgeApps>("GET", "/api/apps" + q({ probe: probe ? "1" : undefined })),
  linkApp: (link: string) => call<ForgeApps & { added: ForgeApp }>("POST", "/api/apps", { link }),
  unlinkApp: (unlink: string) => call<ForgeApps>("POST", "/api/apps", { unlink }),
  draft: (doc = false) => call<Draft>("GET", "/api/draft" + q({ doc: doc ? "1" : undefined })),
  saveDraft: (doc: TreeDoc, path: string | null, example: boolean) => call<Draft>("POST", "/api/draft", { doc, path, example }),
  clearDraft: () => call<Draft>("POST", "/api/draft", { clear: true }),
  /** one folder of this computer, for the file dialogs; `ext`: the files to list ("" = folders only) */
  browse: (dir: string, ext: string) => call<Browse>("GET", "/api/browse" + q({ dir: dir || undefined, ext: ext || undefined })),
  /** the system's own file dialog; answers `{path}` (null = cancelled) or HTTP 501 when this machine has none */
  pickNative: (o: PickNativeOptions) => call<{ path: string | null }>("POST", "/api/pick", o),
  /** the engine support packages (unity, godot, unreal) and whether each ships in this build */
  engines: () => call<{ engines: EngineInfo[] }>("GET", "/api/engines"),
  /** install one into an engine project or folder, or write it as a zip */
  installEngine: (engine: string, dest: string, zip: boolean) => call<EngineInstall>("POST", "/api/engine-package", { engine, dest, zip }),
  /** show a folder in the system's file manager */
  reveal: (path: string) => call<{ ok: boolean; path: string }>("POST", "/api/reveal", { path }),
  /** the dock layouts saved in `<library>/layouts/` (`data` is the layout file, validated by the editor) */
  layouts: () => call<{ dir: string; layouts: { name: string; file: string; modified: number; data: unknown }[] }>("GET", "/api/layouts"),
  saveLayout: (name: string, layout: unknown) => call<{ name: string; file: string; created: boolean }>("POST", "/api/layouts", { name, layout }),
  deleteLayout: (name: string) => call<{ ok: boolean; name: string }>("POST", "/api/layouts/delete", { name }),
  renameLayout: (name: string, to: string) => call<{ ok: boolean; name: string; from: string }>("POST", "/api/layouts/rename", { name, to }),
  newDoc: (preset: string, name?: string) => call<{ doc: TreeDoc }>("POST", "/api/new", { preset, name }),
  projects: () => call<{ projects: string[] }>("GET", "/api/projects"),
  gallery: () => call<Gallery>("GET", "/api/gallery"),
  /** a rendered picture of a saved project; `v` (its modified time) busts the browser cache */
  thumbUrl: (path: string, v: number, size = 256) => "/api/thumb" + q({ path, size: String(size), v: String(Math.round(v)) }),
  presetThumbUrl: (preset: string, size = 256) => "/api/thumb" + q({ preset, size: String(size) }),
  fs: (op: "rename" | "move" | "duplicate" | "delete" | "mkdir", path: string, to?: string) =>
    call<{ ok: boolean; path: string; trashed?: string }>("POST", "/api/fs", { op, path, to }),
  files: (ext: string, project?: string) =>
    call<{ files: string[]; groups: PickerGroup[]; base: string }>("GET", "/api/files" + q({ ext, project })),
  /** copy a file the project cannot reach by a relative path into the project's folder; answers the path to store */
  adopt: (project: string | null, source: string) =>
    call<{ path: string; copied: boolean }>("POST", "/api/adopt", { project, source }),
  /** the library's kinds (trees, bushes, grass) with their category folders, for the Save dialog */
  library: () => call<LibraryInfo>("GET", "/api/library"),
  /** URL of a file of the working folder; with `project`, the path is relative to that project's folder */
  fileUrl: (path: string, project?: string | null) => "/api/file" + q({ path, project: project ?? undefined }),
  upload: async (data: Blob, name: string, project: string | null, kind: "texture" | "mesh" | "manifest" | "photo") => {
    const res = await fetch("/api/upload" + q({ name, project: project ?? "", kind }), { method: "POST", body: data });
    const out = await res.json().catch(() => ({ error: `HTTP ${res.status}` }));
    if (!res.ok) throw new ApiError(out.error ?? `HTTP ${res.status}`);
    return out as { path: string; root_path: string; bytes: number; reused: boolean };
  },
  /** import a texture pack (.pbrpack, or a .zip of a PBRGenerator manifest and its maps); `manifest` and `params` fill a pbr_material */
  texpack: async (data: Blob, name: string, project: string | null) => {
    const res = await fetch("/api/texpack" + q({ name, project: project ?? "" }), { method: "POST", body: data });
    const out = await res.json().catch(() => ({ error: `HTTP ${res.status}` }));
    if (!res.ok) throw new ApiError(out.error ?? `HTTP ${res.status}`);
    return out as TexturePack;
  },
  pbrgenStatus: () => call<PbrgenStatus>("GET", "/api/pbrgen"),
  pbrgenOptions: () => call<{ options: PbrgenOption[]; presets: string[] }>("GET", "/api/pbrgen/options"),
  /** where PBrokkR is ("" = find it again by itself) */
  setPbrgen: (pbrgen: string) => call<ServerSettings>("POST", "/api/settings", { pbrgen }),
  /** make a texture set from an image with PBrokkR; the request stays open until it finishes (progress: `pbrgenStatus`) */
  pbrgenRun: async (body: PbrgenRunBody) => {
    const res = await fetch("/api/pbrgen/run", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
    const out = await res.json().catch(() => ({ error: `HTTP ${res.status}` }));
    if (!res.ok) throw new PbrgenRunError(out.error ?? `HTTP ${res.status}`, out.log ?? "");
    return out as PbrgenResult;
  },
  open: (path: string) =>
    call<{ path: string | null; doc: TreeDoc; example?: boolean; imported?: ImportedInfo }>("GET", "/api/project" + q({ path })),
  /** `from`: the file the document came from (null: never saved). Relative file paths are rewritten when the folder changes. */
  save: (path: string, doc: TreeDoc, from: string | null) =>
    call<{ path: string; saved: boolean; rewritten: number; copied?: string[]; doc?: TreeDoc }>("POST", "/api/project", { path, doc, from }),
  /** Every stem of the full tree, for editing branches in the 3D view. */
  stems: (doc: TreeDoc, path: string | null, signal?: AbortSignal) => call<{ ok: boolean; stems?: StemInfo[]; errors?: Issue[] }>("POST", "/api/stems", { doc, path }, signal),
  /** The mesh of a leaf cutout, and its outline found in the picture (treegen/cutout.py). */
  cutout: (o: { doc: TreeDoc; path: string | null; node: string; region: number; row: CutRow | null; trace?: number; middle?: number }) => call<CutAnswer>("POST", "/api/cutout", o),
  validate: (doc: TreeDoc) => call<{ ok: boolean; errors: Issue[] }>("POST", "/api/validate", { doc }),
  build: (doc: TreeDoc, path: string | null, lod: number, signal?: AbortSignal, opts?: { draft?: boolean }) =>
    call<BuildInfo>("POST", "/api/build", { doc, path, lod, draft: !!opts?.draft, client: CLIENT }, signal),
  glbUrl: (id: string) => `/api/blob/${id}`,
  /** `bake: false` reuses the cached bake (the previous one, marked stale, after an edit); `true` bakes now */
  impostor: (doc: TreeDoc, path: string | null, bake: boolean, signal?: AbortSignal) =>
    call<ImpostorInfo>("POST", "/api/impostor", { doc, path, bake }, signal),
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
      impostor: o.impostor === undefined ? undefined : o.impostor && o.textures,
      impostor_quality: (o.impostor && o.textures && o.impostorQuality) || undefined,
      spm_write_back: !!o.spm_write_back,
      variants: o.variants,
      cards: o.cards && o.textures ? { planes: o.cards, px: o.cardPx ?? 512, only: !!o.cardsOnly, ...(o.cardBack ? { back: "render" } : {}) } : undefined,
    }),
  importFile: (path: string, project: string | null) =>
    call<Record<string, unknown>>("POST", "/api/import", { path, project }),
};
