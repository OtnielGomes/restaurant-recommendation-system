"""Rank the four feed sections for one session. Code orders every section."""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime

from api.recommendation.catalog import Catalog, ConsumptionFact, Destaque, turno_of

SECTION_LIMIT = 5
COSINE_FLOOR = 0.8
NEIGHBOR_CAP = 2
FOR_YOU = "Para você"
YOUR_DISHES = "Seus pratos"
MOST_ORDERED = "Mais pedidos"
CUISINES = "Cozinhas"
_LATEST_SEARCHES = 20


@dataclass(frozen=True)
class FeedRestaurant:
    restaurant_id: int
    name: str
    price_band: str = ""
    rating: float = 0.0
    delivery_minutes: int = 0
    cuisines: tuple[str, ...] = ()
    free_delivery: bool = False
    meal_voucher: bool = False
    already_ordered: bool = False


@dataclass(frozen=True)
class FeedDish:
    dish_id: int
    name: str
    restaurant_id: int
    cuisine: str = ""
    restaurant_name: str = ""


@dataclass(frozen=True)
class FeedCuisine:
    name: str


@dataclass(frozen=True)
class FeedDestaque:
    destaque_id: int
    restaurant_id: int
    discount_percent: int
    restaurant_name: str = ""


@dataclass(frozen=True)
class FeedSection:
    name: str
    items: tuple[FeedRestaurant, ...] | tuple[FeedDish, ...] | tuple[FeedCuisine, ...]


ABSENCE_SENTENCE = "Essa cozinha não está nos dados."


@dataclass(frozen=True)
class SessionFeed:
    destaque: FeedDestaque | None
    sections: tuple[FeedSection, ...]
    absence_sentence: str = ""


@dataclass(frozen=True)
class FeedFilters:
    cuisine: str | None = None
    minimum_rating: float | None = None
    price_band: str | None = None
    already_ordered: bool | None = None
    free_delivery: bool | None = None
    maximum_delivery_minutes: int | None = None
    meal_voucher: bool | None = None
    dropped_cuisine: str | None = None


def session_feed(
    consumer_id: int,
    session_district_id: int,
    moment: datetime,
    catalog: Catalog,
    keyword: str | None = None,
    filters: FeedFilters | None = None,
    sort: str | None = None,
    closed_terms: tuple[str, ...] = (),
    embed: Callable[[str], tuple[float, ...]] | None = None,
) -> SessionFeed:
    loaded = catalog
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
    keywords = _district_keywords(loaded, consumer_id, session_district_id)
    dropped = None if filters is None else filters.dropped_cuisine
    remaining = _without_dropped_cuisine(keyword, dropped)
    typed_terms = [remaining.casefold()] if remaining else []
    typed_terms.extend(term.casefold() for term in closed_terms)
    typed = tuple(typed_terms)
    if typed:
        keywords = typed + keywords
    vector = None
    if embed is not None and remaining:
        vector = embed(remaining)
    recall = _Recall(set(), set(), set())
    if vector is not None:
        from api.recommendation.store import recall_neighbors

        hits = recall_neighbors(session_district_id, vector, COSINE_FLOOR, NEIGHBOR_CAP)
        recall = _recall_from_hits(hits)
    if typed or vector is not None:
        serving = [
            restaurant
            for restaurant in serving
            if _in_semantic_busca(restaurant, candidate_dishes, loaded, typed, recall)
        ]
    serving_ids = {restaurant.restaurant_id for restaurant in serving}
    dishes = [dish for dish in candidate_dishes if dish.restaurant_id in serving_ids]
    dish_by_id = {dish.dish_id: dish for dish in dishes}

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
            not (
                restaurant.restaurant_id in recall.restaurant_ids
                or _restaurant_matches(restaurant, dishes, loaded, keywords)
            ),
            -restaurant_popularity.get(restaurant.restaurant_id, 0),
            restaurant.district_id != session_district_id,
            restaurant.restaurant_id,
        ),
    )
    if not typed and vector is None:
        dish_pool = [dish for dish in dishes if dish.dish_id in dish_notes]
    else:
        dish_pool = [
            dish
            for dish in dishes
            if dish.dish_id in dish_notes
            or dish.dish_id in recall.dish_ids
            or _text_matches(typed, _dish_texts(dish, loaded))
        ]
    your_dishes = sorted(
        dish_pool,
        key=lambda dish: _sort_prefix(loaded.restaurants[dish.restaurant_id], sort)
        + (
            dish_notes.get(dish.dish_id) is None,
            -(dish_notes.get(dish.dish_id) or 0),
            -turno_by_dish.get(dish.dish_id, 0),
            dish.cuisine not in consumer.preferences,
            not (dish.dish_id in recall.dish_ids or _text_matches(keywords, _dish_texts(dish, loaded))),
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
    cuisine_names = set(dish.cuisine for dish in dishes)
    if vector is not None:
        cuisine_names = {
            cuisine
            for cuisine in cuisine_names
            if cuisine in recall.cuisines or _text_matches(typed, (cuisine,))
        }
    cuisines = sorted(
        cuisine_names,
        key=lambda cuisine: (
            cuisine not in consumed_cuisines,
            cuisine not in consumer.preferences,
            not (cuisine in recall.cuisines or _text_matches(keywords, (cuisine,))),
            -cuisine_popularity.get(cuisine, 0),
            cuisine,
        ),
    )

    ordered_ids = consumer.ordered_restaurant_ids
    sections = [
        (FOR_YOU, tuple(_restaurant_item(item, ordered_ids) for item in for_you[:SECTION_LIMIT])),
        (
            YOUR_DISHES,
            tuple(
                FeedDish(
                    item.dish_id,
                    item.name,
                    item.restaurant_id,
                    item.cuisine,
                    loaded.restaurants[item.restaurant_id].name,
                )
                for item in your_dishes[:SECTION_LIMIT]
            ),
        ),
        (MOST_ORDERED, tuple(_restaurant_item(item, ordered_ids) for item in most_ordered[:SECTION_LIMIT])),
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
        else FeedDestaque(
            shown.destaque_id,
            shown.restaurant_id,
            shown.discount_percent,
            loaded.restaurants[shown.restaurant_id].name,
        ),
        sections=tuple(FeedSection(name, items) for name, items in sections if items),
        absence_sentence=ABSENCE_SENTENCE if filters is not None and filters.dropped_cuisine else "",
    )


@dataclass(frozen=True)
class _Dish:
    dish_id: int
    restaurant_id: int
    name: str
    cuisine: str


def _without_dropped_cuisine(keyword: str | None, dropped: str | None) -> str | None:
    """A dropped cozinha is not matched or embedded, even inside a longer busca."""
    if not keyword:
        return None
    if not dropped:
        return keyword
    cleaned = " ".join(keyword.casefold().replace(dropped.casefold(), " ").split())
    return cleaned or None


def _restaurant_item(restaurant, ordered_ids: frozenset[int]) -> FeedRestaurant:
    return FeedRestaurant(
        restaurant.restaurant_id,
        restaurant.name,
        restaurant.price_band,
        restaurant.rating,
        restaurant.delivery_minutes,
        tuple(sorted(restaurant.cuisines)),
        restaurant.free_delivery,
        restaurant.accepts_meal_voucher,
        restaurant.restaurant_id in ordered_ids,
    )


def _facts(catalog: Catalog) -> tuple[ConsumptionFact, ...]:
    if catalog.facts is not None:
        return catalog.facts
    return tuple(
        ConsumptionFact(
            order_item_id=item.order_item_id,
            order_id=order.order_id,
            consumer_id=order.consumer_id,
            restaurant_id=order.restaurant_id,
            dish_id=item.dish_id,
            delivery_district_id=order.delivery_district_id,
            ordered_at=order.ordered_at,
            quantity=item.quantity,
            unit_price=item.unit_price,
            consumer_note=item.consumer_note,
        )
        for item in catalog.order_items.values()
        for order in (catalog.orders[item.order_id],)
    )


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
    for fact in _facts(catalog):
        if fact.consumer_id != consumer_id:
            continue
        dish = dish_by_id.get(fact.dish_id)
        if dish is None:
            continue
        _keep_best_note(restaurant_notes, dish.restaurant_id, fact.consumer_note)
        _keep_best_note(dish_notes, fact.dish_id, fact.consumer_note)
        if turno_of(fact.ordered_at) == turno:
            turno_restaurants[dish.restaurant_id] = turno_restaurants.get(dish.restaurant_id, 0) + fact.quantity
            turno_dishes[fact.dish_id] = turno_dishes.get(fact.dish_id, 0) + fact.quantity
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
    seen_orders: set[int] = set()
    for fact in _facts(catalog):
        if fact.delivery_district_id != district_id or fact.restaurant_id not in catalog.restaurants:
            continue
        if fact.order_id not in seen_orders:
            seen_orders.add(fact.order_id)
            restaurant_counts[fact.restaurant_id] = restaurant_counts.get(fact.restaurant_id, 0) + 1
        if fact.dish_id in dish_by_id:
            dish_counts[fact.dish_id] = dish_counts.get(fact.dish_id, 0) + fact.quantity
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


@dataclass(frozen=True)
class _Recall:
    restaurant_ids: set[int]
    dish_ids: set[int]
    cuisines: set[str]


def _recall_from_hits(hits: tuple[dict, ...]) -> _Recall:
    restaurant_ids: set[int] = set()
    dish_ids: set[int] = set()
    cuisines: set[str] = set()
    for hit in hits:
        if hit["restaurant_id"] is not None:
            restaurant_ids.add(hit["restaurant_id"])
        if hit["dish_id"] is not None:
            dish_ids.add(hit["dish_id"])
        if hit["kind"] == "cuisine":
            cuisines.add(hit["label"])
    return _Recall(restaurant_ids, dish_ids, cuisines)


def _in_semantic_busca(
    restaurant,
    dishes: list[_Dish],
    catalog: Catalog,
    typed: tuple[str, ...],
    recall: _Recall,
) -> bool:
    if restaurant.restaurant_id in recall.restaurant_ids:
        return True
    if any(dish.restaurant_id == restaurant.restaurant_id and dish.dish_id in recall.dish_ids for dish in dishes):
        return True
    return _restaurant_matches(restaurant, dishes, catalog, typed)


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
