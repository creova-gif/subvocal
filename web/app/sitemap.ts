import type { MetadataRoute } from "next";

const BASE = process.env.SUBVOCAL_SITE_URL ?? "https://subvocal.example";

export default function sitemap(): MetadataRoute.Sitemap {
  return ["", "/product", "/docs", "/pilot", "/privacy", "/terms"].map(
    (path) => ({
      url: `${BASE}${path}`,
      lastModified: new Date("2026-12-27"),
    }),
  );
}
