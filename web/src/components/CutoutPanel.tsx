// "Cutout and mesh": the mesh a leaf card is made of, drawn over the picture of the leaf. The rows are edited in
// cutout.ts; the server makes the triangles and finds outlines (treegen/cutout.py).
import { ImageOff, Maximize, Minus, MousePointer2, MoveVertical, Plus, Spline, Split } from "lucide-react";
import { useCallback, useEffect, useRef, useState, type ReactNode } from "react";
import { api } from "../api";
import { BASE, TIP, addPoint, clean, movePoint, pointsOf, removePoint, setRow, type CutAnswer, type CutRow, type P2 } from "../cutout";
import { t } from "../i18n";
import type { DocNode, Lang, TreeDoc } from "../types";
import { toast } from "../ui";
import { materialName } from "./MaterialPanels";

const H = 100; // height of the picture in the drawing's units
const PAD = 7;
const RECT: P2[] = [[0, 0], [1, 0], [1, 1], [0, 1]];

function Stepper({ name, icon, label, help, value, min, max, onChange, onRun }: { name: string; icon: ReactNode; label: string; help: string; value: number; min: number; max: number; onChange: (v: number) => void; onRun: () => void }) {
  return (
    <span className="cut-step" data-cut-step={name}>
      <button type="button" className="vp-tool" title={help} data-cut={name} onClick={onRun}>
        {icon}
        <span>{label}</span>
      </button>
      <button type="button" className="cut-pm" aria-label={`${label} −`} disabled={value <= min} data-cut={`${name}-less`} onClick={() => onChange(value - 1)}>
        <Minus size={12} />
      </button>
      <output>{value}</output>
      <button type="button" className="cut-pm" aria-label={`${label} +`} disabled={value >= max} data-cut={`${name}-more`} onClick={() => onChange(value + 1)}>
        <Plus size={12} />
      </button>
    </span>
  );
}

export default function CutoutPanel({
  doc,
  node,
  lang,
  project,
  used,
  onParam,
}: {
  doc: TreeDoc;
  node: DocNode | undefined;
  lang: Lang;
  project: string | null;
  used: Record<string, Record<string, string>> | undefined;
  onParam: (id: string, name: string, value: unknown) => void;
}) {
  const atlas = (Array.isArray(node?.params.atlas) && node!.params.atlas.length ? node!.params.atlas : [[0, 0, 1, 1]]) as number[][];
  const [picked, setPicked] = useState(0);
  const region = Math.min(picked, atlas.length - 1);
  const saved = ((node?.params.cutouts as (CutRow | null)[] | undefined)?.[region] ?? null) as CutRow | null;
  const [mode, setMode] = useState<"points" | "align">("points");
  const [draft, setDraft] = useState<CutRow | null>(null);
  const [mesh, setMesh] = useState<CutAnswer | null>(null);
  const [corners, setCorners] = useState(8);
  const [point, setPoint] = useState<number | null>(null);
  const svg = useRef<SVGSVGElement>(null);
  const drag = useRef<{ what: number | "base" | "tip"; row: CutRow } | null>(null);
  const asked = useRef(0);
  const row = draft ?? saved;
  const live = useRef({ doc, project });
  live.current = { doc, project };
  const id = node?.id;

  const ask = useCallback(
    async (body: { row: CutRow | null; trace?: number; middle?: number }): Promise<CutAnswer | null> => {
      if (!id) return null;
      const n = ++asked.current;
      try {
        const r = await api.cutout({ doc: live.current.doc, path: live.current.project, node: id, region, ...body });
        if (n !== asked.current) return null; // a newer question is on its way
        setMesh(r);
        return r;
      } catch (e) {
        toast((e as Error).message, "error");
        return null;
      }
    },
    [id, region],
  );
  const pictures = JSON.stringify([node?.params.base_color, node?.params.opacity, node?.params.pbrgen_manifest, atlas[region]]);
  const savedKey = JSON.stringify(saved);
  useEffect(() => {
    setDraft(null);
    void ask({ row: saved });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [savedKey, pictures, ask]);
  useEffect(() => setPoint(null), [id, region]);

  if (!node) return <div className="list-panel muted empty-note">{t(lang, "pickMaterial")}</div>;
  const file = (node.params.base_color as { path?: string } | null)?.path || used?.[materialName(node)]?.base_color;
  const store = (next: CutRow | null) => onParam(node.id, "cutouts", setRow(node.params.cutouts, region, atlas.length, next));
  /** keep a row when it makes a mesh; otherwise say why and leave the saved one */
  const commit = async (next: CutRow, extra: { trace?: number; middle?: number } = {}) => {
    const r = await ask({ row: next, ...extra });
    if (!r) return;
    if (r.ok) return store(r.row!);
    setDraft(null);
    toast(t(lang, r.reason === "opaque" ? "cutOpaque" : "cutCrossed"), "info");
    void ask({ row: saved });
  };
  const trace = (n: number) => void commit({ ...(saved ?? {}) }, { trace: n, middle: saved?.outline ? undefined : 1 });
  const middle = (n: number) => void commit(saved?.outline ? saved : { outline: RECT }, { middle: n });

  const [u0, v0, u1, v1] = atlas[region];
  const aspect = Math.max(Math.abs(u1 - u0), 1e-3) / Math.max(Math.abs(v1 - v0), 1e-3);
  const W = H * aspect;
  const xy = (p: P2) => [p[0] * W, (1 - p[1]) * H] as const;
  const at = (e: React.PointerEvent | React.MouseEvent): P2 => {
    const m = svg.current!.getScreenCTM()!.inverse();
    const p = new DOMPoint(e.clientX, e.clientY).matrixTransform(m);
    return clean([p.x / W, 1 - p.y / H]);
  };
  const near = () => 9 / (svg.current?.getScreenCTM()?.a || 5) / H; // nine pixels
  const base = row?.base ?? BASE;
  const tip = row?.tip ?? TIP;
  const points = row?.outline ? pointsOf(row) : [];
  const bad = !!row?.outline && mesh?.ok === false;

  const start = (what: number | "base" | "tip") => (e: React.PointerEvent) => {
    if (e.button !== 0 || !row) return;
    e.stopPropagation();
    svg.current!.setPointerCapture(e.pointerId);
    drag.current = { what, row };
    setPoint(typeof what === "number" ? what : null);
  };
  const move = (e: React.PointerEvent) => {
    const d = drag.current;
    if (!d) return;
    const p = at(e);
    const next = typeof d.what === "number" ? movePoint(d.row, d.what, p) : { ...d.row, [d.what]: p };
    setDraft(next);
    void ask({ row: next });
  };
  const end = () => {
    drag.current = null;
    if (draft) void commit(draft);
  };
  const add = (e: React.MouseEvent) => {
    if (!row?.outline || mode !== "points") return;
    const r = addPoint(row, at(e), near(), aspect);
    setPoint(r.index);
    void commit(r.row);
  };
  const keys = (e: React.KeyboardEvent) => {
    if ((e.key !== "Delete" && e.key !== "Backspace") || point === null || !row) return;
    e.preventDefault();
    e.stopPropagation();
    e.nativeEvent.stopImmediatePropagation(); // the graph would delete the material
    void commit(removePoint(row, point));
    setPoint(null);
  };

  const inner = saved?.inner?.length ?? 0;
  return (
    <div className="cutout" data-cutout={node.id} data-cut-state={bad ? "bad" : row?.outline ? "own" : "card"}>
      <div className="vp-tools">
        <div className="vp-tools-row">
          <div className="segmented vp-mode" role="radiogroup" aria-label={t(lang, "panel_cutout")}>
            {(["points", "align"] as const).map((m) => (
              <button key={m} type="button" role="radio" aria-checked={mode === m} className={mode === m ? "on" : ""} title={t(lang, `cut_${m}_help`)} data-cut-mode={m} disabled={!row?.outline} onClick={() => setMode(m)}>
                {m === "points" ? <MousePointer2 size={14} /> : <MoveVertical size={14} />}
                <span>{t(lang, `cut_${m}`)}</span>
              </button>
            ))}
          </div>
          <span className="vp-tools-gap" />
          <Stepper
            name="trace"
            icon={<Spline size={15} />}
            label={t(lang, "cut_trace")}
            help={t(lang, "cut_trace_help")}
            value={corners}
            min={4}
            max={32}
            onRun={() => trace(corners)}
            onChange={(v) => {
              setCorners(v);
              if (saved?.outline) trace(v);
            }}
          />
          <Stepper name="divide" icon={<Split size={15} />} label={t(lang, "cut_divide")} help={t(lang, "cut_divide_help")} value={inner} min={0} max={12} onRun={() => middle(Math.min(inner + 1, 12))} onChange={middle} />
          <span className="spacer" />
          <button type="button" className="vp-tool" title={t(lang, "cut_card_help")} disabled={!saved?.outline} data-cut="card" onClick={() => store(null)}>
            <Maximize size={15} />
            <span>{t(lang, "cut_card")}</span>
          </button>
        </div>
      </div>
      {atlas.length > 1 && (
        <div className="vp-choices cut-regions" data-cut-regions>
          {atlas.map((_, i) => (
            <button key={i} type="button" className={i === region ? "on" : ""} onClick={() => setPicked(i)}>
              {t(lang, "cut_region")} {i + 1}
            </button>
          ))}
        </div>
      )}
      <div className="cut-stage" tabIndex={0} onKeyDown={keys}>
        {file ? (
          <svg ref={svg} viewBox={`${-PAD} ${-PAD} ${W + 2 * PAD} ${H + 2 * PAD}`} onPointerMove={move} onPointerUp={end} onPointerCancel={end} onDoubleClick={add} onPointerDown={() => setPoint(null)}>
            <svg x={0} y={0} width={W} height={H} viewBox={`${Math.min(u0, u1)} ${Math.min(v0, v1)} ${Math.abs(u1 - u0) || 1} ${Math.abs(v1 - v0) || 1}`} preserveAspectRatio="none">
              <image href={api.fileUrl(file, project)} x={0} y={0} width={1} height={1} preserveAspectRatio="none" />
            </svg>
            <rect className="cut-card" x={0} y={0} width={W} height={H} />
            {row?.outline && (
              <g className={`cut-mesh${bad ? " bad" : ""}`}>
                {mesh?.ok && mesh.triangles?.map((tri, i) => <polygon key={i} className="cut-tri" points={tri.map((k) => xy(mesh.points![k]).join()).join(" ")} />)}
                <polygon className="cut-outline" points={row.outline.map((p) => xy(p).join()).join(" ")} />
              </g>
            )}
            {mode === "points" &&
              points.map((p, i) => (
                <circle key={i} className={`cut-point${i >= row!.outline!.length ? " inner" : ""}${point === i ? " on" : ""}`} data-cut-point={i} cx={xy(p)[0]} cy={xy(p)[1]} r={1.5} onPointerDown={start(i)} onDoubleClick={(e) => e.stopPropagation()} />
              ))}
            {mode === "align" && row?.outline && (
              <g className="cut-axis">
                <line x1={xy(base)[0]} y1={xy(base)[1]} x2={xy(tip)[0]} y2={xy(tip)[1]} />
                <circle cx={xy(base)[0]} cy={xy(base)[1]} r={2.2} data-cut-end="base" onPointerDown={start("base")} />
                <circle className="tip" cx={xy(tip)[0]} cy={xy(tip)[1]} r={2.2} data-cut-end="tip" onPointerDown={start("tip")} />
              </g>
            )}
          </svg>
        ) : (
          <div className="empty-state">
            <ImageOff size={24} />
            <p className="muted">{t(lang, "cutNoPicture")}</p>
          </div>
        )}
        {file && (
          <div className="cut-hint">{t(lang, !row?.outline ? (mesh?.picture === false ? "cutOpaque" : "cutHintCard") : mode === "points" ? "cutHintPoints" : "cutHintAlign")}</div>
        )}
        {file && (
          <div className="stats" data-cut-facts>
            {row?.outline && mesh?.ok ? (
              <>
                {mesh.points!.length} {t(lang, "vertices")} · {mesh.triangles!.length} {t(lang, "triangles")}
                {typeof mesh.cover === "number" && ` · ${Math.round(mesh.cover * 100)}% ${t(lang, "cutCover")}`}
              </>
            ) : bad ? (
              t(lang, "cutCrossed")
            ) : (
              `${t(lang, "cut_card")}: 4 ${t(lang, "vertices")} · 2 ${t(lang, "triangles")}`
            )}
          </div>
        )}
      </div>
    </div>
  );
}
