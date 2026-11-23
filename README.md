# Restaurant recommendation

A demo for a delivery platform: a visitor picks a consumer and a district, and the session returns a feed of restaurants, dishes, and cuisines. The API ranks every section from the committed dataset. The model only writes wording that cites those rows. The web app is the only caller of the API.

## Layout

| Path | What lives there |
| --- | --- |
| `api/` | The HTTP process (`api.main:app`) and the recommender package `api/recommendation`. This folder is the API image. |
| `evals/` | The manual LangSmith release experiment and its golden set. It is not part of the API image. |
| `scripts/` | Generators that rewrite tables under `data/`. |
| `data/` | Committed CSVs, `csv-guide.txt`, and `relationships.txt`. |
| `tests/` | Python tests, next to the root `pyproject.toml`. |
| `web/` | The Next.js demo. Its tests live next to `web/package.json`. |
| `docs/` | ADRs and the release-experiment log. |

Terms live in [`GLOSSARY.md`](GLOSSARY.md). Decisions live in [`docs/adr/`](docs/adr/). The folder contract is [ADR 0018](docs/adr/0018-recommender-lives-inside-api.md).

## Run

Copy `.env.example` to `.env` and fill the keys you need. The Compose stack reads that file. Python tests and the generators do not call OpenAI. The release experiment does.

```bash
docker compose up --build
uv run pytest
uv run python -m evals.release_experiment
uv run python scripts/generate_relatos.py
uv run python scripts/extend_session_feed.py
```

With the Compose stack running, the feed page tests use `PLAYWRIGHT_BASE_URL` (default `http://localhost:3000`):

```bash
cd web && npx playwright install chromium && npx playwright test
```

Compose serves the API on port 8000 (`POST /feed`) and the web app on port 3000. Python dependencies come from `uv` (see [ADR 0012](docs/adr/0012-python-dependencies-use-uv.md)).
