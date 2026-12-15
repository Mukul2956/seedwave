import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  devIndicators: false,
  cacheComponents: true,
  partialPrefetching: true,
  // Read from disk when a link is shared. See lib/share.ts and app/card.
  outputFileTracingIncludes: { "/": ["./public/map.json"], "/card": ["./public/map.json", "./app/card/*.{jpg,ttf}"] },
  turbopack: {
    root: import.meta.dirname,
    rules: {
      "*.css": {
        loaders: ["@tailwindcss/turbopack"],
        as: "*.css",
      },
    },
  },
};

export default nextConfig;
