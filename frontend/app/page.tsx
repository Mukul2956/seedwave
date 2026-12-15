import type { Metadata } from "next";
import { connection } from "next/server";
import { Suspense } from "react";
import App from "@/components/App";
import { cardUrl, describe } from "@/lib/share";

const DESCRIPTION = "Pick one song and get ten that sound like it. Seedwave listens to the music itself.";

/** Names the songs in a shared link, so that its preview does too. */
export async function generateMetadata({ searchParams }: PageProps<"/">): Promise<Metadata> {
  const params = await searchParams;
  const share = await describe(params);
  const title = share ? `${share.lead}${params.mode === "journey" ? ":" : ""} ${share.lines.join(" ")}` : "Seedwave";
  const images = [{ url: cardUrl(params), width: 1200, height: 630, type: "image/jpeg", alt: title }];
  return {
    openGraph: { title, description: DESCRIPTION, siteName: "Seedwave", type: "website", images },
    twitter: { card: "summary_large_image", title, description: DESCRIPTION, images },
  };
}

/** Tells Next.js that the metadata above is meant to wait for the request. The page itself stays static. */
async function Request() {
  await connection();
  return null;
}

export default function Page() {
  return (
    <>
      <App />
      <Suspense fallback={null}><Request /></Suspense>
    </>
  );
}
