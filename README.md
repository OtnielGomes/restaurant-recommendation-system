**English** · [Português](README.pt-BR.md)

# Restaurant recommendation

[![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.139-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Pydantic](https://img.shields.io/badge/Pydantic-2-E92063?logo=pydantic&logoColor=white)](https://docs.pydantic.dev/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-17-4169E1?logo=postgresql&logoColor=white)](https://www.postgresql.org/)
[![pgvector](https://img.shields.io/badge/pgvector-0.8-6B4FBB)](https://github.com/pgvector/pgvector)
[![Next.js](https://img.shields.io/badge/Next.js-16-000000?logo=nextdotjs&logoColor=white)](https://nextjs.org/)
[![React](https://img.shields.io/badge/React-19-149ECA?logo=react&logoColor=white)](https://react.dev/)
[![TypeScript](https://img.shields.io/badge/TypeScript-5.9-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![Tailwind CSS](https://img.shields.io/badge/Tailwind-4-06B6D4?logo=tailwindcss&logoColor=white)](https://tailwindcss.com/)
[![Docker](https://img.shields.io/badge/Docker-Compose-2496ED?logo=docker&logoColor=white)](https://docs.docker.com/compose/)
[![OpenAI](https://img.shields.io/badge/OpenAI-API-412991?logo=openai&logoColor=white)](https://platform.openai.com/)

A food-delivery company needs to show each person, at the time of day they open the app, restaurants that can deliver where they are and dishes they would actually order. The recommendation has to stay inside the service area, and it must not send personal data to a model. That constraint is the LGPD and the GDPR: collect less, keep identifiers out of prompts and traces, and let deterministic code decide what is shown.

The running demo is [recomenda.otnielgomes.tech](https://recomenda.otnielgomes.tech/).

![Session form, a meal-period offer, and the start of the feed](docs/demo/feed-top.png)

![The four feed sections: restaurants for you, your dishes, most ordered, and cuisines](docs/demo/feed-sections.png)

## Solution

A session is one consumer, one district of São Paulo, and one meal period taken from the clock in São Paulo: morning (05:00–10:59), lunch (11:00–14:59), afternoon (15:00–17:59), or dinner (18:00–04:59). Code builds the feed from stored columns. The model does not choose a restaurant, a dish, or an order.

| Section | What it shows |
| --- | --- |
| Offer | One stored discount for that district. A row for the current meal period beats a row that applies all day. |
| For you | At most five restaurants that deliver to the session district. |
| Your dishes | Offered dishes tied to items that consumer has already consumed. |
| Most ordered | Restaurants by how often they are ordered in that district, across every meal period. |
| Cuisines | Cuisines for that same cut of the catalog. |

An empty section is left out. The others keep their order.

**For you** sorts by the score that person gave a consumed item, then by how much they order in this meal period, then by a taste they declared, then by the search, then by district popularity. A restaurant in the session district ranks ahead of one that only delivers there. The personal score stays in that sort. It never enters a prompt or a trace.

A Portuguese sentence can narrow the same feed. Code refuses the sentence before any model call when it contains a name, CPF, email, phone, or street. A clean sentence may be turned into a closed filter: cuisine, minimum rating, price band, and already-ordered or new. Code accepts that filter, drops a cuisine that is not in the catalog, and ranks again. Search is a keyword match, plus a bounded vector recall over names, dishes, cuisines, and ingredients that already deliver to the district. Vectors ship with the seed. The loader does not embed the catalog again.

> [!NOTE]
> The public page is a demonstration. It has no live orders. The people in the list are fictional. The first HTML already contains the feed, and the browser talks only to the web server. The API has no public address.

## Architecture

```mermaid
flowchart LR
  visitor[Visitor] --> web[Next.js]
  web --> api[FastAPI]
  api --> rank[Coded ranking]
  rank --> db[("Postgres and pgvector")]
  api --> refuse[Sensitive-text refusal]
  refuse --> model[Closed filter]
  model --> rank
```

The web app is a Next.js server. It is the only caller of the API. The API is FastAPI. Request and response models forbid unknown fields and omit name, CPF, email, phone, and street. Postgres holds the catalog and the consumption facts. The committed CSVs in [`data/`](data/) — consumers, restaurants, dishes, orders, preferences, and the rest of the seed — are loaded into that database. Development and the demo read Postgres. They do not reread the CSVs on each request. pgvector recalls neighbors inside the service area from the vectors that already ship in the seed. Ranking, the service area, the section size, and the refusal of sensitive text are ordinary code.

Decisions are recorded in [`docs/adr/`](docs/adr/). A release is allowed only when four coded checks pass on every case: service area, applied filter, between zero and five items in each section, and the fixed sentence when a named cuisine is outside the catalog. Those checks do not call a model. The log is [`docs/release-experiments.md`](docs/release-experiments.md).

## Run

Copy `.env.example` to `.env`. Compose reads that file.

```bash
docker compose up --build
```

The API listens on port 8000. The web app listens on port 3000. Opening the web app is enough to see a feed. Tests, the seed generators, and the release checks do not call OpenAI. A sentence on the page is the path that may call the chat model, and only after the sensitive-text check passes.
