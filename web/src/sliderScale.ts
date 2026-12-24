// Where a value stands on its slider. Many ranges are far wider than their everyday values (0 to 500 children, usually
// 8), so on those the first half of the slider covers the small values and the end still reaches the limit. Pure.

export interface SliderSpec {
  kind: string;
  min: number | null;
  max: number | null;
  default?: unknown;
}

/** `toSlider`: value -> 0..1; `toValue`: 0..1 -> value, rounded to what the slider can show. */
export function sliderScale(spec: SliderSpec, step: number) {
  const lo = spec.min ?? 0;
  const hi = spec.max ?? 1;
  const span = hi - lo || 1;
  const usual = typeof spec.default === "number" ? (spec.default - lo) / span : typeof (spec.default as { value?: number } | null)?.value === "number" ? ((spec.default as { value: number }).value - lo) / span : 0;
  // the default sits near a third of the slider; ranges around zero stay even, so zero keeps its place
  const wide = lo >= 0 && span > 1.5;
  const power = !wide ? 1 : usual > 0 && usual < 1 ? Math.min(4, Math.max(1, Math.log(usual) / Math.log(0.35))) : span > 20 ? 3 : span > 5 ? 2 : 1;
  const round = (v: number) => {
    if (spec.kind === "int") return Math.round(v);
    const digits = Math.max(0, Math.ceil(-Math.log10(step)));
    // a power scale is finer near its start: keep three figures there
    const fine = power > 1 && v - lo > 0 ? Math.max(digits, 2 - Math.floor(Math.log10(v - lo))) : digits;
    return +v.toFixed(Math.min(fine, 5));
  };
  return {
    toSlider: (v: number) => Math.min(1, Math.max(0, (v - lo) / span)) ** (1 / power),
    toValue: (s: number) => Math.min(hi, Math.max(lo, round(lo + span * Math.min(1, Math.max(0, s)) ** power))),
  };
}
