"""Session feed read from Postgres loaded with the current seed."""

from datetime import datetime

from fastapi.testclient import TestClient

from api.main import app
from api.recommendation.feed import FeedFilters, session_feed
from api.recommendation.store import load_feed_catalog, load_seed
from evals.release_experiment import GOLDEN_CASES, section_tokens

MORNING = datetime(2026, 11, 21, 8, 0, 0)
NIGHT = datetime(2026, 11, 21, 20, 0, 0)
client = TestClient(app)


def test_a_session_feed_from_postgres_matches_the_current_seed(seeded_database):
    load_seed()
    catalog = load_feed_catalog()
    feed = session_feed(1, 1, MORNING, catalog)
    case = next(item for item in GOLDEN_CASES if item.case_id == "service-area")

    assert feed.destaque is not None
    assert feed.destaque.discount_percent == 20
    assert section_tokens(feed) == case.expected_sections
    assert all(len(section.items) <= 5 for section in feed.sections)
    assert [item.restaurant_id for item in feed.sections[0].items if item.already_ordered] == list(
        case.expected_restaurant_ids
    )

    night = session_feed(1, 1, NIGHT, catalog)
    assert [item.restaurant_id for item in night.sections[2].items] == [
        item.restaurant_id for item in feed.sections[2].items
    ]

    by_time = session_feed(1, 1, MORNING, catalog, sort="delivery_time")
    assert [item.restaurant_id for item in by_time.sections[0].items] != [
        item.restaurant_id for item in feed.sections[0].items
    ]
    assert [item.name for item in by_time.sections[3].items] == [item.name for item in feed.sections[3].items]

    empty = session_feed(1, 1, MORNING, catalog, filters=FeedFilters(minimum_rating=6))
    assert empty.sections == ()


def test_a_restaurant_and_dish_with_no_consumption_stay_in_the_feed(seeded_database):
    feed = session_feed(
        1,
        1,
        MORNING,
        load_feed_catalog(),
        filters=FeedFilters(cuisine="africana", meal_voucher=True),
    )

    assert [section.name for section in feed.sections] == ["Para você", "Mais pedidos", "Cozinhas"]
    assert feed.sections[0].items[0].restaurant_id == 113
    assert feed.sections[0].items[0].already_ordered is False
    assert [item.name for item in feed.sections[2].items] == ["africana"]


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
