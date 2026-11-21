"""HTTP seam: picker fields and a recommendation without sensitive columns."""

import ast
from pathlib import Path

from fastapi.testclient import TestClient

from api.main import app

ROOT = Path(__file__).resolve().parents[1]

client = TestClient(app)
SENSITIVE = {"full_name", "cpf", "email", "phone", "street_address", "habitual_district_id"}


def test_consumer_picker_exposes_id_fictional_name_and_session_district():
    response = client.get("/consumers")

    assert response.status_code == 200
    ana = next(row for row in response.json() if row["consumer_id"] == 1)
    assert ana == {
        "consumer_id": 1,
        "fictional_name": "Ana Alencar",
        "session_district_id": 1,
    }
    assert SENSITIVE.isdisjoint(ana)


def test_districts_are_the_ten_in_the_dataset():
    response = client.get("/districts")

    assert response.status_code == 200
    names = [row["name"] for row in response.json()]
    assert names == [
        "Pinheiros",
        "Alto de Pinheiros",
        "Perdizes",
        "Santa Cecília",
        "Consolação",
        "Jardim Paulista",
        "Itaim Bibi",
        "Vila Mariana",
        "Moema",
        "Saúde",
    ]


def test_recommendation_response_omits_sensitive_columns():
    response = client.post(
        "/recommendations",
        json={
            "consumer_id": 1,
            "session_district_id": 1,
            "cuisine": "mexicana",
            "minimum_rating": 4.6,
            "price_band": "media",
        },
    )

    assert response.status_code == 200
    body = response.json()
    assert [row["restaurant_id"] for row in body["restaurants"]] == [2, 23]
    assert body["restaurants"][0]["already_ordered"] is True
    dumped = str(body)
    assert "853.055.965-81" not in dumped
    assert "ana.alencar" not in dumped
    assert "Rua do Cedro" not in dumped
    assert SENSITIVE.isdisjoint(body)


def test_portuguese_sentence_uses_the_coded_list_and_names_a_missing_constraint():
    def complete(_instruction: str):
        from recommendation.filter_request import FilterDraft

        return FilterDraft(cuisine="mexicana", not_in_data=["delivery_time"])

    app.state.complete_filter = complete
    response = client.post(
        "/recommendations",
        json={
            "consumer_id": 1,
            "session_district_id": 1,
            "sentence": "Quero mexicana bem avaliada em 15 minutos",
        },
    )

    assert response.status_code == 200
    body = response.json()
    assert [row["restaurant_id"] for row in body["restaurants"]] == [2, 23]
    assert body["not_in_data"] == ["Tempo de entrega não está nos dados."]
    assert body["restaurants"][0]["dish"] == "Guacamole"
    assert "Ana Alencar" not in body["restaurants"][0]["paragraph"]
    assert "Guacamole" in body["restaurants"][0]["paragraph"]


def test_sensitive_sentence_is_refused_before_the_model():
    def complete(_instruction: str):
        raise AssertionError("model was called")

    app.state.complete_filter = complete
    response = client.post(
        "/recommendations",
        json={
            "consumer_id": 1,
            "session_district_id": 1,
            "sentence": "Ligue para 11 93259-7443",
        },
    )

    assert response.status_code == 400
    assert response.json()["detail"] == "Pedido recusado."
    assert "93259" not in response.text


def test_recommendation_package_does_not_import_fastapi():
    offenders = []
    for path in (ROOT / "recommendation").rglob("*.py"):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                names = [alias.name for alias in node.names]
            elif isinstance(node, ast.ImportFrom) and node.module:
                names = [node.module]
            else:
                continue
            if any(name == "fastapi" or name.startswith("fastapi.") for name in names):
                offenders.append(path.name)
    assert offenders == []


def test_unknown_field_is_rejected():
    response = client.post(
        "/recommendations",
        json={"consumer_id": 1, "session_district_id": 1, "cpf": "853.055.965-81"},
    )

    assert response.status_code == 422
