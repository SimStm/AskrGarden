// Material factors are linear; pickers and swatches are sRGB.
export const toSrgb = (c: number) => (c <= 0.0031308 ? 12.92 * c : 1.055 * Math.pow(c, 1 / 2.4) - 0.055);
export const toLinear = (c: number) => (c <= 0.04045 ? c / 12.92 : Math.pow((c + 0.055) / 1.055, 2.4));

export function linearToHex(rgb: number[]): string {
  return (
    "#" +
    rgb
      .slice(0, 3)
      .map((c) => Math.round(Math.min(1, Math.max(0, toSrgb(c))) * 255).toString(16).padStart(2, "0"))
      .join("")
  );
}

export function hexToLinear(hex: string): number[] {
  return [1, 3, 5].map((i) => +toLinear(parseInt(hex.slice(i, i + 2), 16) / 255).toFixed(4));
}
