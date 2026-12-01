import { cuisineLabel } from "./cuisine-labels";
import { FeedForm, type ConsumerOption, type DistrictOption, type FeedQuery, type FilterChip } from "./feed-form";

const SECTION_LIMIT = 5;
const UNAVAILABLE = "Não foi possível mostrar este feed. Escolha um consumidor da lista e tente de novo.";

type RestaurantItem = {
  kind: "restaurant";
  restaurant_id: number;
  name: string;
  price_band: string;
  rating: number;
  delivery_minutes: number;
  free_delivery: boolean;
  cuisines: string[];
  meal_voucher: boolean;
  already_ordered: boolean;
};
type DishItem = { kind: "dish"; dish_id: number; name: string; restaurant_name: string; cuisine: string };
type CuisineItem = { kind: "cuisine"; name: string };
type FeedItem = RestaurantItem | DishItem | CuisineItem;
type SessionFeed = {
  destaque: { restaurant_name: string; discount_percent: number } | null;
  sections: { name: string; items: FeedItem[] }[];
  absence_sentence?: string;
};

const REFUSED = "Pedido recusado. Reescreva a frase da sessão e veja as opções de novo.";

type SearchParams = Record<string, string | string[] | undefined>;

export const dynamic = "force-dynamic";

export default async function Page({ searchParams }: { searchParams: Promise<SearchParams> }) {
  const query = await searchParams;
  const loaded = await loadCatalog();
  if (!loaded) {
    return (
      <FeedPage consumers={[]} districts={[]} cuisines={[]} query={blankQuery()} chips={[]} results={<Unavailable />} />
    );
  }

  const session = resolveSession(query, loaded.consumers, loaded.districts);
  if (!session) {
    return (
      <FeedPage
        consumers={loaded.consumers}
        districts={loaded.districts}
        cuisines={loaded.cuisines}
        query={rawQuery(query)}
        chips={chipsFor(query)}
        results={<Unavailable />}
      />
    );
  }

  const feed = await loadFeed(session.consumer, session.districtId, query);
  if (feed === "refused") {
    return (
      <FeedPage
        consumers={loaded.consumers}
        districts={loaded.districts}
        cuisines={loaded.cuisines}
        query={toQuery(session.consumer, session.districtId, query)}
        chips={chipsFor(query, session.consumer.consumer_id, session.districtId)}
        results={<p className="mt-8 text-[#3b1515]">{REFUSED}</p>}
      />
    );
  }
  if (!feed) {
    return (
      <FeedPage
        consumers={loaded.consumers}
        districts={loaded.districts}
        cuisines={loaded.cuisines}
        query={toQuery(session.consumer, session.districtId, query)}
        chips={chipsFor(query, session.consumer.consumer_id, session.districtId)}
        results={<Unavailable />}
      />
    );
  }

  const sections = feed.sections
    .map((section) => ({ ...section, items: section.items.slice(0, SECTION_LIMIT) }))
    .filter((section) => section.items.length > 0);

  return (
    <FeedPage
      consumers={loaded.consumers}
      districts={loaded.districts}
      cuisines={loaded.cuisines}
      query={toQuery(session.consumer, session.districtId, query)}
      chips={chipsFor(query, session.consumer.consumer_id, session.districtId)}
      results={
        <>
          {feed.absence_sentence ? <p className="mt-8 text-[#3b1515]">{feed.absence_sentence}</p> : null}
          {feed.destaque ? (
            <article className="border-b border-[#f3d6d0] pb-6">
              <h2 className="section-title text-2xl text-[#3b1515]">Destaque</h2>
              <p className="font-display mt-1 text-4xl break-words text-[#3b1515]">{feed.destaque.restaurant_name}</p>
              <p className="discount-stamp mt-3">{discountLabel(feed.destaque.discount_percent)}</p>
            </article>
          ) : null}
          {sections.length === 0 ? (
            <p className="mt-8 text-[#3b1515]">
              Nenhuma seção neste feed.{" "}
              <a className="control underline" href={clearFiltersHref(session.consumer.consumer_id, session.districtId)}>
                Limpar os filtros
              </a>
            </p>
          ) : (
            sections.map((section) => (
              <section key={section.name} className="mt-8">
                <h2 className="section-title text-2xl text-[#3b1515]">{section.name}</h2>
                <ul className={railClass(section)} tabIndex={0}>
                  {section.items.map((item) => (
                    <FeedCard
                      key={itemKey(item)}
                      item={item}
                      cuisineHref={
                        item.kind === "cuisine"
                          ? cuisineHref(query, session.consumer.consumer_id, session.districtId, item.name)
                          : undefined
                      }
                      cuisineActive={item.kind === "cuisine" && first(query.cuisine)?.toLowerCase() === item.name.toLowerCase()}
                    />
                  ))}
                </ul>
              </section>
            ))
          )}
        </>
      }
    />
  );
}

const wholeNumber = new Intl.NumberFormat("pt-BR", { maximumFractionDigits: 0 });

function discountLabel(discountPercent: number): string {
  return `${wholeNumber.format(discountPercent)}% de desconto`;
}
const ratingFormat = new Intl.NumberFormat("pt-BR", { minimumFractionDigits: 1, maximumFractionDigits: 1 });
const minutesFormat = new Intl.NumberFormat("pt-BR");

const PRICE_LABEL: Record<string, string> = { baixa: "baixa", media: "média", alta: "alta" };

const CUISINE_ART: Record<string, string> = {
  brasileira: "/cuisines/brasileira.jpg",
  japonesa: "/cuisines/japonesa.jpg",
  italiana: "/cuisines/italiana.jpg",
  pizza: "/cuisines/pizza.jpg",
  lanches: "/cuisines/lanches.jpg",
  mexicana: "/cuisines/mexicana.jpg",
  arabe: "/cuisines/arabe.jpg",
  saudavel: "/cuisines/saudavel.jpg",
  acai: "/cuisines/acai.jpg",
  africana: "/cuisines/africana.jpg",
  chinesa: "/cuisines/chinesa.jpg",
  churrasco: "/cuisines/churrasco.jpg",
  coreana: "/cuisines/coreana.jpg",
  doces: "/cuisines/doces.jpg",
  francesa: "/cuisines/francesa.jpg",
  hamburguer: "/cuisines/hamburguer.jpg",
  indiana: "/cuisines/indiana.jpg",
  mariscos: "/cuisines/mariscos.jpg",
  mediterranea: "/cuisines/mediterranea.jpg",
  mineira: "/cuisines/mineira.jpg",
  nordestina: "/cuisines/nordestina.jpg",
  peruana: "/cuisines/peruana.jpg",
  portuguesa: "/cuisines/portuguesa.jpg",
  vegetariana: "/cuisines/vegetariana.jpg",
};

function cuisineArt(name: string): string | undefined {
  return CUISINE_ART[name.toLowerCase()];
}

function FeedPage({
  consumers,
  districts,
  cuisines,
  query,
  chips,
  results,
}: {
  consumers: ConsumerOption[];
  districts: DistrictOption[];
  cuisines: string[];
  query: FeedQuery;
  chips: FilterChip[];
  results: React.ReactNode;
}) {
  return (
    <FeedForm
      consumers={consumers}
      districts={districts}
      cuisines={cuisines}
      query={query}
      chips={chips}
    >
      <div id="feed" className="feed-in mt-2" aria-live="polite">
        {results}
      </div>
    </FeedForm>
  );
}

function Unavailable() {
  return <p className="mt-8 text-[#3b1515]">{UNAVAILABLE}</p>;
}

function apiUrl(): string {
  return process.env.API_URL ?? "http://localhost:8000";
}

async function loadCatalog(): Promise<{
  consumers: ConsumerOption[];
  districts: DistrictOption[];
  cuisines: string[];
} | null> {
  try {
    const [people, places, cuisineRows] = await Promise.all([
      fetch(`${apiUrl()}/consumers`, { cache: "no-store" }),
      fetch(`${apiUrl()}/districts`, { cache: "no-store" }),
      fetch(`${apiUrl()}/cuisines`, { cache: "no-store" }),
    ]);
    if (!people.ok || !places.ok || !cuisineRows.ok) return null;
    const consumers = (await people.json()) as ConsumerOption[];
    const districts = (await places.json()) as DistrictOption[];
    const cuisines = (await cuisineRows.json()) as string[];
    if (!Array.isArray(consumers) || consumers.length === 0 || !Array.isArray(districts) || !Array.isArray(cuisines)) {
      return null;
    }
    return { consumers, districts, cuisines };
  } catch {
    return null;
  }
}

function resolveSession(
  query: SearchParams,
  consumers: ConsumerOption[],
  districts: DistrictOption[],
): { consumer: ConsumerOption; districtId: number } | null {
  const requested = first(query.consumer_id);
  const consumer = requested
    ? consumers.find((row) => String(row.consumer_id) === requested)
    : consumers[0];
  if (!consumer) return null;
  const requestedDistrict = first(query.session_district_id);
  const districtId = requestedDistrict ? Number(requestedDistrict) : consumer.session_district_id;
  if (!districts.some((row) => row.district_id === districtId)) return null;
  return { consumer, districtId };
}

async function loadFeed(
  consumer: ConsumerOption,
  districtId: number,
  query: SearchParams,
): Promise<SessionFeed | "refused" | null> {
  const body: Record<string, unknown> = {
    consumer_id: consumer.consumer_id,
    session_district_id: districtId,
  };
  const keyword = first(query.keyword)?.trim();
  const cuisine = first(query.cuisine);
  const minimumRating = first(query.minimum_rating);
  const priceBand = first(query.price_band);
  const alreadyOrdered = first(query.already_ordered);
  const maximumDelivery = first(query.maximum_delivery_minutes);
  const sort = first(query.sort);
  if (keyword) body.keyword = keyword;
  if (cuisine) body.cuisine = cuisine;
  if (minimumRating) body.minimum_rating = Number(minimumRating);
  if (priceBand) body.price_band = priceBand;
  if (alreadyOrdered === "true" || alreadyOrdered === "false") body.already_ordered = alreadyOrdered === "true";
  if (first(query.free_delivery) === "true") body.free_delivery = true;
  if (maximumDelivery) body.maximum_delivery_minutes = Number(maximumDelivery);
  if (first(query.meal_voucher) === "true") body.meal_voucher = true;
  if (sort) body.sort = sort;
  const frase = first(query.frase)?.trim();
  if (frase) body.frase = frase;
  try {
    const response = await fetch(`${apiUrl()}/feed`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
      cache: "no-store",
    });
    if (response.status === 400) return "refused";
    if (!response.ok) return null;
    return (await response.json()) as SessionFeed;
  } catch {
    return null;
  }
}

function toQuery(consumer: ConsumerOption, districtId: number, query: SearchParams): FeedQuery {
  return {
    consumerId: String(consumer.consumer_id),
    districtId: String(districtId),
    keyword: first(query.keyword) ?? "",
    cuisine: first(query.cuisine) ?? "",
    minimumRating: first(query.minimum_rating) ?? "",
    priceBand: first(query.price_band) ?? "",
    alreadyOrdered: first(query.already_ordered) ?? "",
    freeDelivery: first(query.free_delivery) === "true",
    maximumDelivery: first(query.maximum_delivery_minutes) ?? "",
    mealVoucher: first(query.meal_voucher) === "true",
    sort: first(query.sort) ?? "",
    frase: first(query.frase) ?? "",
  };
}

function rawQuery(query: SearchParams): FeedQuery {
  return {
    consumerId: first(query.consumer_id) ?? "",
    districtId: first(query.session_district_id) ?? "",
    keyword: first(query.keyword) ?? "",
    cuisine: first(query.cuisine) ?? "",
    minimumRating: first(query.minimum_rating) ?? "",
    priceBand: first(query.price_band) ?? "",
    alreadyOrdered: first(query.already_ordered) ?? "",
    freeDelivery: first(query.free_delivery) === "true",
    maximumDelivery: first(query.maximum_delivery_minutes) ?? "",
    mealVoucher: first(query.meal_voucher) === "true",
    sort: first(query.sort) ?? "",
    frase: first(query.frase) ?? "",
  };
}

function blankQuery(): FeedQuery {
  return {
    consumerId: "",
    districtId: "",
    keyword: "",
    cuisine: "",
    minimumRating: "",
    priceBand: "",
    alreadyOrdered: "",
    freeDelivery: false,
    maximumDelivery: "",
    mealVoucher: false,
    sort: "",
    frase: "",
  };
}

function clearFiltersHref(consumerId: number, districtId: number): string {
  return `/?consumer_id=${consumerId}&session_district_id=${districtId}`;
}

function chipsFor(query: SearchParams, consumerId?: number, districtId?: number): FilterChip[] {
  const kept = new URLSearchParams();
  if (consumerId !== undefined) kept.set("consumer_id", String(consumerId));
  else if (first(query.consumer_id)) kept.set("consumer_id", first(query.consumer_id) ?? "");
  if (districtId !== undefined) kept.set("session_district_id", String(districtId));
  else if (first(query.session_district_id)) kept.set("session_district_id", first(query.session_district_id) ?? "");
  const base = Object.fromEntries(kept.entries());
  const rows: FilterChip[] = [];
  const add = (key: string, value: string | undefined, label: string, removeLabel: string) => {
    if (!value) return;
    const params = new URLSearchParams(base);
    for (const [name, current] of Object.entries(query)) {
      const text = first(current);
      if (text && name !== key && name !== "consumer_id" && name !== "session_district_id") params.set(name, text);
    }
    rows.push({ label, removeLabel, href: `/?${params.toString()}` });
  };
  add("keyword", first(query.keyword)?.trim(), first(query.keyword)?.trim() ?? "", "Remover busca");
  const cuisine = first(query.cuisine);
  add("cuisine", cuisine, cuisineLabel(cuisine ?? ""), `Remover cozinha: ${cuisineLabel(cuisine ?? "")}`);
  const minimumRating = first(query.minimum_rating);
  add("minimum_rating", minimumRating, `nota média a partir de ${minimumRating}`, "Remover nota média mínima");
  const priceBand = first(query.price_band);
  const priceLabel = PRICE_LABEL[priceBand ?? ""];
  add("price_band", priceLabel ? priceBand : undefined, priceLabel ? `faixa ${priceLabel}` : "", "Remover faixa de preço");
  const alreadyOrdered = first(query.already_ordered);
  add(
    "already_ordered",
    alreadyOrdered === "true" || alreadyOrdered === "false" ? alreadyOrdered : undefined,
    alreadyOrdered === "true" ? "já pedido" : "restaurante novo para o consumidor",
    alreadyOrdered === "true" ? "Remover já pedido" : "Remover restaurante novo para o consumidor",
  );
  const maximumDelivery = first(query.maximum_delivery_minutes);
  add("maximum_delivery_minutes", maximumDelivery, `até ${maximumDelivery} min`, "Remover tempo máximo de entrega");
  add("free_delivery", first(query.free_delivery) === "true" ? "true" : undefined, "Entrega grátis", "Remover entrega grátis");
  add("meal_voucher", first(query.meal_voucher) === "true" ? "true" : undefined, "vale-refeição", "Remover vale-refeição");
  const sort = first(query.sort);
  add(
    "sort",
    sort === "rating" || sort === "delivery_time" ? sort : undefined,
    sort === "rating" ? "ordenar por nota média" : "ordenar por tempo de entrega",
    "Remover ordenação",
  );
  const frase = first(query.frase)?.trim();
  add("frase", frase, frase ?? "", "Remover o pedido");
  return rows;
}

function first(value: string | string[] | undefined): string | undefined {
  return Array.isArray(value) ? value[0] : value;
}

function cuisineHref(query: SearchParams, consumerId: number, districtId: number, cuisine: string): string {
  const params = new URLSearchParams();
  params.set("consumer_id", String(consumerId));
  params.set("session_district_id", String(districtId));
  for (const [name, value] of Object.entries(query)) {
    const text = first(value);
    if (!text || name === "consumer_id" || name === "session_district_id" || name === "cuisine") continue;
    params.set(name, text);
  }
  const current = first(query.cuisine);
  if (current?.toLowerCase() !== cuisine.toLowerCase()) params.set("cuisine", cuisine);
  return `/?${params.toString()}`;
}

function railClass(section: { name: string; items: FeedItem[] }): string {
  if (section.name === "Cozinhas") return "rail tokens mt-3";
  if (section.items[0]?.kind === "restaurant") return "rows mt-3";
  return "rail mt-3";
}

function itemKey(item: FeedItem): string {
  if (item.kind === "restaurant") return `restaurant-${item.restaurant_id}`;
  if (item.kind === "dish") return `dish-${item.dish_id}`;
  return `cuisine-${item.name}`;
}

function CuisineMarker({ name }: { name: string }) {
  const src = cuisineArt(name);
  if (!src) return null;
  return <img src={src} alt="" width={40} height={40} className="h-10 w-10 shrink-0 rounded-full object-cover" />;
}

function FeedCard({ item, cuisineHref: href, cuisineActive = false }: { item: FeedItem; cuisineHref?: string; cuisineActive?: boolean }) {
  if (item.kind === "cuisine") {
    const src = cuisineArt(item.name);
    return (
      <li>
        <a className="cuisine-link control" href={href} aria-current={cuisineActive ? "true" : undefined}>
          {src ? (
            <img className="cuisine-art" src={src} alt="" width={96} height={96} />
          ) : (
            <span className="cuisine-art cuisine-art-plain" />
          )}
          <span className="cuisine-name">{cuisineLabel(item.name)}</span>
        </a>
      </li>
    );
  }
  if (item.kind === "dish") {
    return (
      <li className="flex w-72 shrink-0 gap-3 border-l-8 border-[#9f1d1d] bg-[#fff7f4] p-4">
        <CuisineMarker name={item.cuisine} />
        <div>
          <p className="font-display text-xl break-words">{item.name}</p>
          {item.cuisine !== "" ? <p>{cuisineLabel(item.cuisine)}</p> : null}
          <p className="text-sm break-words">{item.restaurant_name}</p>
        </div>
      </li>
    );
  }
  const extras = restaurantExtras(item);
  const cuisines = cuisineLine(item.cuisines);
  const still = item.cuisines[0] ? cuisineArt(item.cuisines[0]) : undefined;
  return (
    <li className="flex w-full items-start gap-3 bg-white p-4">
      {still ? (
        <img src={still} alt="" width={40} height={40} loading="lazy" className="h-10 w-10 shrink-0 rounded-full object-cover" />
      ) : null}
      <div className="min-w-0">
        <p className="font-display text-xl break-words">{item.name}</p>
        {cuisines ? <p>{cuisines}</p> : null}
        <p className="tabular-nums">nota {ratingFormat.format(item.rating)}</p>
        <p className="tabular-nums">{minutesFormat.format(item.delivery_minutes)} min</p>
        <p className="tabular-nums">faixa {PRICE_LABEL[item.price_band] ?? item.price_band}</p>
        {extras ? <p className="text-sm">{extras}</p> : null}
        {item.already_ordered ? <p className="bg-[#f3d6d0] text-sm">Você já pediu aqui</p> : null}
      </div>
    </li>
  );
}

function cuisineLine(names: string[]): string | null {
  if (names.length === 0) return null;
  return names.map((name) => cuisineLabel(name)).join(", ");
}

function restaurantExtras(item: RestaurantItem): string | null {
  const parts = [item.free_delivery ? "Entrega grátis" : null, item.meal_voucher ? "Aceita vale-refeição" : null].filter(
    (part) => part !== null,
  );
  return parts.length > 0 ? parts.join(" · ") : null;
}
