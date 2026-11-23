"""Turn a Portuguese sentence into a structured filter. The model never writes the query."""

import re
from collections.abc import Callable, Iterable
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
_SQL = re.compile(r"\b(?:SELECT|INSERT|UPDATE|DELETE|DROP)\b", re.IGNORECASE)


class RefusedRequest(Exception):
    """The sentence holds sensitive text. The model is not called."""


class FilterDraft(BaseModel):
    model_config = ConfigDict(extra="forbid")

    cuisine: str | None = None
    minimum_rating: float | None = None
    price_band: Literal["baixa", "media", "alta"] | None = None
    already_ordered: bool | None = None
    not_in_data: list[Literal["delivery_time", "unknown_cuisine", "district_outside"]] = []


class InterpretedRequest:
    def __init__(self, recommendation_filter: RecommendationFilter, not_in_data: tuple[str, ...]):
        self.filter = recommendation_filter
        self.not_in_data = not_in_data


def sentence_is_sensitive(sentence: str, names: Iterable[str]) -> bool:
    return _sensitive(sentence, names)


def _sensitive(sentence: str, names: Iterable[str]) -> bool:
    folded = sentence.casefold()
    if any(name.casefold() in folded for name in names):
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
    notes = [NOT_IN_DATA[code] for code in draft.not_in_data]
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


def _accept(draft: FilterDraft) -> tuple[FilterDraft, bool]:
    if draft.cuisine and draft.cuisine not in CUISINES:
        return draft.model_copy(update={"cuisine": None}), True
    return draft, False


def interpret_request(
    sentence: str,
    complete: Callable[[str], FilterDraft | str],
    *,
    names: Iterable[str],
    district_names: Iterable[str] = (),
) -> InterpretedRequest:
    if _sensitive(sentence, names):
        raise RefusedRequest()

    instruction = (
        "Fill the restaurant filter from the Portuguese sentence. "
        "Cuisines: " + ", ".join(sorted(CUISINES)) + ". "
        "Districts in the data: " + ", ".join(sorted(district_names)) + ". "
        "Leave a field empty when the sentence does not decide it. "
        "Delivery time, an unknown cuisine, and a district outside that list "
        "are not filters; report them as not_in_data. Do not write a query."
    )
    draft: FilterDraft | None = None
    dropped_cuisine = False
    for attempt in range(2):
        raw = complete(instruction)
        if isinstance(raw, str) or _SQL.search(raw if isinstance(raw, str) else ""):
            break
        draft, bad_cuisine = _accept(raw)
        if not bad_cuisine:
            dropped_cuisine = False
            break
        dropped_cuisine = True
        if attempt == 1:
            break
        instruction = (
            f"The cuisine {raw.cuisine} is outside the closed list. "
            "Choose one of: " + ", ".join(sorted(CUISINES)) + ", or leave cuisine empty. "
            "Do not write a query."
        )

    chosen = draft or FilterDraft()
    notes = list(_notes_from_sentence(sentence, district_names, chosen))
    if dropped_cuisine and NOT_IN_DATA["unknown_cuisine"] not in notes:
        notes.append(NOT_IN_DATA["unknown_cuisine"])
    return InterpretedRequest(
        RecommendationFilter(
            cuisine=chosen.cuisine,
            minimum_rating=_rating_from_sentence(sentence, chosen.minimum_rating),
            price_band=chosen.price_band,
            already_ordered=chosen.already_ordered,
        ),
        tuple(notes),
    )
