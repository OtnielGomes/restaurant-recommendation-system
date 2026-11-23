import type { MetadataRoute } from "next";

import { readSiteUrl } from "./site";

export default async function sitemap(): Promise<MetadataRoute.Sitemap> {
  const site = await readSiteUrl();
  return [{ url: site }];
}
