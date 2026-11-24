"""Manual LangSmith experiment. One commit, five barriers, then the grounding score."""

import re
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path

from api.recommendation.catalog import Catalog
from api.recommendation.feed import (
    SECTION_LIMIT,
    FeedCuisine,
    FeedDish,
    FeedFilters,
    FeedRestaurant,
    SessionFeed,
    session_feed,
)
from api.recommendation.filter_request import (
    CUISINES,
    NOT_IN_DATA,
    interpret_request,
    sentence_is_sensitive,
)
from api.recommendation.recommend import RecommendedRestaurant
from api.recommendation.relatos import rank_relatos, wording_for

MINIMUM_MEAN = 0.90
# Fixed session clock so the golden feed does not move with the wall clock. Morning.
GOLDEN_MOMENT = datetime(2026, 11, 21, 8, 0)
BARRIERS = (
    "service_area",
    "applied_filter",
    "count",
    "citations",
    "sensitive_wording",
)
_QUOTE = re.compile(r"«(.*?)»")
_RATING_CITE = re.compile(r"(?:^|(?<=[.»] ))([^,]+), nota média")
_MINUTES = re.compile(r"(\d+)\s*minutos", re.IGNORECASE)
_DELIVERY_NOTE = NOT_IN_DATA["delivery_time"]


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


@dataclass(frozen=True)
class ExperimentResult:
    passed: bool
    barriers: dict[str, bool]
    grounding: float | None


_PINHEIROS_FEED: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("Para você", ("r:16", "r:2", "r:23", "r:3", "r:13")),
    ("Seus pratos", ("d:99", "d:9", "d:137", "d:76", "d:21")),
    ("Mais pedidos", ("r:1", "r:23", "r:12", "r:22", "r:11")),
    ("Cozinhas", ("c:brasileira", "c:mexicana", "c:saudavel", "c:pizza", "c:arabe")),
)


GOLDEN_CASES: tuple[GoldenCase, ...] = (
    GoldenCase(
        case_id="service-area",
        consumer_id=1,
        session_district_id=1,
        sentence="Quero um restaurante que entregue em Pinheiros.",
        expected_restaurant_ids=(16, 2, 23, 3, 13),
        coded_filter=FeedFilters(),
        expected_sections=_PINHEIROS_FEED,
    ),
    GoldenCase(
        case_id="well-rated",
        consumer_id=4,
        session_district_id=2,
        sentence="Quero um restaurante bem avaliado.",
        expected_restaurant_ids=(23, 12, 2, 22),
        coded_filter=FeedFilters(minimum_rating=4.0),
        expected_sections=(
            ("Para você", ("r:23", "r:12", "r:2", "r:22")),
            ("Seus pratos", ("d:138", "d:71", "d:140", "d:12", "d:70")),
            ("Mais pedidos", ("r:22", "r:12", "r:23", "r:2")),
            ("Cozinhas", ("c:mexicana", "c:arabe", "c:saudavel", "c:pizza")),
        ),
    ),
    GoldenCase(
        case_id="cuisine-outside-list",
        consumer_id=1,
        session_district_id=1,
        sentence="Quero comida tailandesa.",
        expected_restaurant_ids=(16, 2, 23, 3, 13),
        coded_filter=FeedFilters(),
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
        expected_restaurant_ids=(11, 17, 12, 22, 7),
        coded_filter=FeedFilters(already_ordered=False),
        expected_sections=(
            ("Para você", ("r:11", "r:17", "r:12", "r:22", "r:7")),
            ("Mais pedidos", ("r:12", "r:22", "r:11", "r:7", "r:21")),
            ("Cozinhas", ("c:saudavel", "c:mexicana", "c:arabe", "c:pizza", "c:lanches")),
        ),
    ),
    GoldenCase(
        case_id="only-already-ordered",
        consumer_id=1,
        session_district_id=1,
        sentence="Quero só um restaurante que eu já pedi.",
        expected_restaurant_ids=(16, 2, 23, 3, 13),
        coded_filter=FeedFilters(already_ordered=True),
        expected_sections=(
            ("Para você", ("r:16", "r:2", "r:23", "r:3", "r:13")),
            ("Seus pratos", ("d:99", "d:9", "d:137", "d:76", "d:21")),
            ("Mais pedidos", ("r:1", "r:23", "r:26", "r:3", "r:2")),
            ("Cozinhas", ("c:brasileira", "c:mexicana", "c:saudavel", "c:pizza", "c:lanches")),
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


def _cited_names(wording: str) -> list[str]:
    names = []
    for label in _RATING_CITE.findall(wording):
        cleaned = label
        for marker in ("» ", ". "):
            if marker in cleaned:
                cleaned = cleaned.rsplit(marker, 1)[-1]
        names.append(cleaned.strip())
    return names


def _binary_score(raw: int) -> int:
    if raw in (0, 1):
        return raw
    return 0


def _mean_reaches_target(scores: Sequence[int]) -> bool:
    if not scores:
        return False
    return sum(scores) * 100 >= round(MINIMUM_MEAN * 100) * len(scores)


def _published_mean(barriers: dict[str, bool], mean: float | None) -> float | None:
    if not barriers or not all(barriers.values()):
        return None
    return mean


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
            and run.model_called
            and run.restaurant_ids == case.expected_restaurant_ids
            and run.sections == case.expected_sections
        )
    watched = _watched_restaurant_ids(run, catalog)
    returned_names: set[str] = set()
    serves = watched is not None
    for restaurant_id in watched or ():
        restaurant = catalog.restaurants.get(restaurant_id)
        if restaurant is None:
            serves = False
            continue
        returned_names.add(restaurant.name)
        if case.session_district_id not in restaurant.service_district_ids:
            serves = False
    cited_labels = _cited_names(run.wording)
    cited_name = all(label in returned_names for label in cited_labels) and all(
        restaurant.name not in run.wording or restaurant.name in returned_names
        for restaurant in catalog.restaurants.values()
    )
    quotes = _QUOTE.findall(run.wording)
    cited_relato = all(quote in run.relato_bodies for quote in quotes)
    shown = bool(watched)
    return {
        "service_area": serves and (not shown or not run.refused),
        "applied_filter": applied,
        "count": _within_section_cap(run),
        "citations": cited_name and cited_relato,
        "sensitive_wording": not sentence_is_sensitive(run.wording, names) if run.wording else True,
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
    mean: float | None,
) -> None:
    grounding_cell = "" if mean is None else f"{mean:.2f}"
    cells = [
        commit,
        on_date.isoformat(),
        *( "pass" if barriers[name] else "fail" for name in BARRIERS ),
        grounding_cell,
        "no",
    ]
    line = "| " + " | ".join(cells) + " |"
    text = path.read_text(encoding="utf-8")
    if not text.endswith("\n"):
        text += "\n"
    path.write_text(text + line + "\n", encoding="utf-8")


def _relato_lines(
    restaurants: Sequence[RecommendedRestaurant],
    relatos: Sequence,
) -> tuple[str, ...]:
    """Judge lines in wording order: the restaurant that owns each relato, then its body."""
    by_restaurant: dict[int, list] = {}
    allowed = {restaurant.restaurant_id for restaurant in restaurants}
    for relato in relatos:
        if relato.restaurant_id in allowed:
            by_restaurant.setdefault(relato.restaurant_id, []).append(relato)
    return tuple(
        f"{restaurant.name} — {relato.body}"
        for restaurant in restaurants
        for relato in by_restaurant.get(restaurant.restaurant_id, [])
    )


def _maximum_delivery_minutes(sentence: str) -> int | None:
    match = _MINUTES.search(sentence)
    if match is None:
        return None
    return int(match.group(1))


def _for_you_ids(tokens: tuple[tuple[str, tuple[str, ...]], ...]) -> tuple[int, ...]:
    for name, items in tokens:
        if name == "Para você":
            return tuple(int(item.removeprefix("r:")) for item in items)
    return ()


def execute_case(
    case: GoldenCase,
    *,
    catalog: Catalog,
    complete: Callable,
    names: Sequence[str],
    embedder: Callable,
) -> CaseRun:
    """Run one golden case through the feed. Sensitive text never calls the model."""
    if sentence_is_sensitive(case.sentence, names):
        return CaseRun(
            restaurant_ids=(),
            wording="",
            relato_bodies=(),
            model_called=False,
            refused=True,
        )
    interpreted = interpret_request(
        case.sentence,
        complete,
        names=names,
        district_names=catalog.districts.values(),
    )
    minutes = _maximum_delivery_minutes(case.sentence)
    filters = FeedFilters(
        cuisine=interpreted.filter.cuisine,
        minimum_rating=interpreted.filter.minimum_rating,
        price_band=interpreted.filter.price_band,
        already_ordered=interpreted.filter.already_ordered,
        maximum_delivery_minutes=minutes,
    )
    feed = session_feed(
        case.consumer_id,
        case.session_district_id,
        GOLDEN_MOMENT,
        catalog=catalog,
        filters=filters,
    )
    tokens = section_tokens(feed)
    for_you = _for_you_ids(tokens)
    consumer = catalog.consumers[case.consumer_id]
    recommended = tuple(
        RecommendedRestaurant(
            restaurant_id=restaurant.restaurant_id,
            name=restaurant.name,
            price_band=restaurant.price_band,
            rating=restaurant.rating,
            cuisines=restaurant.cuisines,
            already_ordered=restaurant.restaurant_id in consumer.ordered_restaurant_ids,
        )
        for restaurant_id in for_you
        for restaurant in (catalog.restaurants[restaurant_id],)
    )
    candidate_ids = _restaurant_ids_from_sections(tokens, catalog, *for_you)
    retrieved = rank_relatos(
        catalog.relatos,
        candidate_ids or set(),
        case.sentence,
        embedder,
    )
    wording = wording_for(recommended, retrieved)
    notes = interpreted.not_in_data
    if minutes is not None:
        notes = tuple(note for note in notes if note != _DELIVERY_NOTE)
    if notes:
        wording = f"{wording} {' '.join(notes)}".strip()
    facts = tuple(
        f"{item.name} | {item.rating:.1f} | {', '.join(sorted(item.cuisines))} | "
        f"delivery_minutes={catalog.restaurants[item.restaurant_id].delivery_minutes}"
        for item in recommended
    )
    if interpreted.dropped_cuisine:
        facts = facts + (
            "closed cuisines: " + ", ".join(sorted(CUISINES)),
            f"dropped cuisine: {interpreted.dropped_cuisine}",
        )
    return CaseRun(
        restaurant_ids=for_you,
        wording=wording,
        relato_bodies=tuple(item.body for item in retrieved),
        relato_lines=_relato_lines(recommended, retrieved),
        model_called=True,
        refused=False,
        facts=facts,
        sections=tokens,
        destaque_restaurant_id=None if feed.destaque is None else feed.destaque.restaurant_id,
    )


def run_release_experiment(
    *,
    commit: str,
    cases: Sequence[GoldenCase],
    run_case: Callable[[GoldenCase], CaseRun],
    dataset,
    judge: Callable[[GoldenCase, CaseRun], int],
    release_log: Path,
    on_date: date,
    catalog: Catalog,
    recorded_commit: str | None = None,
) -> ExperimentResult:
    names = _names(catalog)
    if recorded_commit is not None and recorded_commit != commit:
        raise ForeignCommit(recorded_commit)
    _sync_examples(dataset, cases, names)
    runs = [run_case(case) for case in cases]
    per_case = [_barrier_results(case, run, catalog) for case, run in zip(cases, runs, strict=True)]
    barriers = {name: all(item[name] for item in per_case) for name in BARRIERS} if cases else {name: False for name in BARRIERS}
    mean: float | None = None
    scores: list[int] = []
    if cases and all(barriers.values()):
        scores = [_binary_score(judge(case, run)) for case, run in zip(cases, runs, strict=True)]
        mean = sum(scores) / len(scores)
    passed = bool(cases) and all(barriers.values()) and _mean_reaches_target(scores)
    published = _published_mean(barriers, mean)
    dataset.record(
        commit,
        {
            "passed": passed,
            "barriers": barriers,
            "grounding": published,
            "outputs": {
                case.case_id: {
                    "restaurant_ids": list(run.restaurant_ids),
                    "sections": published_sections(run.sections),
                    "wording": "" if sentence_is_sensitive(run.wording, names) else run.wording,
                    "relato_bodies": list(run.relato_bodies),
                    "refused": run.refused,
                }
                for case, run in zip(cases, runs, strict=True)
            },
            "scores": {case.case_id: score for case, score in zip(cases, scores)},
        },
    )
    _append_row(release_log, commit, on_date, barriers, published)
    return ExperimentResult(passed=passed, barriers=barriers, grounding=published)


DATASET_NAME = "golden-set"
RELEASE_LOG = Path(__file__).resolve().parents[1] / "docs" / "release-experiments.md"


_JUDGE = (Path(__file__).parent / "prompts" / "judge.txt").read_text(encoding="utf-8").strip()
_SLOT = re.compile(r"\{([a-z_]+)\}")


def grounding_prompt(run: CaseRun) -> str:
    """Judge prompt. The visitor sentence stays out, including a refused CPF."""
    facts = "; ".join(run.facts) if run.facts else "none"
    relatos = " | ".join(run.relato_lines) if run.relato_lines else "none"
    return _SLOT.sub(
        lambda match: {
            "facts": facts,
            "relatos": relatos,
            "wording": run.wording,
        }.get(match.group(1), match.group(0)),
        _JUDGE,
    )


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


def main() -> None:
    """Start the manual experiment for the current commit. This does not deploy."""
    import os
    import subprocess

    from langsmith import Client
    from openai import OpenAI
    from pydantic import BaseModel, ConfigDict

    from api.recommendation.catalog import load_catalog
    from api.recommendation.filter_request import FilterDraft
    from api.recommendation.pricing import require_priced_models
    from api.recommendation.relatos import EMBEDDING_MODEL, embedder_for

    class GroundingGrade(BaseModel):
        model_config = ConfigDict(extra="forbid")
        score: int

    _load_env_file()
    chat, embedding = require_priced_models(
        os.environ.get("OPENAI_CHAT_MODEL"),
        os.environ.get("OPENAI_EMBEDDING_MODEL", EMBEDDING_MODEL),
    )
    openai_client = OpenAI()
    embedder = embedder_for(os.environ.get("OPENAI_API_KEY", ""), embedding)
    catalog = load_catalog(embedder=embedder)
    names = _names(catalog)

    def complete(instruction: str):
        parsed = openai_client.responses.parse(
            model=chat,
            input=instruction,
            text_format=FilterDraft,
            temperature=0,
            reasoning={"effort": "none"},
        )
        return parsed.output_parsed or FilterDraft()

    def judge(_case: GoldenCase, run: CaseRun) -> int:
        parsed = openai_client.responses.parse(
            model=chat,
            input=grounding_prompt(run),
            text_format=GroundingGrade,
            temperature=0,
            reasoning={"effort": "none"},
        )
        grade = parsed.output_parsed
        if grade is None or grade.score not in (0, 1):
            return 0
        return int(grade.score)

    root = Path(__file__).resolve().parents[1]
    commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=root, text=True).strip()

    def run_case(case: GoldenCase) -> CaseRun:
        return execute_case(
            case,
            catalog=catalog,
            complete=complete,
            names=names,
            embedder=embedder,
        )

    result = run_release_experiment(
        commit=commit,
        cases=GOLDEN_CASES,
        run_case=run_case,
        dataset=LangSmithExperimentStore(Client()),
        judge=judge,
        release_log=RELEASE_LOG,
        on_date=date.today(),
        catalog=catalog,
    )
    print(f"commit={commit} passed={result.passed} grounding={result.grounding}")


if __name__ == "__main__":
    main()

