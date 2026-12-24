// The LOD chain of the tree output as rows: detail, and the size on screen each LOD is used down to. Pure.
// `suggestedSizes` is the twin of treegen/api.py `suggested_screen_sizes`.
export const MAX_LODS = 8;
const round4 = (v: number) => Math.round(v * 1e4) / 1e4;

export function suggestedSizes(n: number, impostor: boolean): number[] {
  if (impostor) {
    const ratio = Math.max(0.45, 0.24 ** (1 / Math.max(n - 1, 1)));
    return [...Array.from({ length: n - 1 }, (_, k) => round4(0.5 * ratio ** k)), 0.12];
  }
  const sizes = Array.from({ length: n }, (_, k) => round4(0.5 * 0.45 ** k));
  sizes[n - 1] = 0.02;
  if (n > 1) sizes[n - 1] = Math.min(sizes[n - 1], sizes[n - 2] * 0.6);
  return sizes;
}

/** `sizes` empty = the suggested ones */
export interface Chain {
  lods: number[];
  sizes: number[];
}

/** One more LOD at the end, with half the detail of the last. */
export function addLod({ lods, sizes }: Chain): Chain {
  if (lods.length >= MAX_LODS) return { lods, sizes };
  const last = lods[lods.length - 1] ?? 1;
  const end = sizes[sizes.length - 1];
  return { lods: [...lods, Math.max(round4(last * 0.5), 0.01)], sizes: sizes.length ? [...sizes, round4(end * 0.5)] : [] };
}

export function removeLod({ lods, sizes }: Chain, i: number): Chain {
  if (lods.length < 2) return { lods, sizes };
  return { lods: lods.filter((_, k) => k !== i), sizes: sizes.filter((_, k) => k !== i) };
}

/** A detail stays between its neighbours: a farther LOD never has more. */
export function setDetail({ lods, sizes }: Chain, i: number, v: number): Chain {
  const hi = i > 0 ? lods[i - 1] : 1;
  const lo = i < lods.length - 1 ? lods[i + 1] : 0.01;
  return { lods: lods.map((x, k) => (k === i ? Math.min(Math.max(v, lo), hi) : x)), sizes };
}

/** Setting one size makes the whole list the project's own; `shown` = what the table shows now. */
export function setSize({ lods }: Chain, shown: number[], i: number, v: number): Chain {
  const hi = i > 0 ? shown[i - 1] : 1;
  const lo = i < shown.length - 1 ? shown[i + 1] : 0;
  return { lods, sizes: shown.map((x, k) => (k === i ? Math.min(Math.max(v, lo), hi) : x)) };
}
