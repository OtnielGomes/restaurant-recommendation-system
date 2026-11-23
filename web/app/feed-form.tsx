"use client";

import Form from "next/form";
import { useState } from "react";

const CUISINES = [
  ["brasileira", "brasileira"],
  ["japonesa", "japonesa"],
  ["italiana", "italiana"],
  ["pizza", "pizza"],
  ["lanches", "lanches"],
  ["mexicana", "mexicana"],
  ["arabe", "árabe"],
  ["saudavel", "saudável"],
] as const;

const BANDS = [
  ["baixa", "baixa"],
  ["media", "média"],
  ["alta", "alta"],
] as const;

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

export type FilterChip = { label: string; removeLabel: string; href: string };

const fieldClass = "control mt-1 block w-full bg-white p-2 text-[#3b1515]";

export function FeedForm({
  consumers,
  districts,
  query,
  chips,
  heading,
  deliveryLine,
}: {
  consumers: ConsumerOption[];
  districts: DistrictOption[];
  query: FeedQuery;
  chips: FilterChip[];
  heading: string;
  deliveryLine: string;
}) {
  const [filtersOpen, setFiltersOpen] = useState(false);
  return (
    <Form action="/" className="grid gap-4">
      <div className="flex flex-wrap items-center gap-x-4 gap-y-2 border-b border-[#f3d6d0] pb-3 text-sm">
        <span>Vendo como</span>
        <label>
          <span className="sr-only">Consumidor</span>
          <select
            className="control bg-white p-2 text-[#3b1515]"
            name="consumer_id"
            autoComplete="off"
            defaultValue={query.consumerId}
            onChange={(event) => {
              const selected = consumers.find((row) => String(row.consumer_id) === event.target.value);
              const district = event.currentTarget.form?.elements.namedItem("session_district_id");
              if (selected && district instanceof HTMLSelectElement) {
                district.value = String(selected.session_district_id);
              }
              const form = event.currentTarget.form;
              if (form) submitSession(form);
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
        <label>
          Distrito
          <select
            className="control ml-2 bg-white p-2 text-[#3b1515]"
            name="session_district_id"
            autoComplete="off"
            defaultValue={query.districtId}
            onChange={(event) => {
              const form = event.currentTarget.form;
              if (form) submitSession(form);
            }}
          >
            {districts.map((row) => (
              <option key={row.district_id} value={row.district_id}>
                {row.name}
              </option>
            ))}
          </select>
        </label>
      </div>
      <div>
        <h1 className="text-4xl text-[#3b1515]">{heading}</h1>
        <p className="mt-1 text-[#3b1515]">{deliveryLine}</p>
      </div>
      <div>
        <button
          className="control px-4 py-2 text-[#9f1d1d]"
          type="button"
          aria-expanded={filtersOpen}
          onClick={() => setFiltersOpen((open) => !open)}
        >
          Filtros
        </button>
        <div className="grid gap-3 p-4 sm:grid-cols-2" hidden={!filtersOpen}>
          <label>
            Busca
            <input
              className={fieldClass}
              name="keyword"
              autoComplete="off"
              inputMode="search"
              defaultValue={query.keyword}
            />
          </label>
          <label>
            Cozinha
            <select className={fieldClass} name="cuisine" autoComplete="off" defaultValue={query.cuisine}>
              <option value="">qualquer</option>
              {CUISINES.map(([value, label]) => (
                <option key={value} value={value}>
                  {label}
                </option>
              ))}
            </select>
          </label>
          <label>
            Nota média mínima
            <input
              className={fieldClass}
              name="minimum_rating"
              type="number"
              inputMode="decimal"
              autoComplete="off"
              min="1"
              max="5"
              step="0.1"
              defaultValue={query.minimumRating}
            />
          </label>
          <label>
            Faixa de preço
            <select className={fieldClass} name="price_band" autoComplete="off" defaultValue={query.priceBand}>
              <option value="">qualquer</option>
              {BANDS.map(([value, label]) => (
                <option key={value} value={value}>
                  {label}
                </option>
              ))}
            </select>
          </label>
          <label>
            Histórico
            <select
              className={fieldClass}
              name="already_ordered"
              autoComplete="off"
              defaultValue={query.alreadyOrdered}
            >
              <option value="">novos e já pedidos</option>
              <option value="false">restaurante novo para o consumidor</option>
              <option value="true">restaurante já pedido</option>
            </select>
          </label>
          <label>
            Tempo máximo de entrega
            <input
              className={fieldClass}
              name="maximum_delivery_minutes"
              type="number"
              inputMode="numeric"
              autoComplete="off"
              min="1"
              defaultValue={query.maximumDelivery}
            />
          </label>
          <label className="flex items-center gap-2">
            <input className="control" type="checkbox" name="free_delivery" value="true" autoComplete="off" defaultChecked={query.freeDelivery} />
            Somente com entrega grátis
          </label>
          <label className="flex items-center gap-2">
            <input className="control" type="checkbox" name="meal_voucher" value="true" autoComplete="off" defaultChecked={query.mealVoucher} />
            Somente com vale-refeição
          </label>
          <label>
            Ordenação
            <select className={fieldClass} name="sort" autoComplete="off" defaultValue={query.sort}>
              <option value="">ordem da seção</option>
              <option value="rating">nota média</option>
              <option value="delivery_time">tempo de entrega</option>
            </select>
          </label>
          <button className="control w-fit bg-white px-4 py-2 text-[#9f1d1d]" type="submit">
            Aplicar filtros
          </button>
        </div>
      </div>
      {chips.length > 0 ? (
        <ul className="flex flex-wrap gap-2">
          {chips.map((chip) => (
            <li key={chip.removeLabel}>
              <a className="control inline-block bg-white px-3 py-1 text-[#3b1515]" href={chip.href}>
                <span className="sr-only">{chip.removeLabel}</span>
                {chip.label}
              </a>
            </li>
          ))}
        </ul>
      ) : null}
    </Form>
  );
}

function submitSession(form: HTMLFormElement) {
  const params = new URLSearchParams();
  for (const [key, value] of new FormData(form).entries()) {
    if (typeof value === "string" && value !== "") params.set(key, value);
  }
  window.location.assign(`/?${params.toString()}`);
}
