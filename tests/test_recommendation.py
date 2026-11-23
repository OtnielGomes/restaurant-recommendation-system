"""Coded recommendation for one consumer and one session district."""

from api.recommendation import RecommendationFilter, recommend


def test_session_district_ranks_matching_preference_then_rating():
    results = recommend(
        consumer_id=1,
        session_district_id=1,
        recommendation_filter=RecommendationFilter(),
    )

    assert [item.restaurant_id for item in results] == [2, 11, 23]
    assert [item.already_ordered for item in results] == [True, False, True]
    assert 18 not in [item.restaurant_id for item in results]


def test_structured_filter_keeps_at_most_three_inside_the_service_area():
    results = recommend(
        consumer_id=1,
        session_district_id=1,
        recommendation_filter=RecommendationFilter(
            cuisine="mexicana",
            minimum_rating=4.6,
            price_band="media",
        ),
    )

    assert [item.restaurant_id for item in results] == [2, 23]


def test_empty_match_stays_empty():
    results = recommend(
        consumer_id=1,
        session_district_id=2,
        recommendation_filter=RecommendationFilter(cuisine="italiana"),
    )

    assert results == []


def test_only_already_ordered_excludes_a_new_restaurant():
    results = recommend(
        consumer_id=1,
        session_district_id=1,
        recommendation_filter=RecommendationFilter(already_ordered=True),
    )

    assert [item.restaurant_id for item in results] == [2, 23, 26]
    assert all(item.already_ordered for item in results)


def test_another_recommendation_drops_the_restaurants_just_shown():
    results = recommend(
        consumer_id=1,
        session_district_id=1,
        recommendation_filter=RecommendationFilter(),
        exclude_restaurant_ids={2, 11, 23},
    )

    assert 2 not in [item.restaurant_id for item in results]
    assert 11 not in [item.restaurant_id for item in results]
    assert 23 not in [item.restaurant_id for item in results]
    assert len(results) == 3
