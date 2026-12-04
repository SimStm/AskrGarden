// Texture packs: one .pbrpack (or a .zip of a PBRGenerator manifest and its maps) fills a PBR material in one step.
// The server unpacks it (POST /api/texpack); the node's params come back ready to set. Format: knowledge/product/textures-and-materials.md.
import { api, type TexturePack } from "./api";
import { invalidateFiles } from "./components/Fields";
import { t } from "./i18n";
import type { Lang } from "./types";
import { toast } from "./ui";

export const isTexturePack = (f: File) => /\.(pbrpack|zip)$/i.test(f.name);

/** Everything a pack sets on a pbr_material node: the manifest path plus the params it brings. */
export const packParams = (pack: TexturePack): Record<string, unknown> => ({ pbrgen_manifest: pack.manifest, ...pack.params });

/** "manifest, name = bark_ropes, tile_size_m = 0.8, …" */
export function describeSet(pack: TexturePack): string {
  const short = (v: unknown) => (typeof v === "string" || typeof v === "number" || typeof v === "boolean" ? String(v) : Array.isArray(v) ? `${v.length}×` : "…");
  return Object.entries(packParams(pack))
    .map(([k, v]) => (k === "pbrgen_manifest" ? "manifest" : `${k} = ${short(v)}`))
    .join(", ");
}

/** Upload a pack and unpack it next to the project. Errors become a toast and `null`. */
export async function uploadTexturePack(file: File, project: string | null): Promise<TexturePack | null> {
  try {
    const pack = await api.texpack(file, file.name, project);
    invalidateFiles();
    return pack;
  } catch (e) {
    toast((e as Error).message, "error");
    return null;
  }
}

/** The toast after a pack was applied to node `id`. */
export function toastPackApplied(lang: Lang, id: string, pack: TexturePack): void {
  toast(`${t(lang, "packImported")} (${id}, ${pack.kind}): ${t(lang, "packSets")} ${describeSet(pack)}`, "ok");
  for (const n of pack.notes.slice(0, 2)) toast(n, "info");
}
