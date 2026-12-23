"""Leitor de `data/` (docs/07): valida tudo ao abrir o jogo e para no primeiro erro de conteúdo.

Os arquivos de definições têm `"schema": 1` e uma lista `"entries"`, validada pelos
modelos do domínio. Um mapa é um arquivo só, com `"schema": 1` e o nome igual ao id.
Os de `config/`, `rules/` e `ui/` são lidos como estão: quem os usa valida.
"""

import json
from collections.abc import Iterator, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from pydantic import TypeAdapter, ValidationError

from zehenya.domain.abilities import AbilityDef
from zehenya.domain.aspects import Support
from zehenya.domain.characters import AspectDef, BackgroundDef, Character, CharacterRules, FlawDef
from zehenya.domain.combat import CombatBook
from zehenya.domain.combat_rules import (
    ActionDef,
    BehaviorDef,
    BossesRules,
    CombatRules,
    CreatureDef,
    WeaponDef,
)
from zehenya.domain.combinations import ApplyCondition, Burst, Combination, RemoveCondition
from zehenya.domain.creation import CreationBook
from zehenya.domain.death import DeathRules, ScarDef
from zehenya.domain.dialogue import DialogueDef
from zehenya.domain.encounters import EncounterDef
from zehenya.domain.evolution import EvolutionBook, EvolutionRules
from zehenya.domain.goals import GoalDef
from zehenya.domain.hands import item_kinds
from zehenya.domain.items import ItemDef
from zehenya.domain.labels import ConditionDef, Entry, TagDef
from zehenya.domain.magic import FormDef, MagicRules
from zehenya.domain.maps import MapDef, PropDef
from zehenya.domain.movement import MovementRules
from zehenya.domain.npcs import NpcDef
from zehenya.domain.story import StoryLabelDef
from zehenya.domain.vocabulary import AllOf, AnyOf, GiveItem, HasBackground, Not, When

SCHEMA = 1
TEXTS = "text/pt_br.json"
FLAWS = "aspects/flaws.json"
DOCUMENT_FOLDERS = ("config", "rules", "ui")


class ContentError(Exception):
    """`content_invalid` (docs/02): cada problema diz o arquivo, ou o id, e o campo."""

    def __init__(self, problems: Sequence[str]) -> None:
        super().__init__("content_invalid:\n" + "\n".join(problems))
        self.problems = tuple(problems)


@dataclass(frozen=True)
class ContentRepository:
    """Tudo o que foi lido de `data/`. Não muda durante o jogo. `scars`: as Cicatrizes,
    Defeitos que só a Rolagem de Morte dá; `story_labels`: os Rótulos do PE; `goals`: os
    modelos de Objetivo."""

    tags: Mapping[str, TagDef]
    conditions: Mapping[str, ConditionDef]
    combinations: tuple[Combination, ...]
    forms: Mapping[str, FormDef]
    actions: Mapping[str, ActionDef]
    weapons: Mapping[str, WeaponDef]
    creatures: Mapping[str, CreatureDef]
    behaviors: Mapping[str, BehaviorDef]
    props: Mapping[str, PropDef]
    maps: Mapping[str, MapDef]
    npcs: Mapping[str, NpcDef]
    encounters: Mapping[str, EncounterDef]
    dialogues: Mapping[str, DialogueDef]
    aspects: Mapping[str, AspectDef]
    flaws: Mapping[str, FlawDef]
    backgrounds: Mapping[str, BackgroundDef]
    items: Mapping[str, ItemDef]
    abilities: Mapping[str, AbilityDef]
    scars: Mapping[str, ScarDef]
    story_labels: Mapping[str, StoryLabelDef]
    goals: Mapping[str, GoalDef]
    texts: Mapping[str, str]
    documents: Mapping[str, Any]

    @property
    def every_flaw(self) -> dict[str, FlawDef]:
        """Os Defeitos da criação e os das Cicatrizes: os que uma ficha pode ter."""
        return {**self.flaws, **self.scars}

    def document(self, name: str) -> Any:  # noqa: ANN401  (JSON livre, validado por quem usa)
        """Um arquivo de `config/` ou `ui/`, pelo caminho sem extensão: `"config/palette"`."""
        return self.documents[name]

    def definitions(self) -> Iterator[tuple[str, Entry]]:
        """Toda definição, com o nome do seu tipo."""
        for kind, entries in (
            ("tags", self.tags.values()),
            ("conditions", self.conditions.values()),
            ("combinations", self.combinations),
            ("forms", self.forms.values()),
            ("actions", self.actions.values()),
            ("weapons", self.weapons.values()),
            ("creatures", self.creatures.values()),
            ("behaviors", self.behaviors.values()),
            ("props", self.props.values()),
            ("maps", self.maps.values()),
            ("npcs", self.npcs.values()),
            ("encounters", self.encounters.values()),
            ("dialogues", self.dialogues.values()),
            ("aspects", self.aspects.values()),
            ("flaws", self.flaws.values()),
            ("backgrounds", self.backgrounds.values()),
            ("items", self.items.values()),
            ("abilities", self.abilities.values()),
            ("scars", self.scars.values()),
            ("story", self.story_labels.values()),
            ("goals", self.goals.values()),
        ):
            for entry in entries:
                yield kind, entry


def load(data: Path) -> ContentRepository:
    """Lê e confere `data/`. Com qualquer problema, levanta `ContentError` com todos."""
    reader = _Reader(data)
    content = ContentRepository(
        tags=reader.definitions("tags/tags.json", TagDef),
        conditions=reader.definitions("conditions/*.json", ConditionDef),
        combinations=tuple(reader.definitions("tags/combinations.json", Combination).values()),
        forms=reader.definitions("magic/*.json", FormDef),
        actions=reader.definitions("actions/*.json", ActionDef),
        weapons=reader.definitions("items/weapons.json", WeaponDef),
        creatures=reader.definitions("creatures/*.json", CreatureDef),
        behaviors=reader.definitions("behaviors/*.json", BehaviorDef),
        props=reader.definitions("props/*.json", PropDef),
        maps=reader.maps("maps/*.json"),
        npcs=reader.definitions("npcs/*.json", NpcDef),
        encounters=reader.definitions("encounters/*.json", EncounterDef),
        dialogues=reader.definitions("dialogues/*.json", DialogueDef),
        aspects=reader.definitions("aspects/*.json", AspectDef, skip=FLAWS),
        flaws=reader.definitions(FLAWS, FlawDef),
        backgrounds=reader.definitions("backgrounds/*.json", BackgroundDef),
        items=reader.definitions("items/items.json", ItemDef),
        abilities=reader.definitions("abilities/*.json", AbilityDef),
        scars=reader.definitions("scars/*.json", ScarDef),
        story_labels=reader.definitions("story/*.json", StoryLabelDef),
        goals=reader.definitions("goals/*.json", GoalDef),
        texts=reader.texts(),
        documents=reader.documents(),
    )
    # Ids só se conferem com o formato certo: um arquivo ilegível faria cada citação dele
    # parecer órfã.
    problems = [*reader.problems, *reader.unread()] or _missing_ids(content)
    if problems:
        raise ContentError(problems)
    return content


def combat_book(content: ContentRepository) -> CombatBook:
    """O que o combate lê, com as regras de `rules/` já validadas."""
    movement = MovementRules.model_validate(content.document("rules/movement"))
    characters = character_rules(content)
    return CombatBook(
        rules=CombatRules.model_validate(content.document("rules/combat")),
        bosses=BossesRules.model_validate(content.document("rules/bosses")),
        actions=content.actions,
        weapons=content.weapons,
        conditions=content.conditions,
        tags=content.tags,
        combinations=content.combinations,
        forms=content.forms,
        magic=MagicRules.model_validate(content.document("rules/magic")),
        behaviors=content.behaviors,
        fall_power=movement.fall_power_per_floor,
        aspects=content.aspects,
        flaws=content.every_flaw,
        backgrounds=content.backgrounds,
        items=content.items,
        abilities=content.abilities,
        background_bonus=characters.background_bonus,
        species=characters.species,
        death=death_rules(content),
        story_labels=content.story_labels,
    )


def death_rules(content: ContentRepository) -> DeathRules:
    return DeathRules.model_validate(content.document("rules/death"))


def character_rules(content: ContentRepository) -> CharacterRules:
    return CharacterRules.model_validate(content.document("rules/characters"))


def evolution_book(content: ContentRepository) -> EvolutionBook:
    """O que a evolução lê (docs/06 §5)."""
    return EvolutionBook(
        rules=EvolutionRules.model_validate(content.document("rules/evolution")),
        aspects=content.aspects,
        forms=content.forms,
        abilities=content.abilities,
        ability_levels=character_rules(content).ability_levels,
        flaws=content.flaws,
        goals=content.goals,
        characters=character_rules(content),
    )


def creation_book(content: ContentRepository) -> CreationBook:
    """O que a criação de personagem lê."""
    return CreationBook(
        rules=character_rules(content),
        aspects=content.aspects,
        flaws=content.flaws,
        backgrounds=content.backgrounds,
        items=content.items,
        forms=content.forms,
        kinds=item_kinds(content.items, content.weapons),
        abilities=content.abilities,
        story_points=evolution_book(content).rules.starting_story_points,
        theme_names={
            a.archetype: content.texts.get(f"archetype.{a.archetype}.name", a.archetype)
            for a in content.aspects.values()
        },
    )


def starting_party(content: ContentRepository) -> tuple[tuple[Character, ...], int]:
    """O grupo de teste e as Pratas dele, de `config/test_party.json`: o do `--map`, do
    teste do editor e dos saves sem fichas. O nome vem da chave de texto."""
    raw = content.document("config/test_party")
    members = tuple(
        Character.model_validate(
            {key: value for key, value in member.items() if key != "name_key"}
            | {"name": content.texts[member["name_key"]]}
        )
        for member in raw["members"]
    )
    return members, int(raw.get("silver", 0))


def text_keys(content: ContentRepository) -> set[str]:
    """As chaves de texto citadas pelas definições: todo campo terminado em `_key`."""
    return {key for _, entry in content.definitions() for key in _keys(entry.model_dump())}


def unused_texts(content: ContentRepository) -> list[str]:
    """Chaves que ninguém cita, só nos espaços de nomes dos dados (`tag.`, `condition.`…).

    Os textos da interface (`title.`) são pedidos pelo código e ficam de fora.
    """
    used = text_keys(content)
    spaces = {key.split(".")[0] for key in used}
    return sorted(k for k in content.texts if k.split(".")[0] in spaces and k not in used)


class _Reader:
    def __init__(self, data: Path) -> None:
        self.data = data
        self.problems: list[str] = []
        self._read: set[Path] = set()

    def definitions[M: Entry](
        self, pattern: str, model: type[M], *, skip: str | None = None
    ) -> dict[str, M]:
        """`skip`: um arquivo da pasta que tem outro leitor, como o `flaws.json`."""
        result: dict[str, M] = {}
        for path in sorted(self.data.glob(pattern)):
            if skip is not None and self._name(path) == skip:
                continue
            raw = self._json(path)
            if raw is None:
                continue
            where = self._name(path)
            if not (
                isinstance(raw, dict)
                and raw.keys() == {"schema", "entries"}
                and raw["schema"] == SCHEMA
                and isinstance(raw["entries"], list)
            ):
                self.problems.append(f'{where}: precisa de "schema": {SCHEMA} e de "entries"')
                continue
            for index, item in enumerate(raw["entries"]):
                entry = self._validate(model, item, f"{where}: entries[{index}].")
                if entry is None:
                    continue
                if entry.id in result:
                    self.problems.append(f"{where}: id '{entry.id}' repetido")
                result[entry.id] = entry
        return result

    def maps(self, pattern: str) -> dict[str, MapDef]:
        """Um mapa por arquivo: o nome do arquivo é o id, então nenhum se repete."""
        result: dict[str, MapDef] = {}
        for path in sorted(self.data.glob(pattern)):
            raw = self._json(path)
            if raw is None:
                continue
            where = self._name(path)
            if not (isinstance(raw, dict) and raw.get("schema") == SCHEMA):
                self.problems.append(f'{where}: precisa de "schema": {SCHEMA}')
                continue
            fields = {key: value for key, value in raw.items() if key != "schema"}
            parsed = self._validate(MapDef, fields, f"{where}: ")
            if parsed is None:
                continue
            if parsed.id != path.stem:
                self.problems.append(f"{where}: o nome do arquivo precisa ser o id ('{parsed.id}')")
                continue
            result[parsed.id] = parsed
        return result

    def texts(self) -> dict[str, str]:
        raw = self._json(self.data / TEXTS)
        try:
            return TypeAdapter(dict[str, str]).validate_python(raw)
        except ValidationError:
            self.problems.append(f"{TEXTS}: precisa ser um objeto de chave e texto")
            return {}

    def documents(self) -> dict[str, Any]:
        result: dict[str, Any] = {}
        for folder in DOCUMENT_FOLDERS:
            for path in sorted((self.data / folder).glob("*.json")):
                result[self._name(path).removesuffix(".json")] = self._json(path)
        return result

    def unread(self) -> list[str]:
        """JSON fora de qualquer leitor: uma pasta com nome errado, por exemplo."""
        stray = sorted(set(self.data.rglob("*.json")) - self._read)
        return [f"{self._name(path)}: nenhum leitor para este arquivo" for path in stray]

    def _validate[M: Entry](self, model: type[M], item: object, prefix: str) -> M | None:
        try:
            return model.model_validate(item)
        except ValidationError as error:
            for e in error.errors():
                field = ".".join(str(part) for part in e["loc"])
                self.problems.append(f"{prefix}{field}: {e['msg']}")
            return None

    def _json(self, path: Path) -> Any:  # noqa: ANN401  (fronteira com o JSON)
        self._read.add(path)
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as error:
            self.problems.append(f"{self._name(path)}: JSON inválido ({error})")
            return None

    def _name(self, path: Path) -> str:
        return path.relative_to(self.data).as_posix()


def _missing_ids(content: ContentRepository) -> list[str]:
    """Ids e chaves de texto citados que não existem (docs/07, itens 2 e 3)."""
    problems = []
    for kind, entry in content.definitions():
        tags: tuple[str | None, ...] = ()
        conditions: tuple[str, ...] = ()
        props: tuple[str, ...] = ()
        if isinstance(entry, AspectDef):
            tags = (
                *_support_tags(entry.supports),
                *entry.adds,
                *(t for a in entry.applies for t in a.only_if),
            )
            conditions = tuple(applied.condition for applied in entry.applies)
            problems += _weapon_problems(f"aspects '{entry.id}'", entry.supports, content)
        elif isinstance(entry, FlawDef):
            tags = tuple(t for check in entry.when for t in check.tags)
            conditions = tuple(c for check in entry.when for c in check.conditions)
            if isinstance(entry, ScarDef):
                tags += entry.tags
                if entry.id in content.flaws:
                    problems.append(f"scars '{entry.id}': o id é também de um Defeito")
        elif isinstance(entry, DialogueDef):
            problems += _dialogue_problems(entry, content)
        elif isinstance(entry, StoryLabelDef):
            tags = entry.tags
            conditions = (entry.condition,) if entry.condition else ()
        elif isinstance(entry, BackgroundDef):
            tags = _support_tags(entry.supports)
            problems += _weapon_problems(f"backgrounds '{entry.id}'", entry.supports, content)
            problems += [
                f"backgrounds '{entry.id}': o item '{i}' não existe"
                for i in entry.items
                if i not in content.items
            ]
        elif isinstance(entry, ItemDef):
            tags = (*entry.tags, *(t for label in entry.labels for t in label.tags))
            if entry.treats is not None:
                tags += entry.treats.tags
            if entry.throw is not None:
                tags += entry.throw.tags
                conditions = (entry.throw.condition,)
            if entry.trap is not None:
                conditions += (entry.trap.condition,)
            if entry.weapon is not None and entry.weapon not in content.weapons:
                problems.append(f"items '{entry.id}': a arma '{entry.weapon}' não existe")
        elif isinstance(entry, AbilityDef):
            conditions = (entry.failure.condition,) if entry.failure else ()
        elif isinstance(entry, ConditionDef):
            tags = (*entry.tags, *entry.treated_by)
            problems += _opposite_problems(entry, content)
        elif isinstance(entry, ActionDef):
            tags = entry.tags
            conditions = (entry.condition,) if entry.condition else ()
        elif isinstance(entry, WeaponDef):
            tags = entry.tags
        elif isinstance(entry, CreatureDef):
            boss = entry.boss
            phases = boss.phases if boss else ()
            lair = boss.lair if boss else ()
            flaws = boss.flaws if boss else ()
            tags = (
                *entry.tags,
                *(phase.counts for phase in phases),
                *(t for label in lair for t in label.tags),
                *(t for flaw in flaws for t in flaw.tags),
            )
            conditions = (
                *(gain.condition for phase in phases for gain in phase.gains),
                *(label.condition for label in lair if label.condition),
            )
            problems += _creature_problems(entry, content)
        elif isinstance(entry, Combination):
            bursts = [e for e in entry.effects if isinstance(e, Burst)]
            tags = (entry.incoming, entry.present, *(t for b in bursts for t in b.tags))
            effects = (
                e for e in entry.effects if isinstance(e, ApplyCondition | RemoveCondition | Burst)
            )
            conditions = tuple(e.condition for e in effects)
        elif isinstance(entry, FormDef):
            methods = entry.methods.values()
            tags = tuple(dict.fromkeys((*entry.tags, *(t for m in methods for t in m.tags))))
            conditions = tuple(dict.fromkeys(s.condition for m in methods for s in m.split))
        elif isinstance(entry, PropDef):
            tags = entry.tags
        elif isinstance(entry, MapDef):
            tags = tuple(tag for f in entry.floors for zone in f.zones for tag in zone.tags)
            props = tuple(
                prop
                for f in entry.floors
                for prop in (*(s.prop for s in f.stamps), *(p.prop for p in f.props))
            )
        owner = f"{kind} '{entry.id}'"
        problems += [
            f"{owner}: a tag '{t}' não existe" for t in tags if t and t not in content.tags
        ]
        problems += [
            f"{owner}: a Condição '{c}' não existe"
            for c in conditions
            if c not in content.conditions
        ]
        problems += [
            f"{owner}: o prop '{p}' não existe"
            for p in dict.fromkeys(props)
            if p not in content.props
        ]
        if isinstance(entry, MapDef):
            problems += [
                f"{owner}: o item '{i}' do objeto '{p.id}' não existe"
                for f in entry.floors
                for p in f.props
                for i in p.items
                if i not in content.items
            ]
            problems += [
                f"{owner}: a cobertura '{stamp.prop}' precisa ser objeto vivo, não asset fixo"
                for f in entry.floors
                for stamp in f.stamps
                if stamp.prop in content.props and content.props[stamp.prop].cover
            ]
        if isinstance(entry, NpcDef):
            problems += _npc_problems(entry, content)
        if isinstance(entry, EncounterDef):
            problems += _encounter_problems(entry, content)
        problems += [
            f"{owner}: a chave de texto '{k}' não existe"
            for k in sorted(_keys(entry.model_dump()))
            if k not in content.texts
        ]
    death = content.documents.get("rules/death")
    if isinstance(death, dict) and death.get("mourning") not in content.conditions:
        problems.append(f"rules/death: a Condição '{death.get('mourning')}' não existe")
    new_game = content.documents.get("config/new_game")
    if isinstance(new_game, dict) and new_game.get("map") not in content.maps:
        problems.append(f"config/new_game: o mapa '{new_game.get('map')}' não existe")
    return problems


def _support_tags(supports: Sequence[Support]) -> tuple[str, ...]:
    """As tags que os filtros citam: da ação, de quem está do outro lado e do chão."""
    return tuple(t for s in supports for t in (*s.tags, *s.targets, *s.places))


def _weapon_problems(
    owner: str, supports: Sequence[Support], content: ContentRepository
) -> list[str]:
    weapons = dict.fromkeys(w for s in supports for w in s.weapons)
    return [f"{owner}: a arma '{w}' não existe" for w in weapons if w not in content.weapons]


def _opposite_problems(condition: ConditionDef, content: ContentRepository) -> list[str]:
    """O par de opostas existe, aponta de volta e junta uma positiva com uma negativa."""
    if condition.opposite is None:
        return []
    owner = f"conditions '{condition.id}'"
    other = content.conditions.get(condition.opposite)
    if other is None:
        return [f"{owner}: a oposta '{condition.opposite}' não existe"]
    if other.opposite != condition.id:
        return [f"{owner}: a oposta '{other.id}' precisa apontar de volta"]
    if other.positive == condition.positive:
        return [f"{owner}: a oposta '{other.id}' precisa ter o outro sinal"]
    return []


def _dialogue_problems(dialogue: DialogueDef, content: ContentRepository) -> list[str]:
    """Os itens que as escolhas dão e os Backgrounds a que as falas reagem existem."""
    owner = f"dialogues '{dialogue.id}'"
    whens: list[When] = []
    found: list[str] = []
    for node in dialogue.nodes:
        whens += [w for line in node.lines for w in line.when]
        for choice in node.choices:
            whens += choice.when
            found += [
                f"{owner}: o item '{e.item}' não existe"
                for e in choice.effects
                if isinstance(e, GiveItem) and e.item not in content.items
            ]
    while whens:
        when = whens.pop()
        if isinstance(when, AllOf | AnyOf):
            whens += when.conditions
        elif isinstance(when, Not):
            whens.append(when.condition)
        elif isinstance(when, HasBackground) and when.background not in content.backgrounds:
            found.append(f"{owner}: o Background '{when.background}' não existe")
    return found


def _creature_problems(creature: CreatureDef, content: ContentRepository) -> list[str]:
    owner = f"creatures '{creature.id}'"
    found = []
    if creature.weapon.id not in content.weapons:
        found.append(f"{owner}: a arma '{creature.weapon.id}' não existe")
    if creature.behavior not in content.behaviors:
        found.append(f"{owner}: o comportamento '{creature.behavior}' não existe")
    traits = creature.boss.traits if creature.boss else ()
    found += [
        f"{owner}: o saque '{trait.loot}' não existe"
        for trait in traits
        if trait.loot is not None and trait.loot not in content.items
    ]
    return found


def _npc_problems(npc: NpcDef, content: ContentRepository) -> list[str]:
    """O mapa de casa, os pontos dele (do tipo certo) e o diálogo existem."""
    owner = f"npcs '{npc.id}'"
    if npc.dialogue is not None and npc.dialogue not in content.dialogues:
        found = [f"{owner}: o diálogo '{npc.dialogue}' não existe"]
    else:
        found = []
    home = content.maps.get(npc.home_map)
    if home is None:
        return [*found, f"{owner}: o mapa '{npc.home_map}' não existe"]
    kinds = {point.id: point.kind for floor in home.floors for point in floor.points}
    for kind, point_id in npc.points.items():
        if kinds.get(point_id) != kind:
            found.append(f"{owner}: o mapa '{home.id}' não tem o ponto '{point_id}' ({kind})")
    return found


def _encounter_problems(encounter: EncounterDef, content: ContentRepository) -> list[str]:
    """O mapa e as criaturas existem, e cada um está num andar do mapa."""
    owner = f"encounters '{encounter.id}'"
    found = [
        f"{owner}: a criatura '{member.creature}' não existe"
        for member in encounter.members
        if member.creature not in content.creatures
    ]
    game_map = content.maps.get(encounter.map)
    if game_map is None:
        return [*found, f"{owner}: o mapa '{encounter.map}' não existe"]
    found += [
        f"{owner}: o mapa '{game_map.id}' não tem o andar {member.floor + 1}"
        for member in encounter.members
        if member.floor >= len(game_map.floors)
    ]
    return found


def _keys(value: object) -> Iterator[str]:
    if isinstance(value, dict):
        for name, item in value.items():
            if isinstance(name, str) and name.endswith("_key") and isinstance(item, str):
                yield item
            else:
                yield from _keys(item)
    elif isinstance(value, list | tuple):
        for item in value:
            yield from _keys(item)
