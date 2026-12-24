// The preview's tool bar: named groups (light, wind, what is shown, level of detail) that open a small panel, plus the
// picture and frame buttons. On a narrow preview only the icons stay (container query in styles.css).
import { Camera, Eye, Flame, Hand, Images, Layers, Leaf, PenLine, Scan, SunDim, Workflow, Wind } from "lucide-react";
import { Popover } from "radix-ui";
import type { ReactNode } from "react";
import { optionLabel, t } from "../i18n";
import { RENDER_MODES, type ViewportCfg } from "../prefs";
import { SEASONS } from "../seasons";
import type { ToolMode } from "../stemEdit";
import type { Lang } from "../types";
import { Spinner, Toggle } from "../ui";
import type { ImpostorView } from "./Viewport";

const CHANNELS = [
  { id: "r", what: "flutter" },
  { id: "g", what: "phase" },
  { id: "b", what: "bend" },
  { id: "a", what: "AO" },
] as const;
const BACKGROUNDS = ["scene", "dark", "light", "sky", "studio"] as const;

/** One row: label, range, readout. */
export function Slider({
  name,
  label,
  value,
  min,
  max,
  step,
  digits,
  suffix,
  onChange,
}: {
  name: string;
  label: string;
  value: number;
  min: number;
  max: number;
  step: number;
  digits: number;
  suffix?: string;
  onChange: (v: number) => void;
}) {
  return (
    <label className="sc-row">
      <span className="sc-label">{label}</span>
      <input
        type="range"
        data-scene={name}
        aria-label={label}
        min={min}
        max={max}
        step={step}
        value={value}
        style={{ "--fill": `${((value - min) / (max - min)) * 100}%` } as React.CSSProperties}
        onChange={(e) => onChange(Number(e.target.value))}
      />
      <output className="sc-val">
        {value.toFixed(digits)}
        {suffix}
      </output>
    </label>
  );
}

function Tool({ id, icon, label, on, children }: { id: string; icon: ReactNode; label: string; on?: boolean; children: ReactNode }) {
  return (
    <Popover.Root>
      <Popover.Trigger asChild>
        <button type="button" className={`vp-tool${on ? " on" : ""}`} title={label} data-vp-tool={id}>
          {icon}
          <span>{label}</span>
        </button>
      </Popover.Trigger>
      <Popover.Portal>
        <Popover.Content className="popover vp-pop" side="bottom" align="start" sideOffset={6} collisionPadding={8} data-vp-pop={id}>
          {children}
        </Popover.Content>
      </Popover.Portal>
    </Popover.Root>
  );
}

export function LightControls({ cfg, onCfg, fileLight, lang }: { cfg: ViewportCfg; onCfg: (patch: Partial<ViewportCfg>) => void; fileLight: boolean; lang: Lang }) {
  const offered = fileLight && cfg.background === "scene";
  const own = !(offered && cfg.fileLight);
  return (
    <>
      {offered && <Toggle checked={cfg.fileLight} onChange={(v) => onCfg({ fileLight: v })} label={t(lang, "fileLight")} data-vp="file-light" />}
      {own && (
        <>
          <Slider name="sunAzimuth" label={t(lang, "sunAzimuth")} value={cfg.sunAzimuth} min={0} max={360} step={1} digits={0} suffix="°" onChange={(v) => onCfg({ sunAzimuth: v })} />
          <Slider name="sunElevation" label={t(lang, "sunElevation")} value={cfg.sunElevation} min={5} max={85} step={1} digits={0} suffix="°" onChange={(v) => onCfg({ sunElevation: v })} />
          <Slider name="sunIntensity" label={t(lang, "sunIntensity")} value={cfg.sunIntensity} min={0.5} max={5} step={0.05} digits={2} onChange={(v) => onCfg({ sunIntensity: v })} />
        </>
      )}
      <Toggle checked={cfg.shadows} onChange={(v) => onCfg({ shadows: v })} label={t(lang, "shadows")} data-vp="shadows" />
      <Toggle checked={cfg.gizmo === "sun"} onChange={(v) => onCfg({ gizmo: v ? "sun" : "" })} label={t(lang, "gizmoSunDrag")} data-vp="gizmo-sun" />
      <h5>{t(lang, "background")}</h5>
      <div className="vp-choices" data-vp="background">
        {BACKGROUNDS.map((b) => (
          <button key={b} type="button" className={cfg.background === b ? "on" : ""} data-value={b} onClick={() => onCfg({ background: b })}>
            <span className={`bg-dot bg-${b}`} /> {t(lang, `bg_${b}`)}
          </button>
        ))}
      </div>
    </>
  );
}

export function WindControls({ cfg, onCfg, lang }: { cfg: ViewportCfg; onCfg: (patch: Partial<ViewportCfg>) => void; lang: Lang }) {
  return (
    <>
      <Toggle checked={cfg.wind} onChange={(v) => onCfg({ wind: v })} label={t(lang, "windAnimate")} data-scene="wind" />
      <Slider name="windStrength" label={t(lang, "windStrength")} value={cfg.windStrength} min={0} max={1} step={0.01} digits={2} onChange={(v) => onCfg({ windStrength: v })} />
      <Slider name="windGust" label={t(lang, "windGusts")} value={cfg.windGust} min={0} max={1} step={0.01} digits={2} onChange={(v) => onCfg({ windGust: v })} />
      <Slider name="windDir" label={t(lang, "windDir")} value={cfg.windDir} min={0} max={360} step={1} digits={0} suffix="°" onChange={(v) => onCfg({ windDir: v })} />
      <Toggle checked={cfg.gizmo === "wind"} onChange={(v) => onCfg({ gizmo: v ? "wind" : "" })} label={t(lang, "gizmoWindDrag")} data-vp="gizmo-wind" />
    </>
  );
}

const TOOLS: { id: ToolMode; icon: ReactNode }[] = [
  { id: "rules", icon: <Workflow size={14} /> },
  { id: "stem", icon: <Hand size={14} /> },
  { id: "draw", icon: <PenLine size={14} /> },
];

/** The season of the whole project, and what to do when no leaf knows about seasons yet. */
export interface SeasonControl {
  value: string;
  /** some material has rows for the seasons */
  ready: boolean;
  onPick: (season: string) => void;
  /** open the seasons of the leaf material, filled with a suggestion when it has none */
  onEdit?: () => void;
}

export default function ViewportBar({
  cfg,
  onCfg,
  fileLight,
  tool,
  onTool,
  season,
  lang,
  lodCount,
  impostor,
  baking,
  onBake,
  onFrame,
  onShot,
  status,
}: {
  cfg: ViewportCfg;
  onCfg: (patch: Partial<ViewportCfg>) => void;
  /** the tree brought its own light */
  fileLight: boolean;
  tool: ToolMode;
  onTool: (tool: ToolMode) => void;
  season: SeasonControl;
  lang: Lang;
  lodCount: number;
  impostor: ImpostorView | null;
  baking: boolean;
  onBake: () => void;
  onFrame: () => void;
  onShot: () => void;
  status: ReactNode;
}) {
  const isImp = cfg.lod === -1;
  const shown = cfg.wireframe || cfg.skeleton || cfg.turntable || cfg.channel !== "" || cfg.mode !== "lit";
  return (
    <div className="vp-tools">
      <div className="vp-tools-row">
        <div className="segmented vp-mode" role="radiogroup" aria-label={t(lang, "toolMode")}>
          {TOOLS.map((x) => (
            <button key={x.id} type="button" role="radio" aria-checked={tool === x.id} className={tool === x.id ? "on" : ""} title={t(lang, `tool_${x.id}_help`)} data-tool={x.id} onClick={() => onTool(x.id)}>
              {x.icon}
              <span>{t(lang, `tool_${x.id}`)}</span>
            </button>
          ))}
        </div>
        <span className="vp-tools-gap" />
        <Tool id="light" icon={<SunDim size={15} />} label={t(lang, "vpLight")} on={cfg.gizmo === "sun"}>
          <LightControls cfg={cfg} onCfg={onCfg} fileLight={fileLight} lang={lang} />
        </Tool>
        <Tool id="wind" icon={<Wind size={15} />} label={t(lang, "vpWind")} on={cfg.wind}>
          <WindControls cfg={cfg} onCfg={onCfg} lang={lang} />
        </Tool>
        <Tool id="season" icon={<Leaf size={15} />} label={season.value === "none" ? t(lang, "season") : optionLabel(lang, season.value)} on={season.value !== "none"}>
          <div className="vp-choices" data-vp="season" data-value={season.value}>
            {["none", ...SEASONS].map((s) => (
              <button key={s} type="button" className={season.value === s ? "on" : ""} data-value={s} onClick={() => season.onPick(s)}>
                {optionLabel(lang, s)}
              </button>
            ))}
          </div>
          <p className="muted vp-note">{t(lang, season.ready ? "seasonHelp" : "seasonMissing")}</p>
          {season.onEdit && (
            <button type="button" data-vp="season-edit" onClick={season.onEdit}>
              {t(lang, season.ready ? "seasonEdit" : "seasonSuggest")}
            </button>
          )}
        </Tool>
        <Tool id="show" icon={<Eye size={15} />} label={t(lang, "vpShow")} on={shown}>
          <h5>{t(lang, "renderMode")}</h5>
          <div className="vp-choices" data-vp="mode">
            {RENDER_MODES.map((m) => (
              <button key={m} type="button" className={cfg.mode === m && !cfg.channel ? "on" : ""} data-value={m} onClick={() => onCfg({ mode: m, channel: "" })}>
                {t(lang, `mode_${m}`)}
              </button>
            ))}
          </div>
          <h5>{t(lang, "vertexData")}</h5>
          <div className="vp-choices" data-vp="channel">
            {CHANNELS.map((ch) => (
              <button key={ch.id} type="button" className={cfg.channel === ch.id ? "on" : ""} data-vp-channel={ch.id} onClick={() => onCfg({ channel: cfg.channel === ch.id ? "" : ch.id })}>
                <b className={`ch-${ch.id}`}>{ch.id.toUpperCase()}</b> {ch.what === "phase" || ch.what === "bend" ? t(lang, ch.what) : ch.what}
              </button>
            ))}
          </div>
          <h5>{t(lang, "vpShowTitle")}</h5>
          <Toggle checked={cfg.wireframe} onChange={(v) => onCfg({ wireframe: v })} label={t(lang, "wireframe")} data-vp="wireframe" />
          <Toggle checked={cfg.skeleton} onChange={(v) => onCfg({ skeleton: v })} label={t(lang, "skeleton")} data-vp="skeleton" />
          <Toggle checked={cfg.grid} onChange={(v) => onCfg({ grid: v })} label={t(lang, "grid")} data-vp="grid" />
          <Toggle checked={cfg.scaleFigure} onChange={(v) => onCfg({ scaleFigure: v })} label={t(lang, "scaleFigure")} data-vp="scale" />
          <Toggle checked={cfg.turntable} onChange={(v) => onCfg({ turntable: v })} label={t(lang, "turntable")} data-vp="turntable" />
        </Tool>
        <Tool id="lod" icon={isImp ? <Images size={15} /> : <Layers size={15} />} label={isImp ? t(lang, "impostor") : `LOD ${cfg.lod}`} on={cfg.lod !== 0}>
          <div className="vp-choices" data-vp="lod" data-value={cfg.lod}>
            {Array.from({ length: lodCount }, (_, i) => (
              <button key={i} type="button" className={cfg.lod === i ? "on" : ""} data-vp-lod={i} onClick={() => onCfg({ lod: i })}>
                LOD {i}
              </button>
            ))}
            <button type="button" className={isImp ? "on" : ""} data-vp-lod={-1} onClick={() => onCfg({ lod: -1 })}>
              <Images size={13} /> {t(lang, "impostor")}
            </button>
          </div>
        </Tool>
        <span className="vp-tools-gap" />
        <button type="button" className="vp-tool" title={t(lang, "screenshot")} data-vp="screenshot" onClick={onShot}>
          <Camera size={15} />
          <span>{t(lang, "vpPhoto")}</span>
        </button>
        <button type="button" className="vp-tool" title={t(lang, "frame")} data-vp="frame" onClick={onFrame}>
          <Scan size={15} />
          <span>{t(lang, "vpFrame")}</span>
        </button>
        <span className="spacer" />
        {status}
      </div>
      {isImp && (
        <div className="vp-tools-row second">
          <button
            type="button"
            className={`bake-btn${impostor?.stale ? " stale" : ""}`}
            disabled={baking || !impostor?.stale}
            title={t(lang, baking ? "baking" : impostor?.stale ? "bakeStaleHelp" : "bakeFreshHelp")}
            onClick={onBake}
            data-imp="bake"
          >
            {baking ? <Spinner size={12} /> : <Flame size={13} />}
            {t(lang, impostor?.stale ? "bakeAgain" : "bakeUpToDate")}
          </button>
          {(["blend", "parallax", "frames", "compare", "debug"] as const).map((k) => (
            <label key={k}>
              <input type="checkbox" data-imp={k} checked={cfg[k]} onChange={(e) => onCfg({ [k]: e.target.checked })} />
              {t(lang, `imp_${k}`)}
            </label>
          ))}
        </div>
      )}
    </div>
  );
}
