"""Peças de teste compartilhadas pelos testes do domínio."""

from collections import deque

from zehenya.domain.labels import ConditionDef, TagDef
from zehenya.domain.rng import Rng


class FixedRng(Rng):
    """Devolve os dados combinados, na ordem, para o teste saber o resultado."""

    def __init__(self, *faces: int) -> None:
        super().__init__(0)
        self._faces = deque(faces)

    def roll(self, count: int, sides: int) -> tuple[int, ...]:
        return tuple(self._faces.popleft() for _ in range(count))


def tag(id_: str, *situations: str) -> TagDef:
    return TagDef.model_validate({"id": id_, "name_key": f"tag.{id_}", "situations": situations})


def condition(id_: str, **fields: object) -> ConditionDef:
    data: dict[str, object] = {"id": id_, "name_key": f"condition.{id_}", "tags": [id_]}
    data.update(fields)
    return ConditionDef.model_validate(data)


TAGS = {
    t.id: t
    for t in (
        tag("wound"),
        tag("arm", "strike", "shoot", "block", "create"),
        tag("fear", "strike", "talk", "resist"),
        tag("brave", "strike", "talk", "resist"),
        tag("inspired", "talk", "negotiate"),
        tag("aiming", "strike", "shoot"),
        tag("blinded", "strike", "shoot", "perceive"),
        tag("burning"),
        tag("wet"),
        tag("frozen", "walk", "dodge"),
        tag("blessed", "magic", "block", "dodge"),
    )
}

CONDITIONS = {
    c.id: c
    for c in (
        condition("cut_wound", limit="body", tags=["wound"], duration="treat"),
        condition("scared", limit="mind", tags=["fear"], duration="fades", opposite="brave"),
        condition("brave", positive=True, tags=["brave"], duration="fades", opposite="scared"),
        condition("inspired", positive=True, tags=["inspired"], duration="fades"),
        condition("aiming", positive=True, tags=["aiming"], duration="fades"),
        condition("blinded", limit="body", duration="fades"),
        condition("tired", limit="body", tags=["wound"], duration="fades"),
        condition(
            "burning", limit="body", duration="growing", growth={"every": "round", "amount": 2}
        ),
        condition(
            "poisoned",
            limit="body",
            tags=["wound"],
            duration="growing",
            growth={"every": "period", "amount": 1},
        ),
        condition("wet", limit="body", affects_bar=False, duration="fades"),
        condition("frozen", limit="body", affects_bar=False, duration="fades"),
        condition("blessed", positive=True, limit="spirit", duration="fades"),
        condition("hopeful", positive=True, limit="spirit", duration="fades"),
        condition("cursed", limit="spirit", tags=["wound"], duration="treat"),
    )
}
