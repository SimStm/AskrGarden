// three.js preview. It only displays the GLB the server built (no geometry is made here).
import { useEffect, useRef } from "react";
import * as THREE from "three";
import { OrbitControls } from "three/examples/jsm/controls/OrbitControls.js";
import { RoomEnvironment } from "three/examples/jsm/environments/RoomEnvironment.js";
import { GLTFLoader } from "three/examples/jsm/loaders/GLTFLoader.js";
import { cardWireframe, disposeImpostor, makeImpostor, setImpostorOptions } from "../impostor";
import type { ImpostorMeta, ImpostorOptions } from "../impostor";
import type { BuildInfo } from "../types";

export interface ImpostorView {
  meta: ImpostorMeta;
  colorUrl: string;
  normalDepthUrl: string;
  /** the document changed since this bake */
  stale?: boolean;
}

export type ViewName = "persp" | "front" | "back" | "left" | "right" | "top" | "bottom";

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

const LEVEL_COLORS = [0xffb060, 0x60d0ff, 0xff60c0, 0x90ff60, 0xffff60, 0xb090ff];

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
  background = "dark",
  turntable = false,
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
  background?: "dark" | "light" | "sky" | "studio";
  turntable?: boolean;
}) {
  const opts = impostorOptions ?? { blend: true, parallax: true, frames: false, compare: false };
  const optsRef = useRef(opts);
  optsRef.current = opts;
  const host = useRef<HTMLDivElement>(null);
  const ctx = useRef<{
    renderer: THREE.WebGLRenderer;
    scene: THREE.Scene;
    camera: THREE.PerspectiveCamera;
    controls: OrbitControls;
    tree: THREE.Object3D | null;
    lines: THREE.Object3D | null;
    quad: THREE.Mesh | null;
    card: THREE.LineSegments | null;
    framed: boolean;
    render: () => void;
    grid: THREE.GridHelper;
    ground: THREE.Mesh;
    sun: THREE.DirectionalLight;
  } | null>(null);

  // set up once
  useEffect(() => {
    const el = host.current!;
    const renderer = new THREE.WebGLRenderer({ antialias: true, preserveDrawingBuffer: true });
    renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
    renderer.toneMapping = THREE.ACESFilmicToneMapping;
    renderer.shadowMap.enabled = true;
    el.appendChild(renderer.domElement);
    const scene = new THREE.Scene();
    scene.background = new THREE.Color(0x1c2026);
    const pmrem = new THREE.PMREMGenerator(renderer);
    scene.environment = pmrem.fromScene(new RoomEnvironment(), 0.04).texture;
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
    Object.assign(sun.shadow.camera, { left: -12, right: 12, top: 18, bottom: -4, near: 0.5, far: 60 });
    scene.add(sun, new THREE.HemisphereLight(0xbcd4ff, 0x3a3020, 0.7));
    const grid = new THREE.GridHelper(20, 20, 0x5a6270, 0x353b45); // 1 m cells
    scene.add(grid);
    const ground = new THREE.Mesh(new THREE.CircleGeometry(12, 48), new THREE.ShadowMaterial({ opacity: 0.35 }));
    ground.rotation.x = -Math.PI / 2;
    ground.receiveShadow = true;
    scene.add(ground);

    let raf = 0;
    const render = () => {
      cancelAnimationFrame(raf);
      raf = requestAnimationFrame(() => {
        controls.update();
        renderer.render(scene, camera);
      });
    };
    controls.addEventListener("change", render);
    const resize = () => {
      const w = el.clientWidth || 1;
      const h = el.clientHeight || 1;
      renderer.setSize(w, h);
      camera.aspect = w / h;
      camera.updateProjectionMatrix();
      render();
    };
    const ro = new ResizeObserver(resize);
    ro.observe(el);
    let alive = true;
    const loop = () => {
      if (!alive) return;
      if (controls.update()) renderer.render(scene, camera); // damping
      requestAnimationFrame(loop);
    };
    loop();
    ctx.current = { renderer, scene, camera, controls, tree: null, lines: null, quad: null, card: null, framed: false, render, grid, ground, sun };
    // read-only handles for the UI smoke test and debugging in the browser console
    const w = window as unknown as { __treegenView: unknown; __treegenViews: Record<string, unknown> };
    w.__treegenViews = { ...(w.__treegenViews ?? {}), [id]: ctx.current };
    if (id === "viewport:1" || !w.__treegenView) w.__treegenView = ctx.current;
    resize();
    return () => {
      alive = false;
      ro.disconnect();
      controls.dispose();
      renderer.dispose();
      el.removeChild(renderer.domElement);
      if (w.__treegenViews) delete w.__treegenViews[id];
      if (w.__treegenView === ctx.current) w.__treegenView = Object.values(w.__treegenViews ?? {})[0];
      ctx.current = null;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  // scene options
  useEffect(() => {
    const c = ctx.current;
    if (!c) return;
    c.grid.visible = grid;
    c.ground.visible = shadows;
    c.sun.castShadow = shadows;
    (c.scene.background as THREE.Color).set(BACKGROUNDS[background]);
    c.controls.autoRotate = turntable;
    c.controls.autoRotateSpeed = 1.5;
    c.render();
  }, [grid, shadows, background, turntable]);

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
        prepare(root);
        setChannel(root, channel);
        setWire(root, wireframe);
        if (!c.framed) {
          frame(c.camera, c.controls, root);
          setView(c.camera, c.controls, view);
          c.framed = true;
        }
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
    if (c?.tree) {
      setChannel(c.tree, channel);
      setWire(c.tree, wireframe);
      c.render();
    }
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
    if (c.tree) c.tree.visible = opts.compare;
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
 * the shaded view ignores it, and a debug view shows one channel. The original material is kept in userData.
 */
function prepare(root: THREE.Object3D) {
  root.traverse((o) => {
    const m = o as THREE.Mesh;
    if (!m.isMesh) return;
    const mat = m.material as THREE.MeshStandardMaterial;
    mat.vertexColors = false;
    mat.needsUpdate = true;
    m.userData.shaded = mat;
    if (m.geometry.getAttribute("color")) {
      m.userData.debug = new THREE.ShaderMaterial({
        uniforms: {
          map: { value: mat.map },
          hasMap: { value: mat.map ? 1 : 0 },
          alphaTest: { value: mat.alphaTest },
          channel: { value: 0 },
        },
        vertexColors: true,
        side: mat.side,
        vertexShader: `
          varying vec4 vColor;
          varying vec2 vUv;
          void main() {
            vColor = color;
            vUv = uv;
            gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
          }`,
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

const BACKGROUNDS = { dark: 0x1c2026, light: 0xdfe5ec, sky: 0x86b4de, studio: 0x3b3b3f };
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
  frameBox(camera, controls, new THREE.Box3().setFromObject(root));
}

function frameBox(camera: THREE.PerspectiveCamera, controls: OrbitControls, box: THREE.Box3) {
  if (box.isEmpty()) return;
  const size = box.getSize(new THREE.Vector3());
  const centre = box.getCenter(new THREE.Vector3());
  const r = Math.max(size.x, size.y, size.z) * 0.5;
  const dist = r / Math.sin(THREE.MathUtils.degToRad(camera.fov / 2)) * 1.05;
  controls.target.copy(centre);
  camera.position.copy(centre).add(new THREE.Vector3(0.6, 0.25, 0.8).normalize().multiplyScalar(dist));
  camera.near = dist / 100;
  camera.far = dist * 20;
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
