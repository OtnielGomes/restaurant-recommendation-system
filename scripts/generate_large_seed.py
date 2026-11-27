"""Replace the catalog CSVs with the 120-restaurant seed. Seed 20261116.

Keeps districts.csv and consumers.csv. Rewrites every other catalog file,
including catalog_vectors.csv, with the local hash embedder. Does not call
an embedding model.
"""

import csv
import random
import re
from collections import Counter
from datetime import date
from pathlib import Path

SEED = 20261116
DATA = Path(__file__).resolve().parents[1] / "data"
ORDERING = range(1, 113)
UNORDERED = range(113, 121)
BORDERS = {
    1: (2, 3, 6, 7),
    2: (1, 3),
    3: (2, 1, 5),
    4: (5,),
    5: (4, 3, 6),
    6: (1, 5, 7, 8, 9),
    7: (1, 6, 9),
    8: (6, 9, 10),
    9: (6, 7, 8, 10),
    10: (8, 9),
}
BANDS = {"baixa": (15, 40), "media": (35, 80), "alta": (70, 150)}
LEFT = ("Forno", "Brasa", "Folha", "Caldeira", "Ninho", "Porto", "Serra", "Oca", "Leme", "Vereda")
RIGHT = ("do Largo", "da Colina", "do Mercado", "da Vila", "do Parque", "da Estacao", "do Cais", "do Vale")
DISH_BASES = {
    "acai": ("Acai na tigela", "Acai com granola", "Acai com banana"),
    "africana": ("Prato Sem Historia", "Caldo de amendoim", "Quiabo salteado"),
    "arabe": ("Kibe", "Esfiha", "Homus"),
    "brasileira": ("Feijoada", "Moqueca", "Virado"),
    "chinesa": ("Yakisoba", "Arroz frito", "Dumpling"),
    "churrasco": ("Picanha", "Costela", "Linguica"),
    "coreana": ("Bibimbap", "Kimchi", "Bulgogi"),
    "doces": ("Pudim", "Brigadeiro", "Brownie"),
    "francesa": ("Quiche", "Ratatouille", "Creme"),
    "hamburguer": ("Hamburguer", "Cheeseburger", "Smash"),
    "indiana": ("Curry", "Naan", "Dal"),
    "italiana": ("Risoto", "Lasanha", "Nhoque"),
    "japonesa": ("Sushi", "Temaki", "Lamen"),
    "lanches": ("Misto", "Bauru", "Wrap"),
    "mariscos": ("Moqueca de peixe", "Camarao", "Polvo"),
    "mediterranea": ("Falafel", "Tabule", "Coalhada"),
    "mexicana": ("Taco", "Burrito", "Nachos"),
    "mineira": ("Tutú", "Frango com quiabo", "Feijao tropeiro"),
    "nordestina": ("Baião", "Carne de sol", "Tapioca"),
    "peruana": ("Ceviche", "Arroz chaufa", "Lomo"),
    "pizza": ("Margherita", "Calabresa", "Quatro queijos"),
    "portuguesa": ("Bacalhau", "Caldo verde", "Pastel de nata"),
    "saudavel": ("Bowl", "Salada", "Wrap verde"),
    "vegetariana": ("Legumes", "Grão", "Torta"),
}
INGREDIENTS = {
    "acai": ("acai", "granola", "banana", "mel"),
    "africana": ("amendoim", "quiabo", "inhame", "dendê"),
    "arabe": ("grao de bico", "hortela", "tahine", "trigo"),
    "brasileira": ("feijao", "arroz", "farofa", "couve"),
    "chinesa": ("shoyu", "gengibre", "acelga", "macarrao"),
    "churrasco": ("carne", "sal grosso", "farofa", "cebola"),
    "coreana": ("gergelim", "pepino", "arroz", "ovo"),
    "doces": ("leite", "cacau", "acucar", "ovos"),
    "francesa": ("manteiga", "ovos", "queijo", "creme"),
    "hamburguer": ("pao", "carne", "queijo", "picles"),
    "indiana": ("curry", "leite de coco", "grao de bico", "arroz"),
    "italiana": ("massa", "molho de tomate", "manjericao", "queijo"),
    "japonesa": ("arroz", "salmao", "nori", "shoyu"),
    "lanches": ("pao", "queijo", "alface", "tomate"),
    "mariscos": ("peixe", "camarao", "limao", "coentro"),
    "mediterranea": ("grao de bico", "hortela", "iogurte", "pepino"),
    "mexicana": ("tortilha", "queijo", "feijao", "pimenta"),
    "mineira": ("feijao", "quiabo", "couve", "torresmo"),
    "nordestina": ("arroz", "queijo coalho", "mandioca", "carne"),
    "peruana": ("peixe", "limao", "milho", "pimenta"),
    "pizza": ("massa", "mussarela", "tomate", "oregano"),
    "portuguesa": ("bacalhau", "batata", "couve", "azeite"),
    "saudavel": ("quinoa", "abacate", "folhas", "limao"),
    "vegetariana": ("grao de bico", "abobrinha", "tomate", "azeite"),
}
RELATO_BODIES = (
    "O caldo chegou quente e o tempero estava no ponto.",
    "A porção veio bem servida e o sabor ficou marcante.",
    "O prato saiu rápido e chegou ainda quente.",
    "A sobremesa estava doce na medida certa.",
)


def read_rows(name):
    with (DATA / name).open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def write_rows(name, rows, fieldnames):
    with (DATA / name).open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def stamp(rng, hour=None):
    start = date(2026, 1, 1).toordinal()
    end = date(2026, 11, 16).toordinal()
    day = date.fromordinal(rng.randint(start, end))
    chosen = rng.randrange(24) if hour is None else hour
    return f"{day.isoformat()} {chosen:02d}:{rng.randrange(60):02d}:{rng.randrange(60):02d}"


def turno_of(value):
    hour = int(value[11:13])
    if 5 <= hour <= 10:
        return "manha"
    if 11 <= hour <= 14:
        return "almoco"
    if 15 <= hour <= 17:
        return "tarde"
    return "jantar"


def service_area(rng, home):
    neighbors = BORDERS[home]
    extra = rng.randint(1, min(3, len(neighbors)))
    return {home, *rng.sample(neighbors, extra)}


def generate(seed: int = SEED) -> None:
    from api.recommendation.catalog import CLOSED_CUISINES
    from api.recommendation.relatos import hash_embedder

    rng = random.Random(seed)
    consumers = read_rows("consumers.csv")
    by_consumer = {int(row["consumer_id"]): row for row in consumers}
    name_parts = []
    for row in consumers:
        name_parts.extend(part for part in re.findall(r"[A-Za-zÀ-ÿ]+", row["full_name"]) if len(part) >= 3)
    name_pattern = re.compile(
        r"\b(?:" + "|".join(re.escape(part) for part in sorted(set(name_parts), key=str.lower)) + r")\b",
        re.IGNORECASE,
    )
    for body in RELATO_BODIES:
        if name_pattern.search(body):
            raise SystemExit(f"relato template names a consumer: {body}")

    homes = {restaurant_id: ((restaurant_id - 1) % 10) + 1 for restaurant_id in range(1, 121)}
    areas = {restaurant_id: service_area(rng, homes[restaurant_id]) for restaurant_id in range(1, 121)}
    pool = [name for name in CLOSED_CUISINES if name != "africana"]
    cuisines = {}
    for restaurant_id in range(1, 121):
        first = pool[(restaurant_id - 1) % len(pool)]
        chosen = {first}
        if rng.randrange(5) < 4:
            second = rng.choice(pool)
            if second != first:
                chosen.add(second)
        cuisines[restaurant_id] = chosen
    bands = {restaurant_id: rng.choice(("baixa", "media", "alta")) for restaurant_id in range(1, 121)}
    ratings = {restaurant_id: rng.randrange(10, 51) / 10 for restaurant_id in range(1, 121)}
    minutes = {restaurant_id: rng.randrange(15, 71) for restaurant_id in range(1, 121)}
    free_delivery = {restaurant_id: rng.randrange(3) == 0 for restaurant_id in range(1, 121)}
    meal_voucher = {restaurant_id: rng.randrange(2) == 0 for restaurant_id in range(1, 121)}

    def apply_specials():
        homes[1] = 1
        areas[1] = {1, 2}
        cuisines[1] = {"japonesa", "saudavel"}
        minutes[1] = 40
        ratings[1] = 4.2
        bands[1] = "media"
        homes[2] = 2
        areas[2] = {2, 3}
        cuisines[2] = {"portuguesa"}
        ratings[2] = 4.7
        bands[2] = "media"
        minutes[2] = 35
        homes[6] = 6
        areas[6] = {6, 1}
        cuisines[6] = {"mexicana"}
        bands[6] = "media"
        ratings[6] = 4.8
        minutes[6] = 40
        homes[7] = 7
        areas[7] = {7, 1}
        cuisines[7] = {"pizza", "lanches"}
        minutes[7] = 30
        ratings[7] = 4.1
        bands[7] = "baixa"
        homes[113] = 1
        areas[113] = {1, 6}
        cuisines[113] = {"africana"}
        bands[113] = "media"
        ratings[113] = 3.5
        minutes[113] = 25
        meal_voucher[113] = True

    def repair():
        for restaurant_id, chosen in cuisines.items():
            if restaurant_id == 113:
                continue
            area = areas[restaurant_id]
            home = homes[restaurant_id]
            if "italiana" in chosen and 2 in area:
                if home == 2:
                    chosen.remove("italiana")
                    chosen.add("portuguesa")
                else:
                    area.discard(2)
                    if len(area) < 2:
                        extra = next(district for district in BORDERS[home] if district != 2)
                        area.add(extra)
            if "mexicana" in chosen and bands[restaurant_id] == "alta" and 1 in area:
                bands[restaurant_id] = "media"
            if "japonesa" in chosen and 1 in area and minutes[restaurant_id] <= 20:
                minutes[restaurant_id] = 30
            if "africana" in chosen:
                chosen.remove("africana")
                if not chosen:
                    chosen.add("brasileira")
        present = {name for chosen in cuisines.values() for name in chosen}
        for name in CLOSED_CUISINES:
            if name in present:
                continue
            for restaurant_id in range(1, 121):
                if restaurant_id == 113 or len(cuisines[restaurant_id]) >= 2:
                    continue
                if name == "italiana" and 2 in areas[restaurant_id]:
                    continue
                if name == "mexicana" and bands[restaurant_id] == "alta" and 1 in areas[restaurant_id]:
                    continue
                cuisines[restaurant_id].add(name)
                if name == "japonesa" and 1 in areas[restaurant_id] and minutes[restaurant_id] <= 20:
                    minutes[restaurant_id] = 30
                present.add(name)
                break
            else:
                raise SystemExit(f"could not place cuisine {name}")

    apply_specials()
    repair()
    apply_specials()
    repair()

    restaurants = []
    for restaurant_id in range(1, 121):
        restaurants.append(
            {
                "restaurant_id": str(restaurant_id),
                "name": f"{LEFT[(restaurant_id - 1) % len(LEFT)]} {RIGHT[(restaurant_id - 1) % len(RIGHT)]} {restaurant_id}",
                "price_band": bands[restaurant_id],
                "rating": f"{ratings[restaurant_id]:.1f}",
                "district_id": str(homes[restaurant_id]),
                "delivery_minutes": str(minutes[restaurant_id]),
                "free_delivery": "true" if free_delivery[restaurant_id] else "false",
                "accepts_meal_voucher": "true" if meal_voucher[restaurant_id] else "false",
            }
        )
    service_rows = [
        {"restaurant_id": str(restaurant_id), "district_id": str(district_id)}
        for restaurant_id, area in areas.items()
        for district_id in sorted(area)
    ]
    cuisine_rows = [
        {"restaurant_id": str(restaurant_id), "cuisine": name}
        for restaurant_id, chosen in cuisines.items()
        for name in sorted(chosen)
    ]

    dishes = []
    dish_id = 1
    dishes_of = {}
    for restaurant_id in range(1, 121):
        count = 6 if restaurant_id <= 100 else 5
        options = sorted(cuisines[restaurant_id])
        owned = []
        for index in range(count):
            cuisine = options[index % len(options)]
            base = DISH_BASES[cuisine][index % len(DISH_BASES[cuisine])]
            if restaurant_id == 113 and index == 0:
                base = "Prato Sem Historia"
                cuisine = "africana"
            row = {
                "dish_id": str(dish_id),
                "restaurant_id": str(restaurant_id),
                "name": f"{base} {dish_id}",
                "cuisine": cuisine,
            }
            dishes.append(row)
            owned.append(row)
            dish_id += 1
        dishes_of[restaurant_id] = owned
    if len(dishes) != 700:
        raise SystemExit(f"dish count {len(dishes)}")

    ingredients = []
    for dish in dishes:
        options = INGREDIENTS[dish["cuisine"]]
        for ingredient in options[:3]:
            ingredients.append({"dish_id": dish["dish_id"], "ingredient": ingredient})

    def allowed_districts(consumer_id, restaurant_id):
        consumer = by_consumer[consumer_id]
        identity = {int(consumer["habitual_district_id"]), int(consumer["session_district_id"])}
        return identity & areas[restaurant_id]

    def consumers_for(restaurant_id):
        return [consumer_id for consumer_id in by_consumer if allowed_districts(consumer_id, restaurant_id)]

    orders = []
    per_consumer = Counter()

    def place(consumer_id, restaurant_id, hour=None):
        choices = sorted(allowed_districts(consumer_id, restaurant_id))
        if not choices:
            raise SystemExit(f"consumer {consumer_id} cannot order from {restaurant_id}")
        orders.append(
            {
                "order_id": str(len(orders) + 1),
                "consumer_id": str(consumer_id),
                "restaurant_id": str(restaurant_id),
                "ordered_at": stamp(rng, hour),
                "delivery_district_id": str(rng.choice(choices)),
            }
        )
        per_consumer[consumer_id] += 1

    for restaurant_id in ORDERING:
        candidates = [consumer_id for consumer_id in consumers_for(restaurant_id) if per_consumer[consumer_id] < 15]
        if not candidates:
            raise SystemExit(f"no consumer can order from restaurant {restaurant_id}")
        place(min(candidates, key=lambda consumer_id: (per_consumer[consumer_id], consumer_id)), restaurant_id)

    for consumer_id in by_consumer:
        eligible = [restaurant_id for restaurant_id in ORDERING if allowed_districts(consumer_id, restaurant_id)]
        if not eligible:
            raise SystemExit(f"consumer {consumer_id} has no restaurant")
        while per_consumer[consumer_id] < 8:
            if per_consumer[consumer_id] >= 15:
                raise SystemExit(f"consumer {consumer_id} already has 15 orders")
            place(consumer_id, rng.choice(eligible))

    def ensure(consumer_id, restaurant_id):
        if any(row["consumer_id"] == str(consumer_id) and row["restaurant_id"] == str(restaurant_id) for row in orders):
            return
        if per_consumer[consumer_id] >= 15:
            raise SystemExit(f"cannot add order for consumer {consumer_id}")
        place(consumer_id, restaurant_id)

    ensure(1, 1)
    ensure(1, 7)
    for index, hour in enumerate((8, 12, 16, 20)):
        orders[index]["ordered_at"] = stamp(rng, hour)

    items = []
    for order in orders:
        owned = dishes_of[int(order["restaurant_id"])]
        for dish in rng.sample(owned, rng.randint(1, min(3, len(owned)))):
            band = bands[int(order["restaurant_id"])]
            low, high = BANDS[band]
            note = "" if rng.randrange(5) < 2 else str(rng.randrange(1, 6))
            items.append(
                {
                    "order_item_id": str(len(items) + 1),
                    "order_id": order["order_id"],
                    "dish_id": dish["dish_id"],
                    "quantity": str(rng.randint(1, 3)),
                    "unit_price": f"{rng.randint(low, high):.2f}",
                    "consumer_note": note,
                }
            )

    preferences = []
    for consumer_id in by_consumer:
        count = rng.randint(1, 3)
        for cuisine in rng.sample(list(CLOSED_CUISINES), count):
            preferences.append({"consumer_id": str(consumer_id), "cuisine": cuisine})

    relatos = []
    for restaurant_id in ORDERING:
        for offset in range(2):
            relatos.append(
                {
                    "relato_id": str(len(relatos) + 1),
                    "restaurant_id": str(restaurant_id),
                    "body": RELATO_BODIES[(restaurant_id + offset) % len(RELATO_BODIES)],
                }
            )

    destaques = [
        {
            "destaque_id": "1",
            "restaurant_id": "1",
            "district_id": "1",
            "discount_percent": "20",
            "turno": "manha",
        }
    ]
    for restaurant_id in (2, 3, 4, 8):
        district_id = sorted(areas[restaurant_id])[0]
        destaques.append(
            {
                "destaque_id": str(len(destaques) + 1),
                "restaurant_id": str(restaurant_id),
                "district_id": str(district_id),
                "discount_percent": str(10 + restaurant_id),
                "turno": "",
            }
        )

    searches = []
    for consumer_id, consumer in by_consumer.items():
        for offset in range(2):
            keyword = CLOSED_CUISINES[(consumer_id + offset) % len(CLOSED_CUISINES)]
            searched_at = stamp(rng)
            searches.append(
                {
                    "search_id": str(len(searches) + 1),
                    "consumer_id": str(consumer_id),
                    "district_id": consumer["session_district_id"],
                    "keyword": keyword,
                    "turno": turno_of(searched_at),
                    "searched_at": searched_at,
                }
            )

    vectors = []

    def add_vector(kind, restaurant_id, dish_id, label):
        values = hash_embedder([label])[0]
        row = {
            "vector_id": str(len(vectors) + 1),
            "kind": kind,
            "restaurant_id": "" if restaurant_id is None else str(restaurant_id),
            "dish_id": "" if dish_id is None else str(dish_id),
            "label": label,
        }
        for index, value in enumerate(values):
            row[f"d{index}"] = str(value)
        vectors.append(row)

    for restaurant in restaurants:
        add_vector("restaurant", int(restaurant["restaurant_id"]), None, restaurant["name"])
    for dish in dishes:
        add_vector("dish", int(dish["restaurant_id"]), int(dish["dish_id"]), dish["name"])
    for cuisine in CLOSED_CUISINES:
        add_vector("cuisine", None, None, cuisine)
    for row in ingredients:
        dish = next(item for item in dishes if item["dish_id"] == row["dish_id"])
        add_vector("ingredient", int(dish["restaurant_id"]), int(dish["dish_id"]), row["ingredient"])

    write_rows(
        "restaurants.csv",
        restaurants,
        [
            "restaurant_id",
            "name",
            "price_band",
            "rating",
            "district_id",
            "delivery_minutes",
            "free_delivery",
            "accepts_meal_voucher",
        ],
    )
    write_rows("restaurant_districts.csv", service_rows, ["restaurant_id", "district_id"])
    write_rows("restaurant_cuisines.csv", cuisine_rows, ["restaurant_id", "cuisine"])
    write_rows("dishes.csv", dishes, ["dish_id", "restaurant_id", "name", "cuisine"])
    write_rows("dish_ingredients.csv", ingredients, ["dish_id", "ingredient"])
    write_rows(
        "orders.csv",
        orders,
        ["order_id", "consumer_id", "restaurant_id", "ordered_at", "delivery_district_id"],
    )
    write_rows(
        "order_items.csv",
        items,
        ["order_item_id", "order_id", "dish_id", "quantity", "unit_price", "consumer_note"],
    )
    write_rows("preferences.csv", preferences, ["consumer_id", "cuisine"])
    write_rows("relatos.csv", relatos, ["relato_id", "restaurant_id", "body"])
    write_rows(
        "destaques.csv",
        destaques,
        ["destaque_id", "restaurant_id", "district_id", "discount_percent", "turno"],
    )
    write_rows(
        "searches.csv",
        searches,
        ["search_id", "consumer_id", "district_id", "keyword", "turno", "searched_at"],
    )
    write_rows(
        "catalog_vectors.csv",
        vectors,
        ["vector_id", "kind", "restaurant_id", "dish_id", "label", *[f"d{index}" for index in range(16)]],
    )
    print(
        f"restaurants {len(restaurants)} dishes {len(dishes)} orders {len(orders)} "
        f"items {len(items)} vectors {len(vectors)}"
    )


if __name__ == "__main__":
    generate()
