"""Budget seam: a reached cap pauses the API and omits dollar amounts."""

import pytest
from fastapi.testclient import TestClient

from recommendation.api import app
from recommendation.filter_request import FilterDraft
from recommendation.pricing import require_priced_models

client = TestClient(app)


def test_monthly_cap_pauses_without_calling_the_model_or_naming_amounts():
    def complete(_instruction: str):
        raise AssertionError("model was called")

    app.state.complete_filter = complete
    app.state.ledger.seed_usd(monthly=1.0, daily=0.0)
    app.state.traces.clear()

    response = client.post(
        "/recommendations",
        json={"consumer_id": 1, "session_district_id": 1, "sentence": "Quero pizza"},
    )

    assert response.status_code == 503
    assert response.json()["detail"] == "A demonstração está pausada."
    text = response.text
    assert "$" not in text
    assert "0.20" not in text
    assert "US$" not in text
    assert app.state.traces == []


def test_daily_cap_pauses_the_same_way():
    def complete(_instruction: str):
        raise AssertionError("model was called")

    app.state.complete_filter = complete
    app.state.ledger.seed_usd(monthly=0.0, daily=0.20)

    response = client.post(
        "/recommendations",
        json={"consumer_id": 1, "session_district_id": 1, "cuisine": "pizza"},
    )

    assert response.status_code == 503
    assert "0.20" not in response.text
    assert "$" not in response.text


def test_a_request_records_one_trace_with_three_spans_and_no_identity():
    def complete(_instruction: str):
        complete.usage = {"model": "gpt-6-luna", "input_tokens": 20, "output_tokens": 5}
        return FilterDraft(cuisine="pizza")

    app.state.complete_filter = complete
    app.state.ledger.seed_usd(monthly=0.0, daily=0.0)
    app.state.traces.clear()

    response = client.post(
        "/recommendations",
        json={
            "consumer_id": 1,
            "session_district_id": 1,
            "sentence": "Quero pizza",
        },
    )

    assert response.status_code == 200
    assert len(app.state.traces) == 1
    trace = app.state.traces[0]
    assert [span["name"] for span in trace["spans"]] == ["filter", "query", "wording"]
    for span in trace["spans"]:
        assert "model" in span
        assert "tokens" in span
        assert span["latency_ms"] >= 0
    dumped = str(trace)
    assert "Ana Alencar" not in dumped
    assert "853.055.965-81" not in dumped
    assert "@" not in dumped
    assert "Rua do Cedro" not in dumped
    assert "client_host" not in dumped
    assert trace["spans"][0]["model"] == "gpt-6-luna"
    assert trace["spans"][0]["tokens"] == 25


def test_sensitive_text_leaves_no_trace():
    app.state.traces.clear()
    app.state.ledger.seed_usd(monthly=0.0, daily=0.0)

    response = client.post(
        "/recommendations",
        json={
            "consumer_id": 1,
            "session_district_id": 1,
            "sentence": "meu email ana.alencar@example.com",
        },
    )

    assert response.status_code == 400
    assert app.state.traces == []


def test_unknown_model_refuses_startup():
    with pytest.raises(SystemExit):
        require_priced_models(chat=None, embedding="text-embedding-3-small")
    with pytest.raises(SystemExit):
        require_priced_models(chat="gpt-6-luna", embedding="unknown-embed")
