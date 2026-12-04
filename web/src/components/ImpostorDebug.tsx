// Debug panels of the octahedral impostor preview. They redraw on every camera move and show, for the centre of
// the screen: (1) the camera on the octahedron of views, in 3D; (2) the atlas cells in use and their weights;
// (3) the nearest frame with the parallax shift of its texels; (4) the blended frames as the shader lays them over
// each other; (5) the strips of the card. The maths is the shader's (../impostor.ts), run here on a small grid.
import { useEffect, useRef } from "react";
import * as THREE from "three";
import { t } from "../i18n";
import { cameraBasis, frameBasis, gridDirection, stripRows, viewBlend } from "../impostor";
import type { Lang } from "../types";
import { viewHandle, type ImpostorView } from "./Viewport";

const PANELS = ["camera", "atlas", "frame", "overlap", "quad"] as const;
const SIZE = 208; // canvas pixels (drawn at half that in CSS pixels)
const N = 64; // texels per side of the small copies of a frame the panels work on
const TINT = ["#ff5d5d", "#54d86a", "#5aa9ff"];
const CYAN = "#7fffd4";
const CAM = "#ffd43b";

interface Cell {
  alpha: Uint8Array;
  depth: Float32Array;
  fill: number;
}

export default function ImpostorDebug({
  id,
  impostor,
  lang,
  blend,
  parallax,
}: {
  id: string;
  impostor: ImpostorView;
  lang: Lang;
  blend: boolean;
  parallax: boolean;
}) {
  const canvases = useRef<(HTMLCanvasElement | null)[]>([]);
  const captions = useRef<(HTMLElement | null)[]>([]);
  const live = useRef({ lang, blend, parallax });
  live.current = { lang, blend, parallax };
  const redraw = useRef<() => void>(() => {});

  useEffect(() => {
    const meta = impostor.meta;
    const G = meta.grid;
    let alive = true;
    let pending = false;
    let color: HTMLImageElement | null = null;
    let nd: HTMLImageElement | null = null;
    const reader = document.createElement("canvas");
    reader.width = reader.height = N;
    const rctx = reader.getContext("2d", { willReadFrequently: true })!;
    const cells = new Map<number, Cell>();
    const cell = (i: number, j: number): Cell | null => {
      const key = j * G + i;
      let c = cells.get(key);
      if (!c && color && nd) {
        const read = (img: HTMLImageElement) => {
          const fp = img.width / G;
          rctx.clearRect(0, 0, N, N);
          rctx.drawImage(img, i * fp, j * fp, fp, fp, 0, 0, N, N);
          return rctx.getImageData(0, 0, N, N).data;
        };
        const a = read(color);
        const alpha = new Uint8Array(N * N);
        let n = 0;
        for (let k = 0; k < alpha.length; k++) if (a[k * 4 + 3] > 127) n += alpha[k] = 1;
        const d = read(nd);
        const depth = new Float32Array(N * N);
        for (let k = 0; k < depth.length; k++) depth[k] = d[k * 4 + 3] / 255;
        c = { alpha, depth, fill: n / alpha.length };
        cells.set(key, c);
      }
      return c ?? null;
    };
    const say = (k: number, a: string, b: string) => {
      const el = captions.current[k];
      if (el) el.innerHTML = `${a}<br><span>${b}</span>`;
    };
    const begin = (k: number, bg = "#12151a") => {
      const cv = canvases.current[k];
      if (!cv) return null;
      const c = cv.getContext("2d")!;
      c.setTransform(1, 0, 0, 1, 0, 0);
      c.globalAlpha = 1;
      c.fillStyle = bg;
      c.fillRect(0, 0, SIZE, SIZE);
      return c;
    };
    const frameImage = (c: CanvasRenderingContext2D, i: number, j: number, alpha = 1) => {
      if (!color) return;
      const fp = color.width / G;
      c.globalAlpha = alpha;
      c.drawImage(color, i * fp, j * fp, fp, fp, 0, 0, SIZE, SIZE);
      c.globalAlpha = 1;
    };
    const overlapImage = rctx.createImageData(N, N);

    const draw = () => {
      pending = false;
      const view = viewHandle(id);
      if (!alive || !view) return;
      const { lang: lg, blend: doBlend, parallax: doParallax } = live.current;
      const pt = lg === "pt";
      const shift = ((view.quad?.material as THREE.ShaderMaterial | undefined)?.uniforms.shift.value as THREE.Vector3 | undefined) ?? new THREE.Vector3();
      const R = meta.radius;
      const centre = new THREE.Vector3(...meta.centre);
      const ro = view.camera.position.clone().sub(shift); // the camera in the tree's own space, as in the shader
      const dir = ro.clone().sub(centre).normalize();
      const b = viewBlend(meta, dir, doBlend);
      const used = b.frames.filter((f) => f.w > 0.015);
      const near = b.frames.reduce((a, f) => (f.w > a.w ? f : a));
      const px = SIZE / G;

      // 1. the octahedron of views in 3D, the camera on it and the three views around it
      let c = begin(0);
      if (c) {
        const yaw = THREE.MathUtils.degToRad(-32);
        const pitch = THREE.MathUtils.degToRad(22);
        const full = meta.layout === "full";
        const s = SIZE * (full ? 0.36 : 0.43);
        const oy = full ? SIZE * 0.5 : SIZE * 0.7;
        const proj = (v: THREE.Vector3): [number, number, number] => {
          const x = v.x * Math.cos(yaw) + v.z * Math.sin(yaw);
          const z = -v.x * Math.sin(yaw) + v.z * Math.cos(yaw);
          return [SIZE / 2 + x * s, oy - (v.y * Math.cos(pitch) - z * Math.sin(pitch)) * s, v.y * Math.sin(pitch) + z * Math.cos(pitch)];
        };
        const P: [number, number, number][][] = [];
        for (let j = 0; j < G; j++) {
          P.push([]);
          for (let i = 0; i < G; i++) P[j].push(proj(gridDirection(meta, i, j)));
        }
        const seg = (p: [number, number, number], q: [number, number, number]) => {
          c!.globalAlpha = 0.22 + 0.5 * THREE.MathUtils.clamp((p[2] + q[2]) * 0.5 * 0.5 + 0.5, 0, 1); // nearer = brighter
          c!.beginPath();
          c!.moveTo(p[0], p[1]);
          c!.lineTo(q[0], q[1]);
          c!.stroke();
        };
        c.strokeStyle = "#c9d2de";
        c.lineWidth = 1;
        for (let j = 0; j < G; j++)
          for (let i = 0; i < G; i++) {
            if (i + 1 < G) seg(P[j][i], P[j][i + 1]);
            if (j + 1 < G) seg(P[j][i], P[j + 1][i]);
            if (i + 1 < G && j + 1 < G) seg(P[j][i], P[j + 1][i + 1]);
          }
        c.globalAlpha = 1;
        const o = proj(new THREE.Vector3());
        const cam = proj(dir);
        if (used.length > 1) {
          c.beginPath();
          used.forEach((f, k) => {
            const p = P[f.cell[1]][f.cell[0]];
            if (k) c!.lineTo(p[0], p[1]);
            else c!.moveTo(p[0], p[1]);
          });
          c.closePath();
          c.fillStyle = "rgba(255,212,59,0.22)";
          c.fill();
          c.strokeStyle = CAM;
          c.lineWidth = 2;
          c.stroke();
        }
        c.strokeStyle = "#e8edf3";
        c.lineWidth = 1.5;
        c.beginPath();
        c.moveTo(o[0], o[1]);
        c.lineTo(cam[0] + (cam[0] - o[0]) * 0.35, cam[1] + (cam[1] - o[1]) * 0.35); // the view ray, past the dome
        c.stroke();
        for (const f of used) {
          const p = P[f.cell[1]][f.cell[0]];
          c.fillStyle = TINT[f.tint];
          c.beginPath();
          c.arc(p[0], p[1], 4 + 5 * f.w, 0, Math.PI * 2);
          c.fill();
        }
        c.fillStyle = CAM;
        c.beginPath();
        c.arc(cam[0], cam[1], 5, 0, Math.PI * 2);
        c.fill();
        const el = THREE.MathUtils.radToDeg(Math.asin(THREE.MathUtils.clamp(dir.y, -1, 1)));
        const az = (THREE.MathUtils.radToDeg(Math.atan2(dir.x, dir.z)) + 360) % 360;
        say(0, `el ${el.toFixed(0)}° az ${az.toFixed(0)}°`, `grid ${b.g[0].toFixed(2)}, ${b.g[1].toFixed(2)}`);
      }

      // 2. the atlas: the cells in use, the triangle between them and where the camera falls inside it
      c = begin(1);
      if (c) {
        if (color) {
          c.globalAlpha = 0.4;
          c.drawImage(color, 0, 0, SIZE, SIZE);
          c.globalAlpha = 1;
        }
        c.strokeStyle = "rgba(255,255,255,0.13)";
        c.lineWidth = 1;
        c.beginPath();
        for (let k = 1; k < G; k++) {
          c.moveTo(k * px, 0);
          c.lineTo(k * px, SIZE);
          c.moveTo(0, k * px);
          c.lineTo(SIZE, k * px);
        }
        c.stroke();
        const mid = (f: { cell: [number, number] }): [number, number] => [(f.cell[0] + 0.5) * px, (f.cell[1] + 0.5) * px];
        for (const f of used) {
          c.globalAlpha = 0.18 + 0.6 * f.w;
          c.fillStyle = TINT[f.tint];
          c.fillRect(f.cell[0] * px, f.cell[1] * px, px, px);
          c.globalAlpha = 1;
          c.strokeStyle = TINT[f.tint];
          c.lineWidth = 2.5;
          c.strokeRect(f.cell[0] * px + 1.5, f.cell[1] * px + 1.5, px - 3, px - 3);
        }
        if (used.length > 1) {
          c.strokeStyle = "#ffffff";
          c.lineWidth = 1.5;
          c.beginPath();
          used.forEach((f, k) => (k ? c!.lineTo(...mid(f)) : c!.moveTo(...mid(f))));
          c.closePath();
          c.stroke();
        }
        c.fillStyle = CAM;
        c.beginPath();
        c.arc((b.g[0] + 0.5) * px, (b.g[1] + 0.5) * px, 4.5, 0, Math.PI * 2);
        c.fill();
        say(1, used.map((f) => f.cell.join(",")).join(" · "), used.map((f) => Math.round(f.w * 100)).join(" · ") + " %");
      }

      // rays through a small grid on the card, sampled in each frame exactly as the shader does
      const [right, up] = cameraBasis(dir);
      const sample = (f: { cell: [number, number] }) => {
        const d = gridDirection(meta, f.cell[0], f.cell[1]);
        const [fr, fu] = frameBasis(d);
        return { d, fr, fu, data: cell(f.cell[0], f.cell[1]) };
      };
      const sets = used.map((f) => ({ f, ...sample(f) }));
      const nearSet = sets.find((s) => s.f === near) ?? { f: near, ...sample(near) };
      const P = new THREE.Vector3();
      const rd = new THREE.Vector3();
      const rel = new THREE.Vector3();
      /** where the ray through card point (x, y in -1..1) lands in a frame: uv, and the parallax step taken */
      const land = (s: (typeof sets)[number], x: number, y: number) => {
        P.copy(centre).addScaledVector(right, x * R).addScaledVector(up, y * R);
        rd.copy(P).sub(ro).normalize();
        const denom = Math.min(rd.dot(s.d), -0.05);
        rel.copy(ro).addScaledVector(rd, (centre.dot(s.d) - ro.dot(s.d)) / denom).sub(centre);
        let u = rel.dot(s.fr) / (2 * R) + 0.5;
        let v = -rel.dot(s.fu) / (2 * R) + 0.5;
        let du = 0;
        let dv = 0;
        if (doParallax && s.data) {
          const cu = Math.min(N - 1, Math.max(0, Math.floor(u * N)));
          const cv = Math.min(N - 1, Math.max(0, Math.floor(v * N)));
          const k = 0.5 - s.data.depth[cv * N + cu];
          du = (rd.dot(s.fr) / denom) * k;
          dv = (-rd.dot(s.fu) / denom) * k;
          u += du;
          v += dv;
        }
        const inside = u >= 0 && v >= 0 && u < 1 && v < 1;
        const hit = inside && !!s.data && s.data.alpha[Math.floor(v * N) * N + Math.floor(u * N)] === 1;
        return { u, v, du, dv, hit };
      };

      // 3. the nearest frame, with the parallax shift of its texels drawn as arrows
      c = begin(2, "#000");
      if (c) {
        frameImage(c, near.cell[0], near.cell[1]);
        c.globalCompositeOperation = "saturation";
        c.fillStyle = "#000";
        c.fillRect(0, 0, SIZE, SIZE); // grey: the arrows carry the colour
        c.globalCompositeOperation = "source-over";
        c.strokeStyle = "rgba(255,255,255,0.12)";
        c.lineWidth = 1;
        c.beginPath();
        for (let k = 1; k < 8; k++) {
          c.moveTo((k * SIZE) / 8, 0);
          c.lineTo((k * SIZE) / 8, SIZE);
          c.moveTo(0, (k * SIZE) / 8);
          c.lineTo(SIZE, (k * SIZE) / 8);
        }
        c.stroke();
        let most = 0;
        const M = 12;
        for (let jy = 0; jy < M; jy++)
          for (let ix = 0; ix < M; ix++) {
            const l = land(nearSet, ((ix + 0.5) / M) * 2 - 1, 1 - ((jy + 0.5) / M) * 2);
            if (!l.hit) continue;
            const len = Math.hypot(l.du, l.dv);
            most = Math.max(most, len);
            const x1 = l.u * SIZE;
            const y1 = l.v * SIZE;
            const x0 = (l.u - l.du) * SIZE;
            const y0 = (l.v - l.dv) * SIZE;
            c.strokeStyle = c.fillStyle = "#9d8cff";
            c.lineWidth = 1.6;
            c.beginPath();
            c.moveTo(x0, y0);
            c.lineTo(x1, y1);
            c.stroke();
            c.beginPath();
            c.arc(x1, y1, 2.4, 0, Math.PI * 2);
            c.fill();
          }
        const angle = THREE.MathUtils.radToDeg(Math.acos(THREE.MathUtils.clamp(dir.dot(nearSet.d), -1, 1)));
        say(2, `${pt ? "quadro" : "frame"} ${near.cell.join(",")} · ${angle.toFixed(1)}°`, `${pt ? "desloc." : "shift"} ≤ ${(most * 100).toFixed(1)} %`);
      }

      // 4. the blended frames laid over each other: white where all of them cover the texel
      c = begin(3, "#000");
      if (c) {
        const data = overlapImage.data;
        const rgb = sets.map((s) => (s.f.tint === 0 ? [255, 70, 70] : s.f.tint === 1 ? [70, 235, 90] : [80, 150, 255]));
        let all = 0;
        let any = 0;
        for (let jy = 0; jy < N; jy++)
          for (let ix = 0; ix < N; ix++) {
            let n = 0;
            let r = 0;
            let g = 0;
            let bl = 0;
            for (let k = 0; k < sets.length; k++)
              if (land(sets[k], ((ix + 0.5) / N) * 2 - 1, 1 - ((jy + 0.5) / N) * 2).hit) {
                n++;
                r += rgb[k][0];
                g += rgb[k][1];
                bl += rgb[k][2];
              }
            if (n) any++;
            const whole = n === sets.length && n > 0;
            if (whole) all++;
            const o = (jy * N + ix) * 4;
            data[o] = whole ? 255 : Math.min(255, r);
            data[o + 1] = whole ? 255 : Math.min(255, g);
            data[o + 2] = whole ? 255 : Math.min(255, bl);
            data[o + 3] = 255;
          }
        rctx.putImageData(overlapImage, 0, 0);
        c.imageSmoothingEnabled = true;
        c.drawImage(reader, 0, 0, SIZE, SIZE);
        say(
          3,
          `${pt ? "sobrep." : "overlap"} ${any ? Math.round((all / any) * 100) : 0} %`,
          `${sets.length} ${pt ? (sets.length === 1 ? "quadro" : "quadros") : sets.length === 1 ? "frame" : "frames"} · ${used.map((f) => Math.round(f.w * 100)).join("/")}`,
        );
      }

      // 5. the card: one strip per row, as wide as the tree in that row of the nearest frame
      c = begin(4);
      if (c) {
        frameImage(c, near.cell[0], near.cell[1]);
        const rows = stripRows(meta, near.cell[0], near.cell[1]);
        c.strokeStyle = CYAN;
        c.lineWidth = 1.6;
        let area = 0;
        for (const r of rows) {
          const x0 = r.u0 * SIZE;
          const x1 = r.u1 * SIZE;
          const y0 = r.v0 * SIZE;
          const y1 = r.v1 * SIZE;
          area += (r.u1 - r.u0) * (r.v1 - r.v0);
          c.strokeRect(x0, y0, x1 - x0, y1 - y0);
          c.beginPath();
          c.moveTo(x0, y1);
          c.lineTo(x1, y0);
          c.stroke();
        }
        const fill = cell(near.cell[0], near.cell[1])?.fill ?? 0;
        say(4, `${pt ? "cartão" : "quad"} ${Math.round(area * 100)} % · ${rows.length * 2} tri`, `${pt ? "preenchido" : "filled"} ${Math.round(fill * 100)} %`);
      }
    };

    // The viewport's own frame callback fires `change` before ours runs, so a cancel-and-request pattern would
    // never draw while the camera moves: one pending flag instead.
    const schedule = () => {
      if (pending) return;
      pending = true;
      requestAnimationFrame(draw);
    };
    redraw.current = schedule;
    let bound: ReturnType<typeof viewHandle>;
    let wait = 0;
    const bind = () => {
      bound = viewHandle(id);
      if (!bound) return void (wait = requestAnimationFrame(bind));
      bound.controls.addEventListener("change", schedule);
      schedule();
    };
    bind();
    const load = (url: string, done: (img: HTMLImageElement) => void) => {
      const img = new Image();
      img.onload = () => {
        if (alive) done(img);
        schedule();
      };
      img.src = url;
    };
    load(impostor.colorUrl, (img) => (color = img));
    load(impostor.normalDepthUrl, (img) => (nd = img));
    const late = window.setTimeout(schedule, 500); // after the quad (and its side-by-side shift) is in place
    return () => {
      alive = false;
      cancelAnimationFrame(wait);
      window.clearTimeout(late);
      bound?.controls.removeEventListener("change", schedule);
    };
  }, [id, impostor]);

  useEffect(() => redraw.current(), [lang, blend, parallax]);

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
