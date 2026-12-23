"""Saves (docs/07, "Saves"; docs/03, "Segurança"): o progresso do jogador não se perde."""

import json
import os
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest

from zehenya.content import saves
from zehenya.content.loader import load, starting_party
from zehenya.content.saves import (
    AUTO,
    FORMAT_VERSION,
    SaveError,
    SaveFile,
    SaveRepository,
    migrate,
)
from zehenya.domain.maps import Place
from zehenya.domain.rng import Rng
from zehenya.domain.state import GameState, Location, Spot

SLOTS = ("slot_1", "slot_2", "slot_3")
ROOT = Path(__file__).resolve().parents[2]


def save_file(flag: str = "sandbox.gate", seconds: float = 60) -> SaveFile:
    state = GameState(
        flags=frozenset({flag}),
        location=Location(
            map="sandbox", leader="a", members=(Spot(id="a", place=Place(floor=0, at=(1, 2))),)
        ),
    )
    return SaveFile(
        format_version=FORMAT_VERSION,
        game_version="0.0.0",
        saved_at=datetime(2026, 12, 18, 14, 30, tzinfo=UTC),
        play_seconds=seconds,
        rng={"combat": Rng(5).state()},
        state=state,
    )


@pytest.fixture
def repo(tmp_path: Path) -> SaveRepository:
    return SaveRepository(tmp_path / "saves", SLOTS)


def test_what_is_written_reads_back_the_same(repo: SaveRepository) -> None:
    repo.write("slot_1", save_file())

    assert repo.read("slot_1") == save_file()


def test_writing_again_keeps_the_previous_one_as_backup(repo: SaveRepository) -> None:
    repo.write("slot_1", save_file("first"))
    repo.write("slot_1", save_file("second"))

    assert repo.read("slot_1").state.flags == {"second"}
    assert repo.read("slot_1", backup=True).state.flags == {"first"}


def test_a_crash_in_the_middle_of_writing_keeps_the_old_save(
    repo: SaveRepository, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo.write("slot_1", save_file("old"))

    def crash(*_: Any) -> None:
        raise OSError("a energia caiu")

    monkeypatch.setattr(os, "replace", crash)
    with pytest.raises(OSError, match="energia"):
        repo.write("slot_1", save_file("new"))
    monkeypatch.undo()

    assert repo.read("slot_1").state.flags == {"old"}
    repo.write("slot_1", save_file("after"))  # o .tmp que sobrou não atrapalha
    assert repo.read("slot_1").state.flags == {"after"}


def test_an_unreadable_save_is_corrupted_and_offers_the_backup(repo: SaveRepository) -> None:
    repo.write("slot_1", save_file("good"))
    repo.write("slot_1", save_file("newer"))
    repo.path("slot_1").write_text("{ não é json", encoding="utf-8")

    with pytest.raises(SaveError) as error:
        repo.read("slot_1")

    assert error.value.code == "save_corrupted"
    slot = repo.slot("slot_1")
    assert slot.problem == "save_corrupted" and slot.backup is not None
    assert slot.backup.state.flags == {"good"}


def test_a_broken_save_does_not_replace_a_good_backup(repo: SaveRepository) -> None:
    repo.write("slot_1", save_file("good"))
    repo.write("slot_1", save_file("newer"))
    repo.path("slot_1").write_text("estragado", encoding="utf-8")

    repo.write("slot_1", save_file("fresh"))

    assert repo.read("slot_1", backup=True).state.flags == {"good"}


def test_a_save_from_a_newer_version_is_refused(repo: SaveRepository) -> None:
    raw = json.loads(save_file().model_dump_json())
    raw["format_version"] = FORMAT_VERSION + 1
    repo.folder.mkdir(parents=True)
    repo.path("slot_1").write_text(json.dumps(raw), encoding="utf-8")

    assert repo.slot("slot_1").problem == "save_newer"


def test_a_save_too_big_is_refused_before_reading(
    repo: SaveRepository, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo.write("slot_1", save_file())
    monkeypatch.setattr(saves, "MAX_BYTES", 100)

    assert repo.slot("slot_1").problem == "save_corrupted"


def test_unknown_fields_are_refused(repo: SaveRepository) -> None:
    raw = json.loads(save_file().model_dump_json())
    raw["state"]["script"] = "import os"
    repo.folder.mkdir(parents=True)
    repo.path("slot_1").write_text(json.dumps(raw), encoding="utf-8")

    assert repo.slot("slot_1").problem == "save_corrupted"


def test_migrations_run_in_sequence_up_to_the_current_version() -> None:
    def v1_to_v2(raw: dict[str, Any]) -> dict[str, Any]:
        silver = raw.pop("silver")
        return {**raw, "gold": silver}

    def v2_to_v3(raw: dict[str, Any]) -> dict[str, Any]:
        return {**raw, "gold": raw["gold"] * 10}

    raw = {"format_version": 1, "silver": 3}

    migrated = migrate(raw, {1: v1_to_v2, 2: v2_to_v3}, current=3)

    assert migrated == {"format_version": 3, "gold": 30}


def test_a_missing_migration_is_an_error() -> None:
    with pytest.raises(SaveError) as error:
        migrate({"format_version": 1}, {}, current=2)

    assert error.value.code == "save_corrupted"


def test_slots_list_empty_and_used_and_latest_is_the_newest(repo: SaveRepository) -> None:
    old, new = save_file("old"), save_file("new")
    new = new.model_copy(update={"saved_at": datetime(2026, 12, 19, tzinfo=UTC)})
    repo.write("slot_2", new)
    repo.write(AUTO, old)

    listed = {slot.id: slot for slot in repo.slots()}

    assert list(listed) == [AUTO, *SLOTS]
    assert listed["slot_1"].save is None and listed["slot_1"].problem is None
    latest = repo.latest()
    assert latest is not None and latest.state.flags == {"new"}


def test_an_empty_folder_has_no_latest(repo: SaveRepository) -> None:
    assert repo.latest() is None


def test_the_default_folder_is_under_appdata(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("APPDATA", "C:/Users/x/AppData/Roaming")

    assert saves.default_folder() == Path("C:/Users/x/AppData/Roaming/ZehenyaChronicles/saves")


def test_a_save_from_version_1_loads_with_an_empty_party(repo: SaveRepository) -> None:
    raw = json.loads(save_file().model_dump_json())
    raw["format_version"] = 1
    del raw["state"]["party"]
    del raw["state"]["silver"]
    repo.folder.mkdir(parents=True, exist_ok=True)
    repo.path("slot_1").write_text(json.dumps(raw), encoding="utf-8")

    state = repo.read("slot_1").state

    assert state.party == ()
    assert state.silver == 0


def test_a_save_from_version_2_loads_its_party_without_bonds(repo: SaveRepository) -> None:
    party, silver = starting_party(load(ROOT / "data"))
    raw = json.loads(save_file().model_dump_json())
    raw["format_version"] = 2
    raw["state"]["party"] = [
        {k: v for k, v in json.loads(member.model_dump_json()).items() if k != "bonds"}
        for member in party
    ]
    raw["state"]["silver"] = silver
    repo.folder.mkdir(parents=True, exist_ok=True)
    repo.path("slot_1").write_text(json.dumps(raw), encoding="utf-8")

    state = repo.read("slot_1").state

    assert [m.id for m in state.party] == [m.id for m in party]
    assert all(m.bonds == () for m in state.party)


def test_a_save_from_version_4_loads_its_party_at_level_one(repo: SaveRepository) -> None:
    party, _ = starting_party(load(ROOT / "data"))
    new = ("level", "xp", "story_points", "bar_points")
    raw = json.loads(save_file().model_dump_json())
    raw["format_version"] = 4
    members = [json.loads(member.model_dump_json()) for member in party]
    for member in members:
        for key in new:
            del member[key]
        for theme in member["themes"]:
            del theme["training"]
    raw["state"]["party"] = members
    repo.folder.mkdir(parents=True, exist_ok=True)
    repo.path("slot_1").write_text(json.dumps(raw), encoding="utf-8")

    loaded = repo.read("slot_1")

    assert loaded.format_version == FORMAT_VERSION
    state = loaded.state
    assert [(m.level, m.xp, m.story_points, m.bar_points) for m in state.party] == [
        (1, 0, 0, 0)
    ] * 3
    assert all(theme.training == () for m in state.party for theme in m.themes)


def test_a_save_from_version_5_loads_its_party_without_abilities(repo: SaveRepository) -> None:
    party, _ = starting_party(load(ROOT / "data"))
    raw = json.loads(save_file().model_dump_json())
    raw["format_version"] = 5
    members = [json.loads(member.model_dump_json()) for member in party]
    for member in members:
        del member["abilities"]
    raw["state"]["party"] = members
    repo.folder.mkdir(parents=True, exist_ok=True)
    repo.path("slot_1").write_text(json.dumps(raw), encoding="utf-8")

    loaded = repo.read("slot_1")

    assert loaded.format_version == FORMAT_VERSION
    assert all(m.abilities == () for m in loaded.state.party)


def test_a_save_from_version_6_loads_without_marks_and_with_normal_mortality(
    repo: SaveRepository,
) -> None:
    party, _ = starting_party(load(ROOT / "data"))
    raw = json.loads(save_file().model_dump_json())
    raw["format_version"] = 6
    del raw["state"]["mortality"]
    members = [json.loads(member.model_dump_json()) for member in party]
    for member in members:
        del member["marks"]
    raw["state"]["party"] = members
    repo.folder.mkdir(parents=True, exist_ok=True)
    repo.path("slot_1").write_text(json.dumps(raw), encoding="utf-8")

    loaded = repo.read("slot_1")

    assert loaded.format_version == FORMAT_VERSION
    assert loaded.state.mortality == "normal"
    assert all(m.marks == () for m in loaded.state.party)


def test_a_save_from_version_7_loads_its_themes_without_goals(repo: SaveRepository) -> None:
    party, _ = starting_party(load(ROOT / "data"))
    raw = json.loads(save_file().model_dump_json())
    raw["format_version"] = 7
    members = [json.loads(member.model_dump_json()) for member in party]
    for member in members:
        for theme in member["themes"]:
            del theme["goal"]
    raw["state"]["party"] = members
    repo.folder.mkdir(parents=True, exist_ok=True)
    repo.path("slot_1").write_text(json.dumps(raw), encoding="utf-8")

    loaded = repo.read("slot_1")

    assert loaded.format_version == FORMAT_VERSION == 8
    assert all(theme.goal is None for m in loaded.state.party for theme in m.themes)
    assert all(theme.flaw is not None for m in loaded.state.party for theme in m.themes)


@pytest.mark.parametrize(
    "fixture", sorted((ROOT / "tests" / "fixtures" / "saves").glob("*.json")), ids=lambda p: p.stem
)
def test_the_save_of_every_released_version_still_opens(
    repo: SaveRepository, fixture: Path
) -> None:
    # docs/03, "Antes da tag": cada versão lançada deixa um save aqui.
    repo.folder.mkdir(parents=True, exist_ok=True)
    repo.path("slot_1").write_bytes(fixture.read_bytes())

    loaded = repo.read("slot_1")

    assert loaded.format_version == FORMAT_VERSION
    assert loaded.state.location is not None
    assert loaded.state.location.map in load(ROOT / "data").maps
