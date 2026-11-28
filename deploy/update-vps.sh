#!/bin/sh
# Switch the demonstração to this image's seed only after the load finishes.
set -eu
cd /opt/recomenda
printf '%s' "$GHCR_TOKEN" | docker login ghcr.io -u "$GHCR_USER" --password-stdin
docker compose -f compose.demonstracao.yaml pull api web
docker compose -f compose.demonstracao.yaml up -d --wait db
docker compose -f compose.demonstracao.yaml run --rm --no-deps --entrypoint python \
  -e OPENAI_API_KEY= \
  -e LANGSMITH_API_KEY= \
  api -m api.recommendation.seed_release
docker compose -f compose.demonstracao.yaml up -d --no-deps --force-recreate api web
