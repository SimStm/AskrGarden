// Light of the three.js preview: how the tree materials answer to it (light through the leaves, occlusion inside the
// crown, smooth leaf edges), the shadow that follows the wind, the image light made from the app's own sky and the
// ground with its contact shadow and 1 m grid. Written for this editor from the general ideas; the mesh itself is never changed.
import * as THREE from "three";
import { COVERAGE_GLSL, textureCoverage } from "./leafCoverage";
import type { FileLight } from "../types";
import { WIND_GLSL, type WindUniforms } from "./viewportWind";

/** Share of the sunlight that leaves of the library (translucency 0.35) let through to the side away from the sun; other
 *  materials follow their own translucency. */
const LEAF_THROUGH = 0.85;
const leafThrough = (mat: THREE.Material) =>
  LEAF_THROUGH * Math.min((mat.userData.treegen?.translucency_factor ?? 0.35) / 0.35, 1.5);
/** The same for a material with its own map of that light, whose colour is what comes out on the far side. */
const MAP_THROUGH = 0.35;

/** Share of the reflected surroundings that reaches a leaf: its neighbours hide most of the sky and ground from it, and
 *  without this glossy leaves seen from the side turn grey. The second number is a reflection that is the same from
 *  every side and for every gloss. */
export const LEAF_MIRROR: [number, number] = [0.25, 0];
/** The leaves of an imported file. */
export const FILE_MIRROR: [number, number] = [0, 0.2];

/** The alpha of a leaf is read from a sharper copy of its picture than the colour, so needles stay needles when small. */
const LEAF_SHARPER = "-1.0";

const WIND_ATTRIBUTES = "attribute vec4 color;\nattribute vec2 uv1;\nattribute vec2 uv2;\n";

/**
 * Tree material: bends with the wind, darkens the ambient light by the occlusion baked in COLOR_0.a and, when it is a
 * cut-out (leaves), lets sunlight through and gets smooth edges from the multisampled canvas. COLOR_0 is wind data,
 * not colour, so the attributes are declared here (vertexColors is off) and bound by three from the geometry. A mesh
 * without them reads WebGL's default (0, 0, 0, 1): no flutter, no occlusion, only the gentle whole-tree sway.
 */
export function patchTreeMaterial(mat: THREE.MeshStandardMaterial, wind: WindUniforms, mirror: { value: THREE.Vector2 }): void {
  const leaf = mat.alphaTest > 0;
  const cover = { value: leaf ? textureCoverage(mat.map, mat.alphaTest) : [] };
  const own = leaf ? ((mat.userData.askrThroughMap as THREE.Texture | undefined) ?? null) : null;
  const through = { value: own ? MAP_THROUGH * 2 * mat.userData.treegen.translucency_factor : leafThrough(mat) };
  mat.alphaToCoverage = leaf;
  mat.userData.askrCover = cover;
  mat.userData.askrThrough = through;
  mat.onBeforeCompile = (shader) => {
    if (leaf) Object.assign(shader.uniforms, { askrCover: cover, askrThrough: through, askrThroughMap: { value: own }, askrMirror: mirror });
    Object.assign(shader.uniforms, wind); // the same uniform objects as every other tree material
    shader.vertexShader = shader.vertexShader
      .replace("#include <common>", `#include <common>\n${WIND_ATTRIBUTES}varying float vAskrAo;\n${WIND_GLSL}`)
      .replace(
        "void main() {",
        `void main() {\n\tvec3 askrWindPos = position;\n\tvec3 askrWindNrm = normal;\n\taskrWind(askrWindPos, askrWindNrm);\n\tvAskrAo = color.a;`,
      )
      .replace("#include <beginnormal_vertex>", "#include <beginnormal_vertex>\n\tobjectNormal = askrWindNrm;")
      .replace("#include <begin_vertex>", "#include <begin_vertex>\n\ttransformed = askrWindPos;");
    let frag = shader.fragmentShader
      .replace("#include <common>", `#include <common>\nvarying float vAskrAo;\n${leaf ? "uniform vec2 askrMirror;" : ""}`)
      .replace(
        "#include <aomap_fragment>",
        `#include <aomap_fragment>
	reflectedLight.indirectDiffuse *= vAskrAo;
	${leaf ? "reflectedLight.indirectSpecular = reflectedLight.indirectSpecular * askrMirror.x + radiance * askrMirror.y;" : ""}
	reflectedLight.indirectSpecular *= vAskrAo;`,
      );
    if (leaf) {
      frag = frag
        .replace("#include <alphatest_pars_fragment>", `#include <alphatest_pars_fragment>\n${COVERAGE_GLSL}`)
        // the cut keeps its size: the soft edge is centred on the threshold and one pixel wide, never so
        // wide that the air between two needles counts as leaf
        .replace(
          "#include <alphatest_fragment>",
          `#ifdef USE_MAP
	diffuseColor.a = opacity * texture2D(map, vMapUv, ${LEAF_SHARPER}).a
		* askrCoverage(vMapUv, vec2(textureSize(map, 0)), ${LEAF_SHARPER});
	#endif
	float askrEdge = clamp(fwidth(diffuseColor.a), 0.001, 2.0 * min(alphaTest, 1.0 - alphaTest));
	diffuseColor.a = clamp((diffuseColor.a - alphaTest) / askrEdge + 0.5, 0.0, 1.0);
	if (diffuseColor.a == 0.0) discard;`,
        )
        .replace(
          "#include <lights_physical_pars_fragment>",
          `#include <lights_physical_pars_fragment>
uniform float askrThrough;
${own ? "uniform sampler2D askrThroughMap;" : ""}
void askrLeafLight(const in IncidentLight directLight, const in vec3 geometryPosition, const in vec3 geometryNormal,
  const in vec3 geometryViewDir, const in vec3 geometryClearcoatNormal, const in PhysicalMaterial material, inout ReflectedLight reflectedLight) {
  RE_Direct_Physical(directLight, geometryPosition, geometryNormal, geometryViewDir, geometryClearcoatNormal, material, reflectedLight);
  // light that enters on the far side leaves spread out, stronger when one looks towards the sun and in the colour of
  // the material's own map, or greener than the leaf without one
  float behind = saturate(-dot(geometryNormal, directLight.direction));
  float towards = pow(saturate(-dot(geometryViewDir, directLight.direction)), 3.0);
  vec3 through = ${own ? "texture2D(askrThroughMap, vMapUv).rgb" : "material.diffuseContribution * mix(vec3(1.0), vec3(1.15, 1.25, 0.55), 0.7)"};
  reflectedLight.directDiffuse += directLight.color * through * (RECIPROCAL_PI * askrThrough * (behind * 0.7 + towards * 0.6));
}
#undef RE_Direct
#define RE_Direct askrLeafLight`,
        );
    }
    shader.fragmentShader = frag;
  };
  // materials of one kind share the same injected code, so one cache key lets them share the compiled program
  mat.customProgramCacheKey = () => (own ? "askr-leaf-map" : leaf ? "askr-leaf" : "askr-bark");
  mat.needsUpdate = true;
}

/** Depth material of the shadow map with the same wind and the same leaf size, so the shadow is that of the tree. */
export function treeDepthMaterial(wind: WindUniforms, of: THREE.MeshStandardMaterial): THREE.MeshDepthMaterial {
  const mat = new THREE.MeshDepthMaterial();
  const leaf = of.alphaTest > 0 && !!of.map;
  const cover = { value: leaf ? textureCoverage(of.map, of.alphaTest) : [] };
  mat.onBeforeCompile = (shader) => {
    Object.assign(shader.uniforms, wind);
    if (leaf) {
      // three cuts the shadow of a softened edge at 0.5: too much for a material whose own cut is lower
      Object.assign(shader.uniforms, { askrCover: cover, askrCut: { value: of.alphaTest } });
      shader.fragmentShader = shader.fragmentShader
        .replace("#include <alphatest_pars_fragment>", `#include <alphatest_pars_fragment>\nuniform float askrCut;\n${COVERAGE_GLSL}`)
        .replace(
          "#include <alphatest_fragment>",
          `#ifdef USE_MAP
	diffuseColor.a *= askrCoverage(vMapUv, vec2(textureSize(map, 0)), 0.0);
	#endif
	if (diffuseColor.a < askrCut) discard;`,
        );
    }
    shader.vertexShader = shader.vertexShader
      .replace("#include <common>", `#include <common>\n${WIND_ATTRIBUTES}${WIND_GLSL}`)
      .replace(
        "#include <begin_vertex>",
        "#include <begin_vertex>\n\tvec3 askrWindNrm = normal;\n\taskrWind(transformed, askrWindNrm);",
      );
  };
  mat.customProgramCacheKey = () => (leaf ? "askr-leaf-depth" : "askr-depth");
  return mat;
}

/** Colours around the tree, in linear light. */
export interface SkyColours {
  zenith: THREE.Color;
  horizon: THREE.Color;
  /** the ground near the horizon and under the tree */
  far: THREE.Color;
  near: THREE.Color;
}

const OUR_SKY: SkyColours = {
  zenith: new THREE.Color(0.66, 0.76, 0.9),
  horizon: new THREE.Color(0.95, 0.92, 0.84),
  far: new THREE.Color(0.62, 0.56, 0.43),
  near: new THREE.Color(0.42, 0.38, 0.28),
};

/** Light of an imported file on our scale: factors on its sun and on its sky. */
export const FILE_EXPOSURE = 1.4;
export const FILE_AMBIENT = 0.8;

export function skyOf(light: FileLight): SkyColours {
  const colour = (c: [number, number, number]) => new THREE.Color().setRGB(...c, THREE.SRGBColorSpace);
  const ground = colour(light.ground);
  return { zenith: colour(light.sky), horizon: colour(light.horizon), far: ground, near: ground };
}

/** Image light of the scene look: the colours of the sky and of the lit ground around the tree. */
export function makeSkyLight(renderer: THREE.WebGLRenderer, sky: SkyColours = OUR_SKY): THREE.Texture {
  const material = new THREE.ShaderMaterial({
    uniforms: { uZenith: { value: sky.zenith }, uHorizon: { value: sky.horizon }, uFar: { value: sky.far }, uNear: { value: sky.near } },
    side: THREE.BackSide,
    depthWrite: false,
    toneMapped: false,
    vertexShader: "varying vec3 vDir; void main() { vDir = position; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }",
    fragmentShader: /* glsl */ `
      uniform vec3 uZenith, uHorizon, uFar, uNear;
      varying vec3 vDir;
      void main() {
        float h = normalize(vDir).y;
        vec3 sky = mix(uHorizon, uZenith, smoothstep(0.0, 0.7, h));
        vec3 ground = mix(uFar, uNear, smoothstep(0.0, 0.8, -h));
        gl_FragColor = vec4(mix(ground, sky, smoothstep(-0.03, 0.03, h)), 1.0);
      }`,
  });
  const dome = new THREE.Mesh(new THREE.SphereGeometry(10, 32, 24), material);
  const scene = new THREE.Scene().add(dome);
  const pmrem = new THREE.PMREMGenerator(renderer);
  const texture = pmrem.fromScene(scene).texture;
  pmrem.dispose();
  dome.geometry.dispose();
  material.dispose();
  return texture;
}

/** Share of a pixel covered by the lines of a square grid with this step (p and px = pixel size, in metres). */
const GRID_GLSL = /* glsl */ `
float askrLines(vec2 p, vec2 px, float step) {
  vec2 d = abs(fract(p / step - 0.5) - 0.5) * step;
  vec2 line = 1.0 - smoothstep(px * 0.1, px * 1.0, d);
  line = mix(line, 1.1 * px / step, smoothstep(0.25, 0.6, px / step)); // too small to draw: its average instead
  return clamp(max(line.x, line.y), 0.0, 1.0) * (1.0 - smoothstep(0.5, 1.5, max(px.x, px.y) / step));
}`;

export interface GroundUniforms {
  /** centre x, centre z, crown radius, trunk radius (metres) */
  uAskrTree: { value: THREE.Vector4 };
  /** 0 = off */
  uAskrContact: { value: number };
  /** opacity of the 1 m grid, 0 = off */
  uAskrGrid: { value: number };
}

/**
 * Ground of the scene look: a soft darkening under the crown and around the foot of the trunk, and a 1 m grid (a
 * darker line every 5 m). The grid is computed per pixel, so a line never gets thinner than a pixel, fades instead of
 * flickering far away and costs a fraction of thousands of line segments.
 */
export function patchGround(mat: THREE.MeshStandardMaterial): GroundUniforms {
  const uniforms: GroundUniforms = {
    uAskrTree: { value: new THREE.Vector4(0, 0, 1, 0.1) },
    uAskrContact: { value: 0 },
    uAskrGrid: { value: 0 },
  };
  mat.onBeforeCompile = (shader) => {
    Object.assign(shader.uniforms, uniforms);
    shader.vertexShader = shader.vertexShader
      .replace("#include <common>", "#include <common>\nvarying vec2 vAskrGround;")
      .replace("#include <begin_vertex>", "#include <begin_vertex>\n\tvAskrGround = (modelMatrix * vec4(position, 1.0)).xz;");
    shader.fragmentShader = shader.fragmentShader
      .replace("#include <common>", "#include <common>\nvarying vec2 vAskrGround;\nuniform vec4 uAskrTree;\nuniform float uAskrContact;\nuniform float uAskrGrid;\n" + GRID_GLSL)
      .replace(
        "#include <aomap_fragment>",
        `#include <aomap_fragment>
	float askrCrown = length(vAskrGround - uAskrTree.xy) / uAskrTree.z;
	float askrFoot = length(vAskrGround) / uAskrTree.w;
	float askrOpen = (1.0 - 0.45 * exp(-1.6 * askrCrown * askrCrown)) * (1.0 - 0.6 * exp(-0.35 * askrFoot * askrFoot));
	askrOpen = mix(1.0, askrOpen, uAskrContact);
	reflectedLight.indirectDiffuse *= askrOpen;
	reflectedLight.directDiffuse *= mix(1.0, askrOpen, 0.35);`,
      )
      .replace(
        "#include <fog_fragment>",
        `if (uAskrGrid > 0.0) {
		vec2 askrPx = fwidth(vAskrGround);
		gl_FragColor.rgb = mix(gl_FragColor.rgb, vec3(0.50, 0.46, 0.37), uAskrGrid * askrLines(vAskrGround, askrPx, 1.0));
		gl_FragColor.rgb = mix(gl_FragColor.rgb, vec3(0.37, 0.34, 0.26), uAskrGrid * askrLines(vAskrGround, askrPx, 5.0));
	}
	#include <fog_fragment>`,
      );
  };
  mat.customProgramCacheKey = () => "askr-ground";
  return uniforms;
}
