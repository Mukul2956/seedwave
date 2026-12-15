import { ImageResponse } from "next/og";
import { readFile } from "node:fs/promises";
import { join } from "node:path";
import sharp from "sharp";
import { describe } from "@/lib/share";

const file = (name: string) => readFile(join(process.cwd(), "app/card", name));
// Spelled out, because the renderer does not know `inset`.
const FILL = { position: "absolute", top: 0, left: 0, width: 1200, height: 630 } as const;
const jpeg = (data: Buffer | ArrayBuffer) => `data:image/jpeg;base64,${Buffer.from(data as ArrayBuffer).toString("base64")}`;

/** Scripts whose letters change shape or order when joined, such as Devanagari, which the
 * renderer would garble. The cover and the link's own text still name the song. */
const JOINED = /[\u0590-\u08ff\u0900-\u0dff]/;

async function fetchCover(url: string): Promise<string | null> {
  try {
    const res = await fetch(url, { signal: AbortSignal.timeout(2500) });
    return res.ok ? jpeg(await res.arrayBuffer()) : null;
  } catch {
    return null;
  }
}

/** The picture shown when a link is shared on WhatsApp, LinkedIn and the like. */
export async function GET(request: Request) {
  const share = await describe(Object.fromEntries(new URL(request.url).searchParams));
  const [map, display, body, ...found] = await Promise.all([
    file("map.jpg"), file("display.ttf"), file("body.ttf"), ...(share?.covers ?? []).map(fetchCover),
  ]);
  const covers = found.filter((c) => c != null);
  const pair = covers.length > 1;
  const room = covers.length ? 620 : 1070;
  const lines = (share?.lines ?? []).map((l) => (JOINED.test(l) ? l.replace(/^(to |\+ )?.*$/, "$1this song") : l));
  const longest = Math.max(0, ...lines.map((l) => l.length));

  const png = new ImageResponse(
    (
      <div style={{ width: "100%", height: "100%", display: "flex", background: "#0b0a0f", color: "#f4f0e6", fontFamily: "Body" }}>
        <img src={jpeg(map)} width={1200} height={630} style={{ ...FILL, opacity: share ? 0.4 : 1 }} />
        {!share && <div style={{ ...FILL, display: "flex", backgroundImage: "linear-gradient(to top, #0b0a0f 12%, #0b0a0f00 75%)" }} />}
        <div style={{ ...FILL, display: "flex", alignItems: "center", gap: 60, padding: "0 64px" }}>
          {covers.length > 0 && (
            <div style={{ position: "relative", display: "flex", width: 392, height: 392 }}>
              {covers.map((src, i) => (
                <img key={i} src={src} width={pair ? 270 : 392} height={pair ? 270 : 392}
                  style={{ position: "absolute", left: i * 122, top: i * 122, borderRadius: 14, boxShadow: "0 18px 50px #000c" }} />
              ))}
            </div>
          )}
          {share && (
            <div style={{ display: "flex", flexDirection: "column", width: room, gap: 18 }}>
              <div style={{ fontSize: 36 }}>{share.lead}</div>
              <div style={{ display: "flex", flexDirection: "column", fontFamily: "Display", fontSize: longest < 16 ? 70 : longest < 34 ? 58 : 46, lineHeight: 1.05 }}>
                {lines.map((line) => <div key={line}>{line}</div>)}
              </div>
              {share.artist && !JOINED.test(share.artist) && <div style={{ fontSize: 32, opacity: 0.75 }}>{share.artist}</div>}
            </div>
          )}
        </div>
        {share ? (
          <div style={{ position: "absolute", right: 64, bottom: 44, display: "flex", fontFamily: "Display", fontSize: 34 }}>SEEDWAVE</div>
        ) : (
          <div style={{ position: "absolute", left: 64, bottom: 52, display: "flex", flexDirection: "column", gap: 14 }}>
            <div style={{ fontFamily: "Display", fontSize: 150, lineHeight: 0.9 }}>SEEDWAVE</div>
            <div style={{ fontSize: 40 }}>Pick one song. Get ten that sound like it.</div>
          </div>
        )}
      </div>
    ),
    { width: 1200, height: 630, fonts: [{ name: "Display", data: display, weight: 800 }, { name: "Body", data: body, weight: 500 }] },
  );
  // WhatsApp skips large pictures, and a PNG of album covers is one.
  const small = await sharp(Buffer.from(await png.arrayBuffer())).jpeg({ quality: 84 }).toBuffer();
  return new Response(new Uint8Array(small), {
    headers: { "content-type": "image/jpeg", "cache-control": "public, max-age=86400, s-maxage=604800" },
  });
}
