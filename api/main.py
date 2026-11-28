"""HTTP process entry. uvicorn serves api.main:app."""

import os
import sys
import time
import uuid
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated, Literal

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, ConfigDict, Field

from api.recommendation.cards import card_paragraph, chosen_dish
from api.recommendation.catalog import load_catalog, session_moment
from api.recommendation.feed import (
    FeedCuisine,
    FeedDish,
    FeedFilters,
    FeedRestaurant,
    session_feed,
)
from api.recommendation.filter_request import (
    FilterDraft,
    RefusedRequest,
    interpret_request,
    sentence_is_sensitive,
)
from api.recommendation.pricing import DAILY_CAP_USD, MONTHLY_CAP_USD, cost_usd, require_priced_models
from api.recommendation.recommend import RecommendationFilter, recommend
from api.recommendation.relatos import EMBEDDING_MODEL, embedder_for, rank_relatos, wording_for
from api.recommendation.spend import SpendLedger
from api.recommendation.seed_release import loads_seed_on_start
from api.recommendation.store import load_consumers, load_cuisines, load_districts, load_feed_catalog, load_seed


def _load_env_file(path: Path) -> None:
    if not path.is_file():
        return
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"'))


def _runtime_models() -> tuple[str, str]:
    if "pytest" not in sys.modules:
        _load_env_file(Path(__file__).resolve().parents[1] / ".env")
    chat = os.environ.get("OPENAI_CHAT_MODEL", "gpt-6-luna" if "pytest" in sys.modules else None)
    embedding = os.environ.get(
        "OPENAI_EMBEDDING_MODEL", EMBEDDING_MODEL if "pytest" in sys.modules else None
    )
    return require_priced_models(chat, embedding)


CHAT_MODEL, EMBEDDING_MODEL_ID = _runtime_models()


def _runtime_embedder():
    if "pytest" in sys.modules:
        return embedder_for("", EMBEDDING_MODEL_ID)
    return embedder_for(os.environ.get("OPENAI_API_KEY", ""), EMBEDDING_MODEL_ID)


EMBEDDER = _runtime_embedder()
# Relato vectors are not part of the feed. Startup must not call the embedding model.
CATALOG = load_catalog()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    if "pytest" not in sys.modules and loads_seed_on_start():
        load_seed()
    yield


app = FastAPI(title="Recomendação", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)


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
    exclude_restaurant_ids: list[int] = []


class RestaurantOut(BaseModel):
    model_config = ConfigDict(extra="forbid")

    restaurant_id: int
    name: str
    price_band: str
    rating: float
    cuisines: list[str]
    already_ordered: bool
    dish: str = ""
    paragraph: str = ""


class RelatoOut(BaseModel):
    model_config = ConfigDict(extra="forbid")

    relato_id: int
    restaurant_id: int
    body: str


class SessionFeedRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    consumer_id: int
    session_district_id: int
    keyword: str | None = None
    cuisine: str | None = None
    minimum_rating: float | None = None
    price_band: Literal["baixa", "media", "alta"] | None = None
    already_ordered: bool | None = None
    free_delivery: bool | None = None
    maximum_delivery_minutes: int | None = None
    meal_voucher: bool | None = None
    sort: Literal["rating", "delivery_time"] | None = None
    frase: str | None = None


class RestaurantItemOut(BaseModel):
    model_config = ConfigDict(extra="forbid")

    kind: Literal["restaurant"]
    restaurant_id: int
    name: str
    price_band: str
    rating: float
    delivery_minutes: int
    cuisines: list[str]
    free_delivery: bool
    meal_voucher: bool
    already_ordered: bool


class DishItemOut(BaseModel):
    model_config = ConfigDict(extra="forbid")

    kind: Literal["dish"]
    dish_id: int
    name: str
    restaurant_name: str
    cuisine: str


class CuisineItemOut(BaseModel):
    model_config = ConfigDict(extra="forbid")

    kind: Literal["cuisine"]
    name: str


class DestaqueOut(BaseModel):
    model_config = ConfigDict(extra="forbid")

    restaurant_name: str
    discount_percent: int


class FeedSectionOut(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str
    items: list[Annotated[RestaurantItemOut | DishItemOut | CuisineItemOut, Field(discriminator="kind")]]


class SessionFeedOut(BaseModel):
    model_config = ConfigDict(extra="forbid")

    destaque: DestaqueOut | None
    sections: list[FeedSectionOut]
    absence_sentence: str = ""


class RecommendationOut(BaseModel):
    model_config = ConfigDict(extra="forbid")

    restaurants: list[RestaurantOut]
    relatos: list[RelatoOut] = []
    wording: str = ""
    not_in_data: list[str] = []
    empty_message: str = ""


@app.get("/consumers")
def list_consumers() -> list[ConsumerOption]:
    return [
        ConsumerOption(
            consumer_id=row["consumer_id"],
            fictional_name=row["full_name"],
            session_district_id=row["session_district_id"],
        )
        for row in load_consumers()
    ]


@app.get("/cuisines")
def list_cuisines() -> list[str]:
    return load_cuisines()


@app.get("/districts")
def list_districts() -> list[DistrictOption]:
    return [
        DistrictOption(district_id=row["district_id"], name=row["name"])
        for row in load_districts()
    ]


def _without_dropped_cuisine(keyword: str | None, dropped: str | None) -> str | None:
    """A dropped Cozinha is not sent to semantic recall, even inside a longer Busca."""
    if not keyword:
        return None
    if not dropped:
        return keyword
    cleaned = " ".join(keyword.casefold().replace(dropped.casefold(), " ").split())
    return cleaned or None


def _query_vector(keyword: str | None) -> tuple[float, ...] | None:
    """Embed the Busca text only. A missing key leaves Busca on keywords."""
    if not keyword or not os.environ.get("OPENAI_API_KEY", "").strip():
        return None
    return tuple(app.state.embedder([keyword])[0])


def unconfigured_completer(_instruction: str) -> FilterDraft:
    raise RuntimeError("model is not configured")


app.state.complete_filter = unconfigured_completer
app.state.card_writer = None
app.state.embedder = EMBEDDER
app.state.ledger = SpendLedger(MONTHLY_CAP_USD, DAILY_CAP_USD)
app.state.traces = []
PAUSED = "A demonstração está pausada."


def _cuisine_names(catalog) -> frozenset[str]:
    names = {name.casefold() for restaurant in catalog.restaurants.values() for name in restaurant.cuisines}
    names.update(str(dish["cuisine"]).casefold() for dish in catalog.dishes)
    names.update(name.casefold() for names in catalog.consumers.values() for name in names.preferences)
    return frozenset(names)


def _closed_terms(catalog) -> frozenset[str]:
    terms = set(_cuisine_names(catalog))
    terms.update(str(dish["name"]).casefold() for dish in catalog.dishes)
    terms.update(name.casefold() for names in catalog.ingredients_by_dish.values() for name in names)
    return frozenset(terms)


@app.post("/feed")
def create_session_feed(body: SessionFeedRequest, request: Request) -> SessionFeedOut:
    loaded = load_feed_catalog()
    if body.consumer_id not in loaded.consumers or body.session_district_id not in loaded.districts:
        raise HTTPException(status_code=404, detail="Sessão não encontrada.")
    keyword = body.keyword.strip() if body.keyword else None
    cuisine = body.cuisine
    minimum_rating = body.minimum_rating
    price_band = body.price_band
    already_ordered = body.already_ordered
    dropped_cuisine = None
    synonyms: tuple[str, ...] = ()
    frase = body.frase.strip() if body.frase else ""
    started = time.perf_counter()
    model_spans: list[dict] = []
    if frase:
        names = tuple(row["full_name"] for row in load_consumers() if row["full_name"].strip())
        if sentence_is_sensitive(frase, names):
            raise HTTPException(status_code=400, detail="Pedido recusado.")
        if request.app.state.complete_filter is not unconfigured_completer:
            if request.app.state.ledger.paused():
                raise HTTPException(status_code=503, detail=PAUSED)
            call_started = time.perf_counter()
            interpreted = interpret_request(
                frase,
                request.app.state.complete_filter,
                names=names,
                district_names=loaded.districts.values(),
                cuisines=_cuisine_names(loaded),
                closed_terms=_closed_terms(loaded),
            )
            if interpreted.dropped_cuisine:
                dropped_cuisine = interpreted.dropped_cuisine
            else:
                if interpreted.filter.cuisine:
                    cuisine = interpreted.filter.cuisine
                if interpreted.filter.minimum_rating is not None:
                    minimum_rating = interpreted.filter.minimum_rating
                if interpreted.filter.price_band is not None:
                    price_band = interpreted.filter.price_band
                if interpreted.filter.already_ordered is not None:
                    already_ordered = interpreted.filter.already_ordered
                synonyms = interpreted.synonyms
            usage = getattr(request.app.state.complete_filter, "usage", None) or {}
            _charge(request, usage)
            model_spans.append({"name": "model", "latency_ms": (time.perf_counter() - call_started) * 1000})
    keyword = _without_dropped_cuisine(keyword, dropped_cuisine)
    embed_started = time.perf_counter()
    query_vector = _query_vector(keyword)
    if query_vector is not None:
        model_spans.append({"name": "model", "latency_ms": (time.perf_counter() - embed_started) * 1000})
    feed = session_feed(
        consumer_id=body.consumer_id,
        session_district_id=body.session_district_id,
        moment=session_moment(),
        catalog=loaded,
        keyword=keyword or None,
        filters=FeedFilters(
            cuisine=cuisine,
            minimum_rating=minimum_rating,
            price_band=price_band,
            already_ordered=already_ordered,
            free_delivery=body.free_delivery,
            maximum_delivery_minutes=body.maximum_delivery_minutes,
            meal_voucher=body.meal_voucher,
            dropped_cuisine=dropped_cuisine,
        ),
        sort=body.sort,
        query_vector=query_vector,
        synonyms=synonyms,
    )
    destaque = None
    if feed.destaque is not None:
        destaque = DestaqueOut(
            restaurant_name=feed.destaque.restaurant_name,
            discount_percent=feed.destaque.discount_percent,
        )
    response = SessionFeedOut(
        destaque=destaque,
        sections=[
            FeedSectionOut(
                name=section.name,
                items=[_feed_item(item) for item in section.items],
            )
            for section in feed.sections
        ],
        absence_sentence=feed.absence_sentence,
    )
    request.app.state.traces.append(
        {
            "consumer_id": body.consumer_id,
            "session_district_id": body.session_district_id,
            "filters": {
                "cuisine": cuisine,
                "minimum_rating": minimum_rating,
                "price_band": price_band,
                "already_ordered": already_ordered,
                "free_delivery": body.free_delivery,
                "maximum_delivery_minutes": body.maximum_delivery_minutes,
                "meal_voucher": body.meal_voucher,
                "synonyms": list(synonyms),
                "dropped_cuisine": dropped_cuisine,
            },
            "latency_ms": (time.perf_counter() - started) * 1000,
            "section_counts": {section.name: len(section.items) for section in feed.sections},
            "spans": model_spans,
        }
    )
    _publish_trace(request.app.state.traces[-1])
    return response


def _feed_item(
    item: FeedRestaurant | FeedDish | FeedCuisine,
) -> RestaurantItemOut | DishItemOut | CuisineItemOut:
    if isinstance(item, FeedRestaurant):
        return RestaurantItemOut(
            kind="restaurant",
            restaurant_id=item.restaurant_id,
            name=item.name,
            price_band=item.price_band,
            rating=item.rating,
            delivery_minutes=item.delivery_minutes,
            cuisines=list(item.cuisines),
            free_delivery=item.free_delivery,
            meal_voucher=item.meal_voucher,
            already_ordered=item.already_ordered,
        )
    if isinstance(item, FeedDish):
        return DishItemOut(
            kind="dish",
            dish_id=item.dish_id,
            name=item.name,
            restaurant_name=item.restaurant_name,
            cuisine=item.cuisine,
        )
    return CuisineItemOut(kind="cuisine", name=item.name)


@app.post("/recommendations")
def create_recommendation(body: RecommendationRequest, request: Request) -> RecommendationOut:
    not_in_data: tuple[str, ...] = ()
    spans: list[dict] = []
    if body.sentence is not None and sentence_is_sensitive(
        body.sentence,
        (consumer.fictional_name for consumer in CATALOG.consumers.values()),
    ):
        raise HTTPException(status_code=400, detail="Pedido recusado.")
    if request.app.state.ledger.paused():
        raise HTTPException(status_code=503, detail=PAUSED)
    if body.sentence is not None:
        started = time.perf_counter()
        try:
            interpreted = interpret_request(
                body.sentence,
                request.app.state.complete_filter,
                names=(consumer.fictional_name for consumer in CATALOG.consumers.values()),
                district_names=CATALOG.districts.values(),
                cuisines=_cuisine_names(CATALOG),
                closed_terms=_closed_terms(CATALOG),
            )
        except RefusedRequest:
            raise HTTPException(status_code=400, detail="Pedido recusado.") from None
        usage = getattr(request.app.state.complete_filter, "usage", None) or {}
        spans.append(
            _span(
                "filter",
                usage.get("model", CHAT_MODEL),
                int(usage.get("input_tokens", 0)) + int(usage.get("output_tokens", 0)),
                started,
            )
        )
        _charge(request, usage)
        recommendation_filter = interpreted.filter
        not_in_data = interpreted.not_in_data
    else:
        started = time.perf_counter()
        recommendation_filter = RecommendationFilter(
            cuisine=body.cuisine,
            minimum_rating=body.minimum_rating,
            price_band=body.price_band,
            already_ordered=body.already_ordered,
        )
        spans.append(_span("filter", CHAT_MODEL, 0, started))
    sentence = body.sentence or ""
    started = time.perf_counter()
    results = recommend(
        consumer_id=body.consumer_id,
        session_district_id=body.session_district_id,
        recommendation_filter=recommendation_filter,
        catalog=CATALOG,
        exclude_restaurant_ids=set(body.exclude_restaurant_ids),
    )
    embedder = request.app.state.embedder
    query_tokens = len(sentence.split()) if sentence else 0
    retrieved = rank_relatos(
        CATALOG.relatos,
        {item.restaurant_id for item in results},
        sentence,
        embedder,
    )
    spans.append(_span("query", EMBEDDING_MODEL_ID, query_tokens, started))
    if query_tokens:
        _charge(
            request,
            {"model": EMBEDDING_MODEL_ID, "input_tokens": query_tokens, "output_tokens": 0},
        )
    started = time.perf_counter()
    wording = wording_for(results, retrieved)
    cards = []
    for item in results:
        dish = chosen_dish(CATALOG.dishes, item.restaurant_id, recommendation_filter.cuisine)
        quotes = [relato.body for relato in retrieved if relato.restaurant_id == item.restaurant_id]
        paragraph = card_paragraph(
            name=item.name,
            cuisines=sorted(item.cuisines),
            price_band=item.price_band,
            rating=item.rating,
            already_ordered=item.already_ordered,
            dish=dish,
            relato=quotes[0] if quotes else None,
            writer=request.app.state.card_writer,
        )
        cards.append((item, dish, paragraph))
        usage = getattr(request.app.state.card_writer, "usage", None)
        if usage:
            _charge(request, usage)
    spans.append(_span("wording", CHAT_MODEL, 0, started))
    request.app.state.traces.append(
        {"consumer_id": body.consumer_id, "session_district_id": body.session_district_id, "spans": spans}
    )
    _publish_trace(request.app.state.traces[-1])
    return RecommendationOut(
        restaurants=[
            RestaurantOut(
                restaurant_id=item.restaurant_id,
                name=item.name,
                price_band=item.price_band,
                rating=item.rating,
                cuisines=sorted(item.cuisines),
                already_ordered=item.already_ordered,
                dish=dish,
                paragraph=paragraph,
            )
            for item, dish, paragraph in cards
        ],
        relatos=[
            RelatoOut(relato_id=item.relato_id, restaurant_id=item.restaurant_id, body=item.body)
            for item in retrieved
        ],
        wording=wording,
        not_in_data=list(not_in_data),
        empty_message="" if results else "Nenhum restaurante atende esse local com esse filtro.",
    )


def _span(name: str, model: str, tokens: int, started: float) -> dict:
    return {
        "name": name,
        "model": model,
        "tokens": tokens,
        "latency_ms": (time.perf_counter() - started) * 1000,
    }


def _charge(request: Request, usage: dict) -> None:
    model = usage.get("model")
    if model not in {CHAT_MODEL, EMBEDDING_MODEL_ID}:
        return
    request.app.state.ledger.add(
        cost_usd(model, int(usage.get("input_tokens", 0)), int(usage.get("output_tokens", 0)))
    )


def _publish_trace(trace: dict) -> None:
    """Send the sanitized trace to LangSmith. Tests keep the in-memory fake."""
    if "pytest" in sys.modules:
        return
    if os.environ.get("LANGSMITH_TRACING", "").lower() not in {"1", "true", "yes"}:
        return
    api_key = os.environ.get("LANGSMITH_API_KEY", "").strip()
    if not api_key:
        return
    from langsmith import Client

    client = Client(api_key=api_key)
    parent = uuid.uuid4()
    client.create_run(
        id=str(parent),
        name="recomendacao",
        run_type="chain",
        inputs={
            key: trace[key]
            for key in ("consumer_id", "session_district_id", "filters", "latency_ms", "section_counts")
            if key in trace
        },
        outputs={"span_count": len(trace["spans"])},
    )
    for span in trace["spans"]:
        client.create_run(
            id=str(uuid.uuid4()),
            parent_run_id=str(parent),
            name=span["name"],
            run_type="chain",
            inputs={},
            extra={
                "metadata": {
                    key: span[key] for key in ("model", "tokens", "latency_ms") if key in span
                }
            },
        )


def write_with_luna(prompt: str) -> str:
    """One paragraph from gpt-6-luna. The caller rejects a dish the model invents."""
    from openai import OpenAI

    client = OpenAI()
    response = client.responses.create(
        model=CHAT_MODEL,
        input=prompt,
        temperature=0,
        reasoning={"effort": "none"},
    )
    usage = getattr(response, "usage", None)
    write_with_luna.usage = {
        "model": CHAT_MODEL,
        "input_tokens": int(getattr(usage, "input_tokens", 0) or 0),
        "output_tokens": int(getattr(usage, "output_tokens", 0) or 0),
    }
    return getattr(response, "output_text", "") or ""


def complete_filter_with_model(instruction: str) -> FilterDraft:
    """One chat call proposes a closed filter. Code accepts or drops each field."""
    from openai import OpenAI

    client = OpenAI()
    response = client.responses.parse(
        model=CHAT_MODEL,
        input=instruction,
        temperature=0,
        reasoning={"effort": "none"},
        text_format=FilterDraft,
    )
    usage = getattr(response, "usage", None)
    complete_filter_with_model.usage = {
        "model": CHAT_MODEL,
        "input_tokens": int(getattr(usage, "input_tokens", 0) or 0),
        "output_tokens": int(getattr(usage, "output_tokens", 0) or 0),
    }
    parsed = getattr(response, "output_parsed", None)
    return parsed if isinstance(parsed, FilterDraft) else FilterDraft()


if "pytest" not in sys.modules and os.environ.get("OPENAI_API_KEY", "").strip():
    app.state.card_writer = write_with_luna
    app.state.complete_filter = complete_filter_with_model
