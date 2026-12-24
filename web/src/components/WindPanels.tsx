// The wind workspace: ready conditions, a helper that suggests how a kind of tree moves, the gusts over time, and the
// sliders of the preview's wind. How the tree itself answers the wind is saved in the project (tree_output, "wind").
import { Leaf, Sprout, TreePalm, Trees, Wand2, Wind } from "lucide-react";
import { useEffect, useRef } from "react";
import { t, type StringKey } from "../i18n";
import type { ViewportCfg } from "../prefs";
import type { Lang } from "../types";
import { Slider } from "./ViewportBar";
import { windTimeOf } from "./Viewport";
import { CONDITIONS, TREE_KINDS, conditionOf, suggestWind, windAt, type Condition, type TreeKind, type WindProfile } from "./windModel";

const ICONS: Record<TreeKind, typeof Leaf> = { stiff: Trees, medium: Trees, supple: Leaf, palm: TreePalm, grass: Sprout };

export function ConditionsPanel({
  cfg,
  lang,
  height,
  onCfg,
  onProfile,
}: {
  cfg: ViewportCfg;
  lang: Lang;
  /** of the built tree, in metres */
  height: number;
  onCfg: (patch: Partial<ViewportCfg>) => void;
  onProfile: (p: WindProfile) => void;
}) {
  const now = cfg.wind ? conditionOf(cfg.windStrength, cfg.windGust) : null;
  return (
    <div className="list-panel" data-conditions-panel>
      {(Object.keys(CONDITIONS) as Condition[]).map((c) => (
        <div key={c} className={`ol-row${now === c ? " on" : ""}`}>
          <button type="button" className="ol-main" data-condition={c} onClick={() => onCfg({ ...CONDITIONS[c], wind: true, channel: "" })}>
            <Wind size={15} />
            <span className="ol-label">{t(lang, `wind_${c}` as StringKey)}</span>
            <span className="ol-fact">{Math.round(CONDITIONS[c].windStrength * 100)}%</span>
          </button>
        </div>
      ))}
      <h3>
        <Wand2 size={13} /> {t(lang, "windHelper")}
      </h3>
      <p className="muted ol-help">{t(lang, "windHelperHelp")}</p>
      {TREE_KINDS.map((k) => {
        const Icon = ICONS[k];
        return (
          <div key={k} className="ol-row">
            <button type="button" className="ol-main" data-tree-kind={k} onClick={() => onProfile(suggestWind(k, height))}>
              <Icon size={15} />
              <span className="ol-label">{t(lang, `kind_${k}` as StringKey)}</span>
            </button>
          </div>
        );
      })}
    </div>
  );
}

const SPAN = 24; // seconds on screen, a third of them already past

/** The wind that reaches the tree, second by second; the line in the middle is now. */
export function GustsPanel({ cfg, lang, view }: { cfg: ViewportCfg; lang: Lang; view: string }) {
  const canvas = useRef<HTMLCanvasElement>(null);
  const live = useRef(cfg);
  live.current = cfg;
  useEffect(() => {
    let raf = 0;
    let drawn = "";
    const draw = () => {
      raf = requestAnimationFrame(draw);
      const el = canvas.current;
      if (!el || !el.offsetParent) return; // hidden tab
      const { windStrength, windGust, wind } = live.current;
      const now = windTimeOf(view);
      const ratio = Math.min(window.devicePixelRatio, 2);
      const w = Math.round(el.clientWidth * ratio);
      const h = Math.round(el.clientHeight * ratio);
      const css = getComputedStyle(document.documentElement);
      const key = [w, h, now.toFixed(3), windStrength, windGust, wind, css.getPropertyValue("--accent")].join();
      if (key === drawn || !w || !h) return;
      drawn = key;
      if (el.width !== w || el.height !== h) {
        el.width = w;
        el.height = h;
      }
      const g = el.getContext("2d")!;
      const colour = (name: string) => css.getPropertyValue(name).trim();
      const pad = 26 * ratio;
      const top = 14 * ratio;
      const y = (v: number) => h - pad - (h - pad - top) * Math.min(v / 1.6, 1);
      const x = (s: number) => ((s + SPAN / 3) / SPAN) * w;
      g.clearRect(0, 0, w, h);
      g.font = `${11 * ratio}px "Segoe UI", system-ui, sans-serif`;
      g.lineWidth = ratio;
      g.strokeStyle = colour("--line");
      g.fillStyle = colour("--muted");
      for (const v of [0, 0.5, 1, 1.5]) {
        g.beginPath();
        g.moveTo(0, y(v));
        g.lineTo(w, y(v));
        g.stroke();
        g.fillText(`${Math.round(v * 100)}%`, 6 * ratio, y(v) - 4 * ratio);
      }
      for (let s = Math.ceil((now - SPAN / 3) / 4) * 4; s < now + (SPAN * 2) / 3; s += 4) {
        if (s >= 0) g.fillText(`${s} s`, x(s - now) + 3 * ratio, h - 8 * ratio);
      }
      const line = new Path2D();
      for (let px = 0; px <= w; px += 2 * ratio) {
        const v = windAt(now + (px / w) * SPAN - SPAN / 3, wind ? windStrength : 0, windGust);
        if (px) line.lineTo(px, y(v));
        else line.moveTo(px, y(v));
      }
      const under = new Path2D(line);
      under.lineTo(w, y(0));
      under.lineTo(0, y(0));
      g.fillStyle = colour("--accent-soft");
      g.fill(under);
      g.strokeStyle = colour("--accent");
      g.lineWidth = 2 * ratio;
      g.stroke(line);
      const v = windAt(now, wind ? windStrength : 0, windGust);
      g.strokeStyle = colour("--text");
      g.lineWidth = ratio;
      g.beginPath();
      g.moveTo(x(0), top / 2);
      g.lineTo(x(0), h - pad);
      g.stroke();
      g.fillStyle = colour("--text");
      g.beginPath();
      g.arc(x(0), y(v), 4 * ratio, 0, Math.PI * 2);
      g.fill();
      g.fillText(`${Math.round(v * 100)}%`, x(0) + 8 * ratio, Math.max(y(v) - 8 * ratio, 12 * ratio));
    };
    raf = requestAnimationFrame(draw);
    return () => cancelAnimationFrame(raf);
  }, [view]);
  return <canvas ref={canvas} className="gusts" role="img" aria-label={t(lang, "panel_gusts")} data-gusts />;
}

/** The preview's own wind: not saved in the tree. */
export function SceneWind({ cfg, lang, onCfg }: { cfg: ViewportCfg; lang: Lang; onCfg: (patch: Partial<ViewportCfg>) => void }) {
  return (
    <section className="pgroup" data-group="scene-wind">
      <h3 className="static">{t(lang, "vpWind")}</h3>
      <Slider name="windStrength" label={t(lang, "windStrength")} value={cfg.windStrength} min={0} max={1} step={0.01} digits={2} onChange={(v) => onCfg({ windStrength: v, wind: true })} />
      <Slider name="windDir" label={t(lang, "windDir")} value={cfg.windDir} min={0} max={360} step={1} digits={0} suffix="°" onChange={(v) => onCfg({ windDir: v })} />
      <Slider name="windGust" label={t(lang, "windGusts")} value={cfg.windGust} min={0} max={1} step={0.01} digits={2} onChange={(v) => onCfg({ windGust: v })} />
    </section>
  );
}
