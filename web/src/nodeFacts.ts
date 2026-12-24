// The one line that tells a node from another of its type: how many, how long, how big. Used by the graph's cards and
// the Scene panel.
import { optionLabel, t } from "./i18n";
import type { DocNode, Lang } from "./types";

const num = (v: unknown): number | null =>
  typeof v === "number" ? v : v && typeof v === "object" && typeof (v as { value?: unknown }).value === "number" ? (v as { value: number }).value : null;

export function factOf(n: DocNode, lang: Lang): string {
  const p = n.params;
  const fmt = (v: number, d = 1) => v.toLocaleString(lang === "pt" ? "pt-BR" : "en", { maximumFractionDigits: d });
  const facts: string[] = [];
  if (n.type === "pbr_material") {
    if (p.alpha_mode === "mask") facts.push(t(lang, "factCutout"));
    const size = num(p.tile_size_m);
    if (!facts.length && size) facts.push(`${fmt(size, 2)} m`);
  } else if (n.type === "tree_output") {
    if (Array.isArray(p.lods)) facts.push(`${p.lods.length} LOD${p.lods.length === 1 ? "" : "s"}`);
    if ((p.impostor as { enabled?: boolean } | undefined)?.enabled) facts.push("impostor");
  } else {
    const count = num(p.count);
    const length = num(p.length);
    const size = num(p.size);
    if (count) facts.push(fmt(count));
    if (typeof p.attractors === "number") facts.push(`${fmt(p.attractors)} ${t(lang, "factPoints")}`);
    if (length) facts.push(`${fmt(length)} m`);
    if (size && !length) facts.push(`${fmt(size, 2)} m`);
    if (!facts.length) {
      for (const k of ["shape", "card", "select", "direction"]) {
        if (typeof p[k] === "string" && p[k] !== "all" && p[k] !== "newest_level") {
          facts.push(optionLabel(lang, p[k] as string));
          break;
        }
      }
    }
  }
  return facts.slice(0, 2).join(" · ");
}
