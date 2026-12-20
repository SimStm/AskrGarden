// Floating panel shown while a scene handle is active in the preview: sliders for the light and the wind, so the
// same values can be set by dragging in the 3D view or here.
import { SunDim, Wind, X } from "lucide-react";
import { t } from "../i18n";
import type { ViewportCfg } from "../prefs";
import type { Lang } from "../types";

// one row: label, range, readout
function Slider({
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
        onChange={(e) => onChange(Number(e.target.value))}
      />
      <output className="sc-val">
        {value.toFixed(digits)}
        {suffix}
      </output>
    </label>
  );
}

export default function ScenePanel({
  cfg,
  onCfg,
  lang,
}: {
  cfg: ViewportCfg;
  onCfg: (patch: Partial<ViewportCfg>) => void;
  lang: Lang;
}) {
  const sun = cfg.gizmo === "sun";
  return (
    <div className="vp-scene" data-scene-panel data-scene-mode={cfg.gizmo}>
      <div className="sc-head">
        {sun ? <SunDim size={13} /> : <Wind size={13} />}
        <b>{t(lang, sun ? "gizmoSun" : "gizmoWind")}</b>
        <span className="spacer" />
        <label className="sc-check" title={t(lang, "windAnimate")}>
          <input type="checkbox" data-scene="wind" checked={cfg.wind} onChange={(e) => onCfg({ wind: e.target.checked })} />
          {t(lang, "windAnimate")}
        </label>
        <button
          type="button"
          className="icon-btn small"
          aria-label={t(lang, "close")}
          title={t(lang, "close")}
          data-scene="close"
          onClick={() => onCfg({ gizmo: "" })}
        >
          <X size={13} />
        </button>
      </div>
      {sun ? (
        <>
          <Slider
            name="sunAzimuth"
            label={t(lang, "sunAzimuth")}
            value={cfg.sunAzimuth}
            min={0}
            max={360}
            step={1}
            digits={0}
            suffix="°"
            onChange={(v) => onCfg({ sunAzimuth: v })}
          />
          <Slider
            name="sunElevation"
            label={t(lang, "sunElevation")}
            value={cfg.sunElevation}
            min={5}
            max={85}
            step={1}
            digits={0}
            suffix="°"
            onChange={(v) => onCfg({ sunElevation: v })}
          />
          <Slider
            name="sunIntensity"
            label={t(lang, "sunIntensity")}
            value={cfg.sunIntensity}
            min={0.5}
            max={5}
            step={0.05}
            digits={2}
            onChange={(v) => onCfg({ sunIntensity: v })}
          />
          <p className="sc-hint">{t(lang, "gizmoSunHelp")}</p>
        </>
      ) : (
        <>
          <Slider
            name="windDir"
            label={t(lang, "windDir")}
            value={cfg.windDir}
            min={0}
            max={360}
            step={1}
            digits={0}
            suffix="°"
            onChange={(v) => onCfg({ windDir: v })}
          />
          <Slider
            name="windStrength"
            label={t(lang, "windStrength")}
            value={cfg.windStrength}
            min={0}
            max={1}
            step={0.01}
            digits={2}
            onChange={(v) => onCfg({ windStrength: v })}
          />
          <p className="sc-hint">{t(lang, "gizmoWindHelp")}</p>
        </>
      )}
    </div>
  );
}
