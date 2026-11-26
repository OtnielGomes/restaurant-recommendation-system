"""Session feed read from Postgres loaded with the current seed."""

from datetime import datetime

from fastapi.testclient import TestClient

from api.main import app
from api.recommendation.feed import FeedFilters, session_feed
from api.recommendation.store import load_seed

MORNING = datetime(2026, 11, 21, 8, 0, 0)
NIGHT = datetime(2026, 11, 21, 20, 0, 0)
client = TestClient(app)


def test_a_session_feed_from_postgres_matches_the_current_seed(seeded_database):
    load_seed()
    feed = session_feed(1, 1, MORNING)

    assert feed.destaque is not None
    assert (feed.destaque.destaque_id, feed.destaque.restaurant_id, feed.destaque.discount_percent) == (
        17,
        12,
        28,
    )
    assert [section.name for section in feed.sections] == [
        "Para você",
        "Seus pratos",
        "Mais pedidos",
        "Cozinhas",
    ]
    assert [item.restaurant_id for item in feed.sections[0].items] == [16, 2, 23, 3, 13]
    assert [item.dish_id for item in feed.sections[1].items] == [99, 9, 137, 76, 21]
    assert [item.restaurant_id for item in feed.sections[2].items] == [1, 23, 12, 22, 11]
    assert [item.name for item in feed.sections[3].items] == [
        "brasileira",
        "mexicana",
        "saudavel",
        "pizza",
        "arabe",
    ]
    assert [item.restaurant_id for item in feed.sections[0].items if item.already_ordered] == [
        16,
        2,
        23,
        3,
        13,
    ]

    night = session_feed(1, 1, NIGHT)
    assert [item.restaurant_id for item in night.sections[2].items] == [1, 23, 12, 22, 11]

    by_keyword = session_feed(1, 1, MORNING, keyword="japonesa")
    assert [item.restaurant_id for item in by_keyword.sections[0].items] == [16, 2, 23, 13, 3]

    by_ingredient = session_feed(1, 1, MORNING, keyword="salmao")
    assert [item.restaurant_id for item in by_ingredient.sections[0].items] == [16, 2, 23, 13, 3]

    by_time = session_feed(1, 1, MORNING, sort="delivery_time")
    assert [item.restaurant_id for item in by_time.sections[0].items] == [12, 17, 11, 1, 22]
    assert [item.name for item in by_time.sections[3].items] == [
        item.name for item in feed.sections[3].items
    ]

    empty = session_feed(1, 1, MORNING, filters=FeedFilters(minimum_rating=6))
    assert empty.sections == ()


def test_a_restaurant_and_dish_with_no_consumption_stay_in_the_feed(seeded_database):
    feed = session_feed(
        1,
        1,
        MORNING,
        filters=FeedFilters(cuisine="arabe", meal_voucher=True),
    )

    assert [section.name for section in feed.sections] == ["Para você", "Mais pedidos", "Cozinhas"]
    assert [item.restaurant_id for item in feed.sections[0].items] == [27]
    assert feed.sections[0].items[0].already_ordered is False
    assert [item.name for item in feed.sections[2].items] == ["arabe", "italiana"]


def test_form_feed_returns_without_a_chat_key_and_omits_sensitive_columns(seeded_database, monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    response = client.post("/feed", json={"consumer_id": 1, "session_district_id": 1})

    assert response.status_code == 200
    body = response.json()
    assert [section["name"] for section in body["sections"]] == [
        "Para você",
        "Seus pratos",
        "Mais pedidos",
        "Cozinhas",
    ]
    dumped = response.text
    assert "Ana Alencar" not in dumped
    assert "853.055.965-81" not in dumped
    assert "ana.alencar" not in dumped
    assert "93259" not in dumped
    assert "Rua do Cedro" not in dumped
    assert "full_name" not in dumped
    assert "cpf" not in dumped
    assert "street_address" not in dumped
