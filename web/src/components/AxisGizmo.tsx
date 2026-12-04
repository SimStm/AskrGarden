// The axis gizmo at the corner of a 3D preview: it turns with the camera, a click on an axis looks from that side,
// a drag orbits. It only reads and moves the viewport's camera (no scene of its own).
import { useEffect, useRef, useState } from "react";
import * as THREE from "three";
import { t } from "../i18n";
import type { Lang } from "../types";
import { orbitView, snapView, viewHandle, type ViewName } from "./Viewport";

const AXES: { view: ViewName; dir: [number, number, number]; label: string; axis: "x" | "y" | "z"; positive: boolean }[] = [
  { view: "right", dir: [1, 0, 0], label: "X", axis: "x", positive: true },
  { view: "left", dir: [-1, 0, 0], label: "", axis: "x", positive: false },
  { view: "top", dir: [0, 1, 0], label: "Y", axis: "y", positive: true },
  { view: "bottom", dir: [0, -1, 0], label: "", axis: "y", positive: false },
  { view: "front", dir: [0, 0, 1], label: "Z", axis: "z", positive: true },
  { view: "back", dir: [0, 0, -1], label: "", axis: "z", positive: false },
];
const ARM = 27;

export default function AxisGizmo({ id, lang, onView }: { id: string; lang: Lang; onView: (view: ViewName) => void }) {
  // the camera's rotation as a quaternion; a new array on every camera move redraws the six balls
  const [quat, setQuat] = useState<[number, number, number, number]>([0, 0, 0, 1]);
  const drag = useRef<{ x: number; y: number; moved: boolean; view: ViewName | null } | null>(null);

  useEffect(() => {
    let raf = 0;
    let pending = false;
    let bound: ReturnType<typeof viewHandle>;
    const read = () => {
      pending = false;
      const q = viewHandle(id)?.camera.quaternion;
      if (q) setQuat((old) => (old[0] === q.x && old[1] === q.y && old[2] === q.z && old[3] === q.w ? old : [q.x, q.y, q.z, q.w]));
    };
    // one pending flag, not cancel-and-request: the viewport's frame callback fires `change` before ours runs,
    // so cancelling would never let the gizmo draw while the camera moves
    const onChange = () => {
      if (pending) return;
      pending = true;
      requestAnimationFrame(read);
    };
    // the viewport sets its handle in its own effect; wait for it if this one ran first
    const bind = () => {
      bound = viewHandle(id);
      if (!bound) return void (raf = requestAnimationFrame(bind));
      bound.controls.addEventListener("change", onChange);
      read();
    };
    bind();
    return () => {
      cancelAnimationFrame(raf);
      bound?.controls.removeEventListener("change", onChange);
    };
  }, [id]);

  const inv = new THREE.Quaternion(...quat).invert();
  const balls = AXES.map((a) => {
    const v = new THREE.Vector3(...a.dir).applyQuaternion(inv); // view space: x right, y up, z toward the viewer
    return { ...a, x: v.x * ARM, y: -v.y * ARM, depth: v.z };
  }).sort((a, b) => a.depth - b.depth);

  const down = (e: React.PointerEvent<SVGSVGElement>) => {
    const view = ((e.target as Element).closest("[data-axis]")?.getAttribute("data-axis") as ViewName | null) ?? null;
    drag.current = { x: e.clientX, y: e.clientY, moved: false, view };
    e.currentTarget.setPointerCapture(e.pointerId);
  };
  const move = (e: React.PointerEvent<SVGSVGElement>) => {
    const d = drag.current;
    if (!d) return;
    const dx = e.clientX - d.x;
    const dy = e.clientY - d.y;
    if (!d.moved && Math.hypot(dx, dy) < 4) return;
    d.moved = true;
    d.x = e.clientX;
    d.y = e.clientY;
    orbitView(id, dx, dy);
  };
  const up = () => {
    const d = drag.current;
    drag.current = null;
    if (!d || d.moved || !d.view) return;
    snapView(id, d.view); // also when the stored view is already this one and the camera was orbited away
    onView(d.view);
  };

  return (
    <svg
      className="axis-gizmo"
      viewBox="-44 -44 88 88"
      width={88}
      height={88}
      data-vp="gizmo"
      onPointerDown={down}
      onPointerMove={move}
      onPointerUp={up}
      onPointerCancel={() => (drag.current = null)}
    >
      <title>{t(lang, "gizmoHelp")}</title>
      <circle className="gz-bg" r={42} />
      <g data-axis="persp" className="gz-ball gz-home">
        <title>{t(lang, "view_persp")}</title>
        <circle r={3.5} />
      </g>
      {balls.map((b) => (
        <g key={b.view} className={`gz-${b.axis}${b.positive ? "" : " gz-neg"}`} opacity={0.55 + 0.45 * (b.depth * 0.5 + 0.5)}>
          {b.positive && <line x1={0} y1={0} x2={b.x} y2={b.y} />}
          <g data-axis={b.view} className="gz-ball">
            <title>{t(lang, `view_${b.view}`)}</title>
            <circle cx={b.x} cy={b.y} r={b.positive ? 8 : 6} />
            {b.label && (
              <text x={b.x} y={b.y} dy="0.36em">
                {b.label}
              </text>
            )}
          </g>
        </g>
      ))}
    </svg>
  );
}
