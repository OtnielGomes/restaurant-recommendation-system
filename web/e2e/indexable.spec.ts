import { expect, test } from "@playwright/test";

const TITLE = "Feed de um consumidor";
const DESCRIPTION =
  "O visitante escolhe o consumidor e o distrito. A página mostra o feed da sessão, com destaque, restaurantes, pratos e cozinhas.";

function canonicalOrigin(): string {
  const site = process.env.SITE_URL ?? process.env.PLAYWRIGHT_BASE_URL ?? "http://localhost:3000";
  return site.replace(/\/$/, "");
}

test("the head describes the page and canonicalizes without query parameters", async ({ page }) => {
  const response = await page.goto("/?consumer_id=1&session_district_id=2");
  expect(response?.headers()["x-powered-by"]).toBeUndefined();
  await expect(page).toHaveTitle(TITLE);
  await expect(page.locator('meta[name="description"]')).toHaveAttribute("content", DESCRIPTION);
  await expect(page.locator('meta[property="og:title"]')).toHaveAttribute("content", TITLE);
  await expect(page.locator('meta[property="og:description"]')).toHaveAttribute("content", DESCRIPTION);
  await expect(page.locator('link[rel="canonical"]')).toHaveAttribute("href", canonicalOrigin());
  await expect(page.locator('script[type="application/ld+json"]')).toHaveCount(0);
});

test("robots.txt allows crawling and points at the sitemap", async ({ request }) => {
  const response = await request.get("/robots.txt");
  expect(response.status()).toBe(200);
  const body = await response.text();
  expect(body).toContain("Allow: /");
  expect(body).toContain(`Sitemap: ${canonicalOrigin()}/sitemap.xml`);
});

test("sitemap.xml lists only the canonical URL", async ({ request }) => {
  const response = await request.get("/sitemap.xml");
  expect(response.status()).toBe(200);
  const body = await response.text();
  const locations = [...body.matchAll(/<loc>([^<]+)<\/loc>/g)].map((match) => match[1]);
  expect(locations).toEqual([canonicalOrigin()]);
});
