"""Relatos stay inside the coded candidate set and the wording quotes only those."""

import json

from api.recommendation.catalog import Relato, load_catalog
from api.recommendation.recommend import RecommendationFilter, recommend
from api.recommendation.relatos import EMBEDDING_MODEL, embed_with_model, embedder_for, openai_transport, rank_relatos, wording_for


def test_embedding_model_is_text_embedding_3_small_and_a_request_embeds_only_the_sentence():
    seen = []

    def transport(model, texts):
        seen.append((model, list(texts)))
        return [[float(len(text)), 1.0] for text in texts]

    catalog = load_catalog(embedder=lambda texts: embed_with_model(texts, transport))
    bodies = [relato.body for relato in catalog.relatos]
    assert seen == [(EMBEDDING_MODEL, bodies)]

    rank_relatos(catalog.relatos, {2, 11, 23}, "quero um caldo quente", lambda texts: embed_with_model(texts, transport))

    assert seen[1] == (EMBEDDING_MODEL, ["quero um caldo quente"])


def test_a_key_embeds_each_body_at_load_and_only_the_sentence_on_the_request():
    seen = []

    def transport(model, texts):
        seen.append((model, list(texts)))
        return [[1.0, 0.0] for _ in texts]

    embedder = embedder_for("test-key", "text-embedding-3-small", transport)
    catalog = load_catalog(embedder=embedder)
    rank_relatos(
        catalog.relatos,
        {2},
        "quero um caldo quente",
        embedder,
    )

    assert seen[0] == ("text-embedding-3-small", [relato.body for relato in catalog.relatos])
    assert seen[1] == ("text-embedding-3-small", ["quero um caldo quente"])


def test_an_empty_key_embeds_with_the_local_vector():
    def transport(model, texts):
        raise AssertionError(model)

    embedder = embedder_for("", "text-embedding-3-small", transport)
    catalog = load_catalog(embedder=embedder)

    assert len(catalog.relatos[0].embedding) == 16


def test_openai_transport_posts_the_model_and_the_texts():
    captured = {}

    def urlopen(request):
        captured["url"] = request.full_url
        captured["auth"] = request.get_header("Authorization")
        captured["body"] = json.loads(request.data.decode())

        class Response:
            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

            def read(self):
                return json.dumps({"data": [{"index": 0, "embedding": [0.2, 0.4]}]}).encode()

        return Response()

    vectors = openai_transport("text-embedding-3-small", ["caldo quente"], "test-key", urlopen)

    assert captured["url"] == "https://api.openai.com/v1/embeddings"
    assert captured["auth"] == "Bearer test-key"
    assert captured["body"] == {
        "model": "text-embedding-3-small",
        "input": ["caldo quente"],
        "dimensions": 16,
    }
    assert vectors == [(0.2, 0.4)]


def test_vector_search_orders_relatos_only_inside_the_candidate_set():
    relatos = (
        Relato(1, 2, "caldo curto", (1.0, 0.0)),
        Relato(2, 2, "outro prato", (0.0, 1.0)),
        Relato(3, 18, "caldo de fora", (1.0, 0.0)),
    )

    ranked = rank_relatos(relatos, {2}, "caldo", lambda texts: [(1.0, 0.0)])

    assert [item.relato_id for item in ranked] == [1, 2]
    assert all(item.restaurant_id == 2 for item in ranked)


def test_wording_names_only_returned_restaurants_and_retrieved_relatos():
    results = recommend(1, 1, RecommendationFilter())
    catalog = load_catalog()
    ranked = rank_relatos(
        catalog.relatos,
        {item.restaurant_id for item in results},
        "quero um caldo quente",
        lambda texts: [(0.0,) * 16],
    )
    text = wording_for(results, ranked)

    assert [item.restaurant_id for item in results] == [52, 82, 62]
    for restaurant in results:
        assert restaurant.name in text
        assert f"{restaurant.rating:.1f}" in text
    for relato in ranked:
        assert relato.body in text
        assert relato.restaurant_id in {52, 82, 62}
    assert "Brasa do Largo" not in text
    assert "Ana Alencar" not in text
