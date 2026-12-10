import type { Catalog } from "./types";

const norm = (s: string) =>
  s.normalize("NFKD").replace(/\p{M}/gu, "").toLowerCase().replace(/[^\p{L}\p{N}]+/gu, " ").trim();

/** The whole catalog, loaded up front so the map and search work before the API answers. */
export class Library {
  readonly row = new Map<number, number>();
  private hay: string[];

  constructor(readonly data: Catalog) {
    data.id.forEach((id, i) => this.row.set(id, i));
    this.hay = data.id.map((_, i) => ` ${norm(data.title[i])} | ${norm(data.artist[i])}`);
  }

  /** Every word must start a word in the title or artist. Title matches come first. */
  find(q: string, n: number): number[] {
    const words = norm(q).split(" ").filter(Boolean);
    if (!words.length) return [];
    const whole = words.join(" ");
    const hits: [row: number, rank: number][] = [];
    for (let i = 0; i < this.hay.length; i++) {
      const h = this.hay[i];
      if (!words.every((w) => h.includes(" " + w))) continue;
      hits.push([i, (h.startsWith(" " + whole) ? 0 : h.includes(" " + whole) ? 1 : 2) + h.length / 1000]);
    }
    return hits.sort((a, b) => a[1] - b[1]).slice(0, n).map((h) => h[0]);
  }

  random(): number {
    return this.data.id[Math.floor(Math.random() * this.data.id.length)];
  }
}

export async function loadLibrary(): Promise<Library> {
  const res = await fetch("/map.json");
  if (!res.ok) throw new Error("map.json missing");
  return new Library(await res.json());
}
