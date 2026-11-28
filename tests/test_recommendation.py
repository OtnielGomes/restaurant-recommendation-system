"""Coded recommendation for one consumer and one session district."""

from api.recommendation import RecommendationFilter, recommend


def test_session_district_ranks_matching_preference_then_rating():
    results = recommend(
        consumer_id=1,
        session_district_id=1,
        recommendation_filter=RecommendationFilter(),
    )

    assert [item.restaurant_id for item in results] == [52, 82, 62]
    assert [item.already_ordered for item in results] == [False, False, False]


def test_structured_filter_keeps_at_most_three_inside_the_service_area():
    results = recommend(
        consumer_id=1,
        session_district_id=1,
        recommendation_filter=RecommendationFilter(
            cuisine="mexicana",
            minimum_rating=4.0,
            price_band="baixa",
        ),
    )

    assert [item.restaurant_id for item in results] == [62]
    assert results[0].rating >= 4.0
    assert results[0].price_band == "baixa"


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

    assert [item.restaurant_id for item in results] == [13, 56, 23]
    assert all(item.already_ordered for item in results)


def test_another_recommendation_drops_the_restaurants_just_shown():
    results = recommend(
        consumer_id=1,
        session_district_id=1,
        recommendation_filter=RecommendationFilter(),
        exclude_restaurant_ids={52, 82, 62},
    )

    assert 52 not in [item.restaurant_id for item in results]
    assert 82 not in [item.restaurant_id for item in results]
    assert 62 not in [item.restaurant_id for item in results]
    assert len(results) == 3
