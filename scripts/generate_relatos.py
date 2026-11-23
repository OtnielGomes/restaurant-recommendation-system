"""Rebuild data/relatos.csv. The committed file stays the source of truth."""

import csv
import random
from pathlib import Path

SEED = 20261116
DATA = Path(__file__).resolve().parents[1] / "data"
OUT = DATA / "relatos.csv"

NOTES = [
    "O caldo chega quente e o pão sai crocante.",
    "A porção é generosa e o tempero fica equilibrado.",
    "A massa vem no ponto e o molho é leve.",
    "O grelhado chega suculento e sem excesso de sal.",
    "A sobremesa é doce na medida e a fruta está fresca.",
    "O arroz soltinho acompanha bem o feijão.",
    "O peixe chega firme e o limão ajuda.",
    "A salada vem crocante e o molho à parte.",
    "O pão de queijo sai quente e macio por dentro.",
    "O molho de tomate é caseiro e pouco ácido.",
    "A carne desfia fácil e o pirão é cremoso.",
    "O curry fica aromático e nada pesado.",
    "A pizza chega com borda fina e queijo derretido.",
    "O hambúrguer vem no ponto e o pão não encharca.",
    "O taco chega crocante e o recheio é fresco.",
    "O quibe é sequinho e a hortelã aparece.",
    "A sopa aquece e os legumes ficam inteiros.",
    "O suco é natural e bem gelado.",
    "O café sai curto e sem amargor.",
    "A sobremesa de chocolate é intensa e pequena.",
]


def build_rows(seed: int = SEED) -> list[dict[str, str]]:
    rng = random.Random(seed)
    rows = []
    relato_id = 1
    for restaurant_id in range(1, 27):
        count = rng.randrange(2, 5)
        chosen = rng.sample(NOTES, count)
        for body in chosen:
            rows.append(
                {
                    "relato_id": str(relato_id),
                    "restaurant_id": str(restaurant_id),
                    "body": body,
                }
            )
            relato_id += 1
    return rows


def main() -> None:
    rows = build_rows()
    with OUT.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=["relato_id", "restaurant_id", "body"])
        writer.writeheader()
        writer.writerows(rows)


if __name__ == "__main__":
    main()
