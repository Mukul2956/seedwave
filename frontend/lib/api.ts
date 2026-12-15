import type { Mode, Query, Result, Song } from "./types";

const API = process.env.NEXT_PUBLIC_API_URL || (process.env.NODE_ENV === "production" ? "/api" : "http://localhost:8000/api");

/** The message is written for the listener and shown as is. */
export class ApiError extends Error {}

let onWaking: (waking: boolean) => void = () => {};
export const setWakingListener = (fn: typeof onWaking) => void (onWaking = fn);

const wait = (ms: number, signal?: AbortSignal | null) =>
  new Promise<void>((ok, no) => {
    const t = setTimeout(ok, ms);
    signal?.addEventListener("abort", () => (clearTimeout(t), no(signal.reason)), { once: true });
  });

/**
 * The host starts the API on demand. If it is slow to come up, requests fail or get a
 * non-JSON error page, so those are retried; real errors are not.
 */
async function call<T>(path: string, init: RequestInit & { patient?: boolean } = {}): Promise<T> {
  const { patient = true, ...rest } = init;
  for (let attempt = 0; ; attempt++) {
    let res: Response | null = null;
    try {
      res = await fetch(API + path, rest);
    } catch (e) {
      if (rest.signal?.aborted) throw e;
    }
    const json = res?.headers.get("content-type")?.includes("json") ? await res.json() : null;
    if (res?.ok && json) {
      onWaking(false);
      return json as T;
    }
    if (json) {
      throw new ApiError(typeof json.detail === "string" ? json.detail : "Something went wrong. Try another song.");
    }
    if (!patient || attempt >= 24) {
      onWaking(false);
      throw new ApiError("The music server isn't answering. Try again in a minute.");
    }
    onWaking(true);
    await wait(4000, rest.signal);
  }
}

const post = <T>(path: string, body: unknown, signal?: AbortSignal) =>
  call<T>(path, { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body), signal });

export const wake = () => call("/health").catch(() => {});

export const searchEverywhere = (q: string, signal: AbortSignal) =>
  call<Song[]>(`/search?q=${encodeURIComponent(q)}`, { signal, patient: false });

export async function run(q: Query, signal: AbortSignal): Promise<Result> {
  if (q.kind === "vibe") {
    const r = await post<{ text: string; x: number; y: number; tracks: Song[] }>(
      "/vibe", { text: q.text, diversity: q.diversity, ...q.thumbs }, signal);
    return { seeds: [], tracks: r.tracks, mode: "blend", vibe: { text: r.text, x: r.x, y: r.y }, language: null };
  }
  const mode: Mode = q.ids.length === 2 ? q.mode : "blend";
  const r = await post<Pick<Result, "seeds" | "tracks" | "language">>(
    "/playlist", { seeds: q.ids, diversity: q.diversity, mode, any_language: q.anyLanguage, ...q.thumbs }, signal);
  return { ...r, mode, vibe: null };
}

/** A search, because nothing free tells us which video is the song. */
export const youtubeUrl = (s: Song) =>
  `https://www.youtube.com/results?search_query=${encodeURIComponent(`${s.artist} ${s.title}`)}`;

export const coverUrl = (cover: string, px: number) => cover.replace(/\/\d+x\d+bb\.jpg$/, `/${px}x${px}bb.jpg`);
