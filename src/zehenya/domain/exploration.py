"""O grupo andando pelo mapa: líder, seguidores, ligações e queda (docs/14 §3 e §4).

O líder anda pelo WASD ou por um caminho até o ponto clicado. Por onde passa, ele deixa
um **rastro** de pontos; cada seguidor anda por esse rastro, a uma distância fixa de
quem vai na frente. Assim contorna o que o líder contornou, sobe as mesmas escadas e,
se o líder pulou numa abertura, pula atrás dele.

Ligação: ao entrar numa ponta andando (WASD), o token faz a travessia até a outra
ponta, no tempo que a distância e o tipo pedem; o andar muda no meio do caminho.
Pelo caminho do clique e pelo rastro, a ligação é tomada só onde está marcada.

Tudo em metros e segundos, com `dt`. Ninguém aqui sabe de teclas ou de tela.
"""

import math
from collections import deque
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field

from zehenya.domain.maps import Link, Place, Point
from zehenya.domain.movement import (
    CELL,
    MovementRules,
    Obstacle,
    fall_threat,
    move,
    on_low_wall,
)
from zehenya.domain.navigation import Navigator, Waypoint
from zehenya.domain.state import Location, Spot

Direction = tuple[float, float]
LinkEnd = tuple[str, str]  # id da ligação e "from" ou "to"
# Perto o bastante de um ponto do rastro para seguir ao próximo.
ARRIVE = 0.15
# Seguidor parado tanto tempo, ainda longe, refaz o caminho até o líder pelo A*.
STUCK_SECONDS = 1.5
MAX_TRAIL = 2000
MOVED = 1e-6


@dataclass
class Passage:
    """Travessia de uma ligação: de onde saiu até a outra ponta."""

    link: str
    start: Place
    end: Place
    duration: float
    elapsed: float = 0.0

    @property
    def progress(self) -> float:
        return min(self.elapsed / self.duration, 1.0)


@dataclass
class Fall:
    """Queda em andamento: de onde caiu e quantos andares. A tela anima com `progress`."""

    origin: Place
    floors: int
    duration: float
    elapsed: float = 0.0

    @property
    def progress(self) -> float:
        return min(self.elapsed / self.duration, 1.0)


@dataclass(frozen=True)
class Crumb:
    """Um ponto do rastro. `link`: ali se toma a ligação. `jump`: ali se pula, nessa direção."""

    floor: int
    at: Point
    link: str | None = None
    jump: Direction | None = None


@dataclass
class Member:
    """Um token do grupo. `walked`: metros andados, para o balanço do passo."""

    id: str
    floor: int
    at: Point
    passage: Passage | None = None
    fall: Fall | None = None
    walked: float = 0.0
    trail: deque[Crumb] = field(default_factory=deque)
    near: frozenset[LinkEnd] = frozenset()
    stuck: float = 0.0

    @property
    def busy(self) -> bool:
        return self.passage is not None or self.fall is not None

    @property
    def place(self) -> Place:
        return Place(floor=self.floor, at=self.at)


@dataclass(frozen=True)
class Fell:
    """Alguém caiu: a Ameaça é a do docs/14 §3. Quem aplica é a regra de dano (F2-03)."""

    member: str
    floors: int
    threat: int


class Party:
    def __init__(
        self,
        navigator: Navigator,
        rules: MovementRules,
        ids: Sequence[str],
        start: Place,
        places: Mapping[str, Place] | None = None,
    ) -> None:
        """O primeiro id é o líder. Cada um começa no seu lugar de `places`, como num save
        carregado, ou em `start`; sempre no ponto livre mais perto.
        """
        self.navigator = navigator
        self._rules = rules
        places = places or {}

        def placed(member_id: str) -> Member:
            place = places.get(member_id, start)
            # Um andar que o mapa perdeu depois do save vira o mais alto que restou.
            floor = min(place.floor, len(navigator.grounds) - 1)
            at = navigator.nearest_free(floor, place.at) or place.at
            return Member(member_id, floor, at)

        self.members = [placed(member_id) for member_id in ids]
        for member in self.members:
            member.near = self._ends_near(member)
        self._leader = 0
        self._route: deque[Crumb] = deque()
        first = self.members[0]
        self._last_crumb: Crumb = Crumb(first.floor, first.at)
        self._edge_time = 0.0
        self.jump_offer: Direction | None = None
        """Direção de um pulo que espera confirmação (docs/14 §3): o líder empurra a borda."""

    @property
    def leader(self) -> Member:
        return self.members[self._leader]

    @property
    def followers(self) -> list[Member]:
        return [m for i, m in enumerate(self.members) if i != self._leader]

    def select(self, member_id: str) -> None:
        """Troca o líder. Cada um dos outros vai até ele pelo caminho mais curto."""
        index = next(i for i, m in enumerate(self.members) if m.id == member_id)
        if index == self._leader:
            return
        self._leader = index
        self._route.clear()
        self.jump_offer = None
        leader = self.leader
        leader.trail.clear()
        self._last_crumb = Crumb(leader.floor, leader.at)
        for follower in self.followers:
            self._reroute(follower)

    def location(self, map_id: str) -> Location:
        """Onde o grupo está, para o save."""
        return Location(
            map=map_id,
            leader=self.leader.id,
            members=tuple(Spot(id=m.id, place=m.place) for m in self.members),
        )

    def go_to(self, goal: Place) -> bool:
        """O líder vai até `goal` pelo caminho mais curto. False se não há caminho."""
        leader = self.leader
        path = self.navigator.path(leader.place, goal)
        if path is None:
            return False
        self._route = deque(_crumbs(path))
        self.jump_offer = None
        return True

    @property
    def walking(self) -> bool:
        """O líder ainda anda pelo caminho de um clique."""
        return bool(self._route)

    def stop(self) -> None:
        """O líder para onde está, como ao chegar perto do que ia usar."""
        self._route.clear()

    def update(self, dt: float, direction: Direction = (0, 0), running: bool = False) -> list[Fell]:
        """Um passo de `dt` segundos. `direction`: o WASD, que cancela o caminho do clique."""
        for member in self.members:
            self._advance(member, dt)
        leader = self.leader
        speed = self._rules.run_speed if running else self._rules.walk_speed
        events: list[Fell] = []
        if not leader.busy:
            if direction != (0, 0):
                self._route.clear()
                self._steer(leader, direction, speed * dt, dt)
            elif self._route:
                self._edge_time = 0.0
                events += self._follow(leader, self._route, speed * dt, keep=0.0)
            else:
                self._edge_time = 0.0
        self._drop_crumb(leader)
        spacing = self._rules.follow_spacing
        for order, follower in enumerate(self.followers, start=1):
            if follower.busy:
                continue
            behind = self._remaining(follower) - order * spacing
            pace = self._rules.run_speed if behind > 2 * spacing else speed
            before = follower.at
            events += self._follow(follower, follower.trail, pace * dt, keep=order * spacing)
            if behind > ARRIVE and math.dist(before, follower.at) < MOVED and not follower.busy:
                follower.stuck += dt
                if follower.stuck > STUCK_SECONDS:
                    self._reroute(follower)
            else:
                follower.stuck = 0.0
        return events

    def jump(self) -> Fell | None:
        """Confirma o pulo oferecido: o líder cai, e o rastro marca o pulo para os outros."""
        if self.jump_offer is None:
            return None
        direction, self.jump_offer = self.jump_offer, None
        self._edge_time = 0.0
        leader = self.leader
        self._push_crumb(Crumb(leader.floor, leader.at, jump=direction))
        event = self._fall(leader, direction)
        self._push_crumb(Crumb(leader.floor, leader.at))
        return event

    def decline(self) -> None:
        self.jump_offer = None
        self._edge_time = 0.0

    # Movimento.

    def _steer(self, leader: Member, direction: Direction, distance: float, dt: float) -> None:
        """WASD: anda na direção. Empurrar a borda por um tempo oferece o pulo."""
        length = math.hypot(*direction)
        unit = (direction[0] / length, direction[1] / length)
        before = leader.at
        at_edge = self._move(leader, (unit[0] * distance, unit[1] * distance))
        if math.dist(before, leader.at) > MOVED:
            self._edge_time = 0.0
            self.jump_offer = None
        elif at_edge:
            self._edge_time += dt
            if self._edge_time >= self._rules.edge_push_seconds:
                self.jump_offer = unit
        near = self._ends_near(leader)
        entered, leader.near = near - leader.near, near
        if entered:
            link_id, end = min(entered)
            self._start_passage(leader, self._link(link_id), end)

    def _move(self, member: Member, delta: Point) -> bool:
        """Anda, devagar sobre mureta. Devolve se parou na borda de uma abertura."""
        obstacles = self._obstacles(member.floor)
        if on_low_wall(member.at, self.navigator.radius, obstacles):
            delta = (delta[0] * self._rules.low_wall_speed, delta[1] * self._rules.low_wall_speed)
        result = move(
            member.at, delta, self.navigator.radius, obstacles, self.navigator.grounds[member.floor]
        )
        member.walked += math.dist(member.at, result.at)
        member.at = result.at
        return result.at_edge

    def _follow(
        self, member: Member, trail: deque[Crumb], budget: float, keep: float
    ) -> list[Fell]:
        """Anda pelo rastro até `budget` metros, parando a `keep` metros do fim dele."""
        events: list[Fell] = []
        while trail and budget > MOVED and not member.busy:
            crumb = trail[0]
            if crumb.floor != member.floor:
                trail.popleft()  # ficou para trás numa troca de andar
                continue
            gap = math.dist(member.at, crumb.at)
            if gap <= ARRIVE:
                trail.popleft()
                if crumb.link is not None:
                    self._take(member, crumb.link)
                elif crumb.jump is not None:
                    events.append(self._fall(member, crumb.jump))
                continue
            # Com uma ligação ou um pulo pela frente, vai até o fim: não espera no meio.
            hold = 0.0 if any(c.link or c.jump for c in trail) else keep
            room = self._remaining(member, trail) - hold
            if room <= MOVED:
                break
            step = min(budget, gap, room)
            before = member.at
            self._move(
                member,
                ((crumb.at[0] - before[0]) / gap * step, (crumb.at[1] - before[1]) / gap * step),
            )
            travelled = math.dist(before, member.at)
            budget -= step
            if travelled < MOVED:
                break
        member.near = self._ends_near(member) if not member.busy else member.near
        return events

    def _remaining(self, member: Member, trail: Iterable[Crumb] | None = None) -> float:
        """Metros do token até o fim do rastro, no plano."""
        total, here = 0.0, member.at
        for crumb in member.trail if trail is None else trail:
            total += math.dist(here, crumb.at)
            here = crumb.at
        return total

    # Rastro.

    def _drop_crumb(self, leader: Member) -> None:
        last = self._last_crumb
        if leader.busy:
            return
        if leader.floor != last.floor or math.dist(leader.at, last.at) >= CELL:
            self._push_crumb(Crumb(leader.floor, leader.at))

    def _push_crumb(self, crumb: Crumb) -> None:
        self._last_crumb = crumb
        for follower in self.followers:
            follower.trail.append(crumb)
            if len(follower.trail) > MAX_TRAIL:
                self._reroute(follower)

    def _reroute(self, follower: Member) -> None:
        """Caminho novo até o líder, pelo A*: na troca de líder ou quando empaca."""
        follower.stuck = 0.0
        path = self.navigator.path(follower.place, self.leader.place)
        follower.trail = deque(_crumbs(path or []))

    # Ligações e queda.

    def _advance(self, member: Member, dt: float) -> None:
        passage, fall = member.passage, member.fall
        if passage is not None:
            passage.elapsed += dt
            t = passage.progress
            a, b = passage.start.at, passage.end.at
            member.at = (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)
            # O andar (e o foco, se for o líder) muda no meio da passagem (docs/14 §3).
            member.floor = passage.start.floor if t < 0.5 else passage.end.floor
            if t >= 1:
                member.passage = None
                member.near = self._ends_near(member)
        elif fall is not None:
            fall.elapsed += dt
            if fall.progress >= 1:
                member.fall = None
                member.near = self._ends_near(member)

    def _take(self, member: Member, link_id: str) -> None:
        link = self._link(link_id)
        end = "from" if link.from_.floor == member.floor else "to"
        self._start_passage(member, link, end)

    def _start_passage(self, member: Member, link: Link, end: str) -> None:
        if member is self.leader:
            self._push_crumb(Crumb(member.floor, member.at, link=link.id))
        start, arrival = (link.from_, link.to) if end == "from" else (link.to, link.from_)
        planar = math.dist(member.at, arrival.at)
        height = abs(arrival.floor - start.floor) * self._rules.floor_height
        speed = self._rules.walk_speed * self._rules.climb_speed[link.kind]
        member.passage = Passage(
            link.id,
            Place(floor=member.floor, at=member.at),
            arrival,
            duration=math.hypot(planar, height) / speed,
        )
        member.near = frozenset({(link.id, "to" if end == "from" else "from")})

    def _fall(self, member: Member, direction: Direction) -> Fell:
        """Cai pela abertura à frente: no primeiro andar de baixo com chão ali."""
        reach = self.navigator.radius + 2 * CELL
        probe = (member.at[0] + direction[0] * reach, member.at[1] + direction[1] * reach)
        landing = self.navigator.landing(member.floor, probe)
        floors = max(1, member.floor - landing.floor)
        member.fall = Fall(member.place, floors, self._rules.fall_seconds)
        member.floor, member.at = landing.floor, landing.at
        member.near = self._ends_near(member)
        return Fell(member.id, floors, fall_threat(floors, self._rules.fall_power_per_floor))

    def _ends_near(self, member: Member) -> frozenset[LinkEnd]:
        reach = self._rules.link_reach
        return frozenset(
            (link.id, name)
            for link in self.navigator.map.links
            for name, end in (("from", link.from_), ("to", link.to))
            if end.floor == member.floor and math.dist(end.at, member.at) <= reach
        )

    def _link(self, link_id: str) -> Link:
        return next(link for link in self.navigator.map.links if link.id == link_id)

    def _obstacles(self, floor: int) -> Sequence[Obstacle]:
        return self.navigator.obstacles[floor]


def _crumbs(path: Iterable[Waypoint]) -> list[Crumb]:
    return [Crumb(point.floor, point.at, link=point.link) for point in path]
