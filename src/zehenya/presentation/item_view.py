"""Item do domínio → Carta de Item (`ItemCard`): nome, texto, Rótulos com o modo de cada
um, espaço e usos (docs/06 §7). Serve à criação, à ficha e, depois, à loja e ao saque."""

from collections.abc import Callable

from zehenya.domain.items import ItemDef
from zehenya.engine.assets import AssetStore
from zehenya.ui.item_card import CardView, ChipView


def item_card(
    item: ItemDef,
    text: Callable[[str], str],
    assets: AssetStore,
    *,
    uses: int | None = None,
    note: str = "",
) -> CardView:
    """`uses`: o que resta no Kit; sem ele, o Kit aparece cheio. `note`: uma linha a mais,
    depois do espaço que o item ocupa."""
    labels = [
        ChipView(f"{text(label.name_key)} {label.level}", text(f"card.mode.{label.mode}"))
        for label in item.labels
    ]
    pips = (item.uses if uses is None else uses, item.uses) if item.uses else None
    lines = [text(f"slot.{item.slot}")] if item.slot else []
    lines += [note] if note else []
    return CardView(
        assets.image(item.icon),
        text(item.name_key),
        text(item.text_key),
        labels,
        pips,
        " · ".join(lines),
    )
