import type { MetadataRoute } from "next";

export default function manifest(): MetadataRoute.Manifest {
  return {
    id: "/",
    name: "RateFreak",
    short_name: "RateFreak",
    description: "Your home for movies, TV, music, games, and the collections you create.",
    lang: "en",
    start_url: "/",
    scope: "/",
    display: "standalone",
    background_color: "#1c1b19",
    theme_color: "#1c1b19",
    prefer_related_applications: false,
    icons: [
      { src: "/icons/ratefreak-192.png", sizes: "192x192", type: "image/png", purpose: "any" },
      { src: "/icons/ratefreak-512.png", sizes: "512x512", type: "image/png", purpose: "any" },
      { src: "/icons/ratefreak-maskable-512.png", sizes: "512x512", type: "image/png", purpose: "maskable" },
    ],
  };
}
