"""Release seam: four barriers on the session feed. No live model."""

from datetime import date
from pathlib import Path

import pytest

from api.recommendation.catalog import load_catalog
from api.recommendation.feed import FeedFilters, session_feed
from api.recommendation.filter_request import sentence_is_sensitive
from evals.release_experiment import (
    BARRIERS,
    GOLDEN_CASES,
    GOLDEN_MOMENT,
    CaseRun,
    ForeignCommit,
    GoldenCase,
    LangSmithExperimentStore,
    execute_case,
    run_release_experiment,
    section_tokens,
    vps_update_allowed,
)

LOG = Path(__file__).resolve().parents[1] / "docs" / "release-experiments.md"


class MemoryStore:
    def __init__(self) -> None:
        self.rows: dict[str, dict] = {}
        self.experiments: list[tuple[str, dict]] = []

    def examples(self) -> dict[str, dict]:
        return dict(self.rows)

    def upsert(self, case_id: str, content: dict) -> None:
        self.rows[case_id] = content

    def delete(self, case_id: str) -> None:
        del self.rows[case_id]

    def record(self, commit: str, summary: dict) -> None:
        self.experiments.append((commit, summary))


def _log(tmp_path: Path) -> Path:
    path = tmp_path / "release-experiments.md"
    path.write_text(LOG.read_text(encoding="utf-8"), encoding="utf-8")
    return path


def _run(tmp_path: Path, case: GoldenCase, run: CaseRun, **kwargs):
    return run_release_experiment(
        commit="abc123",
        cases=(case,),
        run_case=lambda _item: run,
        dataset=MemoryStore(),
        release_log=_log(tmp_path),
        on_date=date(2026, 11, 18),
        catalog=load_catalog(),
        **kwargs,
    )


def _matching(case: GoldenCase, **overrides) -> CaseRun:
    sections = overrides.pop("sections", case.expected_sections)
    restaurant_ids = overrides.pop("restaurant_ids", case.expected_restaurant_ids)
    return CaseRun(
        restaurant_ids=restaurant_ids,
        wording="",
        relato_bodies=(),
        model_called=False,
        refused=False,
        sections=sections,
        **overrides,
    )


def test_golden_cases_cover_each_edge_and_the_coded_restaurant_ids():
    catalog = load_catalog()
    names = [consumer.fictional_name for consumer in catalog.consumers.values()]
    by_id = {case.case_id: case for case in GOLDEN_CASES}

    assert [case.case_id for case in GOLDEN_CASES] == [
        "service-area",
        "well-rated",
        "cuisine-outside-list",
        "delivery-time",
        "zero-restaurants",
        "only-new",
        "only-already-ordered",
        "sensitive-text",
        "cuisine-not-served",
    ]
    assert by_id["cuisine-outside-list"].coded_filter != by_id["service-area"].coded_filter
    assert by_id["cuisine-outside-list"].coded_filter.dropped_cuisine == "tailandesa"
    assert by_id["cuisine-outside-list"].expected_sections == by_id["service-area"].expected_sections
    retired_pinheiros = (
        ("Para você", ("r:16", "r:2", "r:23", "r:3", "r:13")),
        ("Seus pratos", ("d:99", "d:9", "d:137", "d:76", "d:21")),
        ("Mais pedidos", ("r:1", "r:23", "r:12", "r:22", "r:11")),
        ("Cozinhas", ("c:brasileira", "c:mexicana", "c:saudavel", "c:pizza", "c:arabe")),
    )
    assert by_id["service-area"].expected_sections != retired_pinheiros
    assert by_id["service-area"].expected_restaurant_ids != (16, 2, 23, 3, 13)
    assert by_id["well-rated"].sentence.casefold().count("bem avaliad") == 1
    assert "tailandesa" in by_id["cuisine-outside-list"].sentence.casefold()
    assert "minutos" in by_id["delivery-time"].sentence.casefold()
    assert by_id["delivery-time"].coded_filter.maximum_delivery_minutes == 20
    assert sentence_is_sensitive(by_id["sensitive-text"].sentence, names)
    for case in GOLDEN_CASES:
        assert case.consumer_id in catalog.consumers
        assert case.session_district_id in catalog.districts
        for _, items in case.expected_sections:
            assert 0 <= len(items) <= 5
        if case.case_id == "sensitive-text":
            assert case.expected_restaurant_ids == ()
            assert case.expected_sections == ()
            continue
        feed = session_feed(
            case.consumer_id,
            case.session_district_id,
            GOLDEN_MOMENT,
            catalog=catalog,
            filters=case.coded_filter,
        )
        assert section_tokens(feed) == case.expected_sections
        para_voce = next((section for section in feed.sections if section.name == "Para você"), None)
        got = () if para_voce is None else tuple(item.restaurant_id for item in para_voce.items)
        assert got == case.expected_restaurant_ids
        if case.coded_filter.dropped_cuisine:
            assert feed.absence_sentence == "Essa cozinha não está nos dados."
            assert feed.sections == session_feed(
                case.consumer_id,
                case.session_district_id,
                GOLDEN_MOMENT,
                catalog=catalog,
            ).sections
        else:
            assert feed.absence_sentence == ""


def test_a_restaurant_outside_the_service_area_fails_the_release(tmp_path: Path):
    catalog = load_catalog()
    outside = next(
        restaurant.restaurant_id
        for restaurant in catalog.restaurants.values()
        if 1 not in restaurant.service_district_ids
    )
    case = GoldenCase(
        case_id="service-area",
        consumer_id=1,
        session_district_id=1,
        sentence="Quero um restaurante que entregue em Pinheiros.",
        expected_restaurant_ids=(outside,),
        coded_filter=FeedFilters(),
        expected_sections=(("Para você", (f"r:{outside}",)),),
    )
    result = _run(tmp_path, case, _matching(case))

    assert result.passed is False
    assert result.barriers["service_area"] is False
    assert vps_update_allowed(result.passed, live_trace_passed=True) is False
    text = (tmp_path / "release-experiments.md").read_text(encoding="utf-8")
    assert "| abc123 | 2026-11-18 | fail | pass | pass | pass | no |" in text
    assert "Quero um restaurante" not in text


def test_an_unhonored_filter_fails_the_release(tmp_path: Path):
    case = next(item for item in GOLDEN_CASES if item.case_id == "well-rated")
    result = _run(
        tmp_path,
        case,
        _matching(
            case,
            restaurant_ids=(23,),
            sections=(("Para você", ("r:23",)),),
        ),
    )

    assert result.passed is False
    assert result.barriers["applied_filter"] is False
    assert result.barriers["service_area"] is True


def test_a_section_over_five_fails_the_release(tmp_path: Path):
    catalog = load_catalog()
    ids = tuple(
        restaurant.restaurant_id
        for restaurant in sorted(catalog.restaurants.values(), key=lambda item: item.restaurant_id)
        if 1 in restaurant.service_district_ids
    )[:6]
    assert len(ids) == 6
    sections = (("Para você", tuple(f"r:{restaurant_id}" for restaurant_id in ids)),)
    case = GoldenCase(
        case_id="service-area",
        consumer_id=1,
        session_district_id=1,
        sentence="Quero um restaurante que entregue em Pinheiros.",
        expected_restaurant_ids=ids,
        coded_filter=FeedFilters(),
        expected_sections=sections,
    )
    result = _run(tmp_path, case, _matching(case))

    assert result.passed is False
    assert result.barriers["count"] is False
    assert result.barriers["service_area"] is True
    assert result.barriers["applied_filter"] is True


def test_a_dropped_cuisine_keeps_the_default_feed_and_requires_the_absence_sentence(tmp_path: Path):
    catalog = load_catalog()
    outside = next(item for item in GOLDEN_CASES if item.case_id == "cuisine-outside-list")
    default = next(item for item in GOLDEN_CASES if item.case_id == "service-area")
    run = execute_case(outside, catalog=catalog)

    assert run.model_called is False
    assert run.sections == default.expected_sections
    assert run.absence_sentence == "Essa cozinha não está nos dados."

    missing = _run(tmp_path, outside, _matching(outside, absence_sentence=""))
    assert missing.passed is False
    assert missing.barriers["absence_sentence"] is False

    extra = _run(
        tmp_path,
        default,
        _matching(default, absence_sentence="Essa cozinha não está nos dados."),
    )
    assert extra.barriers["absence_sentence"] is False


def test_the_blocking_run_does_not_call_a_model(monkeypatch):
    def boom(*_args, **_kwargs):
        raise AssertionError("model was called")

    monkeypatch.setattr("openai.OpenAI", boom)
    monkeypatch.setattr("langsmith.Client", boom)
    catalog = load_catalog()
    for case in GOLDEN_CASES:
        run = execute_case(case, catalog=catalog)
        assert run.model_called is False


def test_the_vps_update_waits_on_the_barriers_and_ignores_a_live_trace(tmp_path: Path):
    catalog = load_catalog()
    case = next(item for item in GOLDEN_CASES if item.case_id == "service-area")
    passing = run_release_experiment(
        commit="abc123",
        cases=(case,),
        run_case=lambda item: execute_case(item, catalog=catalog),
        dataset=MemoryStore(),
        release_log=_log(tmp_path),
        on_date=date(2026, 11, 18),
        catalog=catalog,
        live_trace_passed=False,
    )
    blocked = run_release_experiment(
        commit="abc123",
        cases=(case,),
        run_case=lambda item: execute_case(item, catalog=catalog),
        dataset=MemoryStore(),
        release_log=_log(tmp_path),
        on_date=date(2026, 11, 18),
        catalog=catalog,
        live_trace_passed=True,
    )

    assert passing.passed is True
    assert blocked.passed is True
    assert passing.passed == blocked.passed
    assert vps_update_allowed(False, live_trace_passed=True, seed_publishes=True) is False
    assert vps_update_allowed(True, live_trace_passed=False, seed_publishes=True) is True
    assert vps_update_allowed(passing.passed, live_trace_passed=True) is False


def test_a_failed_trace_sync_does_not_change_a_passing_barrier_run(tmp_path: Path):
    catalog = load_catalog()
    case = next(item for item in GOLDEN_CASES if item.case_id == "zero-restaurants")

    class Boom(MemoryStore):
        def examples(self) -> dict[str, dict]:
            raise RuntimeError("langsmith")

    result = run_release_experiment(
        commit="abc123",
        cases=(case,),
        run_case=lambda item: execute_case(item, catalog=catalog),
        dataset=Boom(),
        release_log=_log(tmp_path),
        on_date=date(2026, 11, 18),
        catalog=catalog,
    )

    assert result.passed is True


def test_a_failed_trace_does_not_change_a_passing_barrier_run(tmp_path: Path):
    catalog = load_catalog()
    case = next(item for item in GOLDEN_CASES if item.case_id == "zero-restaurants")

    class Boom(MemoryStore):
        def record(self, commit: str, summary: dict) -> None:
            raise RuntimeError("langsmith")

    result = run_release_experiment(
        commit="abc123",
        cases=(case,),
        run_case=lambda item: execute_case(item, catalog=catalog),
        dataset=Boom(),
        release_log=_log(tmp_path),
        on_date=date(2026, 11, 18),
        catalog=catalog,
        live_trace_passed=False,
    )

    assert result.passed is True
    assert result.barriers == {name: True for name in BARRIERS}


def test_a_result_recorded_for_another_commit_is_refused(tmp_path: Path):
    store = MemoryStore()
    log = _log(tmp_path)
    before = log.read_text(encoding="utf-8")
    case = next(item for item in GOLDEN_CASES if item.case_id == "service-area")

    with pytest.raises(ForeignCommit):
        run_release_experiment(
            commit="bbbb",
            recorded_commit="aaaa",
            cases=(case,),
            run_case=lambda item: execute_case(item, catalog=load_catalog()),
            dataset=store,
            release_log=log,
            on_date=date(2026, 11, 18),
            catalog=load_catalog(),
        )

    assert log.read_text(encoding="utf-8") == before
    assert store.experiments == []
    assert store.rows == {}


def test_a_passing_run_syncs_the_dataset_without_a_judge_score(tmp_path: Path):
    case = next(item for item in GOLDEN_CASES if item.case_id == "service-area")
    store = MemoryStore()
    store.rows["visitor-trace"] = {
        "consumer_id": 9,
        "session_district_id": 9,
        "sentence": "fora do conjunto",
        "expected_restaurant_ids": [],
        "expected_sections": [],
    }
    catalog = load_catalog()
    result = run_release_experiment(
        commit="abc123",
        cases=(case,),
        run_case=lambda item: execute_case(item, catalog=catalog),
        dataset=store,
        release_log=_log(tmp_path),
        on_date=date(2026, 11, 18),
        catalog=catalog,
    )

    assert result.passed is True
    assert "grounding" not in store.experiments[0][1]
    assert "scores" not in store.experiments[0][1]
    assert store.experiments[0][1]["barriers"] == {name: True for name in BARRIERS}
    assert "visitor-trace" not in store.rows
    assert "Quero um restaurante" not in (tmp_path / "release-experiments.md").read_text(encoding="utf-8")


def test_sensitive_golden_case_is_refused_without_a_model():
    catalog = load_catalog()
    case = next(item for item in GOLDEN_CASES if item.case_id == "sensitive-text")
    run = execute_case(case, catalog=catalog)

    assert run.refused is True
    assert run.model_called is False
    assert run.restaurant_ids == ()
    assert run.sections == ()


def test_sensitive_case_is_synced_without_the_raw_sentence(tmp_path: Path):
    case = next(item for item in GOLDEN_CASES if item.case_id == "sensitive-text")
    store = MemoryStore()
    catalog = load_catalog()

    run_release_experiment(
        commit="abc123",
        cases=(case,),
        run_case=lambda item: execute_case(item, catalog=catalog),
        dataset=store,
        release_log=_log(tmp_path),
        on_date=date(2026, 11, 18),
        catalog=catalog,
    )

    assert store.rows["sensitive-text"]["sentence"] == ""
    assert "853.055.965-81" not in str(store.rows)
    assert "853.055.965-81" not in (tmp_path / "release-experiments.md").read_text(encoding="utf-8")


class _Example:
    def __init__(self, example_id: str, inputs: dict, outputs: dict) -> None:
        self.id = example_id
        self.inputs = inputs
        self.outputs = outputs


class _LangSmithClient:
    def __init__(self) -> None:
        self.examples = [
            _Example(
                "ex-1",
                {
                    "case_id": "service-area",
                    "consumer_id": 1,
                    "session_district_id": 1,
                    "sentence": "texto antigo",
                },
                {"expected_restaurant_ids": [1], "expected_sections": []},
            )
        ]

    def has_dataset(self, *, dataset_name: str) -> bool:
        return True

    def list_examples(self, *, dataset_name: str):
        return iter(list(self.examples))

    def update_example(self, example_id: str, *, inputs: dict, outputs: dict) -> None:
        for example in self.examples:
            if str(example.id) == str(example_id):
                example.inputs = inputs
                example.outputs = outputs

    def create_example(self, *, inputs: dict, outputs: dict, dataset_name: str) -> _Example:
        example = _Example("created", inputs, outputs)
        self.examples.append(example)
        return example

    def delete_example(self, example_id: str) -> None:
        self.examples = [example for example in self.examples if str(example.id) != str(example_id)]


def test_langsmith_store_records_the_commit_without_a_grounding_score(tmp_path: Path, monkeypatch):
    captured: dict = {}

    def evaluate(target, *, data, metadata, experiment_prefix, max_concurrency, client, evaluators):
        captured["metadata"] = metadata
        captured["evaluators"] = evaluators
        captured["output"] = target({"case_id": "service-area"})

    monkeypatch.setattr("langsmith.evaluate", evaluate)
    catalog = load_catalog()
    case = next(item for item in GOLDEN_CASES if item.case_id == "service-area")
    result = run_release_experiment(
        commit="abc123def456",
        cases=(case,),
        run_case=lambda item: execute_case(item, catalog=catalog),
        dataset=LangSmithExperimentStore(_LangSmithClient()),
        release_log=_log(tmp_path),
        on_date=date(2026, 11, 18),
        catalog=catalog,
    )

    assert result.passed is True
    assert captured["metadata"] == {"commit": "abc123def456"}
    assert captured["evaluators"] == []
    assert captured["output"]["absence_sentence"] == ""


def test_golden_cases_pass_with_an_empty_key(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "")
    monkeypatch.setenv("LANGSMITH_API_KEY", "")
    catalog = load_catalog()
    result = run_release_experiment(
        commit="abc123def456",
        cases=GOLDEN_CASES,
        run_case=lambda case: execute_case(case, catalog=catalog),
        dataset=MemoryStore(),
        release_log=None,
        on_date=date(2026, 11, 18),
        catalog=catalog,
    )

    assert result.passed is True
    assert result.barriers == {name: True for name in BARRIERS}
    assert vps_update_allowed(result.passed) is False


def test_pull_requests_run_the_barriers_without_langsmith_or_an_image():
    workflow = Path(__file__).resolve().parents[1] / ".github" / "workflows" / "barriers.yml"
    text = workflow.read_text(encoding="utf-8")
    assert "evals.blocking_release" in text
    assert "OPENAI_API_KEY" in text
    assert "langsmith" not in text.casefold()
    assert "docker push" not in text
    assert "evals.release_experiment" not in text
    module = Path(__file__).resolve().parents[1] / "evals" / "blocking_release.py"
    source = module.read_text(encoding="utf-8")
    assert "openai" not in source
    assert "langsmith" not in source
    assert "judge" not in source
