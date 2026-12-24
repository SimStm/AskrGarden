// Leaf cutouts (treegen/cutout.py): the edits of one row of a material's `cutouts`, without React so the tests can import
// them. The server makes the triangles and finds outlines.
export type P2 = [number, number];

export interface CutRow {
  outline?: P2[];
  inner?: P2[];
  base?: P2;
  tip?: P2;
}

export interface CutAnswer {
  ok: boolean;
  reason?: "opaque" | "crossed" | "none";
  row?: CutRow;
  points?: P2[];
  triangles?: [number, number, number][];
  /** part of the mesh the picture fills, 0-1 */
  cover?: number | null;
  /** the material has a picture with a cut-out to outline */
  picture?: boolean;
}

export const BASE: P2 = [0.5, 0];
export const TIP: P2 = [0.5, 1];
export const MIN_CORNERS = 3;

const r4 = (v: number) => Math.round(Math.min(Math.max(v, 0), 1) * 1e4) / 1e4;
export const clean = (p: P2): P2 => [r4(p[0]), r4(p[1])];

/** `cutouts` with one region changed; an empty list when no region has one. */
export function setRow(all: unknown, region: number, count: number, row: CutRow | null): (CutRow | null)[] {
  const old = Array.isArray(all) ? (all as (CutRow | null)[]) : [];
  const next = Array.from({ length: count }, (_, i) => (i === region ? row : (old[i] ?? null)));
  return next.some((r) => r?.outline?.length) ? next : [];
}

/** All points in one list: the outline first, then the ones inside. */
export const pointsOf = (row: CutRow): P2[] => [...(row.outline ?? []), ...(row.inner ?? [])];

export function movePoint(row: CutRow, i: number, to: P2): CutRow {
  const n = row.outline?.length ?? 0;
  const swap = (list: P2[], k: number) => list.map((p, j) => (j === k ? clean(to) : p));
  return i < n ? { ...row, outline: swap(row.outline!, i) } : { ...row, inner: swap(row.inner!, i - n) };
}

export function removePoint(row: CutRow, i: number): CutRow {
  const n = row.outline?.length ?? 0;
  if (i >= n) return { ...row, inner: row.inner!.filter((_, j) => j !== i - n) };
  return n > MIN_CORNERS ? { ...row, outline: row.outline!.filter((_, j) => j !== i) } : row;
}

/** Edge of the outline nearest to a point: the corner it starts at and how far away it is. `aspect`: width over height. */
export function nearestEdge(outline: P2[], p: P2, aspect = 1): { i: number; off: number } {
  let best = { i: 0, off: Infinity };
  outline.forEach((a, i) => {
    const b = outline[(i + 1) % outline.length];
    const [dx, dy, wx, wy] = [(b[0] - a[0]) * aspect, b[1] - a[1], (p[0] - a[0]) * aspect, p[1] - a[1]];
    const f = Math.min(Math.max((wx * dx + wy * dy) / (dx * dx + dy * dy || 1), 0), 1);
    const off = Math.hypot(wx - dx * f, wy - dy * f);
    if (off < best.off) best = { i, off };
  });
  return best;
}

/** A new point: a corner when it is put on the outline (within `near`), else one inside. Its number comes back too. */
export function addPoint(row: CutRow, p: P2, near: number, aspect = 1): { row: CutRow; index: number } {
  const outline = row.outline ?? [];
  const { i, off } = nearestEdge(outline, p, aspect);
  if (off <= near) return { row: { ...row, outline: [...outline.slice(0, i + 1), clean(p), ...outline.slice(i + 1)] }, index: i + 1 };
  const inner = [...(row.inner ?? []), clean(p)];
  return { row: { ...row, inner }, index: outline.length + inner.length - 1 };
}
