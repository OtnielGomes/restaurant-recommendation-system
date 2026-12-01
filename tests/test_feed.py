"""Session feed section order, cap, service area, and popularity across turnos."""

from datetime import datetime

from api.recommendation.catalog import (
    Catalog,
    Consumer,
    Destaque,
    Order,
    OrderItem,
    Restaurant,
    Search,
)
from api.recommendation.feed import FeedFilters, session_feed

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
    sections = session_feed(1, 1, MORNING, catalog=_catalog()).sections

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

    sections = session_feed(1, 1, MORNING, catalog=catalog).sections

    assert [section.name for section in sections] == ["Para você", "Mais pedidos", "Cozinhas"]
    assert [len(section.items) for section in sections] == [5, 5, 1]
    assert [item.restaurant_id for item in sections[0].items] == [1, 2, 3, 4, 5]


def test_a_restaurant_outside_the_service_area_stays_out_and_proximity_is_first():
    sections = session_feed(1, 1, MORNING, catalog=_catalog()).sections
    shown = [item.restaurant_id for section in sections if section.name == "Mais pedidos" for item in section.items]

    assert 3 not in shown
    assert shown[0] == 1


def test_mais_pedidos_counts_night_orders_in_a_morning_session():
    sections = session_feed(1, 1, MORNING, catalog=_catalog()).sections
    mais = next(section for section in sections if section.name == "Mais pedidos")

    assert [item.restaurant_id for item in mais.items] == [1, 2, 4]


def test_a_keyword_keeps_only_the_restaurant_with_the_listed_ingredient():
    restaurants = {
        1: _restaurant(1, 1, {1}, set()),
        2: _restaurant(2, 1, {1}, set()),
    }
    catalog = Catalog(
        consumers={1: Consumer(1, "Ada", 1, frozenset(), frozenset())},
        restaurants=restaurants,
        districts={1: "Pinheiros"},
        dishes=(
            {"dish_id": "100", "restaurant_id": "1", "name": "Pizza", "cuisine": "italiana"},
            {"dish_id": "200", "restaurant_id": "2", "name": "Taco", "cuisine": "mexicana"},
        ),
        orders={},
        order_items={},
        ingredients_by_dish={200: frozenset({"mussarela"})},
        searches={},
        destaques={},
    )

    sections = session_feed(1, 1, MORNING, catalog=catalog, keyword="Mussarela").sections
    shown = [item.restaurant_id for section in sections if section.name == "Para você" for item in section.items]

    assert shown == [2]


def test_only_the_latest_twenty_searches_for_this_consumer_and_district_change_order():
    restaurants = {
        1: _restaurant(1, 1, {1}, set()),
        2: _restaurant(2, 1, {1}, set()),
    }
    searches = {
        index: Search(index, 1, 1, f"word{index}", "manha", datetime(2026, 11, 1, 12, index, 0))
        for index in range(1, 21)
    }
    searches[21] = Search(21, 1, 1, "R2", "manha", datetime(2026, 10, 1, 12, 0, 0))
    searches[22] = Search(22, 1, 9, "R2", "manha", datetime(2026, 11, 21, 12, 0, 0))
    searches[23] = Search(23, 8, 1, "R2", "manha", datetime(2026, 11, 21, 12, 1, 0))
    catalog = Catalog(
        consumers={1: Consumer(1, "Ada", 1, frozenset(), frozenset())},
        restaurants=restaurants,
        districts={1: "Pinheiros", 9: "Moema"},
        dishes=(),
        orders={},
        order_items={},
        ingredients_by_dish={},
        searches=searches,
        destaques={},
    )

    sections = session_feed(1, 1, MORNING, catalog=catalog).sections
    para_voce = next(section for section in sections if section.name == "Para você")

    assert [item.restaurant_id for item in para_voce.items] == [1, 2]

    searches[24] = Search(24, 1, 1, "R2", "manha", datetime(2026, 11, 21, 12, 2, 0))
    matched = session_feed(1, 1, MORNING, catalog=catalog).sections
    para_voce = next(section for section in matched if section.name == "Para você")
    assert [item.restaurant_id for item in para_voce.items] == [2, 1]


def test_a_minimum_rating_filter_drops_the_restaurant_and_its_dish_and_cuisine():
    restaurants = {
        1: _restaurant(1, 1, {1}, {"italiana"}),
        2: Restaurant(
            restaurant_id=2,
            name="R2",
            price_band="alta",
            rating=4.8,
            district_id=1,
            delivery_minutes=15,
            free_delivery=True,
            accepts_meal_voucher=True,
            cuisines=frozenset({"mexicana"}),
            service_district_ids=frozenset({1}),
        ),
    }
    catalog = Catalog(
        consumers={1: Consumer(1, "Ada", 1, frozenset(), frozenset({1}))},
        restaurants=restaurants,
        districts={1: "Pinheiros"},
        dishes=(
            {"dish_id": "100", "restaurant_id": "1", "name": "Pizza", "cuisine": "italiana"},
            {"dish_id": "200", "restaurant_id": "2", "name": "Taco", "cuisine": "mexicana"},
        ),
        orders={10: Order(10, 1, 1, datetime(2026, 11, 20, 8, 0, 0), 1)},
        order_items={1: OrderItem(1, 10, 100, 1, 10.0, 4)},
        ingredients_by_dish={},
        searches={},
        destaques={},
    )

    sections = session_feed(
        1,
        1,
        MORNING,
        catalog=catalog,
        filters=FeedFilters(minimum_rating=4.5),
    ).sections

    assert [item.restaurant_id for section in sections if section.name == "Para você" for item in section.items] == [2]
    assert [section.name for section in sections if section.name == "Seus pratos"] == []
    assert [item.name for section in sections if section.name == "Cozinhas" for item in section.items] == ["mexicana"]


def test_delivery_time_sort_reorders_restaurants_and_dishes_follow_their_restaurant():
    restaurants = {
        1: Restaurant(
            restaurant_id=1,
            name="R1",
            price_band="media",
            rating=4.9,
            district_id=1,
            delivery_minutes=40,
            free_delivery=False,
            accepts_meal_voucher=False,
            cuisines=frozenset({"italiana"}),
            service_district_ids=frozenset({1}),
        ),
        2: Restaurant(
            restaurant_id=2,
            name="R2",
            price_band="media",
            rating=3.0,
            district_id=1,
            delivery_minutes=10,
            free_delivery=False,
            accepts_meal_voucher=False,
            cuisines=frozenset({"mexicana"}),
            service_district_ids=frozenset({1}),
        ),
    }
    catalog = Catalog(
        consumers={1: Consumer(1, "Ada", 1, frozenset({"italiana"}), frozenset())},
        restaurants=restaurants,
        districts={1: "Pinheiros"},
        dishes=(
            {"dish_id": "100", "restaurant_id": "1", "name": "Pizza", "cuisine": "italiana"},
            {"dish_id": "200", "restaurant_id": "2", "name": "Taco", "cuisine": "mexicana"},
        ),
        orders={
            10: Order(10, 1, 1, datetime(2026, 11, 20, 8, 0, 0), 1),
            11: Order(11, 1, 2, datetime(2026, 11, 20, 8, 30, 0), 1),
        },
        order_items={
            1: OrderItem(1, 10, 100, 1, 10.0, 5),
            2: OrderItem(2, 11, 200, 1, 10.0, 1),
        },
        ingredients_by_dish={},
        searches={},
        destaques={},
    )

    plain = session_feed(1, 1, MORNING, catalog=catalog).sections
    sorted_feed = session_feed(1, 1, MORNING, catalog=catalog, sort="delivery_time").sections

    def ids(feed, name):
        return [item.restaurant_id for section in feed if section.name == name for item in section.items]

    def dish_ids(feed):
        return [item.dish_id for section in feed if section.name == "Seus pratos" for item in section.items]

    def cuisines(feed):
        return [item.name for section in feed if section.name == "Cozinhas" for item in section.items]

    assert ids(plain, "Para você") == [1, 2]
    assert ids(sorted_feed, "Para você") == [2, 1]
    assert ids(sorted_feed, "Mais pedidos") == [2, 1]
    assert dish_ids(plain) == [100, 200]
    assert dish_ids(sorted_feed) == [200, 100]
    assert cuisines(plain) == cuisines(sorted_feed)


def test_one_destaque_sits_above_para_voce():
    base = _catalog()
    morning_row = Destaque(2, restaurant_id=2, district_id=1, discount_percent=15, turno="manha")
    all_day = Destaque(1, restaurant_id=1, district_id=1, discount_percent=37, turno=None)
    other_district = Destaque(3, restaurant_id=4, district_id=9, discount_percent=50, turno="manha")
    tied = Destaque(8, restaurant_id=4, district_id=1, discount_percent=10, turno="manha")
    lower_id = Destaque(5, restaurant_id=1, district_id=1, discount_percent=20, turno="manha")

    turno_wins = session_feed(
        1,
        1,
        MORNING,
        catalog=_with_destaques(base, morning_row, all_day, other_district),
    )
    assert turno_wins.destaque is not None
    assert turno_wins.destaque.discount_percent == 15
    assert turno_wins.destaque.restaurant_id == 2
    assert turno_wins.sections[0].name == "Para você"

    id_wins = session_feed(
        1,
        1,
        MORNING,
        catalog=_with_destaques(base, tied, lower_id),
    )
    assert id_wins.destaque is not None
    assert id_wins.destaque.destaque_id == 5
    assert id_wins.destaque.discount_percent == 20

    empty = session_feed(1, 1, MORNING, catalog=_with_destaques(base, other_district))
    assert empty.destaque is None
    assert empty.sections[0].name == "Para você"


def test_a_filter_the_chosen_restaurant_fails_hides_the_destaque():
    base = _catalog()
    voucher_restaurant = Restaurant(
        restaurant_id=4,
        name="R4",
        price_band="media",
        rating=4.0,
        district_id=1,
        delivery_minutes=30,
        free_delivery=False,
        accepts_meal_voucher=True,
        cuisines=frozenset({"arabe"}),
        service_district_ids=frozenset({1}),
    )
    restaurants = {**base.restaurants, 4: voucher_restaurant}
    chosen = Destaque(2, restaurant_id=2, district_id=1, discount_percent=15, turno="manha")
    other = Destaque(5, restaurant_id=4, district_id=1, discount_percent=40, turno="manha")
    catalog = _with_destaques(
        Catalog(
            consumers=base.consumers,
            restaurants=restaurants,
            districts=base.districts,
            dishes=base.dishes,
            orders=base.orders,
            order_items=base.order_items,
            ingredients_by_dish=base.ingredients_by_dish,
            searches=base.searches,
            destaques={},
        ),
        chosen,
        other,
    )

    hidden = session_feed(1, 1, MORNING, catalog=catalog, filters=FeedFilters(meal_voucher=True))
    kept = session_feed(1, 1, MORNING, catalog=catalog, filters=FeedFilters(minimum_rating=3.0))
    untouched = session_feed(1, 1, MORNING, catalog=catalog, keyword="sem-match", sort="rating")

    assert hidden.destaque is None
    assert kept.destaque is not None
    assert kept.destaque.destaque_id == 2
    assert untouched.destaque is not None
    assert untouched.destaque.destaque_id == 2


def test_closed_terms_join_the_keyword_and_are_not_stored_searches():
    catalog = _named_catalog(("Sopa", "Casa do Largo", "Longe"))
    stored = dict(catalog.searches)

    restricted = session_feed(
        1,
        1,
        MORNING,
        catalog,
        keyword="sopa",
        closed_terms=("CASA DO LARGO",),
    )
    later = session_feed(1, 1, MORNING, catalog)

    assert _restaurant_ids(restricted) == [1, 2]
    assert _restaurant_ids(later) == [1, 2, 3]
    assert catalog.searches == stored


def test_a_dropped_cuisine_leaves_the_remaining_keyword_and_the_absence_sentence():
    catalog = _named_catalog(("Sopa House", "Tailandesa"))

    feed = session_feed(
        1,
        1,
        MORNING,
        catalog,
        keyword="sopa tailandesa",
        filters=FeedFilters(dropped_cuisine="tailandesa"),
    )

    assert _restaurant_ids(feed) == [1]
    assert feed.absence_sentence == "Essa cozinha não está nos dados."


def test_embed_is_not_called_when_the_dropped_cuisine_is_the_whole_keyword():
    catalog = _named_catalog(("Sopa House", "Tailandesa"))

    def embed(text: str) -> tuple[float, ...]:
        raise AssertionError(text)

    plain = session_feed(
        1,
        1,
        MORNING,
        catalog,
        filters=FeedFilters(dropped_cuisine="tailandesa"),
    )
    cleaned = session_feed(
        1,
        1,
        MORNING,
        catalog,
        keyword="Tailandesa",
        filters=FeedFilters(dropped_cuisine="tailandesa"),
        embed=embed,
    )

    assert cleaned.sections == plain.sections
    assert cleaned.absence_sentence == "Essa cozinha não está nos dados."


def _named_catalog(names: tuple[str, ...]) -> Catalog:
    restaurants = {
        index: Restaurant(
            restaurant_id=index,
            name=name,
            price_band="media",
            rating=4.0,
            district_id=1,
            delivery_minutes=30,
            free_delivery=False,
            accepts_meal_voucher=False,
            cuisines=frozenset({"italiana"}),
            service_district_ids=frozenset({1}),
        )
        for index, name in enumerate(names, start=1)
    }
    return Catalog(
        consumers={1: Consumer(1, "Ada", 1, frozenset(), frozenset())},
        restaurants=restaurants,
        districts={1: "Pinheiros"},
        dishes=(),
        orders={},
        order_items={},
        ingredients_by_dish={},
        searches={1: Search(1, 1, 1, "nada", "manha", MORNING)},
        destaques={},
    )


def _restaurant_ids(feed) -> list[int]:
    return [
        item.restaurant_id
        for section in feed.sections
        if section.name == "Para você"
        for item in section.items
    ]


def _with_destaques(catalog: Catalog, *rows: Destaque) -> Catalog:
    return Catalog(
        consumers=catalog.consumers,
        restaurants=catalog.restaurants,
        districts=catalog.districts,
        dishes=catalog.dishes,
        orders=catalog.orders,
        order_items=catalog.order_items,
        ingredients_by_dish=catalog.ingredients_by_dish,
        searches=catalog.searches,
        destaques={row.destaque_id: row for row in rows},
    )
