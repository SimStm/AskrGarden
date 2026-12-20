// Live wind for the preview: bends the tree in the vertex shader with the wind data AskrGarden writes into the GLB
// (knowledge/product/engine-data.md): COLOR_0 = flutter weight r / phase g / bend weight b / AO a,
// TEXCOORD_1.xy + TEXCOORD_2.x = pivot of the vertex's stem (object space), TEXCOORD_2.y = hierarchy level.
// It is a trimmed copy of engine/unity/Shaders/AskrWind.hlsl in object space (the tree stands at the origin):
// three layers, the same defaults (3 deg sway, 12 deg branch bend, 3 cm flutter) and the same smooth triangle waves.
import * as THREE from "three";

/** Uniforms shared by every tree material, so one write per frame moves the whole tree. */
export interface WindUniforms {
  uTime: { value: number };
  /** unit xz vector the wind blows towards */
  uWindDir: { value: THREE.Vector2 };
  /** 0..1 */
  uWindStrength: { value: number };
  /** 1 = animated, 0 = rest pose (wind off, or a debug channel is shown) */
  uWindOn: { value: number };
  /** tree height in metres (whole-tree sway grows with height) */
  uTreeHeight: { value: number };
}

export function makeWindUniforms(): WindUniforms {
  const dir = THREE.MathUtils.degToRad(30);
  return {
    uTime: { value: 0 },
    uWindDir: { value: new THREE.Vector2(Math.sin(dir), Math.cos(dir)) },
    uWindStrength: { value: 0.35 },
    uWindOn: { value: 1 },
    uTreeHeight: { value: 5 },
  };
}

/**
 * Uniforms and functions shared by the shaded and the channel-debug vertex shaders. The caller declares the
 * attributes first (`color` comes from three in the debug material, where USE_COLOR_ALPHA is set).
 */
export const WIND_GLSL = /* glsl */ `
uniform float uTime;
uniform vec2 uWindDir;
uniform float uWindStrength;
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
  float local = uWindStrength * mix(1.0, 2.0 * gust, 0.5);

  // 1. detail flutter: small and fast, along the normal, each leaf with its own phase (color.r weight, color.g phase)
  float flutterAmp = 0.03 / (1.0 + 2.0 * uWindStrength);
  float fa = askrTriangle(uTime * 2.5 * 1.975 + color.g) * 2.0 - 1.0;
  float fc = askrTriangle(uTime * 2.5 * 0.793 + color.g * 1.7) * 2.0 - 1.0;
  pos += (color.r * flutterAmp * local) * (fa * nrm + 0.5 * fc * up);

  // 2. branch bend: a rigid rotation about the stem's pivot (uv1.xy, uv2.x), each stem a little off the wind
  vec3 pivot = vec3(uv1.x, uv1.y, uv2.x);
  float level = uv2.y;
  vec3 branchDir = normalize(mix(dir, side, 0.35 * sin(6.2831853 * color.g)));
  float w2 = 0.6 + 0.4 * askrTriangle(uTime * 0.6 * (1.0 + 0.8 * level) + color.g);
  float branchAngle = 0.20944 * local * color.b * color.b * w2; // 12 degrees at a stem tip, strength 1
  vec3 branchAxis = normalize(cross(up, branchDir));
  pos = pivot + askrRotate(pos - pivot, branchAxis, branchAngle);
  nrm = askrRotate(nrm, branchAxis, branchAngle);

  // 3. main sway: a rotation about the base that grows with height
  float h = clamp(pos.y / max(uTreeHeight, 0.01), 0.0, 1.0);
  float swayAngle = 0.05236 * local * h * (0.75 + 0.25 * sin(6.2831853 * 0.25 * uTime)); // 3 degrees at the top
  vec3 swayAxis = normalize(cross(up, dir));
  pos = askrRotate(pos, swayAxis, swayAngle);
  nrm = askrRotate(nrm, swayAxis, swayAngle);
}
`;

/**
 * Make a shaded tree material bend with the wind. COLOR_0 is wind data, not colour, so the attributes are declared
 * here (vertexColors is off) and bound by three from the geometry's color / uv1 / uv2. A tree exported without wind
 * data has none of them: the attributes then read as zero and only the gentle whole-tree sway is left.
 */
export function patchWindMaterial(mat: THREE.MeshStandardMaterial, wind: WindUniforms): void {
  mat.onBeforeCompile = (shader) => {
    Object.assign(shader.uniforms, wind); // the same uniform objects as every other tree material
    shader.vertexShader = shader.vertexShader
      .replace(
        "#include <common>",
        `#include <common>\nattribute vec4 color;\nattribute vec2 uv1;\nattribute vec2 uv2;\n${WIND_GLSL}`,
      )
      .replace(
        "void main() {",
        `void main() {\n\tvec3 askrWindPos = position;\n\tvec3 askrWindNrm = normal;\n\taskrWind(askrWindPos, askrWindNrm);`,
      )
      .replace("#include <beginnormal_vertex>", "#include <beginnormal_vertex>\n\tobjectNormal = askrWindNrm;")
      .replace("#include <begin_vertex>", "#include <begin_vertex>\n\ttransformed = askrWindPos;");
  };
  // every tree material shares the same injected code, so one cache key lets them share the compiled program
  mat.customProgramCacheKey = () => "askr-wind";
  mat.needsUpdate = true;
}

/** Vertex shader of the channel-debug material: same wind, so the debug view moves with the shaded one. */
export const DEBUG_WIND_VERTEX = /* glsl */ `
attribute vec2 uv1;
attribute vec2 uv2;
varying vec4 vColor;
varying vec2 vUv;
${WIND_GLSL}
void main() {
  vColor = color;
  vUv = uv;
  vec3 askrWindPos = position;
  vec3 askrWindNrm = normal;
  askrWind(askrWindPos, askrWindNrm);
  gl_Position = projectionMatrix * modelViewMatrix * vec4(askrWindPos, 1.0);
}`;
