"""Wording cites stored columns. The model does not choose or order the feed."""

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path

_INSTRUCTION = (Path(__file__).parent / "prompts" / "wording.txt").read_text(encoding="utf-8").strip()

Writer = Callable[[str], str]


@dataclass(frozen=True)
class WordingRow:
    name: str
    rating: float
    cuisines: tuple[str, ...]
    delivery_minutes: int
    free_delivery: bool
    meal_voucher: bool
    discount_percent: int | None
    relato: str | None
    dish: str | None


def cite_wording(rows: Sequence[WordingRow], writer: Writer) -> str:
    """Pass closed columns to the writer. Sensitive consumer fields are not arguments."""
    facts = "\n".join(_facts(row) for row in rows)
    return writer(f"{_INSTRUCTION}\n{facts}")


def _facts(row: WordingRow) -> str:
    discount = "" if row.discount_percent is None else str(row.discount_percent)
    relato = "" if row.relato is None else row.relato
    dish = "" if row.dish is None else row.dish
    free_delivery = "true" if row.free_delivery else "false"
    meal_voucher = "true" if row.meal_voucher else "false"
    cuisines = ",".join(row.cuisines)
    return (
        f"restaurant={row.name}; rating={row.rating:.1f}; cuisine={cuisines}; "
        f"delivery_minutes={row.delivery_minutes}; free_delivery={free_delivery}; "
        f"meal_voucher={meal_voucher}; discount_percent={discount}; "
        f"dish={dish}; relato={relato}"
    )
