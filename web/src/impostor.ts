// Octahedral impostor preview (knowledge/product/impostors.md). The server bakes the atlases; this file only
// draws them on one camera-facing quad, the way an engine shader would.
import * as THREE from "three";

export interface ImpostorMeta {
  grid: number;
  layout: "hemi" | "full";
  frame_px: number;
  centre: [number, number, number];
  radius: number;
  bake_ms?: number;
  card_triangles?: number;
}

export interface ImpostorOptions {
  /** blend the three nearest frames (off = nearest frame only, shows the popping) */
  blend: boolean;
  /** shift each frame's lookup by its depth map */
  parallax: boolean;
  /** tint each frame by its grid cell, to see which frames are used */
  frames: boolean;
  /** draw the impostor beside the mesh instead of in its place */
  compare: boolean;
  /** tint the empty part of the quad, to see the card the engine draws */
  quad?: boolean;
}

const VERT = /* glsl */ `
uniform vec3 centre;
uniform float radius;
uniform vec3 shift;
varying vec3 vPos;
void main() {
  // camera-facing quad through the centre; a perspective sphere covers a bit more than R on that plane.
  // vPos is in the tree's own space: 'shift' only moves the drawing (side-by-side comparison)
  vec3 toCam = normalize(cameraPosition - shift - centre);
  vec3 up = abs(toCam.y) > 0.999 ? vec3(0.0, 0.0, 1.0) : vec3(0.0, 1.0, 0.0);
  vec3 right = normalize(cross(up, toCam));
  vec3 up2 = cross(toCam, right);
  vec3 p = centre + (position.x * right + position.y * up2) * radius * 1.25;
  vPos = p;
  gl_Position = projectionMatrix * viewMatrix * vec4(p + shift, 1.0);
}`;

const FRAG = /* glsl */ `
uniform sampler2D colorMap;
uniform sampler2D normalDepthMap;
uniform vec3 centre;
uniform float radius;
uniform float grid;
uniform float framePx;
uniform int hemi;
uniform int blend;
uniform int parallax;
uniform int showFrames;
uniform int showQuad;
uniform vec3 lightDir;
uniform vec3 shift;
varying vec3 vPos;

// grid point (i, j) -> unit direction from the centre to that frame's camera (treegen/impostor.py grid_direction)
vec3 gridDir(vec2 ij) {
  vec2 e = ij / (grid - 1.0) * 2.0 - 1.0;
  vec3 d;
  if (hemi == 1) {
    vec2 p = vec2(e.x + e.y, e.x - e.y) * 0.5;
    d = vec3(p.x, 1.0 - abs(p.x) - abs(p.y), -p.y);
  } else {
    d = vec3(e.x, 1.0 - abs(e.x) - abs(e.y), -e.y);
    if (d.y < 0.0) {
      vec2 s = vec2(d.x >= 0.0 ? 1.0 : -1.0, d.z >= 0.0 ? 1.0 : -1.0);
      d.xz = vec2((1.0 - abs(d.z)) * s.x, (1.0 - abs(d.x)) * s.y);
    }
  }
  return normalize(d);
}

// inverse: direction -> continuous grid coordinates in 0..grid-1 (encode_direction)
vec2 encodeDir(vec3 d) {
  if (hemi == 1) d.y = max(d.y, 0.0);
  vec3 q = d / max(abs(d.x) + abs(d.y) + abs(d.z), 1e-6);
  vec2 e;
  if (hemi == 1) {
    vec2 p = vec2(q.x, -q.z);
    e = vec2(p.x + p.y, p.x - p.y);
  } else {
    vec2 xz = vec2(q.x, -q.z);
    if (q.y < 0.0) {
      vec2 s = vec2(xz.x >= 0.0 ? 1.0 : -1.0, xz.y >= 0.0 ? 1.0 : -1.0);
      xz = vec2((1.0 - abs(xz.y)) * s.x, (1.0 - abs(xz.x)) * s.y);
    }
    e = xz;
  }
  return (e + 1.0) * 0.5 * (grid - 1.0);
}

// sample one frame: virtual projection of the view ray onto the frame's plane, then a depth parallax step
vec4 frameSample(vec2 cell, vec3 ro, vec3 rd, out vec4 nd) {
  vec3 d = gridDir(cell);
  vec3 right = normalize(abs(d.y) > 0.9999 ? vec3(1.0, 0.0, 0.0) : cross(vec3(0.0, 1.0, 0.0), d));
  vec3 up = cross(d, right);
  float denom = min(dot(rd, d), -0.05);
  vec3 hit = ro + rd * (dot(centre - ro, d) / denom);
  vec3 rel = hit - centre;
  vec2 uv = vec2(dot(rel, right), -dot(rel, up)) / (2.0 * radius) + 0.5;
  vec2 base = cell / grid;
  if (parallax == 1) {
    float depth = texture2D(normalDepthMap, base + clamp(uv, 0.0, 1.0) / grid).a;
    vec2 off = vec2(dot(rd, right), -dot(rd, up)) / denom;
    uv += off * (0.5 - depth);
  }
  if (uv.x < 0.0 || uv.y < 0.0 || uv.x > 1.0 || uv.y > 1.0) {
    nd = vec4(0.5, 1.0, 0.5, 1.0);
    return vec4(0.0);
  }
  vec2 a = base + clamp(uv, 0.5 / framePx, 1.0 - 0.5 / framePx) / grid;
  nd = texture2D(normalDepthMap, a);
  return texture2D(colorMap, a);
}

void main() {
  vec3 ro = cameraPosition - shift;
  vec3 rd = normalize(vPos - ro);
  vec2 g = encodeDir(-rd);
  g = clamp(g, 0.0, grid - 1.0 - 1e-4);
  vec2 f0 = floor(g);
  vec2 t = g - f0;
  vec4 c0, c1, c2, n0, n1, n2;
  vec3 w;
  vec2 f1 = f0 + (t.x > t.y ? vec2(1.0, 0.0) : vec2(0.0, 1.0));
  vec2 f2 = f0 + vec2(1.0);
  if (blend == 1) {
    w = vec3(1.0 - max(t.x, t.y), abs(t.x - t.y), min(t.x, t.y));
  } else {
    vec2 r = floor(g + 0.5);
    f0 = r; f1 = r; f2 = r;
    w = vec3(1.0, 0.0, 0.0);
  }
  c0 = frameSample(f0, ro, rd, n0);
  c1 = w.y > 0.0 ? frameSample(f1, ro, rd, n1) : vec4(0.0);
  c2 = w.z > 0.0 ? frameSample(f2, ro, rd, n2) : vec4(0.0);
  if (w.y <= 0.0) n1 = n0;
  if (w.z <= 0.0) n2 = n0;
  float alpha = c0.a * w.x + c1.a * w.y + c2.a * w.z;
  if (alpha < 0.5) {
    if (showQuad == 0) discard;
    gl_FragColor = vec4(0.95, 0.25, 0.75, 1.0) * 0.13; // the card's overdraw
    return;
  }
  // colour weighted by coverage so frames that miss this texel do not darken it
  vec3 wc = w * vec3(c0.a, c1.a, c2.a);
  float ws = max(wc.x + wc.y + wc.z, 1e-4);
  vec3 albedo = (c0.rgb * wc.x + c1.rgb * wc.y + c2.rgb * wc.z) / ws;
  vec3 n = normalize((n0.rgb * 2.0 - 1.0) * wc.x + (n1.rgb * 2.0 - 1.0) * wc.y + (n2.rgb * 2.0 - 1.0) * wc.z);
  float lambert = max(dot(n, lightDir), 0.0);
  float sky = 0.5 + 0.5 * n.y;
  vec3 col = albedo * (0.12 + 0.22 * sky + 0.75 * lambert); // roughly the viewport's sun + sky, no shadows
  if (showFrames == 1) {
    vec2 cell = blend == 1 ? (w.x >= max(w.y, w.z) ? f0 : (w.y >= w.z ? f1 : f2)) : f0;
    vec3 tint = vec3(fract(cell.x * 0.37 + 0.1), fract(cell.y * 0.53 + 0.3), fract((cell.x + cell.y) * 0.29));
    col = mix(col, tint, 0.45);
  }
  gl_FragColor = vec4(col, 1.0);
  #include <tonemapping_fragment>
  #include <colorspace_fragment>
}`;

/** Build the impostor quad from the baked atlases. Textures load with flipY off: PNG row 0 is atlas row 0. */
export async function makeImpostor(meta: ImpostorMeta, colorUrl: string, ndUrl: string): Promise<THREE.Mesh> {
  const loader = new THREE.TextureLoader();
  const [color, nd] = await Promise.all([loader.loadAsync(colorUrl), loader.loadAsync(ndUrl)]);
  for (const tx of [color, nd]) {
    tx.flipY = false;
    tx.generateMipmaps = false; // mips would bleed neighbouring frames into each other
    tx.minFilter = THREE.LinearFilter;
    tx.magFilter = THREE.LinearFilter;
    tx.needsUpdate = true;
  }
  color.colorSpace = THREE.SRGBColorSpace;
  nd.colorSpace = THREE.NoColorSpace;
  const mat = new THREE.ShaderMaterial({
    uniforms: {
      colorMap: { value: color },
      normalDepthMap: { value: nd },
      centre: { value: new THREE.Vector3(...meta.centre) },
      radius: { value: meta.radius },
      grid: { value: meta.grid },
      framePx: { value: meta.frame_px },
      hemi: { value: meta.layout === "full" ? 0 : 1 },
      blend: { value: 1 },
      parallax: { value: 1 },
      showFrames: { value: 0 },
      showQuad: { value: 0 },
      lightDir: { value: new THREE.Vector3(6, 12, 5).normalize() },
      shift: { value: new THREE.Vector3() },
    },
    vertexShader: VERT,
    fragmentShader: FRAG,
    side: THREE.DoubleSide,
    premultipliedAlpha: true,
  });
  const quad = new THREE.Mesh(new THREE.PlaneGeometry(2, 2), mat);
  quad.frustumCulled = false; // the vertex shader moves the quad
  quad.name = "impostor";
  quad.userData.impostor = meta;
  return quad;
}

export function setImpostorOptions(quad: THREE.Mesh, o: ImpostorOptions) {
  const u = (quad.material as THREE.ShaderMaterial).uniforms;
  u.blend.value = o.blend ? 1 : 0;
  u.parallax.value = o.parallax ? 1 : 0;
  u.showFrames.value = o.frames ? 1 : 0;
  u.showQuad.value = o.quad ? 1 : 0;
  const mat = quad.material as THREE.ShaderMaterial;
  if (mat.transparent !== !!o.quad) {
    mat.transparent = !!o.quad; // only the debug tint needs blending
    mat.needsUpdate = true;
  }
  const r = (quad.userData.impostor as ImpostorMeta).radius;
  (u.shift.value as THREE.Vector3).set(o.compare ? 2.1 * r : 0, 0, 0);
}

export function disposeImpostor(quad: THREE.Mesh) {
  const mat = quad.material as THREE.ShaderMaterial;
  (mat.uniforms.colorMap.value as THREE.Texture).dispose();
  (mat.uniforms.normalDepthMap.value as THREE.Texture).dispose();
  mat.dispose();
  quad.geometry.dispose();
}
