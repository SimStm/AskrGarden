// The wind of the preview as plain numbers: the conditions of the wind workspace, the gust curve it draws (the same
// formula as the vertex shader in viewportWind.ts and engine/unity/Shaders/AskrWind.hlsl) and the starting points the
// wind helper suggests for a kind of tree. No three.js here, so it is tested on its own.

/** The wind numbers of a tree: params of `tree_output`, group "wind" (treegen/nodes/output.py). */
export interface WindProfile {
  /** degrees at the top of the tree, at wind strength 1 */
  wind_sway: number;
  /** swings per second */
  wind_sway_speed: number;
  /** degrees at the tip of a branch */
  wind_branch: number;
  wind_branch_speed: number;
  /** 0..1 */
  wind_independence: number;
  /** metres */
  wind_flutter: number;
  wind_flutter_speed: number;
  /** metres */
  wind_twist: number;
}

export const DEFAULT_WIND: WindProfile = {
  wind_sway: 3,
  wind_sway_speed: 0.25,
  wind_branch: 12,
  wind_branch_speed: 0.6,
  wind_independence: 0.35,
  wind_flutter: 0.03,
  wind_flutter_speed: 2.5,
  wind_twist: 0,
};

/** The profile of a tree, with the default where a project does not say. */
export function windProfile(params: Record<string, unknown> | undefined): WindProfile {
  const out = { ...DEFAULT_WIND };
  for (const k of Object.keys(out) as (keyof WindProfile)[]) {
    const v = params?.[k];
    if (typeof v === "number" && isFinite(v)) out[k] = v;
  }
  return out;
}

/** Wind strength (0..1) and gust amount (0..1) of each ready condition. */
export const CONDITIONS = {
  calm: { windStrength: 0.06, windGust: 0.2 },
  breeze: { windStrength: 0.25, windGust: 0.5 },
  strong: { windStrength: 0.6, windGust: 0.6 },
  storm: { windStrength: 1, windGust: 0.75 },
} as const;
export type Condition = keyof typeof CONDITIONS;

export function conditionOf(strength: number, gust: number): Condition | null {
  for (const [k, c] of Object.entries(CONDITIONS)) {
    if (Math.abs(c.windStrength - strength) < 0.005 && Math.abs(c.windGust - gust) < 0.005) return k as Condition;
  }
  return null;
}

/** The wind that reaches the tree at a moment: `strength` with its gusts. */
export function windAt(time: number, strength: number, gustAmount: number): number {
  const gust = 0.5 + 0.5 * (0.6 * Math.sin(-time * 0.94) + 0.4 * Math.sin(-time * 1.12 + 1.3));
  return strength * (1 + (2 * gust - 1) * gustAmount);
}

export const TREE_KINDS = ["stiff", "medium", "supple", "palm", "grass"] as const;
export type TreeKind = (typeof TREE_KINDS)[number];

/** kind -> [sway, branch, independence, flutter, twist, speed factor] for a tree of middle size */
const KINDS: Record<TreeKind, [number, number, number, number, number, number]> = {
  stiff: [1.2, 5, 0.3, 0.015, 0.004, 1.25],
  medium: [3, 12, 0.35, 0.03, 0.01, 1],
  supple: [6, 24, 0.55, 0.045, 0.02, 0.8],
  palm: [7, 16, 0.25, 0.03, 0.03, 0.9],
  grass: [22, 20, 0.5, 0.01, 0.004, 1.1],
};

/**
 * A starting point for a tree of this kind and height. A stem swings like a pendulum standing on its foot: the taller
 * it is, the slower (about one over the square root of the height), and its thin parts go faster than the whole.
 */
export function suggestWind(kind: TreeKind, height: number): WindProfile {
  const [sway, branch, independence, flutter, twist, pace] = KINDS[kind];
  const h = Math.min(Math.max(height, 0.2), 80);
  const speed = Math.min(Math.max((0.95 / Math.sqrt(h)) * pace, 0.08), 1.6);
  const leaf = Math.min(1.4, Math.max(0.25, Math.sqrt(h / 10))); // small plants have small leaves
  const r = (v: number, d: number) => +v.toFixed(d);
  return {
    wind_sway: r(sway, 1),
    wind_sway_speed: r(speed, 2),
    wind_branch: r(branch, 1),
    wind_branch_speed: r(Math.min(speed * 2.4, 2.5), 2),
    wind_independence: independence,
    wind_flutter: r(flutter * leaf, 3),
    wind_flutter_speed: r(2.5 * Math.sqrt(pace), 1),
    wind_twist: r(twist * leaf, 3),
  };
}
