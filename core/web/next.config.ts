import path from "node:path";
import type { NextConfig } from "next";

const config: NextConfig = {
  // Gốc là cả repo, vì bản triển khai nạp giao diện package ở ngoài core/.
  turbopack: { root: path.resolve(import.meta.dirname, "../..") },
};

export default config;
