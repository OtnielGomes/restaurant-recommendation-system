"""Add session-feed columns and files. Existing rows stay; seed 20261116."""

import csv
import random
from pathlib import Path

SEED = 20261116
DATA = Path(__file__).resolve().parents[1] / "data"
TURNOS = ("manha", "almoco", "tarde", "jantar")
INGREDIENTS = {
    "mexicana": ["tortilha", "queijo", "guacamole", "pimenta", "feijao"],
    "japonesa": ["arroz", "salmao", "nori", "shoyu", "gengibre"],
    "italiana": ["massa", "molho de tomate", "manjericao", "queijo", "azeite"],
    "pizza": ["massa", "mussarela", "tomate", "oregano", "azeite"],
    "brasileira": ["feijao", "arroz", "farofa", "carne", "couve"],
    "lanches": ["pao", "queijo", "alface", "tomate", "carne"],
    "arabe": ["grao de bico", "hortela", "tahine", "trigo", "limao"],
    "saudavel": ["quinoa", "abacate", "folhas", "grao de bico", "limao"],
}


def read_rows(name):
    with (DATA / name).open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def write_rows(name, rows, fieldnames):
    with (DATA / name).open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def clock(rng, day):
    hour = rng.randrange(24)
    minute = rng.randrange(60)
    second = rng.randrange(60)
    return f"{day} {hour:02d}:{minute:02d}:{second:02d}"


def turno_of(stamp):
    hour = int(stamp[11:13])
    if 5 <= hour <= 10:
        return "manha"
    if 11 <= hour <= 14:
        return "almoco"
    if 15 <= hour <= 17:
        return "tarde"
    return "jantar"


def extend(seed: int = SEED) -> None:
    rng = random.Random(seed)
    restaurants = read_rows("restaurants.csv")
    for row in restaurants:
        row["delivery_minutes"] = str(rng.randrange(15, 71))
        row["free_delivery"] = "true" if rng.randrange(3) == 0 else "false"
        row["accepts_meal_voucher"] = "true" if rng.randrange(2) == 0 else "false"
    write_rows(
        "restaurants.csv",
        restaurants,
        ["restaurant_id", "name", "price_band", "rating", "district_id", "delivery_minutes", "free_delivery", "accepts_meal_voucher"],
    )

    orders = read_rows("orders.csv")
    for row in orders:
        row["ordered_at"] = clock(rng, row["ordered_at"][:10])
    write_rows(
        "orders.csv",
        orders,
        ["order_id", "consumer_id", "restaurant_id", "ordered_at", "delivery_district_id"],
    )

    items = read_rows("order_items.csv")
    for row in items:
        row["consumer_note"] = "" if rng.randrange(5) < 2 else str(rng.randrange(1, 6))
    write_rows(
        "order_items.csv",
        items,
        ["order_item_id", "order_id", "dish_id", "quantity", "unit_price", "consumer_note"],
    )

    dishes = read_rows("dishes.csv")
    ingredient_rows = []
    for dish in dishes:
        pool = INGREDIENTS[dish["cuisine"]]
        for ingredient in rng.sample(pool, k=2):
            ingredient_rows.append({"dish_id": dish["dish_id"], "ingredient": ingredient})
    write_rows("dish_ingredients.csv", ingredient_rows, ["dish_id", "ingredient"])

    service = {}
    for row in read_rows("restaurant_districts.csv"):
        service.setdefault(row["restaurant_id"], []).append(row["district_id"])

    destaque_rows = []
    destaque_id = 1
    for restaurant in restaurants:
        districts = service[restaurant["restaurant_id"]]
        district_id = rng.choice(districts)
        destaque_rows.append(
            {
                "destaque_id": str(destaque_id),
                "restaurant_id": restaurant["restaurant_id"],
                "district_id": district_id,
                "discount_percent": str(rng.randrange(1, 101)),
                "turno": "",
            }
        )
        destaque_id += 1
        if rng.randrange(2) == 0:
            destaque_rows.append(
                {
                    "destaque_id": str(destaque_id),
                    "restaurant_id": restaurant["restaurant_id"],
                    "district_id": district_id,
                    "discount_percent": str(rng.randrange(1, 101)),
                    "turno": rng.choice(TURNOS),
                }
            )
            destaque_id += 1
    write_rows(
        "destaques.csv",
        destaque_rows,
        ["destaque_id", "restaurant_id", "district_id", "discount_percent", "turno"],
    )

    keywords = [row["name"] for row in restaurants] + [row["name"] for row in dishes]
    keywords += list({row["ingredient"] for row in ingredient_rows})
    keywords += list(INGREDIENTS)
    consumers = read_rows("consumers.csv")
    district_ids = [row["district_id"] for row in read_rows("districts.csv")]
    search_rows = []
    search_id = 1
    for consumer in consumers:
        for _ in range(rng.randrange(8, 31)):
            stamp = clock(rng, f"2026-{rng.randrange(1, 12):02d}-{rng.randrange(1, 29):02d}")
            search_rows.append(
                {
                    "search_id": str(search_id),
                    "consumer_id": consumer["consumer_id"],
                    "district_id": rng.choice(district_ids),
                    "keyword": rng.choice(keywords),
                    "turno": turno_of(stamp),
                    "searched_at": stamp,
                }
            )
            search_id += 1
    write_rows(
        "searches.csv",
        search_rows,
        ["search_id", "consumer_id", "district_id", "keyword", "turno", "searched_at"],
    )


if __name__ == "__main__":
    extend()
