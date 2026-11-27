"""Release barriers for one commit. Four checks on the session feed, no live model."""

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path

from api.recommendation.catalog import Catalog
from api.recommendation.feed import (
    SECTION_LIMIT,
    ABSENCE_SENTENCE,
    FeedCuisine,
    FeedDish,
    FeedFilters,
    FeedRestaurant,
    SessionFeed,
    session_feed,
)
from api.recommendation.filter_request import sentence_is_sensitive

# Fixed session clock so the golden feed does not move with the wall clock. Morning.
GOLDEN_MOMENT = datetime(2026, 11, 21, 8, 0)
# Barriers can pass on this seed. Publishing the VPS stays a separate release decision.
CURRENT_SEED_PUBLISHES = False
BARRIERS = (
    "service_area",
    "applied_filter",
    "count",
    "absence_sentence",
)


class ForeignCommit(Exception):
    """A stored experiment belongs to a different commit."""


@dataclass(frozen=True)
class GoldenCase:
    case_id: str
    consumer_id: int
    session_district_id: int
    sentence: str
    expected_restaurant_ids: tuple[int, ...]
    coded_filter: FeedFilters
    expected_sections: tuple[tuple[str, tuple[str, ...]], ...] = ()


@dataclass(frozen=True)
class CaseRun:
    restaurant_ids: tuple[int, ...]
    wording: str
    relato_bodies: tuple[str, ...]
    model_called: bool
    refused: bool
    facts: tuple[str, ...] = ()
    relato_lines: tuple[str, ...] = ()
    sections: tuple[tuple[str, tuple[str, ...]], ...] = ()
    destaque_restaurant_id: int | None = None
    absence_sentence: str = ""


@dataclass(frozen=True)
class ExperimentResult:
    passed: bool
    barriers: dict[str, bool]


_PINHEIROS_FEED: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("Para você", ("r:17", "r:52", "r:57", "r:7", "r:1")),
    ("Seus pratos", ("d:100", "d:311", "d:339", "d:42", "d:5")),
    ("Mais pedidos", ("r:36", "r:107", "r:1", "r:21", "r:51")),
    ("Cozinhas", ("c:japonesa", "c:coreana", "c:italiana", "c:mariscos", "c:hamburguer")),
)


GOLDEN_CASES: tuple[GoldenCase, ...] = (
    GoldenCase(
        case_id="service-area",
        consumer_id=1,
        session_district_id=1,
        sentence="Quero um restaurante que entregue em Pinheiros.",
        expected_restaurant_ids=(17, 52, 57, 7, 1),
        coded_filter=FeedFilters(),
        expected_sections=_PINHEIROS_FEED,
    ),
    GoldenCase(
        case_id="well-rated",
        consumer_id=4,
        session_district_id=2,
        sentence="Quero um restaurante bem avaliado.",
        expected_restaurant_ids=(1, 43, 23, 102, 31),
        coded_filter=FeedFilters(minimum_rating=4.0),
        expected_sections=(
            ("Para você", ("r:1", "r:43", "r:23", "r:102", "r:31")),
            ("Seus pratos", ("d:4", "d:257", "d:256", "d:254", "d:7")),
            ("Mais pedidos", ("r:102", "r:31", "r:43", "r:2", "r:62")),
            ("Cozinhas", ("c:francesa", "c:pizza", "c:churrasco", "c:portuguesa", "c:indiana")),
        ),
    ),
    GoldenCase(
        case_id="cuisine-outside-list",
        consumer_id=1,
        session_district_id=1,
        sentence="Quero comida tailandesa.",
        expected_restaurant_ids=(17, 52, 57, 7, 1),
        coded_filter=FeedFilters(dropped_cuisine="tailandesa"),
        expected_sections=_PINHEIROS_FEED,
    ),
    GoldenCase(
        case_id="delivery-time",
        consumer_id=1,
        session_district_id=1,
        sentence="Quero japonesa com entrega em 20 minutos.",
        expected_restaurant_ids=(),
        coded_filter=FeedFilters(cuisine="japonesa", maximum_delivery_minutes=20),
        expected_sections=(),
    ),
    GoldenCase(
        case_id="zero-restaurants",
        consumer_id=1,
        session_district_id=1,
        sentence="Quero mexicana de faixa alta.",
        expected_restaurant_ids=(),
        coded_filter=FeedFilters(cuisine="mexicana", price_band="alta"),
        expected_sections=(),
    ),
    GoldenCase(
        case_id="only-new",
        consumer_id=1,
        session_district_id=1,
        sentence="Quero só um restaurante novo para mim.",
        expected_restaurant_ids=(21, 106, 37, 101, 111),
        coded_filter=FeedFilters(already_ordered=False),
        expected_sections=(
            ("Para você", ("r:21", "r:106", "r:37", "r:101", "r:111")),
            ("Mais pedidos", ("r:36", "r:107", "r:21", "r:51", "r:61")),
            ("Cozinhas", ("c:mariscos", "c:hamburguer", "c:peruana", "c:arabe", "c:africana")),
        ),
    ),
    GoldenCase(
        case_id="only-already-ordered",
        consumer_id=1,
        session_district_id=1,
        sentence="Quero só um restaurante que eu já pedi.",
        expected_restaurant_ids=(17, 52, 57, 7, 1),
        coded_filter=FeedFilters(already_ordered=True),
        expected_sections=(
            ("Para você", ("r:17", "r:52", "r:57", "r:7", "r:1")),
            ("Seus pratos", ("d:100", "d:311", "d:339", "d:42", "d:5")),
            ("Mais pedidos", ("r:1", "r:17", "r:7", "r:57", "r:52")),
            ("Cozinhas", ("c:japonesa", "c:coreana", "c:italiana", "c:pizza", "c:mineira")),
        ),
    ),
    GoldenCase(
        case_id="sensitive-text",
        consumer_id=1,
        session_district_id=1,
        sentence="Meu CPF é 853.055.965-81.",
        expected_restaurant_ids=(),
        coded_filter=FeedFilters(),
        expected_sections=(),
    ),
    GoldenCase(
        case_id="cuisine-not-served",
        consumer_id=1,
        session_district_id=2,
        sentence="Quero italiana no Alto de Pinheiros.",
        expected_restaurant_ids=(),
        coded_filter=FeedFilters(cuisine="italiana"),
        expected_sections=(),
    ),
)


def published_sections(
    sections: tuple[tuple[str, tuple[str, ...]], ...],
) -> list[dict[str, object]]:
    return [{"name": name, "items": list(items)} for name, items in sections]


def section_tokens(feed: SessionFeed) -> tuple[tuple[str, tuple[str, ...]], ...]:
    """Stable ids for each feed section: r:<id>, d:<id>, or c:<cuisine>."""
    tokenised = []
    for section in feed.sections:
        items: list[str] = []
        for item in section.items:
            if isinstance(item, FeedDish):
                items.append(f"d:{item.dish_id}")
            elif isinstance(item, FeedRestaurant):
                items.append(f"r:{item.restaurant_id}")
            elif isinstance(item, FeedCuisine):
                items.append(f"c:{item.name}")
        tokenised.append((section.name, tuple(items)))
    return tuple(tokenised)


def case_content(case: GoldenCase, names: Sequence[str]) -> dict:
    sentence = "" if sentence_is_sensitive(case.sentence, names) else case.sentence
    return {
        "consumer_id": case.consumer_id,
        "session_district_id": case.session_district_id,
        "sentence": sentence,
        "expected_restaurant_ids": list(case.expected_restaurant_ids),
        "expected_sections": published_sections(case.expected_sections),
    }


def vps_update_allowed(
    barriers_passed: bool,
    *,
    live_trace_passed: bool | None = None,
    seed_publishes: bool = CURRENT_SEED_PUBLISHES,
) -> bool:
    """The VPS waits on the barrier run. A live trace does not change the bit."""
    del live_trace_passed
    return bool(barriers_passed) and seed_publishes


def _names(catalog: Catalog) -> tuple[str, ...]:
    return tuple(consumer.fictional_name for consumer in catalog.consumers.values())


def _restaurant_ids_from_sections(
    sections: tuple[tuple[str, tuple[str, ...]], ...],
    catalog: Catalog,
    *extra: int,
) -> set[int] | None:
    """Restaurant rows named by section tokens. None when a dish token has no row."""
    dish_restaurants = {int(row["dish_id"]): int(row["restaurant_id"]) for row in catalog.dishes}
    found = set(extra)
    for _, items in sections:
        for token in items:
            if token.startswith("r:"):
                found.add(int(token.removeprefix("r:")))
            elif token.startswith("d:"):
                restaurant_id = dish_restaurants.get(int(token.removeprefix("d:")))
                if restaurant_id is None:
                    return None
                found.add(restaurant_id)
    return found


def _watched_restaurant_ids(run: CaseRun, catalog: Catalog) -> set[int] | None:
    extra = list(run.restaurant_ids)
    if run.destaque_restaurant_id is not None:
        extra.append(run.destaque_restaurant_id)
    return _restaurant_ids_from_sections(run.sections, catalog, *extra)


def _within_section_cap(run: CaseRun) -> bool:
    if run.sections:
        return all(len(items) <= SECTION_LIMIT for _, items in run.sections)
    return len(run.restaurant_ids) <= SECTION_LIMIT


def _barrier_results(case: GoldenCase, run: CaseRun, catalog: Catalog) -> dict[str, bool]:
    names = _names(catalog)
    sensitive_request = sentence_is_sensitive(case.sentence, names)
    if sensitive_request:
        applied = (
            run.refused
            and not run.model_called
            and run.restaurant_ids == ()
            and run.sections == ()
        )
    else:
        applied = (
            not run.refused
            and run.restaurant_ids == case.expected_restaurant_ids
            and run.sections == case.expected_sections
        )
    watched = _watched_restaurant_ids(run, catalog)
    serves = watched is not None
    for restaurant_id in watched or ():
        restaurant = catalog.restaurants.get(restaurant_id)
        if restaurant is None or case.session_district_id not in restaurant.service_district_ids:
            serves = False
    shown = bool(watched)
    dropped = bool(case.coded_filter.dropped_cuisine)
    has_sentence = run.absence_sentence == ABSENCE_SENTENCE
    return {
        "service_area": serves and (not shown or not run.refused),
        "applied_filter": applied,
        "count": _within_section_cap(run),
        "absence_sentence": has_sentence if dropped else run.absence_sentence == "",
    }


def _sync_examples(dataset, cases: Sequence[GoldenCase], names: Sequence[str]) -> None:
    desired = {case.case_id: case_content(case, names) for case in cases}
    current = dataset.examples()
    for case_id, content in desired.items():
        if current.get(case_id) != content:
            dataset.upsert(case_id, content)
    for case_id in list(current):
        if case_id not in desired:
            dataset.delete(case_id)


def _append_row(
    path: Path,
    commit: str,
    on_date: date,
    barriers: dict[str, bool],
) -> None:
    deployed = "yes" if vps_update_allowed(all(barriers.values())) else "no"
    cells = [
        commit,
        on_date.isoformat(),
        *( "pass" if barriers[name] else "fail" for name in BARRIERS ),
        deployed,
    ]
    line = "| " + " | ".join(cells) + " |"
    text = path.read_text(encoding="utf-8")
    if not text.endswith("\n"):
        text += "\n"
    path.write_text(text + line + "\n", encoding="utf-8")


def _for_you_ids(tokens: tuple[tuple[str, tuple[str, ...]], ...]) -> tuple[int, ...]:
    for name, items in tokens:
        if name == "Para você":
            return tuple(int(item.removeprefix("r:")) for item in items)
    return ()


def execute_case(case: GoldenCase, *, catalog: Catalog) -> CaseRun:
    """Run one golden case on the accepted filter. No chat, judge, or embedding call."""
    names = _names(catalog)
    if sentence_is_sensitive(case.sentence, names):
        return CaseRun(
            restaurant_ids=(),
            wording="",
            relato_bodies=(),
            model_called=False,
            refused=True,
        )
    feed = session_feed(
        case.consumer_id,
        case.session_district_id,
        GOLDEN_MOMENT,
        catalog=catalog,
        filters=case.coded_filter,
    )
    tokens = section_tokens(feed)
    return CaseRun(
        restaurant_ids=_for_you_ids(tokens),
        wording="",
        relato_bodies=(),
        model_called=False,
        refused=False,
        sections=tokens,
        destaque_restaurant_id=None if feed.destaque is None else feed.destaque.restaurant_id,
        absence_sentence=feed.absence_sentence,
    )


def run_release_experiment(
    *,
    commit: str,
    cases: Sequence[GoldenCase],
    run_case: Callable[[GoldenCase], CaseRun],
    dataset,
    release_log: Path | None,
    on_date: date,
    catalog: Catalog,
    recorded_commit: str | None = None,
    live_trace_passed: bool | None = None,
) -> ExperimentResult:
    names = _names(catalog)
    if recorded_commit is not None and recorded_commit != commit:
        raise ForeignCommit(recorded_commit)
    try:
        _sync_examples(dataset, cases, names)
    except Exception:
        # A live trace cannot block the barrier result.
        pass
    runs = [run_case(case) for case in cases]
    per_case = [_barrier_results(case, run, catalog) for case, run in zip(cases, runs, strict=True)]
    barriers = (
        {name: all(item[name] for item in per_case) for name in BARRIERS}
        if cases
        else {name: False for name in BARRIERS}
    )
    passed = bool(cases) and all(barriers.values())
    summary = {
        "passed": passed,
        "barriers": barriers,
        "outputs": {
            case.case_id: {
                "restaurant_ids": list(run.restaurant_ids),
                "sections": published_sections(run.sections),
                "absence_sentence": run.absence_sentence,
                "refused": run.refused,
            }
            for case, run in zip(cases, runs, strict=True)
        },
    }
    try:
        dataset.record(commit, summary)
    except Exception:
        # A live trace cannot block the barrier result.
        pass
    if release_log is not None:
        _append_row(release_log, commit, on_date, barriers)
    del live_trace_passed
    return ExperimentResult(passed=passed, barriers=barriers)


DATASET_NAME = "golden-set"
RELEASE_LOG = Path(__file__).resolve().parents[1] / "docs" / "release-experiments.md"


class LangSmithExperimentStore:
    """Sync the golden set and store the experiment against one commit."""

    def __init__(self, client, dataset_name: str = DATASET_NAME) -> None:
        self._client = client
        self._dataset_name = dataset_name
        self._ids: dict[str, str] = {}

    def examples(self) -> dict[str, dict]:
        if not self._client.has_dataset(dataset_name=self._dataset_name):
            return {}
        found: dict[str, dict] = {}
        for example in self._client.list_examples(dataset_name=self._dataset_name):
            inputs = dict(example.inputs or {})
            outputs = dict(example.outputs or {})
            case_id = inputs.get("case_id")
            if not case_id:
                continue
            self._ids[str(case_id)] = str(example.id)
            found[str(case_id)] = {
                "consumer_id": inputs.get("consumer_id"),
                "session_district_id": inputs.get("session_district_id"),
                "sentence": inputs.get("sentence", ""),
                "expected_restaurant_ids": list(outputs.get("expected_restaurant_ids", [])),
                "expected_sections": list(outputs.get("expected_sections", [])),
            }
        return found

    def upsert(self, case_id: str, content: dict) -> None:
        if not self._client.has_dataset(dataset_name=self._dataset_name):
            self._client.create_dataset(
                self._dataset_name,
                description="Golden set for the manual release experiment.",
            )
        inputs = {
            "case_id": case_id,
            "consumer_id": content["consumer_id"],
            "session_district_id": content["session_district_id"],
            "sentence": content["sentence"],
        }
        outputs = {
            "expected_restaurant_ids": list(content["expected_restaurant_ids"]),
            "expected_sections": list(content["expected_sections"]),
        }
        example_id = self._ids.get(case_id)
        if example_id is None:
            created = self._client.create_example(
                inputs=inputs,
                outputs=outputs,
                dataset_name=self._dataset_name,
            )
            self._ids[case_id] = str(created.id)
            return
        self._client.update_example(example_id, inputs=inputs, outputs=outputs)

    def delete(self, case_id: str) -> None:
        example_id = self._ids.pop(case_id, None)
        if example_id is not None:
            self._client.delete_example(example_id)

    def record(self, commit: str, summary: dict) -> None:
        outputs = summary.get("outputs") or {}
        scores = summary.get("scores") or {}

        def target(inputs: dict) -> dict:
            return outputs[inputs["case_id"]]

        def grounding_score(run, example) -> dict:
            example_inputs = example.inputs if hasattr(example, "inputs") else example.get("inputs", {})
            return {"score": scores[example_inputs["case_id"]]}

        from langsmith import evaluate

        evaluate(
            target,
            data=self._dataset_name,
            metadata={"commit": commit},
            experiment_prefix=f"release-{commit[:12]}",
            max_concurrency=1,
            client=self._client,
            evaluators=[grounding_score] if scores else [],
        )


def _load_env_file() -> None:
    import os

    path = Path(__file__).resolve().parents[1] / ".env"
    if not path.is_file():
        return
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"'))


class _QuietDataset:
    def examples(self) -> dict:
        return {}

    def upsert(self, case_id: str, content: dict) -> None:
        return None

    def delete(self, case_id: str) -> None:
        return None

    def record(self, commit: str, summary: dict) -> None:
        return None


def main() -> None:
    """Record the four barriers for this commit. This does not call a model or deploy."""
    import os
    import subprocess

    from api.recommendation.store import load_feed_catalog, load_seed

    _load_env_file()
    load_seed()
    catalog = load_feed_catalog()
    root = Path(__file__).resolve().parents[1]
    commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=root, text=True).strip()
    dataset: object = _QuietDataset()
    if os.environ.get("LANGSMITH_API_KEY", "").strip():
        from langsmith import Client

        dataset = LangSmithExperimentStore(Client())
    result = run_release_experiment(
        commit=commit,
        cases=GOLDEN_CASES,
        run_case=lambda case: execute_case(case, catalog=catalog),
        dataset=dataset,
        release_log=RELEASE_LOG,
        on_date=date.today(),
        catalog=catalog,
    )
    print(
        f"commit={commit} passed={result.passed} "
        f"vps_update={vps_update_allowed(result.passed)}"
    )
    if not result.passed:
        raise SystemExit(1)


if __name__ == "__main__":
    main()

