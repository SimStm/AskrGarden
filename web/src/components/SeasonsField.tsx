// `pbr_material.seasons`: one row per season with another colour or picture for the leaves and how many are left.
import { ImagePlus, Sparkles, X } from "lucide-react";
import { useState } from "react";
import { hexToLinear, linearToHex } from "../color";
import { optionLabel, t } from "../i18n";
import { AMOUNT, SEASONS, SUGGESTED, hasSeasons, patchRow, rowsOf, type Season, type SeasonRow } from "../seasons";
import type { ParamSpec } from "../types";
import { NumberInput, TextureField, type FieldProps } from "./Fields";

const PERCENT = { kind: "float", min: 0, max: 100, step: 5, unit: "%" } as const;
const PICTURE = { name: "base_color", kind: "texture", default: null } as unknown as ParamSpec;

export default function SeasonsField({ value, lang, project, onChange }: FieldProps) {
  const rows = rowsOf(value);
  const [open, setOpen] = useState<Season | null>(null);
  return (
    <div className="seasons" data-seasons>
      {SEASONS.map((s) => {
        const row = rows[s] ?? {};
        const set = (patch: Partial<SeasonRow>) => onChange(patchRow(value, s, patch));
        const picture = open === s || !!row.base_color?.path;
        return (
          <div key={s} className="season" data-season-row={s}>
            <span className="season-name">{optionLabel(lang, s)}</span>
            <span className={`season-colour${row.color ? "" : " none"}`} title={t(lang, "seasonColour")}>
              <input type="color" aria-label={t(lang, "seasonColour")} value={row.color ? linearToHex(row.color) : "#7da34a"} onChange={(e) => set({ color: hexToLinear(e.target.value) })} />
            </span>
            {row.color ? (
              <>
                <NumberInput value={Math.round((row.amount ?? AMOUNT) * 100)} spec={PERCENT} slider={false} onChange={(v) => set({ amount: v / 100 })} />
                <button type="button" className="chip-btn icon" title={t(lang, "seasonNoColour")} data-season-act="plain" onClick={() => set({ color: undefined })}>
                  <X size={12} />
                </button>
              </>
            ) : (
              <span className="muted season-same">{t(lang, "seasonSame")}</span>
            )}
            <span className="season-keep" title={t(lang, "seasonKeepHelp")}>
              {t(lang, "seasonKeep")}
              <NumberInput value={Math.round((row.keep ?? 1) * 100)} spec={PERCENT} slider={false} onChange={(v) => set({ keep: v / 100 })} />
            </span>
            <button type="button" className={`chip-btn icon${picture ? " on" : ""}`} title={t(lang, "seasonPicture")} data-season-act="picture" onClick={() => setOpen(open === s ? null : s)}>
              <ImagePlus size={12} />
            </button>
            {picture && (
              <div className="season-picture">
                <TextureField spec={PICTURE} value={row.base_color ?? null} lang={lang} project={project} onChange={(v) => set({ base_color: v as SeasonRow["base_color"] })} />
              </div>
            )}
          </div>
        );
      })}
      {!hasSeasons(value) && (
        <button type="button" className="chip-btn" data-season-act="suggest" onClick={() => onChange(structuredClone(SUGGESTED))}>
          <Sparkles size={12} /> {t(lang, "seasonSuggest")}
        </button>
      )}
    </div>
  );
}
