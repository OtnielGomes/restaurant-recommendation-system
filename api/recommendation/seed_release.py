"""Load a release seed beside the served database, then switch names."""

import os
from collections.abc import Callable, Mapping
from urllib.parse import urlsplit, urlunsplit

import psycopg

from api.recommendation.store import load_seed

INCOMING = "seed_incoming"
RETIRED = "seed_retired"


def database_url_for(url: str, database: str) -> str:
    parts = urlsplit(url)
    return urlunsplit((parts.scheme, parts.netloc, f"/{database}", parts.query, parts.fragment))


def database_name(url: str) -> str:
    name = urlsplit(url).path.lstrip("/").split("/")[0]
    if not name:
        raise RuntimeError("DATABASE_URL has no database name")
    return name


def loads_seed_on_start(environ: Mapping[str, str] | None = None) -> bool:
    source = os.environ if environ is None else environ
    return source.get("LOAD_SEED_ON_START", "true").strip().lower() != "false"


def load_incoming_seed() -> None:
    """Copy the image seed into the incoming database. This does not call a model."""
    live = os.environ.get("DATABASE_URL", "")
    os.environ["OPENAI_API_KEY"] = ""
    os.environ["LANGSMITH_API_KEY"] = ""
    os.environ["DATABASE_URL"] = database_url_for(live, INCOMING)
    load_seed()


class PsycopgAdmin:
    def __init__(self, admin_url: str, *, served: str) -> None:
        self._admin_url = admin_url
        self._served = served

    def _connect(self) -> psycopg.Connection:
        connection = psycopg.connect(self._admin_url)
        connection.autocommit = True
        return connection

    def exists(self, name: str) -> bool:
        with self._connect() as connection:
            row = connection.execute(
                "SELECT 1 FROM pg_database WHERE datname = %s",
                (name,),
            ).fetchone()
        return row is not None

    def create(self, name: str) -> None:
        self._check(name)
        with self._connect() as connection:
            connection.execute(f"CREATE DATABASE {name}")

    def drop(self, name: str) -> None:
        self._check(name)
        if name == self._served:
            raise RuntimeError("refusing to drop the served database")
        self.terminate(name)
        with self._connect() as connection:
            connection.execute(f"DROP DATABASE IF EXISTS {name}")

    def rename(self, source: str, target: str) -> None:
        self._check(source)
        self._check(target)
        with self._connect() as connection:
            connection.execute(f"ALTER DATABASE {source} RENAME TO {target}")

    def terminate(self, name: str) -> None:
        self._check(name)
        with self._connect() as connection:
            connection.execute(
                """
                SELECT pg_terminate_backend(pid)
                FROM pg_stat_activity
                WHERE datname = %s AND pid <> pg_backend_pid()
                """,
                (name,),
            )

    def _check(self, name: str) -> None:
        if name not in {INCOMING, RETIRED, self._served}:
            raise RuntimeError(f"unexpected database name: {name}")


def switch_after_load(admin, load: Callable[[], None], *, live: str) -> None:
    """Keep serving `live` until `load` returns. A failed load drops only the incoming database."""
    if live in {INCOMING, RETIRED}:
        raise RuntimeError("served database name is reserved")
    if admin.exists(INCOMING):
        admin.drop(INCOMING)
    admin.create(INCOMING)
    try:
        load()
    except Exception:
        admin.drop(INCOMING)
        raise
    if not admin.exists(live):
        admin.rename(INCOMING, live)
        return
    admin.terminate(live)
    try:
        admin.rename(live, RETIRED)
        admin.rename(INCOMING, live)
    except Exception:
        if admin.exists(RETIRED) and not admin.exists(live):
            admin.rename(RETIRED, live)
        if admin.exists(INCOMING):
            admin.drop(INCOMING)
        raise
    admin.drop(RETIRED)


def main() -> None:
    live_url = os.environ.get("DATABASE_URL", "").strip()
    if not live_url:
        raise SystemExit("DATABASE_URL is not set")
    live = database_name(live_url)
    admin = PsycopgAdmin(database_url_for(live_url, "postgres"), served=live)
    switch_after_load(admin, load_incoming_seed, live=live)


if __name__ == "__main__":
    main()
