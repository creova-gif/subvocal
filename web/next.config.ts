import { dirname } from "node:path";
import { fileURLToPath } from "node:url";
import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  output: "standalone",
  turbopack: {
    // pin the workspace root so stray lockfiles above the repo don't
    // confuse root inference (Next warns and picks the parent dir)
    root: dirname(fileURLToPath(import.meta.url)),
  },
};

export default nextConfig;
