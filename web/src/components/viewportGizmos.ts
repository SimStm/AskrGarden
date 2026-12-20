// Scene handles drawn in the preview: the sun (a glowing handle on a hemisphere, its azimuth ring on the ground and
// the line from the tree base towards it) and the wind arrow. Both live in the scene at the tree's scale; the
// pointer hit tests here tell Viewport.tsx what was grabbed, and it does the dragging.
import * as THREE from "three";
import { disposeObject } from "./viewportDressing";
import type { TreeFrame } from "./viewportFrame";

export const SUN_COLOR = 0xffb92e;
export const WIND_COLOR = 0x2a86d8;
const ORDER = 50;

/** Unit vector towards the sun: azimuth in degrees (0 = +Z, 90 = +X) and elevation above the horizon. */
export function sunDirection(azimuth: number, elevation: number): THREE.Vector3 {
  const az = THREE.MathUtils.degToRad(azimuth);
  const el = THREE.MathUtils.degToRad(elevation);
  return new THREE.Vector3(Math.sin(az) * Math.cos(el), Math.sin(el), Math.cos(az) * Math.cos(el));
}

/** Unit horizontal vector the wind blows towards (0 = +Z, 90 = +X, degrees). */
export function windDirection(dir: number): THREE.Vector3 {
  const a = THREE.MathUtils.degToRad(dir);
  return new THREE.Vector3(Math.sin(a), 0, Math.cos(a));
}

export interface GizmoSize {
  /** radius of the ring on the ground around the tree base */
  ring: number;
  /** distance from the tree centre to the sun handle */
  arm: number;
}

/** Sizes that keep both handles around the tree without leaving the framed view (see frameBox). */
export function gizmoSize(f: TreeFrame): GizmoSize {
  const r = Math.max(f.size.x, f.size.y, f.size.z) * 0.5;
  return {
    ring: Math.max(f.crownRadius * 1.25, f.height * 0.4, 0.8),
    arm: Math.max(Math.min(f.height * 0.55, r * 1.02), r * 0.55, 0.5),
  };
}

function basicMat(color: number, opacity: number): THREE.MeshBasicMaterial {
  return new THREE.MeshBasicMaterial({
    color,
    transparent: true,
    opacity,
    depthTest: false, // the handles read through the foliage, like any rotation gizmo
    depthWrite: false,
    toneMapped: false,
    fog: false,
    side: THREE.DoubleSide,
  });
}

function glowTexture(): THREE.CanvasTexture {
  const s = 128;
  const cv = document.createElement("canvas");
  cv.width = cv.height = s;
  const g = cv.getContext("2d")!;
  const grad = g.createRadialGradient(s / 2, s / 2, 0, s / 2, s / 2, s / 2);
  grad.addColorStop(0, "rgba(255,255,255,1)");
  grad.addColorStop(0.22, "rgba(255,238,176,0.95)");
  grad.addColorStop(0.5, "rgba(255,206,92,0.36)");
  grad.addColorStop(1, "rgba(255,190,60,0)");
  g.fillStyle = grad;
  g.fillRect(0, 0, s, s);
  const tex = new THREE.CanvasTexture(cv);
  tex.colorSpace = THREE.SRGBColorSpace;
  return tex;
}

// ---- sun handle ------------------------------------------------------------------------------------------------------

export interface SunGizmo {
  group: THREE.Group;
  base: THREE.Vector3;
  /** world position of the glowing handle and its radius, for the hit test */
  handlePos: THREE.Vector3;
  handleRadius: number;
  knobPos: THREE.Vector3;
  knobRadius: number;
  ringRadius: number;
  set: (azimuth: number, elevation: number, frame: TreeFrame) => void;
  dispose: () => void;
}

export function makeSunGizmo(): SunGizmo {
  const group = new THREE.Group();
  group.name = "sun-gizmo";
  group.visible = false;
  const base = new THREE.Vector3();
  const handlePos = new THREE.Vector3();
  const knobPos = new THREE.Vector3();
  const line = basicMat(SUN_COLOR, 0.9);
  const solid = basicMat(0xffcf52, 1);
  const bright = basicMat(0xfff4c8, 1);

  const ring = new THREE.Mesh(new THREE.RingGeometry(0.955, 1, 128), line);
  ring.rotation.x = -Math.PI / 2;
  ring.renderOrder = ORDER;

  const azLine = new THREE.Mesh(new THREE.BoxGeometry(1, 1, 1), line);
  azLine.renderOrder = ORDER;

  const knob = new THREE.Mesh(new THREE.SphereGeometry(1, 20, 14), solid);
  knob.renderOrder = ORDER + 1;

  const handle = new THREE.Mesh(new THREE.SphereGeometry(1, 24, 16), bright);
  handle.renderOrder = ORDER + 1;

  const glowMat = new THREE.SpriteMaterial({
    map: glowTexture(),
    transparent: true,
    depthTest: false,
    depthWrite: false,
    toneMapped: false,
    fog: false,
    opacity: 0.95,
  });
  const glow = new THREE.Sprite(glowMat);
  glow.renderOrder = ORDER;

  // the elevation line from the ring up to the handle
  const elevGeo = new THREE.BufferGeometry();
  elevGeo.setAttribute("position", new THREE.BufferAttribute(new Float32Array(6), 3));
  const elevMat = new THREE.LineBasicMaterial({ color: SUN_COLOR, transparent: true, opacity: 0.6, depthTest: false, toneMapped: false, fog: false });
  const elev = new THREE.Line(elevGeo, elevMat);
  elev.frustumCulled = false;
  elev.renderOrder = ORDER;

  group.add(ring, azLine, elev, knob, glow, handle);

  const gizmo: SunGizmo = {
    group,
    base,
    handlePos,
    handleRadius: 0.25,
    knobPos,
    knobRadius: 0.08,
    ringRadius: 2,
    set(azimuth, elevation, frame) {
      const { ring: ringR, arm } = gizmoSize(frame);
      const dir = sunDirection(azimuth, elevation);
      const horiz = windDirection(azimuth);
      const hr = Math.max(arm * 0.075, 0.06);
      const kr = Math.max(ringR * 0.05, 0.05);
      const t = Math.max(ringR * 0.016, 0.02);
      gizmo.ringRadius = ringR;
      gizmo.handleRadius = hr;
      gizmo.knobRadius = kr;
      handlePos.copy(frame.centre).addScaledVector(dir, arm);
      knobPos.set(base.x + horiz.x * ringR, kr + 0.03, base.z + horiz.z * ringR);
      ring.position.set(base.x, 0.05, base.z);
      ring.scale.setScalar(ringR);
      azLine.position.set(base.x + horiz.x * ringR * 0.5, 0.06, base.z + horiz.z * ringR * 0.5);
      azLine.rotation.set(0, THREE.MathUtils.degToRad(azimuth), 0);
      azLine.scale.set(t, t * 0.35, ringR);
      knob.position.copy(knobPos);
      knob.scale.setScalar(kr);
      handle.position.copy(handlePos);
      handle.scale.setScalar(hr);
      glow.position.copy(handlePos);
      glow.scale.setScalar(hr * 4.4);
      const p = elevGeo.getAttribute("position") as THREE.BufferAttribute;
      p.setXYZ(0, knobPos.x, knobPos.y, knobPos.z);
      p.setXYZ(1, handlePos.x, handlePos.y, handlePos.z);
      p.needsUpdate = true;
    },
    dispose() {
      disposeObject(group);
    },
  };
  return gizmo;
}

// ---- wind handle -----------------------------------------------------------------------------------------------------

export interface WindGizmo {
  group: THREE.Group;
  base: THREE.Vector3;
  dirVec: THREE.Vector3;
  ringRadius: number;
  set: (dirDeg: number, strength: number, frame: TreeFrame) => void;
  dispose: () => void;
}

export function makeWindGizmo(): WindGizmo {
  const group = new THREE.Group();
  group.name = "wind-gizmo";
  group.visible = false;
  const base = new THREE.Vector3();
  const dirVec = new THREE.Vector3(0, 0, 1);
  const line = basicMat(WIND_COLOR, 0.9);
  const solid = basicMat(WIND_COLOR, 1);

  const ring = new THREE.Mesh(new THREE.RingGeometry(0.955, 1, 128), line);
  ring.rotation.x = -Math.PI / 2;
  ring.renderOrder = ORDER;

  // the arrow is built around the origin pointing along +Z for a ring radius of 1; set() turns and scales it
  const arrow = new THREE.Group();
  const shaft = new THREE.Mesh(new THREE.BoxGeometry(1, 1, 1), solid);
  shaft.scale.set(0.05, 0.03, 0.72);
  shaft.position.set(0, 0.016, 0.42);
  shaft.renderOrder = ORDER + 1;
  const headGeo = new THREE.ConeGeometry(0.115, 0.34, 24);
  headGeo.rotateX(Math.PI / 2); // point along +Z
  const head = new THREE.Mesh(headGeo, solid);
  head.position.set(0, 0.115, 0.93);
  head.renderOrder = ORDER + 1;
  arrow.add(shaft, head);

  // stream lines either side of the arrow
  const streamMat = new THREE.LineBasicMaterial({ color: WIND_COLOR, transparent: true, opacity: 0.8, depthTest: false, toneMapped: false, fog: false });
  const streams = [
    { x: -0.26, z0: 0.08, z1: 1.14, amp: 0.05, phase: 0.0 },
    { x: 0.26, z0: 0.08, z1: 1.14, amp: 0.05, phase: 2.1 },
    { x: -0.44, z0: 0.2, z1: 0.95, amp: 0.04, phase: 4.0 },
    { x: 0.44, z0: 0.2, z1: 0.95, amp: 0.04, phase: 5.2 },
  ];
  for (const spec of streams) {
    const pts: number[] = [];
    const n = 28;
    for (let i = 0; i <= n; i++) {
      const u = i / n;
      const z = THREE.MathUtils.lerp(spec.z0, spec.z1, u);
      const taper = Math.sin(Math.PI * u); // the wave fades in and out at the ends
      pts.push(spec.x + Math.sin(z * 9 + spec.phase) * spec.amp * taper, 0.03, z);
    }
    const g = new THREE.BufferGeometry();
    g.setAttribute("position", new THREE.Float32BufferAttribute(pts, 3));
    const ln = new THREE.Line(g, streamMat);
    ln.renderOrder = ORDER;
    arrow.add(ln);
  }
  group.add(ring, arrow);

  const gizmo: WindGizmo = {
    group,
    base,
    dirVec,
    ringRadius: 2,
    set(dirDeg, strength, frame) {
      const { ring: ringR } = gizmoSize(frame);
      gizmo.ringRadius = ringR;
      dirVec.copy(windDirection(dirDeg));
      ring.position.set(base.x, 0.05, base.z);
      ring.scale.setScalar(ringR);
      arrow.position.set(base.x, 0.06, base.z);
      arrow.rotation.set(0, THREE.MathUtils.degToRad(dirDeg), 0);
      arrow.scale.setScalar(ringR);
      streamMat.opacity = 0.45 + 0.45 * THREE.MathUtils.clamp(strength, 0, 1);
    },
    dispose() {
      disposeObject(group);
    },
  };
  return gizmo;
}

// ---- pointer hit tests -----------------------------------------------------------------------------------------------

/** The pointer on a viewport canvas and the camera it looks through. */
export interface PointerRay {
  camera: THREE.PerspectiveCamera;
  /** canvas pixels, origin at the top-left corner */
  x: number;
  y: number;
  width: number;
  height: number;
}

const raycaster = new THREE.Raycaster();
const ndc = new THREE.Vector2();

/** Where the pointer ray meets the ground plane y = 0 (null when it points at the horizon or the sky). */
export function groundPoint(p: PointerRay): THREE.Vector3 | null {
  ndc.set((p.x / p.width) * 2 - 1, -(p.y / p.height) * 2 + 1);
  raycaster.setFromCamera(ndc, p.camera);
  const { origin, direction } = raycaster.ray;
  if (direction.y > -1e-4) return null;
  const t = -origin.y / direction.y;
  if (t <= 0) return null;
  return origin.clone().addScaledVector(direction, t);
}

function pixelsOf(point: THREE.Vector3, p: PointerRay): { x: number; y: number; inFront: boolean } {
  const v = point.clone().project(p.camera);
  return { x: (v.x * 0.5 + 0.5) * p.width, y: (-v.y * 0.5 + 0.5) * p.height, inFront: v.z > -1 && v.z < 1 };
}

/** How many pixels one metre spans at a world point, so grab areas stay usable at any zoom. */
function pxPerMetre(point: THREE.Vector3, p: PointerRay): number {
  const d = point.distanceTo(p.camera.position);
  return p.height / (2 * d * Math.tan(THREE.MathUtils.degToRad(p.camera.fov) / 2));
}

export type SunPart = "handle" | "knob" | "ring" | "";
export type WindPart = "arrow" | "ring" | "";

/** What of the sun handle is under the pointer: the glowing handle, the ring knob (or the ring band on the ground). */
export function hitSun(g: SunGizmo, p: PointerRay): SunPart {
  const hp = pixelsOf(g.handlePos, p);
  if (hp.inFront && Math.hypot(hp.x - p.x, hp.y - p.y) < Math.max(g.handleRadius * pxPerMetre(g.handlePos, p) * 1.3, 20)) return "handle";
  const kp = pixelsOf(g.knobPos, p);
  if (kp.inFront && Math.hypot(kp.x - p.x, kp.y - p.y) < Math.max(g.knobRadius * pxPerMetre(g.knobPos, p) * 1.8, 16)) return "knob";
  const q = groundPoint(p);
  if (q) {
    const r = Math.hypot(q.x - g.base.x, q.z - g.base.z);
    const band = Math.max(g.ringRadius * 0.09, 9 / pxPerMetre(g.base, p));
    if (Math.abs(r - g.ringRadius) < band) return "ring";
  }
  return "";
}

/** What of the wind handle is under the pointer: the arrow (head, or the strip along the wind) or the ring band. */
export function hitWind(g: WindGizmo, p: PointerRay): WindPart {
  const tip = g.base.clone().addScaledVector(g.dirVec, g.ringRadius * 0.95);
  tip.y = g.ringRadius * 0.12 + 0.06;
  const tp = pixelsOf(tip, p);
  if (tp.inFront && Math.hypot(tp.x - p.x, tp.y - p.y) < Math.max(g.ringRadius * 0.16 * pxPerMetre(tip, p), 22)) return "arrow";
  const q = groundPoint(p);
  if (q) {
    const dx = q.x - g.base.x;
    const dz = q.z - g.base.z;
    const R = g.ringRadius;
    const along = dx * g.dirVec.x + dz * g.dirVec.z;
    const across = Math.abs(dx * g.dirVec.z - dz * g.dirVec.x);
    if (along > 0.12 * R && along < 1.22 * R && across < 0.16 * R + 6 / pxPerMetre(g.base, p)) return "arrow";
    const r = Math.hypot(dx, dz);
    if (Math.abs(r - R) < Math.max(R * 0.09, 9 / pxPerMetre(g.base, p))) return "ring";
  }
  return "";
}
