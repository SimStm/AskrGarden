// Leaves keep their size at a distance. A cut-out texture seen small is read from a smaller copy of itself (a mip level),
// where thin leaves and needles have blurred below the cut and vanish. Here every level gets the factor that brings
// back the share of the picture that is leaf at full size; the shader multiplies the alpha by it before the cut.
import * as THREE from "three";

const LEVELS = 13; // up to 4096 px

/** Factor on the alpha of each mip level so that the share of it at or above `cut` stays that of level 0. */
export function coverageFactors(alpha: ArrayLike<number>, width: number, height: number, cut: number, levels = LEVELS): number[] {
  const out = [1];
  let from = Float32Array.from(alpha);
  let [w, h] = [width, height];
  let whole = 0;
  for (const a of from) if (a >= cut) whole++;
  const share = whole / from.length;
  while (out.length < levels) {
    if (share === 0 || share === 1 || w < 4 || h < 4) {
      out.push(out[out.length - 1]); // nothing left to measure
      continue;
    }
    const [nw, nh] = [w >> 1, h >> 1];
    const to = new Float32Array(nw * nh);
    const count = new Uint32Array(1025);
    for (let y = 0; y < nh; y++)
      for (let x = 0; x < nw; x++) {
        const i = 2 * y * w + 2 * x;
        const a = (from[i] + from[i + 1] + from[i + w] + from[i + w + 1]) / 4;
        to[y * nw + x] = a;
        count[Math.round(a * 1024)]++;
      }
    let bin = 1024;
    for (let kept = count[bin]; bin > 1 && kept < share * to.length; ) kept += count[--bin];
    const at = bin / 1024;
    out.push(Math.min(8, Math.max(1, cut / Math.max(at, 1e-3))));
    [from, w, h] = [to, nw, nh];
  }
  return out;
}

const known = new WeakMap<object, number[]>();

/** The factors of a texture's own alpha; all 1 when its picture cannot be read. */
export function textureCoverage(map: THREE.Texture | null, cut: number): number[] {
  const image = map?.image as (CanvasImageSource & { width: number; height: number }) | undefined;
  const flat = Array<number>(LEVELS).fill(1);
  if (!image?.width) return flat;
  const kept = known.get(image);
  if (kept) return kept;
  const canvas = document.createElement("canvas");
  [canvas.width, canvas.height] = [image.width, image.height];
  const g = canvas.getContext("2d", { willReadFrequently: true });
  if (!g) return flat;
  g.drawImage(image, 0, 0);
  const rgba = g.getImageData(0, 0, canvas.width, canvas.height).data;
  const alpha = new Float32Array(rgba.length / 4);
  for (let i = 0; i < alpha.length; i++) alpha[i] = rgba[4 * i + 3] / 255;
  const out = coverageFactors(alpha, canvas.width, canvas.height, cut);
  known.set(image, out);
  return out;
}

export const COVERAGE_GLSL = /* glsl */ `
uniform float askrCover[${LEVELS}];
float askrCoverage(vec2 uv, vec2 size, float bias) {
  vec2 dx = dFdx(uv) * size, dy = dFdy(uv) * size;
  float level = clamp(0.5 * log2(max(max(dot(dx, dx), dot(dy, dy)), 1e-8)) + bias, 0.0, ${(LEVELS - 1).toFixed(1)});
  int i = int(level);
  return mix(askrCover[i], askrCover[min(i + 1, ${LEVELS - 1})], fract(level));
}`;
