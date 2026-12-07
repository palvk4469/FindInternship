import type { MetadataRoute } from "next";

const base = (process.env.APP_URL || "http://localhost:3000").replace(/\/+$/, "");

export default function robots(): MetadataRoute.Robots {
  return {
    rules: {
      userAgent: "*",
      allow: [
        "/$",
        "/internships",
        "/try",
        "/reviews",
        "/support",
        "/privacy",
        "/check",
        "/programs",
        "/tools/match",
        "/paths",
        // The link preview image, and the scripts and styles pages need to render.
        "/opengraph-image",
        "/icon.svg",
        "/_next/",
      ],
      disallow: "/",
    },
    sitemap: `${base}/sitemap.xml`,
  };
}
