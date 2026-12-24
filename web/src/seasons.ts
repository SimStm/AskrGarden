// Leaves by season (treegen/seasons.py): the rows of `pbr_material.seasons` and the season the tree is built in. Pure.
export const SEASONS = ["spring", "summer", "autumn", "winter"] as const;
export type Season = (typeof SEASONS)[number];
export interface SeasonRow {
  color?: number[];
  amount?: number;
  keep?: number;
  base_color?: { path: string } | null;
  opacity?: { path: string };
  normal?: { path: string };
  translucency?: { path: string };
}
export type SeasonRows = Partial<Record<Season, SeasonRow>>;

/** the amount the server uses when a row has a colour and no amount */
export const AMOUNT = 0.8;

/** A temperate tree: fresh green in spring, orange and half fallen in autumn, bare in winter. Linear colours. */
export const SUGGESTED: SeasonRows = {
  spring: { color: [0.2, 0.42, 0.05], amount: 0.6 },
  autumn: { color: [0.55, 0.16, 0.015], amount: 0.85, keep: 0.75 },
  winter: { keep: 0 },
};

export const rowsOf = (value: unknown): SeasonRows => (value && typeof value === "object" && !Array.isArray(value) ? (value as SeasonRows) : {});

/** The rows with one of them changed; what says nothing is not kept. */
export function patchRow(value: unknown, season: Season, patch: Partial<SeasonRow>): SeasonRows {
  const row: SeasonRow = { ...rowsOf(value)[season], ...patch };
  if (!row.color) {
    delete row.color;
    delete row.amount;
  }
  if (row.keep === undefined || row.keep >= 1) delete row.keep;
  // the other pictures belong to the leaf picture they came with
  if ("base_color" in patch) for (const k of ["opacity", "normal", "translucency"] as const) delete row[k];
  if (!row.base_color?.path) delete row.base_color;
  const out: SeasonRows = {};
  for (const s of SEASONS) {
    const r = s === season ? row : rowsOf(value)[s];
    if (r && Object.keys(r).length) out[s] = r;
  }
  return out;
}

export const hasSeasons = (value: unknown): boolean => SEASONS.some((s) => Object.keys(rowsOf(value)[s] ?? {}).length > 0);
