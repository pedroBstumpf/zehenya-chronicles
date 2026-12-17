import json
import shutil
from pathlib import Path

from zehenya.content.loader import load
from zehenya.content.writer import map_json, save_map
from zehenya.domain import map_editing as edit

DATA = Path(__file__).resolve().parents[2] / "data"


def test_written_map_is_the_hand_written_file() -> None:
    sandbox = load(DATA).maps["sandbox"]

    assert map_json(sandbox) == (DATA / "maps" / "sandbox.json").read_text(encoding="utf-8")


def test_saved_map_and_new_texts_load_back(tmp_path: Path) -> None:
    data = tmp_path / "data"
    shutil.copytree(DATA, data)
    sandbox = load(data).maps["sandbox"]
    changed, _ = edit.added(sandbox, 0, "points", {"kind": "bed", "at": [1.004, 2.5]})

    save_map(data, changed, {"map.sandbox.ravine": "Outro nome", "map.sandbox.cellar": "Porão"})

    content = load(data)
    assert content.maps["sandbox"] == edit.moved(changed, edit.Target(0, "points", 0), (0, 0))
    assert content.maps["sandbox"].floors[0].points[0].at == (1, 2.5)
    assert content.texts["map.sandbox.ravine"] == "Ravina"  # chave existente fica
    assert content.texts["map.sandbox.cellar"] == "Porão"
    assert not list(data.rglob("*.tmp"))
    texts = (data / "text" / "pt_br.json").read_text(encoding="utf-8")
    assert json.loads(texts)["game.name"] == "Zehenya Chronicles"
    assert "Porão" in texts  # sem ã
