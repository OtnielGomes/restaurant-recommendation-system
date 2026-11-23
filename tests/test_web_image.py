"""The web image builds on Linux and must not reuse a Windows node_modules."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_web_build_context_ignores_the_host_node_modules():
    ignored = {
        line.strip()
        for line in (ROOT / "web" / ".dockerignore").read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.startswith("#")
    }

    assert "node_modules" in ignored
    assert ".next" in ignored
    assert ".env.local" in ignored
