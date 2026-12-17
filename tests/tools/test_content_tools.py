import json
import shutil
from pathlib import Path

import check_content

REAL = check_content.ROOT


def copy_data(tmp_path: Path) -> Path:
    shutil.copytree(REAL / "data", tmp_path / "data")
    return tmp_path


def test_the_real_data_passes_without_warnings() -> None:
    assert check_content.check() == ([], [])


def test_orphan_id_fails(tmp_path: Path) -> None:
    root = copy_data(tmp_path)
    path = root / "data" / "conditions" / "body.json"
    body = json.loads(path.read_text(encoding="utf-8"))
    body["entries"][0]["treated_by"] = ["heal"]
    path.write_text(json.dumps(body), encoding="utf-8")

    assert check_content.check(root) == (["conditions 'burning': a tag 'heal' não existe"], [])


def test_unused_text_is_only_a_warning(tmp_path: Path) -> None:
    root = copy_data(tmp_path)
    path = root / "data" / "text" / "pt_br.json"
    texts = json.loads(path.read_text(encoding="utf-8"))
    path.write_text(json.dumps({**texts, "tag.ice.name": "Gelo"}), encoding="utf-8")

    assert check_content.check(root) == ([], ["chave de texto sem uso: tag.ice.name"])
