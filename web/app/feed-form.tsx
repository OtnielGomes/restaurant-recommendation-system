"use client";

import Form from "next/form";

const CUISINES = [
  ["acai", "açaí"],
  ["africana", "africana"],
  ["arabe", "árabe"],
  ["brasileira", "brasileira"],
  ["chinesa", "chinesa"],
  ["churrasco", "churrasco"],
  ["coreana", "coreana"],
  ["doces", "doces"],
  ["francesa", "francesa"],
  ["hamburguer", "hambúrguer"],
  ["indiana", "indiana"],
  ["italiana", "italiana"],
  ["japonesa", "japonesa"],
  ["lanches", "lanches"],
  ["mariscos", "mariscos"],
  ["mediterranea", "mediterrânea"],
  ["mexicana", "mexicana"],
  ["mineira", "mineira"],
  ["nordestina", "nordestina"],
  ["peruana", "peruana"],
  ["pizza", "pizza"],
  ["portuguesa", "portuguesa"],
  ["saudavel", "saudável"],
  ["vegetariana", "vegetariana"],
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
  frase: string;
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
  children,
}: {
  consumers: ConsumerOption[];
  districts: DistrictOption[];
  query: FeedQuery;
  chips: FilterChip[];
  heading: string;
  deliveryLine: string;
  children: React.ReactNode;
}) {
  return (
    <Form action="/" className="mx-auto max-w-5xl text-[#3b1515]">
      <header className="session-bar flex flex-wrap items-center gap-x-2 gap-y-2 text-sm">
        <span>Ver o feed de</span>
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
        <span className="inline-flex items-center gap-2">
        <span>· em</span>
        <label>
          <span className="sr-only">Distrito</span>
          <select
            className="control bg-white p-2 text-[#3b1515]"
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
        </span>
      </header>
      <main className="safe grid gap-4 px-6 py-6">
      <div>
        <h1 className="text-4xl text-[#3b1515]">{heading}</h1>
        <p className="mt-1 text-[#3b1515]">{deliveryLine}</p>
      </div>
      <div className="grid gap-2">
        <label>
          O que vamos pedir hoje?
          <input
            className={fieldClass}
            name="frase"
            autoComplete="off"
            defaultValue={query.frase}
          />
        </label>
        <button className="control w-fit bg-white px-4 py-2 text-[#9f1d1d]" type="submit">
          Ver opções
        </button>
      </div>
      <div>
        <details {...(chips.length > 0 ? { open: true } : {})}>
        <summary className="control filter-summary" role="button">Filtros</summary>
        <div className="grid gap-3 p-4 sm:grid-cols-2">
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
        </details>
      </div>
      {chips.length > 0 ? (
        <ul className="flex flex-wrap gap-2">
          {chips.map((chip) => (
            <li key={chip.removeLabel}>
              <a className="control inline-flex items-center gap-2 bg-white px-3 py-1 text-[#3b1515]" href={chip.href} aria-label={chip.removeLabel}>
                <span>{chip.label}</span>
                <span aria-hidden="true">×</span>
              </a>
            </li>
          ))}
        </ul>
      ) : null}
      {children}
      </main>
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
