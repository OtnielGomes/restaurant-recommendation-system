"use client";

import Form from "next/form";
import { useFormStatus } from "react-dom";

const CUISINES = ["brasileira", "japonesa", "italiana", "pizza", "lanches", "mexicana", "arabe", "saudavel"];
const BANDS = ["baixa", "media", "alta"] as const;

export type ConsumerOption = {
  consumer_id: number;
  fictional_name: string;
  session_district_id: number;
};

export type DistrictOption = { district_id: number; name: string };

export type FeedQuery = {
  consumerId: string;
  districtId: string;
  keyword: string;
  cuisine: string;
  minimumRating: string;
  priceBand: string;
  alreadyOrdered: string;
  freeDelivery: boolean;
  maximumDelivery: string;
  mealVoucher: boolean;
  sort: string;
};

export function FeedForm({
  consumers,
  districts,
  query,
}: {
  consumers: ConsumerOption[];
  districts: DistrictOption[];
  query: FeedQuery;
}) {
  return (
    <Form action="/" className="mt-6 grid gap-3 sm:grid-cols-2">
      <label className="text-white">
        Consumidor
        <select
          className="mt-1 block w-full bg-white p-2 text-[#3b1515]"
          name="consumer_id"
          defaultValue={query.consumerId}
          onChange={(event) => {
            const selected = consumers.find((row) => String(row.consumer_id) === event.target.value);
            const district = event.currentTarget.form?.elements.namedItem("session_district_id");
            if (selected && district instanceof HTMLSelectElement) {
              district.value = String(selected.session_district_id);
            }
            event.currentTarget.form?.requestSubmit();
          }}
        >
          {consumers.some((row) => String(row.consumer_id) === query.consumerId) || query.consumerId === "" ? null : (
            <option value={query.consumerId}>consumidor fora da lista</option>
          )}
          {consumers.map((row) => (
            <option key={row.consumer_id} value={row.consumer_id} data-session-district={row.session_district_id}>
              {row.fictional_name}
            </option>
          ))}
        </select>
      </label>
      <label className="text-white">
        Distrito
        <select
          className="mt-1 block w-full bg-white p-2 text-[#3b1515]"
          name="session_district_id"
          defaultValue={query.districtId}
          onChange={(event) => event.currentTarget.form?.requestSubmit()}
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
        <input className="mt-1 block w-full bg-white p-2 text-[#3b1515]" name="keyword" defaultValue={query.keyword} />
      </label>
      <label className="text-white">
        Cozinha
        <select className="mt-1 block w-full bg-white p-2 text-[#3b1515]" name="cuisine" defaultValue={query.cuisine}>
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
          name="minimum_rating"
          type="number"
          min="1"
          max="5"
          step="0.1"
          defaultValue={query.minimumRating}
        />
      </label>
      <label className="text-white">
        Faixa de preço
        <select
          className="mt-1 block w-full bg-white p-2 text-[#3b1515]"
          name="price_band"
          defaultValue={query.priceBand}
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
          name="already_ordered"
          defaultValue={query.alreadyOrdered}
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
          name="maximum_delivery_minutes"
          type="number"
          min="1"
          defaultValue={query.maximumDelivery}
        />
      </label>
      <label className="flex items-center gap-2 text-white">
        <input type="checkbox" name="free_delivery" value="true" defaultChecked={query.freeDelivery} />
        Somente com entrega grátis
      </label>
      <label className="flex items-center gap-2 text-white">
        <input type="checkbox" name="meal_voucher" value="true" defaultChecked={query.mealVoucher} />
        Somente com vale-refeição
      </label>
      <label className="text-white">
        Ordenação
        <select className="mt-1 block w-full bg-white p-2 text-[#3b1515]" name="sort" defaultValue={query.sort}>
          <option value="">ordem da seção</option>
          <option value="rating">nota média</option>
          <option value="delivery_time">tempo de entrega</option>
        </select>
      </label>
      <SubmitButton />
    </Form>
  );
}

function SubmitButton() {
  const { pending } = useFormStatus();
  return (
    <button className="w-fit bg-white px-4 py-2 text-[#9f1d1d] disabled:opacity-60" type="submit" disabled={pending}>
      {pending ? "Carregando…" : "Ver o feed"}
    </button>
  );
}
