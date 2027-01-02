"""One room as a place to put things: what is in the way, what still fits, and whether people can walk past it."""
import heapq
from dataclasses import dataclass, field
from ..geometry import build
from ..geometry.plot import OPPOSITE, mm
from ..schemas.plan import Plan, Room

Rect = tuple[int, int, int, int]              # x0, y0, x1, y1
LANDING = 900                                 # free floor in front of a lift
ENTRY = 600                                   # floor kept free inside every doorway


def hits(a: Rect, b: Rect) -> bool:
    return a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]


def inside(a: Rect, b: Rect) -> bool:
    return a[0] >= b[0] and a[1] >= b[1] and a[2] <= b[2] and a[3] <= b[3]


@dataclass
class Way:
    """A door or opening as seen from this room. a and b are along the wall, from its west or south end."""
    id: str
    wall: str
    a: int
    b: int
    to: str | None                            # room on the other side
    leaf: Rect | None                         # floor swept by the door, when it opens into this room
    hinge_low: bool
    gate: bool


@dataclass
class Spot:
    """A thing in a place that suits it."""
    kind: str
    style: str
    wall: str
    at: int                                   # along the wall
    gap: int                                  # away from the wall
    w: int
    d: int
    h: int
    bodies: tuple[Rect, ...]
    zones: tuple[Rect, ...]                   # floor that has to stay free to use it
    cost: float
    solid: bool = True
    more: dict = field(default_factory=dict)


class Space:
    def __init__(self, plan: Plan, room: Room):
        self.plan, self.room = plan, room
        x, y, w, h = (mm(v) for v in (room.x, room.y, room.w, room.h))
        self.box: Rect = (x, y, x + w, y + h)
        self.ways = [self._way(d) for d in plan.doors if room.id in (d.room, d.to)]
        self.columns = [c for c in ((mm(c.x), mm(c.y), mm(c.x) + mm(c.w), mm(c.y) + mm(c.h)) for c in plan.columns if c.top_floor >= room.floor)
                        if hits(c, self.box)]
        for f in plan.features:               # the lift goes up through every floor
            if f.kind == "lift" and f.w and hits(shaft := (mm(f.x), mm(f.y), mm(f.x) + mm(f.w), mm(f.y) + mm(f.h)), self.box) and room.floor < plan.floors:
                self.columns.append(shaft)
        self.windows = [(w.wall, mm(w.offset), mm(w.offset) + mm(w.width), mm(w.sill), mm(w.sill) + mm(w.height)) for w in plan.windows if w.room == room.id]
        self.entries = [self.rect(v.wall, v.a, 0, v.b - v.a, ENTRY) for v in self.ways]
        self.leaves = [v.leaf for v in self.ways if v.leaf]
        self.landings: list[Rect] = []
        for f in plan.features:               # and people stand in front of its door
            if f.kind == "lift" and f.w and f.wall and room.floor < plan.floors:
                x, y, w, h = (mm(v) for v in (f.x, f.y, f.w, f.h))
                front = {"N": (x, y - LANDING, x + w, y), "S": (x, y + h, x + w, y + h + LANDING), "E": (x - LANDING, y, x, y + h), "W": (x + w, y, x + w + LANDING, y + h)}[f.wall]
                if inside(front, self.box):
                    self.entries.append(front)
                    self.landings.append(front)

    def _way(self, d) -> Way:
        own = d.room == self.room.id
        r = self.room if own else next(q for q in self.plan.rooms if q.id == d.room)
        a, b = (mm(v) for v in build.interval(r, d))
        wall = d.wall if own else OPPOSITE[d.wall]
        low = self.box[0] if wall in "NS" else self.box[1]
        leaf = None
        hinge_low = (d.hinge == "left") == (d.wall in "NW")
        if d.kind == "door" and (d.swing == "in") == own:
            leaf = self.rect(wall, a - low, 0, b - a, b - a)
        return Way(d.id, wall, a - low, b - low, d.to if own else d.room, leaf, hinge_low, d.kind == "gate")

    @property
    def area(self) -> int:
        return (self.box[2] - self.box[0]) * (self.box[3] - self.box[1])

    def span(self, wall: str) -> int:
        return self.box[2] - self.box[0] if wall in "NS" else self.box[3] - self.box[1]

    def deep(self, wall: str) -> int:
        return self.box[3] - self.box[1] if wall in "NS" else self.box[2] - self.box[0]

    def point(self, wall: str, u: int, v: int) -> tuple[int, int]:
        """u along the wall from its west or south end, v into the room."""
        x0, y0, x1, y1 = self.box
        return {"N": (x0 + u, y1 - v), "S": (x0 + u, y0 + v), "E": (x1 - v, y0 + u), "W": (x0 + v, y0 + u)}[wall]

    def rect(self, wall: str, u: int, v: int, w: int, d: int) -> Rect:
        (ax, ay), (bx, by) = self.point(wall, u, v), self.point(wall, u + w, v + d)
        return min(ax, bx), min(ay, by), max(ax, bx), max(ay, by)

    def has_window(self, wall: str, a: int, b: int, top: int = 9999) -> bool:
        """Whether something this tall would stand in front of a window."""
        return any(w == wall and a < q and p < b and top > sill for w, p, q, sill, _ in self.windows)

    def spots(self, kind: str, style: str, w: int, d: int, h: int, front: int, left: int = 0, right: int = 0, *, gap: int = 0, solid: bool = True,
              cost=lambda s: 0.0, walls: str = "NSEW", want: tuple[str, int] | None = None, extra=None, more: dict | None = None, leaf_cost: float | None = None) -> list[Spot]:
        """Every place along the walls where this fits, cheapest first."""
        out = []
        for wall in walls:
            span = self.span(wall)
            if w > span:
                continue
            marks = {0, span - w, (span - w) // 2, left, span - w - right}
            for a, b in self._marks(wall):
                marks |= {a - w, b, a - w - right, b + left}
            marks |= set(range(0, span - w + 1, 150))
            if want and want[0] == wall:
                marks.add(want[1])
            for at in sorted(m for m in marks if 0 <= m <= span - w):
                s = self._spot(kind, style, wall, at, w, d, h, front, left, right, gap, solid, extra, dict(more or {}), leaf_cost)
                if s:
                    s.cost += cost(s) + (0.004 * abs(at - want[1]) - 100 if want and want[0] == wall else 0)
                    out.append(s)
        out.sort(key=lambda s: (round(s.cost, 4), s.wall, s.at))
        return out

    def _marks(self, wall):
        k = 0 if wall in "NS" else 1
        low = self.box[k]
        for r in [*self.leaves, *self.entries, *self.columns]:
            if hits(r, self.rect(wall, 0, 0, self.span(wall), 900)):
                yield r[k] - low, r[k + 2] - low
        for w, a, b, *_ in self.windows:
            if w == wall:
                yield a, b

    def _spot(self, kind, style, wall, at, w, d, h, front, left, right, gap, solid, extra, more, leaf_cost) -> Spot | None:
        for g in (gap, gap + self._bulge(wall, at, w)):
            bodies = [self.rect(wall, at, g, w, d)] + [self.rect(wall, at + u, g + v, ww, dd) for u, v, ww, dd in (extra or [])]
            if any(not inside(b, self.box) for b in bodies) or any(hits(b, c) for b in bodies for c in self.columns):
                continue
            penalty = 0.0
            if any(hits(b, e) for b in bodies for e in self.entries):
                if solid:
                    return None
                penalty += 2
            if any(hits(b, v) for b in bodies for v in self.leaves):
                if leaf_cost is None:
                    return None
                penalty += leaf_cost
            zones = []
            if front:
                zones.append(self.rect(wall, at, g + d, w, front))
            if left:
                zones.append(self.rect(wall, at - left, g, left, d))
            if right:
                zones.append(self.rect(wall, at + w, g, right, d))
            if any(not inside(z, self.box) for z in zones):
                return None
            return Spot(kind, style, wall, at, g, w, d, h, tuple(bodies), tuple(zones), penalty + (0.3 if g > gap else 0), solid, more)
        return None

    def _bulge(self, wall: str, at: int, w: int) -> int:
        """How far pillars stand out from this stretch of wall."""
        strip = self.rect(wall, at, 0, w, 400)
        inner = {"N": lambda c: self.box[3] - c[1], "S": lambda c: c[3] - self.box[1], "E": lambda c: self.box[2] - c[0], "W": lambda c: c[2] - self.box[0]}[wall]
        return max((inner(c) for c in self.columns if hits(c, strip)), default=0)

    def reachable(self, spots: list[Spot], radius: int) -> bool:
        """Whether a person can walk from door to door and up to everything. radius is half the width of the path."""
        step = 50
        x0, y0, x1, y1 = self.box
        nx, ny = (x1 - x0) // step + 1, (y1 - y0) // step + 1
        lo_x, hi_x = -(-radius // step), (x1 - x0 - radius) // step
        full = ((1 << (hi_x + 1)) - 1) & ~((1 << lo_x) - 1) if hi_x >= lo_x else 0
        rows = [full if radius <= j * step <= y1 - y0 - radius else 0 for j in range(ny)]
        for r in [b for s in spots if s.solid for b in s.bodies] + self.columns:
            a, b = max(0, (r[0] - radius - x0) // step + 1), min(nx - 1, -((x0 - r[2] - radius) // step) - 1)
            c, e = max(0, (r[1] - radius - y0) // step + 1), min(ny - 1, -((y0 - r[3] - radius) // step) - 1)
            if a <= b:
                gone = ((1 << (b + 1)) - 1) & ~((1 << a) - 1)
                for j in range(c, e + 1):
                    rows[j] &= ~gone

        def mask(r: Rect) -> list[tuple[int, int]]:
            a, b = max(0, (r[0] - x0) // step), min(nx - 1, (r[2] - x0) // step)
            c, e = max(0, (r[1] - y0) // step), min(ny - 1, (r[3] - y0) // step)
            m = ((1 << (b + 1)) - 1) & ~((1 << a) - 1) if a <= b else 0
            return [(j, m) for j in range(c, e + 1)]

        doors = [mask(self.rect(v.wall, v.a, 0, v.b - v.a, ENTRY)) for v in self.ways]
        if not doors:
            return True
        seen = [0] * ny
        for j, m in doors[0]:
            seen[j] = rows[j] & m
        if not any(seen):
            return False
        moving = True
        while moving:
            moving = False
            for order in (range(ny), range(ny - 1, -1, -1)):
                for j in order:
                    now = seen[j] | (seen[j - 1] if j else 0) | (seen[j + 1] if j + 1 < ny else 0)
                    now &= rows[j]
                    while True:
                        wider = (now | now << 1 | now >> 1) & rows[j]
                        if wider == now:
                            break
                        now = wider
                    if now != seen[j]:
                        seen[j], moving = now, True
        goals = doors[1:] + [mask(r) for r in self.landings] + [[c for z in s.zones for c in mask(z)] for s in spots if s.solid and s.zones]
        if any(not s.solid for s in spots):
            goals += [mask(s.bodies[0]) for s in spots if not s.solid]
        return all(any(seen[j] & m for j, m in g) for g in goals)


def together(a: Spot, b: Spot) -> bool:
    if any(hits(p, q) for p in a.bodies for q in b.bodies):
        return False
    if a.solid and any(hits(p, z) for p in a.bodies for z in b.zones):
        return False
    return not (b.solid and any(hits(q, z) for q in b.bodies for z in a.zones))


def choose(space: Space, wanted: list[list[Spot]], radius: int, pair=lambda a, b: 0.0, keep: int = 150) -> list[Spot] | None:
    """The cheapest set, one from each list, that fits together and leaves room to walk. None when there is none.

    Every list is sorted by cost, so a branch stops as soon as it cannot beat the sets already found.
    """
    sets: list[tuple[float, int, list[Spot]]] = []              # a heap with the worst set on top
    floor = [0.0] * (len(wanted) + 1)
    for i in range(len(wanted) - 1, -1, -1):
        floor[i] = floor[i + 1] + wanted[i][0].cost
    steps = 0

    def go(i: int, got: list[Spot], cost: float) -> None:
        nonlocal steps
        if i == len(wanted):
            entry = (-cost, -steps, got)
            heapq.heappush(sets, entry) if len(sets) < keep else heapq.heappushpop(sets, entry)
            return
        for s in wanted[i]:
            steps += 1
            if steps > 30000 or (len(sets) == keep and cost + s.cost + floor[i + 1] >= -sets[0][0]):
                return
            extra = 0.0
            for g in got:
                p = pair(g, s) if together(g, s) else None
                if p is None:
                    break
                extra += p
            else:
                go(i + 1, [*got, s], cost + s.cost + extra)

    go(0, [], 0.0)
    return next((got for _, _, got in sorted(sets, key=lambda e: (-round(e[0], 4), -e[1])) if space.reachable(got, radius)), None)
