// three.js preview. It only displays the GLB the server built (no geometry is made here).
import { useEffect, useRef } from "react";
import * as THREE from "three";
import { OrbitControls } from "three/examples/jsm/controls/OrbitControls.js";
import { RoomEnvironment } from "three/examples/jsm/environments/RoomEnvironment.js";
import { GLTFLoader, type GLTF } from "three/examples/jsm/loaders/GLTFLoader.js";
import { cardWireframe, disposeImpostor, makeImpostor, setImpostorOptions } from "../impostor";
import type { ImpostorMeta, ImpostorOptions } from "../impostor";
import type { ViewportCfg } from "../prefs";
import type { BoneRow, BuildInfo, FileLight, Lang } from "../types";
import {
  FOG_COLOR,
  buildScaleRig,
  disposeObject,
  makeGround,
  makeSky,
  type ScaleRig,
  type SkyRig,
} from "./viewportDressing";
import { DEFAULT_FRAME, treeFrame, type TreeFrame } from "./viewportFrame";
import {
  hitSun,
  hitWind,
  makeSunGizmo,
  makeWindGizmo,
  sunDirection,
  windDirection,
  type PointerRay,
  type SunGizmo,
  type WindGizmo,
} from "./viewportGizmos";
import { FILE_AMBIENT, FILE_EXPOSURE, FILE_MIRROR, LEAF_MIRROR, makeSkyLight, patchGround, skyOf, patchTreeMaterial, treeDepthMaterial, type GroundUniforms } from "./viewportLight";
import { GpuClock, nextScale } from "./viewportPace";
import { StemTools, type StemEvents, type StemState } from "./viewportStems";
import { DEBUG_WIND_VERTEX, makeWindUniforms, setWindProfile, type WindUniforms } from "./viewportWind";
import { DEFAULT_WIND, type WindProfile } from "./windModel";

export interface ImpostorView {
  meta: ImpostorMeta;
  colorUrl: string;
  normalDepthUrl: string;
  /** the document changed since this bake */
  stale?: boolean;
}

export type ViewName = "persp" | "front" | "back" | "left" | "right" | "top" | "bottom";
export type ViewBackground = ViewportCfg["background"];
export type GizmoMode = ViewportCfg["gizmo"];

/** What a viewport exposes to its overlays (axis gizmo, impostor debug), the smoke test and the console. */
export interface ViewHandle {
  renderer: THREE.WebGLRenderer;
  scene: THREE.Scene;
  camera: THREE.PerspectiveCamera;
  controls: OrbitControls;
  tree: THREE.Object3D | null;
  quad: THREE.Mesh | null;
  render: () => void;
  /** the branches being edited by hand */
  stems: StemTools;
}

export function viewHandle(id: string): ViewHandle | undefined {
  return (window as unknown as { __treegenViews?: Record<string, ViewHandle> }).__treegenViews?.[id];
}

/** Everything the preview scene holds; it is also the read-only handle scripts see on window.__treegenViews. */
interface ViewCtx extends ViewHandle {
  lines: THREE.Object3D | null;
  card: THREE.LineSegments | null;
  framed: boolean;
  /** the classic 1 m grid of the flat backgrounds */
  grid: THREE.GridHelper;
  /** shadow catcher of the flat backgrounds */
  ground: THREE.Mesh;
  /** matte ground of the scene background */
  sceneGround: THREE.Mesh;
  sun: THREE.DirectionalLight;
  hemi: THREE.HemisphereLight;
  fog: THREE.Fog;
  sky: SkyRig;
  /** image light of the scene look (the app's sky) and of the flat backgrounds (a neutral room) */
  skyLight: THREE.Texture;
  roomLight: THREE.Texture;
  /** contact shadow and 1 m grid of the scene ground */
  soil: GroundUniforms;
  wind: WindUniforms;
  /** share of the reflected surroundings that reaches a leaf */
  mirror: { value: THREE.Vector2 };
  /** true while the wind loop advances the clock and renders every frame */
  windEnabled: boolean;
  /** size of the loaded tree (placeholder before the first GLB arrives) */
  frame: TreeFrame;
  hasTree: boolean;
  scale: ScaleRig | null;
  scaleFor: TreeFrame | null;
  scaleLang: Lang | null;
  sunGizmo: SunGizmo;
  windGizmo: WindGizmo;
  /** re-read the preview settings and bring the scene look, light, wind, ruler and handles up to date */
  applyScene: () => void;
}

/** The preview settings the 3D callbacks (rAF loop, pointer drags) read without re-subscribing. */
interface SceneCfg {
  background: ViewBackground;
  grid: boolean;
  shadows: boolean;
  turntable: boolean;
  gizmo: GizmoMode;
  sunAzimuth: number;
  sunElevation: number;
  sunIntensity: number;
  fileLight: FileLight | null;
  windDir: number;
  windStrength: number;
  windGust: number;
  windProfile: WindProfile;
  wind: boolean;
  scaleFigure: boolean;
  mode: ViewportCfg["mode"];
  channel: string;
  wireframe: boolean;
  lang: Lang;
}

const NO_EDIT: StemState = { tool: "rules", stems: [], stem: null, bend: undefined, built: undefined, leaves: true };
const LEVEL_COLORS = [0xffb060, 0x60d0ff, 0xff60c0, 0x90ff60, 0xffff60, 0xb090ff];
/** Every bone as a long diamond, wide near its base, over the tree; those that follow `picked` on its branch stand out. */
function boneLines(bones: BoneRow[], picked: number | null): THREE.Group {
  const group = new THREE.Group();
  const stem = (i: number) => bones[i].name.replace(/_\d+$/, "");
  const lines = new Map<number, number[]>();
  bones.forEach((b, i) => {
    if (b.parent < 0) return;
    const colour = picked !== null && stem(i) === stem(picked) ? 0xffffff : LEVEL_COLORS[b.level % LEVEL_COLORS.length];
    const at = lines.get(colour) ?? [];
    lines.set(colour, at);
    const head = new THREE.Vector3(...b.head);
    const tail = new THREE.Vector3(...b.tail);
    const axis = tail.clone().sub(head);
    const length = axis.length();
    axis.normalize();
    const x = new THREE.Vector3(Math.abs(axis.x) < 0.9 ? 1 : 0, 0, Math.abs(axis.x) < 0.9 ? 0 : 1).cross(axis).normalize();
    const y = axis.clone().cross(x);
    const wide = Math.min(length * 0.12, Math.max(b.radius * 1.6, length * 0.04));
    const ring = [x, y, x.clone().negate(), y.clone().negate()].map((d) => head.clone().addScaledVector(axis, length * 0.15).addScaledVector(d, wide));
    ring.forEach((p, k) => {
      for (const q of [head, tail, ring[(k + 1) % 4]]) at.push(...p.toArray(), ...q.toArray());
    });
  });
  for (const [color, at] of lines) {
    const geo = new THREE.BufferGeometry().setAttribute("position", new THREE.Float32BufferAttribute(at, 3));
    const seg = new THREE.LineSegments(geo, new THREE.LineBasicMaterial({ color, depthTest: false, transparent: true }));
    seg.renderOrder = 11;
    group.add(seg);
  }
  return group;
}

const DEFAULT_SUN_INTENSITY = 2.8;

export default function Viewport({
  glbUrl,
  skeleton,
  wireframe,
  showSkeleton,
  mode = "lit",
  channel,
  impostor,
  impostorOptions,
  onLoaded,
  id = "viewport:1",
  treeKey = "",
  view = "persp",
  grid = true,
  shadows = true,
  background = "scene",
  turntable = false,
  gizmo = "",
  sunAzimuth = 35,
  sunElevation = 45,
  sunIntensity = DEFAULT_SUN_INTENSITY,
  fileLight = null,
  windDir = 30,
  windStrength = 0.35,
  windGust = 0.5,
  windProfile = DEFAULT_WIND,
  wind = true,
  scaleFigure = true,
  lang = "pt",
  onCfg,
  bones,
  bone = null,
  edit = NO_EDIT,
  editEvents,
}: {
  glbUrl: string | null;
  skeleton: BuildInfo["skeleton"];
  wireframe: boolean;
  showSkeleton: boolean;
  /** lit, or one part of the material at a time */
  mode?: ViewportCfg["mode"];
  /** "" = shaded; "r" | "g" | "b" | "a" = show one channel of COLOR_0 (wind data) in grey */
  channel: string;
  /** when set, the baked impostor replaces the mesh (or stands beside it with options.compare) */
  impostor?: ImpostorView | null;
  impostorOptions?: ImpostorOptions;
  onLoaded?: (ok: boolean) => void;
  /** panel id; the first viewport is also the one scripts read through window.__treegenView */
  id?: string;
  /** changes when another tree is opened: the camera frames it. The same tree keeps the camera, also when the panel is
   *  taken away and put back (another workspace). */
  treeKey?: string;
  view?: ViewName;
  grid?: boolean;
  shadows?: boolean;
  background?: ViewBackground;
  turntable?: boolean;
  /** scene handle drawn in the view: "" none, "sun" light, "wind" wind direction */
  gizmo?: GizmoMode;
  /** degrees: 0 = +Z, 90 = +X */
  sunAzimuth?: number;
  /** degrees above the horizon (5..85) */
  sunElevation?: number;
  sunIntensity?: number;
  /** the sun and sky an imported tree was saved with, used by the scene look in place of ours */
  fileLight?: FileLight | null;
  /** degrees the wind blows towards: 0 = +Z, 90 = +X */
  windDir?: number;
  /** 0..1 */
  windStrength?: number;
  /** 0..1 */
  windGust?: number;
  /** how far and how fast this tree moves (`tree_output`, group "wind") */
  windProfile?: WindProfile;
  /** animate the tree with the wind vertex data in the GLB */
  wind?: boolean;
  /** the 1.8 m human figure and the height ruler beside the tree */
  scaleFigure?: boolean;
  lang?: Lang;
  /** lets the scene handles write their angles back to the preview settings */
  onCfg?: (patch: Partial<ViewportCfg>) => void;
  /** bones drawn over the tree, and the first one of the chosen branch */
  bones?: BoneRow[];
  bone?: number | null;
  /** editing branches by hand: what is drawn over the tree, and what the pointer did */
  edit?: StemState;
  editEvents?: StemEvents;
}) {
  const opts = impostorOptions ?? { blend: true, parallax: true, frames: false, compare: false };
  const optsRef = useRef(opts);
  optsRef.current = opts;
  const host = useRef<HTMLDivElement>(null);
  const ctx = useRef<ViewCtx | null>(null);
  const live = useRef<SceneCfg>({
    background,
    grid,
    shadows,
    turntable,
    gizmo,
    sunAzimuth,
    sunElevation,
    sunIntensity,
    fileLight,
    windDir,
    windStrength,
    windGust,
    windProfile,
    wind,
    scaleFigure,
    mode,
    channel,
    wireframe,
    lang,
  });
  live.current = {
    background,
    grid,
    shadows,
    turntable,
    gizmo,
    sunAzimuth,
    sunElevation,
    sunIntensity,
    fileLight,
    windDir,
    windStrength,
    windGust,
    windProfile,
    wind,
    scaleFigure,
    mode,
    channel,
    wireframe,
    lang,
  };
  const treeRef = useRef(treeKey);
  treeRef.current = treeKey;
  const onCfgRef = useRef(onCfg);
  onCfgRef.current = onCfg;
  const eventsRef = useRef(editEvents);
  eventsRef.current = editEvents;
  const editing = useRef(edit);
  editing.current = edit;

  // set up once
  useEffect(() => {
    const el = host.current!;
    // an opaque canvas: the soft leaf edges write their coverage in alpha, which must not reach the page
    const own = document.createElement("canvas");
    const context = own.getContext("webgl2", { alpha: false, antialias: true, stencil: false, powerPreference: "high-performance" });
    const renderer = new THREE.WebGLRenderer({ canvas: own, context: context ?? undefined, antialias: true });
    const fullRatio = () => Math.min(window.devicePixelRatio, 2);
    renderer.setPixelRatio(fullRatio());
    renderer.toneMapping = THREE.ACESFilmicToneMapping;
    renderer.shadowMap.enabled = true;
    renderer.shadowMap.type = THREE.PCFShadowMap;
    // the shadow map is re-made when the light, the tree or the wind moves something, not when only the camera does
    renderer.shadowMap.autoUpdate = false;
    el.appendChild(renderer.domElement);
    const canvas = renderer.domElement;
    const scene = new THREE.Scene();
    const bgColor = new THREE.Color(0x1c2026);
    scene.background = bgColor;
    const pmrem = new THREE.PMREMGenerator(renderer);
    const roomLight = pmrem.fromScene(new RoomEnvironment(), 0.04).texture;
    pmrem.dispose();
    const skyLight = makeSkyLight(renderer);
    let fileSky: { of: FileLight; map: THREE.Texture } | null = null; // made when a tree brings its own light
    const camera = new THREE.PerspectiveCamera(40, 1, 0.05, 500);
    camera.position.set(9, 6, 12);
    const controls = new OrbitControls(camera, renderer.domElement);
    controls.target.set(0, 4, 0);
    controls.enableDamping = true;

    const sun = new THREE.DirectionalLight(0xfff4e0, 2.2);
    sun.position.set(6, 12, 5);
    sun.castShadow = true;
    sun.shadow.mapSize.set(2048, 2048);
    sun.shadow.bias = -0.0004;
    scene.add(sun, sun.target);
    const hemi = new THREE.HemisphereLight(0xbcd4ff, 0x3a3020, 0.7);
    scene.add(hemi);

    const sky = makeSky();
    scene.add(sky.mesh);
    const gridHelper = new THREE.GridHelper(20, 20, 0x5a6270, 0x353b45); // the classic 1 m grid (flat backgrounds)
    scene.add(gridHelper);
    const ground = new THREE.Mesh(new THREE.CircleGeometry(12, 48), new THREE.ShadowMaterial({ opacity: 0.35 }));
    ground.rotation.x = -Math.PI / 2;
    ground.receiveShadow = true;
    scene.add(ground);
    const sceneGround = makeGround();
    scene.add(sceneGround);
    const soil = patchGround(sceneGround.material as THREE.MeshStandardMaterial);
    const fog = new THREE.Fog(FOG_COLOR, 30, 180);
    const windU = makeWindUniforms();
    const sunGizmo = makeSunGizmo();
    const windGizmo = makeWindGizmo();
    scene.add(sunGizmo.group, windGizmo.group);

    const clock = new GpuClock(renderer.getContext() as WebGL2RenderingContext);
    let loopRaf = 0;
    let wanted = true; // something changed since the last frame
    let shown = true; // the panel is on screen (a hidden tab of the dock is not drawn)
    let scale = 1; // resolution while moving; a picture at rest is always at full resolution
    let restAt = 0;
    let shadowAt = 0;
    let alive = true;
    let last = performance.now();
    let windTime = 0;
    let drag: { kind: "sun" | "wind"; x: number; y: number; az: number; el: number; dir: number } | null = null;

    /** draw on the next frame (camera moves, option changes) */
    const render = () => {
      wanted = true;
    };
    const setRatio = (k: number) => {
      const ratio = fullRatio() * k;
      if (Math.abs(renderer.getPixelRatio() - ratio) > 1e-3) renderer.setPixelRatio(ratio);
    };

    const stems = new StemTools({ scene, camera, controls, canvas, render, tree: () => ctx.current?.tree ?? null, events: () => eventsRef.current });
    const c: ViewCtx = {
      stems,
      renderer,
      scene,
      camera,
      controls,
      tree: null,
      quad: null,
      render,
      lines: null,
      card: null,
      framed: false,
      grid: gridHelper,
      ground,
      sceneGround,
      sun,
      hemi,
      fog,
      sky,
      skyLight,
      roomLight,
      soil,
      wind: windU,
      mirror: { value: new THREE.Vector2(...LEAF_MIRROR) },
      windEnabled: false,
      frame: DEFAULT_FRAME,
      hasTree: false,
      scale: null,
      scaleFor: null,
      scaleLang: null,
      sunGizmo,
      windGizmo,
      applyScene: () => {},
    };
    ctx.current = c;
    const kept = cameras.get(id);
    if (kept && kept.tree === treeRef.current) {
      camera.position.copy(kept.position);
      controls.target.copy(kept.target);
      camera.near = kept.near;
      camera.far = kept.far;
      camera.updateProjectionMatrix();
      controls.update();
      c.framed = true;
    }

    const dropScale = () => {
      c.scale?.dispose();
      c.scale = null;
      c.scaleFor = null;
      c.scaleLang = null;
    };

    const applyScene = () => {
      const cfg = live.current;
      const sceneMode = cfg.background === "scene";
      const tf = c.frame;
      const file = sceneMode ? cfg.fileLight : null;
      const azimuth = file?.azimuth ?? cfg.sunAzimuth;
      const elevation = THREE.MathUtils.clamp(file?.elevation ?? cfg.sunElevation, 5, 85);
      const intensity = Math.max(0, cfg.sunIntensity);
      const dir = sunDirection(azimuth, elevation);

      // sky and atmosphere
      sky.mesh.visible = sceneMode;
      if (sceneMode) {
        scene.background = null;
        scene.fog = fog;
      } else {
        bgColor.set(BACKGROUNDS[cfg.background as Exclude<ViewBackground, "scene">] ?? BACKGROUNDS.dark);
        scene.background = bgColor;
        scene.fog = null;
      }
      if (file && fileSky?.of !== file) {
        fileSky?.map.dispose();
        fileSky = { of: file, map: makeSkyLight(renderer, skyOf(file)) };
      }
      scene.environment = file ? fileSky!.map : sceneMode ? skyLight : roomLight;
      c.mirror.value.set(...(file ? FILE_MIRROR : LEAF_MIRROR)); // the leaves of an imported file reflect more of the sky
      scene.environmentIntensity = file ? file.ambient * FILE_AMBIENT : sceneMode ? 1.05 : 0.6;
      soil.uAskrTree.value.set(tf.centre.x, tf.centre.z, Math.max(tf.crownRadius, 0.05), Math.max(tf.trunkRadius, 0.02));
      soil.uAskrContact.value = c.hasTree && cfg.shadows ? 1 : 0;

      // ground and grid
      ground.visible = !sceneMode && cfg.shadows;
      sceneGround.visible = sceneMode;
      sceneGround.receiveShadow = cfg.shadows;
      gridHelper.visible = !sceneMode && cfg.grid;
      soil.uAskrGrid.value = cfg.grid ? 0.45 : 0;

      // sun and ambient, fitted to the loaded tree so the shadow map covers it
      const R = tf.sphereRadius;
      const centre = tf.centre;
      sun.target.position.copy(centre);
      sun.castShadow = cfg.shadows;
      let sunDist: number;
      if (sceneMode) {
        sunDist = R * 3.5 + 6;
        if (file) sun.color.setRGB(...file.color, THREE.SRGBColorSpace);
        else sun.color.setHex(0xfff1d8);
        sun.intensity = file ? file.intensity * Math.PI * FILE_EXPOSURE : intensity;
        hemi.intensity = 0; // the sky's own image light does this, with a direction
        // the ground fades into the horizon haze before the edge of the ground plane and of the 1 m grid
        fog.near = Math.max(12, R * 5);
        fog.far = Math.min(Math.max(60, R * 24), 590);
      } else {
        sunDist = Math.max(R * 3.3, 14);
        sun.color.setHex(0xfff4e0);
        sun.intensity = 2.2 * (intensity / DEFAULT_SUN_INTENSITY);
        hemi.color.setHex(0xbcd4ff);
        hemi.groundColor.setHex(0x3a3020);
        hemi.intensity = 0.7;
      }
      sun.position.copy(centre).addScaledVector(dir, sunDist);
      const ext = R * 1.25;
      const sc = sun.shadow.camera;
      sc.left = -ext;
      sc.right = ext;
      sc.top = ext;
      sc.bottom = -ext;
      sc.near = Math.max(0.5, sunDist - R * 1.8);
      sc.far = sunDist + R * 1.8;
      sc.updateProjectionMatrix();
      sun.shadow.normalBias = Math.max(0.02, R * 0.003);
      sky.setSun(dir);

      // wind: direction, strength and the tree height the sway grows with
      const wd = windDirection(cfg.windDir);
      windU.uWindDir.value.set(wd.x, wd.z);
      windU.uWindStrength.value = THREE.MathUtils.clamp(cfg.windStrength, 0, 1);
      windU.uWindGust.value = THREE.MathUtils.clamp(cfg.windGust, 0, 1);
      setWindProfile(windU, cfg.windProfile);
      const blows = cfg.wind && cfg.channel === "" && editing.current.tool === "rules"; // a branch being bent keeps still
      windU.uWindOn.value = blows ? 1 : 0;
      windU.uTreeHeight.value = Math.max(tf.height, 0.1);
      c.windEnabled = blows && c.hasTree;

      // the impostor is lit from the same direction as the mesh
      if (c.quad) {
        const u = (c.quad.material as THREE.ShaderMaterial).uniforms;
        (u.lightDir.value as THREE.Vector3).copy(dir);
        if (sceneMode) (u.shade.value as THREE.Vector3).set(0.54, 0.3, 0.04);
        else (u.shade.value as THREE.Vector3).set(0.7, 0.2, 0.06);
      }

      // the height figure and ruler follow the loaded tree
      if (c.hasTree && (c.scaleFor !== c.frame || c.scaleLang !== cfg.lang)) {
        dropScale();
        c.scale = buildScaleRig(c.frame, cfg.lang);
        c.scaleFor = c.frame;
        c.scaleLang = cfg.lang;
        scene.add(c.scale.group);
      }
      if (c.scale) {
        c.scale.group.visible = cfg.scaleFigure;
        c.scale.setPalette(sceneMode);
      }

      // scene handles
      sunGizmo.group.visible = cfg.gizmo === "sun";
      windGizmo.group.visible = cfg.gizmo === "wind";
      if (cfg.gizmo === "sun") sunGizmo.set(azimuth, elevation, tf);
      if (cfg.gizmo === "wind") windGizmo.set(cfg.windDir, cfg.windStrength, tf);
      if (!cfg.gizmo && !drag) canvas.style.cursor = "";

      renderer.shadowMap.needsUpdate = true; // the sun, the casters or the shadow toggle changed
    };
    c.applyScene = applyScene;

    // ---- dragging the sun and wind handles -------------------------------------------------------------------------
    const pointerRay = (e: PointerEvent): PointerRay => {
      const r = canvas.getBoundingClientRect();
      return { camera, x: e.clientX - r.left, y: e.clientY - r.top, width: r.width, height: r.height };
    };
    const hitHandle = (e: PointerEvent): GizmoMode => {
      const mode = live.current.gizmo;
      if (!mode) return "";
      const p = pointerRay(e);
      return mode === "sun" ? (hitSun(sunGizmo, p) ? "sun" : "") : hitWind(windGizmo, p) ? "wind" : "";
    };
    const normDeg = (a: number) => ((Math.round(a) % 360) + 360) % 360;

    const onPointerDown = (e: PointerEvent) => {
      if (e.button !== 0 || drag) return;
      const kind = hitHandle(e);
      if (!kind) return;
      const cfg = live.current;
      const from = (cfg.background === "scene" && cfg.fileLight) || { azimuth: cfg.sunAzimuth, elevation: cfg.sunElevation };
      drag = { kind, x: e.clientX, y: e.clientY, az: from.azimuth, el: from.elevation, dir: cfg.windDir };
      controls.enabled = false; // no orbiting while a handle is being turned
      canvas.setPointerCapture(e.pointerId);
      canvas.style.cursor = "grabbing";
      e.preventDefault();
      e.stopImmediatePropagation(); // OrbitControls must not start an orbit on this press
    };
    const onPointerMove = (e: PointerEvent) => {
      if (drag) {
        const dx = e.clientX - drag.x;
        const dy = e.clientY - drag.y;
        if (drag.kind === "sun") {
          // sideways orbits the azimuth; up and down raises or lowers the sun (5..85 degrees)
          onCfgRef.current?.({
            sunAzimuth: normDeg(drag.az + dx * 0.5),
            sunElevation: Math.round(THREE.MathUtils.clamp(drag.el - dy * 0.35, 5, 85)),
            fileLight: false, // the hand decides now
          });
        } else {
          onCfgRef.current?.({ windDir: normDeg(drag.dir + dx * 0.5) });
        }
        e.stopImmediatePropagation();
        return;
      }
      if (live.current.gizmo) canvas.style.cursor = hitHandle(e) ? "grab" : "";
    };
    const endDrag = (e: PointerEvent) => {
      if (!drag) return;
      drag = null;
      controls.enabled = true;
      if (canvas.hasPointerCapture(e.pointerId)) canvas.releasePointerCapture(e.pointerId);
      canvas.style.cursor = hitHandle(e) ? "grab" : "";
    };
    const onPointerLeave = () => {
      if (!drag) canvas.style.cursor = "";
    };
    // on the host, in the capture phase: a listener on the canvas itself would run after OrbitControls' own
    // pointerdown (same target: registration order decides), and the orbit would start before the handle is grabbed
    el.addEventListener("pointerdown", onPointerDown, true);
    el.addEventListener("pointermove", onPointerMove, true);
    el.addEventListener("pointerup", endDrag, true);
    el.addEventListener("pointercancel", endDrag, true);
    el.addEventListener("pointerleave", onPointerLeave);
    el.addEventListener("pointerdown", stems.down, true);
    el.addEventListener("pointermove", stems.move, true);
    el.addEventListener("pointerup", stems.up, true);
    el.addEventListener("pointercancel", stems.up, true);

    // ---- frame loop: damping, turntable and the live wind -----------------------------------------------------------
    const tick = (now: number) => {
      if (!alive) return;
      loopRaf = requestAnimationFrame(tick);
      const dt = Math.min((now - last) / 1000, 0.1);
      last = now;
      if (!shown) return;
      if (controls.update()) wanted = true; // damping and auto-rotate report whether the camera moved
      const cur = ctx.current;
      let moving = wanted;
      if (cur && cur.windEnabled && cur.tree?.visible) {
        windTime += dt;
        cur.wind.uTime.value = windTime;
        if (live.current.shadows && now - shadowAt > (scale > 0.5 ? 15 : 250)) {
          renderer.shadowMap.needsUpdate = true; // the shadow sways with the tree, 60 times a second at most, 4 on a slow computer
          shadowAt = now;
        }
        moving = true;
      }
      const cost = clock.read(now, moving);
      if (cost !== null && moving) scale = nextScale(scale, cost);
      if (moving) restAt = now + 200;
      else if (scale === 1 || !restAt || now < restAt) return;
      else restAt = 0; // at rest: once more, at full resolution
      setRatio(moving ? scale : 1);
      wanted = false;
      clock.begin();
      renderer.render(scene, camera);
      clock.end();
    };
    loopRaf = requestAnimationFrame(tick);

    const resize = () => {
      const w = el.clientWidth || 1;
      const h = el.clientHeight || 1;
      renderer.setSize(w, h);
      camera.aspect = w / h;
      camera.updateProjectionMatrix();
      sky.setCamera(camera.fov, camera.aspect);
      render();
    };
    const ro = new ResizeObserver(resize);
    ro.observe(el);
    const io = new IntersectionObserver((entries) => {
      shown = entries[entries.length - 1].isIntersecting;
      wanted = true;
    });
    io.observe(el);

    // read-only handles for the UI smoke test and debugging in the browser console
    const w = window as unknown as { __treegenView: unknown; __treegenViews: Record<string, unknown> };
    w.__treegenViews = { ...(w.__treegenViews ?? {}), [id]: c };
    if (id === "viewport:1" || !w.__treegenView) w.__treegenView = c;
    resize();
    return () => {
      if (c.framed) {
        cameras.set(id, { tree: treeRef.current, position: camera.position.clone(), target: controls.target.clone(), near: camera.near, far: camera.far });
      }
      alive = false;
      cancelAnimationFrame(loopRaf);
      ro.disconnect();
      io.disconnect();
      clock.dispose();
      el.removeEventListener("pointerdown", onPointerDown, true);
      el.removeEventListener("pointermove", onPointerMove, true);
      el.removeEventListener("pointerup", endDrag, true);
      el.removeEventListener("pointercancel", endDrag, true);
      el.removeEventListener("pointerleave", onPointerLeave);
      el.removeEventListener("pointerdown", stems.down, true);
      el.removeEventListener("pointermove", stems.move, true);
      el.removeEventListener("pointerup", stems.up, true);
      el.removeEventListener("pointercancel", stems.up, true);
      stems.dispose();
      controls.dispose();
      if (c.tree) disposeTree(c.tree);
      if (c.quad) disposeImpostor(c.quad);
      if (c.lines) {
        disposeObject(c.lines);
        c.lines = null;
      }
      dropScale();
      disposeObject(gridHelper);
      disposeObject(ground);
      disposeObject(sceneGround);
      sky.dispose();
      sunGizmo.dispose();
      windGizmo.dispose();
      skyLight.dispose();
      fileSky?.map.dispose();
      roomLight.dispose();
      renderer.dispose();
      el.removeChild(renderer.domElement);
      if (w.__treegenViews) delete w.__treegenViews[id];
      if (w.__treegenView === c) w.__treegenView = Object.values(w.__treegenViews ?? {})[0];
      ctx.current = null;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  // scene look: background, ground, grid, lights, fog, wind, handles and the height ruler
  useEffect(() => {
    const c = ctx.current;
    if (!c) return;
    c.controls.autoRotate = turntable;
    c.controls.autoRotateSpeed = 1.5;
    c.applyScene();
    c.render();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [grid, shadows, background, turntable, scaleFigure, gizmo, sunAzimuth, sunElevation, sunIntensity, fileLight, windDir, windStrength, windGust, windProfile, wind, lang]);

  // editing branches by hand
  useEffect(() => {
    const c = ctx.current;
    if (!c) return;
    c.stems.set(edit);
    c.applyScene();
    c.render();
  }, [edit]);

  // camera presets keep the distance and the target
  const firstView = useRef(true);
  useEffect(() => {
    const c = ctx.current;
    if (!c) return;
    if (firstView.current) {
      firstView.current = false;
      if (c.framed) return; // the camera was brought back as the user left it
    }
    setView(c.camera, c.controls, view);
    c.render();
  }, [view]);

  // another tree: its first build is framed
  const firstTree = useRef(true);
  useEffect(() => {
    if (firstTree.current) firstTree.current = false;
    else if (ctx.current) ctx.current.framed = false;
  }, [treeKey]);

  // load the GLB
  useEffect(() => {
    const c = ctx.current;
    if (!c || !glbUrl) return;
    let cancelled = false;
    new GLTFLoader().load(
      glbUrl,
      async (gltf) => {
        const root = gltf.scene;
        await throughMaps(gltf);
        if (cancelled || !ctx.current) return disposeTree(root);
        root.traverse((o) => {
          const m = o as THREE.Mesh;
          if (m.isMesh) {
            m.castShadow = true;
            m.receiveShadow = true;
          }
        });
        if (c.tree) c.scene.remove(c.tree);
        const old = c.tree;
        c.scene.add(root);
        c.tree = root;
        if (c.quad) root.visible = optsRef.current.compare;
        prepare(root, c.wind, c.mirror);
        setLook(root, live.current.channel, live.current.mode);
        setWire(root, live.current.wireframe);
        c.stems.showLeaves();
        c.frame = treeFrame(new THREE.Box3().setFromObject(root), trunkRadius(root));
        c.hasTree = true;
        if (!c.framed) {
          frame(c.camera, c.controls, root);
          setView(c.camera, c.controls, view);
          c.framed = true;
        }
        c.applyScene();
        c.renderer.compile(c.scene, c.camera);
        if (old) disposeTree(old); // only now, so the new tree takes over the compiled shaders of the old one
        c.render();
        onLoaded?.(true);
      },
      undefined,
      () => onLoaded?.(false),
    );
    return () => {
      cancelled = true;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [glbUrl]);

  useEffect(() => {
    const c = ctx.current;
    if (!c) return;
    if (c.tree) {
      setLook(c.tree, channel, mode);
      setWire(c.tree, wireframe);
    }
    c.applyScene(); // a debug channel keeps the tree still
    c.render();
  }, [wireframe, channel, mode]);

  // the impostor quad
  useEffect(() => {
    const c = ctx.current;
    if (!c) return;
    let cancelled = false;
    const drop = () => {
      if (c.quad) {
        c.scene.remove(c.quad);
        disposeImpostor(c.quad);
        c.quad = null;
      }
    };
    if (!impostor) {
      drop();
      if (c.tree) c.tree.visible = true;
      c.renderer.shadowMap.needsUpdate = true;
      c.render();
      return;
    }
    makeImpostor(impostor.meta, impostor.colorUrl, impostor.normalDepthUrl).then(
      (quad) => {
        if (cancelled || !ctx.current) return disposeImpostor(quad);
        drop();
        if (c.tree) quad.userData.width = new THREE.Box3().setFromObject(c.tree).getSize(new THREE.Vector3()).x;
        setImpostorOptions(quad, optsRef.current);
        quad.userData.compare = false; // the next options effect frames the pair when compare is on
        c.scene.add(quad);
        c.quad = quad;
        if (c.tree) c.tree.visible = optsRef.current.compare;
        c.applyScene(); // light the impostor from the current sun direction and refresh the shadow casters
        c.render();
        onLoaded?.(true);
      },
      () => onLoaded?.(false),
    );
    return () => {
      cancelled = true;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [impostor]);

  useEffect(() => {
    const c = ctx.current;
    if (!c?.quad) return;
    setImpostorOptions(c.quad, opts);
    if (c.tree && c.tree.visible !== opts.compare) {
      c.tree.visible = opts.compare;
      c.renderer.shadowMap.needsUpdate = true;
    }
    if (c.tree && c.quad.userData.compare !== opts.compare) {
      c.quad.userData.compare = opts.compare;
      // frame what is shown: the mesh alone, or the mesh and the impostor beside it
      const box = new THREE.Box3().setFromObject(c.tree);
      if (opts.compare) box.union(box.clone().translate((c.quad.material as THREE.ShaderMaterial).uniforms.shift.value));
      frameBox(c.camera, c.controls, box);
    }
    c.render();
  }, [opts.blend, opts.parallax, opts.frames, opts.compare, opts.quad]);

  // debug: the wireframe of the card's strips, re-made as the camera turns (the nearest frame changes)
  useEffect(() => {
    const c = ctx.current;
    if (!c || !impostor || !opts.quad) return;
    const lines = new THREE.LineSegments(
      new THREE.BufferGeometry(),
      new THREE.LineBasicMaterial({ color: 0x7fffd4, depthTest: false, transparent: true }),
    );
    lines.renderOrder = 20;
    lines.frustumCulled = false;
    c.scene.add(lines);
    c.card = lines;
    const update = () => {
      if (!c.quad) return;
      const shift = (c.quad.material as THREE.ShaderMaterial).uniforms.shift.value as THREE.Vector3;
      lines.geometry.setAttribute("position", new THREE.BufferAttribute(cardWireframe(impostor.meta, c.camera.position, shift), 3));
    };
    c.controls.addEventListener("change", update);
    const late = window.setTimeout(() => {
      update();
      c.render();
    }, 300);
    update();
    c.render();
    return () => {
      window.clearTimeout(late);
      c.controls.removeEventListener("change", update);
      c.scene.remove(lines);
      lines.geometry.dispose();
      (lines.material as THREE.Material).dispose();
      c.card = null;
      c.render();
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [impostor, opts.quad, opts.compare]);

  useEffect(() => {
    const c = ctx.current;
    if (!c) return;
    if (c.lines) {
      c.scene.remove(c.lines);
      c.lines.traverse((o) => (o as THREE.LineSegments).geometry?.dispose());
      c.lines = null;
    }
    if (showSkeleton && skeleton?.length) {
      const g = new THREE.Group();
      const byLevel = new Map<number, number[]>();
      for (const s of skeleton) {
        const arr = byLevel.get(s.level) ?? [];
        for (let i = 1; i < s.points.length; i++) arr.push(...s.points[i - 1], ...s.points[i]);
        byLevel.set(s.level, arr);
      }
      for (const [lvl, arr] of byLevel) {
        const geo = new THREE.BufferGeometry();
        geo.setAttribute("position", new THREE.Float32BufferAttribute(arr, 3));
        const mat = new THREE.LineBasicMaterial({ color: LEVEL_COLORS[lvl % LEVEL_COLORS.length], depthTest: false });
        const seg = new THREE.LineSegments(geo, mat);
        seg.renderOrder = 10;
        g.add(seg);
      }
      c.scene.add(g);
      c.lines = g;
    }
    c.render();
  }, [skeleton, showSkeleton]);

  useEffect(() => {
    const c = ctx.current;
    if (!c || !bones?.length) return;
    const group = boneLines(bones, bone);
    c.scene.add(group);
    c.render();
    return () => {
      c.scene.remove(group);
      group.traverse((o) => {
        (o as THREE.LineSegments).geometry?.dispose();
        ((o as THREE.LineSegments).material as THREE.Material | undefined)?.dispose();
      });
      c.render();
    };
  }, [bones, bone]);

  return <div className="viewport-canvas" ref={host} />;
}

/**
 * glTF multiplies the base colour by COLOR_0, but our COLOR_0 holds wind data (knowledge/product/engine-data.md):
 * the shaded view ignores it (the wind shader reads it as weights) and a debug view shows one channel. The shaded
 * material is kept in userData, the debug one is built here with the same wind code.
 */
function prepare(root: THREE.Object3D, wind: WindUniforms, mirror: { value: THREE.Vector2 }) {
  const parts: string[] = [];
  root.traverse((o) => {
    const m = o as THREE.Mesh;
    if (!m.isMesh) return;
    const mat = m.material as THREE.MeshStandardMaterial;
    mat.vertexColors = false;
    patchTreeMaterial(mat, wind, mirror);
    m.customDepthMaterial = treeDepthMaterial(wind, mat);
    m.userData.shaded = mat;
    // trees without wind data have no vertex colours: the plain views still work with neutral ones
    for (const [name, size] of [["uv", 2], ["uv1", 2], ["uv2", 2]] as const) {
      if (!m.geometry.getAttribute(name)) m.geometry.setAttribute(name, new THREE.BufferAttribute(new Float32Array(m.geometry.getAttribute("position").count * size), size));
    }
    const plain = !m.geometry.getAttribute("color");
    if (plain) m.geometry.setAttribute("color", new THREE.BufferAttribute(new Float32Array(m.geometry.getAttribute("position").count * 4).fill(1), 4));
    m.userData.debug = new THREE.ShaderMaterial({
      uniforms: {
        map: { value: mat.map },
        hasMap: { value: mat.map ? 1 : 0 },
        aoMap: { value: mat.aoMap },
        hasAo: { value: mat.aoMap ? 1 : 0 },
        tint: { value: mat.color },
        part: { value: new THREE.Color().setHSL((parts.length * 0.381966 + 0.08) % 1, 0.62, 0.55) },
        alphaTest: { value: mat.alphaTest },
        channel: { value: 0 },
        ...wind,
        ...(plain ? { uWindOn: { value: 0 } } : {}),
      },
      vertexColors: true,
      side: mat.side,
      vertexShader: DEBUG_WIND_VERTEX,
      fragmentShader: LOOK_FRAGMENT,
    });
    parts.push(m.name);
  });
}

/** One flat picture per look: a wind channel (0-3) or a part of the material (4 colour, 5 normals, 6 occlusion, 7 UV, 8 parts). */
const LOOK_FRAGMENT = /* glsl */ `
uniform sampler2D map;
uniform int hasMap;
uniform sampler2D aoMap;
uniform int hasAo;
uniform vec3 tint;
uniform vec3 part;
uniform float alphaTest;
uniform int channel;
varying vec4 vColor;
varying vec2 vUv;
varying vec3 vNrm;
void main() {
  vec4 tex = hasMap == 1 ? texture2D(map, vUv) : vec4(1.0);
  if (tex.a < alphaTest) discard;
  vec3 c = vec3(0.0);
  vec3 n = normalize(vNrm) * (gl_FrontFacing ? 1.0 : -1.0);
  bool linearColour = false;
  if (channel == 0) c = vec3(vColor.r);
  else if (channel == 1) c = vec3(vColor.g);
  else if (channel == 2) c = vec3(vColor.b);
  else if (channel == 3) c = vec3(vColor.a);
  else if (channel == 4) { c = tex.rgb * tint; linearColour = true; }
  else if (channel == 5) c = n * 0.5 + 0.5;
  else if (channel == 6) c = vec3(vColor.a * (hasAo == 1 ? texture2D(aoMap, vUv).r : 1.0));
  else if (channel == 7) {
    vec2 cell = floor(vUv * 8.0);
    float dark = mod(cell.x + cell.y, 2.0);
    c = vec3(fract(vUv), 0.35) * mix(0.55, 1.0, dark);
  } else c = part * (0.45 + 0.55 * abs(dot(n, normalize(vec3(0.5, 0.8, 0.35)))));
  gl_FragColor = vec4(c, 1.0);
  if (linearColour) gl_FragColor = linearToOutputTexel(gl_FragColor);
}`;
const LOOKS = ["r", "g", "b", "a", "color", "normals", "ao", "uv", "parts"];

/** Radius of the trunk where it leaves the ground, from the vertices of the solid (not cut-out) meshes near it. */
function trunkRadius(root: THREE.Object3D): number {
  const radii: number[] = [];
  root.traverse((o) => {
    const m = o as THREE.Mesh;
    if (!m.isMesh || (m.userData.shaded as THREE.Material).alphaTest > 0) return;
    const pos = m.geometry.getAttribute("position");
    for (let i = 0; i < pos.count; i++) if (pos.getY(i) < 0.4 && pos.getY(i) > -0.05) radii.push(Math.hypot(pos.getX(i), pos.getZ(i)));
  });
  return radii.length ? radii.sort((a, b) => a - b)[radii.length >> 1] : 0.05;
}

/** Shade the tree, or show one wind channel or one part of its material (LOOKS). */
function setLook(root: THREE.Object3D, channel: string, mode: string) {
  const idx = LOOKS.indexOf(channel || mode); // "lit" is not in the list: shaded
  root.traverse((o) => {
    const m = o as THREE.Mesh;
    if (!m.isMesh || !m.userData.shaded) return;
    const flat = m.userData.debug as THREE.ShaderMaterial | undefined;
    if (idx >= 0 && flat) {
      flat.uniforms.channel.value = idx;
      m.material = flat;
    } else {
      m.material = m.userData.shaded;
    }
  });
}

function setWire(root: THREE.Object3D, on: boolean) {
  root.traverse((o) => {
    const m = o as THREE.Mesh;
    if (!m.isMesh) return;
    for (const mat of Array.isArray(m.material) ? m.material : [m.material]) {
      (mat as THREE.MeshStandardMaterial).wireframe = on;
    }
  });
}

const BACKGROUNDS: Record<Exclude<ViewBackground, "scene">, number> = { dark: 0x1c2026, light: 0xdfe5ec, sky: 0x86b4de, studio: 0x3b3b3f };
const VIEW_DIRS: Record<string, [number, number, number]> = {
  persp: [0.6, 0.25, 0.8],
  front: [0, 0, 1],
  back: [0, 0, -1],
  left: [-1, 0, 0],
  right: [1, 0, 0],
  top: [0, 1, 0.001],
  bottom: [0, -1, 0.001],
};

/** Where the user left each preview's camera, for the tree that was open then. */
const cameras = new Map<string, { tree: string; position: THREE.Vector3; target: THREE.Vector3; near: number; far: number }>();

/** The wind clock of a preview in seconds (the gust chart follows it). */
export const windTimeOf = (id: string): number => (viewHandle(id) as ViewCtx | undefined)?.wind.uTime.value ?? 0;

/** Put a viewport's camera on one side, keeping its distance and target (the axis gizmo). */
export function snapView(id: string, view: string) {
  const c = viewHandle(id);
  if (!c) return;
  setView(c.camera, c.controls, view);
  c.render();
}

/** Orbit a viewport's camera around its target by a drag of (dx, dy) pixels (the axis gizmo). */
export function orbitView(id: string, dx: number, dy: number) {
  const c = viewHandle(id);
  if (!c) return;
  const s = new THREE.Spherical().setFromVector3(c.camera.position.clone().sub(c.controls.target));
  s.theta -= dx * 0.012;
  s.phi = THREE.MathUtils.clamp(s.phi - dy * 0.012, 0.001, Math.PI - 0.001);
  c.camera.position.copy(c.controls.target).add(new THREE.Vector3().setFromSpherical(s));
  c.controls.update();
  c.render();
}

function setView(camera: THREE.PerspectiveCamera, controls: OrbitControls, view: string) {
  const dist = camera.position.distanceTo(controls.target);
  const dir = new THREE.Vector3(...(VIEW_DIRS[view] ?? VIEW_DIRS.persp)).normalize();
  camera.position.copy(controls.target).addScaledVector(dir, dist);
  controls.update();
}

/** Re-frame the tree (used by the "frame" button of a viewport panel). */
export function frameView(id: string, view: string) {
  const c = viewHandle(id);
  if (!c?.tree) return;
  frame(c.camera, c.controls, c.tree);
  setView(c.camera, c.controls, view);
  c.render();
}

/** A PNG data URL of what a viewport shows now (screenshots). */
export function snapshotView(id: string): string | null {
  const c = viewHandle(id);
  if (!c) return null;
  // the picture on screen may be drawn smaller while the tree moves; a saved one never is
  c.renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
  c.renderer.render(c.scene, c.camera);
  return c.renderer.domElement.toDataURL("image/png");
}

function frame(camera: THREE.PerspectiveCamera, controls: OrbitControls, root: THREE.Object3D) {
  const box = new THREE.Box3().setFromObject(root);
  if (box.isEmpty()) return;
  // leave room for the height figure and ruler on the right and the height label above, so they stay in view
  const k = Math.max(box.max.y / 10, 0.5);
  box.max.x += Math.max(1.2, 2.6 * k);
  box.min.x -= Math.max(0.25, 0.3 * k);
  box.max.y += Math.max(0.5, 0.8 * k);
  frameBox(camera, controls, box);
}

function frameBox(camera: THREE.PerspectiveCamera, controls: OrbitControls, box: THREE.Box3) {
  if (box.isEmpty()) return;
  const size = box.getSize(new THREE.Vector3());
  const centre = box.getCenter(new THREE.Vector3());
  const r = Math.max(size.x, size.y, size.z) * 0.5;
  // fit both the vertical and the horizontal field of view (narrow preview panels clip the sides otherwise)
  const halfV = THREE.MathUtils.degToRad(camera.fov / 2);
  const aspect = camera.aspect > 0 ? camera.aspect : 1;
  const half = Math.min(halfV, Math.atan(Math.tan(halfV) * aspect));
  const dist = (r / Math.sin(half)) * 1.05;
  controls.target.copy(centre);
  camera.position.copy(centre).add(new THREE.Vector3(0.6, 0.25, 0.8).normalize().multiplyScalar(dist));
  camera.near = Math.max(dist / 100, 0.02);
  // the scene ground and its fog reach further than the frame of a small tree, so keep a generous far plane
  camera.far = Math.max(dist * 20, 1100);
  camera.updateProjectionMatrix();
  controls.update();
}

/** The maps of the light through the leaves, which glTF has no slot for: put where `patchTreeMaterial` looks for them. */
async function throughMaps(gltf: GLTF) {
  const waiting = new Map<THREE.Material, number>();
  gltf.scene.traverse((o) => {
    const mat = (o as THREE.Mesh).material as THREE.Material | undefined;
    const at = mat?.userData.treegen?.through_texture as number | undefined;
    if (mat && at !== undefined) waiting.set(mat, at);
  });
  await Promise.all([...waiting].map(async ([mat, at]) => {
    const map = (await gltf.parser.getDependency("texture", at).catch(() => null)) as THREE.Texture | null;
    if (!map) return;
    map.colorSpace = THREE.SRGBColorSpace;
    mat.userData.askrThroughMap = map;
  }));
}

function disposeTree(root: THREE.Object3D) {
  root.traverse((o) => {
    const m = o as THREE.Mesh;
    if (!m.isMesh) return;
    m.geometry.dispose();
    m.customDepthMaterial?.dispose();
    (m.userData.debug as THREE.Material | undefined)?.dispose();
    for (const mat of [m.userData.shaded ?? m.material].flat()) {
      for (const v of [...Object.values(mat), mat.userData.askrThroughMap]) if (v instanceof THREE.Texture) v.dispose();
      mat.dispose();
    }
  });
}
