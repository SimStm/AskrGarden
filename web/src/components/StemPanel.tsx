// The "Branch" tab of the properties: the numbers of the stem chosen in the 3D view, and what was changed by hand so far.
import { Eye, EyeOff, RotateCcw, Spline, Trash2, Workflow } from "lucide-react";
import type { ReactNode } from "react";
import { t, tr, type StringKey } from "../i18n";
import { changeOf, stemLength, stemName, type EditRow, type StemChange, type StemInfo } from "../stemEdit";
import type { Lang, Text } from "../types";
import { NumberInput } from "./Fields";

export interface StemPanelProps {
  lang: Lang;
  stem: StemInfo | undefined;
  /** the hand edits of the node that grew it, or null when that node takes none */
  rows: EditRow[] | null;
  /** name of that node */
  label: Text | undefined;
  /** hand edits of the whole tree */
  total: number;
  onChange: (patch: Partial<StemChange>, key: string) => void;
  onRemove: () => void;
  onClear: () => void;
  onNode: (id: string) => void;
}

const NUMBERS = [
  { key: "at", min: 0, max: 1, step: 0.005 },
  { key: "turn", min: -180, max: 180, step: 1 },
  { key: "tilt", min: -90, max: 90, step: 1 },
  { key: "length", min: 0.1, max: 3, step: 0.01 },
  { key: "radius", min: 0.1, max: 4, step: 0.01 },
] as const;

export default function StemPanel({ lang, stem, rows, label, total, onChange, onRemove, onClear, onNode }: StemPanelProps) {
  const n = (v: number, digits: number) => v.toLocaleString(lang === "pt" ? "pt-BR" : "en", { maximumFractionDigits: digits });
  const foot = total > 0 && (
    <section className="pgroup">
      <h3 className="static">{t(lang, "editsTitle")}</h3>
      <div className="param">
        <span className="param-label" data-edits-total={total}>
          {total} {t(lang, total === 1 ? "editsOne" : "editsMany")}
        </span>
        <button type="button" onClick={onClear} data-stem-act="clear">
          <RotateCcw size={13} /> {t(lang, "editsClear")}
        </button>
      </div>
    </section>
  );
  if (!stem) {
    return (
      <div className="insp-empty">
        <div className="empty-state" data-stem-panel="">
          <Spline size={26} />
          <h3>{t(lang, "stemNone")}</h3>
          <p className="muted">{t(lang, "stemNoneHelp")}</p>
          <ul className="tips">
            <li>{t(lang, "stemTipBend")}</li>
            <li>{t(lang, "stemTipDraw")}</li>
            <li>{t(lang, "stemTipDelete")}</li>
          </ul>
        </div>
        {foot}
      </div>
    );
  }
  const name = stemName(stem.path);
  const change = rows ? changeOf(rows, stem.path) : null;
  const now: Record<(typeof NUMBERS)[number]["key"], number> = { at: change?.at ?? stem.at, turn: change?.turn ?? 0, tilt: change?.tilt ?? 0, length: change?.length ?? 1, radius: change?.radius ?? 1 };
  const row = (key: (typeof NUMBERS)[number]["key"], field: ReactNode) => (
    <div key={key} className="param" data-stem-param={key}>
      <div className="param-label">
        <span className={change?.[key] !== undefined ? "modified" : ""} title={t(lang, `stem_${key}_help` as StringKey)}>
          {t(lang, `stem_${key}` as StringKey)}
        </span>
        <span className="param-tools">
          {change?.[key] !== undefined && (
            <button type="button" className="reset-btn" title={t(lang, "resetDefault")} aria-label={t(lang, "resetDefault")} onClick={() => onChange({ [key]: undefined }, key)}>
              <RotateCcw size={11} />
            </button>
          )}
        </span>
      </div>
      <div className="param-field">{field}</div>
    </div>
  );
  return (
    <div data-stem-panel={stem.path}>
      <div className="insp-head cat-generators">
        <div className="insp-title">
          <h2>
            {label ? tr(lang, label) : name.node} {name.number}
          </h2>
          <code>{stem.path}</code>
        </div>
        {(name.drawn || stem.hidden) && <span className="badge">{t(lang, stem.hidden ? "stemHidden" : "stemDrawn")}</span>}
      </div>
      <dl className="tree-facts">
        <dt>{t(lang, "stem_length")}</dt>
        <dd>{n(stemLength(stem), 2)} m</dd>
        <dt>{t(lang, "stemBase")}</dt>
        <dd>{n(stem.radii[0] * 200, 1)} cm</dd>
      </dl>
      {!rows ? (
        <p className="muted">{t(lang, "stemFixed")}</p>
      ) : (
        <section className="pgroup">
          <h3 className="static">{t(lang, "stemByHand")}</h3>
          {NUMBERS.filter((x) => x.key !== "at" || stem.parent >= 0).map((x) =>
            row(x.key, <NumberInput value={Math.round(now[x.key] * 1000) / 1000} spec={{ kind: "float", min: x.min, max: x.max, step: x.step, unit: x.key === "turn" || x.key === "tilt" ? "°" : "" }} onChange={(v) => onChange({ [x.key]: v }, x.key)} />),
          )}
          <div className="row-actions wrap">
            <button type="button" disabled={!change?.bend?.length} onClick={() => onChange({ bend: undefined }, "bend")} data-stem-act="unbend">
              <Spline size={13} /> {t(lang, "stemUnbend")}
            </button>
            {stem.hidden && !name.drawn ? (
              <button type="button" onClick={() => onChange({ hide: change?.hide ? undefined : false }, "hide")} data-stem-act="show">
                <Eye size={13} /> {t(lang, "stemShow")}
              </button>
            ) : (
              <button type="button" className="danger" onClick={onRemove} data-stem-act="remove">
                {name.drawn ? <Trash2 size={13} /> : <EyeOff size={13} />} {t(lang, name.drawn ? "stemDelete" : "stemHide")}
              </button>
            )}
          </div>
        </section>
      )}
      <div className="row-actions">
        <button type="button" onClick={() => onNode(stem.node)} data-stem-act="node">
          <Workflow size={13} /> {t(lang, "stemNode")}
        </button>
      </div>
      {foot}
    </div>
  );
}
