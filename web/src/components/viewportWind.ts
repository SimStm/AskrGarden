// Live wind for the preview: bends the tree in the vertex shader with the wind data AskrGarden writes into the GLB
// (knowledge/product/engine-data.md): COLOR_0 = flutter weight r / phase g / bend weight b / AO a,
// TEXCOORD_1.xy + TEXCOORD_2.x = pivot of the vertex's stem (object space), TEXCOORD_2.y = hierarchy level.
// It is a trimmed copy of engine/unity/Shaders/AskrWind.hlsl in object space (the tree stands at the origin):
// three layers and the same smooth triangle waves.
// How far and how fast each layer moves comes from the tree itself (`tree_output`, group "wind": windProfile below).
import * as THREE from "three";
import { DEFAULT_WIND, type WindProfile } from "./windModel";

/** Uniforms shared by every tree material, so one write per frame moves the whole tree. */
export interface WindUniforms {
  uTime: { value: number };
  /** unit xz vector the wind blows towards */
  uWindDir: { value: THREE.Vector2 };
  /** 0..1 */
  uWindStrength: { value: number };
  /** 0 = steady wind, 1 = the wind drops to nothing between gusts */
  uWindGust: { value: number };
  /** whole tree: radians at the top, swings/s; branches: radians at the tip, swings/s (at strength 1) */
  uWindBody: { value: THREE.Vector4 };
  /** leaves: metres along the normal, movements/s, metres sideways; branches: independence 0..1 */
  uWindLeaf: { value: THREE.Vector4 };
  /** 1 = animated, 0 = rest pose (wind off, or a debug channel is shown) */
  uWindOn: { value: number };
  /** tree height in metres (whole-tree sway grows with height) */
  uTreeHeight: { value: number };
}

export function setWindProfile(u: WindUniforms, p: WindProfile) {
  const rad = THREE.MathUtils.degToRad;
  u.uWindBody.value.set(rad(p.wind_sway), p.wind_sway_speed, rad(p.wind_branch), p.wind_branch_speed);
  u.uWindLeaf.value.set(p.wind_flutter, p.wind_flutter_speed, p.wind_twist, p.wind_independence);
}

export function makeWindUniforms(): WindUniforms {
  const dir = THREE.MathUtils.degToRad(30);
  const u: WindUniforms = {
    uTime: { value: 0 },
    uWindDir: { value: new THREE.Vector2(Math.sin(dir), Math.cos(dir)) },
    uWindStrength: { value: 0.35 },
    uWindGust: { value: 0.5 },
    uWindBody: { value: new THREE.Vector4() },
    uWindLeaf: { value: new THREE.Vector4() },
    uWindOn: { value: 1 },
    uTreeHeight: { value: 5 },
  };
  setWindProfile(u, DEFAULT_WIND);
  return u;
}

/**
 * Uniforms and functions shared by the shaded and the channel-debug vertex shaders. The caller declares the
 * attributes first (`color` comes from three in the debug material, where USE_COLOR_ALPHA is set).
 */
export const WIND_GLSL = /* glsl */ `
uniform float uTime;
uniform vec2 uWindDir;
uniform float uWindStrength;
uniform float uWindGust;
uniform vec4 uWindBody;
uniform vec4 uWindLeaf;
uniform float uWindOn;
uniform float uTreeHeight;

float askrCurve(float x) { return x * x * (3.0 - 2.0 * x); }
float askrTriangle(float x) { return askrCurve(abs(fract(x + 0.5) * 2.0 - 1.0)); }
vec3 askrRotate(vec3 v, vec3 axis, float angle) {
  float s = sin(angle);
  float c = cos(angle);
  return v * c + cross(axis, v) * s + axis * (dot(axis, v) * (1.0 - c));
}

// Displaces the vertex and turns its normal: (1) leaf flutter along the normal, (2) branch bend about the stem's
// pivot, (3) whole-tree sway about the base, applied last so it carries the rest.
void askrWind(inout vec3 pos, inout vec3 nrm) {
  if (uWindOn < 0.5) return;
  vec3 up = vec3(0.0, 1.0, 0.0);
  vec3 dir = vec3(uWindDir.x, 0.0, uWindDir.y);
  vec3 side = vec3(-dir.z, 0.0, dir.x);
  // a gust that travels with the wind; the tree stands at the origin, so it only changes with time
  float gust = 0.5 + 0.5 * (0.6 * sin(-uTime * 0.94) + 0.4 * sin(-uTime * 1.12 + 1.3));
  float local = uWindStrength * mix(1.0, 2.0 * gust, uWindGust);

  // 1. detail flutter: small and fast, the tip along the normal, each leaf with its own phase (color.g); color.r is 0.5
  // where a leaf leaves its twig and 1 at the tip, so the leaf turns about its base and never slides off the twig
  float knee = 1.0 / (1.0 + 2.0 * uWindStrength);
  float fa = askrTriangle(uTime * uWindLeaf.y * 1.975 + color.g) * 2.0 - 1.0;
  float fc = askrTriangle(uTime * uWindLeaf.y * 0.793 + color.g * 1.7) * 2.0 - 1.0;
  float leaf = clamp(2.0 * color.r - 1.0, 0.0, 1.0) * knee * local;
  vec3 flat3 = cross(nrm, up);
  float flatLen = length(flat3);
  flat3 = flatLen > 1e-3 ? flat3 / flatLen : side; // sideways within the plane of the leaf
  pos += leaf * (uWindLeaf.x * (fa * nrm + 0.5 * fc * up) + uWindLeaf.z * fc * flat3);

  // 2. branch bend: a rigid rotation about the stem's pivot (uv1.xy, uv2.x), each stem a little off the wind
  vec3 pivot = vec3(uv1.x, uv1.y, uv2.x);
  float level = uv2.y;
  vec3 branchDir = normalize(mix(dir, side, uWindLeaf.w * sin(6.2831853 * color.g)));
  float w2 = 0.6 + 0.4 * askrTriangle(uTime * uWindBody.w * (1.0 + 0.8 * level) + color.g);
  float branchAngle = uWindBody.z * local * color.b * color.b * w2;
  vec3 branchAxis = normalize(cross(up, branchDir));
  pos = pivot + askrRotate(pos - pivot, branchAxis, branchAngle);
  nrm = askrRotate(nrm, branchAxis, branchAngle);

  // 3. main sway: a rotation about the base that grows with height
  float h = clamp(pos.y / max(uTreeHeight, 0.01), 0.0, 1.0);
  float swayAngle = uWindBody.x * local * h * (0.75 + 0.25 * sin(6.2831853 * uWindBody.y * uTime));
  vec3 swayAxis = normalize(cross(up, dir));
  pos = askrRotate(pos, swayAxis, swayAngle);
  nrm = askrRotate(nrm, swayAxis, swayAngle);
}
`;

/** Vertex shader of the channel-debug material: same wind, so the debug view moves with the shaded one. */
export const DEBUG_WIND_VERTEX = /* glsl */ `
attribute vec2 uv1;
attribute vec2 uv2;
varying vec4 vColor;
varying vec2 vUv;
varying vec3 vNrm;
${WIND_GLSL}
void main() {
  vColor = color;
  vUv = uv;
  vec3 askrWindPos = position;
  vec3 askrWindNrm = normal;
  askrWind(askrWindPos, askrWindNrm);
  vNrm = askrWindNrm;
  gl_Position = projectionMatrix * modelViewMatrix * vec4(askrWindPos, 1.0);
}`;
