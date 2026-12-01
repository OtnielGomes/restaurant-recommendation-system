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
  await page.locator("summary").filter({ hasText: "Filtros" }).click();
  await page.locator("input[name='minimum_rating']").fill("5");
  await page.locator("input[name='maximum_delivery_minutes']").fill("1");
  await page.getByRole("button", { name: "Aplicar filtros" }).click();
  await expect(page.getByText("Nenhuma seção neste feed.")).toBeVisible();
  await expect(page.getByRole("link", { name: "Limpar os filtros" })).toBeVisible();
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("Feed de um consumidor");
});

test("the session header stays in view while the page scrolls", async ({ page }) => {
  await page.setViewportSize({ width: 1280, height: 700 });
  await page.goto("/?consumer_id=1&session_district_id=1");
  const bar = page.getByRole("banner");
  await expect(bar).toHaveCSS("background-color", "rgb(255, 255, 255)");
  await expect(bar.locator("img")).toHaveCount(0);

  const feed = page.locator("#feed");
  const feedBefore = await feed.boundingBox();
  await page.evaluate(() => window.scrollTo(0, 900));

  await expect(page.locator("select[name='consumer_id']")).toBeInViewport({ ratio: 1 });
  await expect(page.locator("select[name='session_district_id']")).toBeInViewport({ ratio: 1 });
  await expect(page.getByRole("heading", { level: 1 })).not.toBeInViewport();
  await expect(page.getByText(/^Entrega em /)).toHaveCount(0);
  await expect(page.getByRole("textbox", { name: "O que gostaria de comer hoje?" })).not.toBeInViewport();
  const feedAfter = await feed.boundingBox();
  expect(feedAfter!.y).toBeLessThan((feedBefore?.y ?? 0) - 100);

  const skip = page.getByRole("link", { name: "Pular para o feed" });
  await skip.focus();
  await expect(skip).toBeInViewport({ ratio: 1 });
  const skipBox = await skip.boundingBox();
  const barBox = await bar.boundingBox();
  expect(skipBox).not.toBeNull();
  expect(barBox).not.toBeNull();
  expect(skipBox!.y + skipBox!.height).toBeLessThanOrEqual(barBox!.y + 1);
  const skipReceivesThePoint = await skip.evaluate((element) => {
    const box = element.getBoundingClientRect();
    const target = document.elementFromPoint(box.left + box.width / 2, box.top + box.height / 2);
    return element.contains(target);
  });
  expect(skipReceivesThePoint).toBe(true);

  await page.goto("/#feed");
  const jumpedFeed = await page.locator("#feed").boundingBox();
  const jumpedBar = await bar.boundingBox();
  expect(jumpedFeed!.y).toBeGreaterThanOrEqual(jumpedBar!.y + jumpedBar!.height - 1);

  const field = page.getByRole("textbox", { name: "O que gostaria de comer hoje?" });
  await page.evaluate(() => window.scrollTo(0, 900));
  await field.focus();
  const fieldBox = await field.boundingBox();
  const focusedBar = await bar.boundingBox();
  expect(fieldBox!.y).toBeGreaterThanOrEqual(focusedBar!.y + focusedBar!.height - 1);

  await page.setViewportSize({ width: 320, height: 700 });
  await page.goto("/#feed");
  const narrowFeed = await page.locator("#feed").boundingBox();
  const narrowBar = await bar.boundingBox();
  expect(narrowFeed!.y).toBeGreaterThanOrEqual(narrowBar!.y + narrowBar!.height - 1);
});

test("the heading stays the feed and the bar names the session", async ({ page }) => {
  await page.goto("/");
  const name = await page.locator("select[name='consumer_id'] option:checked").innerText();
  const district = await page.locator("select[name='session_district_id'] option:checked").innerText();
  const bar = page.getByRole("banner");
  await expect(page.getByText("Vendo como")).toHaveCount(0);
  await expect(bar).toContainText("Ver o feed de");
  await expect(bar.getByText("em", { exact: true })).toBeVisible();
  await expect(bar).not.toContainText("·");
  await expect(bar.locator("img")).toHaveCount(0);
  await expect(bar.locator("select[name='consumer_id']")).toBeVisible();
  await expect(bar.locator("select[name='session_district_id']")).toBeVisible();
  await expect(bar).toHaveCSS("background-color", "rgb(255, 255, 255)");
  await expect(bar).toHaveCSS("font-family", /Source Sans 3/);
  const heading = page.getByRole("heading", { level: 1 });
  await expect(heading).toHaveText("Feed de um consumidor");
  await expect(heading).not.toHaveText(name);
  await expect(heading).toHaveCSS("font-family", /Literata/);
  await expect(page.getByText(`Entrega em ${district}`)).toHaveCount(0);
  await expect(page.getByText(/^Entrega em /)).toHaveCount(0);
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
  await expect(chip).toContainText("nota média a partir de 4");
  await expect(chip).toContainText("×");
  await chip.hover();
  await expect(chip).toHaveCSS("background-color", "rgb(243, 214, 208)");
  await chip.click();
  await expect(page).not.toHaveURL(/minimum_rating/);
  await expect(chip).toHaveCount(0);
});

test("filters stay closed on arrival with and without chips", async ({ page }) => {
  await page.goto(
    "/?consumer_id=1&session_district_id=1&cuisine=arabe&minimum_rating=4&price_band=media&already_ordered=true&maximum_delivery_minutes=25&sort=delivery_time&free_delivery=true&meal_voucher=true&keyword=massa&frase=almoço%20rápido%20no%20Itaim%20com%20muita%20pressa%20e%20pouco%20tempo",
  );
  await expect(page.locator("select[name='cuisine']")).toBeHidden();
  await expect(page.getByRole("button", { name: "Filtros", exact: true })).toHaveCount(0);
  const summary = page.locator("summary").filter({ hasText: "Filtros" });
  await expect(summary).toBeVisible();
  await expect(summary.locator("xpath=..")).toHaveJSProperty("open", false);
  const closedMark = await summary.locator("[aria-hidden='true']").evaluate((element) => getComputedStyle(element, "::before").content);
  expect(closedMark).toContain("▸");
  await expect(page.getByRole("link", { name: "Remover faixa de preço" })).toHaveCount(0);
  await expect(page.getByText("Faixa de preço")).toHaveCount(0);
  await expect(page.getByRole("link", { name: "Remover nota média mínima" })).toContainText("nota média a partir de 4");
  await expect(page.getByRole("link", { name: "Remover já pedido" })).toContainText("já pedido");
  const orderChip = page.getByRole("link", { name: "Remover ordenação" });
  await expect(orderChip).toContainText("ordenar por tempo de entrega");
  await expect(orderChip.locator("span").first()).not.toHaveCSS("text-overflow", "ellipsis");
  expect(await orderChip.locator("span").first().evaluate((element) => element.scrollWidth <= element.clientWidth + 1)).toBe(true);
  await expect(page.getByRole("link", { name: "Remover tempo máximo de entrega" })).toContainText("até 25 min");
  await expect(page.getByRole("link", { name: "Remover entrega grátis" })).toContainText("Entrega grátis");
  await expect(page.getByRole("link", { name: "Remover vale-refeição" })).toContainText("vale-refeição");
  await expect(page.getByRole("link", { name: "Remover busca" })).toContainText("massa");
  await expect(page.getByRole("link", { name: "Remover cozinha: árabe" })).toContainText("árabe");
  const frase = page.getByRole("link", { name: "Remover o pedido" });
  await expect(frase).toContainText("almoço rápido no Itaim");
  await expect(frase.locator("span").first()).toHaveCSS("text-overflow", "ellipsis");
  await summary.click();
  await expect(summary.locator("xpath=..")).toHaveJSProperty("open", true);
  const openMark = await summary.locator("[aria-hidden='true']").evaluate((element) => getComputedStyle(element, "::before").content);
  expect(openMark).toContain("▾");
  await expect(page.locator("select[name='cuisine']")).toBeVisible();
  await page.goto("/?consumer_id=1&session_district_id=1");
  await expect(page.locator("select[name='cuisine']")).toBeHidden();
  await page.goto("/?consumer_id=1&session_district_id=1&already_ordered=false&price_band=baixa&sort=rating");
  await expect(page.locator("select[name='cuisine']")).toBeHidden();
  const freshChip = page.getByRole("link", { name: "Remover restaurante novo para o consumidor" });
  await expect(freshChip).toContainText("restaurante novo para o consumidor");
  await expect(freshChip.locator("span").first()).not.toHaveCSS("text-overflow", "ellipsis");
  expect(await freshChip.locator("span").first().evaluate((element) => element.scrollWidth <= element.clientWidth + 1)).toBe(true);
  await expect(page.getByRole("link", { name: "Remover faixa de preço" })).toHaveCount(0);
  await expect(page.locator("select[name='price_band']")).toHaveCount(0);
  await expect(page.getByRole("link", { name: "Remover ordenação" })).toContainText("ordenar por nota média");
});

test("a filter summary shows a hover state", async ({ page }) => {
  await page.goto("/");
  const summary = page.locator("summary").filter({ hasText: "Filtros" });
  await summary.hover();
  await expect(summary).toHaveCSS("text-decoration-line", "underline");
});

test("applying a filter without JavaScript reloads the feed", async ({ browser }) => {
  const context = await browser.newContext({ javaScriptEnabled: false });
  const page = await context.newPage();
  await page.goto("/?consumer_id=1&session_district_id=1");
  await page.locator("summary").filter({ hasText: "Filtros" }).click();
  await page.locator("select[name='cuisine']").selectOption("arabe");
  await page.getByRole("button", { name: "Aplicar filtros" }).click();
  await expect(page).toHaveURL(/[?&]cuisine=arabe(?:&|$)/);
  const chip = page.getByRole("link", { name: "Remover cozinha: árabe" });
  await expect(chip).toBeVisible();
  await expect(chip).toContainText("×");
  await context.close();
});

const SECTION_ORDER = ["Para você", "Seus pratos", "Mais pedidos", "Cozinhas"];

test("the destaque reads as the offer above Para você", async ({ page, request }) => {
  const response = await request.post("http://localhost:8000/feed", {
    data: { consumer_id: 1, session_district_id: 1 },
  });
  const feed = (await response.json()) as {
    destaque: { restaurant_name: string; discount_percent: number } | null;
    sections: { name: string }[];
  };
  const offer = feed.destaque;
  expect(offer).not.toBeNull();

  await page.goto("/?consumer_id=1&session_district_id=1");
  const heading = page.getByRole("heading", { name: "Destaque", exact: true });
  const paraVoce = page.getByRole("heading", { name: "Para você", exact: true });
  await expect(heading).toBeVisible();
  const headingBox = await heading.boundingBox();
  const paraBox = await paraVoce.boundingBox();
  expect(headingBox).not.toBeNull();
  expect(paraBox).not.toBeNull();
  expect(headingBox!.y).toBeLessThan(paraBox!.y);

  const band = heading.locator("xpath=..");
  await expect(band.getByRole("heading")).toHaveCount(1);
  const name = band.getByText(offer!.restaurant_name, { exact: true });
  const stamp = band.getByText(`${offer!.discount_percent}% de desconto`, { exact: true });
  await expect(name).toBeVisible();
  await expect(name).toHaveCSS("font-family", /Literata/);
  const nameSize = await name.evaluate((element) => parseFloat(getComputedStyle(element).fontSize));
  const stampSize = await stamp.evaluate((element) => parseFloat(getComputedStyle(element).fontSize));
  expect(nameSize).toBeGreaterThan(stampSize);
  await expect(stamp).toHaveCSS("font-variant-numeric", /tabular-nums/);
  await expect(stamp).toHaveCSS("background-color", "rgba(0, 0, 0, 0)");
  await expect(stamp).toHaveCSS("color", "rgb(255, 247, 244)");
  await expect(stamp).toHaveCSS("border-top-color", "rgb(255, 247, 244)");
  await expect(band).toHaveCSS("background-color", "rgb(204, 51, 51)");
  await expect(heading).toHaveCSS("color", "rgb(255, 247, 244)");
  await expect(name).toHaveCSS("color", "rgb(255, 247, 244)");
  await expect(band.locator("img")).toHaveCount(0);

  const shown = feed.sections.map((section) => section.name);
  let previous = -1;
  for (const sectionName of shown) {
    const index = SECTION_ORDER.indexOf(sectionName);
    expect(index).toBeGreaterThan(previous);
    previous = index;
  }
  await expect(page.locator("#feed section").getByRole("heading")).toHaveText(shown);
  for (const sectionName of shown) {
    const title = page.getByRole("heading", { name: sectionName, exact: true });
    await expect(title).toHaveCSS("background-color", "rgb(159, 29, 29)");
    await expect(title).toHaveCSS("color", "rgb(255, 247, 244)");
  }
});

test("a feed with no destaque shows no offer band", async ({ page, request }) => {
  const response = await request.post("http://localhost:8000/feed", {
    data: { consumer_id: 1, session_district_id: 2 },
  });
  const feed = (await response.json()) as { destaque: { restaurant_name: string; discount_percent: number } | null };
  expect(feed.destaque).toBeNull();

  await page.goto("/?consumer_id=1&session_district_id=2");
  await expect(page.getByRole("heading", { name: "Para você" })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Destaque", exact: true })).toHaveCount(0);
  await expect(page.getByText(/% de desconto/)).toHaveCount(0);
});

test("a restaurant row labels the rating and the time", async ({ page }) => {
  await page.goto("/?consumer_id=1&session_district_id=1&already_ordered=true");
  const section = page.getByRole("heading", { name: "Para você" }).locator("xpath=..");
  const first = section.getByRole("listitem").first();
  await expect(first.getByText(/^nota /)).toBeVisible();
  await expect(first.getByText(/ min$/)).toBeVisible();
  await expect(first.getByText(/^faixa /)).toHaveCount(0);
  const ordered = first.getByText("Você já pediu aqui");
  await expect(ordered).toHaveCSS("font-style", "normal");
  await expect(ordered).toHaveCSS("background-color", "rgb(243, 214, 208)");
  await expect(first).toHaveCSS("background-color", "rgb(255, 255, 255)");
});

const CUISINE_VISIBLE: Record<string, string> = {
  acai: "açaí",
  africana: "africana",
  arabe: "árabe",
  brasileira: "brasileira",
  chinesa: "chinesa",
  churrasco: "churrasco",
  coreana: "coreana",
  doces: "doces",
  francesa: "francesa",
  hamburguer: "hambúrguer",
  indiana: "indiana",
  italiana: "italiana",
  japonesa: "japonesa",
  lanches: "lanches",
  mariscos: "mariscos",
  mediterranea: "mediterrânea",
  mexicana: "mexicana",
  mineira: "mineira",
  nordestina: "nordestina",
  peruana: "peruana",
  pizza: "pizza",
  portuguesa: "portuguesa",
  saudavel: "saudável",
  vegetariana: "vegetariana",
};

const CUISINE_LINE: Record<string, string> = {
  "acai,doces": "açaí, doces",
  "churrasco": "churrasco",
  "churrasco,vegetariana": "churrasco, vegetariana",
  "coreana,italiana": "coreana, italiana",
  "coreana,mediterranea": "coreana, mediterrânea",
  "hamburguer,indiana": "hambúrguer, indiana",
  "lanches,saudavel": "lanches, saudável",
};

test("a restaurant card lists each cuisine under the name in response order", async ({ page, request }) => {
  const response = await request.post("http://localhost:8000/feed", {
    data: { consumer_id: 1, session_district_id: 1 },
  });
  const feed = (await response.json()) as {
    sections: {
      name: string;
      items: {
        kind: string;
        name: string;
        cuisines: string[];
        free_delivery: boolean;
        meal_voucher: boolean;
        already_ordered: boolean;
      }[];
    }[];
  };
  const restaurants = feed.sections.find((section) => section.name === "Para você")?.items.filter((item) => item.kind === "restaurant") ?? [];
  const several = restaurants.find((item) => (CUISINE_LINE[item.cuisines.join(",")] ?? "").includes(","));
  const single = restaurants.find((item) => item.cuisines.length === 1 && CUISINE_LINE[item.cuisines.join(",")]);
  const free = restaurants.find((item) => item.free_delivery && CUISINE_LINE[item.cuisines.join(",")]);
  const voucher = restaurants.find((item) => item.meal_voucher && CUISINE_LINE[item.cuisines.join(",")]);
  const ordered = restaurants.find((item) => item.already_ordered && CUISINE_LINE[item.cuisines.join(",")]);
  expect(several && single && free && voucher && ordered).toBeTruthy();

  await page.goto("/?consumer_id=1&session_district_id=1");
  const section = page.getByRole("heading", { name: "Para você" }).locator("xpath=..");
  const card = section.getByRole("listitem").filter({ hasText: several!.name });
  await expect(card.locator("p").nth(0)).toHaveText(several!.name);
  await expect(card.locator("p").nth(1)).toHaveText(CUISINE_LINE[several!.cuisines.join(",")]);
  await expect(card.getByText(/^nota /)).toBeVisible();
  await expect(card.getByText(/ min$/)).toBeVisible();
  await expect(card.getByText(/^faixa /)).toHaveCount(0);
  const still = card.locator("img");
  await expect(still).toHaveCount(1);
  await expect(still).toHaveAttribute("src", `/cuisines/${several!.cuisines[0]}.jpg`);
  await expect(still).toHaveAttribute("alt", "");
  await expect(still).toHaveAttribute("loading", "lazy");
  await expect(still).toHaveAttribute("width", "40");
  await expect(still).toHaveAttribute("height", "40");

  const one = section.getByRole("listitem").filter({ hasText: single!.name });
  await expect(one.locator("p").nth(1)).toHaveText(CUISINE_LINE[single!.cuisines.join(",")]);

  const freeLine = section.getByRole("listitem").filter({ hasText: free!.name }).getByText("Entrega grátis", { exact: true });
  await expect(freeLine).toHaveText("Entrega grátis");
  await expect(freeLine).toHaveCSS("background-color", "rgb(28, 107, 69)");
  await expect(freeLine).toHaveCSS("color", "rgb(255, 247, 244)");
  const voucherLine = section.getByRole("listitem").filter({ hasText: voucher!.name }).getByText("Aceita vale-refeição", { exact: true });
  await expect(voucherLine).toHaveText("Aceita vale-refeição");
  await expect(voucherLine).toHaveCSS("background-color", "rgb(138, 90, 18)");
  await expect(voucherLine).toHaveCSS("color", "rgb(255, 247, 244)");
  const orderedLine = section.getByRole("listitem").filter({ hasText: ordered!.name }).getByText("Você já pediu aqui", { exact: true });
  await expect(orderedLine).toHaveCSS("background-color", "rgb(243, 214, 208)");
  await expect(orderedLine).toHaveCSS("color", "rgb(59, 21, 21)");

  const mixed = feed.sections
    .map((part) => ({
      name: part.name,
      ordered: part.items.find((item) => item.kind === "restaurant" && item.already_ordered),
      fresh: part.items.find((item) => item.kind === "restaurant" && !item.already_ordered),
    }))
    .find((part) => part.ordered && part.fresh);
  expect(mixed?.ordered && mixed.fresh).toBeTruthy();
  const rail = page.getByRole("heading", { name: mixed!.name }).locator("xpath=../ul");
  const orderedBox = await rail.getByRole("listitem").filter({ hasText: mixed!.ordered!.name }).boundingBox();
  const freshBox = await rail.getByRole("listitem").filter({ hasText: mixed!.fresh!.name }).boundingBox();
  expect(orderedBox!.height).toBeCloseTo(freshBox!.height, 0);
});

test("a restaurant whose first cuisine has no still shows no image on that card", async ({ page, request }) => {
  const response = await request.post("http://localhost:8000/feed", {
    data: { consumer_id: 1, session_district_id: 1 },
  });
  const feed = (await response.json()) as {
    sections: { items: { kind: string; name: string; cuisines: string[] }[] }[];
  };
  const restaurants = feed.sections.flatMap((section) =>
    section.items
      .filter((item) => item.kind === "restaurant" && item.cuisines.length > 0)
      .map((item) => ({ ...item, section: section.name })),
  );
  expect(restaurants.length).toBeGreaterThan(0);

  await page.goto("/?consumer_id=1&session_district_id=1");
  for (const item of restaurants) {
    const still = await request.get(`http://localhost:3000/cuisines/${item.cuisines[0]}.jpg`);
    const card = page.getByRole("heading", { name: item.section }).locator("xpath=..").getByRole("listitem").filter({ hasText: item.name });
    if (still.ok()) {
      await expect(card.locator("img")).toHaveCount(1);
      await expect(card.locator("img")).toHaveAttribute("src", `/cuisines/${item.cuisines[0]}.jpg`);
      continue;
    }
    await expect(card.locator("img")).toHaveCount(0);
  }
});

test("Para você, Seus pratos, and Mais pedidos sit side by side at a phone width and at 1280px", async ({ page }) => {
  await page.goto("/?consumer_id=1&session_district_id=1");
  await expect(page.getByRole("heading", { name: "Para você" })).toHaveCSS("text-wrap", "balance");

  for (const width of [390, 1280]) {
    await page.setViewportSize({ width, height: 900 });
    for (const name of ["Para você", "Seus pratos", "Mais pedidos"]) {
      const list = page.getByRole("heading", { name }).locator("xpath=../ul");
      await expect(list).toHaveCSS("scroll-snap-type", "x mandatory");
      await expect(list).toHaveCSS("overflow-x", "auto");
      const railBox = await list.boundingBox();
      const first = await list.getByRole("listitem").nth(0).boundingBox();
      const second = await list.getByRole("listitem").nth(1).boundingBox();
      expect(railBox).not.toBeNull();
      expect(first).not.toBeNull();
      expect(second).not.toBeNull();
      expect(second!.x).toBeGreaterThan((first?.x ?? 0) + (first?.width ?? 0) - 1);
      expect(Math.abs((second?.y ?? 0) - (first?.y ?? 0))).toBeLessThan(2);
      expect((first?.x ?? 0) + (first?.width ?? 0)).toBeLessThanOrEqual((railBox?.x ?? 0) + (railBox?.width ?? 0) + 1);
      if (width === 1280) {
        expect((second?.x ?? 0) + (second?.width ?? 0)).toBeLessThanOrEqual((railBox?.x ?? 0) + (railBox?.width ?? 0) + 1);
      }
    }
  }

  await page.setViewportSize({ width: 390, height: 844 });
  const cuisines = page.getByRole("heading", { name: "Cozinhas" }).locator("xpath=../ul");
  await expect(cuisines).toHaveCSS("scroll-snap-type", "x mandatory");
  await expect(cuisines).toHaveCSS("overflow-x", "auto");
  const scrolls = await cuisines.evaluate((element) => element.scrollWidth > element.clientWidth);
  expect(scrolls).toBe(true);
});

test("a cuisine name sits below its illustration", async ({ page }) => {
  await page.goto("/?consumer_id=1&session_district_id=1");
  const link = page.getByRole("heading", { name: "Cozinhas" }).locator("xpath=..").getByRole("link").first();
  await expect(link).toHaveAttribute("href", /[?&]cuisine=/);
  const image = link.locator(".cuisine-art");
  const name = link.locator(".cuisine-name");
  const imageBox = await image.boundingBox();
  const nameBox = await name.boundingBox();
  expect(imageBox).not.toBeNull();
  expect(nameBox).not.toBeNull();
  expect(nameBox!.y).toBeGreaterThanOrEqual((imageBox?.y ?? 0) + (imageBox?.height ?? 0) - 1);
});

test("the active cuisine is outlined and the others stay available", async ({ page }) => {
  await page.goto("/?consumer_id=1&session_district_id=1");
  const section = page.getByRole("heading", { name: "Cozinhas" }).locator("xpath=..");
  const href = await section.getByRole("link").first().getAttribute("href");
  const cuisine = new URL(href ?? "", "http://localhost").searchParams.get("cuisine") ?? "";
  await page.goto(`/?consumer_id=1&session_district_id=1&cuisine=${cuisine}`);
  const current = section.locator("[aria-current='true']");
  await expect(current).toHaveCount(1);
  await expect(current.locator("img")).toHaveCSS("outline-color", "rgb(159, 29, 29)");
  await expect(section.getByRole("link")).not.toHaveCount(1);
  await expect(section.getByRole("link").nth(1)).not.toHaveAttribute("aria-current", "true");
});

test("a cuisine link shows a hover state", async ({ page }) => {
  await page.goto("/?consumer_id=1&session_district_id=1");
  const link = page.getByRole("heading", { name: "Cozinhas" }).locator("xpath=..").getByRole("link").first();
  await link.hover();
  await expect(link.locator(".cuisine-name")).toHaveCSS("text-decoration-line", "underline");
});

test("a dish row leads with the dish, then the cuisine, then a smaller restaurant", async ({ page, request }) => {
  const response = await request.post("http://localhost:8000/feed", {
    data: { consumer_id: 1, session_district_id: 1 },
  });
  const feed = (await response.json()) as {
    sections: { name: string; items: { kind: string; name: string; cuisine: string; restaurant_name: string }[] }[];
  };
  const dishes =
    feed.sections.find((section) => section.name === "Seus pratos")?.items.filter((item) => item.kind === "dish") ?? [];
  const dish = dishes.reduce((longest, item) => (item.name.length > longest.name.length ? item : longest));
  const visibleCuisine = CUISINE_VISIBLE[dish.cuisine];
  expect(dishes.length).toBeGreaterThan(1);
  expect(visibleCuisine).toBeTruthy();

  await page.goto("/?consumer_id=1&session_district_id=1");
  const section = page.getByRole("heading", { name: "Seus pratos" }).locator("xpath=..");
  const card = section.getByRole("listitem").filter({ hasText: dish.name });
  const name = card.locator("p").nth(0);
  const cuisine = card.locator("p").nth(1);
  const place = card.locator("p").nth(2);
  await expect(name).toHaveText(dish.name);
  await expect(name).toHaveCSS("font-family", /Literata/);
  await expect(cuisine).toHaveText(visibleCuisine!);
  await expect(place).toHaveText(dish.restaurant_name);
  const nameSize = await name.evaluate((element) => parseFloat(getComputedStyle(element).fontSize));
  const placeSize = await place.evaluate((element) => parseFloat(getComputedStyle(element).fontSize));
  expect(nameSize).toBeGreaterThan(placeSize);
  await expect(card).toHaveCSS("border-left-width", "0px");

  const still = card.locator("img");
  await expect(still).toHaveCount(1);
  await expect(still).toHaveAttribute("alt", "");
  await expect(still).toHaveAttribute("loading", "lazy");
  await expect(still).toHaveAttribute("width", "40");
  await expect(still).toHaveAttribute("height", "40");
  const stillBox = await still.boundingBox();
  expect(stillBox!.width).toBeCloseTo(40, 0);
  expect(stillBox!.height).toBeCloseTo(40, 0);
  const nameBesideStill = await name.boundingBox();
  expect(nameBesideStill!.x).toBeGreaterThan(stillBox!.x);

  for (const width of [390, 1280]) {
    await page.setViewportSize({ width, height: 900 });
    const list = section.locator("ul");
    await expect(list).toHaveCSS("scroll-snap-type", "x mandatory");
    const cardBox = await card.boundingBox();
    const nameBox = await name.boundingBox();
    const first = await list.getByRole("listitem").nth(0).boundingBox();
    const second = await list.getByRole("listitem").nth(1).boundingBox();
    expect(second!.x).toBeGreaterThan((first?.x ?? 0) + (first?.width ?? 0) - 1);
    expect(Math.abs((second?.y ?? 0) - (first?.y ?? 0))).toBeLessThan(2);
    expect((nameBox?.x ?? 0) + (nameBox?.width ?? 0)).toBeLessThanOrEqual((cardBox?.x ?? 0) + (cardBox?.width ?? 0) + 1);
    const fitted = await name.evaluate((element) => element.scrollWidth <= element.clientWidth + 1);
    expect(fitted).toBe(true);
  }

  await page.setViewportSize({ width: 390, height: 844 });
  const cozinhas = page.getByRole("heading", { name: "Cozinhas" }).locator("xpath=../ul");
  await expect(cozinhas).toHaveCSS("scroll-snap-type", "x mandatory");
  const token = cozinhas.locator("img").first();
  await expect(token).toHaveAttribute("alt", "");
  await expect(token).toHaveAttribute("loading", "lazy");
  await expect(token).toHaveAttribute("width", "96");
  await expect(token).toHaveAttribute("height", "96");
  const tokenBox = await token.boundingBox();
  expect(tokenBox!.width).toBeCloseTo(96, 0);
  expect(tokenBox!.height).toBeCloseTo(96, 0);

  await page.setViewportSize({ width: 1280, height: 900 });
  await expect(cozinhas).not.toHaveCSS("scroll-snap-type", "x mandatory");
  const desktopScrolls = await cozinhas.evaluate((element) => element.scrollWidth > element.clientWidth + 1);
  expect(desktopScrolls).toBe(false);
});

test("a dish card shows its cuisine as text, including beside a still", async ({ page, request }) => {
  const response = await request.post("http://localhost:8000/feed", {
    data: { consumer_id: 1, session_district_id: 1 },
  });
  const feed = (await response.json()) as {
    sections: { name: string; items: { kind: string; name: string; cuisine: string }[] }[];
  };
  const dishes =
    feed.sections.find((section) => section.name === "Seus pratos")?.items.filter((item) => item.kind === "dish") ?? [];
  const withStill = dishes.find((item) => item.cuisine === "saudavel");
  const indianaDish = dishes.find((item) => item.cuisine === "indiana");
  expect(withStill && indianaDish).toBeTruthy();

  await page.goto("/?consumer_id=1&session_district_id=1");
  const section = page.getByRole("heading", { name: "Seus pratos" }).locator("xpath=..");
  const illustrated = section.getByRole("listitem").filter({ hasText: withStill!.name });
  await expect(illustrated).toContainText("saudável");
  await expect(illustrated.locator("img")).toHaveAttribute("alt", "");
  await expect(illustrated.locator("img")).toHaveCount(1);
  const indianaCard = section.getByRole("listitem").filter({ hasText: indianaDish!.name });
  await expect(indianaCard).toContainText("indiana");
  await expect(indianaCard.locator("img")).toHaveAttribute("alt", "");
  await expect(indianaCard.locator("img")).toHaveAttribute("src", "/cuisines/indiana.jpg");
  await expect(page.locator("#feed article img")).toHaveCount(0);
});

test("a cuisine illustration appears on its token and on a dish of that cuisine", async ({ page, request }) => {
  const cuisine = "indiana";
  const response = await request.post("http://localhost:8000/feed", {
    data: { consumer_id: 1, session_district_id: 1, cuisine },
  });
  const feed = (await response.json()) as {
    sections: { name: string; items: { kind: string; name: string; cuisine: string }[] }[];
  };
  const items = feed.sections.flatMap((section) => section.items);
  const dish = items.find((item) => item.kind === "dish" && item.cuisine === cuisine);
  const token = items.find((item) => item.kind === "cuisine" && item.name === cuisine);
  expect(dish && token).toBeTruthy();

  await page.goto(`/?consumer_id=1&session_district_id=1&cuisine=${cuisine}`);
  const tokenImage = page
    .getByRole("heading", { name: "Cozinhas" })
    .locator("xpath=..")
    .getByRole("link", { name: "indiana", exact: true })
    .locator("img");
  await expect(tokenImage).toHaveAttribute("alt", "");
  await expect(tokenImage).toHaveAttribute("src", "/cuisines/indiana.jpg");
  await expect(tokenImage).toHaveAttribute("width", "96");
  await expect(tokenImage).toHaveAttribute("height", "96");

  const marker = page.locator("#feed li").filter({ hasText: dish!.name }).locator("img");
  await expect(marker).toHaveAttribute("alt", "");
  await expect(marker).toHaveAttribute("src", "/cuisines/indiana.jpg");
  await expect(marker).toHaveAttribute("width", "40");
  await expect(marker).toHaveAttribute("height", "40");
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
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("Feed de um consumidor");
  await expect(page.getByText("Escolha um consumidor da lista e tente de novo.")).toBeVisible();
  await expect(page.locator("select[name='consumer_id']")).toHaveValue("999");
  await expect(page.getByText(/^Entrega em /)).toHaveCount(0);
});

test("the frase field and both submits read as session actions", async ({ page, browser }) => {
  await page.goto("/");
  await page.locator("summary").filter({ hasText: "Filtros" }).click();
  const frase = page.getByRole("textbox", { name: "O que gostaria de comer hoje?" });
  await expect(frase).toHaveAttribute("placeholder", "almoço rápido no Itaim…");
  await expect(page.getByRole("textbox", { name: "Busca" })).not.toHaveAttribute("placeholder", /.+/);

  const rest = "rgb(159, 29, 29)";
  const light = "rgb(255, 247, 244)";
  for (const name of ["Ver opções", "Aplicar filtros"]) {
    const button = page.getByRole("button", { name, exact: true });
    await expect(button).toHaveAttribute("type", "submit");
    await expect(button).toHaveCSS("background-color", rest);
    await expect(button).toHaveCSS("color", light);
    await button.hover();
    const hover = await button.evaluate((element) => getComputedStyle(element).backgroundColor);
    expect(hover).not.toBe(rest);
    await page.mouse.down();
    const active = await button.evaluate((element) => getComputedStyle(element).backgroundColor);
    expect(active).not.toBe(rest);
    expect(active).not.toBe(hover);
    await page.mouse.up();
    await button.focus();
    const outline = await button.evaluate((element) => getComputedStyle(element).outlineColor);
    expect(outline).not.toBe(rest);
    const outlineWidth = await button.evaluate((element) => getComputedStyle(element).outlineWidth);
    expect(outlineWidth).not.toBe("0px");
  }

  const context = await browser.newContext({ javaScriptEnabled: false });
  const plain = await context.newPage();
  await plain.goto("/");
  await plain.getByRole("textbox", { name: "O que gostaria de comer hoje?" }).fill("pizza");
  await plain.getByRole("button", { name: "Ver opções", exact: true }).click();
  await expect(plain).toHaveURL(/frase=pizza/);
  await plain.locator("summary").filter({ hasText: "Filtros" }).click();
  await plain.getByRole("textbox", { name: "Busca" }).fill("massa");
  await plain.getByRole("button", { name: "Aplicar filtros", exact: true }).click();
  await expect(plain).toHaveURL(/keyword=massa/);
  await context.close();
});

test("a refused frase keeps the feed heading", async ({ page }) => {
  await page.goto(`/?frase=${encodeURIComponent("Meu CPF é 853.055.965-81")}`);
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("Feed de um consumidor");
  await expect(page.getByText("Pedido recusado. Reescreva a frase da sessão e veja as opções de novo.", { exact: true })).toBeVisible();
  await expect(page.getByText(/^Entrega em /)).toHaveCount(0);
});
