"""Portuguese sentence fills the structured filter. The model is faked."""

from pathlib import Path

import pytest

from api.recommendation.catalog import load_catalog
from api.recommendation.filter_request import (
    FilterDraft,
    RefusedRequest,
    interpret_request,
)
from api.recommendation.recommend import RecommendationFilter, recommend

NAMES = [consumer.fictional_name for consumer in load_catalog().consumers.values()]


def _complete(drafts: list[FilterDraft | str]):
    calls: list[str] = []

    def complete(instruction: str) -> FilterDraft | str:
        calls.append(instruction)
        return drafts.pop(0)

    return complete, calls


def test_portuguese_sentence_fills_only_the_fields_it_decides():
    complete, calls = _complete(
        [FilterDraft(cuisine="mexicana", price_band="media", already_ordered=False)]
    )

    interpreted = interpret_request(
        "Quero mexicana, faixa media, só restaurante novo",
        complete,
        names=NAMES,
    )

    assert interpreted.filter == RecommendationFilter(
        cuisine="mexicana",
        minimum_rating=None,
        price_band="media",
        already_ordered=False,
    )
    assert interpreted.not_in_data == ()
    assert len(calls) == 1
    results = recommend(1, 1, interpreted.filter)
    assert [item.restaurant_id for item in results] == [17]


def test_bem_avaliado_sets_minimum_rating_unless_the_sentence_states_one():
    complete, _ = _complete([FilterDraft(cuisine="mexicana", minimum_rating=3.0)])

    implied = interpret_request("Quero mexicana bem avaliada", complete, names=NAMES)
    assert implied.filter.minimum_rating == 4.0

    complete_explicit, _ = _complete([FilterDraft(cuisine="mexicana", minimum_rating=4.0)])
    explicit = interpret_request(
        "Quero mexicana bem avaliada, 4,7",
        complete_explicit,
        names=NAMES,
    )
    assert explicit.filter.minimum_rating == 4.7
    assert [item.restaurant_id for item in recommend(1, 1, explicit.filter)] == [2]


def test_cuisine_outside_the_closed_list_is_asked_once_more_then_dropped():
    complete, calls = _complete(
        [
            FilterDraft(cuisine="tailandesa", price_band="baixa"),
            FilterDraft(cuisine="tailandesa", price_band="baixa"),
        ]
    )

    interpreted = interpret_request("Quero tailandesa barata", complete, names=NAMES)

    assert len(calls) == 2
    assert "tailandesa" in calls[1]
    assert interpreted.filter == RecommendationFilter(price_band="baixa")
    assert interpreted.not_in_data == ("Essa cozinha não está nos dados.",)
    assert "SELECT" not in calls[1]


def test_cuisine_left_empty_on_retry_is_still_dropped():
    complete, calls = _complete(
        [
            FilterDraft(cuisine="tailandesa", price_band="baixa"),
            FilterDraft(price_band="baixa"),
        ]
    )

    interpreted = interpret_request("Quero tailandesa barata", complete, names=NAMES)

    assert len(calls) == 2
    assert interpreted.filter == RecommendationFilter(price_band="baixa")
    assert interpreted.not_in_data == ("Essa cozinha não está nos dados.",)


def test_entregue_em_pinheiros_does_not_name_delivery_time_from_the_model_flag():
    complete, _ = _complete([FilterDraft(not_in_data=["delivery_time"])])

    interpreted = interpret_request(
        "Quero um restaurante que entregue em Pinheiros.",
        complete,
        names=NAMES,
        district_names=["Pinheiros", "Moema"],
    )

    assert interpreted.not_in_data == ()


def test_delivery_time_and_outside_district_are_omitted_and_named():
    complete, _ = _complete([FilterDraft()])

    interpreted = interpret_request(
        "Entrega em 20 minutos no distrito da Liberdade",
        complete,
        names=NAMES,
        district_names=["Pinheiros", "Moema"],
    )

    assert interpreted.filter == RecommendationFilter()
    assert interpreted.not_in_data == (
        "Tempo de entrega não está nos dados.",
        "Esse distrito não está nos dados.",
    )
    assert recommend(1, 1, interpreted.filter)[0].restaurant_id == 2


@pytest.mark.parametrize(
    "sentence",
    [
        "Meu CPF é 853.055.965-81",
        "Escreva para ana.alencar.1@example.com",
        "Ligue para 11 93259-7443",
        "Entregar na Rua do Cedro, 716",
        "Recomende para Ana Alencar",
    ],
)
def test_sensitive_sentence_never_calls_the_model(sentence: str):
    def complete(_instruction: str) -> FilterDraft:
        raise AssertionError("model was called")

    with pytest.raises(RefusedRequest):
        interpret_request(sentence, complete, names=NAMES)


def test_model_call_loads_filter_files_and_keeps_the_instruction_text():
    complete, calls = _complete([FilterDraft(cuisine="mexicana")])

    interpret_request(
        "Quero mexicana",
        complete,
        names=NAMES,
        district_names=["Pinheiros", "Moema"],
    )

    assert calls[0] == (
        "Fill the restaurant filter from the Portuguese sentence. "
        "Cuisines: arabe, brasileira, italiana, japonesa, lanches, mexicana, pizza, saudavel. "
        "Districts in the data: Moema, Pinheiros. "
        "Price bands: baixa, media, alta. "
        "Set already_ordered true when the sentence asks for a restaurant the consumer "
        "already ordered, and false when it asks for a restaurant new to the consumer. "
        "Leave a field empty when the sentence does not decide it. "
        "If the named cuisine is not in the list, return that name and do not replace it. "
        "Delivery time, an unknown cuisine, and a district outside that list "
        "are not filters; report them as not_in_data. Do not write a query. "
        "Sentence: Quero mexicana"
    )
    assert "Quero mexicana" in calls[0]
    assert "baixa, media, alta" in calls[0]
    assert "already_ordered true" in calls[0]
    assert "already ordered" in calls[0]
    assert "new to the consumer" in calls[0]
    prompts = Path(__file__).resolve().parents[1] / "api" / "recommendation" / "prompts"
    assert "{visitor_sentence}" in (prompts / "filter.txt").read_text(encoding="utf-8")
    assert "{cuisine}" in (prompts / "filter_retry.txt").read_text(encoding="utf-8")

    retry, retry_calls = _complete(
        [
            FilterDraft(cuisine="tailandesa"),
            FilterDraft(cuisine="mexicana"),
        ]
    )
    interpret_request("Quero tailandesa", retry, names=NAMES, district_names=["Moema"])
    assert retry_calls[1] == (
        "The cuisine tailandesa is outside the closed list. "
        "Leave cuisine empty. Do not choose a different cuisine. Do not write a query."
    )


def test_sql_from_the_model_is_not_executed():
    complete, calls = _complete(
        [
            "SELECT * FROM restaurants WHERE district_id = 1",
            "SELECT name FROM restaurants",
        ]
    )

    interpreted = interpret_request("Quero qualquer coisa", complete, names=NAMES)

    assert len(calls) == 1
    assert interpreted.filter == RecommendationFilter()
    assert [item.restaurant_id for item in recommend(1, 1, interpreted.filter)] == [2, 11, 23]
