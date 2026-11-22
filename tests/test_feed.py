"""Session feed section order, cap, service area, and popularity across turnos."""

from datetime import datetime

from recommendation.catalog import (
    Catalog,
    Consumer,
    Order,
    OrderItem,
    Restaurant,
    Search,
)
from recommendation.feed import session_feed

MORNING = datetime(2026, 11, 21, 8, 0, 0)


def _restaurant(restaurant_id: int, district_id: int, service: set[int], cuisines: set[str]) -> Restaurant:
    return Restaurant(
        restaurant_id=restaurant_id,
        name=f"R{restaurant_id}",
        price_band="media",
        rating=4.0,
        district_id=district_id,
        delivery_minutes=30,
        free_delivery=False,
        accepts_meal_voucher=False,
        cuisines=frozenset(cuisines),
        service_district_ids=frozenset(service),
    )


def _catalog() -> Catalog:
    restaurants = {
        1: _restaurant(1, 1, {1}, {"italiana"}),
        2: _restaurant(2, 2, {1}, {"mexicana"}),
        3: _restaurant(3, 9, {9}, {"japonesa"}),
        4: _restaurant(4, 1, {1}, {"arabe"}),
    }
    orders = {
        10: Order(10, 1, 1, datetime(2026, 11, 20, 20, 0, 0), 1),
        11: Order(11, 1, 1, datetime(2026, 11, 20, 21, 0, 0), 1),
        12: Order(12, 9, 2, datetime(2026, 11, 20, 22, 0, 0), 1),
    }
    items = {
        1: OrderItem(1, 10, 100, 1, 10.0, None),
        2: OrderItem(2, 11, 100, 1, 10.0, 5),
        3: OrderItem(3, 12, 200, 1, 10.0, None),
    }
    dishes = (
        {"dish_id": "100", "restaurant_id": "1", "name": "Pizza", "cuisine": "italiana"},
        {"dish_id": "200", "restaurant_id": "2", "name": "Taco", "cuisine": "mexicana"},
        {"dish_id": "300", "restaurant_id": "3", "name": "Sushi", "cuisine": "japonesa"},
    )
    return Catalog(
        consumers={
            1: Consumer(1, "Ada", 1, frozenset({"italiana"}), frozenset({1})),
        },
        restaurants=restaurants,
        districts={1: "Pinheiros", 2: "Alto de Pinheiros", 9: "Moema"},
        dishes=dishes,
        orders=orders,
        order_items=items,
        ingredients_by_dish={},
        searches={
            1: Search(1, 1, 1, "Taco", "jantar", datetime(2026, 11, 19, 19, 0, 0)),
        },
        destaques={},
    )


def test_morning_session_returns_the_four_sections_in_order():
    sections = session_feed(1, 1, MORNING, catalog=_catalog())

    assert [section.name for section in sections] == [
        "Para você",
        "Seus pratos",
        "Mais pedidos",
        "Cozinhas",
    ]
    assert [item.restaurant_id for item in sections[0].items] == [1, 2, 4]
    assert [item.dish_id for item in sections[1].items] == [100]
    assert [item.restaurant_id for item in sections[2].items] == [1, 2, 4]
    assert [item.name for item in sections[3].items] == ["italiana", "mexicana"]


def test_each_section_stops_at_five_and_an_empty_one_is_omitted():
    restaurants = {
        index: _restaurant(index, 1, {1}, {"italiana"}) for index in range(1, 8)
    }
    catalog = Catalog(
        consumers={1: Consumer(1, "Ada", 1, frozenset(), frozenset())},
        restaurants=restaurants,
        districts={1: "Pinheiros"},
        dishes=({"dish_id": "1", "restaurant_id": "1", "name": "Pizza", "cuisine": "italiana"},),
        orders={},
        order_items={},
        ingredients_by_dish={},
        searches={},
        destaques={},
    )

    sections = session_feed(1, 1, MORNING, catalog=catalog)

    assert [section.name for section in sections] == ["Para você", "Mais pedidos", "Cozinhas"]
    assert [len(section.items) for section in sections] == [5, 5, 1]
    assert [item.restaurant_id for item in sections[0].items] == [1, 2, 3, 4, 5]


def test_a_restaurant_outside_the_service_area_stays_out_and_proximity_is_first():
    sections = session_feed(1, 1, MORNING, catalog=_catalog())
    shown = [item.restaurant_id for section in sections if section.name == "Mais pedidos" for item in section.items]

    assert 3 not in shown
    assert shown[0] == 1


def test_mais_pedidos_counts_night_orders_in_a_morning_session():
    sections = session_feed(1, 1, MORNING, catalog=_catalog())
    mais = next(section for section in sections if section.name == "Mais pedidos")

    assert [item.restaurant_id for item in mais.items] == [1, 2, 4]
