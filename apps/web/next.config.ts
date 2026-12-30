import type { NextConfig } from "next";

// The desktop app has no Node server, so it ships plain exported files.
const desktop = process.env.DESKTOP_BUILD === "1";

const nextConfig: NextConfig = {
  ...(desktop
    ? { output: "export" as const, trailingSlash: true }
    : { cacheComponents: true, partialPrefetching: true }),
  turbopack: {
    rules: {
      "*.css": {
        loaders: ["@tailwindcss/turbopack"],
        as: "*.css",
      },
    },
  },
};

export default nextConfig;
