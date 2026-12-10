import type { Levels, Song } from "./types";

/** Plays one preview at a time and reports how loud each part of the spectrum is. */
export class Player {
  readonly el: HTMLAudioElement;
  song: Song | null = null;
  onChange: () => void = () => {};
  onEnd: () => void = () => {};
  private ctx: AudioContext | null = null;
  private analyser: AnalyserNode | null = null;
  private gain: GainNode | null = null;
  volume = 0.7;
  muted = false;
  private bins = new Uint8Array(256);
  private smooth: Levels = { bass: 0, mid: 0, treble: 0 };

  constructor() {
    this.volume = Math.min(1, Math.max(0.02, Number(localStorage.getItem("volume")) || 0.7));
    this.muted = localStorage.getItem("muted") === "yes";
    this.el = new Audio();
    this.el.crossOrigin = "anonymous"; // needed to read the samples
    this.el.preload = "auto";
    for (const e of ["play", "pause", "error"]) this.el.addEventListener(e, () => this.onChange());
    this.el.addEventListener("ended", () => this.onEnd());
  }

  get playing() {
    return !this.el.paused && !this.el.ended;
  }

  async play(song: Song) {
    if (this.song?.id !== song.id) {
      this.song = song;
      this.el.src = song.preview;
    }
    try {
      this.connect();
      // Not awaited: without a click first, resume() never settles.
      void this.ctx?.resume();
      await this.el.play();
    } catch {
      // Browsers refuse sound until the first click, e.g. on a shared link. The
      // play button is still there, so just show the song as paused.
    }
    this.onChange();
  }

  toggle() {
    if (!this.song) return;
    if (this.playing) this.el.pause();
    else void this.play(this.song);
  }

  stop() {
    this.el.pause();
    this.song = null;
    this.onChange();
  }

  private connect() {
    if (this.ctx) return;
    this.ctx = new AudioContext();
    this.analyser = this.ctx.createAnalyser();
    this.analyser.fftSize = 512;
    this.analyser.smoothingTimeConstant = 0.6;
    this.ctx.createMediaElementSource(this.el).connect(this.analyser);
    // Volume comes after the analyser, so turning it down does not flatten the sea.
    this.gain = this.ctx.createGain();
    this.analyser.connect(this.gain).connect(this.ctx.destination);
    this.applyVolume(0);
  }

  setVolume(v: number) {
    this.muted = v === 0;
    if (v > 0) this.volume = v;
    this.applyVolume();
  }

  toggleMute() {
    this.muted = !this.muted;
    // Dragging to zero leaves almost nothing behind, so come back loud enough to hear.
    if (!this.muted) this.volume = Math.max(this.volume, 0.2);
    this.applyVolume();
  }

  private applyVolume(fade = 0.03) {
    localStorage.setItem("volume", String(this.volume));
    localStorage.setItem("muted", this.muted ? "yes" : "no");
    // Squared, because ears hear loudness on a curve: halfway should sound like half.
    const level = this.muted ? 0 : this.volume ** 2;
    if (fade) this.gain?.gain.setTargetAtTime(level, this.ctx!.currentTime, fade); // avoids a click
    else if (this.gain) this.gain.gain.value = level;
    this.onChange();
  }

  levels(): Levels {
    const s = this.smooth;
    if (!this.analyser || !this.playing) {
      s.bass *= 0.92;
      s.mid *= 0.92;
      s.treble *= 0.92;
      return s;
    }
    this.analyser.getByteFrequencyData(this.bins);
    const avg = (a: number, b: number) => {
      let t = 0;
      for (let i = a; i < b; i++) t += this.bins[i];
      return t / (b - a) / 255;
    };
    const ease = (from: number, to: number) => from + (to - from) * (to > from ? 0.6 : 0.16);
    s.bass = ease(s.bass, Math.max(0, avg(0, 4) - 0.35) * 1.5);
    s.mid = ease(s.mid, Math.max(0, avg(5, 36) - 0.2) * 1.4);
    s.treble = ease(s.treble, avg(40, 140) * 1.6);
    return s;
  }
}
