export type Song = {
  id: number;
  title: string;
  artist: string;
  album: string;
  cover: string;
  preview: string;
  link: string;
  genre: string | null;
  year: number;
  color: string;
  peaks: number[] | null;
  x: number;
  y: number;
  score?: number;
  in_catalog?: boolean;
};

/** Column-wise, as written by backend/pipeline/build.py. */
export type Catalog = {
  genres: { key: string; name: string; n: number; x: number; y: number }[];
  id: number[];
  x: number[];
  y: number[];
  title: string[];
  artist: string[];
  genre: number[];
  cover: string[];
};

export type Mode = "blend" | "journey";

/** What the listener asked for. This is what the URL encodes. */
export type Query =
  | { kind: "seeds"; ids: number[]; mode: Mode; diversity: number; anyLanguage: boolean }
  | { kind: "vibe"; text: string; diversity: number };

export type Result = {
  seeds: Song[];
  tracks: Song[];
  mode: Mode;
  vibe: { text: string; x: number; y: number } | null;
  /** The seeds' languages, and whether the playlist keeps to them. Null for songs without words. */
  language: { names: string[]; only: boolean } | null;
};

export type Levels = { bass: number; mid: number; treble: number };
