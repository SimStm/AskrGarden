// Load exported files with the three.js loaders (an independent reader of our writers); one JSON report per file.
// Usage: node scripts/load-three.mjs tree.glb tree.fbx tree.obj tree.usda ...
// Images are not decoded: a tiny stand-in for the browser's Image fires "load" at once, so loaders finish.
import fs from "node:fs";
import path from "node:path";

class FakeImage {
  constructor() {
    this.listeners = {};
    this.width = 1;
    this.height = 1;
  }
  addEventListener(kind, fn) {
    (this.listeners[kind] ??= []).push(fn);
  }
  removeEventListener(kind, fn) {
    this.listeners[kind] = (this.listeners[kind] ?? []).filter((f) => f !== fn);
  }
  set src(v) {
    this._src = v;
    setTimeout(() => (this.listeners.load ?? []).forEach((f) => f.call(this, {})), 0);
  }
  get src() {
    return this._src;
  }
}
globalThis.document = { createElementNS: () => new FakeImage(), createElement: () => new FakeImage() };
globalThis.self ??= globalThis;
globalThis.ProgressEvent ??= class ProgressEvent extends Event {
  constructor(type, init = {}) {
    super(type);
    Object.assign(this, init);
  }
};
globalThis.window ??= globalThis;

const THREE = await import("three");
const { GLTFLoader } = await import("three/examples/jsm/loaders/GLTFLoader.js");
const { FBXLoader } = await import("three/examples/jsm/loaders/FBXLoader.js");
const { OBJLoader } = await import("three/examples/jsm/loaders/OBJLoader.js");
const { MTLLoader } = await import("three/examples/jsm/loaders/MTLLoader.js");
const { USDLoader } = await import("three/examples/jsm/loaders/USDLoader.js");

THREE.Cache.enabled = false;
const quiet = console.warn;

function summarize(root) {
  let meshes = 0, triangles = 0, uvSets = 0, colors = false;
  const materials = new Set();
  root.traverse((o) => {
    if (!o.isMesh || !o.visible) return;
    meshes += 1;
    const g = o.geometry;
    const count = g.index ? g.index.count : g.attributes.position.count;
    const groups = g.groups.length ? g.groups.length : 1;
    triangles += count / 3;
    uvSets = Math.max(uvSets, ["uv", "uv1", "uv2"].filter((n) => g.attributes[n]).length);
    colors ||= !!g.attributes.color;
    (Array.isArray(o.material) ? o.material : [o.material]).forEach((m) => materials.add(m.name));
    if (groups > 1) meshes += groups - 1; // one draw per material counts as a mesh part
  });
  const box = new THREE.Box3().setFromObject(root);
  return { meshes, triangles: Math.round(triangles), uvSets, colors, materials: [...materials].sort(),
           height: +(box.max.y - box.min.y).toFixed(3) };
}

async function load(file) {
  const ext = path.extname(file).toLowerCase();
  const dir = path.dirname(file) + path.sep;
  const buf = fs.readFileSync(file);
  const ab = buf.buffer.slice(buf.byteOffset, buf.byteOffset + buf.byteLength);
  if (ext === ".glb" || ext === ".gltf") {
    const loader = new GLTFLoader();
    const data = ext === ".glb" ? ab : buf.toString("utf8");
    const resolveExternal = (uri) => fs.readFileSync(path.join(dir, decodeURIComponent(uri)));
    if (ext === ".gltf") {
      const doc = JSON.parse(data);
      for (const b of doc.buffers ?? []) if (b.uri && !b.uri.startsWith("data:"))
        b.uri = "data:application/octet-stream;base64," + resolveExternal(b.uri).toString("base64");
      for (const im of doc.images ?? []) if (im.uri) im.uri = "data:image/png;base64,";
      const gltf = await loader.parseAsync(JSON.stringify(doc), "");
      return gltf.scene;
    }
    const gltf = await loader.parseAsync(data, "");
    return gltf.scene;
  }
  if (ext === ".fbx") return new FBXLoader().parse(ab, dir);
  if (ext === ".obj") {
    const mtlFile = (buf.toString("utf8").match(/^mtllib (.+)$/m) ?? [])[1];
    const loader = new OBJLoader();
    if (mtlFile) {
      const mtl = new MTLLoader().parse(fs.readFileSync(path.join(dir, mtlFile.trim()), "utf8"), dir);
      mtl.preload();
      loader.setMaterials(mtl);
    }
    return loader.parse(buf.toString("utf8"));
  }
  if (ext === ".usda") return new USDLoader().parse(buf.toString("utf8"));
  throw new Error("unsupported file " + file);
}

const out = [];
for (const file of process.argv.slice(2)) {
  const warnings = [];
  console.warn = (...a) => warnings.push(a.join(" ").slice(0, 200));
  try {
    const root = await load(file);
    out.push({ file, ok: true, ...summarize(root), warnings: warnings.slice(0, 10) });
  } catch (e) {
    out.push({ file, ok: false, error: String(e?.stack ?? e).slice(0, 800), warnings: warnings.slice(0, 10) });
  } finally {
    console.warn = quiet;
  }
}
console.log(JSON.stringify(out));
setTimeout(() => process.exit(0), 50);
