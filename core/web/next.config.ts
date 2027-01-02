import path from "node:path";
import type { NextConfig } from "next";

// Trên máy chủ thật, Caddy chuyển /api tới máy chủ API. Trên máy lập trình thì web tự chuyển.
const api = process.env.LECTURE_DEV_API;

const config: NextConfig = {
  // Gốc là cả repo, vì bản triển khai nạp giao diện package ở ngoài core/.
  turbopack: { root: path.resolve(import.meta.dirname, "../..") },
  // Không để `next dev` tự ghi AGENTS.md vào repo; quy ước của dự án ở CLAUDE.md.
  agentRules: false,
  experimental: { agentUpgrade: false },
  rewrites: async () => (api ? [{ source: "/api/:path*", destination: `${api}/api/:path*` }] : []),
};

export default config;
