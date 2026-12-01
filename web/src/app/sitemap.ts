import type { MetadataRoute } from "next";
import { ALL_DOCS, docHref } from "@/lib/docs-nav";
import { SITE } from "@/lib/site";

export default function sitemap(): MetadataRoute.Sitemap {
  const lastModified = new Date();

  return [
    {
      url: SITE.url,
      lastModified,
      changeFrequency: "weekly",
      priority: 1,
    },
    {
      url: `${SITE.url}/demo`,
      lastModified,
      changeFrequency: "weekly",
      priority: 0.9,
    },
    ...ALL_DOCS.map((d) => ({
      url: `${SITE.url}${docHref(d.slug)}`,
      lastModified,
      changeFrequency: "weekly" as const,
      priority: d.slug ? 0.7 : 0.9,
    })),
    {
      url: `${SITE.url}/privacy`,
      lastModified,
      changeFrequency: "yearly",
      priority: 0.3,
    },
    {
      url: `${SITE.url}/terms`,
      lastModified,
      changeFrequency: "yearly",
      priority: 0.3,
    },
  ];
}
