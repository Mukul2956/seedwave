"use client";

import { useState } from "react";
import { coverUrl, youtubeUrl } from "@/lib/api";
import type { Player } from "@/lib/player";
import type { Mode, Query, Result, Song } from "@/lib/types";
import { Close, More, Out, Pause, Play, Plus, Sprout, Thumb, YouTube } from "./icons";
import Waveform from "./Waveform";

type Props = {
  query: Query;
  result: Result | null; // null while loading
  stale: boolean;
  player: Player | null;
  current: Song | null;
  playing: boolean;
  onPlay: (s: Song) => void;
  onPlant: (id: number) => void;
  onRate: (s: Song, up: boolean) => void;
  onAdd: () => void;
  onRemoveSeed: (id: number) => void;
  onMode: (m: Mode) => void;
  onAnyLanguage: (any: boolean) => void;
  onDiversity: (d: number) => void;
  onClose: () => void;
};

export default function Playlist(p: Props) {
  const { query, result } = p;
  const language = result?.language;
  const names = language?.names.join(" and ");
  const pair = query.kind === "seeds" && query.ids.length === 2;

  return (
    <aside className={`panel ${p.stale ? "stale" : ""}`} aria-label="Playlist" aria-busy={!result || p.stale}>
      <header className="panel-head">
        <button className="icon-btn close" onClick={p.onClose} aria-label="Close playlist"><Close /></button>
        {query.kind === "vibe" ? (
          <h2 className="vibe-title">{query.text}</h2>
        ) : result ? (
          <div className="seeds">
            {result.seeds.map((s) => (
              <div className="seed" key={s.id}>
                <button className="cover" onClick={() => p.onPlay(s)} aria-label={`Play ${s.title}`}>
                  <img src={coverUrl(s.cover, 200)} alt="" />
                  <span className="cover-icon">{p.playing && p.current?.id === s.id ? <Pause /> : <Play />}</span>
                </button>
                <div className="two-line">
                  <h2>{s.title}</h2>
                  <small>{s.artist}</small>
                </div>
                {result.seeds.length > 1 && (
                  <button className="icon-btn" onClick={() => p.onRemoveSeed(s.id)} aria-label={`Remove ${s.title}`}>
                    <Close size={16} />
                  </button>
                )}
              </div>
            ))}
          </div>
        ) : (
          <div className="seed"><span className="cover bone" /><span className="bone line" /></div>
        )}

        <div className="controls">
          {pair && query.kind === "seeds" && (
            <div className="switch" role="group" aria-label="How to combine the two songs">
              <button aria-pressed={query.mode === "blend"} onClick={() => p.onMode("blend")} title="Half the songs lean towards one, half towards the other">Blend</button>
              <button aria-pressed={query.mode === "journey"} onClick={() => p.onMode("journey")} title="Songs that step from the first to the second">Journey</button>
            </div>
          )}
          {query.kind === "seeds" && language && (
            language.only || query.anyLanguage ? (
              <div className="switch" role="group" aria-label="Language of the songs">
                <button aria-pressed={!query.anyLanguage} onClick={() => p.onAnyLanguage(false)}>{names} only</button>
                <button aria-pressed={query.anyLanguage} onClick={() => p.onAnyLanguage(true)}>Any language</button>
              </div>
            ) : (
              <p className="hint">There aren&apos;t enough {names} songs like this yet, so other languages are included.</p>
            )
          )}
          {!(pair && query.kind === "seeds" && query.mode === "journey") && (
            <label className="slider">
              <span>Closest</span>
              <input type="range" min={0} max={0.8} step={0.05} value={query.diversity}
                onChange={(e) => p.onDiversity(Number(e.target.value))} aria-label="Variety" />
              <span>More varied</span>
            </label>
          )}
          <div className="actions">
            {query.kind === "seeds" && query.ids.length < 2 && (
              <button className="text-btn" onClick={p.onAdd}><Plus size={16} /> Combine with another song</button>
            )}
            <CopyButton label="Copy link" text={() => location.href} />
            {result && (
              <CopyButton label="Copy list"
                text={() => result.tracks.map((t, i) => `${i + 1}. ${t.artist} - ${t.title}`).join("\n")} />
            )}
          </div>
        </div>
      </header>

      <ol className="tracks">
        {result
          ? result.tracks.map((s, i) => (
              <Track key={s.id} song={s} i={i} {...p} live={p.current?.id === s.id} />
            ))
          : Array.from({ length: 10 }, (_, i) => (
              <li className="track loading" key={i} style={{ "--i": i } as React.CSSProperties}>
                <span className="cover bone" /><span className="bone line" />
              </li>
            ))}
      </ol>
      <p className="credit">Previews provided courtesy of iTunes</p>
    </aside>
  );
}

function Track({ query, song, i, live, playing, player, onPlay, onPlant, onRate }: Props & { song: Song; i: number; live: boolean }) {
  const [more, setMore] = useState(false); // touch screens have no hover, so a button shows the links
  const score = query.kind === "seeds" && song.score?.toFixed(2);
  const liked = query.thumbs.liked.includes(song.id);
  return (
    <li className={`track ${live ? "live" : ""} ${more ? "more" : ""}`} style={{ "--i": i, "--song": song.color } as React.CSSProperties}>
      <button className="cover" onClick={() => onPlay(song)}
        aria-label={`${live && playing ? "Pause" : "Play"} ${song.title} by ${song.artist}`}>
        <img src={coverUrl(song.cover, 120)} alt="" loading="lazy" />
        <span className="cover-icon">{live && playing ? <Pause /> : <Play />}</span>
      </button>
      <div className="two-line">
        <b>{song.title}</b>
        <small>{score && <span className="score-inline">{score} · </span>}{song.artist}</small>
      </div>
      <Waveform peaks={song.peaks} player={player} live={live} />
      <span className="score" title="How close it sounds to what you asked for. 1.00 is identical.">
        {score}
      </span>
      <div className="thumbs">
        <button className="icon-btn" aria-pressed={liked} onClick={() => onRate(song, true)}
          title={liked ? "Take back your thumbs up" : "More like this"} aria-label={`Thumbs up for ${song.title}`}><Thumb /></button>
        <button className="icon-btn" aria-pressed={query.thumbs.disliked.includes(song.id)} onClick={() => onRate(song, false)}
          title="Swap this song for another" aria-label={`Thumbs down for ${song.title}`}><Thumb down /></button>
        <button className="icon-btn more-btn" aria-expanded={more} onClick={() => setMore(!more)}
          aria-label={`Links for ${song.title}`}><More /></button>
      </div>
      <div className="track-actions">
        <button className="icon-btn" onClick={() => onPlant(song.id)} title="Start a new playlist from this song"
          aria-label={`Start a new playlist from ${song.title}`}><Sprout /><span>New playlist</span></button>
        <a className="icon-btn" href={youtubeUrl(song)} target="_blank" rel="noreferrer" title="Find on YouTube"
          aria-label={`Find ${song.title} on YouTube`}><YouTube /><span>YouTube</span></a>
        <a className="icon-btn" href={song.link} target="_blank" rel="noreferrer" title="Listen on Apple Music"
          aria-label={`Listen to ${song.title} on Apple Music`}><Out /><span>Apple Music</span></a>
      </div>
    </li>
  );
}

function CopyButton({ label, text }: { label: string; text: () => string }) {
  const [done, setDone] = useState(false);
  return (
    <button className="text-btn" onClick={async () => {
      try {
        await navigator.clipboard.writeText(text());
        setDone(true);
        setTimeout(() => setDone(false), 1600);
      } catch {
        // Clipboard blocked by the browser: leave the label unchanged.
      }
    }}>{done ? "Copied" : label}</button>
  );
}
