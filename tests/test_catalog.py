"""The catalog loads every feed column without calling a model."""

from datetime import datetime, timezone

from api.recommendation.cards import card_paragraph
from api.recommendation.catalog import load_catalog, session_moment, turno_of


def test_loaded_catalog_exposes_one_of_each_new_feed_fact():
    catalog = load_catalog()

    restaurant = catalog.restaurants[1]
    assert restaurant.delivery_minutes > 0
    assert isinstance(restaurant.free_delivery, bool)
    assert isinstance(restaurant.accepts_meal_voucher, bool)

    assert {order.turno for order in catalog.orders.values()} == {"manha", "almoco", "tarde", "jantar"}
    notes = [item.consumer_note for item in catalog.order_items.values()]
    assert any(note is None for note in notes)
    assert any(isinstance(note, int) for note in notes)
    assert any(catalog.ingredients_by_dish.values())
    assert catalog.searches
    assert catalog.destaques
    assert any(row.turno == "manha" for row in catalog.destaques.values())

    seen = []

    def writer(prompt: str) -> str:
        seen.append(prompt)
        return "O restaurante serve o prato."

    dish = next(row["name"] for row in catalog.dishes if row["restaurant_id"] == "1")
    card_paragraph(
        name=restaurant.name,
        cuisines=sorted(restaurant.cuisines),
        price_band=restaurant.price_band,
        rating=restaurant.rating,
        already_ordered=True,
        dish=dish,
        relato=None,
        writer=writer,
    )
    assert "consumer_note" not in seen[0]
    assert "nota do consumidor" not in seen[0].casefold()


def test_seventeen_forty_two_utc_is_almoco_in_sao_paulo():
    instant = datetime(2026, 1, 15, 17, 42, tzinfo=timezone.utc)
    assert turno_of(session_moment(instant)) == "almoco"
