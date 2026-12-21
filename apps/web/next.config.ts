import type { NextConfig } from "next";

const config: NextConfig = {
  devIndicators: false,
  async rewrites() {
    const origin = process.env.SUBAKTI_API_ORIGIN ?? "http://127.0.0.1:8000";
    const api = new URL(origin);
    if (!["https:", "http:"].includes(api.protocol) || api.origin !== origin.replace(/\/$/, ""))
      throw new Error("SUBAKTI_API_ORIGIN harus berupa origin HTTP(S) tanpa path");
    return [{ source: "/api/:path*", destination: api.origin + "/api/:path*" }];
  },
  agentRules: false,
  experimental: { agentUpgrade: false },
  turbopack: { root: process.cwd() },
};

export default config;
