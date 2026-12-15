"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { ApiError, coverUrl, run, setWakingListener, wake, youtubeUrl } from "@/lib/api";
import { loadLibrary, type Library } from "@/lib/library";
import { Player } from "@/lib/player";
import { Sea } from "@/lib/sea";
import type { Query, Result, Song, Thumbs } from "@/lib/types";
import { Next, Out, Pause, Play, Prev, YouTube } from "./icons";
import Playlist from "./Playlist";
import SearchBox from "./SearchBox";
import Volume from "./Volume";
import Waveform from "./Waveform";
import Wordmark from "./Wordmark";

const VIBES = ["dark drift phonk with heavy cowbell", "sad piano on a rainy night", "upbeat bollywood dance", "8-bit video game music"];
const DEFAULT_DIVERSITY = 0.3;
const UNRATED: Thumbs = { liked: [], disliked: [], keep: [] };
const FRESH = { diversity: DEFAULT_DIVERSITY, thumbs: UNRATED };

function readUrl(): Query | null {
  const p = new URLSearchParams(location.search);
  const diversity = Math.min(0.8, Math.max(0, Number(p.get("variety") ?? DEFAULT_DIVERSITY) || 0));
  const list = (key: string, max: number) =>
    (p.get(key) ?? "").split(",").map(Number).filter((n) => Number.isInteger(n) && n > 0).slice(0, max);
  const thumbs = { liked: list("up", 30), disliked: list("down", 200), keep: list("list", 30) };
  const vibe = p.get("vibe")?.slice(0, 200);
  if (vibe) return { kind: "vibe", text: vibe, diversity, thumbs };
  const ids = list("seed", 2);
  if (!ids.length) return null;
  return { kind: "seeds", ids, thumbs, mode: p.get("mode") === "journey" ? "journey" : "blend", diversity, anyLanguage: p.has("any") };
}

function toUrl(q: Query | null): string {
  if (!q) return "/";
  const p = new URLSearchParams();
  if (q.kind === "vibe") p.set("vibe", q.text);
  else {
    p.set("seed", q.ids.join(","));
    if (q.mode === "journey") p.set("mode", "journey");
    if (q.anyLanguage) p.set("any", "language");
  }
  if (q.diversity !== DEFAULT_DIVERSITY) p.set("variety", String(q.diversity));
  const { liked, disliked, keep } = q.thumbs;
  if (liked.length) p.set("up", liked.join());
  if (disliked.length) p.set("down", disliked.join());
  // Thumbs shape a list step by step, so the link carries the songs it ended up with.
  if ((liked.length || disliked.length) && keep.length && !keep.includes(null)) p.set("list", keep.join());
  return "/?" + p.toString().replaceAll("%2C", ",");
}

export default function App() {
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const labelsRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLInputElement>(null);
  const seaRef = useRef<Sea | null>(null);
  const tipRef = useRef<HTMLDivElement>(null);

  const [player, setPlayer] = useState<Player | null>(null);
  const [library, setLibrary] = useState<Library | null>(null);
  const [query, setQuery] = useState<Query | null>(null);
  const [result, setResult] = useState<Result | null>(null);
  const [loading, setLoading] = useState(false);
  const [hover, setHover] = useState<number | null>(null);
  const [adding, setAdding] = useState(false);
  const [removed, setRemoved] = useState<{ title: string; before: Query } | null>(null);
  const [waking, setWaking] = useState(false);
  const [error, setError] = useState("");
  const [current, setCurrent] = useState<Song | null>(null);
  const [playing, setPlaying] = useState(false);
  const [, redraw] = useState(0);

  // ------------------------------------------------------------- asking
  const ask = useCallback((q: Query | null, how: "push" | "replace" | "none" = "push") => {
    setAdding(false);
    setError("");
    setRemoved(null);
    setQuery((prev) => {
      // A new question clears the old answer; adjusting the same one keeps it on screen.
      const same = prev && q && prev.kind === q.kind &&
        (q.kind === "vibe" ? prev.kind === "vibe" && prev.text === q.text
          : prev.kind === "seeds" && prev.ids.join() === q.ids.join());
      if (!same) setResult(null);
      return q;
    });
    if (how === "push") history.pushState(null, "", toUrl(q));
    if (how === "replace") history.replaceState(null, "", toUrl(q));
  }, []);

  const plant = useCallback((id: number) => {
    ask({ kind: "seeds", ids: [id], mode: "blend", anyLanguage: false, ...FRESH });
  }, [ask]);

  // ------------------------------------------------------------- set up
  useEffect(() => {
    const p = new Player();
    p.onChange = () => {
      setCurrent(p.song);
      setPlaying(p.playing);
      redraw((n) => n + 1); // volume and mute
    };
    setPlayer(p);
    setWakingListener(setWaking);
    void wake();
    loadLibrary().then(setLibrary, () => setError("The song map didn't load. Refresh the page to try again."));
    ask(readUrl(), "none");
    const back = () => ask(readUrl(), "none");
    addEventListener("popstate", back);
    return () => {
      removeEventListener("popstate", back);
      p.stop();
    };
  }, [ask]);

  // The sea outlives any one render, so it reads the latest handlers from here.
  const latest = useRef({ plant, play: (_: Song) => {} });

  useEffect(() => {
    if (!library || !player) return;
    const sea = new Sea(canvasRef.current!, labelsRef.current!, library.data, {
      onHover: (row, x, y) => {
        setHover(row);
        if (tipRef.current) tipRef.current.style.translate = `${Math.min(x + 18, innerWidth - 290)}px ${y + 14}px`;
      },
      onPickRow: (row) => latest.current.plant(library.data.id[row]),
      onPickPin: (song) => latest.current.play(song),
      levels: () => player.levels(),
    });
    seaRef.current = sea;
    return () => {
      sea.dispose();
      seaRef.current = null;
    };
  }, [library, player]);

  // ---------------------------------------------------------- answering
  const swapped = useRef(0);
  useEffect(() => {
    if (!query) {
      setLoading(false);
      player?.stop();
      return;
    }
    const ctl = new AbortController();
    setLoading(true);
    const t = setTimeout(() => {
      run(query, ctl.signal).then(
        (r) => {
          setResult(r);
          setLoading(false);
          if (query.thumbs.liked.length || query.thumbs.disliked.length) {
            history.replaceState(null, "", toUrl({ ...query, thumbs: { ...query.thumbs, keep: r.tracks.map((s) => s.id) } }));
          }
          // The song playing got a thumbs down: move on to the one that took its place.
          if (player?.playing && query.thumbs.disliked.includes(player.song!.id)) {
            const next = r.tracks[swapped.current] ?? r.tracks[0];
            if (next) void player.play(next);
          }
        },
        (e) => {
          if (ctl.signal.aborted) return;
          setLoading(false);
          setError(e instanceof ApiError ? e.message : "Something went wrong. Try another song.");
        },
      );
    }, 120); // lets a dragged slider settle
    return () => (clearTimeout(t), ctl.abort());
  }, [query, player]);

  const open = !!query;
  useEffect(() => {
    const fit = () => {
      const phone = innerWidth < 820;
      seaRef.current?.setInset(
        !open ? { top: 0, right: phone ? 0 : -260, bottom: 0 } // clear of the headline
          : phone ? { top: 100, right: 0, bottom: innerHeight * 0.56 }
          : { top: 60, right: 460, bottom: 90 });
    };
    fit();
    addEventListener("resize", fit);
    return () => removeEventListener("resize", fit);
  }, [open, library, player]);

  useEffect(() => {
    if (library) seaRef.current?.show(result, library.row);
  }, [result, library, player]);

  // Start the music when a new question is answered, not when the slider moves.
  const opened = useRef("");
  useEffect(() => {
    if (!result || !player) return;
    const key = result.vibe?.text ?? result.seeds.map((s) => s.id).join();
    if (opened.current === key) return;
    opened.current = key;
    const first = (result.mode === "journey" ? result.seeds[0] : result.seeds.at(-1)) ?? result.tracks[0];
    if (first) void player.play(first);
  }, [result, player]);

  useEffect(() => {
    seaRef.current?.setPlaying(current);
    document.documentElement.style.setProperty("--song", current?.color ?? "#8a93a8");
  }, [current, library, player, result]);

  // ------------------------------------------------------------ playing
  const play = useCallback((s: Song) => {
    if (player?.song?.id === s.id) player.toggle();
    else void player?.play(s);
  }, [player]);

  const skip = useCallback((by: number) => {
    if (!player || !result?.tracks.length) return;
    const list = result.mode === "journey" ? [result.seeds[0], ...result.tracks, result.seeds[1]] : [...result.seeds, ...result.tracks];
    const at = list.findIndex((s) => s.id === player.song?.id);
    void player.play(list[(at + by + list.length) % list.length]);
  }, [player, result]);

  useEffect(() => {
    latest.current = { plant, play };
    if (player) player.onEnd = () => skip(1);
  }, [plant, play, skip, player]);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.metaKey || e.ctrlKey || e.altKey) return;
      // Leave each control the keys it uses itself.
      const el = e.target as HTMLElement;
      if (el.matches("input:not([type=range])")) return;
      if (el.closest("button, a") && e.key === " ") return;
      if (el.matches("input") && e.key.startsWith("Arrow")) return;
      if (e.key === "/") {
        e.preventDefault();
        inputRef.current?.focus();
      } else if (e.key === " ") {
        e.preventDefault();
        player?.toggle();
      } else if (e.key === "ArrowRight") skip(1);
      else if (e.key === "ArrowLeft") skip(-1);
      else if (e.key === "m" || e.key === "M") player?.toggleMute();
      else if (e.key === "Escape") ask(null);
    };
    addEventListener("keydown", onKey);
    return () => removeEventListener("keydown", onKey);
  }, [player, skip, ask]);

  // ------------------------------------------------------------ handlers
  const onSong = (id: number) => {
    if (adding && query?.kind === "seeds") {
      if (!query.ids.includes(id)) ask({ ...query, ids: [query.ids[0], id], mode: "journey", thumbs: UNRATED });
      else setAdding(false);
    } else plant(id);
  };
  const onVibe = (text: string) => ask({ kind: "vibe", text, ...FRESH });

  /** The same thumbs, with liked songs staying where they are and every other place open. */
  const onlyLiked = (liked: number[]): Thumbs => ({
    liked, disliked: query?.thumbs.disliked ?? [],
    keep: result?.tracks.map((s) => (liked.includes(s.id) ? s.id : null)) ?? [],
  });

  const rate = (song: Song, up: boolean) => {
    if (!query || !result) return;
    const { liked, disliked, keep } = query.thumbs;
    const others = liked.filter((id) => id !== song.id);
    if (up) {
      if (disliked.includes(song.id)) return; // already on its way out
      return ask({ ...query, thumbs: onlyLiked(liked.includes(song.id) ? others : [...liked, song.id]) }, "replace");
    }
    const ids = result.tracks.map((s) => s.id);
    // While an answer is on its way, the list on screen is the old one: build on what was asked for.
    const base = loading ? keep : ids;
    if (current?.id === song.id) swapped.current = ids.indexOf(song.id);
    ask({ ...query, thumbs: {
      liked: others, disliked: [...disliked, song.id].slice(-200), keep: base.map((id) => (id === song.id ? null : id)),
    } }, "replace");
    setRemoved({ title: song.title, before: { ...query, thumbs: { ...query.thumbs, keep: ids } } });
  };

  useEffect(() => {
    if (!removed) return;
    const t = setTimeout(() => setRemoved(null), 7000);
    return () => clearTimeout(t);
  }, [removed]);

  const d = library?.data;
  return (
    <main className={open ? "app open" : "app"}>
      <canvas ref={canvasRef} className="sea" aria-label="Map of every song. Songs that sound alike sit close together." />
      <div ref={labelsRef} className="sea-labels" />

      <div className="top">
        <button className="home" onClick={() => ask(null)} aria-label="Seedwave home"><Wordmark player={player} big={!open} /></button>
        <div className="intro">
          {!open && <p className="pitch">Pick one song. Get ten that <em>sound</em> like it.</p>}
          <SearchBox library={library} adding={adding} inputRef={inputRef} onSong={onSong} onVibe={onVibe}
            onCancelAdd={() => setAdding(false)} />
          {!open && (
            <div className="vibes">
              {VIBES.map((v) => <button key={v} onClick={() => onVibe(v)}>{v}</button>)}
              <button onClick={() => library && plant(library.random())} disabled={!library}>surprise me</button>
            </div>
          )}
        </div>
      </div>

      <div ref={tipRef} className="tip" hidden={hover == null}>
        {d && hover != null && (
          <>
            <img src={coverUrl(d.cover[hover], 120)} alt="" width={52} height={52} />
            <span className="two-line">
              <b>{d.title[hover]}</b>
              <small>{d.artist[hover]}</small>
              <small>{d.genres[d.genre[hover]].name}</small>
            </span>
          </>
        )}
      </div>

      {query && (
        <Playlist
          query={query} result={result} stale={loading && !!result} player={player} current={current} playing={playing}
          onPlay={play} onPlant={plant} onRate={rate}
          onAdd={() => (setAdding(true), inputRef.current?.focus())}
          onRemoveSeed={(id) => query.kind === "seeds" && ask({ ...query, ids: query.ids.filter((x) => x !== id), mode: "blend", thumbs: UNRATED })}
          onMode={(mode) => query.kind === "seeds" && ask({ ...query, mode, thumbs: { ...query.thumbs, keep: [] } }, "replace")}
          onAnyLanguage={(anyLanguage) => query.kind === "seeds" && ask({ ...query, anyLanguage, thumbs: { ...query.thumbs, keep: [] } }, "replace")}
          onDiversity={(diversity) => ask({ ...query, diversity, thumbs: onlyLiked(query.thumbs.liked) }, "replace")}
          onClose={() => ask(null)}
        />
      )}

      {open && current && (
        <section className="player" aria-label="Player">
          <img src={coverUrl(current.cover, 160)} alt="" />
          <div className="two-line">
            <b>{current.title}</b>
            <small>{current.artist}</small>
          </div>
          <Waveform peaks={current.peaks} player={player} live seekable />
          {player && <Volume player={player} />}
          <div className="transport">
            <button className="icon-btn" onClick={() => skip(-1)} aria-label="Previous"><Prev /></button>
            <button className="icon-btn main" onClick={() => player?.toggle()} aria-label={playing ? "Pause" : "Play"}>
              {playing ? <Pause size={24} /> : <Play size={24} />}
            </button>
            <button className="icon-btn" onClick={() => skip(1)} aria-label="Next"><Next /></button>
            <a className="icon-btn" href={youtubeUrl(current)} target="_blank" rel="noreferrer" aria-label="Find on YouTube" title="Find on YouTube"><YouTube /></a>
            <a className="icon-btn" href={current.link} target="_blank" rel="noreferrer" aria-label="Listen on Apple Music" title="Listen on Apple Music"><Out /></a>
          </div>
        </section>
      )}

      <div className="notices" role="status">
        {removed && <p>Removed {removed.title}. <button className="link" onClick={() => ask(removed.before, "replace")}>Undo</button></p>}
        {waking && <p>Starting the music server. This can take a minute.</p>}
        {error && <p className="bad">{error} <button className="link" onClick={() => setError("")}>Dismiss</button></p>}
      </div>
    </main>
  );
}
