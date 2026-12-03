// One 3D preview panel: its own LOD, view angle and display options (kept in the preferences), over a shared build.
import { Box, Camera, GitBranch, Grid3x3, RotateCw, Scan, Sun } from "lucide-react";
import { DropdownMenu } from "radix-ui";
import { useEffect, useState } from "react";
import { api } from "../api";
import { t } from "../i18n";
import type { ViewportCfg } from "../prefs";
import type { BuildInfo, Lang } from "../types";
import { IconBtn, Spinner } from "../ui";
import Viewport, { frameView, snapshotView, type ImpostorView } from "./Viewport";

const VIEWS = ["persp", "front", "back", "left", "right", "top"] as const;
const BACKGROUNDS = ["dark", "light", "sky", "studio"] as const;

export default function ViewportPanel({
  id,
  cfg,
  onCfg,
  info,
  busy,
  failed,
  impostor,
  baking,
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
    <div className="viewport" data-status={failed ? "error" : working ? "building" : "ready"} data-viewport={id}>
      <Viewport
        id={id}
        glbUrl={info?.glb ? api.glbUrl(info.glb) : null}
        skeleton={info?.skeleton}
        wireframe={cfg.wireframe}
        showSkeleton={cfg.skeleton}
        channel={cfg.channel}
        impostor={isImp ? impostor : null}
        impostorOptions={{ blend: cfg.blend, parallax: cfg.parallax, frames: cfg.frames, compare: cfg.compare }}
        view={cfg.view}
        grid={cfg.grid}
        shadows={cfg.shadows}
        background={cfg.background}
        turntable={cfg.turntable}
      />
      <div className="vp-bar">
        <span className={`status ${failed ? "error" : working ? "building" : "ready"}`}>
          {working && <Spinner size={11} />}
          {failed ? t(lang, "errors") : busy ? t(lang, "building") : isImp && baking ? t(lang, "baking") : t(lang, "ready")}
        </span>
        <select value={cfg.lod} onChange={(e) => onCfg({ lod: +e.target.value })} title="LOD" data-vp="lod">
          {Array.from({ length: lodCount }, (_, i) => (
            <option key={i} value={i}>
              LOD{i}
            </option>
          ))}
          <option value={-1}>{t(lang, "impostor")}</option>
        </select>
        <select value={cfg.view} onChange={(e) => onCfg({ view: e.target.value as ViewportCfg["view"] })} title={t(lang, "view")} data-vp="view">
          {VIEWS.map((v) => (
            <option key={v} value={v}>
              {t(lang, `view_${v}`)}
            </option>
          ))}
        </select>
        <select
          value={cfg.channel}
          onChange={(e) => onCfg({ channel: e.target.value as ViewportCfg["channel"] })}
          title={t(lang, "vertexData")}
          data-vp="channel"
        >
          <option value="">{t(lang, "shaded")}</option>
          <option value="r">R · flutter</option>
          <option value="g">G · {t(lang, "phase")}</option>
          <option value="b">B · {t(lang, "bend")}</option>
          <option value="a">A · AO</option>
        </select>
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
          {(["blend", "parallax", "frames", "compare"] as const).map((k) => (
            <label key={k}>
              <input type="checkbox" data-imp={k} checked={cfg[k]} onChange={(e) => onCfg({ [k]: e.target.checked })} />
              {t(lang, `imp_${k}`)}
            </label>
          ))}
        </div>
      )}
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
