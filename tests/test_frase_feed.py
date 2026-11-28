"""A Frase on the session feed becomes a closed filter. The model is faked."""

from datetime import datetime

from fastapi.testclient import TestClient

from api.main import app
from api.recommendation.filter_request import FilterDraft

MORNING = datetime(2026, 11, 21, 8, 0, 0)
client = TestClient(app)


def _section(body: dict, name: str) -> dict:
    return next(section for section in body["sections"] if section["name"] == name)


def test_a_frase_applies_only_the_closed_filter_and_changes_the_feed(monkeypatch):
    monkeypatch.setattr("api.main.session_moment", lambda: MORNING)
    calls: list[str] = []

    def complete(instruction: str) -> FilterDraft:
        calls.append(instruction)
        return FilterDraft(
            cuisine="mexicana",
            price_band="media",
            already_ordered=False,
            synonyms=["not-in-the-catalog"],
        )

    app.state.complete_filter = complete

    response = client.post(
        "/feed",
        json={
            "consumer_id": 1,
            "session_district_id": 1,
            "frase": "Quero mexicana, faixa media, só restaurante novo",
        },
    )

    assert response.status_code == 200
    body = response.json()
    assert [item["restaurant_id"] for item in _section(body, "Para você")["items"]] == [81]
    assert all(item["already_ordered"] is False for item in _section(body, "Para você")["items"])
    assert [section["name"] for section in body["sections"]] == ["Para você", "Mais pedidos", "Cozinhas"]
    assert body["absence_sentence"] == ""
    assert len(calls) == 1


def test_a_synonym_is_kept_only_when_it_is_already_a_cuisine_dish_or_ingredient(monkeypatch):
    monkeypatch.setattr("api.main.session_moment", lambda: MORNING)

    def complete(drafts: list[FilterDraft]):
        def _complete(_instruction: str) -> FilterDraft:
            return drafts.pop(0)

        return _complete

    app.state.complete_filter = complete(
        [FilterDraft(synonyms=["Sushi 10", "Casa do Largo"]), FilterDraft(synonyms=["Casa do Largo"])]
    )

    kept = client.post(
        "/feed",
        json={"consumer_id": 11, "session_district_id": 1, "frase": "Quero sushi"},
    )
    dropped = client.post(
        "/feed",
        json={"consumer_id": 11, "session_district_id": 1, "frase": "Quero a Casa do Largo"},
    )

    assert kept.status_code == 200
    assert dropped.status_code == 200
    assert [item["restaurant_id"] for item in _section(kept.json(), "Para você")["items"]] == [2]
    assert [item["restaurant_id"] for item in _section(dropped.json(), "Para você")["items"]] == [
        7,
        103,
        11,
        83,
        106,
    ]


def test_a_cuisine_outside_the_catalog_keeps_the_default_feed_and_names_the_absence(monkeypatch):
    monkeypatch.setattr("api.main.session_moment", lambda: MORNING)
    calls: list[str] = []

    def complete(_instruction: str) -> FilterDraft:
        calls.append(_instruction)
        return FilterDraft(cuisine="tailandesa", price_band="baixa")

    app.state.complete_filter = complete
    plain = client.post("/feed", json={"consumer_id": 1, "session_district_id": 1})
    parsed = client.post(
        "/feed",
        json={"consumer_id": 1, "session_district_id": 1, "frase": "Quero tailandesa barata"},
    )

    assert parsed.status_code == 200
    assert len(calls) == 1
    assert parsed.json()["sections"] == plain.json()["sections"]
    assert parsed.json()["destaque"] == plain.json()["destaque"]
    assert parsed.json()["absence_sentence"] == "Essa cozinha não está nos dados."
    assert "tailandesa" not in parsed.text


def test_a_dropped_cuisine_does_not_pull_the_neighbor_that_word_would_recall(monkeypatch):
    monkeypatch.setattr("api.main.session_moment", lambda: MORNING)
    monkeypatch.setenv("OPENAI_API_KEY", "test-key")

    def embed(_texts):
        return [tuple([1.0, *([0.0] * 15)])]

    def recall(_district_id, _query_vector, _floor, _cap):
        return [{"restaurant_id": 17, "dish_id": None, "kind": "restaurant", "label": "tailandesa"}]

    app.state.embedder = embed
    monkeypatch.setattr("api.recommendation.store.recall_neighbors", recall)

    def complete(_instruction: str) -> FilterDraft:
        return FilterDraft(cuisine="tailandesa")

    app.state.complete_filter = complete
    plain = client.post("/feed", json={"consumer_id": 1, "session_district_id": 1})
    parsed = client.post(
        "/feed",
        json={
            "consumer_id": 1,
            "session_district_id": 1,
            "frase": "Quero tailandesa",
            "keyword": "tailandesa",
        },
    )

    assert parsed.status_code == 200
    assert parsed.json()["sections"] == plain.json()["sections"]
    assert parsed.json()["absence_sentence"] == "Essa cozinha não está nos dados."


def test_a_dropped_cuisine_inside_a_longer_busca_is_not_embedded(monkeypatch):
    monkeypatch.setattr("api.main.session_moment", lambda: MORNING)
    monkeypatch.setenv("OPENAI_API_KEY", "test-key")
    embedded: list[str] = []

    def embed(texts):
        embedded.append(texts[0])
        return [tuple([1.0, *([0.0] * 15)])]

    def recall(_district_id, _query_vector, _floor, _cap):
        if embedded and "tailandesa" in embedded[-1]:
            return [{"restaurant_id": 17, "dish_id": None, "kind": "restaurant", "label": "tailandesa"}]
        return ()

    app.state.embedder = embed
    monkeypatch.setattr("api.recommendation.store.recall_neighbors", recall)

    def complete(_instruction: str) -> FilterDraft:
        return FilterDraft(cuisine="tailandesa")

    app.state.complete_filter = complete
    parsed = client.post(
        "/feed",
        json={
            "consumer_id": 1,
            "session_district_id": 1,
            "frase": "Quero tailandesa",
            "keyword": "sopa tailandesa",
        },
    )

    assert parsed.status_code == 200
    assert embedded == ["sopa"]
    shown = [
        item["restaurant_id"]
        for section in parsed.json()["sections"]
        if section["name"] in {"Para você", "Mais pedidos"}
        for item in section["items"]
    ]
    assert 17 not in shown
    assert parsed.json()["absence_sentence"] == "Essa cozinha não está nos dados."


def test_a_sensitive_frase_is_refused_and_never_calls_the_model():
    def complete(_instruction: str) -> FilterDraft:
        raise AssertionError("model was called")

    app.state.complete_filter = complete
    app.state.traces.clear()

    response = client.post(
        "/feed",
        json={
            "consumer_id": 1,
            "session_district_id": 1,
            "frase": "Meu CPF é 853.055.965-81",
        },
    )

    assert response.status_code == 400
    assert response.json()["detail"] == "Pedido recusado."
    assert "853.055.965-81" not in response.text
    assert app.state.traces == []


def test_no_frase_makes_no_chat_call_and_still_returns_the_feed(monkeypatch):
    monkeypatch.setattr("api.main.session_moment", lambda: MORNING)

    def complete(_instruction: str) -> FilterDraft:
        raise AssertionError("model was called")

    app.state.complete_filter = complete
    app.state.traces.clear()

    response = client.post("/feed", json={"consumer_id": 1, "session_district_id": 1, "frase": "  "})

    assert response.status_code == 200
    assert [item["restaurant_id"] for item in _section(response.json(), "Para você")["items"]] == [
        56,
        13,
        23,
        51,
        1,
    ]
    assert response.json()["absence_sentence"] == ""
    assert app.state.traces[-1]["spans"] == []


def test_the_feed_trace_has_no_frase_and_a_model_span_only_after_a_call(monkeypatch):
    monkeypatch.setattr("api.main.session_moment", lambda: MORNING)
    calls: list[str] = []

    def complete(instruction: str) -> FilterDraft:
        calls.append(instruction)
        return FilterDraft(cuisine="mexicana")

    app.state.complete_filter = complete
    app.state.traces.clear()
    frase = "Quero mexicana"

    response = client.post(
        "/feed",
        json={"consumer_id": 1, "session_district_id": 1, "frase": frase},
    )

    assert response.status_code == 200
    assert len(calls) == 1
    trace = app.state.traces[-1]
    dumped = str(trace)
    assert frase not in dumped
    assert "Fill the restaurant filter" not in dumped
    assert trace["consumer_id"] == 1
    assert trace["session_district_id"] == 1
    assert trace["filters"]["cuisine"] == "mexicana"
    assert trace["filters"]["dropped_cuisine"] is None
    assert trace["section_counts"] == {
        section["name"]: len(section["items"]) for section in response.json()["sections"]
    }
    assert trace["latency_ms"] >= 0
    assert [span["name"] for span in trace["spans"]] == ["model"]
    assert frase not in str(trace["spans"])
