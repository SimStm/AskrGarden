// Debug panels of the octahedral impostor preview: where the camera sits on the octahedron, which atlas frames are
// blended and with what weights, the nearest frame, how well the blended frames agree, and how much of the card is
// filled. Everything is derived from the baked atlas and the camera (the same maths as the shader in ../impostor.ts).
import { useEffect, useRef } from "react";
import * as THREE from "three";
import { t } from "../i18n";
import type { ImpostorMeta } from "../impostor";
import type { Lang } from "../types";
import { viewHandle, type ImpostorView } from "./Viewport";

const PANELS = ["camera", "atlas", "frame", "overlap", "quad"] as const;
const SIZE = 184; // canvas pixels (drawn at half that in CSS pixels)
const MASK = 46;
const TINT = ["#ff6b6b", "#51cf66", "#4dabf7"];
const TINT_RGB = [
  [255, 107, 107],
  [81, 207, 102],
  [77, 171, 247],
];

type V2 = [number, number];

/** grid point (i, j) -> unit direction from the centre to that frame's camera (shader gridDir) */
function gridDir(meta: ImpostorMeta, i: number, j: number): THREE.Vector3 {
  const n = Math.max(meta.grid - 1, 1);
  const ex = (i / n) * 2 - 1;
  const ey = (j / n) * 2 - 1;
  const d = new THREE.Vector3();
  if (meta.layout !== "full") {
    const px = (ex + ey) * 0.5;
    const py = (ex - ey) * 0.5;
    d.set(px, 1 - Math.abs(px) - Math.abs(py), -py);
  } else {
    d.set(ex, 1 - Math.abs(ex) - Math.abs(ey), -ey);
    if (d.y < 0) {
      const sx = d.x >= 0 ? 1 : -1;
      const sz = d.z >= 0 ? 1 : -1;
      const x = (1 - Math.abs(d.z)) * sx;
      const z = (1 - Math.abs(d.x)) * sz;
      d.x = x;
      d.z = z;
    }
  }
  return d.normalize();
}

/** direction -> continuous grid coordinates, then the three frames the shader blends and their weights */
function blend(meta: ImpostorMeta, dir: THREE.Vector3) {
  const hemi = meta.layout !== "full";
  const d = dir.clone();
  if (hemi) d.y = Math.max(d.y, 0);
  const q = d.divideScalar(Math.max(Math.abs(d.x) + Math.abs(d.y) + Math.abs(d.z), 1e-6));
  let e: V2;
  if (hemi) {
    e = [q.x - q.z, q.x + q.z];
  } else {
    let x = q.x;
    let y = -q.z;
    if (q.y < 0) {
      const sx = x >= 0 ? 1 : -1;
      const sy = y >= 0 ? 1 : -1;
      [x, y] = [(1 - Math.abs(y)) * sx, (1 - Math.abs(x)) * sy];
    }
    e = [x, y];
  }
  const top = meta.grid - 1 - 1e-4;
  const g: V2 = [THREE.MathUtils.clamp((e[0] + 1) * 0.5 * (meta.grid - 1), 0, top), THREE.MathUtils.clamp((e[1] + 1) * 0.5 * (meta.grid - 1), 0, top)];
  const f0: V2 = [Math.floor(g[0]), Math.floor(g[1])];
  const tx = g[0] - f0[0];
  const ty = g[1] - f0[1];
  const f1: V2 = tx > ty ? [f0[0] + 1, f0[1]] : [f0[0], f0[1] + 1];
  const f2: V2 = [f0[0] + 1, f0[1] + 1];
  const used = [
    { cell: f0, w: 1 - Math.max(tx, ty), tint: 0 },
    { cell: f1, w: Math.abs(tx - ty), tint: 1 },
    { cell: f2, w: Math.min(tx, ty), tint: 2 },
  ].sort((a, b) => b.w - a.w);
  return { g, used };
}

export default function ImpostorDebug({ id, impostor, lang }: { id: string; impostor: ImpostorView; lang: Lang }) {
  const canvases = useRef<(HTMLCanvasElement | null)[]>([]);
  const captions = useRef<(HTMLSpanElement | null)[]>([]);
  const langRef = useRef(lang);
  langRef.current = lang;

  useEffect(() => {
    const meta = impostor.meta;
    let raf = 0;
    let alive = true;
    let atlas: HTMLImageElement | null = null;
    const reader = document.createElement("canvas");
    reader.width = reader.height = MASK;
    const rctx = reader.getContext("2d", { willReadFrequently: true })!;
    const masks = new Map<string, { bits: Uint8Array; fill: number }>();
    const mask = (cell: V2) => {
      const key = cell.join(",");
      let m = masks.get(key);
      if (!m && atlas) {
        const fp = atlas.width / meta.grid;
        rctx.clearRect(0, 0, MASK, MASK);
        rctx.drawImage(atlas, cell[0] * fp, cell[1] * fp, fp, fp, 0, 0, MASK, MASK);
        const px = rctx.getImageData(0, 0, MASK, MASK).data;
        const bits = new Uint8Array(MASK * MASK);
        let n = 0;
        for (let i = 0; i < bits.length; i++) if (px[i * 4 + 3] > 127) n += bits[i] = 1;
        m = { bits, fill: n / bits.length };
        masks.set(key, m);
      }
      return m;
    };
    const say = (k: number, a: string, b: string) => {
      const el = captions.current[k];
      if (el) el.innerHTML = `${a}<br>${b}`;
    };
    const ctx2d = (k: number) => {
      const cv = canvases.current[k];
      if (!cv) return null;
      const c = cv.getContext("2d")!;
      c.setTransform(1, 0, 0, 1, 0, 0);
      c.clearRect(0, 0, SIZE, SIZE);
      c.fillStyle = "#14171c";
      c.fillRect(0, 0, SIZE, SIZE);
      return c;
    };

    const draw = () => {
      const view = viewHandle(id);
      if (!alive || !view) return;
      const pt = langRef.current === "pt";
      const shift = (view.quad?.material as THREE.ShaderMaterial | undefined)?.uniforms.shift.value as THREE.Vector3 | undefined;
      const centre = new THREE.Vector3(...meta.centre).add(shift ?? new THREE.Vector3());
      const toCam = view.camera.position.clone().sub(centre);
      const dist = toCam.length();
      const dir = toCam.clone().normalize();
      const { g, used } = blend(meta, dir);
      const live = used.filter((u) => u.w > 0.02);
      const near = used[0];
      const cell = SIZE / meta.grid;

      // 1. the camera on the octahedron, seen from above (front = +Z is down)
      let c = ctx2d(0);
      if (c) {
        const r = SIZE * 0.42;
        c.translate(SIZE / 2, SIZE / 2);
        c.strokeStyle = "#4a5260";
        c.lineWidth = 2;
        c.beginPath();
        c.arc(0, 0, r, 0, Math.PI * 2);
        c.stroke();
        for (let j = 0; j < meta.grid; j++)
          for (let i = 0; i < meta.grid; i++) {
            const d = gridDir(meta, i, j);
            const u = used.find((x) => x.cell[0] === i && x.cell[1] === j && x.w > 0.02);
            c.fillStyle = u ? TINT[u.tint] : d.y < -1e-3 ? "#3a414c" : "#7d8794";
            c.beginPath();
            c.arc(d.x * r, d.z * r, u ? 6 : 3, 0, Math.PI * 2);
            c.fill();
          }
        c.strokeStyle = c.fillStyle = "#ffd43b";
        c.lineWidth = 2.5;
        c.beginPath();
        c.moveTo(0, 0);
        c.lineTo(dir.x * r, dir.z * r);
        c.stroke();
        c.beginPath();
        c.arc(dir.x * r, dir.z * r, 5, 0, Math.PI * 2);
        c.fill();
        const el = THREE.MathUtils.radToDeg(Math.asin(THREE.MathUtils.clamp(dir.y, -1, 1)));
        const az = THREE.MathUtils.radToDeg(Math.atan2(dir.x, dir.z));
        say(0, `el ${el.toFixed(0)}° az ${az.toFixed(0)}°`, `grid ${g[0].toFixed(2)}, ${g[1].toFixed(2)}`);
      }

      // 2. the atlas, with the blended frames and their weights
      c = ctx2d(1);
      if (c) {
        if (atlas) c.drawImage(atlas, 0, 0, SIZE, SIZE);
        c.strokeStyle = "rgba(255,255,255,0.14)";
        c.lineWidth = 1;
        for (let k = 1; k < meta.grid; k++) {
          c.strokeRect(k * cell, 0, 0, SIZE);
          c.strokeRect(0, k * cell, SIZE, 0);
        }
        for (const u of live) {
          c.globalAlpha = 0.25 + 0.5 * u.w;
          c.fillStyle = TINT[u.tint];
          c.fillRect(u.cell[0] * cell, u.cell[1] * cell, cell, cell);
          c.globalAlpha = 1;
          c.strokeStyle = TINT[u.tint];
          c.lineWidth = 3;
          c.strokeRect(u.cell[0] * cell + 1.5, u.cell[1] * cell + 1.5, cell - 3, cell - 3);
        }
        say(1, live.map((u) => u.cell.join(",")).join(" · "), live.map((u) => Math.round(u.w * 100)).join(" · ") + " %");
      }

      // 3. the nearest frame, and how far parallax can move a texel in it
      c = ctx2d(2);
      if (c) {
        if (atlas) {
          const fp = atlas.width / meta.grid;
          c.drawImage(atlas, near.cell[0] * fp, near.cell[1] * fp, fp, fp, 0, 0, SIZE, SIZE);
        }
        const cos = THREE.MathUtils.clamp(dir.dot(gridDir(meta, near.cell[0], near.cell[1])), 0.05, 1);
        const shiftPct = (Math.sqrt(1 - cos * cos) / cos) * 0.5 * 100; // depth is +-0.5 of the frame's width
        say(2, `${pt ? "quadro" : "frame"} ${near.cell.join(",")}`, `${pt ? "desloc." : "shift"} ≤ ${shiftPct.toFixed(1)} %`);
      }

      // 4. where the blended frames agree: each one in its own colour, white where all cover the texel
      c = ctx2d(3);
      if (c) {
        const ms = live.map((u) => ({ u, m: mask(u.cell) }));
        if (ms.every((x) => x.m)) {
          const img = c.createImageData(MASK, MASK);
          let all = 0;
          let any = 0;
          for (let i = 0; i < MASK * MASK; i++) {
            let n = 0;
            let rr = 20, gg = 23, bb = 28;
            for (const { u, m } of ms)
              if (m!.bits[i]) {
                n++;
                rr += TINT_RGB[u.tint][0] * 0.55;
                gg += TINT_RGB[u.tint][1] * 0.55;
                bb += TINT_RGB[u.tint][2] * 0.55;
              }
            if (n) any++;
            if (n === ms.length) all++;
            img.data.set([Math.min(rr, 255), Math.min(gg, 255), Math.min(bb, 255), 255], i * 4);
          }
          rctx.putImageData(img, 0, 0);
          c.imageSmoothingEnabled = false;
          c.drawImage(reader, 0, 0, SIZE, SIZE);
          say(3, `${pt ? "sobrep." : "overlap"} ${any ? Math.round((all / any) * 100) : 0} %`, `${ms.length} ${pt ? "quadros" : "frames"}`);
        }
      }

      // 5. the card on the screen, and how much of it the tree fills
      c = ctx2d(4);
      if (c) {
        const aspect = view.camera.aspect || 1;
        const w = aspect >= 1 ? SIZE - 12 : (SIZE - 12) * aspect;
        const h = aspect >= 1 ? (SIZE - 12) / aspect : SIZE - 12;
        const x0 = (SIZE - w) / 2;
        const y0 = (SIZE - h) / 2;
        c.strokeStyle = "#7d8794";
        c.lineWidth = 2;
        c.strokeRect(x0, y0, w, h);
        const ndc = centre.clone().project(view.camera);
        const half = (meta.radius * 1.25) / (dist * Math.tan(THREE.MathUtils.degToRad(view.camera.fov / 2))); // of half the height
        const qh = half * h * 0.5;
        const qx = x0 + (ndc.x * 0.5 + 0.5) * w;
        const qy = y0 + (-ndc.y * 0.5 + 0.5) * h;
        c.save();
        c.beginPath();
        c.rect(x0, y0, w, h);
        c.clip();
        c.fillStyle = "rgba(242,64,191,0.28)";
        c.fillRect(qx - qh, qy - qh, qh * 2, qh * 2);
        if (atlas) {
          const fp = atlas.width / meta.grid;
          const fh = qh / 1.25;
          c.drawImage(atlas, near.cell[0] * fp, near.cell[1] * fp, fp, fp, qx - fh, qy - fh, fh * 2, fh * 2);
        }
        c.strokeStyle = "#f240bf";
        c.strokeRect(qx - qh, qy - qh, qh * 2, qh * 2);
        c.restore();
        const onScreen = Math.max(0, Math.min(qx + qh, x0 + w) - Math.max(qx - qh, x0)) * Math.max(0, Math.min(qy + qh, y0 + h) - Math.max(qy - qh, y0));
        const fill = (mask(near.cell)?.fill ?? 0) / (1.25 * 1.25);
        say(4, `${pt ? "cartão" : "quad"} ${Math.round((onScreen / (w * h)) * 100)} %`, `${pt ? "preenchido" : "filled"} ${Math.round(fill * 100)} %`);
      }
    };

    const schedule = () => {
      cancelAnimationFrame(raf);
      raf = requestAnimationFrame(draw);
    };
    let bound: ReturnType<typeof viewHandle>;
    const bind = () => {
      bound = viewHandle(id);
      if (!bound) return void (raf = requestAnimationFrame(bind));
      bound.controls.addEventListener("change", schedule);
      schedule();
    };
    bind();
    const img = new Image();
    img.onload = () => {
      atlas = img;
      schedule();
    };
    img.src = impostor.colorUrl;
    const late = window.setTimeout(schedule, 400); // after the quad (and its side-by-side shift) is in place
    return () => {
      alive = false;
      cancelAnimationFrame(raf);
      window.clearTimeout(late);
      bound?.controls.removeEventListener("change", schedule);
    };
  }, [id, impostor, lang]);

  return (
    <div className="imp-debug" data-imp-debug>
      {PANELS.map((p, k) => (
        <figure key={p} title={t(lang, `dbg_${p}`)} data-debug={p}>
          <canvas ref={(el) => void (canvases.current[k] = el)} width={SIZE} height={SIZE} />
          <figcaption ref={(el) => void (captions.current[k] = el)} />
        </figure>
      ))}
    </div>
  );
}
