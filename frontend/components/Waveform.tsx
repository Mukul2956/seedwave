"use client";

import { useEffect, useRef } from "react";
import type { Player } from "@/lib/player";

/** The clip's real loudness outline. Fills as it plays; click to seek when it is playing. */
export default function Waveform({ peaks, player, live, seekable = false }: {
  peaks: number[] | null;
  player: Player | null;
  live: boolean;
  seekable?: boolean;
}) {
  const ref = useRef<HTMLDivElement>(null);
  const bars = peaks ?? Array(48).fill(40);

  useEffect(() => {
    const el = ref.current;
    if (!el || !live || !player) return;
    let raf = 0;
    const frame = () => {
      raf = requestAnimationFrame(frame);
      const { currentTime, duration } = player.el;
      el.style.setProperty("--done", String(duration ? currentTime / duration : 0));
    };
    frame();
    return () => {
      cancelAnimationFrame(raf);
      el.style.removeProperty("--done");
    };
  }, [live, player]);

  // The shape is a clip-path, so progress is one gradient behind it.
  const n = bars.length;
  const shape = bars.map((p, i) => {
    const h = Math.max(4, p * 0.96) / 2;
    const x0 = ((i + 0.18) / n) * 100;
    const x1 = ((i + 0.82) / n) * 100;
    return `M${x0} ${50 - h}H${x1}V${50 + h}H${x0}Z`;
  }).join("");

  const seek = (e: React.MouseEvent) => {
    if (!player?.el.duration) return;
    const box = e.currentTarget.getBoundingClientRect();
    player.el.currentTime = ((e.clientX - box.left) / box.width) * player.el.duration;
  };

  return (
    <div ref={ref} className={`wave ${seekable ? "seekable" : ""}`} onClick={seekable ? seek : undefined} aria-hidden="true">
      <svg viewBox="0 0 100 100" preserveAspectRatio="none"><path d={shape} /></svg>
      <svg viewBox="0 0 100 100" preserveAspectRatio="none" className="done"><path d={shape} /></svg>
    </div>
  );
}
