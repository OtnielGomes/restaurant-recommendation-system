import type { MetadataRoute } from "next";

import { readSiteUrl } from "./site";

export default async function robots(): Promise<MetadataRoute.Robots> {
  const site = await readSiteUrl();
  return {
    rules: { userAgent: "*", allow: "/" },
    sitemap: `${site}/sitemap.xml`,
  };
}
