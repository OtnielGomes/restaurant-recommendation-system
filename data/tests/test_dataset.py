"""Contract checks for the fictional restaurant recommendation dataset."""

import collections
import csv
import re
from datetime import date
from pathlib import Path

DATA = Path(__file__).resolve().parents[1]
FILES = [
    "districts.csv",
    "consumers.csv",
    "restaurants.csv",
    "restaurant_districts.csv",
    "restaurant_cuisines.csv",
    "dishes.csv",
    "orders.csv",
    "order_items.csv",
    "preferences.csv",
    "relatos.csv",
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
CUISINES = {
    "brasileira",
    "japonesa",
    "italiana",
    "pizza",
    "lanches",
    "mexicana",
    "arabe",
    "saudavel",
}
BANDS = {"baixa": (15, 40), "media": (35, 80), "alta": (70, 150)}
PII = ("full_name", "cpf", "email", "phone", "street_address")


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
    orders = load("orders.csv")
    items = load("order_items.csv")
    preferences = load("preferences.csv")
    names = {row["district_id"]: row["name"] for row in districts}
    if [row["name"] for row in districts] != EXPECTED_DISTRICTS:
        errors.append("district names mismatch")
    if len(consumers) != 40:
        errors.append(f"consumers {len(consumers)}")
    if len(restaurants) != 30:
        errors.append(f"restaurants {len(restaurants)}")

    checks = [
        ("districts", districts, "district_id"),
        ("consumers", consumers, "consumer_id"),
        ("restaurants", restaurants, "restaurant_id"),
        ("dishes", dishes, "dish_id"),
        ("orders", orders, "order_id"),
        ("items", items, "order_item_id"),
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

    dishes_by_restaurant = collections.defaultdict(list)
    dish_by_id = {}
    for dish in dishes:
        dishes_by_restaurant[dish["restaurant_id"]].append(dish)
        dish_by_id[dish["dish_id"]] = dish
        if dish["cuisine"] not in cuisines[dish["restaurant_id"]]:
            errors.append(f"dish cuisine {dish['dish_id']}")
    for restaurant_id in range(1, 31):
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
    for restaurant_id in range(1, 27):
        if orders_by_restaurant[str(restaurant_id)] < 1:
            errors.append(f"restaurant {restaurant_id} no orders")
    for restaurant_id in range(27, 31):
        if orders_by_restaurant[str(restaurant_id)] != 0:
            errors.append(f"restaurant {restaurant_id} has orders")

    start, end = date(2026, 1, 1), date(2026, 11, 16)
    consumers_by_id = {row["consumer_id"]: row for row in consumers}
    for order in orders:
        year, month, day = map(int, order["ordered_at"].split("-"))
        if not start <= date(year, month, day) <= end:
            errors.append("date " + order["ordered_at"])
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
    for restaurant_id in range(1, 27):
        if not 2 <= counts[str(restaurant_id)] <= 4:
            errors.append(f"relatos {restaurant_id} {counts[str(restaurant_id)]}")
    for restaurant_id in range(27, 31):
        if counts[str(restaurant_id)] != 0:
            errors.append(f"relatos {restaurant_id} should be empty")

    guide = (DATA / "csv-guide.txt").read_text(encoding="utf-8")
    relationships = (DATA / "relationships.txt").read_text(encoding="utf-8")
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
