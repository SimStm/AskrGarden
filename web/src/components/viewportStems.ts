// Editing branches in the 3D view: every stem of the tree as a line over it, the chosen one with handles to bend it, and a
// pen that draws a new branch out of the bark it is pressed on. It draws and reads the pointer only; what an edit means
// for the document is stemEdit.ts and App.tsx.
import * as THREE from "three";
import type { OrbitControls } from "three/examples/jsm/controls/OrbitControls.js";
import { Line2 } from "three/examples/jsm/lines/Line2.js";
import { LineGeometry } from "three/examples/jsm/lines/LineGeometry.js";
import { LineMaterial } from "three/examples/jsm/lines/LineMaterial.js";
import { displaced, handlesOf, moveKnot, partsOf, placeOn, stemAt, type Knot, type StemInfo, type ToolMode, type Vec3 } from "../stemEdit";
import { disposeObject } from "./viewportDressing";

export interface StemEvents {
  /** a stem was clicked, or nothing */
  onPick: (path: string | null) => void;
  /** a handle was let go: the new shape of that stem */
  onBend: (path: string, bend: Knot[]) => void;
  /** a line was drawn from `t` of a stem, in world points (the first one on the stem) */
  onDraw: (on: string, t: number, line: Vec3[]) => void;
}

export interface StemState {
  tool: ToolMode;
  stems: StemInfo[];
  /** path of the chosen stem */
  stem: string | null;
  /** the shape it has by hand in the document, and in the build `stems` come from (older until the next one is ready) */
  bend: Knot[] | undefined;
  built: Knot[] | undefined;
  leaves: boolean;
}

interface View {
  scene: THREE.Scene;
  camera: THREE.PerspectiveCamera;
  controls: OrbitControls;
  canvas: HTMLCanvasElement;
  render: () => void;
  tree: () => THREE.Object3D | null;
  events: () => StemEvents | undefined;
}

const PICKED = 0xffb92e;
const HOVER = 0x9be28a;
const LINE = 0xbfe8d2;
const HIDDEN = 0xff6b6b;
const DRAW = 0x5cc8ff;
const CLICK = 4; // px a press may move and still be a click
const NEAR = 10; // px around a line that still count as on it
const HANDLE = 13;

export class StemTools {
  private group = new THREE.Group();
  private state: StemState = { tool: "rules", stems: [], stem: null, bend: undefined, built: undefined, leaves: false };
  private picked = this.fatLine(PICKED, 4);
  private hover = this.fatLine(HOVER, 3);
  private pen = this.fatLine(DRAW, 4);
  private handles: THREE.Points;
  private all: THREE.Object3D[] = [];
  private shown: StemInfo[] | null = null;
  private spots: { t: number; at: THREE.Vector3 }[] = [];
  private active = -1;
  private press: { x: number; y: number } | null = null;
  private bending: { t: number; plane: THREE.Plane; from: THREE.Vector3; bend: Knot[] } | null = null;
  private stroke: { on: string; t: number; plane: THREE.Plane; line: Vec3[] } | null = null;
  private ray = new THREE.Raycaster();
  private hovering = 0;

  constructor(private view: View) {
    const dot = document.createElement("canvas");
    dot.width = dot.height = 64;
    const g = dot.getContext("2d")!;
    g.beginPath();
    g.arc(32, 32, 25, 0, Math.PI * 2);
    g.fillStyle = "#fff";
    g.fill();
    g.lineWidth = 8;
    g.strokeStyle = "#20140a";
    g.stroke();
    this.handles = new THREE.Points(
      new THREE.BufferGeometry(),
      new THREE.PointsMaterial({ size: HANDLE, sizeAttenuation: false, map: new THREE.CanvasTexture(dot), vertexColors: true, transparent: true, depthTest: false, toneMapped: false, fog: false }),
    );
    this.handles.renderOrder = 64;
    this.handles.frustumCulled = false;
    this.group.add(this.hover, this.picked, this.pen, this.handles);
    this.group.visible = false;
    view.scene.add(this.group);
  }

  private fatLine(color: number, width: number): Line2 {
    const line = new Line2(new LineGeometry(), new LineMaterial({ color, linewidth: width, depthTest: false, transparent: true, toneMapped: false, fog: false }));
    line.renderOrder = 62;
    line.frustumCulled = false;
    line.visible = false;
    return line;
  }

  private setLine(line: Line2, points: number[] | null) {
    line.visible = !!points && points.length >= 6;
    if (!line.visible) return;
    line.geometry.dispose();
    line.geometry = new LineGeometry();
    line.geometry.setPositions(points!);
  }

  private get chosen(): StemInfo | undefined {
    return this.state.stems.find((s) => s.path === this.state.stem);
  }

  set(state: StemState) {
    this.state = state;
    const on = state.tool !== "rules";
    this.group.visible = on;
    this.bending = this.stroke = null;
    this.active = -1;
    if (this.shown !== state.stems) this.setLine(this.pen, null); // a drawn line stays until the build has it
    this.setLine(this.hover, null);
    if (!on) this.view.canvas.style.cursor = "";
    if (on && this.shown !== state.stems) this.drawAll();
    this.drawChosen(state.bend);
    this.showLeaves();
    this.view.render();
  }

  /** Leaves out of the way while branches are edited; called again when another build arrives. */
  showLeaves() {
    const hide = this.state.tool !== "rules" && !this.state.leaves;
    this.view.tree()?.traverse((o) => {
      const m = o as THREE.Mesh;
      const mat = m.isMesh ? ((m.userData.shaded ?? m.material) as THREE.Material) : null;
      if (mat && mat.alphaTest > 0) m.visible = !hide;
    });
  }

  private drawAll() {
    for (const o of this.all) {
      this.group.remove(o);
      disposeObject(o);
    }
    const live: number[] = [];
    const gone: number[] = [];
    for (const s of this.state.stems) {
      const to = s.hidden ? gone : live;
      for (let i = 3; i < s.points.length; i++) if (i % 3 === 0) to.push(...s.points.slice(i - 3, i + 3));
    }
    this.all = [live, gone].map((points, i) => {
      const geo = new THREE.BufferGeometry();
      geo.setAttribute("position", new THREE.Float32BufferAttribute(points, 3));
      const mat = i
        ? new THREE.LineDashedMaterial({ color: HIDDEN, dashSize: 0.06, gapSize: 0.05, depthTest: false, transparent: true, opacity: 0.8, toneMapped: false, fog: false })
        : new THREE.LineBasicMaterial({ color: LINE, depthTest: false, transparent: true, opacity: 0.4, toneMapped: false, fog: false });
      const lines = new THREE.LineSegments(geo, mat);
      if (i) lines.computeLineDistances();
      lines.renderOrder = 60 + i;
      lines.frustumCulled = false;
      this.group.add(lines);
      return lines;
    });
    this.shown = this.state.stems;
  }

  /** The chosen stem, moved as `bend` says when that is not (yet) what the server built. */
  private drawChosen(bend: Knot[] | undefined) {
    const s = this.chosen;
    if (!s || this.state.tool === "rules") {
      this.setLine(this.picked, null);
      this.handles.visible = false;
      this.spots = [];
      return;
    }
    const moved = (t: number, at: Vec3): Vec3 => {
      if (bend === this.state.built) return at;
      const now = displaced(bend, t);
      const was = displaced(this.state.built, t);
      return [at[0] + now[0] - was[0], at[1] + now[1] - was[1], at[2] + now[2] - was[2]];
    };
    const parts = partsOf(s);
    this.setLine(this.picked, parts.flatMap((t, i) => moved(t, [s.points[3 * i], s.points[3 * i + 1], s.points[3 * i + 2]])));
    this.spots = this.state.tool === "stem" && !s.hidden ? handlesOf(bend).map((t) => ({ t, at: new THREE.Vector3(...moved(t, placeOn(s, t, parts).at)) })) : [];
    this.handles.visible = this.spots.length > 0;
    const geo = this.handles.geometry;
    geo.setAttribute("position", new THREE.Float32BufferAttribute(this.spots.flatMap((p) => p.at.toArray()), 3));
    this.colorHandles();
  }

  private colorHandles() {
    const c = new THREE.Color();
    this.handles.geometry.setAttribute("color", new THREE.Float32BufferAttribute(this.spots.flatMap((_, i) => c.setHex(i === this.active ? 0xffffff : PICKED).toArray()), 3));
  }

  // ---- pointer ---------------------------------------------------------------------------------------------------------
  private aim(e: PointerEvent) {
    const r = this.view.canvas.getBoundingClientRect();
    this.ray.setFromCamera(new THREE.Vector2(((e.clientX - r.left) / r.width) * 2 - 1, 1 - ((e.clientY - r.top) / r.height) * 2), this.view.camera);
    return { x: e.clientX - r.left, y: e.clientY - r.top, w: r.width, h: r.height };
  }

  private handleAt(e: PointerEvent): number {
    const p = this.aim(e);
    const v = new THREE.Vector3();
    return this.spots.findIndex(({ at }) => {
      v.copy(at).project(this.view.camera);
      return v.z < 1 && Math.hypot(((v.x + 1) / 2) * p.w - p.x, ((1 - v.y) / 2) * p.h - p.y) <= HANDLE;
    });
  }

  /** The stem under the pointer: the bark hit first, else the nearest line on screen. */
  private stemUnder(e: PointerEvent): { index: number; t: number } | null {
    const p = this.aim(e);
    const bark: THREE.Object3D[] = [];
    this.view.tree()?.traverse((o) => {
      const m = o as THREE.Mesh;
      if (m.isMesh && ((m.userData.shaded ?? m.material) as THREE.Material).alphaTest === 0) bark.push(m);
    });
    const hit = this.ray.intersectObjects(bark, false)[0];
    const { stems } = this.state;
    if (hit) return stemAt(stems, hit.point.toArray() as Vec3);
    const v = new THREE.Vector3();
    let best: { index: number; t: number; off: number } | null = null;
    stems.forEach((s, index) => {
      const n = s.radii.length;
      let ax = 0;
      let ay = 0;
      let ok = false;
      for (let i = 0; i < n; i++) {
        v.fromArray(s.points, 3 * i).project(this.view.camera);
        const x = ((v.x + 1) / 2) * p.w;
        const y = ((1 - v.y) / 2) * p.h;
        const front = v.z < 1;
        if (ok && front) {
          const dx = x - ax;
          const dy = y - ay;
          const f = THREE.MathUtils.clamp(((p.x - ax) * dx + (p.y - ay) * dy) / (dx * dx + dy * dy || 1), 0, 1);
          const off = Math.hypot(p.x - ax - dx * f, p.y - ay - dy * f);
          if (off <= NEAR && (!best || off < best.off)) best = { index, t: (i - 1 + f) / (n - 1), off };
        }
        [ax, ay, ok] = [x, y, front];
      }
    });
    return best;
  }

  private facing(at: THREE.Vector3): THREE.Plane {
    return new THREE.Plane().setFromNormalAndCoplanarPoint(this.view.camera.getWorldDirection(new THREE.Vector3()), at);
  }

  private grab(e: PointerEvent) {
    this.view.controls.enabled = false;
    this.view.canvas.setPointerCapture(e.pointerId);
    this.view.canvas.style.cursor = "grabbing";
    e.preventDefault();
    e.stopImmediatePropagation(); // no orbit on this press
  }

  down = (e: PointerEvent) => {
    const { tool, stems, bend } = this.state;
    if (tool === "rules" || e.button !== 0 || e.target !== this.view.canvas) return;
    this.press = { x: e.clientX, y: e.clientY };
    if (tool === "stem") {
      const i = this.handleAt(e);
      if (i < 0) return;
      const { t, at } = this.spots[i];
      this.active = i;
      this.bending = { t, plane: this.facing(at), from: at.clone(), bend: bend ?? [] };
      this.colorHandles();
      return this.grab(e);
    }
    const under = this.stemUnder(e);
    if (!under || stems[under.index].hidden) return; // beside the tree the view still turns
    const at = placeOn(stems[under.index], under.t).at;
    this.stroke = { on: stems[under.index].path, t: under.t, plane: this.facing(new THREE.Vector3(...at)), line: [at] };
    this.grab(e);
  };

  move = (e: PointerEvent) => {
    if (this.state.tool === "rules") return;
    if (this.bending || this.stroke) {
      this.aim(e);
      const at = this.ray.ray.intersectPlane((this.bending ?? this.stroke)!.plane, new THREE.Vector3());
      e.stopImmediatePropagation();
      if (!at) return;
      if (this.bending) {
        const { t, from } = this.bending;
        this.bending.bend = moveKnot(this.state.bend, t, at.sub(from).toArray() as Vec3);
        this.drawChosen(this.bending.bend);
        this.active = this.spots.findIndex((p) => Math.abs(p.t - t) < 1e-3);
        this.colorHandles();
      } else {
        this.stroke!.line.push(at.toArray() as Vec3);
        this.setLine(this.pen, this.stroke!.line.flat());
      }
      this.view.render();
      return;
    }
    if (e.buttons || this.hovering) return;
    this.hovering = requestAnimationFrame(() => {
      this.hovering = 0;
      if (this.state.tool === "rules" || this.press) return;
      const spot = this.handleAt(e);
      const under = spot < 0 ? this.stemUnder(e) : null;
      const s = under && this.state.stems[under.index];
      this.setLine(this.hover, s && s.path !== this.state.stem ? s.points : null);
      this.view.canvas.style.cursor = spot >= 0 ? "grab" : s ? (this.state.tool === "draw" ? "crosshair" : "pointer") : "";
      this.view.render();
    });
  };

  up = (e: PointerEvent) => {
    const { press, bending, stroke } = this;
    this.press = this.bending = this.stroke = null;
    if (this.state.tool === "rules" || !press) return;
    const click = Math.hypot(e.clientX - press.x, e.clientY - press.y) < CLICK;
    const events = this.view.events();
    if (bending || stroke) {
      this.view.controls.enabled = true;
      if (this.view.canvas.hasPointerCapture(e.pointerId)) this.view.canvas.releasePointerCapture(e.pointerId);
      this.view.canvas.style.cursor = "";
      if (e.type === "pointercancel" || click) {
        this.setLine(this.pen, null);
        this.drawChosen(this.state.bend);
        this.view.render();
        if (stroke && click && e.type !== "pointercancel") events?.onPick(stroke.on);
        return;
      }
      // the line stays as it was drawn until the new build arrives
      if (bending) events?.onBend(this.state.stem!, bending.bend);
      else events?.onDraw(stroke!.on, stroke!.t, stroke!.line);
      return;
    }
    if (!click || e.type === "pointercancel") return; // it was an orbit
    const under = this.stemUnder(e);
    events?.onPick(under ? this.state.stems[under.index].path : null);
  };

  /** Where a stem is on screen (page pixels): scripts press there. */
  screen(path: string, t: number): [number, number] | null {
    const s = this.state.stems.find((x) => x.path === path);
    if (!s) return null;
    const v = new THREE.Vector3(...placeOn(s, t).at).project(this.view.camera);
    const r = this.view.canvas.getBoundingClientRect();
    return [r.left + ((v.x + 1) / 2) * r.width, r.top + ((1 - v.y) / 2) * r.height];
  }

  dispose() {
    cancelAnimationFrame(this.hovering);
    this.view.scene.remove(this.group);
    (this.handles.material as THREE.PointsMaterial).map?.dispose();
    disposeObject(this.group);
  }
}
