// three.js preview. It only displays the GLB the server built (no geometry is made here).
import { useEffect, useRef } from "react";
import * as THREE from "three";
import { OrbitControls } from "three/examples/jsm/controls/OrbitControls.js";
import { RoomEnvironment } from "three/examples/jsm/environments/RoomEnvironment.js";
import { GLTFLoader } from "three/examples/jsm/loaders/GLTFLoader.js";
import { cardWireframe, disposeImpostor, makeImpostor, setImpostorOptions } from "../impostor";
import type { ImpostorMeta, ImpostorOptions } from "../impostor";
import type { ViewportCfg } from "../prefs";
import type { BuildInfo, Lang } from "../types";
import {
  FOG_COLOR,
  buildScaleRig,
  disposeObject,
  makeGround,
  makeSceneGrid,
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
import { DEBUG_WIND_VERTEX, makeWindUniforms, patchWindMaterial, type WindUniforms } from "./viewportWind";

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
  /** the subtle 1 m ground grid of the scene background */
  sceneGrid: THREE.LineSegments;
  /** shadow catcher of the flat backgrounds */
  ground: THREE.Mesh;
  /** matte ground of the scene background */
  sceneGround: THREE.Mesh;
  sun: THREE.DirectionalLight;
  hemi: THREE.HemisphereLight;
  fog: THREE.Fog;
  sky: SkyRig;
  wind: WindUniforms;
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
  windDir: number;
  windStrength: number;
  wind: boolean;
  scaleFigure: boolean;
  channel: string;
  wireframe: boolean;
  lang: Lang;
}

const LEVEL_COLORS = [0xffb060, 0x60d0ff, 0xff60c0, 0x90ff60, 0xffff60, 0xb090ff];
const DEFAULT_SUN_INTENSITY = 2.8;

export default function Viewport({
  glbUrl,
  skeleton,
  wireframe,
  showSkeleton,
  channel,
  impostor,
  impostorOptions,
  onLoaded,
  id = "viewport:1",
  view = "persp",
  grid = true,
  shadows = true,
  background = "scene",
  turntable = false,
  gizmo = "",
  sunAzimuth = 35,
  sunElevation = 45,
  sunIntensity = DEFAULT_SUN_INTENSITY,
  windDir = 30,
  windStrength = 0.35,
  wind = true,
  scaleFigure = true,
  lang = "pt",
  onCfg,
}: {
  glbUrl: string | null;
  skeleton: BuildInfo["skeleton"];
  wireframe: boolean;
  showSkeleton: boolean;
  /** "" = shaded; "r" | "g" | "b" | "a" = show one channel of COLOR_0 (wind data) in grey */
  channel: string;
  /** when set, the baked impostor replaces the mesh (or stands beside it with options.compare) */
  impostor?: ImpostorView | null;
  impostorOptions?: ImpostorOptions;
  onLoaded?: (ok: boolean) => void;
  /** panel id; the first viewport is also the one scripts read through window.__treegenView */
  id?: string;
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
  /** degrees the wind blows towards: 0 = +Z, 90 = +X */
  windDir?: number;
  /** 0..1 */
  windStrength?: number;
  /** animate the tree with the wind vertex data in the GLB */
  wind?: boolean;
  /** the 1.8 m human figure and the height ruler beside the tree */
  scaleFigure?: boolean;
  lang?: Lang;
  /** lets the scene handles write their angles back to the preview settings */
  onCfg?: (patch: Partial<ViewportCfg>) => void;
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
    windDir,
    windStrength,
    wind,
    scaleFigure,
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
    windDir,
    windStrength,
    wind,
    scaleFigure,
    channel,
    wireframe,
    lang,
  };
  const onCfgRef = useRef(onCfg);
  onCfgRef.current = onCfg;

  // set up once
  useEffect(() => {
    const el = host.current!;
    const renderer = new THREE.WebGLRenderer({ antialias: true, preserveDrawingBuffer: true });
    renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
    renderer.toneMapping = THREE.ACESFilmicToneMapping;
    renderer.shadowMap.enabled = true;
    renderer.shadowMap.type = THREE.PCFSoftShadowMap;
    // the shadow map is re-made only when the light or the tree changes (applyScene), not on every wind frame
    renderer.shadowMap.autoUpdate = false;
    el.appendChild(renderer.domElement);
    const canvas = renderer.domElement;
    const scene = new THREE.Scene();
    const bgColor = new THREE.Color(0x1c2026);
    scene.background = bgColor;
    const pmrem = new THREE.PMREMGenerator(renderer);
    scene.environment = pmrem.fromScene(new RoomEnvironment(), 0.04).texture;
    pmrem.dispose();
    scene.environmentIntensity = 0.6;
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
    const sceneGrid = makeSceneGrid();
    scene.add(sceneGrid);
    const ground = new THREE.Mesh(new THREE.CircleGeometry(12, 48), new THREE.ShadowMaterial({ opacity: 0.35 }));
    ground.rotation.x = -Math.PI / 2;
    ground.receiveShadow = true;
    scene.add(ground);
    const sceneGround = makeGround();
    scene.add(sceneGround);
    const fog = new THREE.Fog(FOG_COLOR, 30, 180);
    const windU = makeWindUniforms();
    const sunGizmo = makeSunGizmo();
    const windGizmo = makeWindGizmo();
    scene.add(sunGizmo.group, windGizmo.group);

    let raf = 0;
    let loopRaf = 0;
    let alive = true;
    let last = performance.now();
    let windTime = 0;
    let drag: { kind: "sun" | "wind"; x: number; y: number; az: number; el: number; dir: number } | null = null;

    /** draw on the next frame (camera moves, option changes); the loop below also draws while the wind runs */
    const render = () => {
      if (!alive) return;
      cancelAnimationFrame(raf);
      raf = requestAnimationFrame(() => {
        if (!alive) return;
        controls.update();
        renderer.render(scene, camera);
      });
    };

    const c: ViewCtx = {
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
      sceneGrid,
      ground,
      sceneGround,
      sun,
      hemi,
      fog,
      sky,
      wind: windU,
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
      const elevation = THREE.MathUtils.clamp(cfg.sunElevation, 5, 85);
      const intensity = Math.max(0, cfg.sunIntensity);
      const dir = sunDirection(cfg.sunAzimuth, elevation);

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
      scene.environmentIntensity = sceneMode ? 0.45 : 0.6;

      // ground and grid
      ground.visible = !sceneMode && cfg.shadows;
      sceneGround.visible = sceneMode;
      sceneGround.receiveShadow = cfg.shadows;
      gridHelper.visible = !sceneMode && cfg.grid;
      sceneGrid.visible = sceneMode && cfg.grid;

      // sun and ambient, fitted to the loaded tree so the shadow map covers it
      const R = tf.sphereRadius;
      const centre = tf.centre;
      sun.target.position.copy(centre);
      sun.castShadow = cfg.shadows;
      let sunDist: number;
      if (sceneMode) {
        sunDist = R * 3.5 + 6;
        sun.color.setHex(0xfff1d8);
        sun.intensity = intensity;
        hemi.color.setHex(0xdbe8fa);
        hemi.groundColor.setHex(0xa79b80);
        hemi.intensity = 1.0;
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
      windU.uWindOn.value = cfg.wind && cfg.channel === "" ? 1 : 0;
      windU.uTreeHeight.value = Math.max(tf.height, 0.1);
      c.windEnabled = cfg.wind && cfg.channel === "" && c.hasTree;

      // the impostor is lit from the same direction as the mesh
      if (c.quad) {
        const u = (c.quad.material as THREE.ShaderMaterial).uniforms;
        (u.lightDir.value as THREE.Vector3).copy(dir);
        if (sceneMode) (u.shade.value as THREE.Vector3).set(0.64, 0.3, 0.07);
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
      if (cfg.gizmo === "sun") sunGizmo.set(cfg.sunAzimuth, elevation, tf);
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
      drag = { kind, x: e.clientX, y: e.clientY, az: cfg.sunAzimuth, el: cfg.sunElevation, dir: cfg.windDir };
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

    // ---- frame loop: damping, turntable and the live wind -----------------------------------------------------------
    const tick = (now: number) => {
      if (!alive) return;
      loopRaf = requestAnimationFrame(tick);
      const dt = Math.min((now - last) / 1000, 0.1);
      last = now;
      let dirty = controls.update(); // damping and auto-rotate report whether the camera moved
      const cur = ctx.current;
      if (cur && cur.windEnabled && cur.tree?.visible) {
        windTime += dt;
        cur.wind.uTime.value = windTime;
        dirty = true;
      }
      if (dirty) renderer.render(scene, camera);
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

    // read-only handles for the UI smoke test and debugging in the browser console
    const w = window as unknown as { __treegenView: unknown; __treegenViews: Record<string, unknown> };
    w.__treegenViews = { ...(w.__treegenViews ?? {}), [id]: c };
    if (id === "viewport:1" || !w.__treegenView) w.__treegenView = c;
    resize();
    return () => {
      alive = false;
      cancelAnimationFrame(raf);
      cancelAnimationFrame(loopRaf);
      ro.disconnect();
      el.removeEventListener("pointerdown", onPointerDown, true);
      el.removeEventListener("pointermove", onPointerMove, true);
      el.removeEventListener("pointerup", endDrag, true);
      el.removeEventListener("pointercancel", endDrag, true);
      el.removeEventListener("pointerleave", onPointerLeave);
      controls.dispose();
      if (c.tree) disposeTree(c.tree);
      if (c.quad) disposeImpostor(c.quad);
      if (c.lines) {
        disposeObject(c.lines);
        c.lines = null;
      }
      dropScale();
      disposeObject(gridHelper);
      disposeObject(sceneGrid);
      disposeObject(ground);
      disposeObject(sceneGround);
      sky.dispose();
      sunGizmo.dispose();
      windGizmo.dispose();
      scene.environment?.dispose();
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
  }, [grid, shadows, background, turntable, scaleFigure, gizmo, sunAzimuth, sunElevation, sunIntensity, windDir, windStrength, wind, lang]);

  // camera presets keep the distance and the target
  useEffect(() => {
    const c = ctx.current;
    if (!c) return;
    setView(c.camera, c.controls, view);
    c.render();
  }, [view]);

  // load the GLB
  useEffect(() => {
    const c = ctx.current;
    if (!c || !glbUrl) return;
    let cancelled = false;
    new GLTFLoader().load(
      glbUrl,
      (gltf) => {
        if (cancelled || !ctx.current) return;
        if (c.tree) {
          c.scene.remove(c.tree);
          disposeTree(c.tree);
        }
        const root = gltf.scene;
        root.traverse((o) => {
          const m = o as THREE.Mesh;
          if (m.isMesh) {
            m.castShadow = true;
            m.receiveShadow = true;
          }
        });
        c.scene.add(root);
        c.tree = root;
        if (c.quad) root.visible = optsRef.current.compare;
        prepare(root, c.wind);
        setChannel(root, live.current.channel);
        setWire(root, live.current.wireframe);
        c.frame = treeFrame(new THREE.Box3().setFromObject(root));
        c.hasTree = true;
        if (!c.framed) {
          frame(c.camera, c.controls, root);
          setView(c.camera, c.controls, view);
          c.framed = true;
        }
        c.applyScene();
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
      setChannel(c.tree, channel);
      setWire(c.tree, wireframe);
    }
    c.applyScene(); // a debug channel keeps the tree still
    c.render();
  }, [wireframe, channel]);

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

  return <div className="viewport-canvas" ref={host} />;
}

/**
 * glTF multiplies the base colour by COLOR_0, but our COLOR_0 holds wind data (knowledge/product/engine-data.md):
 * the shaded view ignores it (the wind shader reads it as weights) and a debug view shows one channel. The shaded
 * material is kept in userData, the debug one is built here with the same wind code.
 */
function prepare(root: THREE.Object3D, wind: WindUniforms) {
  root.traverse((o) => {
    const m = o as THREE.Mesh;
    if (!m.isMesh) return;
    const mat = m.material as THREE.MeshStandardMaterial;
    mat.vertexColors = false;
    patchWindMaterial(mat, wind);
    m.userData.shaded = mat;
    if (m.geometry.getAttribute("color")) {
      m.userData.debug = new THREE.ShaderMaterial({
        uniforms: {
          map: { value: mat.map },
          hasMap: { value: mat.map ? 1 : 0 },
          alphaTest: { value: mat.alphaTest },
          channel: { value: 0 },
          ...wind,
        },
        vertexColors: true,
        side: mat.side,
        vertexShader: DEBUG_WIND_VERTEX,
        fragmentShader: `
          uniform sampler2D map;
          uniform int hasMap;
          uniform float alphaTest;
          uniform int channel;
          varying vec4 vColor;
          varying vec2 vUv;
          void main() {
            if (hasMap == 1 && texture2D(map, vUv).a < alphaTest) discard;
            float v = channel == 0 ? vColor.r : channel == 1 ? vColor.g : channel == 2 ? vColor.b : vColor.a;
            gl_FragColor = vec4(vec3(v), 1.0);
          }`,
      });
    }
  });
}

function setChannel(root: THREE.Object3D, channel: string) {
  const idx = channel ? "rgba".indexOf(channel) : -1; // indexOf("") is 0
  root.traverse((o) => {
    const m = o as THREE.Mesh;
    if (!m.isMesh || !m.userData.shaded) return;
    const dbg = m.userData.debug as THREE.ShaderMaterial | undefined;
    if (idx >= 0 && dbg) {
      dbg.uniforms.channel.value = idx;
      m.material = dbg;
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

function disposeTree(root: THREE.Object3D) {
  root.traverse((o) => {
    const m = o as THREE.Mesh;
    if (!m.isMesh) return;
    m.geometry.dispose();
    (m.userData.debug as THREE.Material | undefined)?.dispose();
    for (const mat of [m.userData.shaded ?? m.material].flat()) {
      for (const v of Object.values(mat)) if (v instanceof THREE.Texture) v.dispose();
      mat.dispose();
    }
  });
}
