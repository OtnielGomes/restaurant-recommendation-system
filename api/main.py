"""FastAPI application. The visitor interface is the Next.js page."""

import os
import sys

from recommendation.api import CHAT_MODEL, app

__all__ = ["app"]


def write_with_luna(prompt: str) -> str:
    """One paragraph from gpt-6-luna. The caller rejects a dish the model invents."""
    from openai import OpenAI

    client = OpenAI()
    response = client.responses.create(
        model=CHAT_MODEL,
        input=prompt,
        temperature=0,
        reasoning={"effort": "none"},
    )
    usage = getattr(response, "usage", None)
    write_with_luna.usage = {
        "model": CHAT_MODEL,
        "input_tokens": int(getattr(usage, "input_tokens", 0) or 0),
        "output_tokens": int(getattr(usage, "output_tokens", 0) or 0),
    }
    return getattr(response, "output_text", "") or ""


if "pytest" not in sys.modules and os.environ.get("OPENAI_API_KEY", "").strip():
    app.state.card_writer = write_with_luna
