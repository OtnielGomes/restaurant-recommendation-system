"""Select at most three restaurants that deliver to the session district."""

from dataclasses import dataclass

from api.recommendation.catalog import Catalog, load_catalog

LIMIT = 3


@dataclass(frozen=True)
class RecommendationFilter:
    cuisine: str | None = None
    minimum_rating: float | None = None
    price_band: str | None = None
    already_ordered: bool | None = None


@dataclass(frozen=True)
class RecommendedRestaurant:
    restaurant_id: int
    name: str
    price_band: str
    rating: float
    cuisines: frozenset[str]
    already_ordered: bool


def recommend(
    consumer_id: int,
    session_district_id: int,
    recommendation_filter: RecommendationFilter,
    catalog: Catalog | None = None,
    exclude_restaurant_ids: frozenset[int] | set[int] | None = None,
) -> list[RecommendedRestaurant]:
    loaded = catalog if catalog is not None else load_catalog()
    consumer = loaded.consumers[consumer_id]
    excluded = set(exclude_restaurant_ids or ())
    candidates = []
    for restaurant in loaded.restaurants.values():
        if restaurant.restaurant_id in excluded:
            continue
        if session_district_id not in restaurant.service_district_ids:
            continue
        if recommendation_filter.cuisine and recommendation_filter.cuisine not in restaurant.cuisines:
            continue
        if (
            recommendation_filter.minimum_rating is not None
            and restaurant.rating < recommendation_filter.minimum_rating
        ):
            continue
        if (
            recommendation_filter.price_band is not None
            and restaurant.price_band != recommendation_filter.price_band
        ):
            continue
        ordered = restaurant.restaurant_id in consumer.ordered_restaurant_ids
        if recommendation_filter.already_ordered is not None and ordered != recommendation_filter.already_ordered:
            continue
        matches_preference = bool(restaurant.cuisines & consumer.preferences)
        candidates.append((not matches_preference, -restaurant.rating, restaurant.restaurant_id, restaurant, ordered))

    candidates.sort()
    return [
        RecommendedRestaurant(
            restaurant_id=restaurant.restaurant_id,
            name=restaurant.name,
            price_band=restaurant.price_band,
            rating=restaurant.rating,
            cuisines=restaurant.cuisines,
            already_ordered=ordered,
        )
        for _, _, _, restaurant, ordered in candidates[:LIMIT]
    ]
