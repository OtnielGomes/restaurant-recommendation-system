"""The catalog loads every feed column without calling a model."""

from datetime import datetime, timezone

from api.recommendation.cards import card_paragraph
from api.recommendation.catalog import load_catalog, session_moment, turno_of


def test_loaded_catalog_exposes_one_of_each_new_feed_fact():
    catalog = load_catalog()

    restaurant = catalog.restaurants[1]
    assert restaurant.district_id == 1
    assert restaurant.delivery_minutes == 28
    assert restaurant.free_delivery is True
    assert restaurant.accepts_meal_voucher is False

    assert catalog.orders[1].turno == "manha"
    assert catalog.orders[4].turno == "almoco"
    assert catalog.orders[12].turno == "tarde"
    assert catalog.orders[23].turno == "jantar"

    assert catalog.order_items[1].consumer_note == 1
    assert catalog.order_items[5].consumer_note is None

    assert "guacamole" in catalog.ingredients_by_dish[1]
    assert catalog.searches[1].keyword == "Calzone"
    assert catalog.searches[1].turno == "tarde"
    assert catalog.destaques[1].discount_percent == 37
    assert catalog.destaques[1].turno is None
    assert catalog.destaques[7].turno == "manha"

    seen = []

    def writer(prompt: str) -> str:
        seen.append(prompt)
        return "Forno da Praça serve Quesadilla."

    card_paragraph(
        name=restaurant.name,
        cuisines=sorted(restaurant.cuisines),
        price_band=restaurant.price_band,
        rating=restaurant.rating,
        already_ordered=True,
        dish="Quesadilla",
        relato=None,
        writer=writer,
    )
    assert "consumer_note" not in seen[0]
    assert "nota do consumidor" not in seen[0].casefold()


def test_seventeen_forty_two_utc_is_almoco_in_sao_paulo():
    instant = datetime(2026, 1, 15, 17, 42, tzinfo=timezone.utc)
    assert turno_of(session_moment(instant)) == "almoco"
