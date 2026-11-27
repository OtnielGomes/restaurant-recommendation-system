"""Anonymous relatos, embedded once, ranked only inside the coded candidate set."""

import json
import math
import urllib.request
from collections.abc import Callable, Sequence

from api.recommendation.catalog import Relato
from api.recommendation.store import VECTOR_WIDTH
from api.recommendation.recommend import RecommendedRestaurant

EMBEDDING_MODEL = "text-embedding-3-small"
Embedder = Callable[[Sequence[str]], list[tuple[float, ...]]]


def cosine(left: Sequence[float], right: Sequence[float]) -> float:
    dot = sum(a * b for a, b in zip(left, right, strict=True))
    left_norm = math.sqrt(sum(value * value for value in left))
    right_norm = math.sqrt(sum(value * value for value in right))
    if left_norm == 0 or right_norm == 0:
        return 0.0
    return dot / (left_norm * right_norm)


def hash_embedder(texts: Sequence[str]) -> list[tuple[float, ...]]:
    vectors = []
    for text in texts:
        vector = [0.0] * 16
        for index, char in enumerate(text.casefold()):
            vector[index % 16] += (ord(char) % 31) / 31
        vectors.append(tuple(vector))
    return vectors


def openai_transport(
    model: str,
    texts: Sequence[str],
    api_key: str,
    urlopen: Callable = urllib.request.urlopen,
    dimensions: int | None = VECTOR_WIDTH,
) -> list[tuple[float, ...]]:
    """Embed with the OpenAI embeddings API. Tests pass a fake urlopen."""
    body: dict = {"model": model, "input": list(texts)}
    if dimensions is not None:
        body["dimensions"] = dimensions
    payload = json.dumps(body).encode()
    request = urllib.request.Request(
        "https://api.openai.com/v1/embeddings",
        data=payload,
        headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
        method="POST",
    )
    with urlopen(request) as response:
        raw = response.read() if hasattr(response, "read") else response
        payload_body = json.loads(raw.decode() if isinstance(raw, bytes) else raw)
    ordered = sorted(payload_body["data"], key=lambda item: item["index"])
    return [tuple(item["embedding"]) for item in ordered]


def embedder_for(
    api_key: str,
    model: str,
    transport: Callable[[str, Sequence[str]], list[Sequence[float]]] | None = None,
) -> Embedder:
    """Use text-embedding-3-small when a key is present. Otherwise keep the local vector."""
    if not api_key.strip():
        return hash_embedder
    chosen = model or EMBEDDING_MODEL

    def embed(texts: Sequence[str]) -> list[tuple[float, ...]]:
        sender = transport or (
            lambda model_id, batch: openai_transport(
                model_id,
                batch,
                api_key,
                dimensions=VECTOR_WIDTH,
            )
        )
        return embed_with_model(texts, sender, model=chosen)

    return embed


def embed_with_model(
    texts: Sequence[str],
    transport: Callable[[str, Sequence[str]], list[Sequence[float]]],
    model: str = EMBEDDING_MODEL,
) -> list[tuple[float, ...]]:
    """Ask the transport for vectors. The model id is text-embedding-3-small."""
    return [tuple(vector) for vector in transport(model, texts)]


def rank_relatos(
    relatos: Sequence[Relato],
    candidate_ids: set[int],
    sentence: str,
    embedder: Embedder,
) -> list[Relato]:
    """Order relatos of the candidate restaurants. The sentence is the only new embedding."""
    inside = [relato for relato in relatos if relato.restaurant_id in candidate_ids]
    if not inside or not sentence.strip():
        return inside
    sentence_vector = embedder([sentence])[0]
    scored = [
        (-cosine(relato.embedding, sentence_vector), relato.relato_id, relato)
        for relato in inside
        if relato.embedding
    ]
    scored.sort()
    return [relato for _, _, relato in scored]


def wording_for(restaurants: Sequence[RecommendedRestaurant], relatos: Sequence[Relato]) -> str:
    """Quote only the returned restaurants and the relatos retrieved for them."""
    if not restaurants:
        return ""
    by_restaurant: dict[int, list[Relato]] = {}
    allowed = {restaurant.restaurant_id for restaurant in restaurants}
    for relato in relatos:
        if relato.restaurant_id in allowed:
            by_restaurant.setdefault(relato.restaurant_id, []).append(relato)
    lines = []
    for restaurant in restaurants:
        quotes = by_restaurant.get(restaurant.restaurant_id, [])
        rating = f"{restaurant.rating:.1f}"
        if quotes:
            cited = " ".join(f"«{item.body}»" for item in quotes)
            lines.append(f"{restaurant.name}, nota média {rating}: {cited}")
        else:
            lines.append(f"{restaurant.name}, nota média {rating}.")
    return " ".join(lines)


def attach_embeddings(relatos: Sequence[Relato], embedder: Embedder) -> tuple[Relato, ...]:
    if not relatos:
        return ()
    vectors = embedder([relato.body for relato in relatos])
    return tuple(
        Relato(relato.relato_id, relato.restaurant_id, relato.body, vector)
        for relato, vector in zip(relatos, vectors, strict=True)
    )
