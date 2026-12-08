import type { MetadataRoute } from "next";

/** Lets students add FindIntern to their home screen and open it like an app. */
export default function manifest(): MetadataRoute.Manifest {
  return {
    name: "FindIntern",
    short_name: "FindIntern",
    description: "Internships and fresher jobs matched to your resume, with honest tailored applications.",
    start_url: "/dashboard",
    scope: "/",
    display: "standalone",
    background_color: "#f2f2f7",
    theme_color: "#f2f2f7",
    icons: [
      { src: "/icons/icon-192.png", sizes: "192x192", type: "image/png" },
      { src: "/icons/icon-512.png", sizes: "512x512", type: "image/png" },
      { src: "/icons/maskable-512.png", sizes: "512x512", type: "image/png", purpose: "maskable" },
    ],
  };
}
