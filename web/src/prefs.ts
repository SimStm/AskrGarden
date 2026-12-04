// App preferences, kept in localStorage and validated with Zod on load (a broken or old value falls back to defaults).
import { useSyncExternalStore } from "react";
import { z } from "zod";

export const ViewportCfg = z.object({
  /** 0..n = mesh LOD, -1 = impostor */
  lod: z.number().int().min(-1).max(8).default(0),
  wireframe: z.boolean().default(false),
  skeleton: z.boolean().default(false),
  /** "" = shaded; r/g/b/a = one channel of the wind vertex data */
  channel: z.enum(["", "r", "g", "b", "a"]).default(""),
  view: z.enum(["persp", "front", "back", "left", "right", "top", "bottom"]).default("persp"),
  grid: z.boolean().default(true),
  shadows: z.boolean().default(true),
  background: z.enum(["dark", "light", "sky", "studio"]).default("dark"),
  turntable: z.boolean().default(false),
  blend: z.boolean().default(true),
  parallax: z.boolean().default(true),
  frames: z.boolean().default(false),
  compare: z.boolean().default(false),
  /** impostor debug panels (camera on the octahedron, atlas cells, frame, overlap, quad) */
  debug: z.boolean().default(false),
});
export type ViewportCfg = z.infer<typeof ViewportCfg>;
export const defaultViewport = (patch: Partial<ViewportCfg> = {}): ViewportCfg => ViewportCfg.parse(patch);

const Prefs = z.object({
  lang: z.enum(["pt", "en"]).default("pt"),
  theme: z.enum(["dark", "light", "system"]).default("dark"),
  accent: z.enum(["green", "blue", "amber", "violet"]).default("green"),
  density: z.enum(["comfortable", "compact"]).default("comfortable"),
  /** the dock layout tree; checked by layout.ts */
  layout: z.unknown().optional(),
  viewports: z.record(z.string(), ViewportCfg).default({}),
  graph: z
    .object({
      snap: z.boolean().default(true),
      minimap: z.boolean().default(true),
      /** the minimap folded to a small button (the user's last choice) */
      minimapCollapsed: z.boolean().default(false),
      edges: z.enum(["bezier", "smoothstep", "straight"]).default("bezier"),
      animated: z.boolean().default(true),
      background: z.enum(["dots", "lines", "cross", "none"]).default("dots"),
      previews: z.boolean().default(true),
    })
    .prefault({}),
  export: z
    .object({
      formats: z.array(z.string()).default(["glb"]),
      delivery: z.enum(["folder", "download"]).default("download"),
      archive: z.enum(["auto", "zip"]).default("auto"),
      textures: z.boolean().default(true),
      outDir: z.string().default(""),
      atlas: z.boolean().default(false),
      cards: z.number().int().min(0).max(4).default(0),
      cardPx: z.number().int().min(128).max(2048).default(512),
      cardsOnly: z.boolean().default(false),
      cardBack: z.boolean().default(false),
      impostor: z.boolean().default(false),
    })
    .prefault({}),
  gallery: z
    .object({
      view: z.enum(["grid", "list"]).default("grid"),
      sort: z.enum(["name", "modified", "folder"]).default("name"),
      size: z.number().min(96).max(320).default(168),
    })
    .prefault({}),
  inspector: z
    .object({
      closed: z.record(z.string(), z.boolean()).default({ advanced: true }),
      showKeys: z.boolean().default(false),
      inlineHelp: z.boolean().default(false),
    })
    .prefault({}),
  recent: z.array(z.string()).max(12).default([]),
  autosave: z.boolean().default(false),
  confirmUnsaved: z.boolean().default(true),
  /** wait this long after the last edit before rebuilding (ms) */
  rebuildDelay: z.number().min(0).max(2000).default(150),
});
export type Prefs = z.infer<typeof Prefs>;

const KEY = "treegen.prefs";

function read(): Prefs {
  let raw: unknown = {};
  try {
    raw = JSON.parse(localStorage.getItem(KEY) ?? "{}");
  } catch {
    raw = {};
  }
  const parsed = Prefs.safeParse(raw);
  if (parsed.success) return parsed.data;
  // keep what is valid, key by key, instead of dropping everything for one bad value
  const out: Record<string, unknown> = {};
  if (raw && typeof raw === "object") {
    for (const [k, v] of Object.entries(raw as object)) {
      if (Prefs.safeParse({ [k]: v }).success) out[k] = v;
    }
  }
  const again = Prefs.safeParse(out);
  return again.success ? again.data : Prefs.parse({});
}

let current: Prefs = (() => {
  const p = read();
  const oldLang = localStorage.getItem("treegen.lang"); // first version kept only the language
  if (oldLang === "en" || oldLang === "pt") {
    localStorage.removeItem("treegen.lang");
    return { ...p, lang: oldLang };
  }
  return p;
})();
const listeners = new Set<() => void>();

export function getPrefs(): Prefs {
  return current;
}

export function setPrefs(patch: Partial<Prefs> | ((p: Prefs) => Partial<Prefs>)): void {
  const delta = typeof patch === "function" ? patch(current) : patch;
  current = { ...current, ...delta };
  try {
    localStorage.setItem(KEY, JSON.stringify(current));
  } catch {
    /* storage full or blocked: the session still works */
  }
  listeners.forEach((l) => l());
}

export function resetPrefs(): void {
  current = Prefs.parse({});
  localStorage.removeItem(KEY);
  listeners.forEach((l) => l());
}

export function usePrefs(): Prefs {
  return useSyncExternalStore(
    (l) => {
      listeners.add(l);
      return () => listeners.delete(l);
    },
    () => current,
  );
}

export function pushRecent(path: string): void {
  setPrefs((p) => ({ recent: [path, ...p.recent.filter((r) => r !== path)].slice(0, 12) }));
}
