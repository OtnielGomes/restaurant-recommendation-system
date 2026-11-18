"""Relatos stay inside the coded candidate set and the wording quotes only those."""

from recommendation.catalog import Relato, load_catalog
from recommendation.recommend import RecommendationFilter, recommend
from recommendation.relatos import EMBEDDING_MODEL, embed_with_model, rank_relatos, wording_for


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

    assert [item.restaurant_id for item in results] == [2, 11, 23]
    for restaurant in results:
        assert restaurant.name in text
        assert f"{restaurant.rating:.1f}" in text
    for relato in ranked:
        assert relato.body in text
        assert relato.restaurant_id in {2, 11, 23}
    assert "Brasa do Largo" not in text
    assert "Ana Alencar" not in text
