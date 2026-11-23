"""USD prices per 1_000_000 tokens. An unknown model cannot be priced."""

PRICES_PER_MILLION = {
    "gpt-6-luna": {"input": 5.0, "output": 15.0},
    "text-embedding-3-small": {"input": 0.02, "output": 0.0},
}

MONTHLY_CAP_USD = 1.0
DAILY_CAP_USD = 0.20


def require_priced_models(chat: str | None, embedding: str | None) -> tuple[str, str]:
    if chat not in PRICES_PER_MILLION or embedding not in PRICES_PER_MILLION:
        raise SystemExit("Refusing to start: chat or embedding model is missing or unknown.")
    return chat, embedding


def cost_usd(model: str, input_tokens: int, output_tokens: int) -> float:
    row = PRICES_PER_MILLION[model]
    return (input_tokens * row["input"] + output_tokens * row["output"]) / 1_000_000
