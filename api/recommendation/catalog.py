"""Load the committed tables. Sensitive columns stay out of recommendation payloads."""

import csv
from dataclasses import dataclass
from datetime import datetime, timezone
from zoneinfo import ZoneInfo
from pathlib import Path

DATA = Path(__file__).resolve().parents[2] / "data"
_TIMESTAMP = "%Y-%m-%d %H:%M:%S"
CLOSED_CUISINES = (
    "acai",
    "africana",
    "arabe",
    "brasileira",
    "chinesa",
    "churrasco",
    "coreana",
    "doces",
    "francesa",
    "hamburguer",
    "indiana",
    "italiana",
    "japonesa",
    "lanches",
    "mariscos",
    "mediterranea",
    "mexicana",
    "mineira",
    "nordestina",
    "peruana",
    "pizza",
    "portuguesa",
    "saudavel",
    "vegetariana",
)
SAO_PAULO = ZoneInfo("America/Sao_Paulo")


def session_moment(instant: datetime | None = None) -> datetime:
    """Clock reading for a session, in São Paulo, independent of the host zone."""
    when = datetime.now(timezone.utc) if instant is None else instant
    return when.astimezone(SAO_PAULO)


def _rows(name: str, data_dir: Path = DATA) -> list[dict[str, str]]:
    with (data_dir / name).open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def turno_of(moment: datetime) -> str:
    """Turno read from the clock: manha, almoco, tarde, or jantar."""
    hour = moment.hour
    if 5 <= hour <= 10:
        return "manha"
    if 11 <= hour <= 14:
        return "almoco"
    if 15 <= hour <= 17:
        return "tarde"
    return "jantar"


def _flag(value: str) -> bool:
    return value == "true"


def _optional_int(value: str) -> int | None:
    if value == "":
        return None
    return int(value)


def _optional_text(value: str) -> str | None:
    if value == "":
        return None
    return value


@dataclass(frozen=True)
class Restaurant:
    restaurant_id: int
    name: str
    price_band: str
    rating: float
    district_id: int
    delivery_minutes: int
    free_delivery: bool
    accepts_meal_voucher: bool
    cuisines: frozenset[str]
    service_district_ids: frozenset[int]


@dataclass(frozen=True)
class Order:
    order_id: int
    consumer_id: int
    restaurant_id: int
    ordered_at: datetime
    delivery_district_id: int

    @property
    def turno(self) -> str:
        return turno_of(self.ordered_at)


@dataclass(frozen=True)
class OrderItem:
    order_item_id: int
    order_id: int
    dish_id: int
    quantity: int
    unit_price: float
    consumer_note: int | None


@dataclass(frozen=True)
class ConsumptionFact:
    """One consumed item. Popularity and already-ordered are counts of these rows."""

    order_item_id: int
    order_id: int
    consumer_id: int
    restaurant_id: int
    dish_id: int
    delivery_district_id: int
    ordered_at: datetime
    quantity: int
    unit_price: float
    consumer_note: int | None


@dataclass(frozen=True)
class Search:
    search_id: int
    consumer_id: int
    district_id: int
    keyword: str
    turno: str
    searched_at: datetime


@dataclass(frozen=True)
class Destaque:
    destaque_id: int
    restaurant_id: int
    district_id: int
    discount_percent: int
    turno: str | None


@dataclass(frozen=True)
class Consumer:
    consumer_id: int
    fictional_name: str
    session_district_id: int
    preferences: frozenset[str]
    ordered_restaurant_ids: frozenset[int]


@dataclass(frozen=True)
class Relato:
    relato_id: int
    restaurant_id: int
    body: str
    embedding: tuple[float, ...] = ()


@dataclass(frozen=True)
class Catalog:
    consumers: dict[int, Consumer]
    restaurants: dict[int, Restaurant]
    districts: dict[int, str]
    dishes: tuple[dict[str, str], ...]
    orders: dict[int, Order]
    order_items: dict[int, OrderItem]
    ingredients_by_dish: dict[int, frozenset[str]]
    searches: dict[int, Search]
    destaques: dict[int, Destaque]
    relatos: tuple[Relato, ...] = ()
    facts: tuple[ConsumptionFact, ...] | None = None


def load_catalog(data_dir: Path = DATA, embedder=None) -> Catalog:
    preferences: dict[int, set[str]] = {}
    for row in _rows("preferences.csv", data_dir):
        preferences.setdefault(int(row["consumer_id"]), set()).add(row["cuisine"])

    orders = {
        int(row["order_id"]): Order(
            order_id=int(row["order_id"]),
            consumer_id=int(row["consumer_id"]),
            restaurant_id=int(row["restaurant_id"]),
            ordered_at=datetime.strptime(row["ordered_at"], _TIMESTAMP),
            delivery_district_id=int(row["delivery_district_id"]),
        )
        for row in _rows("orders.csv", data_dir)
    }
    ordered: dict[int, set[int]] = {}
    for order in orders.values():
        ordered.setdefault(order.consumer_id, set()).add(order.restaurant_id)

    consumers = {
        int(row["consumer_id"]): Consumer(
            consumer_id=int(row["consumer_id"]),
            fictional_name=row["full_name"],
            session_district_id=int(row["session_district_id"]),
            preferences=frozenset(preferences.get(int(row["consumer_id"]), set())),
            ordered_restaurant_ids=frozenset(ordered.get(int(row["consumer_id"]), set())),
        )
        for row in _rows("consumers.csv", data_dir)
    }

    cuisines: dict[int, set[str]] = {}
    for row in _rows("restaurant_cuisines.csv", data_dir):
        cuisines.setdefault(int(row["restaurant_id"]), set()).add(row["cuisine"])

    service: dict[int, set[int]] = {}
    for row in _rows("restaurant_districts.csv", data_dir):
        service.setdefault(int(row["restaurant_id"]), set()).add(int(row["district_id"]))

    restaurants = {
        int(row["restaurant_id"]): Restaurant(
            restaurant_id=int(row["restaurant_id"]),
            name=row["name"],
            price_band=row["price_band"],
            rating=float(row["rating"]),
            district_id=int(row["district_id"]),
            delivery_minutes=int(row["delivery_minutes"]),
            free_delivery=_flag(row["free_delivery"]),
            accepts_meal_voucher=_flag(row["accepts_meal_voucher"]),
            cuisines=frozenset(cuisines.get(int(row["restaurant_id"]), set())),
            service_district_ids=frozenset(service.get(int(row["restaurant_id"]), set())),
        )
        for row in _rows("restaurants.csv", data_dir)
    }
    districts = {int(row["district_id"]): row["name"] for row in _rows("districts.csv", data_dir)}
    dishes = tuple(_rows("dishes.csv", data_dir))
    order_items = {
        int(row["order_item_id"]): OrderItem(
            order_item_id=int(row["order_item_id"]),
            order_id=int(row["order_id"]),
            dish_id=int(row["dish_id"]),
            quantity=int(row["quantity"]),
            unit_price=float(row["unit_price"]),
            consumer_note=_optional_int(row["consumer_note"]),
        )
        for row in _rows("order_items.csv", data_dir)
    }
    ingredients: dict[int, set[str]] = {}
    for row in _rows("dish_ingredients.csv", data_dir):
        ingredients.setdefault(int(row["dish_id"]), set()).add(row["ingredient"])
    ingredients_by_dish = {dish_id: frozenset(names) for dish_id, names in ingredients.items()}
    searches = {
        int(row["search_id"]): Search(
            search_id=int(row["search_id"]),
            consumer_id=int(row["consumer_id"]),
            district_id=int(row["district_id"]),
            keyword=row["keyword"],
            turno=row["turno"],
            searched_at=datetime.strptime(row["searched_at"], _TIMESTAMP),
        )
        for row in _rows("searches.csv", data_dir)
    }
    destaques = {
        int(row["destaque_id"]): Destaque(
            destaque_id=int(row["destaque_id"]),
            restaurant_id=int(row["restaurant_id"]),
            district_id=int(row["district_id"]),
            discount_percent=int(row["discount_percent"]),
            turno=_optional_text(row["turno"]),
        )
        for row in _rows("destaques.csv", data_dir)
    }
    relatos = tuple(
        Relato(
            relato_id=int(row["relato_id"]),
            restaurant_id=int(row["restaurant_id"]),
            body=row["body"],
        )
        for row in _rows("relatos.csv", data_dir)
    )
    if relatos:
        if embedder is None:
            from api.recommendation.relatos import hash_embedder

            embedder = hash_embedder
        from api.recommendation.relatos import attach_embeddings

        relatos = attach_embeddings(relatos, embedder)
    return Catalog(
        consumers=consumers,
        restaurants=restaurants,
        districts=districts,
        dishes=dishes,
        orders=orders,
        order_items=order_items,
        ingredients_by_dish=ingredients_by_dish,
        searches=searches,
        destaques=destaques,
        relatos=relatos,
    )
