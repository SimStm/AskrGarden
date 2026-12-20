// Scene dressing for the three.js preview: the SpeedTree-style sky gradient, the matte ground with its 1 m grid,
// and the height figure with the measuring ruler. All of it is original geometry and canvas 2D drawing.
import * as THREE from "three";
import type { Lang } from "../types";
import type { TreeFrame } from "./viewportFrame";

/** fog colour of the scene look: the tone-mapped value that matches the sky's horizon band */
export const FOG_COLOR = 0xe2dfd5;
const GROUND_RADIUS = 1500;

// ---- sky -------------------------------------------------------------------------------------------------------------

export interface SkyRig {
  mesh: THREE.Mesh;
  setSun(dir: THREE.Vector3): void;
  /** keep the ray gradient exact when the canvas or the camera changes */
  setCamera(fovDeg: number, aspect: number): void;
  dispose: () => void;
}

/**
 * Full-screen sky: a ray gradient in world space, soft blue at the top fading to a pale warm beige at the horizon and
 * to the fog colour below it. Drawn first, without depth, so it is always behind the scene. Colours are final sRGB
 * (no tone mapping pass on this shader).
 */
export function makeSky(): SkyRig {
  const uniforms = {
    uSunDir: { value: new THREE.Vector3(0.45, 0.7, 0.55).normalize() },
    uTanHalf: { value: Math.tan(THREE.MathUtils.degToRad(20)) },
    uAspect: { value: 1 },
  };
  const material = new THREE.ShaderMaterial({
    uniforms,
    depthTest: false,
    depthWrite: false,
    vertexShader: /* glsl */ `
      uniform float uTanHalf;
      uniform float uAspect;
      varying vec3 vDir;
      void main() {
        // the view ray through this corner of the 2x2 quad, turned to world space
        vec3 viewDir = vec3(position.x * uTanHalf * uAspect, position.y * uTanHalf, -1.0);
        vDir = (vec4(viewDir, 0.0) * viewMatrix).xyz;
        gl_Position = vec4(position.xy, 1.0, 1.0);
      }`,
    fragmentShader: /* glsl */ `
      uniform vec3 uSunDir;
      varying vec3 vDir;
      void main() {
        vec3 d = normalize(vDir);
        float h = d.y;
        vec3 zenith = vec3(0.33, 0.52, 0.76);
        vec3 mid = vec3(0.62, 0.76, 0.88);
        vec3 horizon = vec3(0.93, 0.90, 0.82);
        vec3 haze = vec3(0.86, 0.84, 0.79);
        vec3 c = mix(horizon, mid, smoothstep(0.0, 0.24, h));
        c = mix(c, zenith, smoothstep(0.22, 0.85, h));
        c = mix(c, haze, smoothstep(0.0, 0.30, -h));
        // a soft glow around the sun, in the same direction as the directional light
        float s = max(dot(d, uSunDir), 0.0);
        c += vec3(1.0, 0.82, 0.55) * (pow(s, 120.0) * 0.55 + pow(s, 8.0) * 0.10);
        gl_FragColor = vec4(c, 1.0);
      }`,
  });
  const mesh = new THREE.Mesh(new THREE.PlaneGeometry(2, 2), material);
  mesh.frustumCulled = false;
  mesh.renderOrder = -1000;
  mesh.name = "sky";
  return {
    mesh,
    setSun: (dir) => uniforms.uSunDir.value.copy(dir),
    setCamera: (fovDeg, aspect) => {
      uniforms.uTanHalf.value = Math.tan(THREE.MathUtils.degToRad(fovDeg) / 2);
      uniforms.uAspect.value = aspect;
    },
    dispose: () => {
      mesh.geometry.dispose();
      material.dispose();
    },
  };
}

// ---- ground and grid -------------------------------------------------------------------------------------------------

/** The large matte beige/olive ground plane of the scene look; it receives the sun's shadow. */
export function makeGround(): THREE.Mesh {
  const geo = new THREE.CircleGeometry(1, 96);
  geo.rotateX(-Math.PI / 2);
  const mat = new THREE.MeshStandardMaterial({ color: 0xb3a98b, roughness: 0.97, metalness: 0 });
  const mesh = new THREE.Mesh(geo, mat);
  mesh.scale.setScalar(GROUND_RADIUS);
  mesh.receiveShadow = true;
  mesh.name = "scene-ground";
  return mesh;
}

/** Subtle 1 m grid on the ground (a darker line every 5 m); the scene fog fades it out with distance. */
export function makeSceneGrid(): THREE.LineSegments {
  const half = 600; // the fog is fully opaque before this edge, so no grid line ever ends in plain sight
  const pos: number[] = [];
  const col: number[] = [];
  const minor = new THREE.Color(0x7f765f);
  const major = new THREE.Color(0x5e5643);
  for (const axis of [0, 1]) {
    for (let i = -half; i <= half; i++) {
      const c = i % 5 === 0 ? major : minor;
      if (axis === 0) pos.push(i, 0, -half, i, 0, half);
      else pos.push(-half, 0, i, half, 0, i);
      for (let k = 0; k < 4; k++) col.push(c.r, c.g, c.b);
    }
  }
  const geo = new THREE.BufferGeometry();
  geo.setAttribute("position", new THREE.Float32BufferAttribute(pos, 3));
  geo.setAttribute("color", new THREE.Float32BufferAttribute(col, 3));
  const mat = new THREE.LineBasicMaterial({ vertexColors: true, transparent: true, opacity: 0.55, depthWrite: false });
  const grid = new THREE.LineSegments(geo, mat);
  grid.position.y = 0.04;
  grid.renderOrder = 2;
  grid.name = "scene-grid";
  return grid;
}

// ---- height figure and ruler -----------------------------------------------------------------------------------------

export interface ScaleRig {
  group: THREE.Group;
  /** dark brown on the beige ground (scene); light warm gray on the dark backgrounds */
  setPalette: (scene: boolean) => void;
  dispose: () => void;
}

const FIGURE_HEIGHT = 1.8;
const INK_DARK = 0x3a3227;
const INK_LIGHT = 0xd9d2c4;

/**
 * The 1.8 m human figure and the vertical ruler that stand beside the tree on the ground, outside its crown:
 * a tick every metre (longer every 5), the height in metres and feet above the top, and a ground tick at the base.
 */
export function buildScaleRig(frame: TreeFrame, lang: Lang): ScaleRig {
  const group = new THREE.Group();
  group.name = "scale-rig";
  const top = frame.height;
  const k = Math.max(top / 10, 0.5); // size factor for the spacing and the labels, so text keeps its share of the view
  const z0 = frame.centre.z;
  const figX = frame.box.max.x + 0.6 * k;
  const rulerX = figX + 0.8 * k;

  // the ruler: vertical line, ticks every metre (crossed so they read from any side), ground tick at 0
  const majorLen = 0.34 * k;
  const minorLen = 0.16 * k;
  const pts: number[] = [];
  const seg = (ax: number, ay: number, az: number, bx: number, by: number, bz: number) => pts.push(ax, ay, az, bx, by, bz);
  seg(rulerX, 0, z0, rulerX, top, z0);
  for (let m = 1; m <= Math.floor(top + 1e-6); m++) {
    const len = m % 5 === 0 ? majorLen : minorLen;
    seg(rulerX, m, z0, rulerX + len, m, z0);
    seg(rulerX, m, z0, rulerX, m, z0 + len * 0.6);
  }
  seg(rulerX - 0.22 * k, 0.01, z0, rulerX + 0.22 * k, 0.01, z0);
  seg(rulerX, 0.01, z0 - 0.22 * k, rulerX, 0.01, z0 + 0.22 * k);
  const geo = new THREE.BufferGeometry();
  geo.setAttribute("position", new THREE.Float32BufferAttribute(pts, 3));
  const lineMat = new THREE.LineBasicMaterial({ color: INK_DARK, transparent: true, opacity: 0.85, depthWrite: false });
  const lines = new THREE.LineSegments(geo, lineMat);
  lines.renderOrder = 4;
  group.add(lines);

  // labels are canvas sprites: they face the camera and keep their world size
  const sprites: THREE.Sprite[] = [];
  const addSprite = (tex: THREE.CanvasTexture, height: number, aspect: number, x: number, y: number, order: number, opacity = 0.95) => {
    const mat = new THREE.SpriteMaterial({ map: tex, transparent: true, depthWrite: false, opacity });
    const sp = new THREE.Sprite(mat);
    sp.scale.set(height * aspect, height, 1);
    sp.position.set(x, y, z0);
    sp.renderOrder = order;
    sprites.push(sp);
    group.add(sp);
  };
  const tickH = 0.3 * k;
  for (let m = 5; m <= top + 1e-6; m += 5) {
    const tex = canvasTexture(128, 64, (g) => drawText(g, `${m}`, 128, 64, 700, 44));
    addSprite(tex, tickH, 2, rulerX + majorLen + 0.34 * k, m, 6);
  }
  const metres = top.toFixed(1).replace(".", lang === "pt" ? "," : ".");
  const feet = Math.round(top * 3.28084);
  const heightTex = canvasTexture(384, 80, (g) => drawText(g, `${metres} m (${feet} ft)`, 384, 80, 700, 46));
  addSprite(heightTex, 0.44 * k, 384 / 80, rulerX, top + 0.55 * k, 6);
  // the figure stands on the ground with its centre at half its height
  const figTex = canvasTexture(128, 256, drawFigure);
  addSprite(figTex, FIGURE_HEIGHT, 0.5, figX, FIGURE_HEIGHT / 2, 5, 0.82);

  const setPalette = (scene: boolean) => {
    const ink = scene ? INK_DARK : INK_LIGHT;
    lineMat.color.setHex(ink);
    for (const sp of sprites) (sp.material as THREE.SpriteMaterial).color.setHex(ink);
  };
  setPalette(true);
  return { group, setPalette, dispose: () => disposeObject(group) };
}

function canvasTexture(w: number, h: number, draw: (g: CanvasRenderingContext2D) => void): THREE.CanvasTexture {
  const cv = document.createElement("canvas");
  cv.width = w;
  cv.height = h;
  draw(cv.getContext("2d")!);
  const tex = new THREE.CanvasTexture(cv);
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.anisotropy = 4;
  return tex;
}

/** White text on transparent, shrunk to fit the canvas; the sprite's colour tints it. */
function drawText(g: CanvasRenderingContext2D, text: string, w: number, h: number, weight: number, maxSize: number): void {
  const family = `"Segoe UI", system-ui, -apple-system, Roboto, sans-serif`;
  let size = maxSize;
  for (; size > 10; size -= 2) {
    g.font = `${weight} ${size}px ${family}`;
    if (g.measureText(text).width <= w - 12) break;
  }
  g.textAlign = "center";
  g.textBaseline = "middle";
  g.fillStyle = "#fff";
  g.fillText(text, w / 2, h / 2 + 2);
}

/** Neutral standing silhouette filling a 128 x 256 canvas (0.9 m x 1.8 m in the scene). */
function drawFigure(g: CanvasRenderingContext2D): void {
  g.fillStyle = "#fff";
  g.strokeStyle = "#fff";
  g.lineCap = "round";
  g.lineJoin = "round";
  // head and neck
  g.beginPath();
  g.ellipse(64, 22, 12.5, 16.5, 0, 0, Math.PI * 2);
  g.fill();
  g.fillRect(58, 34, 12, 18);
  // torso
  g.beginPath();
  g.moveTo(44, 56);
  g.quadraticCurveTo(64, 47, 84, 56);
  g.lineTo(86, 92);
  g.lineTo(80, 118);
  g.lineTo(82, 150);
  g.lineTo(46, 150);
  g.lineTo(48, 118);
  g.lineTo(42, 92);
  g.closePath();
  g.fill();
  // arms
  g.lineWidth = 11.5;
  g.beginPath();
  g.moveTo(45, 64);
  g.lineTo(38, 112);
  g.lineTo(37, 160);
  g.moveTo(83, 64);
  g.lineTo(90, 112);
  g.lineTo(91, 160);
  g.stroke();
  // legs
  g.lineWidth = 15;
  g.beginPath();
  g.moveTo(55, 150);
  g.lineTo(53, 200);
  g.lineTo(51, 242);
  g.moveTo(73, 150);
  g.lineTo(75, 200);
  g.lineTo(77, 242);
  g.stroke();
  // feet
  g.beginPath();
  g.ellipse(48, 246, 11, 5.5, 0, 0, Math.PI * 2);
  g.ellipse(80, 246, 11, 5.5, 0, 0, Math.PI * 2);
  g.fill();
}

/** Dispose every geometry, material and texture under an object and detach it from its parent. */
export function disposeObject(root: THREE.Object3D): void {
  root.removeFromParent();
  root.traverse((o) => {
    const m = o as THREE.Mesh;
    m.geometry?.dispose();
    if (!m.material) return;
    for (const mat of Array.isArray(m.material) ? m.material : [m.material]) {
      for (const v of Object.values(mat)) if (v instanceof THREE.Texture) v.dispose();
      mat.dispose();
    }
  });
}
