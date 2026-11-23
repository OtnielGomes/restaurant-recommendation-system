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
  const bar = page.getByRole("banner");
  await expect(page.getByText("Vendo como")).toHaveCount(0);
  await expect(bar).toContainText("Ver o feed de");
  await expect(bar).toContainText("· em");
  await expect(bar.locator("span").filter({ hasText: "· em" }).locator("select[name='session_district_id']")).toHaveCount(1);
  await expect(bar).toHaveCSS("background-color", "rgb(255, 255, 255)");
  await expect(page.getByRole("heading", { level: 1 })).toHaveText(name);
  await expect(page.getByText(`Entrega em ${district}`)).toBeVisible();
  await expect(page.getByText(/bairro/i)).toHaveCount(0);
  await expect(page.locator("#feed")).toBeVisible();
  await expect(page.getByRole("link", { name: "Pular para o feed" })).toHaveAttribute("href", "#feed");
});

test("a cuisine token sets the filter and its chip removes it", async ({ page }) => {
  await page.goto("/");
  const cozinhas = page.getByRole("heading", { name: "Cozinhas" }).locator("xpath=..");
  const token = cozinhas.getByRole("link").first();
  const href = await token.getAttribute("href");
  const cuisine = new URL(href ?? "", "http://localhost").searchParams.get("cuisine") ?? "";
  const visible = (await token.innerText()).trim();
  await token.click();
  await expect(page).toHaveURL(new RegExp(`[?&]cuisine=${cuisine}(?:&|$)`));
  await expect(cozinhas.getByRole("link", { name: visible, exact: true })).toBeVisible();
  await cozinhas.getByRole("link", { name: visible, exact: true }).click();
  await expect(page).not.toHaveURL(/[?&]cuisine=/);
  await cozinhas.getByRole("link", { name: visible, exact: true }).click();
  await expect(page).toHaveURL(new RegExp(`[?&]cuisine=${cuisine}(?:&|$)`));
  const chip = page.getByRole("link", { name: "Remover cozinha" });
  await expect(chip).toBeVisible();
  await chip.click();
  await expect(page).not.toHaveURL(/[?&]cuisine=/);
  await expect(chip).toHaveCount(0);
});

test("an active filter is a chip that removes it", async ({ page }) => {
  await page.goto("/?minimum_rating=4");
  const chip = page.getByRole("link", { name: "Remover nota média mínima" });
  await expect(chip).toBeVisible();
  await expect(chip).toContainText("×");
  await chip.click();
  await expect(page).not.toHaveURL(/minimum_rating/);
  await expect(chip).toHaveCount(0);
});

test("filters start open when one is active", async ({ page }) => {
  await page.goto("/?consumer_id=1&session_district_id=1&cuisine=arabe");
  await expect(page.locator("select[name='cuisine']")).toBeVisible();
  await page.goto("/?consumer_id=1&session_district_id=1");
  await expect(page.locator("select[name='cuisine']")).toBeHidden();
});

test("a filter summary shows a hover state", async ({ page }) => {
  await page.goto("/");
  const summary = page.getByRole("button", { name: "Filtros" });
  await summary.hover();
  await expect(summary).toHaveCSS("text-decoration-line", "underline");
});

test("applying a filter without JavaScript reloads the feed", async ({ browser }) => {
  const context = await browser.newContext({ javaScriptEnabled: false });
  const page = await context.newPage();
  await page.goto("/?consumer_id=1&session_district_id=1");
  await page.getByRole("button", { name: "Filtros" }).click();
  await page.locator("select[name='cuisine']").selectOption("arabe");
  await page.getByRole("button", { name: "Aplicar filtros" }).click();
  await expect(page).toHaveURL(/[?&]cuisine=arabe(?:&|$)/);
  const chip = page.getByRole("link", { name: "Remover cozinha: árabe" });
  await expect(chip).toBeVisible();
  await expect(chip).toContainText("×");
  await context.close();
});

test("the destaque names the restaurant and the discount", async ({ page }) => {
  await page.goto("/?consumer_id=1&session_district_id=1");
  const band = page.locator("#feed article");
  const heading = band.getByRole("heading");
  const stamp = band.getByText(/\d+% de desconto/);
  await expect(band.getByText("Destaque", { exact: true })).toBeVisible();
  await expect(heading).toHaveText("Cantina da Esquina");
  await expect(stamp).toBeVisible();
  await expect(heading).toHaveCSS("font-family", /Literata/);
  const headingSize = await heading.evaluate((element) => parseFloat(getComputedStyle(element).fontSize));
  const stampSize = await stamp.evaluate((element) => parseFloat(getComputedStyle(element).fontSize));
  expect(headingSize).toBeGreaterThan(stampSize);
  const background = await band.evaluate((element) => getComputedStyle(element).backgroundColor);
  expect(background === "rgba(0, 0, 0, 0)" || background === "rgb(255, 247, 244)").toBe(true);
  await expect(stamp).toHaveCSS("background-color", "rgba(0, 0, 0, 0)");
  await expect(stamp).toHaveCSS("border-top-color", "rgb(159, 29, 29)");
  await expect(band.locator("img")).toHaveCount(0);
});

test("a restaurant row labels the rating, the time, and the price band", async ({ page }) => {
  await page.goto("/?consumer_id=1&session_district_id=1");
  const section = page.getByRole("heading", { name: "Para você" }).locator("xpath=..");
  const mesa = section.getByRole("listitem").filter({ hasText: "Mesa da Praça" });
  await expect(mesa).toContainText("nota 4,7 · 69 min · faixa média");
  await expect(mesa.getByText("Você já pediu aqui")).toHaveCSS("font-style", "italic");
  await expect(mesa).not.toContainText("Entrega grátis");
  await expect(mesa).not.toContainText("Aceita vale-refeição");
  await expect(mesa).toHaveCSS("background-color", "rgb(255, 255, 255)");
  const casa = section.getByRole("listitem").filter({ hasText: "Casa da Praça" });
  await expect(casa).toContainText("nota 3,1 · 51 min · faixa alta");
  await expect(casa).toContainText("Entrega grátis · Aceita vale-refeição");
  const atelie = section.getByRole("listitem").filter({ hasText: "Ateliê do Largo" });
  await expect(atelie).toContainText("Aceita vale-refeição");
  await expect(atelie).not.toContainText("Entrega grátis");
});

test("phone rails peek ahead and desktop restaurants stack", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto("/?consumer_id=1&session_district_id=1");
  await expect(page.getByRole("heading", { name: "Para você" })).toHaveCSS("text-wrap", "balance");
  const list = page.getByRole("heading", { name: "Para você" }).locator("xpath=../ul");
  await expect(list).toHaveCSS("scroll-snap-type", "x mandatory");
  const endSpace = await list.evaluate((element) => parseFloat(getComputedStyle(element).paddingInlineEnd));
  expect(endSpace).toBeGreaterThan(0);
  const railBox = await list.boundingBox();
  const peek = await list.getByRole("listitem").nth(1).boundingBox();
  expect(railBox).not.toBeNull();
  expect(peek).not.toBeNull();
  expect(peek!.x).toBeLessThan((railBox?.x ?? 0) + (railBox?.width ?? 0));
  expect(peek!.x + peek!.width).toBeGreaterThan((railBox?.x ?? 0) + (railBox?.width ?? 0));

  await page.setViewportSize({ width: 1280, height: 900 });
  const first = await list.getByRole("listitem").nth(0).boundingBox();
  const second = await list.getByRole("listitem").nth(1).boundingBox();
  expect(second!.y).toBeGreaterThan((first?.y ?? 0) + (first?.height ?? 0) - 1);
  const cuisines = page.getByRole("heading", { name: "Cozinhas" }).locator("xpath=../ul");
  const left = await cuisines.getByRole("listitem").nth(0).boundingBox();
  const right = await cuisines.getByRole("listitem").nth(1).boundingBox();
  expect(Math.abs((left?.y ?? 0) - (right?.y ?? 0))).toBeLessThan(8);
});

test("a cuisine name is accented and sits below its illustration", async ({ page }) => {
  await page.goto("/?consumer_id=1&session_district_id=1");
  const link = page.getByRole("heading", { name: "Cozinhas" }).locator("xpath=..").getByRole("link", { name: "saudável", exact: true });
  await expect(link).toHaveAttribute("href", /[?&]cuisine=saudavel(?:&|$)/);
  const image = link.locator("img");
  const name = link.getByText("saudável", { exact: true });
  const imageBox = await image.boundingBox();
  const nameBox = await name.boundingBox();
  expect(imageBox).not.toBeNull();
  expect(nameBox).not.toBeNull();
  expect(nameBox!.y).toBeGreaterThanOrEqual((imageBox?.y ?? 0) + (imageBox?.height ?? 0) - 1);
});

test("the active cuisine is outlined and the others stay available", async ({ page }) => {
  await page.goto("/?consumer_id=1&session_district_id=1&cuisine=saudavel");
  const section = page.getByRole("heading", { name: "Cozinhas" }).locator("xpath=..");
  const current = section.getByRole("link", { name: "saudável", exact: true });
  await expect(current).toHaveAttribute("aria-current", "true");
  await expect(current.locator("img")).toHaveCSS("outline-color", "rgb(159, 29, 29)");
  const other = section.getByRole("link", { name: "mexicana", exact: true });
  await expect(other).toBeVisible();
  await expect(other).not.toHaveAttribute("aria-current", "true");
});

test("a cuisine link shows a hover state", async ({ page }) => {
  await page.goto("/?consumer_id=1&session_district_id=1");
  const link = page.getByRole("heading", { name: "Cozinhas" }).locator("xpath=..").getByRole("link", { name: "saudável", exact: true });
  await link.hover();
  await expect(link.getByText("saudável")).toHaveCSS("text-decoration-line", "underline");
});

test("cuisine tokens and dish cards show a fixed illustration", async ({ page }) => {
  await page.goto("/");
  const token = page.getByRole("heading", { name: "Cozinhas" }).locator("xpath=..").locator("img").first();
  await expect(token).toHaveAttribute("alt", "");
  await expect(token).toHaveAttribute("width", "96");
  await expect(token).toHaveAttribute("height", "96");
  const dish = page.getByRole("heading", { name: "Seus pratos" }).locator("xpath=..").locator("img").first();
  await expect(dish).toHaveAttribute("alt", "");
  await expect(dish).toHaveAttribute("width", "40");
  await expect(dish).toHaveAttribute("height", "40");
  await expect(page.locator("#feed article img")).toHaveCount(0);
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
