"""The API image ships the request path only."""

from pathlib import Path

DOCKERFILE = Path(__file__).resolve().parents[1] / "api" / "Dockerfile"


def test_the_api_image_does_not_copy_evals_scripts_or_tests():
    text = DOCKERFILE.read_text(encoding="utf-8")
    for folder in ("evals/", "scripts/", "tests/"):
        assert f"COPY {folder}" not in text
