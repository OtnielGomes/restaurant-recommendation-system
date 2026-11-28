"""HTTP seam: picker fields and a recommendation without sensitive columns."""

import ast
from pathlib import Path

from fastapi.testclient import TestClient

from api.main import CATALOG, app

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


def test_the_session_picker_reads_the_database(monkeypatch):
    monkeypatch.setattr(
        "api.main.load_consumers",
        lambda: [{"consumer_id": 1, "full_name": "Do Banco", "session_district_id": 4}],
    )

    response = client.get("/consumers")

    assert response.status_code == 200
    assert response.json() == [
        {"consumer_id": 1, "fictional_name": "Do Banco", "session_district_id": 4}
    ]


def test_cuisine_options_come_from_the_catalog(monkeypatch):
    monkeypatch.setattr("api.main.load_cuisines", lambda: ["futurista"])

    response = client.get("/cuisines")

    assert response.status_code == 200
    assert response.json() == ["futurista"]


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
            "minimum_rating": 4.0,
            "price_band": "baixa",
        },
    )

    assert response.status_code == 200
    body = response.json()
    assert body["restaurants"]
    assert len(body["restaurants"]) <= 3
    for row in body["restaurants"]:
        assert "mexicana" in row["cuisines"]
        assert row["rating"] >= 4.0
        assert row["price_band"] == "baixa"
        assert isinstance(row["already_ordered"], bool)
    dumped = str(body)
    assert "853.055.965-81" not in dumped
    assert "ana.alencar" not in dumped
    assert "Rua do Cedro" not in dumped
    assert SENSITIVE.isdisjoint(body)


def test_portuguese_sentence_uses_the_coded_list_and_names_a_missing_constraint():
    def complete(_instruction: str):
        from api.recommendation.filter_request import FilterDraft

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
    assert body["restaurants"]
    assert body["not_in_data"] == ["Tempo de entrega não está nos dados."]
    dish = body["restaurants"][0]["dish"]
    assert dish
    assert "Ana Alencar" not in body["restaurants"][0]["paragraph"]
    assert dish in body["restaurants"][0]["paragraph"]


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
    package = ROOT / "api" / "recommendation"
    sources = list(package.rglob("*.py"))
    assert sources, "api/recommendation has no Python modules to scan"
    offenders = []
    for path in sources:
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


SECTION_ORDER = ("Para você", "Seus pratos", "Mais pedidos", "Cozinhas")
SECTION_KIND = {
    "Para você": "restaurant",
    "Seus pratos": "dish",
    "Mais pedidos": "restaurant",
    "Cozinhas": "cuisine",
}


def _section(body: dict, name: str) -> dict:
    return next(section for section in body["sections"] if section["name"] == name)


def test_session_feed_returns_destaque_then_four_kinds_without_sensitive_columns():
    response = client.post("/feed", json={"consumer_id": 1, "session_district_id": 1, "keyword": "pizza"})

    assert response.status_code == 200
    body = response.json()
    assert [section["name"] for section in body["sections"]] == list(SECTION_ORDER)
    assert body["destaque"]["restaurant_name"]
    assert 1 <= body["destaque"]["discount_percent"] <= 100
    for section in body["sections"]:
        assert 1 <= len(section["items"]) <= 5
        assert {item["kind"] for item in section["items"]} == {SECTION_KIND[section["name"]]}
    ordered = CATALOG.consumers[1].ordered_restaurant_ids
    dishes = {int(row["dish_id"]): row for row in CATALOG.dishes}
    for section in body["sections"]:
        for item in section["items"]:
            if item["kind"] == "restaurant":
                restaurant = CATALOG.restaurants[item["restaurant_id"]]
                assert item["cuisines"] == sorted(restaurant.cuisines)
                assert item["free_delivery"] is restaurant.free_delivery
                assert item["meal_voucher"] is restaurant.accepts_meal_voucher
                assert item["already_ordered"] is (restaurant.restaurant_id in ordered)
            if item["kind"] == "dish":
                assert item["cuisine"] == dishes[item["dish_id"]]["cuisine"]
    dumped = response.text
    assert "853.055.965-81" not in dumped
    assert "ana.alencar" not in dumped
    assert "93259" not in dumped
    assert "Rua do Cedro" not in dumped
    assert "consumer_note" not in dumped
    assert SENSITIVE.isdisjoint(body)


def test_session_feed_sort_reorders_restaurants_and_keeps_cuisines():
    plain = client.post("/feed", json={"consumer_id": 1, "session_district_id": 1}).json()
    by_time = client.post(
        "/feed",
        json={"consumer_id": 1, "session_district_id": 1, "sort": "delivery_time"},
    ).json()

    plain_ids = [item["restaurant_id"] for item in _section(plain, "Para você")["items"]]
    timed_ids = [item["restaurant_id"] for item in _section(by_time, "Para você")["items"]]
    assert plain_ids != timed_ids
    assert [item["name"] for item in _section(plain, "Cozinhas")["items"]] == [
        item["name"] for item in _section(by_time, "Cozinhas")["items"]
    ]


def test_session_feed_omits_sections_when_the_filter_matches_nothing():
    response = client.post(
        "/feed",
        json={"consumer_id": 1, "session_district_id": 1, "minimum_rating": 6},
    )

    assert response.status_code == 200
    assert response.json()["sections"] == []


def test_unknown_field_is_rejected():
    response = client.post(
        "/recommendations",
        json={"consumer_id": 1, "session_district_id": 1, "cpf": "853.055.965-81"},
    )

    assert response.status_code == 422
