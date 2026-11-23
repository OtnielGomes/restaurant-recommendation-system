"""Rank the four feed sections for one session. Code orders every section."""

from dataclasses import dataclass
from datetime import datetime

from api.recommendation.catalog import Catalog, Destaque, load_catalog, turno_of

SECTION_LIMIT = 5
FOR_YOU = "Para você"
YOUR_DISHES = "Seus pratos"
MOST_ORDERED = "Mais pedidos"
CUISINES = "Cozinhas"
_LATEST_SEARCHES = 20


@dataclass(frozen=True)
class FeedRestaurant:
    restaurant_id: int
    name: str


@dataclass(frozen=True)
class FeedDish:
    dish_id: int
    name: str
    restaurant_id: int


@dataclass(frozen=True)
class FeedCuisine:
    name: str


@dataclass(frozen=True)
class FeedDestaque:
    destaque_id: int
    restaurant_id: int
    discount_percent: int


@dataclass(frozen=True)
class FeedSection:
    name: str
    items: tuple[FeedRestaurant, ...] | tuple[FeedDish, ...] | tuple[FeedCuisine, ...]


@dataclass(frozen=True)
class SessionFeed:
    destaque: FeedDestaque | None
    sections: tuple[FeedSection, ...]


@dataclass(frozen=True)
class FeedFilters:
    cuisine: str | None = None
    minimum_rating: float | None = None
    price_band: str | None = None
    already_ordered: bool | None = None
    free_delivery: bool | None = None
    maximum_delivery_minutes: int | None = None
    meal_voucher: bool | None = None


def session_feed(
    consumer_id: int,
    session_district_id: int,
    moment: datetime,
    catalog: Catalog | None = None,
    keyword: str | None = None,
    filters: FeedFilters | None = None,
    sort: str | None = None,
) -> SessionFeed:
    loaded = catalog if catalog is not None else load_catalog()
    turno = turno_of(moment)
    consumer = loaded.consumers[consumer_id]
    candidate_dishes = _dishes(loaded)
    serving = [
        restaurant
        for restaurant in loaded.restaurants.values()
        if session_district_id in restaurant.service_district_ids
    ]
    if filters is not None:
        ordered = consumer.ordered_restaurant_ids
        serving = [restaurant for restaurant in serving if _passes_filters(restaurant, filters, ordered)]
    serving_ids = {restaurant.restaurant_id for restaurant in serving}
    dishes = [dish for dish in candidate_dishes if dish.restaurant_id in serving_ids]
    dish_by_id = {dish.dish_id: dish for dish in dishes}
    keywords = _district_keywords(loaded, consumer_id, session_district_id)
    if keyword:
        keywords = (keyword.casefold(),) + keywords

    restaurant_notes, dish_notes, turno_by_restaurant, turno_by_dish = _consumer_signals(
        loaded, consumer_id, turno, dish_by_id
    )
    restaurant_popularity, dish_popularity = _popularity(loaded, session_district_id, dish_by_id)

    for_you = sorted(
        serving,
        key=lambda restaurant: _sort_prefix(restaurant, sort)
        + (
            restaurant.restaurant_id not in restaurant_notes or restaurant_notes[restaurant.restaurant_id] is None,
            -(restaurant_notes.get(restaurant.restaurant_id) or 0),
            -turno_by_restaurant.get(restaurant.restaurant_id, 0),
            not bool(restaurant.cuisines & consumer.preferences),
            not _restaurant_matches(restaurant, dishes, loaded, keywords),
            -restaurant_popularity.get(restaurant.restaurant_id, 0),
            restaurant.district_id != session_district_id,
            restaurant.restaurant_id,
        ),
    )
    your_dishes = sorted(
        [dish for dish in dishes if dish.dish_id in dish_notes],
        key=lambda dish: _sort_prefix(loaded.restaurants[dish.restaurant_id], sort)
        + (
            dish_notes[dish.dish_id] is None,
            -(dish_notes[dish.dish_id] or 0),
            -turno_by_dish.get(dish.dish_id, 0),
            dish.cuisine not in consumer.preferences,
            not _text_matches(keywords, _dish_texts(dish, loaded)),
            -dish_popularity.get(dish.dish_id, 0),
            loaded.restaurants[dish.restaurant_id].district_id != session_district_id,
            dish.dish_id,
        ),
    )
    most_ordered = sorted(
        serving,
        key=lambda restaurant: _sort_prefix(restaurant, sort)
        + (
            -restaurant_popularity.get(restaurant.restaurant_id, 0),
            restaurant.district_id != session_district_id,
            restaurant.restaurant_id,
        ),
    )
    cuisine_popularity: dict[str, int] = {}
    for dish in dishes:
        cuisine_popularity[dish.cuisine] = cuisine_popularity.get(dish.cuisine, 0) + dish_popularity.get(
            dish.dish_id, 0
        )
    consumed_cuisines = {dish_by_id[dish_id].cuisine for dish_id in turno_by_dish if dish_id in dish_by_id}
    cuisines = sorted(
        set(dish.cuisine for dish in dishes),
        key=lambda cuisine: (
            cuisine not in consumed_cuisines,
            cuisine not in consumer.preferences,
            not _text_matches(keywords, (cuisine,)),
            -cuisine_popularity.get(cuisine, 0),
            cuisine,
        ),
    )

    sections = [
        (FOR_YOU, tuple(FeedRestaurant(item.restaurant_id, item.name) for item in for_you[:SECTION_LIMIT])),
        (
            YOUR_DISHES,
            tuple(
                FeedDish(item.dish_id, item.name, item.restaurant_id) for item in your_dishes[:SECTION_LIMIT]
            ),
        ),
        (MOST_ORDERED, tuple(FeedRestaurant(item.restaurant_id, item.name) for item in most_ordered[:SECTION_LIMIT])),
        (CUISINES, tuple(FeedCuisine(name) for name in cuisines[:SECTION_LIMIT])),
    ]
    shown = _select_destaque(loaded, session_district_id, turno)
    if (
        shown is not None
        and filters is not None
        and not _passes_filters(loaded.restaurants[shown.restaurant_id], filters, consumer.ordered_restaurant_ids)
    ):
        shown = None
    return SessionFeed(
        destaque=None
        if shown is None
        else FeedDestaque(shown.destaque_id, shown.restaurant_id, shown.discount_percent),
        sections=tuple(FeedSection(name, items) for name, items in sections if items),
    )


@dataclass(frozen=True)
class _Dish:
    dish_id: int
    restaurant_id: int
    name: str
    cuisine: str


def _select_destaque(catalog: Catalog, district_id: int, turno: str) -> Destaque | None:
    matches = [
        row
        for row in catalog.destaques.values()
        if row.district_id == district_id and (row.turno is None or row.turno == turno)
    ]
    if not matches:
        return None
    return min(matches, key=lambda row: (row.turno is None, row.destaque_id))


def _dishes(catalog: Catalog) -> list[_Dish]:
    return [
        _Dish(
            dish_id=int(row["dish_id"]),
            restaurant_id=int(row["restaurant_id"]),
            name=row["name"],
            cuisine=row["cuisine"],
        )
        for row in catalog.dishes
    ]


def _district_keywords(catalog: Catalog, consumer_id: int, district_id: int) -> tuple[str, ...]:
    local = [
        search
        for search in catalog.searches.values()
        if search.consumer_id == consumer_id and search.district_id == district_id
    ]
    local.sort(key=lambda search: search.searched_at, reverse=True)
    return tuple(search.keyword.casefold() for search in local[:_LATEST_SEARCHES])


def _consumer_signals(
    catalog: Catalog,
    consumer_id: int,
    turno: str,
    dish_by_id: dict[int, _Dish],
) -> tuple[dict[int, int | None], dict[int, int | None], dict[int, int], dict[int, int]]:
    restaurant_notes: dict[int, int | None] = {}
    dish_notes: dict[int, int | None] = {}
    turno_restaurants: dict[int, int] = {}
    turno_dishes: dict[int, int] = {}
    for item in catalog.order_items.values():
        order = catalog.orders[item.order_id]
        if order.consumer_id != consumer_id:
            continue
        dish = dish_by_id.get(item.dish_id)
        if dish is None:
            continue
        _keep_best_note(restaurant_notes, dish.restaurant_id, item.consumer_note)
        _keep_best_note(dish_notes, dish.dish_id, item.consumer_note)
        if order.turno == turno:
            turno_restaurants[dish.restaurant_id] = turno_restaurants.get(dish.restaurant_id, 0) + item.quantity
            turno_dishes[dish.dish_id] = turno_dishes.get(dish.dish_id, 0) + item.quantity
    return restaurant_notes, dish_notes, turno_restaurants, turno_dishes


def _keep_best_note(notes: dict[int, int | None], key: int, note: int | None) -> None:
    if key not in notes:
        notes[key] = note
        return
    current = notes[key]
    if note is not None and (current is None or note > current):
        notes[key] = note


def _popularity(
    catalog: Catalog,
    district_id: int,
    dish_by_id: dict[int, _Dish],
) -> tuple[dict[int, int], dict[int, int]]:
    restaurant_counts: dict[int, int] = {}
    dish_counts: dict[int, int] = {}
    for order in catalog.orders.values():
        if order.delivery_district_id != district_id:
            continue
        if order.restaurant_id not in catalog.restaurants:
            continue
        restaurant_counts[order.restaurant_id] = restaurant_counts.get(order.restaurant_id, 0) + 1
    for item in catalog.order_items.values():
        order = catalog.orders[item.order_id]
        if order.delivery_district_id != district_id or item.dish_id not in dish_by_id:
            continue
        dish_counts[item.dish_id] = dish_counts.get(item.dish_id, 0) + item.quantity
    return restaurant_counts, dish_counts


def _sort_prefix(restaurant, sort: str | None) -> tuple:
    if sort == "delivery_time":
        return (restaurant.delivery_minutes,)
    if sort == "rating":
        return (-restaurant.rating,)
    return ()


def _passes_filters(restaurant, filters: FeedFilters, ordered_ids: frozenset[int]) -> bool:
    if filters.cuisine is not None and filters.cuisine.casefold() not in {name.casefold() for name in restaurant.cuisines}:
        return False
    if filters.minimum_rating is not None and restaurant.rating < filters.minimum_rating:
        return False
    if filters.price_band is not None and restaurant.price_band != filters.price_band:
        return False
    if filters.already_ordered is True and restaurant.restaurant_id not in ordered_ids:
        return False
    if filters.already_ordered is False and restaurant.restaurant_id in ordered_ids:
        return False
    if filters.free_delivery is True and not restaurant.free_delivery:
        return False
    if filters.maximum_delivery_minutes is not None and restaurant.delivery_minutes > filters.maximum_delivery_minutes:
        return False
    if filters.meal_voucher is True and not restaurant.accepts_meal_voucher:
        return False
    return True


def _restaurant_matches(restaurant, dishes: list[_Dish], catalog: Catalog, keywords: tuple[str, ...]) -> bool:
    texts = [restaurant.name, *restaurant.cuisines]
    for dish in dishes:
        if dish.restaurant_id != restaurant.restaurant_id:
            continue
        texts.append(dish.name)
        texts.extend(catalog.ingredients_by_dish.get(dish.dish_id, ()))
    return _text_matches(keywords, texts)


def _dish_texts(dish: _Dish, catalog: Catalog) -> tuple[str, ...]:
    restaurant = catalog.restaurants[dish.restaurant_id]
    return (dish.name, dish.cuisine, restaurant.name, *catalog.ingredients_by_dish.get(dish.dish_id, ()))


def _text_matches(keywords: tuple[str, ...], texts) -> bool:
    folded = [text.casefold() for text in texts]
    return any(keyword in text for keyword in keywords for text in folded)
