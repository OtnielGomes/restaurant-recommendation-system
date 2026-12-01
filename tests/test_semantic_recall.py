"""Semantic Busca joins the session feed only inside the floor, the cap, and the service area."""

import csv
import math
from datetime import datetime
from pathlib import Path

from fastapi.testclient import TestClient

from api.main import EMBEDDER, app
from api.recommendation.feed import FeedFilters, session_feed
from api.recommendation.store import load_feed_catalog, load_seed
from evals.release_experiment import GOLDEN_CASES, execute_case

client = TestClient(app)

MORNING = datetime(2026, 11, 21, 8, 0, 0)
WIDTH = 16


def _unit(cosine: float) -> list[float]:
    return [cosine, math.sqrt(1 - cosine * cosine), *([0.0] * (WIDTH - 2))]


def _write(path: Path, header: list[str], rows: list[list]) -> None:
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(header)
        writer.writerows(rows)


def _seed(root: Path) -> None:
    root.mkdir(parents=True, exist_ok=True)
    _write(root / "districts.csv", ["district_id", "name"], [[1, "Pinheiros"], [2, "Moema"]])
    _write(
        root / "consumers.csv",
        [
            "consumer_id",
            "full_name",
            "cpf",
            "email",
            "phone",
            "street_address",
            "habitual_district_id",
            "session_district_id",
        ],
        [[1, "Ada", "000.000.000-00", "ada@example.com", "11 90000-0000", "Rua A, 1", 1, 1]],
    )
    _write(
        root / "restaurants.csv",
        [
            "restaurant_id",
            "name",
            "price_band",
            "rating",
            "district_id",
            "delivery_minutes",
            "free_delivery",
            "accepts_meal_voucher",
        ],
        [
            [1, "Caldo House", "media", 4.0, 1, 30, "false", "false"],
            [2, "Near", "media", 4.2, 1, 25, "false", "false"],
            [3, "Nearer", "media", 3.2, 1, 40, "false", "false"],
            [4, "Capped", "media", 4.9, 1, 15, "false", "false"],
            [5, "Weak", "media", 4.9, 1, 15, "false", "false"],
            [6, "Far", "media", 4.9, 2, 15, "false", "false"],
        ],
    )
    _write(
        root / "restaurant_districts.csv",
        ["restaurant_id", "district_id"],
        [[1, 1], [2, 1], [3, 1], [4, 1], [5, 1], [6, 2]],
    )
    _write(
        root / "restaurant_cuisines.csv",
        ["restaurant_id", "cuisine"],
        [[restaurant_id, "italiana"] for restaurant_id in range(1, 7)],
    )
    _write(
        root / "dishes.csv",
        ["dish_id", "restaurant_id", "name", "cuisine"],
        [
            [restaurant_id, restaurant_id, f"Prato {restaurant_id}", "italiana"]
            for restaurant_id in range(1, 7)
        ],
    )
    _write(
        root / "dish_ingredients.csv",
        ["dish_id", "ingredient"],
        [[restaurant_id, "massa"] for restaurant_id in range(1, 7)],
    )
    _write(
        root / "orders.csv",
        ["order_id", "consumer_id", "restaurant_id", "ordered_at", "delivery_district_id"],
        [
            [4, 1, 4, "2026-11-20 12:00:00", 1],
            [5, 1, 5, "2026-11-20 12:00:00", 1],
            [6, 1, 6, "2026-11-20 12:00:00", 2],
        ],
    )
    _write(
        root / "order_items.csv",
        ["order_item_id", "order_id", "dish_id", "quantity", "unit_price", "consumer_note"],
        [[4, 4, 4, 1, 10, 5], [5, 5, 5, 1, 10, 5], [6, 6, 6, 1, 10, 5]],
    )
    _write(root / "preferences.csv", ["consumer_id", "cuisine"], [])
    _write(root / "relatos.csv", ["relato_id", "restaurant_id", "body"], [[1, 1, "Curto."]])
    _write(
        root / "destaques.csv",
        ["destaque_id", "restaurant_id", "district_id", "discount_percent", "turno"],
        [],
    )
    _write(
        root / "searches.csv",
        ["search_id", "consumer_id", "district_id", "keyword", "turno", "searched_at"],
        [],
    )
    header = ["vector_id", "kind", "restaurant_id", "dish_id", "label", *[f"d{i}" for i in range(WIDTH)]]
    rows = [
        [1, "restaurant", 1, "", "Caldo House", *_unit(0.1)],
        [2, "restaurant", 2, "", "Near", *_unit(0.95)],
        [3, "restaurant", 3, "", "Nearer", *_unit(0.99)],
        [4, "restaurant", 4, "", "Capped", *_unit(0.90)],
        [5, "restaurant", 5, "", "Weak", *_unit(0.5)],
        [6, "restaurant", 6, "", "Far", *_unit(0.99)],
    ]
    _write(root / "catalog_vectors.csv", header, rows)


def _return_unit(_keyword: str) -> tuple[float, ...]:
    return tuple(_unit(1.0))


def _session(**kwargs):
    return session_feed(1, 1, MORNING, load_feed_catalog(), **kwargs)


def _restaurant_ids(feed) -> list[int]:
    return [
        item.restaurant_id
        for section in feed.sections
        if section.name in {"Para você", "Mais pedidos"}
        for item in section.items
    ]


def test_a_neighbor_above_the_floor_and_inside_the_cap_joins_in_column_order(tmp_path: Path):
    _seed(tmp_path)
    try:
        load_seed(tmp_path)
        feed = _session(keyword="caldo", embed=_return_unit)
    finally:
        load_seed()

    assert [item.restaurant_id for item in feed.sections[0].items] == [1, 2, 3]
    assert 4 not in _restaurant_ids(feed)
    assert 5 not in _restaurant_ids(feed)
    assert 6 not in _restaurant_ids(feed)


def test_a_dish_and_a_cuisine_neighbor_join_the_busca(tmp_path: Path):
    _seed(tmp_path)
    header = ["vector_id", "kind", "restaurant_id", "dish_id", "label", *[f"d{i}" for i in range(WIDTH)]]
    _write(
        tmp_path / "catalog_vectors.csv",
        header,
        [
            [1, "restaurant", 1, "", "Caldo House", *_unit(0.1)],
            [2, "ingredient", 2, 2, "massa", *_unit(0.99)],
            [3, "cuisine", "", "", "mexicana", *_unit(0.95)],
            [4, "restaurant", 4, "", "Capped", *_unit(0.9)],
        ],
    )
    cuisine_path = tmp_path / "restaurant_cuisines.csv"
    _write(
        cuisine_path,
        ["restaurant_id", "cuisine"],
        [[1, "italiana"], [2, "italiana"], [3, "mexicana"], [4, "italiana"], [5, "italiana"], [6, "italiana"]],
    )
    dish_path = tmp_path / "dishes.csv"
    _write(
        dish_path,
        ["dish_id", "restaurant_id", "name", "cuisine"],
        [
            [1, 1, "Prato 1", "italiana"],
            [2, 2, "Sopa", "italiana"],
            [3, 3, "Taco", "mexicana"],
            [4, 4, "Prato 4", "italiana"],
            [5, 5, "Prato 5", "italiana"],
            [6, 6, "Prato 6", "italiana"],
        ],
    )
    try:
        load_seed(tmp_path)
        feed = _session(keyword="caldo", embed=_return_unit)
    finally:
        load_seed()

    assert [item.restaurant_id for item in feed.sections[0].items] == [1, 2, 3]
    dishes = next(section for section in feed.sections if section.name == "Seus pratos")
    assert [item.dish_id for item in dishes.items] == [1, 2]
    cuisines = next(section for section in feed.sections if section.name == "Cozinhas")
    assert [item.name for item in cuisines.items] == ["mexicana"]
    assert 4 not in _restaurant_ids(feed)


def test_a_neighbor_at_the_cosine_floor_joins(tmp_path: Path):
    _seed(tmp_path)
    header = ["vector_id", "kind", "restaurant_id", "dish_id", "label", *[f"d{i}" for i in range(WIDTH)]]
    _write(
        tmp_path / "catalog_vectors.csv",
        header,
        [
            [1, "restaurant", 1, "", "Caldo House", *_unit(0.1)],
            [2, "restaurant", 2, "", "Near", *_unit(0.8)],
        ],
    )
    try:
        load_seed(tmp_path)
        feed = _session(keyword="caldo", embed=_return_unit)
    finally:
        load_seed()

    assert [item.restaurant_id for item in feed.sections[0].items] == [1, 2]


def test_with_no_key_busca_stays_keyword_only_and_the_feed_returns(tmp_path: Path, monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)

    def boom(texts):
        raise AssertionError(texts)

    app.state.embedder = boom
    _seed(tmp_path)
    try:
        load_seed(tmp_path)
        response = client.post(
            "/feed",
            json={"consumer_id": 1, "session_district_id": 1, "keyword": "caldo"},
        )
    finally:
        app.state.embedder = EMBEDDER
        load_seed()

    assert response.status_code == 200
    shown = [
        item["restaurant_id"]
        for section in response.json()["sections"]
        if section["name"] == "Para você"
        for item in section["items"]
    ]
    assert shown == [1]
    assert 5 not in shown


def test_a_request_embeds_only_the_query_when_a_key_is_present(tmp_path: Path, monkeypatch):
    seen: list[list[str]] = []

    def embed(texts):
        seen.append(list(texts))
        return [tuple(_unit(1.0))]

    monkeypatch.setenv("OPENAI_API_KEY", "test-key")
    app.state.embedder = embed
    app.state.traces.clear()
    _seed(tmp_path)
    try:
        load_seed(tmp_path)
        response = client.post(
            "/feed",
            json={"consumer_id": 1, "session_district_id": 1, "keyword": "caldo"},
        )
    finally:
        app.state.embedder = EMBEDDER
        load_seed()

    assert response.status_code == 200
    assert seen == [["caldo"]]
    trace = app.state.traces[-1]
    assert [span["name"] for span in trace["spans"]] == ["model"]
    assert "caldo" not in str(trace)
    shown = [item["restaurant_id"] for item in response.json()["sections"][0]["items"]]
    assert shown == [1, 2, 3]


def test_the_load_copies_seed_vectors_without_calling_the_embedding_model(tmp_path: Path, monkeypatch):
    def boom(*_args, **_kwargs):
        raise AssertionError("embedding model was called")

    monkeypatch.setattr("urllib.request.urlopen", boom)
    monkeypatch.setattr("api.recommendation.relatos.openai_transport", boom)
    _seed(tmp_path)
    try:
        load_seed(tmp_path)
        feed = _session(keyword="caldo", embed=_return_unit)
    finally:
        load_seed()

    assert [item.restaurant_id for item in feed.sections[0].items] == [1, 2, 3]


def test_the_blocking_barriers_pass_without_a_live_embedding_call(monkeypatch):
    def boom(*_args, **_kwargs):
        raise AssertionError("embedding model was called")

    monkeypatch.setattr("urllib.request.urlopen", boom)
    monkeypatch.setattr("api.recommendation.relatos.openai_transport", boom)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    load_seed()
    catalog = load_feed_catalog()

    for case in GOLDEN_CASES:
        run = execute_case(case, catalog=catalog)
        assert run.model_called is False


def test_a_cuisine_neighbor_does_not_open_every_restaurant_of_that_cuisine(tmp_path: Path):
    _seed(tmp_path)
    _write(
        tmp_path / "restaurant_cuisines.csv",
        ["restaurant_id", "cuisine"],
        [
            [1, "italiana"],
            [2, "italiana"],
            [3, "mexicana"],
            [4, "mexicana"],
            [5, "mexicana"],
            [6, "mexicana"],
        ],
    )
    _write(
        tmp_path / "dishes.csv",
        ["dish_id", "restaurant_id", "name", "cuisine"],
        [
            [1, 1, "Prato 1", "italiana"],
            [2, 2, "Prato 2", "italiana"],
            [3, 3, "Taco", "mexicana"],
            [4, 4, "Taco", "mexicana"],
            [5, 5, "Taco", "mexicana"],
            [6, 6, "Taco", "mexicana"],
        ],
    )
    header = ["vector_id", "kind", "restaurant_id", "dish_id", "label", *[f"d{i}" for i in range(WIDTH)]]
    _write(
        tmp_path / "catalog_vectors.csv",
        header,
        [[1, "cuisine", "", "", "mexicana", *_unit(0.95)]],
    )
    try:
        load_seed(tmp_path)
        feed = _session(keyword="caldo", embed=_return_unit)
    finally:
        load_seed()

    shown = set(_restaurant_ids(feed))
    assert 1 in shown
    assert {3, 4} <= shown
    assert 5 not in shown
    assert 6 not in shown


def test_a_consumed_dish_stays_when_recall_joins_its_restaurant(tmp_path: Path):
    _seed(tmp_path)
    _write(
        tmp_path / "orders.csv",
        ["order_id", "consumer_id", "restaurant_id", "ordered_at", "delivery_district_id"],
        [[2, 1, 2, "2026-11-20 12:00:00", 1]],
    )
    _write(
        tmp_path / "order_items.csv",
        ["order_item_id", "order_id", "dish_id", "quantity", "unit_price", "consumer_note"],
        [[2, 2, 2, 1, 10, 5]],
    )
    try:
        load_seed(tmp_path)
        feed = _session(keyword="caldo", embed=_return_unit)
    finally:
        load_seed()

    dishes = next(section for section in feed.sections if section.name == "Seus pratos")
    assert 2 in [item.dish_id for item in dishes.items]


def test_embed_receives_only_the_keyword_left_after_the_dropped_cuisine(tmp_path: Path):
    _seed(tmp_path)
    seen: list[str] = []

    def embed(text: str) -> tuple[float, ...]:
        seen.append(text)
        return tuple(_unit(1.0))

    try:
        load_seed(tmp_path)
        feed = _session(
            keyword="Caldo Tailandesa",
            filters=FeedFilters(dropped_cuisine="Tailandesa"),
            closed_terms=("Far",),
            embed=embed,
        )
    finally:
        load_seed()

    assert seen == ["caldo"]
    assert [item.restaurant_id for item in feed.sections[0].items] == [1, 2, 3]
    assert feed.absence_sentence == "Essa cozinha não está nos dados."
    assert 6 not in _restaurant_ids(feed)


def test_a_short_vector_from_embed_does_not_recall_neighbors(tmp_path: Path):
    _seed(tmp_path)
    try:
        load_seed(tmp_path)
        feed = _session(keyword="caldo", embed=lambda _keyword: (1.0, 0.0))
    finally:
        load_seed()

    assert [item.restaurant_id for item in feed.sections[0].items] == [1]


def test_a_cuisine_that_exists_only_in_the_seed_loads(tmp_path: Path):
    _seed(tmp_path)
    _write(
        tmp_path / "restaurant_cuisines.csv",
        ["restaurant_id", "cuisine"],
        [[1, "futurista"], [2, "italiana"], [3, "italiana"], [4, "italiana"], [5, "italiana"], [6, "italiana"]],
    )
    _write(
        tmp_path / "dishes.csv",
        ["dish_id", "restaurant_id", "name", "cuisine"],
        [[1, 1, "Prato 1", "futurista"], *[
            [restaurant_id, restaurant_id, f"Prato {restaurant_id}", "italiana"]
            for restaurant_id in range(2, 7)
        ]],
    )
    try:
        load_seed(tmp_path)
        feed = _session(keyword="caldo")
    finally:
        load_seed()

    assert [item.restaurant_id for item in feed.sections[0].items] == [1]
