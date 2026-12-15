import type { Metadata, Viewport } from "next";
import { Anybody, Instrument_Sans } from "next/font/google";
import "./globals.css";

// The width axis is what lets the wordmark move with the music.
const display = Anybody({ variable: "--font-display", subsets: ["latin"], axes: ["wdth"] });
const body = Instrument_Sans({ variable: "--font-body", subsets: ["latin", "latin-ext"] });

const site = process.env.VERCEL_PROJECT_PRODUCTION_URL;

export const metadata: Metadata = {
  metadataBase: new URL(site ? `https://${site}` : process.env.NODE_ENV === "production" ? "https://seedwaveapp.vercel.app" : "http://localhost:3000"),
  title: "Seedwave",
  description: "Pick one song and get ten that sound like it. Seedwave listens to the music itself.",
};

export const viewport: Viewport = { themeColor: "#0b0a0f", viewportFit: "cover" };

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html lang="en" className={`${display.variable} ${body.variable}`}>
      <body>{children}</body>
    </html>
  );
}
