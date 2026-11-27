"""Contract checks for the fictional restaurant recommendation dataset."""

import collections
import csv
import importlib.util
import re
from datetime import date, datetime
from pathlib import Path

from api.recommendation.catalog import CLOSED_CUISINES

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
FILES = [
    "districts.csv",
    "consumers.csv",
    "restaurants.csv",
    "restaurant_districts.csv",
    "restaurant_cuisines.csv",
    "dishes.csv",
    "dish_ingredients.csv",
    "orders.csv",
    "order_items.csv",
    "preferences.csv",
    "relatos.csv",
    "destaques.csv",
    "searches.csv",
]
EXPECTED_DISTRICTS = [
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
BORDERS = {
    "Alto de Pinheiros": {"Pinheiros", "Perdizes"},
    "Pinheiros": {"Alto de Pinheiros", "Perdizes", "Jardim Paulista", "Itaim Bibi"},
    "Perdizes": {"Alto de Pinheiros", "Pinheiros", "Consolação"},
    "Santa Cecília": {"Consolação"},
    "Consolação": {"Santa Cecília", "Perdizes", "Jardim Paulista"},
    "Jardim Paulista": {"Pinheiros", "Consolação", "Itaim Bibi", "Vila Mariana", "Moema"},
    "Itaim Bibi": {"Pinheiros", "Jardim Paulista", "Moema"},
    "Vila Mariana": {"Jardim Paulista", "Moema", "Saúde"},
    "Moema": {"Jardim Paulista", "Itaim Bibi", "Vila Mariana", "Saúde"},
    "Saúde": {"Vila Mariana", "Moema"},
}
CUISINES = set(CLOSED_CUISINES)
ORDERING_RESTAURANTS = range(1, 113)
UNORDERED_RESTAURANTS = range(113, 121)
BANDS = {"baixa": (15, 40), "media": (35, 80), "alta": (70, 150)}
PII = ("full_name", "cpf", "email", "phone", "street_address")
TURNOS = {
    "manha": set(range(5, 11)),
    "almoco": set(range(11, 15)),
    "tarde": set(range(15, 18)),
    "jantar": set(range(18, 24)) | set(range(0, 5)),
}
TIMESTAMP = re.compile(r"\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}")


def load(name):
    with (DATA / name).open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def duplicates(rows, key):
    seen = set()
    count = 0
    for row in rows:
        value = tuple(row[part] for part in key) if isinstance(key, tuple) else row[key]
        if value in seen:
            count += 1
        seen.add(value)
    return count


def cpf_is_valid(value):
    digits = [int(char) for char in re.sub(r"\D", "", value)]
    if len(digits) != 11 or len(set(digits)) == 1:
        return False
    first = sum(digits[index] * (10 - index) for index in range(9))
    check_one = (first * 10) % 11
    check_one = 0 if check_one == 10 else check_one
    second = sum(digits[index] * (11 - index) for index in range(10))
    check_two = (second * 10) % 11
    check_two = 0 if check_two == 10 else check_two
    return check_one == digits[9] and check_two == digits[10]


def contract_errors():
    errors = []
    districts = load("districts.csv")
    consumers = load("consumers.csv")
    restaurants = load("restaurants.csv")
    service_rows = load("restaurant_districts.csv")
    cuisine_rows = load("restaurant_cuisines.csv")
    dishes = load("dishes.csv")
    ingredients = load("dish_ingredients.csv")
    orders = load("orders.csv")
    items = load("order_items.csv")
    preferences = load("preferences.csv")
    destaques = load("destaques.csv")
    searches = load("searches.csv")
    names = {row["district_id"]: row["name"] for row in districts}
    if [row["name"] for row in districts] != EXPECTED_DISTRICTS:
        errors.append("district names mismatch")
    if len(consumers) != 40:
        errors.append(f"consumers {len(consumers)}")
    if len(restaurants) != 120:
        errors.append(f"restaurants {len(restaurants)}")
    if len(dishes) != 700:
        errors.append(f"dishes {len(dishes)}")
    if {row["cuisine"] for row in cuisine_rows} != CUISINES:
        errors.append("cuisine set")
    if "tailandesa" in {row["cuisine"] for row in cuisine_rows}:
        errors.append("tailandesa is in the catalog")

    checks = [
        ("districts", districts, "district_id"),
        ("consumers", consumers, "consumer_id"),
        ("restaurants", restaurants, "restaurant_id"),
        ("dishes", dishes, "dish_id"),
        ("ingredients", ingredients, ("dish_id", "ingredient")),
        ("orders", orders, "order_id"),
        ("items", items, "order_item_id"),
        ("destaques", destaques, "destaque_id"),
        ("destaque keys", destaques, ("restaurant_id", "district_id", "turno")),
        ("searches", searches, "search_id"),
        ("service", service_rows, ("restaurant_id", "district_id")),
        ("cuisines", cuisine_rows, ("restaurant_id", "cuisine")),
        ("preferences", preferences, ("consumer_id", "cuisine")),
    ]
    for label, rows, key in checks:
        found = duplicates(rows, key)
        if found:
            errors.append(f"dup {label} {found}")

    district_ids = set(names)
    consumer_ids = {row["consumer_id"] for row in consumers}
    restaurant_ids = {row["restaurant_id"] for row in restaurants}
    by_restaurant = {row["restaurant_id"]: row for row in restaurants}
    service = collections.defaultdict(set)
    for row in service_rows:
        if row["restaurant_id"] not in restaurant_ids or row["district_id"] not in district_ids:
            errors.append("bad service fk")
        service[row["restaurant_id"]].add(row["district_id"])

    cuisines = collections.defaultdict(set)
    for row in cuisine_rows:
        if row["cuisine"] not in CUISINES:
            errors.append("bad cuisine " + row["cuisine"])
        cuisines[row["restaurant_id"]].add(row["cuisine"])

    for restaurant in restaurants:
        restaurant_id = restaurant["restaurant_id"]
        area = service[restaurant_id]
        home = restaurant["district_id"]
        if not 2 <= len(area) <= 4 or home not in area:
            errors.append(f"service size {restaurant_id} {sorted(area)}")
        home_name = names[home]
        allowed = {home} | {key for key, value in names.items() if value in BORDERS[home_name]}
        extra = area - allowed
        if extra:
            errors.append(f"nonborder {restaurant_id} {sorted(extra)}")
        if restaurant["price_band"] not in BANDS:
            errors.append("band " + restaurant_id)
        if not re.fullmatch(r"\d\.\d", restaurant["rating"]):
            errors.append("rating fmt " + restaurant["rating"])
        elif not 1.0 <= float(restaurant["rating"]) <= 5.0:
            errors.append("rating range " + restaurant_id)
        if not 1 <= len(cuisines[restaurant_id]) <= 2:
            errors.append(f"cuisines {restaurant_id}")
        if not restaurant["delivery_minutes"].isdigit() or int(restaurant["delivery_minutes"]) < 1:
            errors.append("delivery_minutes " + restaurant_id)
        if restaurant["free_delivery"] not in {"true", "false"}:
            errors.append("free_delivery " + restaurant_id)
        if restaurant["accepts_meal_voucher"] not in {"true", "false"}:
            errors.append("meal voucher " + restaurant_id)

    dishes_by_restaurant = collections.defaultdict(list)
    dish_by_id = {}
    for dish in dishes:
        dishes_by_restaurant[dish["restaurant_id"]].append(dish)
        dish_by_id[dish["dish_id"]] = dish
        if dish["cuisine"] not in cuisines[dish["restaurant_id"]]:
            errors.append(f"dish cuisine {dish['dish_id']}")
    for restaurant_id in range(1, 121):
        count = len(dishes_by_restaurant[str(restaurant_id)])
        if not 4 <= count <= 8:
            errors.append(f"dishes {restaurant_id} {count}")

    cpf_pattern = re.compile(r"\d{3}\.\d{3}\.\d{3}-\d{2}")
    phone_pattern = re.compile(r"11 9\d{4}-\d{4}")
    for consumer in consumers:
        if not cpf_pattern.fullmatch(consumer["cpf"]) or cpf_is_valid(consumer["cpf"]):
            errors.append("cpf " + consumer["consumer_id"])
        if not consumer["email"].endswith("@example.com"):
            errors.append("email " + consumer["consumer_id"])
        if not phone_pattern.fullmatch(consumer["phone"]):
            errors.append("phone " + consumer["consumer_id"])
        if consumer["habitual_district_id"] not in district_ids:
            errors.append("habitual " + consumer["consumer_id"])
        if consumer["session_district_id"] not in district_ids:
            errors.append("session " + consumer["consumer_id"])

    orders_by_id = {row["order_id"]: row for row in orders}
    orders_by_consumer = collections.Counter(row["consumer_id"] for row in orders)
    orders_by_restaurant = collections.Counter(row["restaurant_id"] for row in orders)
    if set(orders_by_consumer) != consumer_ids:
        errors.append("consumer order coverage")
    for consumer_id, count in orders_by_consumer.items():
        if not 8 <= count <= 15:
            errors.append(f"orders per consumer {consumer_id} {count}")
    for restaurant_id in ORDERING_RESTAURANTS:
        if orders_by_restaurant[str(restaurant_id)] < 1:
            errors.append(f"restaurant {restaurant_id} no orders")
    for restaurant_id in UNORDERED_RESTAURANTS:
        if orders_by_restaurant[str(restaurant_id)] != 0:
            errors.append(f"restaurant {restaurant_id} has orders")
    consumed_dishes = {item["dish_id"] for item in items}
    if not any(dish["dish_id"] not in consumed_dishes for dish in dishes):
        errors.append("every dish was consumed")

    covered = set()
    for hours in TURNOS.values():
        overlap = covered & hours
        if overlap:
            errors.append("turno overlap " + str(sorted(overlap)))
        covered |= hours
    if covered != set(range(24)):
        errors.append("turno hours " + str(sorted(set(range(24)) - covered)))

    start, end = date(2026, 1, 1), date(2026, 11, 16)
    consumers_by_id = {row["consumer_id"]: row for row in consumers}
    for order in orders:
        if not TIMESTAMP.fullmatch(order["ordered_at"]):
            errors.append("timestamp " + order["ordered_at"])
            continue
        moment = datetime.strptime(order["ordered_at"], "%Y-%m-%d %H:%M:%S")
        if not start <= moment.date() <= end:
            errors.append("date " + order["ordered_at"])
        if not any(moment.hour in hours for hours in TURNOS.values()):
            errors.append("turno " + order["ordered_at"])
        consumer = consumers_by_id[order["consumer_id"]]
        allowed = {consumer["habitual_district_id"], consumer["session_district_id"]}
        if order["delivery_district_id"] not in allowed:
            errors.append(f"delivery identity {order['order_id']}")
        if order["delivery_district_id"] not in service[order["restaurant_id"]]:
            errors.append(f"delivery service {order['order_id']}")

    items_by_order = collections.Counter()
    for item in items:
        order = orders_by_id.get(item["order_id"])
        dish = dish_by_id.get(item["dish_id"])
        if order is None or dish is None:
            errors.append("bad item fk " + item["order_item_id"])
            continue
        if dish["restaurant_id"] != order["restaurant_id"]:
            errors.append(f"item restaurant {item['order_item_id']}")
        if not 1 <= int(item["quantity"]) <= 3:
            errors.append("qty " + item["order_item_id"])
        price = float(item["unit_price"])
        low, high = BANDS[by_restaurant[order["restaurant_id"]]["price_band"]]
        if not low <= price <= high:
            errors.append(f"price {item['order_item_id']} {price}")
        note = item["consumer_note"]
        if note != "" and not (note.isdigit() and 1 <= int(note) <= 5):
            errors.append("note " + item["order_item_id"])
        items_by_order[item["order_id"]] += 1
    for order_id in orders_by_id:
        if not 1 <= items_by_order[order_id] <= 3:
            errors.append(f"items {order_id} {items_by_order[order_id]}")

    preferences_by_consumer = collections.Counter()
    for preference in preferences:
        if preference["cuisine"] not in CUISINES or preference["consumer_id"] not in consumer_ids:
            errors.append("preference " + preference["consumer_id"])
        preferences_by_consumer[preference["consumer_id"]] += 1
    for consumer_id in consumer_ids:
        if not 1 <= preferences_by_consumer[consumer_id] <= 3:
            errors.append(f"prefs {consumer_id} {preferences_by_consumer[consumer_id]}")

    for name in FILES:
        if name == "consumers.csv":
            continue
        header = next(csv.reader((DATA / name).open(encoding="utf-8")))
        if any(column in header for column in PII):
            errors.append("pii in " + name)

    relatos = load("relatos.csv")
    if any(column in next(csv.reader((DATA / "relatos.csv").open(encoding="utf-8"))) for column in ("consumer_id", "order_id", "full_name")):
        errors.append("relato has an author")
    name_parts = []
    for consumer in consumers:
        name_parts.extend(part for part in re.findall(r"[A-Za-zÀ-ÿ]+", consumer["full_name"]) if len(part) >= 3)
    name_pattern = re.compile(r"\b(?:" + "|".join(re.escape(part) for part in sorted(set(name_parts), key=str.lower)) + r")\b", re.IGNORECASE)
    cpf_in_text = re.compile(r"\d{3}\.?\d{3}\.?\d{3}-?\d{2}")
    email_in_text = re.compile(r"[\w.+-]+@[\w.-]+\.\w+")
    phone_in_text = re.compile(r"\b\d{2}\s?\d{4,5}-?\d{4}\b")
    street_in_text = re.compile(r"\b(?:rua|travessa|avenida|alameda)\b", re.IGNORECASE)
    counts = collections.Counter(row["restaurant_id"] for row in relatos)
    seen_ids = set()
    for row in relatos:
        if row["relato_id"] in seen_ids:
            errors.append("dup relato " + row["relato_id"])
        seen_ids.add(row["relato_id"])
        if row["restaurant_id"] not in restaurant_ids:
            errors.append("relato fk " + row["relato_id"])
        body = row["body"]
        if not body or len(body) > 280:
            errors.append("relato length " + row["relato_id"])
        if cpf_in_text.search(body) or email_in_text.search(body) or phone_in_text.search(body) or street_in_text.search(body) or name_pattern.search(body):
            errors.append("relato pii " + row["relato_id"])
    for restaurant_id in ORDERING_RESTAURANTS:
        if not 2 <= counts[str(restaurant_id)] <= 4:
            errors.append(f"relatos {restaurant_id} {counts[str(restaurant_id)]}")
    for restaurant_id in UNORDERED_RESTAURANTS:
        if counts[str(restaurant_id)] != 0:
            errors.append(f"relatos {restaurant_id} should be empty")

    for row in ingredients:
        if row["dish_id"] not in dish_by_id or not row["ingredient"].strip():
            errors.append("ingredient " + row["dish_id"])

    for row in destaques:
        if row["restaurant_id"] not in restaurant_ids:
            errors.append("destaque restaurant " + row["destaque_id"])
        elif row["district_id"] not in service[row["restaurant_id"]]:
            errors.append("destaque district " + row["destaque_id"])
        if not row["discount_percent"].isdigit() or not 1 <= int(row["discount_percent"]) <= 100:
            errors.append("discount " + row["destaque_id"])
        if row["turno"] not in {"", *TURNOS}:
            errors.append("destaque turno " + row["destaque_id"])

    for row in searches:
        if row["consumer_id"] not in consumer_ids or row["district_id"] not in district_ids:
            errors.append("search fk " + row["search_id"])
        if not row["keyword"].strip():
            errors.append("keyword " + row["search_id"])
        if row["turno"] not in TURNOS:
            errors.append("search turno " + row["search_id"])
        if not TIMESTAMP.fullmatch(row["searched_at"]):
            errors.append("searched_at " + row["search_id"])

    guide = (DATA / "csv-guide.txt").read_text(encoding="utf-8")
    relationships = (DATA / "relationships.txt").read_text(encoding="utf-8")
    if "20261116" not in relationships:
        errors.append("seed missing")
    generator = ROOT / "scripts" / "extend_session_feed.py"
    spec = importlib.util.spec_from_file_location("extend_session_feed", generator)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    if module.SEED != 20261116:
        errors.append("generator seed")
    large = ROOT / "scripts" / "generate_large_seed.py"
    large_spec = importlib.util.spec_from_file_location("generate_large_seed", large)
    large_module = importlib.util.module_from_spec(large_spec)
    large_spec.loader.exec_module(large_module)
    if large_module.SEED != 20261116:
        errors.append("large seed")
    for name in FILES:
        if name not in guide:
            errors.append("guide missing " + name)
    if "Borders used" not in relationships:
        errors.append("borders section missing")
    return errors


def test_dataset_matches_issue_contract():
    errors = contract_errors()
    assert errors == []


if __name__ == "__main__":
    found = contract_errors()
    print("errors", len(found))
    for error in found:
        print("-", error)
    raise SystemExit(1 if found else 0)
