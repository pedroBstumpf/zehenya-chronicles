import json
from pathlib import Path
from typing import Any

import pytest

from zehenya.content.loader import ContentError, load, unused_texts

TAGS = [
    {"id": "fire", "name_key": "tag.fire.name"},
    {"id": "flammable", "name_key": "tag.flammable.name"},
    {"id": "burning", "name_key": "tag.burning.name"},
]
CONDITIONS = [
    {
        "id": "burning",
        "name_key": "condition.burning.name",
        "limit": "body",
        "tags": ["burning"],
        "duration": "growing",
        "growth": {"every": "round", "amount": 2},
    }
]
COMBINATIONS = [
    {
        "id": "fire_ignites_flammable",
        "incoming": "fire",
        "present": "flammable",
        "effects": [{"type": "apply_condition", "condition": "burning", "level": 2}],
        "reason_key": "combination.fire_ignites_flammable",
    }
]
TEXTS = {
    "game.name": "Zehenya Chronicles",
    "tag.fire.name": "Fogo",
    "tag.flammable.name": "Inflamável",
    "tag.burning.name": "Em Chamas",
    "condition.burning.name": "Em Chamas",
    "combination.fire_ignites_flammable": "O fogo pega.",
}


def write(data: Path, relative: str, content: Any) -> None:
    path = data / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(content, ensure_ascii=False), encoding="utf-8")


def entries(items: list[dict[str, Any]]) -> dict[str, Any]:
    return {"schema": 1, "entries": items}


@pytest.fixture
def data(tmp_path: Path) -> Path:
    write(tmp_path, "tags/tags.json", entries(TAGS))
    write(tmp_path, "tags/combinations.json", entries(COMBINATIONS))
    write(tmp_path, "conditions/body.json", entries(CONDITIONS))
    write(tmp_path, "text/pt_br.json", TEXTS)
    write(tmp_path, "config/palette.json", {"gold_400": "#D9B25F"})
    write(tmp_path, "ui/title.json", {"background": "ui/title_background"})
    return tmp_path


def problems(data: Path) -> tuple[str, ...]:
    with pytest.raises(ContentError) as error:
        load(data)
    return error.value.problems


def test_loads_definitions_texts_and_documents(data: Path) -> None:
    content = load(data)

    assert set(content.tags) == {"fire", "flammable", "burning"}
    assert content.conditions["burning"].growth is not None
    assert [c.id for c in content.combinations] == ["fire_ignites_flammable"]
    assert content.texts["tag.fire.name"] == "Fogo"
    assert content.document("config/palette") == {"gold_400": "#D9B25F"}
    assert content.document("ui/title")["background"] == "ui/title_background"


def test_files_of_the_same_folder_are_joined(data: Path) -> None:
    write(data, "conditions/mind.json", entries([{**CONDITIONS[0], "id": "scared"}]))

    assert set(load(data).conditions) == {"burning", "scared"}


def test_unknown_field_says_file_entry_and_field(data: Path) -> None:
    write(data, "tags/tags.json", entries([*TAGS, {"id": "ice", "name_key": "x", "colour": 1}]))

    found = problems(data)

    assert len(found) == 1
    assert found[0].startswith("tags/tags.json: entries[3].colour:")


def test_file_without_schema_or_entries_is_an_error(data: Path) -> None:
    write(data, "tags/tags.json", TAGS)

    assert problems(data) == ('tags/tags.json: precisa de "schema": 1 e de "entries"',)


def test_broken_json_is_an_error(data: Path) -> None:
    (data / "tags" / "combinations.json").write_text("{", encoding="utf-8")

    (found,) = problems(data)
    assert found.startswith("tags/combinations.json: JSON inválido")


def test_repeated_id_in_the_same_kind_is_an_error(data: Path) -> None:
    write(data, "conditions/mind.json", entries(CONDITIONS))

    assert problems(data) == ("conditions/mind.json: id 'burning' repetido",)


def test_cited_ids_must_exist(data: Path) -> None:
    write(data, "conditions/body.json", entries([{**CONDITIONS[0], "treated_by": ["water"]}]))
    combination = {
        **COMBINATIONS[0],
        "incoming": "lightning",
        "effects": [{"type": "remove_condition", "condition": "frozen"}],
    }
    write(data, "tags/combinations.json", entries([combination]))

    assert problems(data) == (
        "conditions 'burning': a tag 'water' não existe",
        "combinations 'fire_ignites_flammable': a tag 'lightning' não existe",
        "combinations 'fire_ignites_flammable': a Condição 'frozen' não existe",
    )


def test_text_keys_must_exist(data: Path) -> None:
    write(data, "text/pt_br.json", {k: v for k, v in TEXTS.items() if k != "tag.fire.name"})

    assert problems(data) == ("tags 'fire': a chave de texto 'tag.fire.name' não existe",)


FORM = {
    "id": "fire",
    "school": "elementalism",
    "grade": 1,
    "name_key": "form.fire.name",
    "tags": ["fire"],
    "methods": {
        "in": {
            "text_key": "form.fire.in.text",
            "reach": "touch",
            "split": [{"condition": "burning", "share": 1.0}],
        }
    },
}
FORM_TEXTS = {"form.fire.name": "Fogo", "form.fire.in.text": "Incendeia ao toque."}


def with_form(data: Path, form: dict[str, Any]) -> None:
    write(data, "magic/elementalism.json", entries([form]))
    write(data, "text/pt_br.json", {**TEXTS, **FORM_TEXTS})


def test_loads_magic_forms(data: Path) -> None:
    with_form(data, FORM)

    form = load(data).forms["fire"]

    assert (form.school, form.grade, form.available) == ("elementalism", 1, True)


def test_form_tags_must_exist(data: Path) -> None:
    method = {**FORM["methods"]["in"], "tags": ["impact"]}
    with_form(data, {**FORM, "tags": ["earth"], "methods": {"in": method}})

    assert problems(data) == (
        "forms 'fire': a tag 'earth' não existe",
        "forms 'fire': a tag 'impact' não existe",
    )


def test_form_split_conditions_must_exist(data: Path) -> None:
    method = {**FORM["methods"]["in"], "split": [{"condition": "stunned", "share": 1.0}]}
    with_form(data, {**FORM, "methods": {"in": method}})

    assert problems(data) == ("forms 'fire': a Condição 'stunned' não existe",)


def test_form_method_text_must_exist(data: Path) -> None:
    with_form(data, FORM)
    write(data, "text/pt_br.json", {**TEXTS, "form.fire.name": "Fogo"})

    assert problems(data) == ("forms 'fire': a chave de texto 'form.fire.in.text' não existe",)


def test_json_nobody_reads_is_an_error(data: Path) -> None:
    write(data, "tag/tags.json", entries(TAGS))

    assert problems(data) == ("tag/tags.json: nenhum leitor para este arquivo",)


PROPS = [{"id": "rock", "image": "props/forest/rock", "size": [1.5, 1.2], "tags": ["flammable"]}]
MAP = {
    "schema": 1,
    "id": "ravine",
    "size": [60, 40],
    "floors": [
        {
            "name_key": "map.ravine.ground",
            "base": {"texture": "textures/forest/grass"},
            "zones": [
                {"id": "z1", "shape": "circle", "center": [5, 5], "radius": 2, "tags": ["fire"]}
            ],
            "stamps": [{"prop": "rock", "at": [12, 8]}],
        }
    ],
}


@pytest.fixture
def with_map(data: Path) -> Path:
    write(data, "props/forest.json", entries(PROPS))
    write(data, "maps/ravine.json", MAP)
    write(data, "rules/floors.json", {"depths": {}})
    write(data, "text/pt_br.json", {**TEXTS, "map.ravine.ground": "Chão"})
    return data


def test_loads_props_maps_and_rules(with_map: Path) -> None:
    content = load(with_map)

    assert content.props["rock"].size == (1.5, 1.2)
    assert content.maps["ravine"].floors[0].stamps[0].prop == "rock"
    assert content.document("rules/floors") == {"depths": {}}


def test_map_file_needs_schema_and_its_name_is_the_id(with_map: Path) -> None:
    write(with_map, "maps/other.json", {k: v for k, v in MAP.items() if k != "schema"})
    write(with_map, "maps/cave.json", MAP)

    assert problems(with_map) == (
        "maps/cave.json: o nome do arquivo precisa ser o id ('ravine')",
        'maps/other.json: precisa de "schema": 1',
    )


def test_invalid_map_says_file_and_field(with_map: Path) -> None:
    write(with_map, "maps/ravine.json", {**MAP, "size": [60]})

    (found,) = problems(with_map)
    assert found == "maps/ravine.json: size.1: Field required"


def test_map_cites_props_tags_and_texts_that_exist(with_map: Path) -> None:
    floor = {
        **MAP["floors"][0],
        "name_key": "map.ravine.cave",
        "stamps": [{"prop": "boulder", "at": [1, 1]}],
        "props": [{"id": "p1", "prop": "barrel", "at": [2, 2]}],
        "zones": [{"id": "z1", "shape": "circle", "center": [5, 5], "radius": 2, "tags": ["ice"]}],
    }
    write(with_map, "maps/ravine.json", {**MAP, "floors": [floor]})
    write(with_map, "props/forest.json", entries([{**PROPS[0], "tags": ["stone"]}]))

    assert problems(with_map) == (
        "props 'rock': a tag 'stone' não existe",
        "maps 'ravine': a tag 'ice' não existe",
        "maps 'ravine': o prop 'boulder' não existe",
        "maps 'ravine': o prop 'barrel' não existe",
        "maps 'ravine': a chave de texto 'map.ravine.cave' não existe",
    )


def test_unused_texts_only_look_at_the_namespaces_of_data(data: Path) -> None:
    write(data, "text/pt_br.json", {**TEXTS, "tag.ice.name": "Gelo", "title.quit": "Sair"})

    assert unused_texts(load(data)) == ["tag.ice.name"]


NPC = {
    "id": "hermit",
    "name_key": "npc.hermit.name",
    "portrait": "portraits/npc/hermit",
    "home_map": "ravine",
    "points": {"work": "work_1"},
    "dialogue": "hermit",
}
DIALOGUE = {
    "id": "hermit",
    "start": "hello",
    "nodes": [{"id": "hello", "lines": [{"text_key": "hermit.hello"}]}],
}


@pytest.fixture
def with_npc(with_map: Path) -> Path:
    floor = {**MAP["floors"][0], "points": [{"id": "work_1", "kind": "work", "at": [3, 3]}]}
    write(with_map, "maps/ravine.json", {**MAP, "floors": [floor]})
    write(with_map, "npcs/forest.json", entries([NPC]))
    write(with_map, "dialogues/hermit.json", entries([DIALOGUE]))
    texts = {**TEXTS, "map.ravine.ground": "Chão", "npc.hermit.name": "Odo", "hermit.hello": "Oi."}
    write(with_map, "text/pt_br.json", texts)
    return with_map


def test_loads_residents_and_dialogues(with_npc: Path) -> None:
    content = load(with_npc)

    assert content.npcs["hermit"].points == {"work": "work_1"}
    assert content.dialogues["hermit"].start == "hello"


def test_a_resident_cites_a_map_its_points_and_a_dialogue_that_exist(with_npc: Path) -> None:
    lost = {**NPC, "id": "lost", "home_map": "cave", "name_key": "npc.hermit.name"}
    wrong = {**NPC, "id": "wrong", "points": {"work": "bed_1"}, "dialogue": "nobody"}
    write(with_npc, "npcs/forest.json", entries([NPC, lost, wrong]))

    assert problems(with_npc) == (
        "npcs 'lost': o mapa 'cave' não existe",
        "npcs 'wrong': o diálogo 'nobody' não existe",
        "npcs 'wrong': o mapa 'ravine' não tem o ponto 'bed_1' (work)",
    )


def test_dialogue_texts_must_exist(with_npc: Path) -> None:
    node = {
        "id": "hello",
        "lines": [{"text_key": "hermit.hello"}],
        "choices": [{"text_key": "hermit.bye", "unavailable_key": "hermit.why", "when": []}],
    }
    write(with_npc, "dialogues/hermit.json", entries([{**DIALOGUE, "nodes": [node]}]))

    assert problems(with_npc) == (
        "dialogues 'hermit': a chave de texto 'hermit.bye' não existe",
        "dialogues 'hermit': a chave de texto 'hermit.why' não existe",
    )


def test_a_cover_cannot_be_a_fixed_asset(with_map: Path) -> None:
    write(with_map, "props/forest.json", entries([{**PROPS[0], "cover": True}]))

    assert problems(with_map) == (
        "maps 'ravine': a cobertura 'rock' precisa ser objeto vivo, não asset fixo",
    )


def test_the_new_game_map_must_exist(data: Path) -> None:
    write(data, "config/new_game.json", {"map": "forest_village"})

    assert problems(data) == ("config/new_game: o mapa 'forest_village' não existe",)


BRAVE = {
    "id": "brave",
    "name_key": "condition.brave.name",
    "positive": True,
    "duration": "fades",
    "opposite": "burning",
}


def test_an_opposite_must_exist_and_point_back(data: Path) -> None:
    write(data, "conditions/positive.json", entries([BRAVE]))
    write(data, "text/pt_br.json", {**TEXTS, "condition.brave.name": "Corajoso"})

    assert problems(data) == ("conditions 'brave': a oposta 'burning' precisa apontar de volta",)


def test_opposites_join_a_positive_and_a_negative(data: Path) -> None:
    write(data, "conditions/body.json", entries([{**CONDITIONS[0], "opposite": "brave"}]))
    write(data, "conditions/positive.json", entries([{**BRAVE, "positive": False}]))
    write(data, "text/pt_br.json", {**TEXTS, "condition.brave.name": "Corajoso"})

    assert problems(data) == (
        "conditions 'burning': a oposta 'brave' precisa ter o outro sinal",
        "conditions 'brave': a oposta 'burning' precisa ter o outro sinal",
    )


def test_a_creature_cites_a_weapon_and_a_behavior_that_exist(data: Path) -> None:
    creature = {
        "id": "wolf",
        "name_key": "creature.wolf.name",
        "portrait": "portraits/creature/wolf",
        "size": 3,
        "level": 2,
        "limits": {"body": 4, "mind": 3, "spirit": 4},
        "weapon": {"id": "bite", "level": 1},
        "behavior": "hunter",
    }
    write(data, "creatures/beasts.json", entries([creature]))
    write(data, "text/pt_br.json", {**TEXTS, "creature.wolf.name": "Lobo"})

    assert problems(data) == (
        "creatures 'wolf': a arma 'bite' não existe",
        "creatures 'wolf': o comportamento 'hunter' não existe",
    )


def test_an_action_cites_a_condition_that_exists(data: Path) -> None:
    action = {
        "id": "slash",
        "group": "combat",
        "name_key": "action.slash.name",
        "kind": "attack",
        "situation": "strike",
        "attack": "slash",
        "condition": "cut",
    }
    write(data, "actions/combat.json", entries([action]))
    write(data, "text/pt_br.json", {**TEXTS, "action.slash.name": "Cortar"})

    assert problems(data) == ("actions 'slash': a Condição 'cut' não existe",)
