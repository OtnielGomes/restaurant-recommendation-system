"use client";

import { useEffect, useState } from "react";

const API = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";
const CUISINES = ["brasileira", "japonesa", "italiana", "pizza", "lanches", "mexicana", "arabe", "saudavel"];
const BANDS = ["baixa", "media", "alta"] as const;

type Consumer = { consumer_id: number; fictional_name: string; session_district_id: number };
type District = { district_id: number; name: string };
type Restaurant = {
  restaurant_id: number;
  name: string;
  price_band: string;
  rating: number;
  cuisines: string[];
  already_ordered: boolean;
  dish: string;
  paragraph: string;
};
type Recommendation = {
  restaurants: Restaurant[];
  not_in_data: string[];
  empty_message: string;
};

export default function Page() {
  const [consumers, setConsumers] = useState<Consumer[]>([]);
  const [districts, setDistricts] = useState<District[]>([]);
  const [consumerId, setConsumerId] = useState<number | null>(null);
  const [districtId, setDistrictId] = useState<number | null>(null);
  const [cuisine, setCuisine] = useState("");
  const [minimumRating, setMinimumRating] = useState("");
  const [priceBand, setPriceBand] = useState("");
  const [alreadyOrdered, setAlreadyOrdered] = useState("");
  const [result, setResult] = useState<Recommendation | null>(null);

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

  const person = consumers.find((row) => row.consumer_id === consumerId);

  function onConsumer(value: string) {
    const id = Number(value);
    const selected = consumers.find((row) => row.consumer_id === id);
    setConsumerId(id);
    if (selected) setDistrictId(selected.session_district_id);
  }

  async function search(overrides: { priceBand?: string; exclude?: number[] } = {}) {
    if (consumerId === null || districtId === null) return;
    const band = overrides.priceBand ?? priceBand;
    const payload: Record<string, unknown> = {
      consumer_id: consumerId,
      session_district_id: districtId,
    };
    if (cuisine) payload.cuisine = cuisine;
    if (minimumRating) payload.minimum_rating = Number(minimumRating);
    if (band) payload.price_band = band;
    if (alreadyOrdered) payload.already_ordered = alreadyOrdered === "true";
    if (overrides.exclude?.length) payload.exclude_restaurant_ids = overrides.exclude;
    const response = await fetch(`${API}/recommendations`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    setResult(await response.json());
  }

  function moveBand(direction: -1 | 1) {
    const index = BANDS.indexOf(priceBand as (typeof BANDS)[number]);
    const next = index === -1 ? (direction < 0 ? "alta" : "baixa") : BANDS[index + direction];
    if (!next) return;
    setPriceBand(next);
    void search({ priceBand: next });
  }

  return (
    <main className="mx-auto max-w-3xl px-6 py-10 text-[#3b1515]">
      <h1 className="text-4xl text-white">Recomendação</h1>
      <form
        className="mt-6 grid gap-3"
        onSubmit={(event) => {
          event.preventDefault();
          void search();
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
                {row.consumer_id} — {row.fictional_name}
              </option>
            ))}
          </select>
        </label>
        <label className="text-white">
          Local da sessão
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
        <button className="mt-2 w-fit bg-white px-4 py-2 text-[#9f1d1d]" type="submit">
          Recomendar
        </button>
      </form>
      {result?.not_in_data?.length ? (
        <p className="mt-6 text-white">{result.not_in_data.join(" ")}</p>
      ) : null}
      {result?.empty_message ? <p className="mt-6 text-white">{result.empty_message}</p> : null}
      <section className="mt-6 grid gap-4">
        {result?.restaurants.map((restaurant) => (
          <article key={restaurant.restaurant_id} className="bg-[#fff7f4] p-4">
            <h2 className="text-2xl">{restaurant.name}</h2>
            <p>
              {restaurant.cuisines.join(", ")} · {restaurant.price_band} · nota média {restaurant.rating}
            </p>
            <p>{restaurant.already_ordered ? "restaurante já pedido" : "restaurante novo para o consumidor"}</p>
            <p className="mt-2">
              {person?.fictional_name}, {restaurant.paragraph}
            </p>
          </article>
        ))}
      </section>
      {result ? (
        <div className="mt-6 flex flex-wrap gap-3">
          <button
            className="bg-white px-3 py-2 text-[#9f1d1d]"
            type="button"
            onClick={() => void search({ exclude: result.restaurants.map((row) => row.restaurant_id) })}
          >
            Nova recomendação
          </button>
          <button className="bg-white px-3 py-2 text-[#9f1d1d]" type="button" onClick={() => moveBand(-1)}>
            Faixa mais baixa
          </button>
          <button className="bg-white px-3 py-2 text-[#9f1d1d]" type="button" onClick={() => moveBand(1)}>
            Faixa mais alta
          </button>
        </div>
      ) : null}
    </main>
  );
}
