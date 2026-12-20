// One 3D preview panel: its own LOD, view angle and display options (kept in the preferences), over a shared build.
import { Box, Camera, Contrast, Flame, GitBranch, Grid3x3, Images, Layers, RotateCw, Ruler, Scan, Sun, SunDim, Wind } from "lucide-react";
import { DropdownMenu } from "radix-ui";
import { useEffect, useState } from "react";
import { api } from "../api";
import { t } from "../i18n";
import type { ViewportCfg } from "../prefs";
import type { BuildInfo, Lang } from "../types";
import { IconBtn, Spinner } from "../ui";
import AxisGizmo from "./AxisGizmo";
import ImpostorDebug from "./ImpostorDebug";
import ScenePanel from "./ScenePanel";
import Viewport, { frameView, snapshotView, type ImpostorView } from "./Viewport";

// one channel of the wind vertex data per button: letter, colour class and what it holds
const CHANNELS = [
  { id: "r", what: "flutter" },
  { id: "g", what: "phase" },
  { id: "b", what: "bend" },
  { id: "a", what: "AO" },
] as const;
const BACKGROUNDS = ["scene", "dark", "light", "sky", "studio"] as const;

export default function ViewportPanel({
  id,
  cfg,
  onCfg,
  info,
  busy,
  failed,
  impostor,
  baking,
  onBake,
  lodCount,
  lang,
  name,
}: {
  id: string;
  cfg: ViewportCfg;
  onCfg: (patch: Partial<ViewportCfg>) => void;
  info: BuildInfo | undefined;
  busy: boolean;
  failed: boolean;
  impostor: ImpostorView | null;
  baking: boolean;
  /** bake the impostor again (it is cached; an edit only marks it stale) */
  onBake: () => void;
  lodCount: number;
  lang: Lang;
  name: string;
}) {
  const lodStats = info?.stats?.lods?.[0];
  const isImp = cfg.lod === -1;
  // a spinner only when the wait is noticeable, so quick rebuilds do not flicker
  const working = busy || (isImp && baking);
  const [slow, setSlow] = useState(false);
  useEffect(() => {
    if (!working) return setSlow(false);
    const timer = window.setTimeout(() => setSlow(true), 250);
    return () => window.clearTimeout(timer);
  }, [working]);

  const shot = () => {
    const url = snapshotView(id);
    if (!url) return;
    const a = document.createElement("a");
    a.href = url;
    a.download = `${name || "tree"}_${cfg.view}.png`;
    a.click();
  };

  return (
    <div
      className="viewport"
      data-status={failed ? "error" : working ? "building" : "ready"}
      data-viewport={id}
      data-impostor={isImp || undefined}
      data-draft={info?.draft || undefined}
    >
      <Viewport
        id={id}
        glbUrl={info?.glb ? api.glbUrl(info.glb) : null}
        skeleton={info?.skeleton}
        wireframe={cfg.wireframe}
        showSkeleton={cfg.skeleton}
        channel={cfg.channel}
        impostor={isImp ? impostor : null}
        impostorOptions={{ blend: cfg.blend, parallax: cfg.parallax, frames: cfg.frames, compare: cfg.compare, quad: cfg.debug }}
        view={cfg.view}
        grid={cfg.grid}
        shadows={cfg.shadows}
        background={cfg.background}
        turntable={cfg.turntable}
        gizmo={cfg.gizmo}
        sunAzimuth={cfg.sunAzimuth}
        sunElevation={cfg.sunElevation}
        sunIntensity={cfg.sunIntensity}
        windDir={cfg.windDir}
        windStrength={cfg.windStrength}
        wind={cfg.wind}
        scaleFigure={cfg.scaleFigure}
        lang={lang}
        onCfg={onCfg}
      />
      <div className="vp-top">
      <div className="vp-bar">
        <span className={`status ${failed ? "error" : working ? "building" : "ready"}`}>
          {working && <Spinner size={11} />}
          {failed ? t(lang, "errors") : busy ? t(lang, "building") : isImp && baking ? t(lang, "baking") : t(lang, "ready")}
        </span>
        <span className="vp-seg" role="radiogroup" aria-label="LOD" data-vp="lod" data-value={cfg.lod}>
          <Layers size={13} className="vp-seg-lead" />
          {Array.from({ length: lodCount }, (_, i) => (
            <IconBtn key={i} label={`LOD${i}`} active={cfg.lod === i} data-vp-lod={i} onClick={() => onCfg({ lod: i })}>
              <b>{i}</b>
            </IconBtn>
          ))}
          <IconBtn label={t(lang, "impostor")} active={isImp} data-vp-lod={-1} onClick={() => onCfg({ lod: -1 })}>
            <Images size={14} />
          </IconBtn>
        </span>
        <span className="vp-seg" role="radiogroup" aria-label={t(lang, "vertexData")} data-vp="channel" data-value={cfg.channel}>
          <IconBtn label={t(lang, "shaded")} active={cfg.channel === ""} data-vp-channel="" onClick={() => onCfg({ channel: "" })}>
            <Contrast size={14} />
          </IconBtn>
          {CHANNELS.map((ch) => (
            <IconBtn
              key={ch.id}
              label={`${t(lang, "vertexData")}: ${ch.id.toUpperCase()} · ${ch.what === "phase" || ch.what === "bend" ? t(lang, ch.what) : ch.what}`}
              active={cfg.channel === ch.id}
              data-vp-channel={ch.id}
              onClick={() => onCfg({ channel: ch.id })}
            >
              <b className={`ch-${ch.id}`}>{ch.id.toUpperCase()}</b>
            </IconBtn>
          ))}
        </span>
        <span className="vp-seg" role="group" aria-label={t(lang, "gizmoSun")} data-vp="gizmo" data-value={cfg.gizmo}>
          <IconBtn
            label={t(lang, "gizmoSun")}
            active={cfg.gizmo === "sun"}
            data-vp="gizmo-sun"
            onClick={() => onCfg({ gizmo: cfg.gizmo === "sun" ? "" : "sun" })}
          >
            <SunDim size={14} />
          </IconBtn>
          <IconBtn
            label={t(lang, "gizmoWind")}
            active={cfg.gizmo === "wind"}
            data-vp="gizmo-wind"
            onClick={() => onCfg({ gizmo: cfg.gizmo === "wind" ? "" : "wind" })}
          >
            <Wind size={14} />
          </IconBtn>
        </span>
        <span className="vp-icons">
          <IconBtn label={t(lang, "wireframe")} active={cfg.wireframe} data-vp="wireframe" onClick={() => onCfg({ wireframe: !cfg.wireframe })}>
            <Box size={14} />
          </IconBtn>
          <IconBtn label={t(lang, "skeleton")} active={cfg.skeleton} data-vp="skeleton" onClick={() => onCfg({ skeleton: !cfg.skeleton })}>
            <GitBranch size={14} />
          </IconBtn>
          <IconBtn label={t(lang, "grid")} active={cfg.grid} data-vp="grid" onClick={() => onCfg({ grid: !cfg.grid })}>
            <Grid3x3 size={14} />
          </IconBtn>
          <IconBtn label={t(lang, "shadows")} active={cfg.shadows} data-vp="shadows" onClick={() => onCfg({ shadows: !cfg.shadows })}>
            <Sun size={14} />
          </IconBtn>
          <IconBtn label={t(lang, "scaleFigure")} active={cfg.scaleFigure} data-vp="scale" onClick={() => onCfg({ scaleFigure: !cfg.scaleFigure })}>
            <Ruler size={14} />
          </IconBtn>
          <IconBtn label={t(lang, "turntable")} active={cfg.turntable} data-vp="turntable" onClick={() => onCfg({ turntable: !cfg.turntable })}>
            <RotateCw size={14} />
          </IconBtn>
          <DropdownMenu.Root>
            <DropdownMenu.Trigger asChild>
              <button type="button" className="icon-btn" aria-label={t(lang, "background")} title={t(lang, "background")} data-vp="background">
                <span className={`bg-dot bg-${cfg.background}`} />
              </button>
            </DropdownMenu.Trigger>
            <DropdownMenu.Portal>
              <DropdownMenu.Content className="menu" sideOffset={4}>
                {BACKGROUNDS.map((b) => (
                  <DropdownMenu.Item key={b} className="menu-item" onSelect={() => onCfg({ background: b })}>
                    <span className={`bg-dot bg-${b}`} /> {t(lang, `bg_${b}`)}
                  </DropdownMenu.Item>
                ))}
              </DropdownMenu.Content>
            </DropdownMenu.Portal>
          </DropdownMenu.Root>
          <IconBtn label={t(lang, "frame")} data-vp="frame" onClick={() => frameView(id, cfg.view)}>
            <Scan size={14} />
          </IconBtn>
          <IconBtn label={t(lang, "screenshot")} data-vp="screenshot" onClick={shot}>
            <Camera size={14} />
          </IconBtn>
        </span>
      </div>
      {isImp && (
        <div className="vp-bar second">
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
      <AxisGizmo id={id} lang={lang} onView={(view) => onCfg({ view })} />
      {cfg.gizmo && <ScenePanel cfg={cfg} onCfg={onCfg} lang={lang} />}
      </div>
      {isImp && impostor && cfg.debug && <ImpostorDebug id={id} impostor={impostor} lang={lang} blend={cfg.blend} parallax={cfg.parallax} />}
      {slow && (
        <div className="vp-loading" data-loading>
          <Spinner size={22} />
          <span>{isImp && baking ? t(lang, "baking") : t(lang, "building")}</span>
        </div>
      )}
      {isImp && impostor && (
        <div className="stats impostor-stats" data-bake-ms={impostor.meta.bake_ms}>
          {t(lang, "impostor")} {impostor.meta.grid}×{impostor.meta.grid} · {impostor.meta.frame_px} px · {impostor.meta.card_triangles}{" "}
          {t(lang, "triangles")} (card) · {impostor.meta.bake_ms} ms
        </div>
      )}
      {info?.stats && (
        <div className="stats" data-triangles={lodStats?.triangles ?? 0}>
          {lodStats?.vertices?.toLocaleString()} {t(lang, "vertices")} · {lodStats?.triangles?.toLocaleString()} {t(lang, "triangles")}
        </div>
      )}
    </div>
  );
}
