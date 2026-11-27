"""Load each CSV into its own table and read the session feed from that database."""

import csv
import os
from datetime import datetime
from pathlib import Path

import psycopg
from psycopg.rows import dict_row

from api.recommendation.catalog import (
    DATA,
    Catalog,
    Consumer,
    ConsumptionFact,
    Destaque,
    Restaurant,
    Search,
)

_TIMESTAMP = "%Y-%m-%d %H:%M:%S"
FACT_COLUMNS = (
    "order_item_id",
    "order_id",
    "consumer_id",
    "restaurant_id",
    "dish_id",
    "delivery_district_id",
    "ordered_at",
    "quantity",
    "unit_price",
    "consumer_note",
)
VECTOR_WIDTH = 16
VECTORS_FILE = "catalog_vectors.csv"

_SCHEMA = (
    "DROP EXTENSION IF EXISTS vector CASCADE",
    "DROP SCHEMA IF EXISTS public CASCADE",
    "CREATE SCHEMA public",
    "CREATE EXTENSION vector",
    """
    CREATE TABLE districts (
        district_id INTEGER PRIMARY KEY,
        name TEXT NOT NULL UNIQUE
    )
    """,
    """
    CREATE TABLE consumers (
        consumer_id INTEGER PRIMARY KEY,
        full_name TEXT NOT NULL,
        cpf TEXT NOT NULL,
        email TEXT NOT NULL,
        phone TEXT NOT NULL,
        street_address TEXT NOT NULL,
        habitual_district_id INTEGER NOT NULL REFERENCES districts (district_id),
        session_district_id INTEGER NOT NULL REFERENCES districts (district_id)
    )
    """,
    """
    CREATE TABLE restaurants (
        restaurant_id INTEGER PRIMARY KEY,
        name TEXT NOT NULL,
        price_band TEXT NOT NULL CHECK (price_band IN ('baixa', 'media', 'alta')),
        rating NUMERIC(2, 1) NOT NULL CHECK (rating >= 1.0 AND rating <= 5.0),
        district_id INTEGER NOT NULL REFERENCES districts (district_id),
        delivery_minutes INTEGER NOT NULL CHECK (delivery_minutes > 0),
        free_delivery BOOLEAN NOT NULL,
        accepts_meal_voucher BOOLEAN NOT NULL
    )
    """,
    """
    CREATE TABLE restaurant_districts (
        restaurant_id INTEGER NOT NULL REFERENCES restaurants (restaurant_id),
        district_id INTEGER NOT NULL REFERENCES districts (district_id),
        PRIMARY KEY (restaurant_id, district_id)
    )
    """,
    """
    CREATE TABLE cuisines (
        name TEXT PRIMARY KEY
    )
    """,
    """
    CREATE TABLE restaurant_cuisines (
        restaurant_id INTEGER NOT NULL REFERENCES restaurants (restaurant_id),
        cuisine TEXT NOT NULL REFERENCES cuisines (name),
        PRIMARY KEY (restaurant_id, cuisine)
    )
    """,
    """
    CREATE TABLE dishes (
        dish_id INTEGER PRIMARY KEY,
        restaurant_id INTEGER NOT NULL REFERENCES restaurants (restaurant_id),
        name TEXT NOT NULL,
        cuisine TEXT NOT NULL REFERENCES cuisines (name)
    )
    """,
    """
    CREATE TABLE dish_ingredients (
        dish_id INTEGER NOT NULL REFERENCES dishes (dish_id),
        ingredient TEXT NOT NULL,
        PRIMARY KEY (dish_id, ingredient)
    )
    """,
    """
    CREATE TABLE orders (
        order_id INTEGER PRIMARY KEY,
        consumer_id INTEGER NOT NULL REFERENCES consumers (consumer_id),
        restaurant_id INTEGER NOT NULL REFERENCES restaurants (restaurant_id),
        ordered_at TIMESTAMP NOT NULL,
        delivery_district_id INTEGER NOT NULL REFERENCES districts (district_id)
    )
    """,
    """
    CREATE TABLE order_items (
        order_item_id INTEGER PRIMARY KEY,
        order_id INTEGER NOT NULL REFERENCES orders (order_id),
        dish_id INTEGER NOT NULL REFERENCES dishes (dish_id),
        quantity INTEGER NOT NULL CHECK (quantity BETWEEN 1 AND 3),
        unit_price NUMERIC(6, 2) NOT NULL,
        consumer_note INTEGER CHECK (consumer_note IS NULL OR consumer_note BETWEEN 1 AND 5)
    )
    """,
    """
    CREATE TABLE preferences (
        consumer_id INTEGER NOT NULL REFERENCES consumers (consumer_id),
        cuisine TEXT NOT NULL REFERENCES cuisines (name),
        PRIMARY KEY (consumer_id, cuisine)
    )
    """,
    """
    CREATE TABLE relatos (
        relato_id INTEGER PRIMARY KEY,
        restaurant_id INTEGER NOT NULL REFERENCES restaurants (restaurant_id),
        body TEXT NOT NULL CHECK (char_length(body) <= 280)
    )
    """,
    """
    CREATE TABLE destaques (
        destaque_id INTEGER PRIMARY KEY,
        restaurant_id INTEGER NOT NULL REFERENCES restaurants (restaurant_id),
        district_id INTEGER NOT NULL REFERENCES districts (district_id),
        discount_percent INTEGER NOT NULL CHECK (discount_percent BETWEEN 1 AND 100),
        turno TEXT CHECK (turno IS NULL OR turno IN ('manha', 'almoco', 'tarde', 'jantar')),
        UNIQUE (restaurant_id, district_id, turno)
    )
    """,
    """
    CREATE TABLE searches (
        search_id INTEGER PRIMARY KEY,
        consumer_id INTEGER NOT NULL REFERENCES consumers (consumer_id),
        district_id INTEGER NOT NULL REFERENCES districts (district_id),
        keyword TEXT NOT NULL,
        turno TEXT NOT NULL CHECK (turno IN ('manha', 'almoco', 'tarde', 'jantar')),
        searched_at TIMESTAMP NOT NULL
    )
    """,
    """
    CREATE TABLE catalog_vectors (
        vector_id INTEGER PRIMARY KEY,
        kind TEXT NOT NULL CHECK (kind IN ('restaurant', 'dish', 'cuisine', 'ingredient')),
        restaurant_id INTEGER REFERENCES restaurants (restaurant_id),
        dish_id INTEGER REFERENCES dishes (dish_id),
        label TEXT NOT NULL,
        embedding vector(16) NOT NULL
    )
    """,
    """
    CREATE INDEX catalog_vectors_embedding_hnsw
    ON catalog_vectors USING hnsw (embedding vector_cosine_ops)
    """,
    """
    CREATE TABLE consumption_facts (
        order_item_id INTEGER PRIMARY KEY REFERENCES order_items (order_item_id),
        order_id INTEGER NOT NULL REFERENCES orders (order_id),
        consumer_id INTEGER NOT NULL REFERENCES consumers (consumer_id),
        restaurant_id INTEGER NOT NULL REFERENCES restaurants (restaurant_id),
        dish_id INTEGER NOT NULL REFERENCES dishes (dish_id),
        delivery_district_id INTEGER NOT NULL REFERENCES districts (district_id),
        ordered_at TIMESTAMP NOT NULL,
        quantity INTEGER NOT NULL,
        unit_price NUMERIC(6, 2) NOT NULL,
        consumer_note INTEGER CHECK (consumer_note IS NULL OR consumer_note BETWEEN 1 AND 5)
    )
    """,
    """
    CREATE FUNCTION enforce_dish_cuisine() RETURNS trigger AS $$
    BEGIN
        IF NOT EXISTS (
            SELECT 1 FROM restaurant_cuisines
            WHERE restaurant_id = NEW.restaurant_id AND cuisine = NEW.cuisine
        ) THEN
            RAISE EXCEPTION 'dish cuisine is not one of the restaurant cuisines';
        END IF;
        RETURN NEW;
    END $$ LANGUAGE plpgsql
    """,
    """
    CREATE TRIGGER dishes_match_restaurant_cuisine
    BEFORE INSERT OR UPDATE ON dishes
    FOR EACH ROW EXECUTE FUNCTION enforce_dish_cuisine()
    """,
    """
    CREATE FUNCTION enforce_order_service_area() RETURNS trigger AS $$
    BEGIN
        IF NOT EXISTS (
            SELECT 1 FROM restaurant_districts
            WHERE restaurant_id = NEW.restaurant_id AND district_id = NEW.delivery_district_id
        ) THEN
            RAISE EXCEPTION 'delivery district is outside the service area';
        END IF;
        RETURN NEW;
    END $$ LANGUAGE plpgsql
    """,
    """
    CREATE TRIGGER orders_stay_inside_service_area
    BEFORE INSERT OR UPDATE ON orders
    FOR EACH ROW EXECUTE FUNCTION enforce_order_service_area()
    """,
)


def database_url() -> str:
    url = os.environ.get("DATABASE_URL", "").strip()
    if not url:
        raise RuntimeError("DATABASE_URL is not set")
    return url


def connect() -> psycopg.Connection:
    return psycopg.connect(database_url())


def load_seed(data_dir: Path = DATA) -> None:
    """Replace the database with the CSV seed and rebuild the consumption fact."""
    with connect() as conn:
        for statement in _SCHEMA:
            conn.execute(statement)
        _insert_csv_tables(conn, data_dir)
        _insert_vectors(conn, data_dir)
        _rebuild_facts(conn)
        conn.commit()


def load_consumers() -> list[dict]:
    """Picker rows. Reads the name the page shows and no other identity column."""
    with connect() as conn:
        conn.row_factory = dict_row
        return list(
            conn.execute(
                """
                SELECT consumer_id, full_name, session_district_id
                FROM consumers
                ORDER BY consumer_id
                """
            ).fetchall()
        )


def load_cuisines() -> list[str]:
    """Cuisine names stored in the catalog. The page does not keep a second list."""
    with connect() as conn:
        return [row[0] for row in conn.execute("SELECT name FROM cuisines ORDER BY name").fetchall()]


def load_districts() -> list[dict]:
    with connect() as conn:
        conn.row_factory = dict_row
        return list(
            conn.execute(
                "SELECT district_id, name FROM districts ORDER BY district_id"
            ).fetchall()
        )


def load_feed_catalog() -> Catalog:
    """Catalog rows the feed ranks. The fact read does not select consumer identity columns."""
    with connect() as conn:
        conn.row_factory = dict_row
        return _read_feed_catalog(conn)


def _rows(data_dir: Path, name: str) -> list[dict[str, str]]:
    with (data_dir / name).open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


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


def _timestamp(value: str) -> datetime:
    return datetime.strptime(value, _TIMESTAMP)


def _cuisine_names(data_dir: Path) -> list[str]:
    names: set[str] = set()
    for filename in ("restaurant_cuisines.csv", "dishes.csv", "preferences.csv"):
        for row in _rows(data_dir, filename):
            name = row["cuisine"].strip()
            if name:
                names.add(name)
    return sorted(names)


def _insert_csv_tables(conn: psycopg.Connection, data_dir: Path) -> None:
    _insert(
        conn,
        "INSERT INTO districts (district_id, name) VALUES (%s, %s)",
        [(int(row["district_id"]), row["name"]) for row in _rows(data_dir, "districts.csv")],
    )
    _insert(
        conn,
        """
        INSERT INTO consumers (
            consumer_id, full_name, cpf, email, phone, street_address,
            habitual_district_id, session_district_id
        ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
        """,
        [
            (
                int(row["consumer_id"]),
                row["full_name"],
                row["cpf"],
                row["email"],
                row["phone"],
                row["street_address"],
                int(row["habitual_district_id"]),
                int(row["session_district_id"]),
            )
            for row in _rows(data_dir, "consumers.csv")
        ],
    )
    _insert(
        conn,
        """
        INSERT INTO restaurants (
            restaurant_id, name, price_band, rating, district_id, delivery_minutes,
            free_delivery, accepts_meal_voucher
        ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
        """,
        [
            (
                int(row["restaurant_id"]),
                row["name"],
                row["price_band"],
                float(row["rating"]),
                int(row["district_id"]),
                int(row["delivery_minutes"]),
                _flag(row["free_delivery"]),
                _flag(row["accepts_meal_voucher"]),
            )
            for row in _rows(data_dir, "restaurants.csv")
        ],
    )
    _insert(
        conn,
        "INSERT INTO restaurant_districts (restaurant_id, district_id) VALUES (%s, %s)",
        [
            (int(row["restaurant_id"]), int(row["district_id"]))
            for row in _rows(data_dir, "restaurant_districts.csv")
        ],
    )
    _insert(
        conn,
        "INSERT INTO cuisines (name) VALUES (%s)",
        [(name,) for name in _cuisine_names(data_dir)],
    )
    _insert(
        conn,
        "INSERT INTO restaurant_cuisines (restaurant_id, cuisine) VALUES (%s, %s)",
        [(int(row["restaurant_id"]), row["cuisine"]) for row in _rows(data_dir, "restaurant_cuisines.csv")],
    )
    _insert(
        conn,
        "INSERT INTO dishes (dish_id, restaurant_id, name, cuisine) VALUES (%s, %s, %s, %s)",
        [
            (int(row["dish_id"]), int(row["restaurant_id"]), row["name"], row["cuisine"])
            for row in _rows(data_dir, "dishes.csv")
        ],
    )
    _insert(
        conn,
        "INSERT INTO dish_ingredients (dish_id, ingredient) VALUES (%s, %s)",
        [(int(row["dish_id"]), row["ingredient"]) for row in _rows(data_dir, "dish_ingredients.csv")],
    )
    _insert(
        conn,
        """
        INSERT INTO orders (order_id, consumer_id, restaurant_id, ordered_at, delivery_district_id)
        VALUES (%s, %s, %s, %s, %s)
        """,
        [
            (
                int(row["order_id"]),
                int(row["consumer_id"]),
                int(row["restaurant_id"]),
                _timestamp(row["ordered_at"]),
                int(row["delivery_district_id"]),
            )
            for row in _rows(data_dir, "orders.csv")
        ],
    )
    _insert(
        conn,
        """
        INSERT INTO order_items (order_item_id, order_id, dish_id, quantity, unit_price, consumer_note)
        VALUES (%s, %s, %s, %s, %s, %s)
        """,
        [
            (
                int(row["order_item_id"]),
                int(row["order_id"]),
                int(row["dish_id"]),
                int(row["quantity"]),
                float(row["unit_price"]),
                _optional_int(row["consumer_note"]),
            )
            for row in _rows(data_dir, "order_items.csv")
        ],
    )
    _insert(
        conn,
        "INSERT INTO preferences (consumer_id, cuisine) VALUES (%s, %s)",
        [(int(row["consumer_id"]), row["cuisine"]) for row in _rows(data_dir, "preferences.csv")],
    )
    _insert(
        conn,
        "INSERT INTO relatos (relato_id, restaurant_id, body) VALUES (%s, %s, %s)",
        [
            (int(row["relato_id"]), int(row["restaurant_id"]), row["body"])
            for row in _rows(data_dir, "relatos.csv")
        ],
    )
    _insert(
        conn,
        """
        INSERT INTO destaques (destaque_id, restaurant_id, district_id, discount_percent, turno)
        VALUES (%s, %s, %s, %s, %s)
        """,
        [
            (
                int(row["destaque_id"]),
                int(row["restaurant_id"]),
                int(row["district_id"]),
                int(row["discount_percent"]),
                _optional_text(row["turno"]),
            )
            for row in _rows(data_dir, "destaques.csv")
        ],
    )
    _insert(
        conn,
        """
        INSERT INTO searches (search_id, consumer_id, district_id, keyword, turno, searched_at)
        VALUES (%s, %s, %s, %s, %s, %s)
        """,
        [
            (
                int(row["search_id"]),
                int(row["consumer_id"]),
                int(row["district_id"]),
                row["keyword"],
                row["turno"],
                _timestamp(row["searched_at"]),
            )
            for row in _rows(data_dir, "searches.csv")
        ],
    )


def _insert(conn: psycopg.Connection, statement: str, rows: list[tuple]) -> None:
    with conn.cursor() as cur:
        cur.executemany(statement, rows)


def recall_neighbors(
    district_id: int,
    query_vector: tuple[float, ...],
    cosine_floor: float,
    neighbor_cap: int,
) -> tuple[dict, ...]:
    """Neighbors in the service area, at or above the floor, inside the cap."""
    if len(query_vector) != VECTOR_WIDTH:
        return ()
    literal = "[" + ",".join(str(value) for value in query_vector) + "]"
    max_distance = 1 - cosine_floor + 1e-6
    with connect() as conn:
        conn.row_factory = dict_row
        rows = conn.execute(
            """
            WITH scored AS (
                SELECT
                    vector_id,
                    kind,
                    restaurant_id,
                    dish_id,
                    label,
                    embedding <=> %s::vector AS distance
                FROM catalog_vectors
            ),
            eligible AS (
                SELECT
                    s.vector_id,
                    s.kind,
                    s.dish_id,
                    s.label,
                    s.distance,
                    CASE
                        WHEN s.kind = 'cuisine' THEN rc.restaurant_id
                        ELSE s.restaurant_id
                    END AS serving_restaurant_id
                FROM scored s
                LEFT JOIN restaurant_cuisines rc
                    ON s.kind = 'cuisine' AND rc.cuisine = s.label
                JOIN restaurant_districts rd
                    ON rd.restaurant_id = CASE
                        WHEN s.kind = 'cuisine' THEN rc.restaurant_id
                        ELSE s.restaurant_id
                    END
                    AND rd.district_id = %s
                WHERE s.distance <= %s
            ),
            picked AS (
                SELECT vector_id
                FROM (
                    SELECT DISTINCT ON (vector_id) vector_id, distance
                    FROM eligible
                    ORDER BY vector_id, distance
                ) unique_vectors
                ORDER BY distance
                LIMIT %s
            )
            SELECT kind, restaurant_id, dish_id, label
            FROM (
                SELECT DISTINCT ON (e.serving_restaurant_id)
                    e.kind,
                    e.serving_restaurant_id AS restaurant_id,
                    e.dish_id,
                    e.label,
                    e.distance
                FROM eligible e
                JOIN picked p ON p.vector_id = e.vector_id
                ORDER BY e.serving_restaurant_id, e.distance
            ) neighbors
            ORDER BY distance, restaurant_id
            LIMIT %s
            """,
            (literal, district_id, max_distance, neighbor_cap, neighbor_cap),
        ).fetchall()
    return tuple(rows)


def _insert_vectors(conn: psycopg.Connection, data_dir: Path) -> None:
    """Copy seed vectors. This load does not call the embedding model."""
    path = data_dir / VECTORS_FILE
    if not path.is_file():
        raise FileNotFoundError(path)
    rows = []
    for row in _rows(data_dir, VECTORS_FILE):
        values = [float(row[f"d{index}"]) for index in range(VECTOR_WIDTH)]
        literal = "[" + ",".join(str(value) for value in values) + "]"
        rows.append(
            (
                int(row["vector_id"]),
                row["kind"],
                _optional_int(row["restaurant_id"]),
                _optional_int(row["dish_id"]),
                row["label"],
                literal,
            )
        )
    _insert(
        conn,
        """
        INSERT INTO catalog_vectors (vector_id, kind, restaurant_id, dish_id, label, embedding)
        VALUES (%s, %s, %s, %s, %s, %s::vector)
        """,
        rows,
    )


def _rebuild_facts(conn: psycopg.Connection) -> None:
    columns = ", ".join(FACT_COLUMNS)
    conn.execute(
        f"""
        INSERT INTO consumption_facts ({columns})
        SELECT
            oi.order_item_id,
            o.order_id,
            o.consumer_id,
            o.restaurant_id,
            oi.dish_id,
            o.delivery_district_id,
            o.ordered_at,
            oi.quantity,
            oi.unit_price,
            oi.consumer_note
        FROM order_items oi
        JOIN orders o ON o.order_id = oi.order_id
        """
    )
    item_count = conn.execute("SELECT count(*) FROM order_items").fetchone()[0]
    fact_count = conn.execute("SELECT count(*) FROM consumption_facts").fetchone()[0]
    if item_count != fact_count:
        raise RuntimeError("consumption fact must hold one row per consumed item")


def _read_feed_catalog(conn: psycopg.Connection) -> Catalog:
    facts = tuple(_fact(row) for row in conn.execute(_fact_select()).fetchall())
    ordered: dict[int, set[int]] = {}
    for fact in facts:
        ordered.setdefault(fact.consumer_id, set()).add(fact.restaurant_id)
    preferences: dict[int, set[str]] = {}
    for row in conn.execute("SELECT consumer_id, cuisine FROM preferences").fetchall():
        preferences.setdefault(row["consumer_id"], set()).add(row["cuisine"])
    consumers = {
        row["consumer_id"]: Consumer(
            consumer_id=row["consumer_id"],
            fictional_name="",
            session_district_id=row["session_district_id"],
            preferences=frozenset(preferences.get(row["consumer_id"], set())),
            ordered_restaurant_ids=frozenset(ordered.get(row["consumer_id"], set())),
        )
        for row in conn.execute("SELECT consumer_id, session_district_id FROM consumers").fetchall()
    }
    cuisines: dict[int, set[str]] = {}
    for row in conn.execute("SELECT restaurant_id, cuisine FROM restaurant_cuisines").fetchall():
        cuisines.setdefault(row["restaurant_id"], set()).add(row["cuisine"])
    service: dict[int, set[int]] = {}
    for row in conn.execute("SELECT restaurant_id, district_id FROM restaurant_districts").fetchall():
        service.setdefault(row["restaurant_id"], set()).add(row["district_id"])
    restaurants = {
        row["restaurant_id"]: Restaurant(
            restaurant_id=row["restaurant_id"],
            name=row["name"],
            price_band=row["price_band"],
            rating=float(row["rating"]),
            district_id=row["district_id"],
            delivery_minutes=row["delivery_minutes"],
            free_delivery=row["free_delivery"],
            accepts_meal_voucher=row["accepts_meal_voucher"],
            cuisines=frozenset(cuisines.get(row["restaurant_id"], set())),
            service_district_ids=frozenset(service.get(row["restaurant_id"], set())),
        )
        for row in conn.execute(
            """
            SELECT restaurant_id, name, price_band, rating, district_id, delivery_minutes,
                   free_delivery, accepts_meal_voucher
            FROM restaurants
            """
        ).fetchall()
    }
    dishes = tuple(
        {
            "dish_id": str(row["dish_id"]),
            "restaurant_id": str(row["restaurant_id"]),
            "name": row["name"],
            "cuisine": row["cuisine"],
        }
        for row in conn.execute("SELECT dish_id, restaurant_id, name, cuisine FROM dishes").fetchall()
    )
    ingredients: dict[int, set[str]] = {}
    for row in conn.execute("SELECT dish_id, ingredient FROM dish_ingredients").fetchall():
        ingredients.setdefault(row["dish_id"], set()).add(row["ingredient"])
    searches = {
        row["search_id"]: Search(
            search_id=row["search_id"],
            consumer_id=row["consumer_id"],
            district_id=row["district_id"],
            keyword=row["keyword"],
            turno=row["turno"],
            searched_at=row["searched_at"],
        )
        for row in conn.execute(
            """
            SELECT search_id, consumer_id, district_id, keyword, turno, searched_at
            FROM searches
            """
        ).fetchall()
    }
    destaques = {
        row["destaque_id"]: Destaque(
            destaque_id=row["destaque_id"],
            restaurant_id=row["restaurant_id"],
            district_id=row["district_id"],
            discount_percent=row["discount_percent"],
            turno=row["turno"],
        )
        for row in conn.execute(
            """
            SELECT destaque_id, restaurant_id, district_id, discount_percent, turno
            FROM destaques
            """
        ).fetchall()
    }
    districts = {
        row["district_id"]: row["name"]
        for row in conn.execute("SELECT district_id, name FROM districts").fetchall()
    }
    return Catalog(
        consumers=consumers,
        restaurants=restaurants,
        districts=districts,
        dishes=dishes,
        orders={},
        order_items={},
        ingredients_by_dish={dish_id: frozenset(names) for dish_id, names in ingredients.items()},
        searches=searches,
        destaques=destaques,
        facts=facts,
    )


def _fact_select() -> str:
    return f"SELECT {', '.join(FACT_COLUMNS)} FROM consumption_facts"


def _fact(row: dict) -> ConsumptionFact:
    return ConsumptionFact(
        order_item_id=row["order_item_id"],
        order_id=row["order_id"],
        consumer_id=row["consumer_id"],
        restaurant_id=row["restaurant_id"],
        dish_id=row["dish_id"],
        delivery_district_id=row["delivery_district_id"],
        ordered_at=row["ordered_at"],
        quantity=row["quantity"],
        unit_price=float(row["unit_price"]),
        consumer_note=row["consumer_note"],
    )
