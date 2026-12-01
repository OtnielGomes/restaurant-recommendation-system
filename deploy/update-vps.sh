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
for service in api web; do
  expected="ghcr.io/otnielgomes/restaurant-recommendation-system/${service}:${IMAGE_TAG}"
  running=$(docker inspect --format '{{.Config.Image}}' "recomenda-${service}-1")
  if [ "$running" != "$expected" ]; then
    echo "running $running, expected $expected" >&2
    exit 1
  fi
done
docker inspect --format '{{range $name, $net := .NetworkSettings.Networks}}{{$name}}{{"\n"}}{{end}}' recomenda-web-1 \
  | grep -qx portifolio-web_default
