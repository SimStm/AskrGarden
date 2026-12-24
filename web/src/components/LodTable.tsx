// The LOD chain of the tree as a table: detail, the size on screen each LOD is used down to, and its triangles once
// built. Clicking a row shows that LOD in the 3D view.
import { Plus, RotateCcw, Trash2 } from "lucide-react";
import { t } from "../i18n";
import { MAX_LODS, addLod, removeLod, setDetail, setSize, suggestedSizes, type Chain } from "../lods";
import type { DocNode, Lang } from "../types";
import { NumberInput } from "./Fields";

const PERCENT = { kind: "float", min: 0, max: 100, step: 1, unit: "%" } as const;
const numbers = (v: unknown, d: number[]): number[] => (Array.isArray(v) ? v.filter((x) => typeof x === "number") : d);
const pct = (v: number) => +(v * 100).toFixed(2);

export default function LodTable({
  node,
  lang,
  shown,
  triangles,
  onShow,
  onParams,
}: {
  node: DocNode;
  lang: Lang;
  /** the LOD in the main 3D view */
  shown: number;
  /** of the LODs built so far */
  triangles: Record<number, number | undefined>;
  onShow: (lod: number) => void;
  onParams: (id: string, patch: Record<string, unknown>) => void;
}) {
  const chain: Chain = { lods: numbers(node.params.lods, [1, 0.5, 0.2]), sizes: numbers(node.params.lod_screen_sizes, []) };
  const impostor = !!(node.params.impostor as { enabled?: boolean } | undefined)?.enabled;
  const sizes = chain.sizes.length === chain.lods.length ? chain.sizes : suggestedSizes(chain.lods.length, impostor);
  const save = (c: Chain) => onParams(node.id, { lods: c.lods, lod_screen_sizes: c.sizes });
  return (
    <section className="pgroup" data-lod-table>
      <h3 className="static">{t(lang, "lodChain")}</h3>
      <div className="lod-table">
        <div className="lod-row head">
          <span />
          <span title={t(lang, "lodDetailHelp")}>{t(lang, "lodDetail")}</span>
          <span title={t(lang, "lodSizeHelp")}>{t(lang, "lodSize")}</span>
          <span>{t(lang, "triangles")}</span>
          <span />
        </div>
        {chain.lods.map((d, i) => (
          <div key={i} className={`lod-row${shown === i ? " on" : ""}`} data-lod-row={i}>
            <button type="button" className="chip-btn" title={t(lang, "lodShow")} aria-pressed={shown === i} onClick={() => onShow(i)}>
              {i}
            </button>
            <NumberInput value={pct(d)} spec={{ ...PERCENT, min: 1 }} slider={false} onChange={(v) => save(setDetail(chain, i, v / 100))} />
            <NumberInput value={pct(sizes[i])} spec={PERCENT} slider={false} onChange={(v) => save(setSize(chain, sizes, i, v / 100))} />
            <output>{triangles[i]?.toLocaleString(lang === "pt" ? "pt-BR" : "en") ?? "–"}</output>
            <button type="button" className="chip-btn icon" disabled={chain.lods.length < 2} title={t(lang, "delete")} data-lod-remove={i} onClick={() => save(removeLod(chain, i))}>
              <Trash2 size={12} />
            </button>
          </div>
        ))}
      </div>
      <div className="row-actions wrap">
        <button type="button" className="chip-btn" disabled={chain.lods.length >= MAX_LODS} data-lod-add onClick={() => save(addLod(chain))}>
          <Plus size={12} /> {t(lang, "lodAdd")}
        </button>
        {chain.sizes.length > 0 && (
          <button type="button" className="chip-btn" data-lod-suggested onClick={() => save({ ...chain, sizes: [] })}>
            <RotateCcw size={12} /> {t(lang, "lodSuggested")}
          </button>
        )}
      </div>
      <p className="hint">{t(lang, chain.sizes.length ? "lodOwnSizes" : "lodAutoSizes")}</p>
    </section>
  );
}
