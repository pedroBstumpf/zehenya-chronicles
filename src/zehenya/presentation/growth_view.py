"""O que cresceu → linhas do resumo depois da luta (docs/04, "Resultado da luta"): uma
por personagem, com cada conquista separada por um ponto."""

from collections.abc import Callable, Mapping, Sequence

from zehenya.domain.evolution import Growth


def growth_lines(
    growth: Mapping[str, Sequence[Growth]],
    names: Mapping[str, str],
    aspect_keys: Mapping[str, str],
    form_keys: Mapping[str, str],
    text: Callable[[str], str],
) -> list[str]:
    """`names`: o nome de cada personagem; `aspect_keys` e `form_keys`: a chave do nome de
    cada Aspecto e Forma. Quem não cresceu não tem linha."""

    def name_of(item_id: str) -> str:
        key = aspect_keys.get(item_id) or form_keys.get(item_id)
        return text(key) if key else item_id

    def part(item: Growth) -> str:
        line = text(f"evolution.{item.kind}")
        return line.format(
            aspect=name_of(item.id),
            form=name_of(item.id),
            goal=item.id,
            theme=item.id,
            value=item.value,
            needed=item.needed,
        )

    return [
        text("evolution.line").format(
            name=names.get(member, member), parts=" · ".join(part(g) for g in items)
        )
        for member, items in growth.items()
        if items
    ]
