"""The wording prompt cites stored columns and leaves the consumer note out."""

from api.recommendation.wording import WordingRow, cite_wording

_NOTE = "nota pessoal do molho da ana"


def test_fake_writer_sees_stored_columns_and_not_the_consumer_note():
    row = WordingRow(
        name="Caldo da Casa",
        rating=4.2,
        cuisines=("baiana",),
        delivery_minutes=28,
        free_delivery=True,
        meal_voucher=False,
        discount_percent=20,
        relato="caldo curto de teste",
        dish="Caldo verde",
    )
    seen: dict[str, str] = {}

    def writer(prompt: str) -> str:
        seen["prompt"] = prompt
        return "citado"

    assert cite_wording((row,), writer) == "citado"
    prompt = seen["prompt"]
    assert "Caldo da Casa" in prompt
    assert "4.2" in prompt
    assert "baiana" in prompt
    assert "28" in prompt
    assert "free_delivery=true" in prompt
    assert "meal_voucher=false" in prompt
    assert "discount_percent=20" in prompt
    assert "caldo curto de teste" in prompt
    assert "Caldo verde" in prompt
    folded = prompt.casefold()
    assert "do not choose or reorder restaurants, dishes, or cuisines" in folded
    assert _NOTE not in prompt
    assert "Ana Alencar" not in prompt
    assert "853.055.965-81" not in prompt
    assert "ana.alencar.1@example.com" not in prompt
    assert "11 93259-7443" not in prompt
    assert "Rua do Cedro" not in prompt
