"""Postgres seed for tests that read the session feed from the database."""

import os

import pytest

os.environ.setdefault(
    "DATABASE_URL",
    "postgresql://restaurant:restaurant@localhost:5433/restaurant",
)


@pytest.fixture(scope="session", autouse=True)
def seeded_database():
    from api.recommendation.store import load_seed

    load_seed()
    load_seed()
