"use client";

import { useEffect, useRef } from "react";
import type { Player } from "@/lib/player";

const LETTERS = [..."SEEDWAVE"];

/** Letters swell and narrow as a wave passes through them. Music makes the wave bigger. */
export default function Wordmark({ player, big }: { player: Player | null; big: boolean }) {
  const ref = useRef<HTMLHeadingElement>(null);

  useEffect(() => {
    if (matchMedia("(prefers-reduced-motion: reduce)").matches) return;
    const spans = [...ref.current!.children] as HTMLElement[];
    let raf = 0;
    const frame = (ms: number) => {
      raf = requestAnimationFrame(frame);
      const t = ms / 1000;
      const lv = player?.levels();
      const loud = lv ? lv.bass * 0.7 + lv.mid * 0.5 : 0;
      const raw = spans.map((_, i) => Math.exp((1 + loud * 1.6) * Math.sin(i * 0.95 - t * 1.5)));
      // Share out a fixed amount of width, so the word as a whole keeps its length.
      const total = raw.reduce((a, b) => a + b);
      spans.forEach((el, i) => {
        const width = Math.min(150, Math.max(50, 50 + (raw[i] / total) * spans.length * 42));
        el.style.fontVariationSettings = `"wdth" ${width.toFixed(1)}`;
      });
    };
    raf = requestAnimationFrame(frame);
    return () => cancelAnimationFrame(raf);
  }, [player]);

  return (
    <h1 ref={ref} className={`wordmark ${big ? "big" : ""}`} aria-label="Seedwave">
      {LETTERS.map((l, i) => <span key={i} aria-hidden="true">{l}</span>)}
    </h1>
  );
}
