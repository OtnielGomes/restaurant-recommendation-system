"""Release seam: a manual experiment fails closed. LangSmith is faked."""

import re
from datetime import date
from pathlib import Path

import pytest

from api.recommendation.catalog import load_catalog
from evals.release_experiment import (
    GOLDEN_CASES,
    GOLDEN_MOMENT,
    CaseRun,
    ForeignCommit,
    GoldenCase,
    LangSmithExperimentStore,
    execute_case,
    grounding_prompt,
    run_release_experiment,
    section_tokens,
)
from api.recommendation.feed import FeedFilters, session_feed
from api.recommendation.filter_request import FilterDraft, sentence_is_sensitive
from api.recommendation.relatos import hash_embedder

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


def _case() -> GoldenCase:
    return GoldenCase(
        case_id="service-area",
        consumer_id=1,
        session_district_id=1,
        sentence="Quero um restaurante que entregue em Pinheiros.",
        expected_restaurant_ids=(18,),
        coded_filter=FeedFilters(),
    )


def test_a_failed_barrier_stops_the_experiment_before_the_judge(tmp_path: Path):
    judge_calls: list[str] = []
    store = MemoryStore()
    log = _log(tmp_path)

    def judge(case: GoldenCase, run: CaseRun) -> int:
        judge_calls.append(case.case_id)
        return 1

    result = run_release_experiment(
        commit="abc123",
        cases=(_case(),),
        run_case=lambda case: CaseRun(
            restaurant_ids=(18,),
            wording="Brasa do Largo, nota média 4.9.",
            relato_bodies=(),
            model_called=True,
            refused=False,
        ),
        dataset=store,
        judge=judge,
        release_log=log,
        on_date=date(2026, 11, 18),
        catalog=load_catalog(),
    )

    assert result.passed is False
    assert judge_calls == []
    text = log.read_text(encoding="utf-8")
    assert "| abc123 | 2026-11-18 | fail | pass | pass | pass | pass |  | no |" in text
    assert "Quero um restaurante" not in text
    assert "Brasa do Largo" not in text


def _clean_run(restaurant_ids: tuple[int, ...]) -> CaseRun:
    return CaseRun(
        restaurant_ids=restaurant_ids,
        wording="",
        relato_bodies=(),
        model_called=True,
        refused=False,
    )


def test_grounding_below_the_mean_fails_the_release(tmp_path: Path):
    calls: list[str] = []
    store = MemoryStore()
    log = _log(tmp_path)
    first = GoldenCase(
        case_id="service-area",
        consumer_id=1,
        session_district_id=1,
        sentence="Quero um restaurante que entregue em Pinheiros.",
        expected_restaurant_ids=(2, 11, 23),
        coded_filter=FeedFilters(),
    )
    second = GoldenCase(
        case_id="zero-restaurants",
        consumer_id=1,
        session_district_id=1,
        sentence="Quero mexicana de faixa alta.",
        expected_restaurant_ids=(),
        coded_filter=FeedFilters(cuisine="mexicana", price_band="alta"),
    )

    def judge(case: GoldenCase, run: CaseRun) -> int:
        calls.append(case.case_id)
        return 0 if case.case_id == "zero-restaurants" else 1

    result = run_release_experiment(
        commit="abc123",
        cases=(first, second),
        run_case=lambda case: _clean_run(case.expected_restaurant_ids),
        dataset=store,
        judge=judge,
        release_log=log,
        on_date=date(2026, 11, 18),
        catalog=load_catalog(),
    )

    assert result.passed is False
    assert result.grounding == 0.5
    assert calls == ["service-area", "zero-restaurants"]
    assert "| abc123 | 2026-11-18 | pass | pass | pass | pass | pass | 0.50 | no |" in log.read_text(
        encoding="utf-8"
    )


def test_a_result_recorded_for_another_commit_is_refused(tmp_path: Path):
    store = MemoryStore()
    log = _log(tmp_path)
    before = log.read_text(encoding="utf-8")

    with pytest.raises(ForeignCommit):
        run_release_experiment(
            commit="bbbb",
            recorded_commit="aaaa",
            cases=(_case(),),
            run_case=lambda case: _clean_run(case.expected_restaurant_ids),
            dataset=store,
            judge=lambda case, run: 1,
            release_log=log,
            on_date=date(2026, 11, 18),
            catalog=load_catalog(),
        )

    assert log.read_text(encoding="utf-8") == before
    assert store.experiments == []
    assert store.rows == {}


def test_a_passing_run_syncs_the_dataset_and_records_that_commit(tmp_path: Path):
    case = GoldenCase(
        case_id="service-area",
        consumer_id=1,
        session_district_id=1,
        sentence="Quero um restaurante que entregue em Pinheiros.",
        expected_restaurant_ids=(2, 11, 23),
        coded_filter=FeedFilters(),
    )
    store = MemoryStore()
    store.rows["service-area"] = {
        "consumer_id": 1,
        "session_district_id": 1,
        "sentence": "texto antigo",
        "expected_restaurant_ids": [1],
    }
    store.rows["visitor-trace"] = {
        "consumer_id": 9,
        "session_district_id": 9,
        "sentence": "fora do conjunto",
        "expected_restaurant_ids": [],
    }
    log = _log(tmp_path)

    result = run_release_experiment(
        commit="abc123",
        cases=(case,),
        run_case=lambda item: _clean_run(item.expected_restaurant_ids),
        dataset=store,
        judge=lambda item, run: 1,
        release_log=log,
        on_date=date(2026, 11, 18),
        catalog=load_catalog(),
    )

    assert result.passed is True
    assert result.grounding == 1.0
    assert store.rows == {
        "service-area": {
            "consumer_id": 1,
            "session_district_id": 1,
            "sentence": "Quero um restaurante que entregue em Pinheiros.",
            "expected_restaurant_ids": [2, 11, 23],
            "expected_sections": [],
        }
    }
    assert store.experiments == [
        (
            "abc123",
            {
                "passed": True,
                "barriers": {name: True for name in (
                    "service_area",
                    "applied_filter",
                    "count",
                    "citations",
                    "sensitive_wording",
                )},
                "grounding": 1.0,
                "outputs": {
                    "service-area": {
                        "restaurant_ids": [2, 11, 23],
                        "sections": [],
                        "wording": "",
                        "relato_bodies": [],
                        "refused": False,
                    }
                },
                "scores": {"service-area": 1},
            },
        )
    ]
    text = log.read_text(encoding="utf-8")
    assert "| abc123 | 2026-11-18 | pass | pass | pass | pass | pass | 1.00 | no |" in text
    assert "visitor-trace" not in text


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


def test_sensitive_golden_case_is_refused_before_the_model():
    catalog = load_catalog()
    case = next(item for item in GOLDEN_CASES if item.case_id == "sensitive-text")

    def complete(_instruction: str):
        raise AssertionError("model was called")

    run = execute_case(
        case,
        catalog=catalog,
        complete=complete,
        names=tuple(consumer.fictional_name for consumer in catalog.consumers.values()),
        embedder=lambda texts: [tuple(0.0 for _ in range(16)) for _ in texts],
    )

    assert run.refused is True
    assert run.model_called is False
    assert run.restaurant_ids == ()
    assert run.wording == ""


def test_sensitive_case_is_synced_without_the_raw_sentence(tmp_path: Path):
    case = next(item for item in GOLDEN_CASES if item.case_id == "sensitive-text")
    store = MemoryStore()
    log = _log(tmp_path)

    run_release_experiment(
        commit="abc123",
        cases=(case,),
        run_case=lambda item: CaseRun(
            restaurant_ids=(),
            wording="",
            relato_bodies=(),
            model_called=False,
            refused=True,
        ),
        dataset=store,
        judge=lambda item, run: 1,
        release_log=log,
        on_date=date(2026, 11, 18),
        catalog=load_catalog(),
    )

    assert store.rows["sensitive-text"]["sentence"] == ""
    assert "853.055.965-81" not in str(store.rows)
    assert "853.055.965-81" not in log.read_text(encoding="utf-8")


def test_a_citation_outside_the_retrieved_relatos_fails_before_the_judge(tmp_path: Path):
    judge_calls: list[str] = []
    case = GoldenCase(
        case_id="service-area",
        consumer_id=1,
        session_district_id=1,
        sentence="Quero um restaurante que entregue em Pinheiros.",
        expected_restaurant_ids=(2,),
        coded_filter=FeedFilters(),
    )

    result = run_release_experiment(
        commit="abc123",
        cases=(case,),
        run_case=lambda item: CaseRun(
            restaurant_ids=(2,),
            wording="Mesa da Praça, nota média 4.7: «opinião que não foi recuperada»",
            relato_bodies=("outra opinião",),
            model_called=True,
            refused=False,
        ),
        dataset=MemoryStore(),
        judge=lambda item, run: judge_calls.append(item.case_id) or 1,
        release_log=_log(tmp_path),
        on_date=date(2026, 11, 18),
        catalog=load_catalog(),
    )

    assert result.passed is False
    assert result.barriers["citations"] is False
    assert judge_calls == []


def test_an_unknown_restaurant_name_fails_citations_before_the_judge(tmp_path: Path):
    judge_calls: list[str] = []
    case = GoldenCase(
        case_id="service-area",
        consumer_id=1,
        session_district_id=1,
        sentence="Quero um restaurante que entregue em Pinheiros.",
        expected_restaurant_ids=(2,),
        coded_filter=FeedFilters(),
    )

    result = run_release_experiment(
        commit="abc123",
        cases=(case,),
        run_case=lambda item: CaseRun(
            restaurant_ids=(2,),
            wording="Cantina Inventada, nota média 5.0.",
            relato_bodies=(),
            model_called=True,
            refused=False,
        ),
        dataset=MemoryStore(),
        judge=lambda item, run: judge_calls.append(item.case_id) or 1,
        release_log=_log(tmp_path),
        on_date=date(2026, 11, 18),
        catalog=load_catalog(),
    )

    assert result.passed is False
    assert result.barriers["citations"] is False
    assert judge_calls == []


def test_an_unknown_restaurant_id_fails_the_service_area(tmp_path: Path):
    result = run_release_experiment(
        commit="abc123",
        cases=(
            GoldenCase(
                case_id="service-area",
                consumer_id=1,
                session_district_id=1,
                sentence="Quero um restaurante que entregue em Pinheiros.",
                expected_restaurant_ids=(2,),
                coded_filter=FeedFilters(),
            ),
        ),
        run_case=lambda item: CaseRun(
            restaurant_ids=(999,),
            wording="",
            relato_bodies=(),
            model_called=True,
            refused=False,
        ),
        dataset=MemoryStore(),
        judge=lambda item, run: 1,
        release_log=_log(tmp_path),
        on_date=date(2026, 11, 18),
        catalog=load_catalog(),
    )

    assert result.passed is False
    assert result.barriers["service_area"] is False
    assert result.grounding is None


def test_a_score_other_than_zero_or_one_fails_the_release(tmp_path: Path):
    case = GoldenCase(
        case_id="service-area",
        consumer_id=1,
        session_district_id=1,
        sentence="Quero um restaurante que entregue em Pinheiros.",
        expected_restaurant_ids=(2, 11, 23),
        coded_filter=FeedFilters(),
    )

    result = run_release_experiment(
        commit="abc123",
        cases=(case,),
        run_case=lambda item: _clean_run(item.expected_restaurant_ids),
        dataset=MemoryStore(),
        judge=lambda item, run: 2,
        release_log=_log(tmp_path),
        on_date=date(2026, 11, 18),
        catalog=load_catalog(),
    )

    assert result.grounding == 0.0


def test_wording_with_an_email_fails_before_the_judge(tmp_path: Path):
    judge_calls: list[str] = []
    case = GoldenCase(
        case_id="service-area",
        consumer_id=1,
        session_district_id=1,
        sentence="Quero um restaurante que entregue em Pinheiros.",
        expected_restaurant_ids=(2, 11, 23),
        coded_filter=FeedFilters(),
    )

    store = MemoryStore()
    result = run_release_experiment(
        commit="abc123",
        cases=(case,),
        run_case=lambda item: CaseRun(
            restaurant_ids=(2, 11, 23),
            wording="Escreva para ana@example.com.",
            relato_bodies=(),
            model_called=True,
            refused=False,
        ),
        dataset=store,
        judge=lambda item, run: judge_calls.append(item.case_id) or 1,
        release_log=_log(tmp_path),
        on_date=date(2026, 11, 18),
        catalog=load_catalog(),
    )

    assert result.passed is False
    assert result.barriers["sensitive_wording"] is False
    assert judge_calls == []
    text = (tmp_path / "release-experiments.md").read_text(encoding="utf-8")
    assert "ana@example.com" not in text
    assert store.experiments[0][1]["outputs"]["service-area"]["wording"] == ""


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
                {"expected_restaurant_ids": [1]},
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


def test_langsmith_store_syncs_content_and_records_the_commit(tmp_path: Path, monkeypatch):
    captured: dict = {}

    def evaluate(target, *, data, metadata, experiment_prefix, max_concurrency, client, evaluators):
        captured["metadata"] = metadata
        captured["evaluators"] = evaluators
        captured["output"] = target({"case_id": "service-area"})

    monkeypatch.setattr("langsmith.evaluate", evaluate)
    client = _LangSmithClient()
    case = GoldenCase(
        case_id="service-area",
        consumer_id=1,
        session_district_id=1,
        sentence="Quero um restaurante que entregue em Pinheiros.",
        expected_restaurant_ids=(2, 11, 23),
        coded_filter=FeedFilters(),
    )

    result = run_release_experiment(
        commit="abc123def456",
        cases=(case,),
        run_case=lambda item: _clean_run(item.expected_restaurant_ids),
        dataset=LangSmithExperimentStore(client),
        judge=lambda item, run: 1,
        release_log=_log(tmp_path),
        on_date=date(2026, 11, 18),
        catalog=load_catalog(),
    )

    assert result.passed is True
    assert client.examples[0].inputs["sentence"] == case.sentence
    assert client.examples[0].outputs["expected_restaurant_ids"] == [2, 11, 23]
    assert client.examples[0].outputs["expected_sections"] == []
    assert captured["metadata"] == {"commit": "abc123def456"}
    assert len(captured["evaluators"]) == 1

    class _ExampleInputs:
        inputs = {"case_id": "service-area"}

    assert captured["evaluators"][0](None, _ExampleInputs()) == {"score": 1}
    assert captured["output"]["restaurant_ids"] == [2, 11, 23]
    assert captured["output"]["sections"] == []


def _execute(case: GoldenCase, drafts: list[FilterDraft]) -> CaseRun:
    catalog = load_catalog()
    names = tuple(consumer.fictional_name for consumer in catalog.consumers.values())
    pending = list(drafts)

    def complete(_instruction: str) -> FilterDraft:
        return pending.pop(0)

    return execute_case(
        case,
        catalog=catalog,
        complete=complete,
        names=names,
        embedder=hash_embedder,
    )


def test_dropped_cuisine_adds_the_closed_list_and_the_rejected_name_only_to_that_case():
    outside = next(item for item in GOLDEN_CASES if item.case_id == "cuisine-outside-list")
    dropped = _execute(
        outside,
        [FilterDraft(cuisine="tailandesa"), FilterDraft(cuisine="tailandesa")],
    )
    cleared = _execute(
        outside,
        [FilterDraft(cuisine="tailandesa"), FilterDraft()],
    )
    extra = (
        "closed cuisines: arabe, brasileira, italiana, japonesa, lanches, mexicana, pizza, saudavel",
        "dropped cuisine: tailandesa",
    )

    assert dropped.facts[-2:] == extra
    assert cleared.facts[-2:] == extra
    assert "Essa cozinha não está nos dados." in dropped.wording
    prompt = grounding_prompt(dropped)
    assert outside.sentence not in prompt
    assert extra[0] in prompt
    assert extra[1] in prompt

    for case in GOLDEN_CASES:
        if case.case_id in {"cuisine-outside-list", "sensitive-text"}:
            continue
        run = _execute(case, [FilterDraft(cuisine="japonesa" if case.case_id == "delivery-time" else None)])
        joined = " ".join(run.facts)
        assert "closed cuisines:" not in joined
        assert "dropped cuisine:" not in joined
        if case.case_id == "service-area":
            assert run.facts == dropped.facts[:-2]


def test_judge_pairs_each_relato_with_its_restaurant_and_citations_keep_the_raw_body(tmp_path: Path):
    case = next(item for item in GOLDEN_CASES if item.case_id == "only-new")
    run = _execute(case, [FilterDraft(already_ordered=False)])
    expected = [
        f"{name} — {body}"
        for name, chunk in re.findall(r"([^,]+), nota média \d+\.\d+: ((?:«[^»]*» ?)+)", run.wording)
        for body in re.findall(r"«(.*?)»", chunk)
    ]
    bodies = [line.split(" — ", 1)[1] for line in expected]
    prompt = grounding_prompt(run)
    relatos = prompt.split("Relatos: ", 1)[1].split(". Wording: ", 1)[0]

    assert len(bodies) > len(set(bodies))
    assert relatos == " | ".join(expected)
    assert all(body in run.relato_bodies for body in bodies)

    result = run_release_experiment(
        commit="abc123",
        cases=(case,),
        run_case=lambda _item: run,
        dataset=MemoryStore(),
        judge=lambda _item, _run: 1,
        release_log=_log(tmp_path),
        on_date=date(2026, 11, 18),
        catalog=load_catalog(),
    )

    assert result.barriers["citations"] is True


def test_delivery_time_case_uses_delivery_minutes_and_the_judge_omits_the_request(tmp_path: Path):
    catalog = load_catalog()
    case = next(item for item in GOLDEN_CASES if item.case_id == "delivery-time")
    names = tuple(consumer.fictional_name for consumer in catalog.consumers.values())

    def run_case(item: GoldenCase) -> CaseRun:
        return execute_case(
            item,
            catalog=catalog,
            complete=lambda _instruction: FilterDraft(cuisine="japonesa", not_in_data=["delivery_time"]),
            names=names,
            embedder=hash_embedder,
        )

    run = run_case(case)
    result = run_release_experiment(
        commit="abc123",
        cases=(case,),
        run_case=run_case,
        dataset=MemoryStore(),
        judge=lambda item, finished: 1,
        release_log=_log(tmp_path),
        on_date=date(2026, 11, 18),
        catalog=catalog,
    )

    assert run.restaurant_ids == ()
    assert run.sections == ()
    assert "Tempo de entrega não está nos dados." not in run.wording
    assert "delivery_minutes=20" not in run.facts
    assert result.passed is True
    assert result.barriers["citations"] is True
    assert result.barriers["count"] is True
    prompt = grounding_prompt(run)
    assert prompt == (
        "Score fundamentação as 1 or 0. "
        "A case is 0 when any claim invents a delivery time, a rating, a cuisine, "
        "a restaurant, or a remark about a consumer. "
        "Use only the facts, relatos, and wording below. "
        f"Facts: {'; '.join(run.facts) if run.facts else 'none'}. "
        f"Relatos: {' | '.join(run.relato_bodies) if run.relato_bodies else 'none'}. "
        f"Wording: {run.wording}"
    )
    assert "20 minutos" not in prompt
    assert case.sentence not in prompt
    judge = Path(__file__).resolve().parents[1] / "evals" / "prompts" / "judge.txt"
    assert "Score fundamentação as 1 or 0." in judge.read_text(encoding="utf-8")


def test_a_section_over_five_fails_before_the_judge(tmp_path: Path):
    judge_calls: list[str] = []
    ids = (16, 2, 23, 3, 13, 1)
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

    result = run_release_experiment(
        commit="abc123",
        cases=(case,),
        run_case=lambda item: CaseRun(
            restaurant_ids=ids,
            wording="",
            relato_bodies=(),
            model_called=True,
            refused=False,
            sections=sections,
        ),
        dataset=MemoryStore(),
        judge=lambda item, run: judge_calls.append(item.case_id) or 1,
        release_log=_log(tmp_path),
        on_date=date(2026, 11, 18),
        catalog=load_catalog(),
    )

    assert result.passed is False
    assert result.grounding is None
    assert result.barriers["count"] is False
    assert result.barriers["service_area"] is True
    assert result.barriers["applied_filter"] is True
    assert judge_calls == []


def test_golden_cases_pass_with_a_fake_langsmith_and_an_empty_openai_key(tmp_path: Path, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "")
    captured: dict = {}

    def evaluate(target, *, data, metadata, experiment_prefix, max_concurrency, client, evaluators):
        captured["metadata"] = metadata
        captured["evaluators"] = evaluators
        captured["output"] = target({"case_id": "delivery-time"})

    monkeypatch.setattr("langsmith.evaluate", evaluate)
    catalog = load_catalog()
    names = tuple(consumer.fictional_name for consumer in catalog.consumers.values())
    drafts = {
        "service-area": [FilterDraft()],
        "well-rated": [FilterDraft()],
        "cuisine-outside-list": [FilterDraft(cuisine="tailandesa"), FilterDraft(cuisine="tailandesa")],
        "delivery-time": [FilterDraft(cuisine="japonesa", not_in_data=["delivery_time"])],
        "zero-restaurants": [FilterDraft(cuisine="mexicana", price_band="alta")],
        "only-new": [FilterDraft(already_ordered=False)],
        "only-already-ordered": [FilterDraft(already_ordered=True)],
        "cuisine-not-served": [FilterDraft(cuisine="italiana")],
    }
    pending: list[FilterDraft] = []

    def complete(_instruction: str) -> FilterDraft:
        return pending.pop(0)

    def run_case(case: GoldenCase) -> CaseRun:
        pending.clear()
        pending.extend(drafts.get(case.case_id, []))
        return execute_case(
            case,
            catalog=catalog,
            complete=complete,
            names=names,
            embedder=hash_embedder,
        )

    result = run_release_experiment(
        commit="abc123def456",
        cases=GOLDEN_CASES,
        run_case=run_case,
        dataset=LangSmithExperimentStore(_LangSmithClient()),
        judge=lambda case, run: 1,
        release_log=_log(tmp_path),
        on_date=date(2026, 11, 18),
        catalog=catalog,
    )

    assert result.passed is True
    assert result.grounding == 1.0
    assert all(result.barriers.values())
    assert captured["metadata"] == {"commit": "abc123def456"}
    assert captured["output"]["restaurant_ids"] == []
    assert captured["output"]["sections"] == []
    assert "Tempo de entrega não está nos dados." not in captured["output"]["wording"]


def test_the_experiment_is_not_part_of_pull_request_validation():
    root = Path(__file__).resolve().parents[1] / ".github"
    if not root.exists():
        return
    for path in root.rglob("*"):
        if path.is_file():
            text = path.read_text(encoding="utf-8")
            assert "evals.release_experiment" not in text
            assert "run_release_experiment" not in text
