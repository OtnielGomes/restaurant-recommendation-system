import { FeedForm, type ConsumerOption, type DistrictOption, type FeedQuery } from "./feed-form";

const SECTION_LIMIT = 5;
const UNAVAILABLE = "Não foi possível mostrar este feed. Escolha um consumidor da lista e tente de novo.";

type RestaurantItem = {
  kind: "restaurant";
  restaurant_id: number;
  name: string;
  price_band: string;
  rating: number;
  delivery_minutes: number;
};
type DishItem = { kind: "dish"; dish_id: number; name: string; restaurant_name: string };
type CuisineItem = { kind: "cuisine"; name: string };
type FeedItem = RestaurantItem | DishItem | CuisineItem;
type SessionFeed = {
  destaque: { restaurant_name: string; discount_percent: number } | null;
  sections: { name: string; items: FeedItem[] }[];
};

type SearchParams = Record<string, string | string[] | undefined>;

export const dynamic = "force-dynamic";

export default async function Page({ searchParams }: { searchParams: Promise<SearchParams> }) {
  const query = await searchParams;
  const loaded = await loadCatalog();
  if (!loaded) {
    return (
      <FeedPage consumers={[]} districts={[]} query={blankQuery()} results={<Unavailable />} />
    );
  }

  const session = resolveSession(query, loaded.consumers, loaded.districts);
  if (!session) {
    return (
      <FeedPage
        consumers={loaded.consumers}
        districts={loaded.districts}
        query={rawQuery(query)}
        results={<Unavailable />}
      />
    );
  }

  const feed = await loadFeed(session.consumer, session.districtId, query);
  if (!feed) {
    return (
      <FeedPage
        consumers={loaded.consumers}
        districts={loaded.districts}
        query={toQuery(session.consumer, session.districtId, query)}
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
      query={toQuery(session.consumer, session.districtId, query)}
      results={
        <>
          {feed.destaque ? (
            <article className="mt-8 bg-white p-4">
              <h2 className="text-sm text-[#9f1d1d]">Destaque</h2>
              <p className="text-2xl">
                {feed.destaque.restaurant_name} com {feed.destaque.discount_percent}% de desconto
              </p>
            </article>
          ) : null}
          {sections.length === 0 ? (
            <p className="mt-8 text-white">
              Nenhuma seção neste feed.{" "}
              <a className="underline" href={clearFiltersHref(session.consumer.consumer_id, session.districtId)}>
                Limpar os filtros
              </a>
            </p>
          ) : (
            sections.map((section) => (
              <section key={section.name} className="mt-8">
                <h2 className="text-2xl text-white">{section.name}</h2>
                {section.name === "Cozinhas" ? (
                  <ul className="mt-3 flex flex-wrap gap-2">
                    {section.items.map((item) =>
                      item.kind === "cuisine" ? (
                        <li key={item.name} className="bg-[#fff7f4] px-3 py-2">
                          {item.name}
                        </li>
                      ) : null,
                    )}
                  </ul>
                ) : (
                  <ul className="mt-3 grid gap-3">
                    {section.items.map((item) => (
                      <FeedCard key={itemKey(item)} item={item} />
                    ))}
                  </ul>
                )}
              </section>
            ))
          )}
        </>
      }
    />
  );
}

function FeedPage({
  consumers,
  districts,
  query,
  results,
}: {
  consumers: ConsumerOption[];
  districts: DistrictOption[];
  query: FeedQuery;
  results: React.ReactNode;
}) {
  return (
    <main className="mx-auto max-w-5xl px-6 py-10 text-[#3b1515]">
      <h1 className="text-4xl text-white">Feed da sessão</h1>
      <FeedForm consumers={consumers} districts={districts} query={query} />
      <div aria-live="polite">{results}</div>
    </main>
  );
}

function Unavailable() {
  return <p className="mt-8 text-white">{UNAVAILABLE}</p>;
}

function apiUrl(): string {
  return process.env.API_URL ?? "http://localhost:8000";
}

async function loadCatalog(): Promise<{ consumers: ConsumerOption[]; districts: DistrictOption[] } | null> {
  try {
    const [people, places] = await Promise.all([
      fetch(`${apiUrl()}/consumers`, { cache: "no-store" }),
      fetch(`${apiUrl()}/districts`, { cache: "no-store" }),
    ]);
    if (!people.ok || !places.ok) return null;
    const consumers = (await people.json()) as ConsumerOption[];
    const districts = (await places.json()) as DistrictOption[];
    if (!Array.isArray(consumers) || consumers.length === 0 || !Array.isArray(districts)) return null;
    return { consumers, districts };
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
): Promise<SessionFeed | null> {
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
  try {
    const response = await fetch(`${apiUrl()}/feed`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
      cache: "no-store",
    });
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
  };
}

function clearFiltersHref(consumerId: number, districtId: number): string {
  return `/?consumer_id=${consumerId}&session_district_id=${districtId}`;
}

function first(value: string | string[] | undefined): string | undefined {
  return Array.isArray(value) ? value[0] : value;
}

function itemKey(item: FeedItem): string {
  if (item.kind === "restaurant") return `restaurant-${item.restaurant_id}`;
  if (item.kind === "dish") return `dish-${item.dish_id}`;
  return `cuisine-${item.name}`;
}

function FeedCard({ item }: { item: FeedItem }) {
  if (item.kind === "dish") {
    return (
      <li className="border-l-8 border-[#9f1d1d] bg-[#fff7f4] p-4">
        <p className="text-xl italic">{item.name}</p>
        <p>no {item.restaurant_name}</p>
      </li>
    );
  }
  if (item.kind === "restaurant") {
    return (
      <li className="bg-[#fff7f4] p-4">
        <p className="text-2xl">{item.name}</p>
        <p>
          Faixa {item.price_band}, nota média {item.rating}, {item.delivery_minutes} min
        </p>
      </li>
    );
  }
  return null;
}
