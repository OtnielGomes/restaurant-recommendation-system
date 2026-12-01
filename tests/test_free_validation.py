"""Free validation stays on pull requests and on main. Publishing is a separate manual workflow."""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BARRIERS = (ROOT / ".github" / "workflows" / "barriers.yml").read_text(encoding="utf-8")
PUBLISH = (ROOT / ".github" / "workflows" / "publish.yml").read_text(encoding="utf-8")
COMPOSE = (ROOT / "compose.demonstracao.yaml").read_text(encoding="utf-8")
UPDATE = (ROOT / "deploy" / "update-vps.sh").read_text(encoding="utf-8")
CADDY = (ROOT / "deploy" / "caddy-site.caddy").read_text(encoding="utf-8")
ENV = (ROOT / ".env.example").read_text(encoding="utf-8")


def test_a_pull_request_and_main_run_the_free_checks_and_do_not_publish():
    assert "pull_request:" in BARRIERS
    assert "branches: [main]" in BARRIERS
    assert 'OPENAI_API_KEY: ""' in BARRIERS
    assert "tests/test_dataset.py" in BARRIERS
    assert "python -m evals.blocking_release" in BARRIERS
    assert "ruff check" in BARRIERS
    assert "tsc --noEmit" in BARRIERS
    assert "npm run build" in BARRIERS
    assert "pgvector/pgvector:0.8.1-pg17" in BARRIERS
    assert "evals.release_experiment" not in BARRIERS
    assert "ghcr.io" not in BARRIERS
    assert "ssh" not in BARRIERS


def test_images_publish_only_from_the_manual_workflow():
    assert "workflow_dispatch:" in PUBLISH
    assert "pull_request:" not in PUBLISH
    assert "\n  push:" not in PUBLISH
    assert "python -m evals.release_gate" in PUBLISH
    assert "caddy-site.caddy" in PUBLISH
    assert "api/Dockerfile" in PUBLISH
    assert "web/Dockerfile" in PUBLISH
    assert "ghcr.io/otnielgomes/restaurant-recommendation-system/api" in PUBLISH
    assert "ghcr.io/otnielgomes/restaurant-recommendation-system/web" in PUBLISH
    assert "pgvector" not in PUBLISH
    for path in (ROOT / ".github" / "workflows").glob("*.yml"):
        assert "portfolio" not in path.read_text(encoding="utf-8").lower()


def test_the_published_compose_keeps_pgvector_official_and_the_volume():
    assert "image: pgvector/pgvector:0.8.1-pg17" in COMPOSE
    assert "ghcr.io/otnielgomes/restaurant-recommendation-system/api" in COMPOSE
    assert "ghcr.io/otnielgomes/restaurant-recommendation-system/web" in COMPOSE
    assert "db-data:/var/lib/postgresql/data" in COMPOSE
    assert 'LOAD_SEED_ON_START: "false"' in COMPOSE
    assert 'HOSTNAME: "0.0.0.0"' in COMPOSE
    assert "API_URL: http://recomenda-api-1:8000" in COMPOSE
    assert "https://recomenda.otnielgomes.tech" in COMPOSE
    assert "caddy" not in COMPOSE.lower()
    assert "recomenda.otnielgomes.tech" in CADDY
    assert "127.0.0.1:3010" in CADDY


def test_a_release_switches_only_after_the_load_and_a_restart_keeps_the_volume():
    assert "set -eu" in UPDATE
    assert UPDATE.index("seed_release") < UPDATE.index("--force-recreate")
    assert "OPENAI_API_KEY=" in UPDATE
    assert "down -v" not in UPDATE
    assert "volume rm" not in UPDATE
    assert "pgvector" not in UPDATE
    assert UPDATE.index("--force-recreate") < UPDATE.index("recomenda-web-1")
    assert "portifolio-web_default" in UPDATE
    assert 'ghcr.io/otnielgomes/restaurant-recommendation-system/${service}:${IMAGE_TAG}' in UPDATE


def test_the_web_stays_reachable_from_the_portfolio_caddy():
    web = COMPOSE.split("web:", 1)[1]
    assert "networks:" in web
    assert "- default" in web
    assert "- portfolio" in web
    assert "external: true" in COMPOSE
    assert "name: portifolio-web_default" in COMPOSE


def test_the_env_example_lists_secrets_and_leaves_them_empty():
    for name in (
        "OPENAI_API_KEY",
        "LANGSMITH_API_KEY",
        "POSTGRES_PASSWORD",
        "VPS_HOST",
        "VPS_USER",
        "VPS_SSH_KEY",
    ):
        assert re.search(rf"^{name}=\s*$", ENV, re.M), name
