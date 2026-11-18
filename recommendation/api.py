"""HTTP API for a coded recommendation. A Portuguese sentence fills the filter."""

import os
import sys
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, ConfigDict

from recommendation.catalog import load_catalog
from recommendation.filter_request import FilterDraft, RefusedRequest, interpret_request
from recommendation.recommend import RecommendationFilter, recommend
from recommendation.relatos import EMBEDDING_MODEL, embedder_for, rank_relatos, wording_for


def _load_env_file(path: Path) -> None:
    if not path.is_file():
        return
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"'))


def _runtime_embedder():
    if "pytest" in sys.modules:
        return embedder_for("", EMBEDDING_MODEL)
    _load_env_file(Path(__file__).resolve().parents[1] / ".env")
    return embedder_for(
        os.environ.get("OPENAI_API_KEY", ""),
        os.environ.get("OPENAI_EMBEDDING_MODEL", EMBEDDING_MODEL),
    )


EMBEDDER = _runtime_embedder()
CATALOG = load_catalog(embedder=EMBEDDER)
PAGE = Path(__file__).resolve().parent / "static" / "index.html"

app = FastAPI(title="Recomendação")


class ConsumerOption(BaseModel):
    model_config = ConfigDict(extra="forbid")

    consumer_id: int
    fictional_name: str
    session_district_id: int


class DistrictOption(BaseModel):
    model_config = ConfigDict(extra="forbid")

    district_id: int
    name: str


class RecommendationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    consumer_id: int
    session_district_id: int
    cuisine: str | None = None
    minimum_rating: float | None = None
    price_band: Literal["baixa", "media", "alta"] | None = None
    already_ordered: bool | None = None
    sentence: str | None = None


class RestaurantOut(BaseModel):
    model_config = ConfigDict(extra="forbid")

    restaurant_id: int
    name: str
    price_band: str
    rating: float
    cuisines: list[str]
    already_ordered: bool


class RelatoOut(BaseModel):
    model_config = ConfigDict(extra="forbid")

    relato_id: int
    restaurant_id: int
    body: str


class RecommendationOut(BaseModel):
    model_config = ConfigDict(extra="forbid")

    restaurants: list[RestaurantOut]
    relatos: list[RelatoOut] = []
    wording: str = ""
    not_in_data: list[str] = []


@app.get("/")
def index() -> FileResponse:
    return FileResponse(PAGE)


@app.get("/consumers")
def list_consumers() -> list[ConsumerOption]:
    return [
        ConsumerOption(
            consumer_id=consumer.consumer_id,
            fictional_name=consumer.fictional_name,
            session_district_id=consumer.session_district_id,
        )
        for consumer in CATALOG.consumers.values()
    ]


@app.get("/districts")
def list_districts() -> list[DistrictOption]:
    return [
        DistrictOption(district_id=district_id, name=name)
        for district_id, name in CATALOG.districts.items()
    ]


def unconfigured_completer(_instruction: str) -> FilterDraft:
    raise RuntimeError("model is not configured")


app.state.complete_filter = unconfigured_completer
app.state.embedder = EMBEDDER


@app.post("/recommendations")
def create_recommendation(body: RecommendationRequest, request: Request) -> RecommendationOut:
    not_in_data: tuple[str, ...] = ()
    if body.sentence is not None:
        try:
            interpreted = interpret_request(
                body.sentence,
                request.app.state.complete_filter,
                names=(consumer.fictional_name for consumer in CATALOG.consumers.values()),
                district_names=CATALOG.districts.values(),
            )
        except RefusedRequest:
            raise HTTPException(status_code=400, detail="Pedido recusado.") from None
        recommendation_filter = interpreted.filter
        not_in_data = interpreted.not_in_data
    else:
        recommendation_filter = RecommendationFilter(
            cuisine=body.cuisine,
            minimum_rating=body.minimum_rating,
            price_band=body.price_band,
            already_ordered=body.already_ordered,
        )
    sentence = body.sentence or ""
    results = recommend(
        consumer_id=body.consumer_id,
        session_district_id=body.session_district_id,
        recommendation_filter=recommendation_filter,
        catalog=CATALOG,
    )
    embedder = request.app.state.embedder
    retrieved = rank_relatos(
        CATALOG.relatos,
        {item.restaurant_id for item in results},
        sentence,
        embedder,
    )
    return RecommendationOut(
        restaurants=[
            RestaurantOut(
                restaurant_id=item.restaurant_id,
                name=item.name,
                price_band=item.price_band,
                rating=item.rating,
                cuisines=sorted(item.cuisines),
                already_ordered=item.already_ordered,
            )
            for item in results
        ],
        relatos=[
            RelatoOut(relato_id=item.relato_id, restaurant_id=item.restaurant_id, body=item.body)
            for item in retrieved
        ],
        wording=wording_for(results, retrieved),
        not_in_data=list(not_in_data),
    )
