"use client";

import { useEffect, useState } from "react";

const API = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";
const CUISINES = ["brasileira", "japonesa", "italiana", "pizza", "lanches", "mexicana", "arabe", "saudavel"];
const BANDS = ["baixa", "media", "alta"] as const;
const SECTION_LIMIT = 5;

type Consumer = { consumer_id: number; fictional_name: string; session_district_id: number };
type District = { district_id: number; name: string };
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
type Destaque = { restaurant_name: string; discount_percent: number };
type FeedSection = { name: string; items: FeedItem[] };
type SessionFeed = { destaque: Destaque | null; sections: FeedSection[] };

export default function Page() {
  const [consumers, setConsumers] = useState<Consumer[]>([]);
  const [districts, setDistricts] = useState<District[]>([]);
  const [consumerId, setConsumerId] = useState<number | null>(null);
  const [districtId, setDistrictId] = useState<number | null>(null);
  const [keyword, setKeyword] = useState("");
  const [cuisine, setCuisine] = useState("");
  const [minimumRating, setMinimumRating] = useState("");
  const [priceBand, setPriceBand] = useState("");
  const [alreadyOrdered, setAlreadyOrdered] = useState("");
  const [freeDelivery, setFreeDelivery] = useState(false);
  const [maximumDelivery, setMaximumDelivery] = useState("");
  const [mealVoucher, setMealVoucher] = useState(false);
  const [sort, setSort] = useState("");
  const [feed, setFeed] = useState<SessionFeed | null>(null);

  useEffect(() => {
    Promise.all([fetch(`${API}/consumers`), fetch(`${API}/districts`)]).then(async ([people, places]) => {
      const loadedPeople = await people.json();
      const loadedPlaces = await places.json();
      const loaded = Array.isArray(loadedPeople) ? (loadedPeople as Consumer[]) : [];
      setConsumers(loaded);
      setDistricts(Array.isArray(loadedPlaces) ? loadedPlaces : []);
      setConsumerId(loaded[0]?.consumer_id ?? null);
      setDistrictId(loaded[0]?.session_district_id ?? null);
    });
  }, []);

  function onConsumer(value: string) {
    const id = Number(value);
    const selected = consumers.find((row) => row.consumer_id === id);
    setConsumerId(id);
    if (selected) setDistrictId(selected.session_district_id);
  }

  async function loadFeed() {
    if (consumerId === null || districtId === null) return;
    const payload: Record<string, unknown> = {
      consumer_id: consumerId,
      session_district_id: districtId,
    };
    if (keyword.trim()) payload.keyword = keyword.trim();
    if (cuisine) payload.cuisine = cuisine;
    if (minimumRating) payload.minimum_rating = Number(minimumRating);
    if (priceBand) payload.price_band = priceBand;
    if (alreadyOrdered) payload.already_ordered = alreadyOrdered === "true";
    if (freeDelivery) payload.free_delivery = true;
    if (maximumDelivery) payload.maximum_delivery_minutes = Number(maximumDelivery);
    if (mealVoucher) payload.meal_voucher = true;
    if (sort) payload.sort = sort;
    const response = await fetch(`${API}/feed`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    setFeed(await response.json());
  }

  const sections = (feed?.sections ?? [])
    .map((section) => ({ ...section, items: section.items.slice(0, SECTION_LIMIT) }))
    .filter((section) => section.items.length > 0);

  return (
    <main className="mx-auto max-w-5xl px-6 py-10 text-[#3b1515]">
      <h1 className="text-4xl text-white">Feed da sessão</h1>
      <form
        className="mt-6 grid gap-3 sm:grid-cols-2"
        onSubmit={(event) => {
          event.preventDefault();
          void loadFeed();
        }}
      >
        <label className="text-white">
          Consumidor
          <select
            className="mt-1 block w-full bg-white p-2 text-[#3b1515]"
            value={consumerId ?? ""}
            onChange={(event) => onConsumer(event.target.value)}
          >
            {consumers.map((row) => (
              <option key={row.consumer_id} value={row.consumer_id}>
                {row.fictional_name}
              </option>
            ))}
          </select>
        </label>
        <label className="text-white">
          Distrito
          <select
            className="mt-1 block w-full bg-white p-2 text-[#3b1515]"
            value={districtId ?? ""}
            onChange={(event) => setDistrictId(Number(event.target.value))}
          >
            {districts.map((row) => (
              <option key={row.district_id} value={row.district_id}>
                {row.name}
              </option>
            ))}
          </select>
        </label>
        <label className="text-white">
          Busca
          <input
            className="mt-1 block w-full bg-white p-2 text-[#3b1515]"
            value={keyword}
            onChange={(event) => setKeyword(event.target.value)}
          />
        </label>
        <label className="text-white">
          Cozinha
          <select
            className="mt-1 block w-full bg-white p-2 text-[#3b1515]"
            value={cuisine}
            onChange={(event) => setCuisine(event.target.value)}
          >
            <option value="">qualquer</option>
            {CUISINES.map((item) => (
              <option key={item}>{item}</option>
            ))}
          </select>
        </label>
        <label className="text-white">
          Nota média mínima
          <input
            className="mt-1 block w-full bg-white p-2 text-[#3b1515]"
            type="number"
            min="1"
            max="5"
            step="0.1"
            value={minimumRating}
            onChange={(event) => setMinimumRating(event.target.value)}
          />
        </label>
        <label className="text-white">
          Faixa de preço
          <select
            className="mt-1 block w-full bg-white p-2 text-[#3b1515]"
            value={priceBand}
            onChange={(event) => setPriceBand(event.target.value)}
          >
            <option value="">qualquer</option>
            {BANDS.map((item) => (
              <option key={item} value={item}>
                {item}
              </option>
            ))}
          </select>
        </label>
        <label className="text-white">
          Histórico
          <select
            className="mt-1 block w-full bg-white p-2 text-[#3b1515]"
            value={alreadyOrdered}
            onChange={(event) => setAlreadyOrdered(event.target.value)}
          >
            <option value="">novos e já pedidos</option>
            <option value="false">restaurante novo para o consumidor</option>
            <option value="true">restaurante já pedido</option>
          </select>
        </label>
        <label className="text-white">
          Tempo máximo de entrega
          <input
            className="mt-1 block w-full bg-white p-2 text-[#3b1515]"
            type="number"
            min="1"
            value={maximumDelivery}
            onChange={(event) => setMaximumDelivery(event.target.value)}
          />
        </label>
        <label className="flex items-center gap-2 text-white">
          <input
            type="checkbox"
            checked={freeDelivery}
            onChange={(event) => setFreeDelivery(event.target.checked)}
          />
          Somente com entrega grátis
        </label>
        <label className="flex items-center gap-2 text-white">
          <input type="checkbox" checked={mealVoucher} onChange={(event) => setMealVoucher(event.target.checked)} />
          Somente com vale-refeição
        </label>
        <label className="text-white">
          Ordenação
          <select
            className="mt-1 block w-full bg-white p-2 text-[#3b1515]"
            value={sort}
            onChange={(event) => setSort(event.target.value)}
          >
            <option value="">ordem da seção</option>
            <option value="rating">nota média</option>
            <option value="delivery_time">tempo de entrega</option>
          </select>
        </label>
        <button className="w-fit bg-white px-4 py-2 text-[#9f1d1d]" type="submit">
          Ver o feed
        </button>
      </form>
      {feed?.destaque ? (
        <article className="mt-8 bg-white p-4">
          <h2 className="text-sm text-[#9f1d1d]">Destaque</h2>
          <p className="text-2xl">
            {feed.destaque.restaurant_name} com {feed.destaque.discount_percent}% de desconto
          </p>
        </article>
      ) : null}
      {feed && sections.length === 0 ? (
        <p className="mt-8 text-white">Nenhuma seção tem itens com esse filtro.</p>
      ) : null}
      {sections.map((section) => (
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
      ))}
    </main>
  );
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
