"""O resumo da evolução depois da luta (docs/04, "Resultado da luta")."""

from zehenya.domain.evolution import Growth
from zehenya.presentation.growth_view import growth_lines

TEXTS = {
    "aspect.swordsman.name": "Espadachim",
    "aspect.axeman.name": "Machadeiro",
    "form.earth.name": "Terra",
    "evolution.line": "{name}: {parts}",
    "evolution.progress": "{aspect} {value}/{needed}",
    "evolution.aspect": "{aspect} no Nível {value}",
    "evolution.learned": "aprendeu {aspect}",
    "evolution.form": "aprendeu a Forma {form}",
    "evolution.level": "Nível {value}!",
    "evolution.lost_point": "um PE se perdeu",
}


def text(key: str) -> str:
    return TEXTS[key]


def test_each_character_gets_a_line_with_what_grew() -> None:
    growth = {
        "a": (
            Growth("progress", "swordsman", 6, 24),
            Growth("learned", "axeman", 1),
            Growth("level", "", 2),
        ),
        "b": (Growth("form", "earth", 1), Growth("lost_point")),
        "c": (),
    }
    names = {"a": "Ana", "b": "Bia", "c": "Caio"}
    keys = {"swordsman": "aspect.swordsman.name", "axeman": "aspect.axeman.name"}

    lines = growth_lines(growth, names, keys, {"earth": "form.earth.name"}, text)

    assert lines == [
        "Ana: Espadachim 6/24 · aprendeu Machadeiro · Nível 2!",
        "Bia: aprendeu a Forma Terra · um PE se perdeu",
    ]
