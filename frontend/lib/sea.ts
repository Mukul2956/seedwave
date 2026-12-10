import * as THREE from "three";
import { MapControls } from "three/examples/jsm/controls/MapControls.js";
import { coverUrl } from "./api";
import { colorAt, css } from "./color";
import type { Catalog, Levels, Result, Song } from "./types";

const HALF = 60; // the map spans -60..60 world units on each axis
const WAVE_SPEED = 30; // units per second, for seed ripples
const RIPPLES = 4;
const TRACE = 256; // samples of recent loudness that radiate from the playing song
const FAR = 1e6;

/** Height of the water at p. Shared by the songs and the dots between them. */
const SEA_GLSL = /* glsl */ `
  uniform float uTime, uCalm, uPlayAmt;
  uniform vec4 uRip[${RIPPLES}];   // x, z, start time, strength
  uniform vec2 uPlay;
  uniform sampler2D uTrace;        // loudness history of the playing song, newest first

  float swell(vec2 p) {
    return uCalm * (0.95 * sin(p.x * .09 + uTime * .5)
                  + 0.75 * sin(p.y * .11 - uTime * .4 + p.x * .04)
                  + 0.35 * sin((p.x + p.y) * .21 + uTime * .8));
  }
  // x: height, y: how strongly a wave crest is passing
  vec2 sea(vec2 p) {
    float h = swell(p), crest = 0.;
    for (int i = 0; i < ${RIPPLES}; i++) {
      float t = uTime - uRip[i].z;
      if (t < 0. || t > 7.) continue;
      float u = distance(p, uRip[i].xy) - t * ${WAVE_SPEED.toFixed(1)};
      float env = exp(-u * u * .018) * exp(-t * .5) * uRip[i].w;
      h += env * cos(u * .5) * 4.2;
      crest += env * exp(-u * u * .05);
    }
    float d = distance(p, uPlay);
    float loud = texture2D(uTrace, vec2(clamp(d / 80., 0., 1.), .5)).r * uPlayAmt * exp(-d * .03);
    h += loud * 8.;
    crest += loud * .75;
    return vec2(h, crest);
  }
`;

const SONG_VERT = /* glsl */ `
  ${SEA_GLSL}
  attribute vec3 aColor;
  attribute float aHit, aSeed, aIndex; // when the wave reaches a chosen song; random per song; row
  uniform float uPx, uFocus, uHover;
  varying vec3 vColor;
  varying float vA;
  void main() {
    vec2 s = sea(position.xz);
    vec4 mv = modelViewMatrix * vec4(position.x, position.y + s.x, position.z, 1.);
    gl_Position = projectionMatrix * mv;
    float lit = smoothstep(0., .5, uTime - aHit);
    float hover = 1. - step(.5, abs(aIndex - uHover));
    float twinkle = .8 + .2 * sin(uTime * 1.7 + aSeed * 40.);
    float size = (.7 + aSeed * .45) * (1. + s.y * .6 + lit * 1.4 + hover * 1.6);
    gl_PointSize = clamp(size * uPx / -mv.z, 1.6, mix(40., 20., uFocus) + (lit + hover) * 16.);
    float rest = mix(.95, .17, uFocus) * twinkle;
    vA = max(max(rest, lit), hover) + s.y * mix(.8, .3, uFocus);
    vA *= smoothstep(260., 70., -mv.z);
    vColor = mix(aColor, vec3(1.), clamp(s.y * .2 + lit * .25 + hover * .5, 0., .7));
  }
`;
const SONG_FRAG = /* glsl */ `
  varying vec3 vColor;
  varying float vA;
  void main() {
    float d = length(gl_PointCoord - .5) * 2.;
    if (d > 1.) discard;
    float glow = exp(-d * d * 5.) * .75 + smoothstep(.42, .25, d) * .6;
    gl_FragColor = vec4(vColor, vA * glow);
  }
`;
const WATER_VERT = /* glsl */ `
  ${SEA_GLSL}
  uniform float uPx;
  varying float vA;
  void main() {
    vec2 s = sea(position.xz);
    vec4 mv = modelViewMatrix * vec4(position.x, s.x - .6, position.z, 1.);
    gl_Position = projectionMatrix * mv;
    gl_PointSize = clamp((.2 + s.y * .22) * uPx / -mv.z, 1.2, 14.);
    float edge = smoothstep(${(HALF * 1.6).toFixed(1)}, ${(HALF * 0.6).toFixed(1)}, length(position.xz));
    vA = (.36 + s.x * .1 + s.y * .7) * edge * smoothstep(240., 40., -mv.z);
  }
`;
const WATER_FRAG = /* glsl */ `
  uniform vec3 uTint;
  varying float vA;
  void main() {
    float d = length(gl_PointCoord - .5) * 2.;
    gl_FragColor = vec4(uTint, vA * smoothstep(1., .3, d));
  }
`;
const THREAD_VERT = /* glsl */ `
  varying float vT;
  void main() { vT = uv.x; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.); }
`;
const THREAD_FRAG = /* glsl */ `
  uniform float uGrow, uTime, uBeat;
  uniform vec3 uTint;
  varying float vT;
  void main() {
    if (vT > uGrow) discard;
    float pulse = pow(.5 + .5 * sin((vT * 2.5 - uTime * .9) * 6.283), 12.);
    float head = smoothstep(.12, 0., uGrow - vT) * step(uGrow, .999);
    gl_FragColor = vec4(mix(uTint, vec3(1.), pulse * .6 + head), .3 + pulse * (.35 + uBeat) + head * .6);
  }
`;

const ease = (t: number) => (t < 0.5 ? 4 * t ** 3 : 1 - (-2 * t + 2) ** 3 / 2);
const overshoot = (t: number) => 1 + 2.2 * (t - 1) ** 3 + 1.2 * (t - 1) ** 2;
const clamp01 = (t: number) => Math.min(1, Math.max(0, t));

type Pin = {
  song: Song;
  sprite: THREE.Sprite;
  stem: THREE.Mesh;
  size: number;
  at: number; // when it pops up
};

type Flight = {
  t0: number;
  dur: number;
  fromPos: THREE.Vector3;
  toPos: THREE.Vector3;
  fromTarget: THREE.Vector3;
  toTarget: THREE.Vector3;
};

type Handlers = {
  onHover: (row: number | null, x: number, y: number) => void;
  onPickRow: (row: number) => void;
  onPickPin: (song: Song) => void;
  levels: () => Levels;
};

export class Sea {
  private renderer: THREE.WebGLRenderer;
  private scene = new THREE.Scene();
  private camera = new THREE.PerspectiveCamera(50, 1, 0.5, 600);
  private controls: MapControls;
  private last = performance.now();
  private raf = 0;
  private time = 0;
  private traceDebt = 0;
  private trace = new Uint8Array(TRACE);
  private traceTex: THREE.DataTexture;
  private shared;
  private songs: THREE.Points;
  private hit: Float32Array;
  private pos: Float32Array;
  private pins: Pin[] = [];
  private threads: THREE.Mesh[] = [];
  private stage = new THREE.Group();
  private ripple = 0;
  private fly: Flight | null = null;
  private inset = { top: 0, right: 0, bottom: 0 };
  private insetTo = { top: 0, right: 0, bottom: 0 };
  private pointer: { x: number; y: number; moved: boolean; down: { x: number; y: number } | null } = {
    x: -1, y: -1, moved: false, down: null,
  };
  private hoverRow: number | null = null;
  private playingId: number | null = null;
  private focus = 0;
  private lastTouch = -100;
  private labels: { el: HTMLButtonElement; at: THREE.Vector3; w: number }[] = [];
  private calm: boolean;
  private abort = new AbortController();
  private loader = new THREE.TextureLoader();
  private roundMask: THREE.Texture;

  constructor(
    private canvas: HTMLCanvasElement,
    labelLayer: HTMLElement,
    data: Catalog,
    private on: Handlers,
  ) {
    this.calm = matchMedia("(prefers-reduced-motion: reduce)").matches;
    this.renderer = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: true, powerPreference: "high-performance" });
    this.renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
    this.scene.add(this.stage);
    this.loader.setCrossOrigin("anonymous");
    this.roundMask = roundedMask();

    this.traceTex = new THREE.DataTexture(this.trace, TRACE, 1, THREE.RedFormat, THREE.UnsignedByteType);
    this.traceTex.magFilter = this.traceTex.minFilter = THREE.LinearFilter;
    this.shared = {
      uTime: { value: 0 },
      uCalm: { value: this.calm ? 0 : 1 },
      uRip: { value: Array.from({ length: RIPPLES }, () => new THREE.Vector4(0, 0, -FAR, 0)) },
      uPlay: { value: new THREE.Vector2(FAR, FAR) },
      uPlayAmt: { value: 0 },
      uTrace: { value: this.traceTex },
      uPx: { value: 1 },
      uFocus: { value: 0 },
      uHover: { value: -1 },
      uTint: { value: new THREE.Color(0.75, 0.8, 0.9) },
      uBeat: { value: 0 },
    };

    // --- songs
    const n = data.id.length;
    this.pos = new Float32Array(n * 3);
    this.hit = new Float32Array(n).fill(FAR);
    const color = new Float32Array(n * 3);
    const seed = new Float32Array(n);
    const index = new Float32Array(n);
    for (let i = 0; i < n; i++) {
      this.pos.set([data.x[i] * HALF, 0, data.y[i] * HALF], i * 3);
      color.set(colorAt(data.x[i], data.y[i]), i * 3);
      seed[i] = (i * 0.618034) % 1;
      index[i] = i;
    }
    const geo = new THREE.BufferGeometry();
    geo.setAttribute("position", new THREE.BufferAttribute(this.pos, 3));
    geo.setAttribute("aColor", new THREE.BufferAttribute(color, 3));
    geo.setAttribute("aHit", new THREE.BufferAttribute(this.hit, 1));
    geo.setAttribute("aSeed", new THREE.BufferAttribute(seed, 1));
    geo.setAttribute("aIndex", new THREE.BufferAttribute(index, 1));
    this.songs = new THREE.Points(geo, this.glow(SONG_VERT, SONG_FRAG));
    this.songs.frustumCulled = false;

    // --- the water between them
    const side = innerWidth < 700 ? 130 : 210;
    const span = HALF * 3;
    const water = new Float32Array(side * side * 3);
    for (let i = 0, k = 0; i < side; i++)
      for (let j = 0; j < side; j++)
        water.set([((i + (j % 2) * 0.5) / side - 0.5) * span, 0, (j / side - 0.5) * span], 3 * k++);
    const waterGeo = new THREE.BufferGeometry();
    waterGeo.setAttribute("position", new THREE.BufferAttribute(water, 3));
    const dots = new THREE.Points(waterGeo, this.glow(WATER_VERT, WATER_FRAG));
    dots.frustumCulled = false;
    this.scene.add(dots, this.songs);

    // --- camera
    this.camera.position.set(0, 14, 185); // the first flight home starts far out at sea
    this.controls = new MapControls(this.camera, canvas);
    Object.assign(this.controls, {
      enableDamping: true, dampingFactor: 0.07, minDistance: 8, maxDistance: 250,
      maxPolarAngle: 1.36, zoomSpeed: 1.1, autoRotateSpeed: 0.22, zoomToCursor: true,
    });
    this.controls.target.set(0, 0, 6);
    this.controls.addEventListener("start", () => {
      this.fly = null;
      this.lastTouch = this.time;
    });

    // --- genre names
    for (const g of data.genres) {
      const el = document.createElement("button");
      el.type = "button";
      el.className = "sea-label";
      el.textContent = g.name;
      el.style.color = `color-mix(in oklab, ${css(colorAt(g.x, g.y))} 40%, #fffaf0)`;
      const at = new THREE.Vector3(g.x * HALF, 2.5, g.y * HALF);
      el.addEventListener("click", () => this.flyTo(at.clone().setY(0), 34), { signal: this.abort.signal });
      labelLayer.append(el);
      this.labels.push({ el, at, w: g.name.length * 8 + 14 });
    }

    const { signal } = this.abort;
    canvas.addEventListener("pointermove", (e) => {
      Object.assign(this.pointer, { x: e.offsetX, y: e.offsetY, moved: true });
    }, { signal });
    canvas.addEventListener("pointerleave", () => {
      Object.assign(this.pointer, { x: -1, y: -1, moved: true });
    }, { signal });
    canvas.addEventListener("pointerdown", (e) => {
      this.pointer.down = { x: e.offsetX, y: e.offsetY };
    }, { signal });
    addEventListener("pointerup", (e) => {
      const d = this.pointer.down;
      this.pointer.down = null;
      if (d && e.target === canvas && e.button === 0 && Math.hypot(e.offsetX - d.x, e.offsetY - d.y) < 6)
        this.click(e.offsetX, e.offsetY, e.pointerType === "touch" ? 24 : 13);
    }, { signal });
    addEventListener("resize", () => this.resize(), { signal });
    this.resize();
    this.flyHome();
    this.raf = requestAnimationFrame(this.frame);
  }

  private glow(vertexShader: string, fragmentShader: string) {
    return new THREE.ShaderMaterial({
      vertexShader, fragmentShader, uniforms: this.shared,
      transparent: true, depthWrite: false, depthTest: false, blending: THREE.AdditiveBlending,
    });
  }

  // ---------------------------------------------------------------- public

  /** Room taken up by panels, so the action stays centred in what is left. */
  setInset(inset: { top: number; right: number; bottom: number }) {
    this.insetTo = inset;
  }

  /** The song whose sound moves the water, or null for calm. */
  setPlaying(song: Song | null) {
    this.playingId = song?.id ?? null;
    if (!song) return;
    this.shared.uPlay.value.set(song.x * HALF, song.y * HALF);
    this.shared.uTint.value.set(song.color).lerp(new THREE.Color("#dfe6f2"), 0.45);
  }

  show(result: Result | null, rowOf: Map<number, number>) {
    this.clearStage();
    this.hit.fill(FAR);
    this.songs.geometry.attributes.aHit.needsUpdate = true;
    if (!result) return this.flyHome();

    const world = (s: { x: number; y: number }) => new THREE.Vector3(s.x * HALF, 0, s.y * HALF);
    const { seeds, tracks, vibe } = result;
    const all = [...seeds, ...tracks];
    const origin = vibe
      ? world(vibe)
      : seeds.reduce((v, s) => v.add(world(s)), new THREE.Vector3()).divideScalar(seeds.length);

    for (const s of vibe ? [vibe] : seeds) this.ping(world(s));
    const reach = (v: THREE.Vector3) => this.time + 0.35 + (this.calm ? 0 : v.distanceTo(origin) / WAVE_SPEED);

    // Matches sit close together, so spread their covers until none overlap.
    const homes = all.map(world);
    const extent = Math.max(6, ...homes.map((h) => h.distanceTo(origin)));
    const size = Math.min(8, extent * 0.3);
    const sizes = all.map((_, i) => (i < seeds.length ? size * 1.35 : size));
    // The seed stands in front, so it gets extra room.
    const spots = spread(homes, sizes.map((z, i) => (i < seeds.length ? z * 1.6 : z)));

    all.forEach((song, i) => {
      const at = i < seeds.length ? this.time : reach(homes[i]) + (i - seeds.length) * 0.05;
      const row = rowOf.get(song.id);
      if (row != null) this.hit[row] = at;
      this.addPin(song, spots[i], sizes[i], at, i < seeds.length);
      if (i < seeds.length || result.mode === "journey") return;
      const from = seeds.length ? spots[(i - seeds.length) % seeds.length] : origin;
      this.addThread(from, spots[i], at - 0.45, size, song.color);
    });
    if (result.mode === "journey" && seeds.length === 2) {
      const stops = [spots[0], ...spots.slice(2), spots[1]];
      stops.slice(1).forEach((p, i) =>
        this.addThread(stops[i], p, this.time + i * 0.16, size, (tracks[i] ?? seeds[1]).color));
    }

    const mid = new THREE.Box3().setFromPoints([...spots, origin]).getCenter(new THREE.Vector3());
    const radius = Math.max(...spots.map((p) => p.distanceTo(mid))) + size;
    this.flyTo(mid.setY(size * 0.5), Math.min(150, radius * 2.5 + 4));
  }

  dispose() {
    cancelAnimationFrame(this.raf);
    this.abort.abort();
    this.controls.dispose();
    this.clearStage();
    this.labels.forEach((l) => l.el.remove());
    this.renderer.dispose();
  }

  // -------------------------------------------------------------- movement

  private ping(at: THREE.Vector3) {
    if (!this.calm) this.shared.uRip.value[this.ripple++ % RIPPLES].set(at.x, at.z, this.time, 1.15);
  }

  private flyTo(target: THREE.Vector3, distance: number, spare = 1) {
    const dir = this.camera.position.clone().sub(this.controls.target);
    const azimuth = Math.atan2(dir.x, dir.z);
    const upright = this.canvas.clientHeight > this.canvas.clientWidth;
    const tilt = upright ? 1 : this.pins.length ? 0.85 : 0.5; // radians above the horizon
    const toPos = new THREE.Vector3(
      Math.sin(azimuth) * Math.cos(tilt), Math.sin(tilt), Math.cos(azimuth) * Math.cos(tilt),
    ).multiplyScalar(distance * Math.max(1, this.squeeze() * spare)).add(target);
    this.fly = {
      t0: this.time, dur: this.calm ? 0.01 : 2.1, toPos, toTarget: target.clone(),
      fromPos: this.camera.position.clone(), fromTarget: this.controls.target.clone(),
    };
    this.lastTouch = this.time;
  }

  private flyHome() {
    this.flyTo(new THREE.Vector3(0, 0, 6), 112, 0.62);
  }

  /** Back off further when panels or a narrow phone leave little room. */
  private squeeze() {
    const full = this.canvas.clientHeight;
    const w = this.canvas.clientWidth - this.insetTo.right;
    const h = full - this.insetTo.bottom - this.insetTo.top;
    return Math.min(2.2, Math.max(1, (1.15 * h) / w, (0.8 * full) / h));
  }

  // -------------------------------------------------------------- building

  private addPin(song: Song, at: THREE.Vector3, size: number, when: number, isSeed: boolean) {
    const mat = new THREE.SpriteMaterial({ alphaMap: this.roundMask, transparent: true, depthWrite: false, opacity: 0 });
    this.loader.load(coverUrl(song.cover, isSeed ? 400 : 250), (tex) => {
      tex.colorSpace = THREE.SRGBColorSpace;
      mat.map = tex;
      mat.needsUpdate = true;
    });
    const sprite = new THREE.Sprite(mat);
    sprite.center.set(0.5, 0);
    sprite.position.copy(at);
    sprite.renderOrder = isSeed ? 4 : 3;
    const stem = new THREE.Mesh(
      new THREE.CylinderGeometry(size * 0.012, size * 0.012, 1, 6).translate(0, 0.5, 0),
      new THREE.MeshBasicMaterial({ color: "#f4f0e6", transparent: true, opacity: 0.55, depthWrite: false }),
    );
    stem.position.copy(at);
    this.stage.add(sprite, stem);
    this.pins.push({ song, sprite, stem, size, at: when });
  }

  private addThread(a: THREE.Vector3, b: THREE.Vector3, when: number, size: number, hex: string) {
    const mid = a.clone().add(b).multiplyScalar(0.5);
    mid.y = a.distanceTo(b) * 0.22 + size * 0.2;
    const tint = new THREE.Color(hex).lerp(new THREE.Color("#fff4e0"), 0.5);
    const mesh = new THREE.Mesh(
      new THREE.TubeGeometry(new THREE.QuadraticBezierCurve3(a, mid, b), 48, size * 0.022, 6),
      new THREE.ShaderMaterial({
        vertexShader: THREAD_VERT, fragmentShader: THREAD_FRAG,
        uniforms: { uGrow: { value: 0 }, uTime: this.shared.uTime, uBeat: this.shared.uBeat, uTint: { value: tint } },
        transparent: true, depthWrite: false, blending: THREE.AdditiveBlending,
      }),
    );
    mesh.userData.at = when;
    this.stage.add(mesh);
    this.threads.push(mesh);
  }

  private clearStage() {
    for (const p of this.pins) {
      p.sprite.material.map?.dispose();
      p.sprite.material.dispose();
    }
    for (const m of [...this.pins.map((p) => p.stem), ...this.threads]) {
      m.geometry.dispose();
      (m.material as THREE.Material).dispose();
    }
    this.stage.clear();
    this.pins = [];
    this.threads = [];
  }

  // --------------------------------------------------------------- pointer

  private pinAt(x: number, y: number): Pin | null {
    if (!this.pins.length) return null;
    const ray = new THREE.Raycaster();
    const ndc = new THREE.Vector2((x / this.canvas.clientWidth) * 2 - 1, 1 - (y / this.canvas.clientHeight) * 2);
    ray.setFromCamera(ndc, this.camera);
    const hit = ray.intersectObjects(this.pins.map((p) => p.sprite))[0];
    return hit ? this.pins.find((p) => p.sprite === hit.object)! : null;
  }

  private rowAt(x: number, y: number, within: number): number | null {
    const m = new THREE.Matrix4().multiplyMatrices(this.camera.projectionMatrix, this.camera.matrixWorldInverse).elements;
    const w = this.canvas.clientWidth;
    const h = this.canvas.clientHeight;
    const t = this.time;
    const amp = this.calm ? 0 : 1;
    let best = within * within;
    let row: number | null = null;
    for (let i = 0; i < this.hit.length; i++) {
      const px = this.pos[i * 3];
      const pz = this.pos[i * 3 + 2];
      const py = amp * (0.95 * Math.sin(px * 0.09 + t * 0.5) + 0.75 * Math.sin(pz * 0.11 - t * 0.4 + px * 0.04)
        + 0.35 * Math.sin((px + pz) * 0.21 + t * 0.8)); // swell() above
      const cw = m[3] * px + m[7] * py + m[11] * pz + m[15];
      if (cw <= 0) continue;
      const sx = ((m[0] * px + m[4] * py + m[8] * pz + m[12]) / cw + 1) * 0.5 * w;
      const sy = (1 - (m[1] * px + m[5] * py + m[9] * pz + m[13]) / cw) * 0.5 * h;
      const d = (sx - x) ** 2 + (sy - y) ** 2;
      if (d < best) {
        best = d;
        row = i;
      }
    }
    return row;
  }

  private click(x: number, y: number, within: number) {
    const pin = this.pinAt(x, y);
    if (pin) return this.on.onPickPin(pin.song);
    const row = this.rowAt(x, y, within);
    if (row != null) this.on.onPickRow(row);
  }

  private hover() {
    const { x, y, down } = this.pointer;
    const idle = x < 0 || down;
    const pin = idle ? null : this.pinAt(x, y);
    const row = idle || pin ? null : this.rowAt(x, y, 13);
    this.canvas.style.cursor = down ? "grabbing" : pin || row != null ? "pointer" : "grab";
    if (row != null || this.hoverRow != null) this.on.onHover(row, x, y);
    this.hoverRow = row;
    this.shared.uHover.value = row ?? -1;
  }

  // ----------------------------------------------------------------- frame

  private resize() {
    const w = this.canvas.clientWidth;
    const h = this.canvas.clientHeight;
    this.renderer.setSize(w, h, false);
    this.camera.aspect = w / h;
    this.camera.updateProjectionMatrix();
    this.shared.uPx.value =
      (h * this.renderer.getPixelRatio()) / (2 * Math.tan(THREE.MathUtils.degToRad(this.camera.fov / 2)));
  }

  private frame = (now: number) => {
    this.raf = requestAnimationFrame(this.frame);
    const dt = Math.min(0.05, Math.max(0, (now - this.last) / 1000));
    this.last = now;
    this.time += dt;
    const u = this.shared;
    const k = 1 - Math.exp(-dt * 4);
    u.uTime.value = this.time;

    // Push current loudness into the trace at a steady rate, whatever the frame rate.
    const lv = this.on.levels();
    for (this.traceDebt += dt * 60; this.traceDebt >= 1; this.traceDebt--) {
      this.trace.copyWithin(1, 0);
      this.trace[0] = Math.min(255, (lv.bass * 0.8 + lv.mid * 0.35) * 255);
    }
    this.traceTex.needsUpdate = true;
    u.uBeat.value = lv.bass;
    u.uPlayAmt.value += ((this.playingId != null && !this.calm ? 1 : 0) - u.uPlayAmt.value) * k;
    this.focus += ((this.pins.length ? 1 : 0) - this.focus) * k;
    u.uFocus.value = this.focus;

    if (this.fly) {
      const f = this.fly;
      const t = clamp01((this.time - f.t0) / f.dur);
      this.camera.position.lerpVectors(f.fromPos, f.toPos, ease(t));
      this.controls.target.lerpVectors(f.fromTarget, f.toTarget, ease(t));
      if (t === 1) this.fly = null;
    }
    this.controls.autoRotate = !this.calm && !this.fly && this.time - this.lastTouch > 4;
    this.controls.update(dt);

    for (const side of ["top", "right", "bottom"] as const)
      this.inset[side] += (this.insetTo[side] - this.inset[side]) * k;
    const w = this.canvas.clientWidth;
    const h = this.canvas.clientHeight;
    this.camera.setViewOffset(w, h, this.inset.right / 2, (this.inset.bottom - this.inset.top) / 2, w, h);
    this.camera.updateMatrixWorld();

    for (const p of this.pins) {
      const t = clamp01((this.time - p.at) / 0.6);
      const grown = t === 0 ? 0 : overshoot(t);
      const beat = p.song.id === this.playingId ? 1 + lv.bass * 0.22 : 1;
      const bob = Math.sin(this.time * 1.1 + (p.song.id % 100)) * 0.04 * u.uCalm.value;
      const lift = Math.max(0.001, p.size * (0.55 + bob) * grown);
      p.sprite.scale.setScalar(Math.max(0.001, p.size * grown * beat));
      p.sprite.position.y = lift;
      p.sprite.material.opacity = p.sprite.material.map ? t : 0;
      p.stem.scale.y = lift;
    }
    for (const m of this.threads)
      (m.material as THREE.ShaderMaterial).uniforms.uGrow.value = ease(clamp01((this.time - m.userData.at) / 0.9));

    if (this.pointer.moved) {
      this.pointer.moved = false;
      this.hover();
    }
    this.placeLabels(w, h);
    this.renderer.render(this.scene, this.camera);
  };

  private placeLabels(w: number, h: number) {
    const placed: [number, number, number][] = [];
    const v = new THREE.Vector3();
    for (const l of this.labels) {
      v.copy(l.at).project(this.camera);
      const x = (v.x * 0.5 + 0.5) * w;
      const y = (0.5 - v.y * 0.5) * h;
      const inside =
        v.z < 1 && x > l.w / 2 && x < w - this.inset.right - l.w / 2 && y > 60 && y < h - this.inset.bottom - 30;
      const clear = placed.every(([px, py, pw]) => Math.abs(px - x) > (pw + l.w) / 2 || Math.abs(py - y) > 24);
      const show = inside && clear && this.focus < 0.5;
      if (show) placed.push([x, y, l.w]);
      l.el.classList.toggle("on", show);
      l.el.style.transform = `translate(-50%, -50%) translate(${x.toFixed(1)}px, ${y.toFixed(1)}px)`;
    }
  }
}

/** Push overlapping covers apart on the water, keeping each near where its song really is. */
function spread(homes: THREE.Vector3[], sizes: number[]): THREE.Vector3[] {
  const p = homes.map((h, i) => h.clone().add(new THREE.Vector3(Math.sin(i * 2.4) * 0.01, 0, Math.cos(i * 2.4) * 0.01)));
  for (let step = 0; step < 160; step++) {
    for (let i = 0; i < p.length; i++) {
      p[i].lerp(homes[i], 0.015);
      for (let j = i + 1; j < p.length; j++) {
        const d = p[j].clone().sub(p[i]);
        const need = ((sizes[i] + sizes[j]) / 2) * 1.5;
        const len = d.length() || 0.001;
        if (len >= need) continue;
        d.multiplyScalar((need - len) / len / 2);
        p[i].sub(d);
        p[j].add(d);
      }
    }
  }
  return p;
}

function roundedMask() {
  const c = document.createElement("canvas");
  c.width = c.height = 128;
  const g = c.getContext("2d")!;
  g.fillStyle = "#000";
  g.fillRect(0, 0, 128, 128);
  g.fillStyle = "#fff";
  g.beginPath();
  g.roundRect(1, 1, 126, 126, 12);
  g.fill();
  return new THREE.CanvasTexture(c);
}
