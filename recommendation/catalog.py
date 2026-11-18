"""Load the committed tables. Sensitive columns stay out of recommendation payloads."""

import csv
from dataclasses import dataclass
from pathlib import Path

DATA = Path(__file__).resolve().parents[1] / "data"


def _rows(name: str, data_dir: Path = DATA) -> list[dict[str, str]]:
    with (data_dir / name).open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


@dataclass(frozen=True)
class Restaurant:
    restaurant_id: int
    name: str
    price_band: str
    rating: float
    cuisines: frozenset[str]
    service_district_ids: frozenset[int]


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
    order_items: tuple[dict[str, str], ...]
    relatos: tuple[Relato, ...] = ()


def load_catalog(data_dir: Path = DATA, embedder=None) -> Catalog:
    preferences: dict[int, set[str]] = {}
    for row in _rows("preferences.csv", data_dir):
        preferences.setdefault(int(row["consumer_id"]), set()).add(row["cuisine"])

    ordered: dict[int, set[int]] = {}
    for row in _rows("orders.csv", data_dir):
        ordered.setdefault(int(row["consumer_id"]), set()).add(int(row["restaurant_id"]))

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
            cuisines=frozenset(cuisines.get(int(row["restaurant_id"]), set())),
            service_district_ids=frozenset(service.get(int(row["restaurant_id"]), set())),
        )
        for row in _rows("restaurants.csv", data_dir)
    }
    districts = {int(row["district_id"]): row["name"] for row in _rows("districts.csv", data_dir)}
    dishes = tuple(_rows("dishes.csv", data_dir))
    order_items = tuple(_rows("order_items.csv", data_dir))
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
            from recommendation.relatos import hash_embedder

            embedder = hash_embedder
        from recommendation.relatos import attach_embeddings

        relatos = attach_embeddings(relatos, embedder)
    return Catalog(
        consumers=consumers,
        restaurants=restaurants,
        districts=districts,
        dishes=dishes,
        order_items=order_items,
        relatos=relatos,
    )
