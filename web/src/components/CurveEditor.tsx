import { useRef, useState, type PointerEvent } from "react";

const W = 240;
const H = 110;
const PAD = 8;

type Pt = [number, number];

/** A small 0–1 curve editor: drag points, double-click adds, right-click removes (two points stay). */
export default function CurveEditor({
  points,
  yMin,
  yMax,
  onChange,
}: {
  points: Pt[];
  yMin: number;
  yMax: number;
  onChange: (pts: Pt[]) => void;
}) {
  const svg = useRef<SVGSVGElement>(null);
  const [drag, setDrag] = useState<number | null>(null);
  const span = yMax - yMin || 1;
  const sx = (x: number) => PAD + x * (W - 2 * PAD);
  const sy = (y: number) => H - PAD - ((y - yMin) / span) * (H - 2 * PAD);

  const toData = (ev: { clientX: number; clientY: number }): Pt => {
    const r = svg.current!.getBoundingClientRect();
    const x = Math.min(1, Math.max(0, (ev.clientX - r.left - PAD) / (r.width - 2 * PAD)));
    const yr = 1 - (ev.clientY - r.top - PAD) / (r.height - 2 * PAD);
    const y = Math.min(yMax, Math.max(yMin, yMin + yr * span));
    return [round(x), round(y)];
  };

  const move = (ev: PointerEvent) => {
    if (drag === null) return;
    const [x, y] = toData(ev);
    const next = points.map((p) => [...p] as Pt);
    const lo = drag > 0 ? next[drag - 1][0] + 0.001 : 0;
    const hi = drag < next.length - 1 ? next[drag + 1][0] - 0.001 : 1;
    // the end points stay on the domain ends (0 and 1); inner points keep their order
    const nx = drag === 0 ? 0 : drag === next.length - 1 ? 1 : Math.min(hi, Math.max(lo, x));
    next[drag] = [nx, y];
    onChange(next);
  };

  const add = (ev: { clientX: number; clientY: number }) => {
    const p = toData(ev);
    onChange([...points, p].sort((a, b) => a[0] - b[0]));
  };

  const path = points.map((p, i) => `${i ? "L" : "M"}${sx(p[0])},${sy(p[1])}`).join(" ");
  return (
    <svg
      ref={svg}
      className="curve"
      viewBox={`0 0 ${W} ${H}`}
      onPointerMove={move}
      onPointerUp={() => setDrag(null)}
      onPointerLeave={() => setDrag(null)}
      onDoubleClick={add}
    >
      <rect x={PAD} y={PAD} width={W - 2 * PAD} height={H - 2 * PAD} className="curve-bg" />
      {[0.25, 0.5, 0.75].map((g) => (
        <line key={g} x1={sx(g)} x2={sx(g)} y1={PAD} y2={H - PAD} className="curve-grid" />
      ))}
      <text x={PAD + 2} y={PAD + 9} className="curve-label">
        {fmt(yMax)}
      </text>
      <text x={PAD + 2} y={H - PAD - 2} className="curve-label">
        {fmt(yMin)}
      </text>
      <path d={path} className="curve-line" />
      {points.map((p, i) => (
        <circle
          key={i}
          cx={sx(p[0])}
          cy={sy(p[1])}
          r={5}
          className={`curve-pt${drag === i ? " active" : ""}`}
          onPointerDown={(ev) => {
            ev.stopPropagation();
            (ev.target as Element).setPointerCapture?.(ev.pointerId);
            setDrag(i);
          }}
          onDoubleClick={(ev) => ev.stopPropagation()}
          onContextMenu={(ev) => {
            ev.preventDefault();
            if (points.length > 2) onChange(points.filter((_, j) => j !== i));
          }}
        >
          <title>
            {p[0]} → {p[1]}
          </title>
        </circle>
      ))}
    </svg>
  );
}

const round = (v: number) => Math.round(v * 1000) / 1000;
const fmt = (v: number) => String(+v.toFixed(3));
