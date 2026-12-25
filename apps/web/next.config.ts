import type { NextConfig } from "next";

const config: NextConfig = {
  output: "standalone",
  turbopack: { root: import.meta.dirname },
  // The browser only talks to this site, which keeps the session cookie first-party. API_URL is read at build time.
  rewrites: async () => [{ source: "/api/:path*", destination: `${process.env.API_URL ?? "http://localhost:8000"}/api/:path*` }],
};
export default config;
