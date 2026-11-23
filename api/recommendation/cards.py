"""One card paragraph. The dish name is chosen in code."""

from collections.abc import Callable, Sequence

Writer = Callable[[str], str]


def chosen_dish(dishes: Sequence[dict[str, str]], restaurant_id: int, cuisine: str | None) -> str:
    """First dish of the filter cuisine, otherwise the restaurant's first dish."""
    rows = [row for row in dishes if int(row["restaurant_id"]) == restaurant_id]
    if cuisine:
        matching = [row for row in rows if row["cuisine"] == cuisine]
        if matching:
            return matching[0]["name"]
    return rows[0]["name"]


def coded_paragraph(
    *,
    name: str,
    cuisines: Sequence[str],
    price_band: str,
    rating: float,
    already_ordered: bool,
    dish: str,
    relato: str | None,
) -> str:
    history = "restaurante já pedido" if already_ordered else "restaurante novo para o consumidor"
    text = (
        f"{name} serve {dish}. Cozinhas: {', '.join(cuisines)}. "
        f"Faixa de preço {price_band}. Nota média {rating:.1f}. {history}."
    )
    if relato:
        text += f" «{relato}»"
    return text


def card_paragraph(
    *,
    name: str,
    cuisines: Sequence[str],
    price_band: str,
    rating: float,
    already_ordered: bool,
    dish: str,
    relato: str | None,
    writer: Writer | None,
) -> str:
    """Ask the writer, then keep the paragraph only when it uses the chosen dish."""
    facts = coded_paragraph(
        name=name,
        cuisines=cuisines,
        price_band=price_band,
        rating=rating,
        already_ordered=already_ordered,
        dish=dish,
        relato=relato,
    )
    if writer is None:
        return facts
    prompt = (
        "Escreva um parágrafo curto em português. Use o nome do restaurante e exatamente este prato, "
        f"sem inventar outro prato: {dish}. Não cite consumidor, CPF, e-mail, telefone ou rua. "
        f"Fatos: {facts}"
    )
    written = writer(prompt).strip()
    if dish not in written:
        return facts
    return written
