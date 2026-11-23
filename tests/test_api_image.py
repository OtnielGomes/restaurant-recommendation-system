"""The API image ships the request path only."""

from pathlib import Path

DOCKERFILE = Path(__file__).resolve().parents[1] / "api" / "Dockerfile"


def test_the_api_image_copies_only_the_request_path():
    text = DOCKERFILE.read_text(encoding="utf-8")
    copies = [
        line.strip()
        for line in text.splitlines()
        if line.startswith("COPY ") and not line.startswith("COPY --from=")
    ]
    assert copies == [
        "COPY pyproject.toml uv.lock ./",
        "COPY api ./api",
        "COPY data ./data",
    ]
