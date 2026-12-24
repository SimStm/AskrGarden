// Branches changed and drawn by hand: the rows of a generator's `edits` param (treegen/stem_edits.py), without React or
// three so the tests can import them.

export type Vec3 = [number, number, number];
export type ToolMode = "rules" | "stem" | "draw";

/** One stem of the built tree, as `/api/stems` lists it. */
export interface StemInfo {
  /** `trunk:0/boughs:3` */
  path: string;
  node: string;
  parent: number;
  level: number;
  /** place on the parent, 0-1 */
  at: number;
  /** x, y, z of every point, one after the other */
  points: number[];
  radii: number[];
  hidden?: boolean;
  drawn?: boolean;
}

export type Knot = [number, number, number, number];

export interface StemChange {
  stem: string;
  hide?: boolean;
  at?: number;
  turn?: number;
  tilt?: number;
  length?: number;
  radius?: number;
  bend?: Knot[];
}

export interface DrawnStem {
  draw: number;
  on: string;
  at?: number;
  from?: Vec3;
  points: Vec3[];
  radius?: number;
}

export type EditRow = StemChange | DrawnStem;

const DRAWN = 1_000_000;
const NEUTRAL: Record<string, number> = { turn: 0, tilt: 0, length: 1, radius: 1 };
const round = (v: number, d = 4) => Math.round(v * 10 ** d) / 10 ** d;

const isChange = (r: EditRow): r is StemChange => typeof (r as StemChange)?.stem === "string";
const drawnNumber = (path: string) => {
  const n = Number(path.slice(path.lastIndexOf(":") + 1));
  return n >= DRAWN ? n - DRAWN : null;
};

export const changeOf = (rows: EditRow[], path: string): StemChange => rows.filter(isChange).find((r) => r.stem === path) ?? { stem: path };

/** `rows` with some numbers of one stem set; numbers that change nothing are left out. */
export function setChange(rows: EditRow[], path: string, patch: Partial<StemChange>): EditRow[] {
  const next: Record<string, unknown> = { ...changeOf(rows, path), ...patch, stem: path };
  for (const [k, v] of Object.entries(next)) {
    if (v === undefined || (v === false && k !== "hide") || (k in NEUTRAL && v === NEUTRAL[k]) || (k === "bend" && !(v as Knot[]).length)) delete next[k];
  }
  const rest = rows.filter((r) => !isChange(r) || r.stem !== path);
  return Object.keys(next).length > 1 ? [...rest, next as unknown as StemChange] : rest;
}

/** Take a stem away: a drawn one goes with its changes, any other is hidden (so it can come back). */
export function removeStem(rows: EditRow[], path: string): EditRow[] {
  const drawn = drawnNumber(path);
  if (drawn === null) return setChange(rows, path, { hide: true });
  return rows.filter((r) => (isChange(r) ? r.stem !== path : r.draw !== drawn));
}

/** The place of a displacement curve: smooth through the knots, nothing at the base, held past the last knot. */
export function displaced(knots: Knot[] | undefined, t: number): Vec3 {
  const k = [...(knots ?? [])].filter((x) => x[0] > 1e-4 && x[0] <= 1).sort((a, b) => a[0] - b[0]);
  if (!k.length) return [0, 0, 0];
  const at = [0, ...k.map((x) => x[0])];
  const d: number[][] = [[0, 0, 0], ...k.map((x) => x.slice(1))];
  const n = at.length;
  const slope = d.map((_, i) => {
    if (i > 0 && i < n - 1) return d[i + 1].map((v, a) => (v - d[i - 1][a]) / (at[i + 1] - at[i - 1]));
    if (i === n - 1 && at[i] > 0.999) return d[i].map((v, a) => ((v - d[i - 1][a]) / (at[i] - at[i - 1])) * (n === 2 ? 1.5 : 1));
    return [0, 0, 0];
  });
  const x = Math.min(Math.max(t, 0), at[n - 1]);
  let i = 0;
  while (i < n - 2 && at[i + 1] <= x) i++;
  const span = at[i + 1] - at[i];
  const f = (x - at[i]) / span;
  return [0, 1, 2].map(
    (a) =>
      (2 * f ** 3 - 3 * f ** 2 + 1) * d[i][a] +
      (f ** 3 - 2 * f ** 2 + f) * span * slope[i][a] +
      (3 * f ** 2 - 2 * f ** 3) * d[i + 1][a] +
      (f ** 3 - f ** 2) * span * slope[i + 1][a],
  ) as Vec3;
}

/** Drag the point at `t` of a stem by `delta`: its own knot moves, or a new one is put there. */
export function moveKnot(knots: Knot[] | undefined, t: number, delta: Vec3): Knot[] {
  const all = knots ?? [];
  const own = all.find((k) => Math.abs(k[0] - t) < 1e-3);
  const from = own ? (own.slice(1) as Vec3) : displaced(all, t);
  const next: Knot = [round(t), ...(from.map((v, i) => round(v + delta[i])) as Vec3)];
  return [...all.filter((k) => k !== own), next].sort((a, b) => a[0] - b[0]);
}

/** Where the handles of a stem are: its knots, and a third, two thirds and the tip where there is none near. */
export function handlesOf(knots: Knot[] | undefined): number[] {
  const own = (knots ?? []).map((k) => k[0]);
  const free = [1 / 3, 2 / 3, 1].map((t) => round(t)).filter((t) => own.every((o) => Math.abs(o - t) > 0.12));
  return [...own, ...free].sort((a, b) => a - b);
}

const point = (s: StemInfo, i: number): Vec3 => [s.points[3 * i], s.points[3 * i + 1], s.points[3 * i + 2]];
const sub = (a: Vec3, b: Vec3): Vec3 => [a[0] - b[0], a[1] - b[1], a[2] - b[2]];
const len = (a: Vec3) => Math.hypot(...a);

/** Arc length of every point of a stem as a part of the whole, 0-1. */
export function partsOf(s: StemInfo): number[] {
  const arc = [0];
  for (let i = 1; i < s.radii.length; i++) arc.push(arc[i - 1] + len(sub(point(s, i), point(s, i - 1))));
  const whole = arc[arc.length - 1] || 1;
  return arc.map((v) => v / whole);
}

export function stemLength(s: StemInfo): number {
  let sum = 0;
  for (let i = 1; i < s.radii.length; i++) sum += len(sub(point(s, i), point(s, i - 1)));
  return sum;
}

/** Position and radius at `t`. */
export function placeOn(s: StemInfo, t: number, parts = partsOf(s)): { at: Vec3; radius: number } {
  let i = 0;
  while (i < parts.length - 2 && parts[i + 1] < t) i++;
  const span = parts[i + 1] - parts[i];
  const f = span > 0 ? Math.min(Math.max((t - parts[i]) / span, 0), 1) : 0;
  const a = point(s, i);
  const b = point(s, i + 1);
  return { at: [0, 1, 2].map((k) => a[k] + (b[k] - a[k]) * f) as Vec3, radius: s.radii[i] + (s.radii[i + 1] - s.radii[i]) * f };
}

/** The stem whose bark holds a point (what a ray hit), and where along it. */
export function stemAt(stems: StemInfo[], p: Vec3): { index: number; t: number } | null {
  let best: { index: number; t: number; off: number } | null = null;
  stems.forEach((s, index) => {
    if (s.hidden) return;
    let parts: number[] | null = null;
    for (let i = 1; i < s.radii.length; i++) {
      const a = point(s, i - 1);
      const d = sub(point(s, i), a);
      const l2 = d[0] ** 2 + d[1] ** 2 + d[2] ** 2;
      const w = sub(p, a);
      const f = l2 > 0 ? Math.min(Math.max((w[0] * d[0] + w[1] * d[1] + w[2] * d[2]) / l2, 0), 1) : 0;
      const away = len([w[0] - d[0] * f, w[1] - d[1] * f, w[2] - d[2] * f]);
      const r = s.radii[i - 1] + (s.radii[i] - s.radii[i - 1]) * f;
      const off = Math.abs(away - r) / Math.max(r, 0.004); // in radii: a twig on a trunk wins where it sits
      if (!best || off < best.off) {
        parts ??= partsOf(s);
        best = { index, t: parts[i - 1] + (parts[i] - parts[i - 1]) * f, off };
      }
    }
  });
  return best && { index: (best as { index: number }).index, t: (best as { t: number }).t };
}

/** Fewer points on a hand-drawn line: what is closer than `tolerance` to the straight line between its neighbours goes. */
export function simplify(points: Vec3[], tolerance: number): Vec3[] {
  if (points.length < 3) return points;
  const a = points[0];
  const d = sub(points[points.length - 1], a);
  const l = len(d);
  let far = 0;
  let at = 0;
  for (let i = 1; i < points.length - 1; i++) {
    const w = sub(points[i], a);
    const c: Vec3 = [w[1] * d[2] - w[2] * d[1], w[2] * d[0] - w[0] * d[2], w[0] * d[1] - w[1] * d[0]];
    const off = l > 1e-9 ? len(c) / l : len(w);
    if (off > far) [far, at] = [off, i];
  }
  if (far <= tolerance) return [a, points[points.length - 1]];
  return [...simplify(points.slice(0, at + 1), tolerance).slice(0, -1), ...simplify(points.slice(at), tolerance)];
}

/** Which generator a branch drawn on `parent` belongs to: the chosen node, or the one that already grows most there. */
export function ownerOf(stems: StemInfo[], parent: number, generators: { id: string; type: string }[], chosen?: string): string | null {
  const branches = generators.filter((g) => g.type !== "trunk");
  const from = stems[parent]?.node;
  const count = new Map<string, number>();
  for (const s of stems) if (s.parent >= 0 && stems[s.parent].node === from && s.node !== from) count.set(s.node, (count.get(s.node) ?? 0) + 1);
  if (chosen && branches.some((g) => g.id === chosen) && (count.has(chosen) || chosen === from)) return chosen; // it grows from there
  const known = [...count].filter(([id]) => branches.some((g) => g.id === id)).sort((a, b) => b[1] - a[1])[0];
  if (known) return known[0];
  return generators.find((g) => g.id === from)?.id ?? branches[0]?.id ?? null;
}

/** A new row for a line drawn from a place on a stem; `line` holds world points, the first one on the stem. */
export function drawnRow(rows: EditRow[], on: string, at: number, line: Vec3[]): DrawnStem | null {
  const start = line[0];
  const reach = Math.max(...line.map((p) => len(sub(p, start))));
  if (!(reach > 0)) return null;
  const path = simplify(line, reach * 0.015).slice(1);
  const used = rows.filter((r): r is DrawnStem => !isChange(r)).map((r) => r.draw);
  return { draw: Math.max(-1, ...used) + 1, on, at: round(at), points: path.map((p) => sub(p, start).map((v) => round(v, 3)) as Vec3) };
}

export const drawnPath = (on: string, node: string, row: DrawnStem) => `${on ? `${on}/` : ""}${node}:${DRAWN + row.draw}`;

/** "Galhos 4" out of a path: the number people count from 1, and whether it was drawn. */
export function stemName(path: string): { node: string; number: number; drawn: boolean } {
  const last = path.slice(path.lastIndexOf("/") + 1);
  const cut = last.lastIndexOf(":");
  const n = Number(last.slice(cut + 1));
  return { node: last.slice(0, cut), number: (n >= DRAWN ? n - DRAWN : n) + 1, drawn: n >= DRAWN };
}
