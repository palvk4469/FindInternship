import type { MetadataRoute } from "next";

export default function robots(): MetadataRoute.Robots {
  return {
    rules: {
      userAgent: "*",
      allow: ["/$", "/privacy", "/check", "/programs", "/tools/match", "/paths"],
      disallow: "/",
    },
  };
}
