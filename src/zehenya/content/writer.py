"""Grava o que o editor monta: o mapa em `data/maps/` e os textos novos (docs/07, "Mapas").

O JSON sai no mesmo estilo dos arquivos escritos à mão: o que cabe numa linha fica numa
linha, e valores padrão (giro 0, listas vazias) não aparecem. Assim o diff fica legível.
"""

import json
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from zehenya.content.loader import SCHEMA, TEXTS
from zehenya.domain.maps import MapDef

LINE_LENGTH = 100
INDENT = 2


def map_json(game_map: MapDef) -> str:
    """O texto do arquivo do mapa, com `"schema"` primeiro e números sem `.0` à toa."""
    fields = game_map.model_dump(by_alias=True, mode="json", exclude_defaults=True)
    # `entries` vazia some com os padrões, mas é bom vê-la no arquivo.
    fields.setdefault("entries", {})
    return _format({"schema": SCHEMA, **_tidy(fields)}, 0) + "\n"


def save_map(data: Path, game_map: MapDef, texts: Mapping[str, str] = {}) -> None:
    """Grava `data/maps/<id>.json` e acrescenta ao `pt_br.json` as chaves que ainda não existem.

    `texts`: chave → texto inicial, como o nome de um andar novo. As que já existem ficam.
    """
    _write(data / "maps" / f"{game_map.id}.json", map_json(game_map))
    path = data / TEXTS
    current: dict[str, str] = json.loads(path.read_text(encoding="utf-8"))
    missing = {key: text for key, text in texts.items() if key not in current}
    if missing:
        _write(path, json.dumps({**current, **missing}, ensure_ascii=False, indent=INDENT) + "\n")


def _write(path: Path, text: str) -> None:
    """Escreve ao lado e troca de uma vez: se algo falhar no meio, o arquivo antigo fica."""
    temporary = path.with_suffix(".tmp")
    temporary.write_text(text, encoding="utf-8", newline="\n")
    temporary.replace(path)


def _tidy(value: Any) -> Any:  # noqa: ANN401  (JSON livre)
    """Números inteiros sem `.0`; o resto em centímetros."""
    if isinstance(value, float):
        rounded = round(value, 2)
        return int(rounded) if rounded.is_integer() else rounded
    if isinstance(value, dict):
        return {key: _tidy(item) for key, item in value.items()}
    if isinstance(value, list | tuple):
        return [_tidy(item) for item in value]
    return value


def _format(value: Any, depth: int) -> str:  # noqa: ANN401
    inline = json.dumps(value, ensure_ascii=False)
    if not isinstance(value, dict | list) or depth * INDENT + len(inline) <= LINE_LENGTH - 2:
        return inline
    pad, inner = " " * (depth * INDENT), " " * ((depth + 1) * INDENT)
    if isinstance(value, dict):
        lines = [
            f"{inner}{json.dumps(key)}: {_format(item, depth + 1)}" for key, item in value.items()
        ]
        return "{\n" + ",\n".join(lines) + f"\n{pad}}}"
    lines = [f"{inner}{_format(item, depth + 1)}" for item in value]
    return "[\n" + ",\n".join(lines) + f"\n{pad}]"
