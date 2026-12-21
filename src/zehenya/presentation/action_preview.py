"""ActionPreview: a prévia do domínio vira as linhas do painel (docs/04, "Regra de ouro").

Antes de confirmar, o jogador vê a chance, o Poder e **cada tag que vai reagir**, com o
motivo; e também distância, alcance, cobertura e andar. Tudo vem de `Battle.preview`,
que usa a mesma conta do `perform`: a prévia nunca mente. Aqui só se escreve.
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from zehenya.domain.combat import Battle, CombatError, Order, TargetPreview
from zehenya.domain.combinations import Combination
from zehenya.domain.grid import distance
from zehenya.domain.rolls import Outcome

# A ordem dos graus no painel, do melhor ao pior; a Falha Crítica soma na Falha.
SHOWN = (Outcome.CRITICAL_SUCCESS, Outcome.SUCCESS, Outcome.PARTIAL, Outcome.FAILURE)
MOST_TARGETS = 3


@dataclass(frozen=True)
class PreviewLine:
    text: str
    color: str = "text"


class ActionPreview:
    def __init__(
        self,
        texts: Mapping[str, str],
        combinations: Sequence[Combination],
        names: Mapping[str, str],
    ) -> None:
        """`names`: id do lutador → nome na tela."""
        self._texts = texts
        self._reasons = {c.id: texts[c.reason_key] for c in combinations}
        self._names = names

    def lines(self, battle: Battle, order: Order, actor_id: str) -> list[PreviewLine]:
        """O painel da ordem. Se ela não vale (fora de alcance, sem linha), diz por quê."""
        text = self._texts
        try:
            previews = battle.preview(order, actor_id)
        except CombatError:
            return [PreviewLine(text["combat.preview.invalid"], "seal_light")]
        if not previews:
            return [PreviewLine(text["combat.preview.no_target"], "parchment_400")]
        lines = [PreviewLine(self._terms(previews[0]), "parchment_200")]
        # Na magia, o Poder escolhido e o bônus de rolagem também entram (docs/06 §14).
        spell = 0
        if battle.book.actions[order.action].kind == "cast":
            spell = order.power + battle.book.magic.roll_bonus
        for preview in previews[:MOST_TARGETS]:
            lines += self._target(battle, actor_id, preview, spell)
        if len(previews) > MOST_TARGETS:
            more = text["combat.preview.more"].format(count=len(previews) - MOST_TARGETS)
            lines.append(PreviewLine(more, "parchment_400"))
        return lines

    def _terms(self, preview: TargetPreview) -> str:
        parts = [f"{self._label(term.key)} {term.value:+d}" for term in preview.terms if term.value]
        return self._texts["combat.preview.with"].format(terms=" · ".join(parts) or "—")

    def _target(
        self, battle: Battle, actor_id: str, preview: TargetPreview, spell: int
    ) -> list[PreviewLine]:
        text = self._texts
        actor, target = battle.fighters[actor_id], battle.fighters[preview.target]
        power = sum(term.value for term in preview.terms) + preview.advantage + spell
        chances = dict(preview.odds)
        chances[Outcome.FAILURE] = chances.get(Outcome.FAILURE, 0) + chances.get(
            Outcome.CRITICAL_FAILURE, 0
        )
        odds = " · ".join(
            f"{text[f'outcome.{outcome}']} {round(100 * chances.get(outcome, 0))}%"
            for outcome in SHOWN
        )
        floors = target.square[0] - actor.square[0]
        place = [
            text["combat.preview.distance"].format(
                squares=distance(
                    actor.square,
                    actor.side_len,
                    target.square,
                    target.side_len,
                    battle.book.rules.floor_squares,
                )
            )
        ]
        if actor is not target and battle.line(actor.id, target.id) == "cover":
            place.append(text["combat.preview.cover"])
        if floors:
            place.append(text["combat.preview.floor"].format(floors=f"{floors:+d}"))
        side = "seal_light" if target.side == actor.side and target.joined else "gold_300"
        found = [
            PreviewLine(
                text["combat.preview.target"].format(
                    name=self._names.get(target.id, target.id),
                    power=power,
                    advantage=f"{preview.advantage:+d}",
                ),
                side,
            ),
            PreviewLine(odds),
            PreviewLine(
                text["combat.preview.expected"].format(value=f"{preview.expected:.1f}")
                + " · "
                + " · ".join(place),
                "parchment_200",
            ),
        ]
        found += [PreviewLine(f"! {self._reasons[c]}", "gold_300") for c in preview.fired]
        return found

    def _label(self, key: str) -> str:
        """O nome de uma parcela: um Aspecto pela chave dele, uma Condição pelo id."""
        return self._texts.get(key) or self._texts.get(f"condition.{key}.name", key)
