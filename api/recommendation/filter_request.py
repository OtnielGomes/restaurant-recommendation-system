"""Turn a Portuguese sentence into a structured filter. The model never writes the query."""

import re
from collections.abc import Callable, Iterable
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict

from api.recommendation.recommend import RecommendationFilter

CUISINES = frozenset(
    {"brasileira", "japonesa", "italiana", "pizza", "lanches", "mexicana", "arabe", "saudavel"}
)

NOT_IN_DATA = {
    "delivery_time": "Tempo de entrega não está nos dados.",
    "unknown_cuisine": "Essa cozinha não está nos dados.",
    "district_outside": "Esse distrito não está nos dados.",
}

_CPF = re.compile(r"\d{3}\.?\d{3}\.?\d{3}-?\d{2}")
_EMAIL = re.compile(r"[\w.+-]+@[\w.-]+\.\w+")
_PHONE = re.compile(r"\b\d{2}\s?\d{4,5}-?\d{4}\b")
_STREET = re.compile(r"\b(?:rua|travessa|avenida|alameda)\b", re.IGNORECASE)
_RATING = re.compile(
    r"(?:nota|m[ií]nim[ao]|avalia[cç][aã]o)\D{0,16}(\d+(?:[.,]\d+)?)",
    re.IGNORECASE,
)
_DECIMAL_RATING = re.compile(r"(?<!\d)([0-5][.,]\d)(?!\d)")
_DELIVERY = re.compile(r"tempo de entrega|entrega em|\d+\s*minutos", re.IGNORECASE)
_DISTRICT_MENTION = re.compile(r"distrito d[aeo]\s+([A-Za-zÀ-ÿ]+)", re.IGNORECASE)
_SLOT = re.compile(r"\{([a-z_]+)\}")
_PROMPTS = Path(__file__).parent / "prompts"
_FILTER = (_PROMPTS / "filter.txt").read_text(encoding="utf-8").strip()


def _fill(template: str, **slots: str) -> str:
    return _SLOT.sub(lambda match: slots.get(match.group(1), match.group(0)), template)


def _filter_instruction(
    district_names: Iterable[str], visitor_sentence: str, cuisines: Iterable[str]
) -> str:
    return _fill(
        _FILTER,
        cuisines=", ".join(sorted(cuisines)),
        districts=", ".join(sorted(district_names)),
        visitor_sentence=visitor_sentence,
    )


class RefusedRequest(Exception):
    """The sentence holds sensitive text. The model is not called."""


class FilterDraft(BaseModel):
    model_config = ConfigDict(extra="forbid")

    cuisine: str | None = None
    minimum_rating: float | None = None
    price_band: Literal["baixa", "media", "alta"] | None = None
    already_ordered: bool | None = None
    synonyms: list[str] = []
    not_in_data: list[Literal["delivery_time", "unknown_cuisine", "district_outside"]] = []


class InterpretedRequest:
    def __init__(
        self,
        recommendation_filter: RecommendationFilter,
        not_in_data: tuple[str, ...],
        dropped_cuisine: str | None = None,
    ):
        self.filter = recommendation_filter
        self.not_in_data = not_in_data
        self.dropped_cuisine = dropped_cuisine
        self.synonyms = ()


def sentence_is_sensitive(sentence: str, names: Iterable[str]) -> bool:
    return _sensitive(sentence, names)


def _sensitive(sentence: str, names: Iterable[str]) -> bool:
    folded = sentence.casefold()
    if any(name.casefold() in folded for name in names if name.strip()):
        return True
    return any(pattern.search(sentence) for pattern in (_CPF, _EMAIL, _PHONE, _STREET))


def _rating_from_sentence(sentence: str, proposed: float | None) -> float | None:
    decimal = _DECIMAL_RATING.search(sentence)
    if decimal:
        return float(decimal.group(1).replace(",", "."))
    match = _RATING.search(sentence)
    if match:
        return float(match.group(1).replace(",", "."))
    if "bem avaliad" in sentence.casefold():
        return 4.0
    return proposed


def _notes_from_sentence(sentence: str, district_names: Iterable[str], draft: FilterDraft) -> tuple[str, ...]:
    notes = [NOT_IN_DATA[code] for code in draft.not_in_data if code != "delivery_time"]
    known = {name.casefold() for name in district_names}

    def add(code: str) -> None:
        message = NOT_IN_DATA[code]
        if message not in notes:
            notes.append(message)

    if _DELIVERY.search(sentence):
        add("delivery_time")
    mention = _DISTRICT_MENTION.search(sentence)
    if mention and mention.group(1).casefold() not in known:
        add("district_outside")
    return tuple(notes)


def _accept(draft: FilterDraft, cuisines: frozenset[str]) -> tuple[FilterDraft, bool]:
    if draft.cuisine and draft.cuisine.casefold() not in cuisines:
        return draft.model_copy(update={"cuisine": None}), True
    if draft.cuisine and draft.cuisine != draft.cuisine.casefold():
        return draft.model_copy(update={"cuisine": draft.cuisine.casefold()}), False
    return draft, False


def _kept_synonyms(words: Iterable[str], terms: frozenset[str]) -> tuple[str, ...]:
    kept: list[str] = []
    for word in words:
        folded = word.casefold()
        if folded in terms and folded not in kept:
            kept.append(folded)
    return tuple(kept)


def interpret_request(
    sentence: str,
    complete: Callable[[str], FilterDraft | str],
    *,
    names: Iterable[str],
    district_names: Iterable[str] = (),
    cuisines: Iterable[str] | None = None,
    closed_terms: Iterable[str] | None = None,
) -> InterpretedRequest:
    if _sensitive(sentence, names):
        raise RefusedRequest()

    closed = frozenset(name.casefold() for name in (CUISINES if cuisines is None else cuisines))
    terms = frozenset(term.casefold() for term in (closed if closed_terms is None else closed_terms))
    instruction = _filter_instruction(district_names, sentence, closed)
    raw = complete(instruction)
    dropped_cuisine = False
    rejected_cuisine: str | None = None
    if isinstance(raw, str):
        chosen = FilterDraft()
    else:
        chosen, dropped_cuisine = _accept(raw, closed)
        if dropped_cuisine and raw.cuisine:
            rejected_cuisine = raw.cuisine
    notes = list(_notes_from_sentence(sentence, district_names, chosen))
    if dropped_cuisine and NOT_IN_DATA["unknown_cuisine"] not in notes:
        notes.append(NOT_IN_DATA["unknown_cuisine"])
    interpreted = InterpretedRequest(
        RecommendationFilter(
            cuisine=chosen.cuisine,
            minimum_rating=_rating_from_sentence(sentence, chosen.minimum_rating),
            price_band=chosen.price_band,
            already_ordered=chosen.already_ordered,
        ),
        tuple(notes),
        rejected_cuisine if dropped_cuisine else None,
    )
    interpreted.synonyms = _kept_synonyms(chosen.synonyms, terms)
    return interpreted
