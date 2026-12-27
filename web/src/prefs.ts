// App preferences, kept in localStorage and validated with Zod on load (a broken or old value falls back to defaults).
import { useSyncExternalStore } from "react";
import { z } from "zod";

/** how the preview draws the surfaces: lit, or one part of the material at a time */
export const RENDER_MODES = ["lit", "color", "normals", "ao", "uv", "parts"] as const;

export const ViewportCfg = z.object({
  /** 0..n = mesh LOD, -1 = impostor */
  lod: z.number().int().min(-1).max(8).default(0),
  wireframe: z.boolean().default(false),
  skeleton: z.boolean().default(false),
  mode: z.enum(RENDER_MODES).default("lit"),
  /** "" = shaded; r/g/b/a = one channel of the wind vertex data */
  channel: z.enum(["", "r", "g", "b", "a"]).default(""),
  view: z.enum(["persp", "front", "back", "left", "right", "top", "bottom"]).default("persp"),
  grid: z.boolean().default(true),
  shadows: z.boolean().default(true),
  /** "scene" = sky gradient, matte ground and soft sun shadows; the others are flat studio looks */
  background: z.enum(["scene", "dark", "light", "sky", "studio"]).default("scene"),
  turntable: z.boolean().default(false),
  /** scene handle shown in the preview: "" none, "sun" light direction, "wind" wind direction */
  gizmo: z.enum(["", "sun", "wind"]).default(""),
  /** degrees, 0 = +Z, 90 = +X */
  sunAzimuth: z.number().default(35),
  /** degrees above the horizon, 5..85 */
  sunElevation: z.number().default(45),
  sunIntensity: z.number().default(2.8),
  /** light an imported tree with the sun and sky of its .spm file (scene background) */
  fileLight: z.boolean().default(true),
  /** degrees the wind blows towards, 0 = +Z, 90 = +X */
  windDir: z.number().default(30),
  /** 0..1 */
  windStrength: z.number().default(0.35),
  /** 0 = steady, 1 = the wind drops to nothing between gusts */
  windGust: z.number().default(0.5),
  /** animate the tree with the wind vertex data (off, or a debug channel, keeps it still) */
  wind: z.boolean().default(true),
  /** the 1.8 m human figure and the height ruler beside the tree */
  scaleFigure: z.boolean().default(true),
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
  /** the workspace on screen */
  workspace: z.enum(["model", "materials", "wind"]).default("model"),
  /** each workspace's dock layout tree; checked by layout.ts */
  layouts: z.record(z.string(), z.unknown()).default({}),
  /** the one layout of the versions before the workspaces: offered in View > Layout */
  layout: z.unknown().optional(),
  viewports: z.record(z.string(), ViewportCfg).default({}),
  graph: z
    .object({
      snap: z.boolean().default(true),
      minimap: z.boolean().default(true),
      /** the minimap folded to a small button (the user's last choice) */
      minimapCollapsed: z.boolean().default(true),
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
      /** how sharp the impostor is baked; "" = as the output node says */
      impostorQuality: z.enum(["", "light", "standard", "high", "max"]).default(""),
      /** several trees in size classes instead of one */
      severalTrees: z.boolean().default(false),
      variants: z
        .object({
          sapling: z.number().int().min(0).max(8).default(1),
          young: z.number().int().min(0).max(8).default(2),
          mature: z.number().int().min(0).max(8).default(3),
          dead: z.number().int().min(0).max(8).default(1),
        })
        .prefault({}),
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
  /** show the welcome window when the editor opens without a project */
  welcome: z.boolean().default(true),
  autosave: z.boolean().default(false),
  confirmUnsaved: z.boolean().default(true),
  /** wait this long after the last edit before rebuilding (ms) */
  rebuildDelay: z.number().min(0).max(2000).default(150),
  /** show a fast low-detail draft build while editing, then the full build */
  livePreview: z.boolean().default(true),
  /** one-time migration flag: the old stored default background "dark" became "scene"; set once, never again */
  sceneV2: z.boolean().default(false),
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
  let p = read();
  const oldLang = localStorage.getItem("treegen.lang"); // first version kept only the language
  if (oldLang === "en" || oldLang === "pt") {
    localStorage.removeItem("treegen.lang");
    p = { ...p, lang: oldLang };
  }
  if (!p.sceneV2) {
    // One-time migration: the old default background was "dark", so stored previews that still have it move to the
    // new "scene" look. The flag is saved as true, so choosing "dark" afterwards is kept on the next load.
    const viewports: Record<string, ViewportCfg> = {};
    for (const [id, vp] of Object.entries(p.viewports)) viewports[id] = vp.background === "dark" ? { ...vp, background: "scene" } : vp;
    p = { ...p, sceneV2: true, viewports };
    try {
      localStorage.setItem(KEY, JSON.stringify(p));
    } catch {
      /* storage full or blocked: the migration still applies to this session */
    }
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
  current = { ...Prefs.parse({}), sceneV2: true };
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
