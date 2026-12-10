/** OKLCH to sRGB, each channel 0-1. */
export function oklch(l: number, c: number, hDeg: number): [number, number, number] {
  const h = (hDeg * Math.PI) / 180;
  const a = c * Math.cos(h);
  const b = c * Math.sin(h);
  const L = (l + 0.3963377774 * a + 0.2158037573 * b) ** 3;
  const M = (l - 0.1055613458 * a - 0.0638541728 * b) ** 3;
  const S = (l - 0.0894841775 * a - 1.291485548 * b) ** 3;
  const gamma = (v: number) => {
    const x = Math.min(1, Math.max(0, v));
    return x <= 0.0031308 ? 12.92 * x : 1.055 * x ** (1 / 2.4) - 0.055;
  };
  return [
    gamma(4.0767416621 * L - 3.3077115913 * M + 0.2309699292 * S),
    gamma(-1.2684380046 * L + 2.6097574011 * M - 0.3413193965 * S),
    gamma(-0.0041960863 * L - 0.7034186147 * M + 1.707614701 * S),
  ];
}

/**
 * Colour is a smooth field over the map, not a key: forty genre colours would be
 * unreadable, and songs that sit together sound alike, so they look alike too.
 */
export function colorAt(x: number, y: number): [number, number, number] {
  const r = Math.min(1, Math.hypot(x, y));
  const hue = (Math.atan2(y, x) * 180) / Math.PI + 40 + r * 40;
  return oklch(0.8 - 0.06 * r, 0.05 + 0.13 * Math.min(1, r * 1.5), hue);
}

export const css = (rgb: number[]) => `rgb(${rgb.map((v) => Math.round(v * 255)).join(" ")})`;
