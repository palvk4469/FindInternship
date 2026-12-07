import type { MetadataRoute } from "next";

const PUBLIC_PATHS = [
  "",
  "/internships",
  "/try",
  "/reviews",
  "/support",
  "/extension",
  "/programs",
  "/paths",
  "/check",
  "/tools/match",
  "/privacy",
];

export default function sitemap(): MetadataRoute.Sitemap {
  const base = (process.env.APP_URL || "http://localhost:3000").replace(/\/+$/, "");
  return PUBLIC_PATHS.map((path, index) => ({
    url: `${base}${path || "/"}`,
    changeFrequency: path === "/internships" || path === "" ? "daily" : "weekly",
    priority: index === 0 ? 1 : path === "/internships" || path === "/try" ? 0.9 : 0.7,
  }));
}
