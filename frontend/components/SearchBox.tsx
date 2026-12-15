"use client";

import { useEffect, useMemo, useState, type RefObject } from "react";
import { coverUrl, searchEverywhere } from "@/lib/api";
import type { Library } from "@/lib/library";
import { Ripple, Search } from "./icons";

type Row =
  | { kind: "vibe"; text: string }
  | { kind: "song"; id: number; title: string; artist: string; cover: string; known: boolean };

type Props = {
  library: Library | null;
  adding: boolean;
  inputRef: RefObject<HTMLInputElement | null>;
  onSong: (id: number) => void;
  onVibe: (text: string) => void;
  onCancelAdd: () => void;
};

export default function SearchBox({ library, adding, inputRef, onSong, onVibe, onCancelAdd }: Props) {
  const [q, setQ] = useState("");
  const [open, setOpen] = useState(false);
  const [active, setActive] = useState(0);
  const [remote, setRemote] = useState<{ q: string; rows: Row[] }>({ q: "", rows: [] });
  const text = q.trim();

  // Songs outside the catalog. The catalog itself is searched in the browser, instantly.
  useEffect(() => {
    if (text.length < 3) return;
    const ctl = new AbortController();
    const t = setTimeout(async () => {
      try {
        const found = await searchEverywhere(text, ctl.signal);
        const rows: Row[] = found.filter((s) => !s.in_catalog).slice(0, 5)
          .map((s) => ({ kind: "song", id: s.id, title: s.title, artist: s.artist, cover: s.cover, known: false }));
        setRemote({ q: text, rows });
      } catch {
        // Catalog results still show; nothing useful to say here.
      }
    }, 450);
    return () => (clearTimeout(t), ctl.abort());
  }, [text]);

  const rows = useMemo<Row[]>(() => {
    if (!text || !library) return [];
    const d = library.data;
    const songs: Row[] = library.find(text, 6)
      .map((i) => ({ kind: "song", id: d.id[i], title: d.title[i], artist: d.artist[i], cover: d.cover[i], known: true }));
    const outside = remote.q === text ? remote.rows : [];
    if (adding) return [...songs, ...outside];
    const vibe: Row = { kind: "vibe", text };
    // A description rarely matches a title, so then the vibe goes first.
    return songs.length ? [...songs, vibe, ...outside] : [vibe, ...outside];
  }, [text, library, remote, adding]);

  const choose = (r: Row) => {
    if (r.kind === "vibe") onVibe(r.text);
    else onSong(r.id);
    setQ("");
    setOpen(false);
    inputRef.current?.blur();
  };

  const onKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === "ArrowDown" || e.key === "ArrowUp") {
      e.preventDefault();
      if (rows.length) setActive((a) => (a + (e.key === "ArrowDown" ? 1 : rows.length - 1)) % rows.length);
    } else if (e.key === "Enter" && rows[active]) {
      choose(rows[active]);
    } else if (e.key === "Escape") {
      setQ("");
      onCancelAdd();
      inputRef.current?.blur();
    }
  };

  const expanded = open && rows.length > 0;
  const firstOutside = rows.findIndex((r) => r.kind === "song" && !r.known);

  return (
    <div className="search">
      <label className="search-field">
        <Search />
        <input
          ref={inputRef} value={q} maxLength={100} role="combobox" aria-expanded={expanded} aria-controls="results"
          aria-activedescendant={expanded ? `result-${active}` : undefined} aria-label="Search for a song or describe a sound"
          placeholder={adding ? "Pick a second song" : "A song, or a sound you have in mind"}
          autoComplete="off" spellCheck={false}
          onChange={(e) => (setQ(e.target.value), setActive(0), setOpen(true))}
          onFocus={() => setOpen(true)} onBlur={() => setTimeout(() => setOpen(false), 150)} onKeyDown={onKeyDown}
        />
        {adding && <button type="button" className="link" onClick={onCancelAdd}>Cancel</button>}
      </label>
      {adding && !expanded && <p className="hint">Get 10 songs based on both.</p>}
      {expanded && (
        <ul id="results" role="listbox" className="results" onMouseDown={(e) => e.preventDefault()}>
          {rows.map((r, i) => (
            <li key={r.kind === "vibe" ? "vibe" : r.id} id={`result-${i}`} role="option" aria-selected={i === active}
              onMouseEnter={() => setActive(i)} onClick={() => choose(r)}
              data-note={i === firstOutside ? "Not on the map yet. Seedwave will listen to it first." : undefined}>
              {r.kind === "vibe" ? (
                <>
                  <span className="vibe-icon"><Ripple /></span>
                  <span className="two-line"><b>{r.text}</b><small>Find songs that sound like this</small></span>
                </>
              ) : (
                <>
                  <img src={coverUrl(r.cover, 100)} alt="" width={40} height={40} />
                  <span className="two-line"><b>{r.title}</b><small>{r.artist}</small></span>
                </>
              )}
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
