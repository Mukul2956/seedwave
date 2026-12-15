import "server-only";
import { readFile } from "node:fs/promises";
import { join } from "node:path";
import { coverUrl } from "./api";
import type { Catalog } from "./types";

/** What a shared link says about itself, in the text of the preview and on its picture. */
export type Share = { lead: string; lines: string[]; artist: string; covers: string[] };

type Params = { [key: string]: string | string[] | undefined };
type Found = { title: string; artist: string; cover: string };

let catalog: Promise<{ data: Catalog; row: Map<number, number> }> | undefined;

/** From the file the map uses, not the API: that may be asleep, and apps give up on a slow preview. */
function loadCatalog() {
  return (catalog ??= readFile(join(process.cwd(), "public/map.json"), "utf8").then((text) => {
    const data: Catalog = JSON.parse(text);
    return { data, row: new Map(data.id.map((id, i) => [id, i])) };
  }));
}

async function findSong(id: number): Promise<Found | null> {
  const { data, row } = await loadCatalog();
  const i = row.get(id);
  if (i != null) return { title: data.title[i], artist: data.artist[i], cover: data.cover[i] };
  try {
    const res = await fetch(`https://itunes.apple.com/lookup?id=${id}&country=IN`, { signal: AbortSignal.timeout(2500) });
    const x = (await res.json()).results[0];
    return x?.trackName ? { title: x.trackName, artist: x.artistName, cover: x.artworkUrl100 } : null;
  } catch {
    return null; // Apple is busy: the link gets the general preview
  }
}

const one = (v: string | string[] | undefined) => (Array.isArray(v) ? v[0] : v) ?? "";
/** "Tu Jaane Na (From "X")" is too long for a headline. */
const short = (title: string) => title.replace(/\s*[([].*$/, "") || title;
const clip = (s: string, n: number) => (s.length > n ? s.slice(0, n - 1).trimEnd() + "…" : s);

/** Null for the home page, or when a song can't be found. */
export async function describe(params: Params): Promise<Share | null> {
  const vibe = one(params.vibe).trim();
  if (vibe) return { lead: "10 songs that sound like", lines: [`“${clip(vibe, 80)}”`], artist: "", covers: [] };
  const ids = one(params.seed).split(",").map(Number).filter((n) => Number.isInteger(n) && n > 0).slice(0, 2);
  if (!ids.length) return null;
  const songs = await Promise.all(ids.map(findSong));
  if (!songs.every((s) => s != null)) return null;
  const journey = one(params.mode) === "journey";
  return {
    lead: songs.length < 2 ? "10 songs that sound like" : journey ? "A journey in 10 songs" : "10 songs based on",
    lines: songs.map((s, i) => (i ? (journey ? "to " : "+ ") : "") + clip(short(s.title), songs.length > 1 ? 34 : 60)),
    artist: songs.length > 1 ? "" : clip(songs[0].artist, 60),
    covers: songs.map((s) => coverUrl(s.cover, 600)),
  };
}

/** The same question, with only what the picture depends on, so that it can be cached. */
export function cardUrl(params: Params): string {
  const p = new URLSearchParams();
  for (const key of ["vibe", "seed", "mode"]) if (one(params[key])) p.set(key, one(params[key]).slice(0, 200));
  return p.size ? `/card?${p}` : "/card";
}
