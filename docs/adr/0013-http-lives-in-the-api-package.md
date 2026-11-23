# HTTP lives in the api package

ADR 0018 moves `recommendation` into `api` as `api/recommendation`. The rest of this note still applies.

`recommendation` loads the catalog, ranks, and applies the wording rules. It does not import FastAPI. Routes, the model writer, and the process entry live in `api`, and uvicorn keeps serving `api.main:app`. `web`, `data`, and `tests` stay at the repository root. Leaving the routes in `recommendation/api.py` was rejected because the package name and the HTTP process were already swapped: `api/main.py` only attached the writer, while the routes lived under `recommendation`.
