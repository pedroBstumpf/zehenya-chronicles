"""Confere os dados (docs/07, "O que o check_content.py confere").

Uso: `uv run python tools/check_content.py` (sai com erro se algo falhar).

Confere os itens 1 a 3: formato, ids citados e chaves de texto; as chaves sem uso saem
como aviso. Nos mapas, entradas e pontas de ligação num ponto livre e todas alcançáveis
a partir da primeira entrada; um vão mais estreito que um token no caminho aparece aqui
como lugar inalcançável; os integrantes dos bandos de `data/encounters/` também ficam
num ponto livre. Para saber onde há chão, funde os andares, como o jogo ao
abrir o mapa, sem mostrar janela. Nos diálogos, todo nó se alcança do começo e chega a
um fim. Toda tag de Forma de Magia chega em ao menos 2 combinações. As regras do
combate (`rules/combat.json` e `rules/bosses.json`) citam Condições e tags que existem,
e cada chefe tem as Fases da sua categoria. As fichas de `config/test_party.json`
seguem as regras da criação (`rules/characters.json`) e citam itens, Formas e Condições
que existem, também nos espaços de Treino e nos Objetivos; as regras da evolução
(`rules/evolution.json`) valem, e todo modelo de Objetivo que não espera um sistema tem um
alvo que o jogo lista. Os outros itens dependem de dados que ainda não existem e entram com eles.
"""

import os
import sys
from collections import Counter
from pathlib import Path

from pydantic import ValidationError

from zehenya.content.loader import (
    ContentError,
    ContentRepository,
    character_rules,
    evolution_book,
    load,
    starting_party,
    unused_texts,
)
from zehenya.domain.abilities import problems as ability_problems
from zehenya.domain.characters import Character
from zehenya.domain.characters import problems as sheet_problems
from zehenya.domain.combat_rules import BossesRules, CombatRules
from zehenya.domain.dialogue import problems as dialogue_problems
from zehenya.domain.evolution import goal_targets
from zehenya.domain.goals import LISTED
from zehenya.domain.maps import MapDef, Place
from zehenya.domain.movement import MovementRules
from zehenya.domain.navigation import Navigator

ROOT = Path(__file__).resolve().parents[1]


def check(root: Path = ROOT) -> tuple[list[str], list[str]]:
    """Os erros e os avisos, um por linha."""
    try:
        content = load(root / "data")
    except ContentError as error:
        return list(error.problems), []
    warnings = [f"chave de texto sem uso: {key}" for key in unused_texts(content)]
    errors = [
        *check_dialogues(content),
        *check_forms(content),
        *check_combat(content),
        *check_party(content),
        *check_evolution(content),
        *check_maps(content, root / "assets"),
    ]
    return errors, warnings


def check_dialogues(content: ContentRepository) -> list[str]:
    """Nós alcançáveis e com saída (docs/07, "nós de diálogo")."""
    return [
        f"dialogues '{dialogue.id}': {problem}"
        for dialogue in content.dialogues.values()
        for problem in dialogue_problems(dialogue)
    ]


def check_combat(content: ContentRepository) -> list[str]:
    """As regras do combate valem e citam o que existe; os chefes têm as Fases certas e
    não passam do teto de Características Lendárias."""
    try:
        rules = CombatRules.model_validate(content.document("rules/combat"))
        bosses = BossesRules.model_validate(content.document("rules/bosses"))
    except ValidationError as error:
        return [f"rules: {problem['loc']}: {problem['msg']}" for problem in error.errors()]
    conditions = [
        rules.fumble,
        rules.imbue,
        rules.mana,
        rules.fall_condition,
        rules.surprise.condition,
        *rules.consumed_on_attack,
        *rules.consumed_on_reaction,
        *(hazard.condition for hazard in rules.zone_hazards),
        rules.fire_spread.condition,
    ]
    tags = [
        *rules.difficult_tags,
        *rules.hold_tags,
        *rules.lose_action_tags,
        *(part.tag for part in rules.body_parts if part.tag),
        *(hazard.tag for hazard in rules.zone_hazards),
        *(hazard.unless for hazard in rules.zone_hazards if hazard.unless),
        rules.fire_spread.tag,
        rules.fire_spread.fuel,
        rules.steal.tag,
    ]
    problems = [
        f"rules/combat: a Condição '{c}' não existe"
        for c in conditions
        if c not in content.conditions
    ]
    problems += [f"rules/combat: a tag '{t}' não existe" for t in tags if t not in content.tags]
    for creature in content.creatures.values():
        if creature.boss is None:
            continue
        category = bosses.categories[creature.boss.category]
        if len(creature.boss.phases) != category.phases:
            problems.append(f"creatures '{creature.id}': a categoria pede {category.phases} Fases")
        if len(creature.boss.traits) > category.traits:
            problems.append(
                f"creatures '{creature.id}': a categoria tem até {category.traits} "
                "Características Lendárias"
            )
    return problems


def check_party(content: ContentRepository) -> list[str]:
    """As fichas do grupo de teste valem como fichas criadas (docs/06 §2), e os itens
    comuns da criação existem."""
    try:
        rules = character_rules(content)
        party, _ = starting_party(content)
    except (ValidationError, KeyError) as error:
        return [f"config/test_party ou rules/characters: {error}"]
    found = [
        f"rules/characters: o item comum '{i}' não existe"
        for i in rules.starting_items
        if i not in content.items
    ]
    found += [
        f"rules/characters: o item comum '{i}' é um Kit, que tem escolha própria"
        for i in rules.starting_items
        if i in content.items and content.items[i].kit
    ]
    for member in party:
        where = f"config/test_party '{member.id}'"
        found += [
            f"{where}: {problem}"
            for problem in sheet_problems(
                member, rules, content.aspects, content.flaws, content.backgrounds
            )
        ]
        found += [
            f"{where}: {problem}"
            for problem in ability_problems(
                member, content.aspects, content.abilities, rules.ability_levels
            )
        ]
        found += [
            f"{where}: o item '{c.item}' não existe"
            for c in member.items
            if c.item not in content.items
        ]
        found += [
            f"{where}: a Forma '{f}' não existe" for f in member.forms if f not in content.forms
        ]
        found += [
            f"{where}: a Condição '{c.definition}' não existe"
            for c in member.conditions
            if c.definition not in content.conditions
        ]
        slots = [slot for theme in member.themes for slot in theme.training]
        found += [
            f"{where}: o Treino cita o Aspecto '{s.aspect}', que não existe"
            for s in slots
            if s.aspect is not None and s.aspect not in content.aspects
        ]
        found += [
            f"{where}: o Treino cita a Forma '{s.form}', que não existe"
            for s in slots
            if s.form is not None and s.form not in content.forms
        ]
        found += _goal_problems(member, content, where)
    return found


def _goal_problems(member: Character, content: ContentRepository, where: str) -> list[str]:
    """O Objetivo de cada Tema cita um modelo que existe e um alvo que ele aceita."""
    try:
        book = evolution_book(content)
    except ValidationError:
        return []  # `check_evolution` conta o erro das regras.
    found = []
    for theme in member.themes:
        goal = theme.goal
        if goal is None:
            continue
        if goal.model not in content.goals:
            found.append(f"{where}: o Objetivo cita o modelo '{goal.model}', que não existe")
        elif goal.target not in goal_targets(member, goal.model, book):
            found.append(f"{where}: '{goal.target}' não é alvo do modelo '{goal.model}'")
    return found


def check_evolution(content: ContentRepository) -> list[str]:
    """As regras da evolução valem (docs/06 §5), e os modelos de Objetivo que não esperam
    um sistema têm um alvo que o jogo sabe listar."""
    try:
        evolution_book(content)
    except ValidationError as error:
        return [
            f"rules/evolution: {problem['loc']}: {problem['msg']}" for problem in error.errors()
        ]
    return [
        f"goals '{model.id}': o alvo '{model.target}' ainda não tem lista; ponha waits_key"
        for model in content.goals.values()
        if model.waits_key is None and model.target not in LISTED
    ]


def check_forms(content: ContentRepository) -> list[str]:
    """Toda tag de Forma reage em ao menos 2 combinações (docs/06 §1, "Tag nova")."""
    arrivals = Counter(combination.incoming for combination in content.combinations)
    return [
        f"forms '{form.id}': a tag '{tag}' precisa de 2 combinações"
        for form in content.forms.values()
        for tag in form.tags
        if arrivals[tag] < 2
    ]


def check_maps(content: ContentRepository, assets_root: Path) -> list[str]:
    """Entradas e ligações num ponto livre e alcançáveis (docs/07, itens dos mapas)."""
    os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
    os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
    # Só aqui: o resto da ferramenta não precisa do Pygame.
    from zehenya.engine.assets import AssetStore
    from zehenya.engine.canvas import Canvas
    from zehenya.engine.floors import FloorBaker
    from zehenya.presentation.map_view import floor_recipe, map_grounds

    rules = MovementRules.model_validate(content.document("rules/movement"))
    canvas = Canvas("check_content", (64, 64))
    try:
        assets = AssetStore(assets_root, content.document("config/assets")["layers"], canvas)
        baker = FloorBaker(assets, canvas)
        problems = []
        for game_map in content.maps.values():
            recipes = [floor_recipe(f, game_map.size, content.props) for f in game_map.floors]
            grounds = map_grounds(recipes, game_map.size, baker)
            navigator = Navigator(game_map, content.props, grounds, rules.token_radius)
            problems += _map_problems(game_map, navigator)
            problems += [
                f"encounters '{encounter.id}': '{member.creature}' não está num ponto livre "
                f"(andar {member.floor + 1}, {member.at})"
                for encounter in content.encounters.values()
                if encounter.map == game_map.id
                for member in encounter.members
                if not navigator.is_free(member.floor, member.at)
            ]
        return problems
    finally:
        canvas.close()


def _map_problems(game_map: MapDef, navigator: Navigator) -> list[str]:
    places = [(f"a entrada '{name}'", place) for name, place in game_map.entries.items()]
    places += [
        (f"a ponta '{end}' da ligação '{link.id}'", place)
        for link in game_map.links
        for end, place in (("from", link.from_), ("to", link.to))
    ]
    owner = f"maps '{game_map.id}'"
    problems = [
        f"{owner}: {name} não está num ponto livre (andar {place.floor + 1}, {place.at})"
        for name, place in places
        if not navigator.is_free(place.floor, place.at)
    ]
    if problems or not game_map.entries:
        return problems
    first = next(iter(game_map.entries.values()))
    seen = navigator.reachable(Place(floor=first.floor, at=first.at))
    return [
        f"{owner}: {name} não se alcança a partir da primeira entrada"
        for name, place in places
        if navigator.cell_of(place) not in seen
    ]


def main() -> int:
    errors, warnings = check()
    for warning in warnings:
        print(f"aviso: {warning}")
    for error in errors:
        print(error, file=sys.stderr)
    print(f"{len(errors)} problema(s) nos dados." if errors else "Dados em ordem.")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
