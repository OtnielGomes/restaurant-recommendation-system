import { expect, test } from "@playwright/test";

test("first HTML holds the first consumer feed with JavaScript off", async ({ browser }) => {
  const context = await browser.newContext({ javaScriptEnabled: false });
  const page = await context.newPage();
  const apiCalls: string[] = [];
  page.on("request", (request) => {
    if (request.url().includes(":8000")) apiCalls.push(request.url());
  });
  await page.goto("/");
  const consumer = page.locator("select[name='consumer_id']");
  const firstValue = await consumer.locator("option").first().getAttribute("value");
  await expect(consumer).toHaveValue(firstValue ?? "");
  await expect(page.locator("h2").first()).toBeVisible();
  expect(apiCalls).toEqual([]);
  await context.close();
});

test("changing the consumer reloads that consumer session district", async ({ page }) => {
  await page.goto("/");
  const consumer = page.locator("select[name='consumer_id']");
  const second = consumer.locator("option").nth(1);
  const consumerId = await second.getAttribute("value");
  const districtId = await second.getAttribute("data-session-district");
  await consumer.selectOption(consumerId ?? "");
  await expect(page).toHaveURL(new RegExp(`consumer_id=${consumerId}`));
  await expect(page).toHaveURL(new RegExp(`session_district_id=${districtId}`));
  await expect(page.locator("select[name='session_district_id']")).toHaveValue(districtId ?? "");
});

test("changing the district reloads the feed", async ({ page }) => {
  await page.goto("/");
  const district = page.locator("select[name='session_district_id']");
  const current = await district.inputValue();
  const values = await district.locator("option").evaluateAll((options) =>
    options.map((option) => (option as HTMLOptionElement).value),
  );
  const next = values.find((value) => value !== current);
  await district.selectOption(next ?? "");
  await expect(page).toHaveURL(new RegExp(`session_district_id=${next}`));
  await expect(district).toHaveValue(next ?? "");
});

test("minimum rating 5 and one minute of delivery shows the empty feed", async ({ page }) => {
  await page.goto("/");
  await page.locator("input[name='minimum_rating']").fill("5");
  await page.locator("input[name='maximum_delivery_minutes']").fill("1");
  await page.getByRole("button", { name: "Ver o feed" }).click();
  await expect(page.getByText("Nenhuma seção neste feed.")).toBeVisible();
  await expect(page.getByRole("link", { name: "Limpar os filtros" })).toBeVisible();
});

test("an unknown consumer says what to do next", async ({ page }) => {
  await page.goto("/?consumer_id=999");
  await expect(page.getByText("Escolha um consumidor da lista e tente de novo.")).toBeVisible();
  await expect(page.locator("select[name='consumer_id']")).toHaveValue("999");
});
