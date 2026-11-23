import AxeBuilder from "@axe-core/playwright";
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
  await page.getByRole("button", { name: "Filtros" }).click();
  await page.locator("input[name='minimum_rating']").fill("5");
  await page.locator("input[name='maximum_delivery_minutes']").fill("1");
  await page.getByRole("button", { name: "Aplicar filtros" }).click();
  await expect(page.getByText("Nenhuma seção neste feed.")).toBeVisible();
  await expect(page.getByRole("link", { name: "Limpar os filtros" })).toBeVisible();
});

test("the feed reads as that consumer delivery", async ({ page }) => {
  await page.goto("/");
  const name = await page.locator("select[name='consumer_id'] option:checked").innerText();
  const district = await page.locator("select[name='session_district_id'] option:checked").innerText();
  await expect(page.getByText("Vendo como")).toBeVisible();
  await expect(page.getByRole("heading", { level: 1 })).toHaveText(name);
  await expect(page.getByText(`Entrega em ${district}`)).toBeVisible();
  await expect(page.getByText(/bairro/i)).toHaveCount(0);
  await expect(page.locator("#feed")).toBeVisible();
  await expect(page.getByRole("link", { name: "Pular para o feed" })).toHaveAttribute("href", "#feed");
});

test("an active filter is a chip that removes it", async ({ page }) => {
  await page.goto("/?minimum_rating=4");
  const chip = page.getByRole("link", { name: "Remover nota média mínima" });
  await expect(chip).toBeVisible();
  await chip.click();
  await expect(page).not.toHaveURL(/minimum_rating/);
  await expect(chip).toHaveCount(0);
});

test("axe reports no serious or critical violation", async ({ page }) => {
  await page.goto("/");
  const results = await new AxeBuilder({ page }).analyze();
  const blocking = results.violations.filter((item) => item.impact === "serious" || item.impact === "critical");
  expect(blocking).toEqual([]);
});

test("an unknown consumer says what to do next", async ({ page }) => {
  await page.goto("/?consumer_id=999");
  await expect(page.getByText("Escolha um consumidor da lista e tente de novo.")).toBeVisible();
  await expect(page.locator("select[name='consumer_id']")).toHaveValue("999");
});
