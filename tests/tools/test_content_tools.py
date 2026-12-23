import json
import shutil
from collections.abc import Callable
from pathlib import Path
from typing import Any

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
    body["entries"][0]["treated_by"] = ["nothing"]
    path.write_text(json.dumps(body), encoding="utf-8")

    assert check_content.check(root) == (["conditions 'burning': a tag 'nothing' não existe"], [])


def test_unused_text_is_only_a_warning(tmp_path: Path) -> None:
    root = copy_data(tmp_path)
    path = root / "data" / "text" / "pt_br.json"
    texts = json.loads(path.read_text(encoding="utf-8"))
    path.write_text(json.dumps({**texts, "tag.nothing.name": "Nada"}), encoding="utf-8")

    assert check_content.check(root) == ([], ["chave de texto sem uso: tag.nothing.name"])


def test_a_form_tag_needs_two_combinations(tmp_path: Path) -> None:
    root = copy_data(tmp_path)
    data = root / "data"
    path = data / "tags" / "combinations.json"
    raw = json.loads(path.read_text(encoding="utf-8"))
    raw["entries"] = [c for c in raw["entries"] if c["id"] == "fire_ignites_flammable"]
    path.write_text(json.dumps(raw), encoding="utf-8")
    shutil.rmtree(data / "magic", ignore_errors=True)
    (data / "magic").mkdir()
    form = {"id": "fire", "school": "elementalism", "grade": 1, "name_key": "form.fire.name"}
    (data / "magic" / "elementalism.json").write_text(
        json.dumps({"schema": 1, "entries": [{**form, "tags": ["fire"]}]}), encoding="utf-8"
    )

    errors, _ = check_content.check(root)

    forms = [error for error in errors if error.startswith("forms")]
    assert forms == ["forms 'fire': a tag 'fire' precisa de 2 combinações"]


def test_dialogue_node_out_of_reach_fails(tmp_path: Path) -> None:
    root = copy_data(tmp_path)
    path = root / "data" / "dialogues" / "hermit.json"
    raw = json.loads(path.read_text(encoding="utf-8"))
    raw["entries"][0]["nodes"].append(
        {"id": "lost", "lines": [{"text_key": "dialogue.hermit.empty"}]}
    )
    path.write_text(json.dumps(raw), encoding="utf-8")

    errors, _ = check_content.check(root)

    assert errors == ["dialogues 'hermit': o nó 'lost' não se alcança do começo"]


def edit_sandbox(root: Path, change: Callable[[dict[str, Any]], None]) -> None:
    path = root / "data" / "maps" / "sandbox.json"
    game_map = json.loads(path.read_text(encoding="utf-8"))
    change(game_map)
    path.write_text(json.dumps(game_map), encoding="utf-8")


def test_entry_inside_a_wall_fails(tmp_path: Path) -> None:
    root = copy_data(tmp_path)
    edit_sandbox(root, lambda m: m["entries"].update(start={"floor": 0, "at": [14, 8]}))

    errors, _ = check_content.check(root)

    assert errors == [
        "maps 'sandbox': a entrada 'start' não está num ponto livre (andar 1, (14.0, 8.0))"
    ]


def test_link_that_cannot_be_reached_fails(tmp_path: Path) -> None:
    root = copy_data(tmp_path)

    def wall_in(game_map: dict[str, Any]) -> None:
        # Uma parede fechada em volta do pé da escada.
        square = [[5, 17.5], [9, 17.5], [9, 21.5], [5, 21.5], [5, 17.5]]
        game_map["floors"][0]["walls"].append(
            {"id": "w99", "kind": "wall", "shape": "line", "points": square}
        )

    edit_sandbox(root, wall_in)

    errors, _ = check_content.check(root)

    assert "maps 'sandbox': a ponta 'from' da ligação 'l1' não se alcança" in errors[0]


def test_the_combat_rules_cite_conditions_and_tags_that_exist(tmp_path: Path) -> None:
    root = copy_data(tmp_path)
    path = root / "data" / "rules" / "combat.json"
    rules = json.loads(path.read_text(encoding="utf-8"))
    path.write_text(
        json.dumps({**rules, "fumble": "clumsy", "difficult_tags": ["mud"]}), encoding="utf-8"
    )

    errors, _ = check_content.check(root)

    assert errors == [
        "rules/combat: a Condição 'clumsy' não existe",
        "rules/combat: a tag 'mud' não existe",
    ]


def test_a_boss_has_the_phases_of_its_category(tmp_path: Path) -> None:
    root = copy_data(tmp_path)
    path = root / "data" / "creatures" / "beasts.json"
    raw = json.loads(path.read_text(encoding="utf-8"))
    raw["entries"][0]["boss"] = {
        "category": "legendary",
        "phases": [{"text_key": "creature.wolf.name"}],
    }
    path.write_text(json.dumps(raw), encoding="utf-8")

    errors, _ = check_content.check(root)

    assert f"creatures '{raw['entries'][0]['id']}': a categoria pede 3 Fases" in errors


def boss_traits(tmp_path: Path, count: int, loot: str | None) -> list[str]:
    root = copy_data(tmp_path)
    path = root / "data" / "creatures" / "bosses.json"
    raw = json.loads(path.read_text(encoding="utf-8"))
    trait = {"name_key": "boss.minotaur.thick_hide", "armor": 1, "durability": 2}
    raw["entries"][0]["boss"]["traits"] = [{"id": f"t{i}", **trait} for i in range(count)]
    raw["entries"][0]["boss"]["traits"][0]["loot"] = loot
    path.write_text(json.dumps(raw), encoding="utf-8")
    errors, _ = check_content.check(root)
    return errors


def test_a_boss_loot_exists(tmp_path: Path) -> None:
    errors = boss_traits(tmp_path, 1, "golden_fleece")

    assert errors == ["creatures 'minotaur': o saque 'golden_fleece' não existe"]


def test_a_boss_has_no_more_traits_than_its_category(tmp_path: Path) -> None:
    errors = boss_traits(tmp_path, 9, None)

    assert errors == ["creatures 'minotaur': a categoria tem até 8 Características Lendárias"]


def test_the_test_party_follows_the_creation_rules(tmp_path: Path) -> None:
    root = copy_data(tmp_path)
    path = root / "data" / "config" / "test_party.json"
    raw = json.loads(path.read_text(encoding="utf-8"))
    first = raw["members"][0]
    first["themes"][1]["aspects"][0]["level"] += 1
    first["items"].append({"item": "nothing"})
    path.write_text(json.dumps(raw), encoding="utf-8")

    errors, _ = check_content.check(root)

    assert errors == [
        "config/test_party 'test_1': usou 7 pontos de 6",
        "config/test_party 'test_1': o item 'nothing' não existe",
    ]


def test_the_common_items_of_creation_exist_and_are_not_kits(tmp_path: Path) -> None:
    root = copy_data(tmp_path)
    path = root / "data" / "rules" / "characters.json"
    raw = json.loads(path.read_text(encoding="utf-8"))
    raw["starting_items"] += ["nothing", "healer_kit"]
    path.write_text(json.dumps(raw), encoding="utf-8")

    errors, _ = check_content.check(root)

    assert errors == [
        "rules/characters: o item comum 'nothing' não existe",
        "rules/characters: o item comum 'healer_kit' é um Kit, que tem escolha própria",
    ]


def test_the_training_slots_cite_aspects_and_forms_that_exist(tmp_path: Path) -> None:
    root = copy_data(tmp_path)
    path = root / "data" / "config" / "test_party.json"
    raw = json.loads(path.read_text(encoding="utf-8"))
    raw["members"][0]["themes"][0]["training"] = [{"aspect": "nobody"}, {"form": "nothing"}]
    path.write_text(json.dumps(raw), encoding="utf-8")

    errors, _ = check_content.check(root)

    assert errors == [
        "config/test_party 'test_1': o Treino cita o Aspecto 'nobody', que não existe",
        "config/test_party 'test_1': o Treino cita a Forma 'nothing', que não existe",
    ]


def test_the_evolution_rules_give_successes_to_every_outcome(tmp_path: Path) -> None:
    root = copy_data(tmp_path)
    path = root / "data" / "rules" / "evolution.json"
    raw = json.loads(path.read_text(encoding="utf-8"))
    del raw["successes"]["partial"]
    path.write_text(json.dumps(raw), encoding="utf-8")

    errors, _ = check_content.check(root)

    assert len(errors) == 1
    assert errors[0].startswith("rules/evolution:")


def test_the_goals_cite_models_and_targets_that_exist(tmp_path: Path) -> None:
    root = copy_data(tmp_path)
    path = root / "data" / "config" / "test_party.json"
    raw = json.loads(path.read_text(encoding="utf-8"))
    themes = raw["members"][0]["themes"]
    themes[0]["goal"] = {"model": "nothing", "target": "swordsman", "name": "x"}
    themes[1]["goal"] = {"model": "master", "target": "nobody", "name": "x"}
    themes[2]["goal"] = {"model": "protect", "target": "test_2", "name": "x"}
    path.write_text(json.dumps(raw), encoding="utf-8")

    errors, _ = check_content.check(root)

    assert errors == [
        "config/test_party 'test_1': o Objetivo cita o modelo 'nothing', que não existe",
        "config/test_party 'test_1': 'nobody' não é alvo do modelo 'master'",
        "config/test_party 'test_1': 'test_2' não é alvo do modelo 'protect'",
    ]


def test_a_goal_model_without_a_listed_target_waits_for_its_system(tmp_path: Path) -> None:
    root = copy_data(tmp_path)
    path = root / "data" / "goals" / "goals.json"
    raw = json.loads(path.read_text(encoding="utf-8"))
    protect = next(entry for entry in raw["entries"] if entry["id"] == "protect")
    del protect["waits_key"]
    path.write_text(json.dumps(raw), encoding="utf-8")

    errors, _ = check_content.check(root)

    assert errors == ["goals 'protect': o alvo 'person' ainda não tem lista; ponha waits_key"]


def test_a_dialogue_gives_items_and_reads_backgrounds_that_exist(tmp_path: Path) -> None:
    root = copy_data(tmp_path)
    path = root / "data" / "dialogues" / "hermit.json"
    raw = json.loads(path.read_text(encoding="utf-8"))
    node = raw["entries"][0]["nodes"][0]
    node["lines"][0]["when"] = [
        {"type": "not", "condition": {"type": "has_background", "background": "pirate"}}
    ]
    node["choices"][0]["effects"].append({"type": "give_item", "item": "golden_fleece"})
    path.write_text(json.dumps(raw), encoding="utf-8")

    errors, _ = check_content.check(root)

    assert "dialogues 'hermit': o item 'golden_fleece' não existe" in errors
    assert "dialogues 'hermit': o Background 'pirate' não existe" in errors
