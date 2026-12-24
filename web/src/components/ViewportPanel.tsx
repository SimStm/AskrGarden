// One 3D preview panel: its own LOD, view angle and display options (kept in the preferences), over a shared build.
import { Leaf, X } from "lucide-react";
import { useEffect, useMemo, useState } from "react";
import { api } from "../api";
import { t } from "../i18n";
import type { ViewportCfg } from "../prefs";
import type { ToolMode } from "../stemEdit";
import type { BoneRow, BuildInfo, FileLight, Lang } from "../types";
import { Spinner } from "../ui";
import AxisGizmo from "./AxisGizmo";
import ImpostorDebug from "./ImpostorDebug";
import Viewport, { frameView, snapshotView, type ImpostorView } from "./Viewport";
import ViewportBar, { type SeasonControl } from "./ViewportBar";
import type { StemEvents, StemState } from "./viewportStems";
import type { WindProfile } from "./windModel";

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
  treeKey,
  wind,
  note,
  bones,
  bone,
  fileLight,
  edit,
  editEvents,
  onTool,
  season,
  onLeaves,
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
  /** changes when another tree is opened */
  treeKey: string;
  wind: WindProfile;
  /** what the corner says instead of the size of the tree (the wind workspace) */
  note?: string;
  /** the exported bones, while their panel is in front, and the first one of the chosen branch */
  bones?: BoneRow[];
  bone?: number | null;
  /** the light an imported tree was saved with */
  fileLight?: FileLight | null;
  /** editing branches by hand */
  edit: StemState;
  editEvents: StemEvents;
  onTool: (tool: ToolMode) => void;
  season: SeasonControl;
  onLeaves: (on: boolean) => void;
}) {
  const tool = edit.tool;
  const lodStats = info?.stats?.lods?.[0];
  const isImp = cfg.lod === -1;
  const height = useMemo(() => Math.max(0, ...(info?.skeleton ?? []).flatMap((s) => s.points.map((q) => q[1]))), [info?.skeleton]);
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
      <ViewportBar
        cfg={cfg}
        onCfg={onCfg}
        fileLight={!!fileLight}
        tool={tool}
        onTool={onTool}
        season={season}
        lang={lang}
        lodCount={lodCount}
        impostor={impostor}
        baking={baking}
        onBake={onBake}
        onFrame={() => frameView(id, cfg.view)}
        onShot={shot}
        status={
          <span className={`status ${failed ? "error" : working ? "building" : "ready"}`}>
            {working && <Spinner size={11} />}
            {failed ? t(lang, "errors") : busy ? t(lang, "building") : isImp && baking ? t(lang, "baking") : t(lang, "ready")}
          </span>
        }
      />
      <div className="vp-stage">
      <Viewport
        id={id}
        treeKey={treeKey}
        glbUrl={info?.glb ? api.glbUrl(info.glb) : null}
        skeleton={info?.skeleton}
        wireframe={cfg.wireframe}
        showSkeleton={cfg.skeleton}
        mode={cfg.mode}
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
        fileLight={cfg.fileLight ? fileLight : null}
        windDir={cfg.windDir}
        windStrength={cfg.windStrength}
        windGust={cfg.windGust}
        windProfile={wind}
        wind={cfg.wind && !bones}
        scaleFigure={cfg.scaleFigure}
        lang={lang}
        onCfg={onCfg}
        bones={bones}
        bone={bone}
        edit={edit}
        editEvents={editEvents}
      />
      <div className="vp-top">
      <AxisGizmo id={id} lang={lang} onView={(view) => onCfg({ view })} />
        {tool !== "rules" && (
          <div className="vp-hint vp-edit" data-vp="edit-hint">
            <span>{t(lang, tool === "stem" ? (edit.stem ? "toolStemHelp" : "toolStemPick") : "toolDrawHelp")}</span>
            <button type="button" className={edit.leaves ? "on" : ""} title={t(lang, "toolLeaves")} aria-pressed={edit.leaves} data-vp="edit-leaves" onClick={() => onLeaves(!edit.leaves)}>
              <Leaf size={13} /> {t(lang, "toolLeaves")}
            </button>
          </div>
        )}
        {cfg.gizmo && tool === "rules" && (
          <button type="button" className="vp-hint" data-vp="gizmo-off" onClick={() => onCfg({ gizmo: "" })}>
            {t(lang, cfg.gizmo === "sun" ? "gizmoSunHelp" : "gizmoWindHelp")} <X size={12} />
          </button>
        )}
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
          {note ? `${note} · ` : ""}
          {lodStats?.triangles?.toLocaleString(lang === "pt" ? "pt-BR" : "en")} {t(lang, "triangles")}
          {info.skeleton && height > 0 ? ` · ${height.toLocaleString(lang === "pt" ? "pt-BR" : "en", { maximumFractionDigits: 1 })} m` : ""}
          {isImp ? "" : ` · LOD ${cfg.lod}`}
        </div>
      )}
      </div>
    </div>
  );
}
