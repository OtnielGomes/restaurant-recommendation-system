"""The served database changes only after the incoming seed has loaded."""

import os

import pytest

from api.recommendation.seed_release import (
    INCOMING,
    RETIRED,
    loads_seed_on_start,
    switch_after_load,
)


class FakeAdmin:
    def __init__(self, *, live: str, live_exists: bool) -> None:
        self.live = live
        self.names = {live} if live_exists else set()
        self.calls: list[str] = []
        self.fail_on: str | None = None

    def exists(self, name: str) -> bool:
        return name in self.names

    def create(self, name: str) -> None:
        self.calls.append(f"create {name}")
        self.names.add(name)

    def drop(self, name: str) -> None:
        if name == self.live:
            raise RuntimeError("refusing to drop the served database")
        self.calls.append(f"drop {name}")
        self.names.discard(name)

    def rename(self, source: str, target: str) -> None:
        label = f"rename {source} {target}"
        self.calls.append(label)
        if self.fail_on == label:
            raise RuntimeError("rename failed")
        self.names.discard(source)
        self.names.add(target)

    def terminate(self, name: str) -> None:
        self.calls.append(f"terminate {name}")


def test_a_failed_load_keeps_the_served_database():
    admin = FakeAdmin(live="restaurant", live_exists=True)

    def boom() -> None:
        raise RuntimeError("load failed")

    with pytest.raises(RuntimeError, match="load failed"):
        switch_after_load(admin, boom, live="restaurant")

    assert admin.exists("restaurant")
    assert not admin.exists(INCOMING)
    assert not any(call.startswith("rename") or call.startswith("terminate") for call in admin.calls)


def test_a_finished_load_switches_the_served_database():
    admin = FakeAdmin(live="restaurant", live_exists=True)
    order: list[str] = []

    def load() -> None:
        assert admin.calls == ["create seed_incoming"]
        assert admin.exists("restaurant")
        order.append("load")

    switch_after_load(admin, load, live="restaurant")

    assert order == ["load"]
    assert admin.calls == [
        "create seed_incoming",
        "terminate restaurant",
        "rename restaurant seed_retired",
        "rename seed_incoming restaurant",
        "drop seed_retired",
    ]
    assert admin.exists("restaurant")
    assert not admin.exists(INCOMING)
    assert not admin.exists(RETIRED)


def test_a_failed_switch_restores_the_served_database():
    admin = FakeAdmin(live="restaurant", live_exists=True)
    admin.fail_on = "rename seed_incoming restaurant"

    switch_raised = False
    try:
        switch_after_load(admin, lambda: None, live="restaurant")
    except RuntimeError:
        switch_raised = True

    assert switch_raised
    assert admin.exists("restaurant")
    assert not admin.exists(INCOMING)


def test_startup_loads_the_seed_only_when_asked():
    assert loads_seed_on_start({}) is True
    assert loads_seed_on_start({"LOAD_SEED_ON_START": "false"}) is False
    assert loads_seed_on_start({"LOAD_SEED_ON_START": "true"}) is True


def test_the_release_load_clears_the_model_key(monkeypatch):
    seen: dict[str, str] = {}

    def fake_load() -> None:
        seen["key"] = os.environ.get("OPENAI_API_KEY", "missing")
        seen["url"] = os.environ.get("DATABASE_URL", "")

    monkeypatch.setattr("api.recommendation.seed_release.load_seed", fake_load)
    monkeypatch.setenv(
        "DATABASE_URL",
        "postgresql://restaurant:restaurant@db:5432/restaurant",
    )
    monkeypatch.setenv("OPENAI_API_KEY", "sk-live")

    from api.recommendation.seed_release import load_incoming_seed

    load_incoming_seed()

    assert seen["key"] == ""
    assert seen["url"].endswith("/seed_incoming")
