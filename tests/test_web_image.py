"""The web image must serve files from public/ at runtime."""

from pathlib import Path

DOCKERFILE = Path(__file__).resolve().parents[1] / "web" / "Dockerfile"


def test_the_standalone_image_copies_public_assets():
    text = DOCKERFILE.read_text(encoding="utf-8")
    runtime = text.split("AS runtime", 1)[1]
    assert "COPY --from=build /app/public ./public" in runtime
