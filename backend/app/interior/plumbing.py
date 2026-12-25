"""Water and drain lines. Drain fall follows IS 1742 clause 4.6.1.2; pipe sizes are the usual ones for a house.

Ground-floor drains leave through an outer wall that has open ground beside it, and run round the house to a last
chamber near the road. Upper floors come down in a stack on the same outer walls.
"""
from dataclasses import dataclass
from ..geometry import metrics
from ..geometry.plot import mm
from ..schemas.plan import Plan, Room
from .space import Space, Spot

FALL = 57                                     # 1 in 57 for a 100 mm drain
SOIL, WASTE, SINK, BASIN, COLD, HOT, RISER = 110, 75, 50, 40, 15, 15, 25
LITRES, PEOPLE = 150, 2                       # IS 1172: 150 to 200 litres a head in larger towns. Two people to a bedroom is assumed
NEED = 500                                    # open ground needed beside a wall for a drain
WALL = 230


@dataclass
class Pipe:
    kind: str                                 # soil, waste, drain, cold, hot
    floor: int
    size: int
    points: list[tuple[int, int]]
    room: str | None = None

    @property
    def length(self) -> int:
        return sum(abs(a[0] - b[0]) + abs(a[1] - b[1]) for a, b in zip(self.points, self.points[1:]))


@dataclass
class Mark:
    kind: str                                 # stack, trap, chamber, last_chamber, riser, tank
    floor: int
    x: int
    y: int
    room: str | None = None


@dataclass
class Plumbing:
    pipes: list[Pipe]
    marks: list[Mark]
    fall_mm: int                              # drop along the longest outside drain
    longest_m: float
    tank_litres: int
    people: int
    notes: list[tuple[str, str]]


def _box(plan: Plan, floor: int):
    b = metrics.footprint(plan, floor)
    return (mm(b[0]), mm(b[1]), mm(b[0]) + mm(b[2]), mm(b[1]) + mm(b[3])) if b else None


def _bend(a, b, first: str) -> list[tuple[int, int]]:
    mid = (b[0], a[1]) if first == "x" else (a[0], b[1])
    path = [a, mid, b]
    return [p for i, p in enumerate(path) if i == 0 or p != path[i - 1]]


class Pipes:
    def __init__(self, plan: Plan, spaces: dict[str, Space], spots: dict[str, list[Spot]]):
        self.plan, self.spaces, self.spots = plan, spaces, spots
        self.pipes: list[Pipe] = []
        self.marks: list[Mark] = []
        self.notes: list[tuple[str, str]] = []
        self.ground = _box(plan, 0)
        w, d = mm(plan.plot.width_m), mm(plan.plot.depth_m)
        x0, y0, x1, y1 = self.ground
        self.gaps = {"W": x0, "S": y0, "E": w - x1, "N": d - y1}
        self.off = {s: min(500, g // 2) for s, g in self.gaps.items()}
        self.road = plan.plot.road_sides[0]
        self.stacks: list[tuple[str, int, int, int]] = []       # side, x, y on the outer face, size

    def leave(self, r: Room, x: int, y: int) -> tuple[str, int, int] | None:
        """Where a pipe from here goes through the outer wall: the nearest side with open ground beside it."""
        box = _box(self.plan, r.floor)
        best = None
        for side, (px, py, far, same) in {"W": (box[0], y, x - box[0], box[0] == self.ground[0]), "E": (box[2], y, box[2] - x, box[2] == self.ground[2]),
                                          "S": (x, box[1], y - box[1], box[1] == self.ground[1]), "N": (x, box[3], box[3] - y, box[3] == self.ground[3])}.items():
            if self.gaps[side] >= NEED and same and (best is None or far < best[0]):
                best = far, side, px, py
        return best[1:] if best else None

    def room(self, r: Room) -> None:
        sp, spots = self.spaces[r.id], {s.kind: s for s in self.spots[r.id]}
        wet: dict[str, tuple[int, int]] = {}
        for kind in ("toilet", "basin", "shower", "washer"):
            if s := spots.get(kind):
                wet[kind] = sp.point(s.wall, s.at + s.w // 2, s.gap + (100 if kind != "shower" else 0))
        if k := spots.get("counter"):
            w, at = k.more["sink"]
            wet["sink"] = sp.point(w, at + 300, 100)
        if not wet:
            return
        first = wet.get("toilet") or wet.get("shower") or wet.get("sink") or next(iter(wet.values()))
        out = self.leave(r, *first)
        if out is None:
            self.notes.append(("no_way_out", r.id))
            return
        side, sx, sy = out
        f = r.floor
        x0, y0, x1, y1 = sp.box
        if {"W": x0 - sx, "E": sx - x1, "S": y0 - sy, "N": sy - y1}[side] > WALL + 10:
            self.notes.append(("under", r.id))                  # this side of the room has no open ground, so the pipe passes another room
        turn = "y" if side in "EW" else "x"                     # reach the line of the outlet first, then go straight out
        dx, dy = {"E": (1, 0), "W": (-1, 0), "N": (0, 1), "S": (0, -1)}[side]
        shift = (0, 1) if side in "EW" else (1, 0)
        size = SOIL if "toilet" in wet else WASTE
        if "toilet" in wet:
            self.pipes.append(Pipe("soil", f, SOIL, _bend(wet["toilet"], (sx + dx * 100, sy + dy * 100), turn), r.id))
            self.stack(side, sx, sy, SOIL, f, r.id)
        others = {k: v for k, v in wet.items() if k != "toilet"}
        if others:
            trap = None
            if "shower" in others:
                s = spots["shower"]
                trap = sp.point(s.wall, s.at + (150 if s.at > 0 else s.w - 150), s.d - 150)
                self.marks.append(Mark("trap", f, *trap, r.id))
            x, y = trap or others.get("sink") or next(iter(others.values()))
            wx, wy = (sx, y) if side in "EW" else (x, sy)
            if "toilet" in wet and abs(wx - sx) + abs(wy - sy) < 200:
                wx, wy = wx + 200 * shift[0], wy + 200 * shift[1]
            self.pipes.append(Pipe("waste", f, WASTE if trap else SINK, _bend((x, y), (wx + dx * 100, wy + dy * 100), turn), r.id))
            self.stack(side, wx, wy, WASTE, f, r.id)
            for k, p in others.items():
                if trap and k != "shower":
                    self.pipes.append(Pipe("waste", f, BASIN if k == "basin" else SINK, _bend(p, (x, y), "x" if abs(p[0] - x) > abs(p[1] - y) else "y"), r.id))
            size = max(size, WASTE)
        # water comes down outside the same wall
        rx, ry = sx - 250 * shift[0], sy - 250 * shift[1]
        rx, ry = (rx, min(max(ry, y0 + 80), y1 - 80)) if side in "EW" else (min(max(rx, x0 + 80), x1 - 80), ry)
        self.marks.append(Mark("riser", f, rx + dx * 60, ry + dy * 60, r.id))
        for p in wet.values():
            self.pipes.append(Pipe("cold", f, COLD, _bend((rx, ry), p, "y" if side in "EW" else "x"), r.id))
        if s := spots.get("shower"):
            g = sp.point(s.wall, s.at + s.w // 2 + 120, 60)
            for k in ("shower", "basin"):
                if k in wet:
                    q = (wet[k][0] + 60, wet[k][1] + 60)
                    self.pipes.append(Pipe("hot", f, HOT, _bend(g, q, "x" if abs(g[0] - q[0]) > abs(g[1] - q[1]) else "y"), r.id))

    def stack(self, side: str, x: int, y: int, size: int, floor: int, room: str) -> None:
        dx, dy = {"E": (1, 0), "W": (-1, 0), "N": (0, 1), "S": (0, -1)}[side]
        if floor:
            self.marks.append(Mark("stack", floor, x + dx * 100, y + dy * 100, room))
        self.stacks.append((side, x, y, size))

    def outside(self) -> tuple[int, float]:
        """Chambers and the drain round the house to the road side."""
        if not self.stacks:
            return 0, 0
        x0, y0, x1, y1 = self.ground
        ring = {"W": x0 - self.off["W"], "E": x1 + self.off["E"], "S": y0 - self.off["S"], "N": y1 + self.off["N"]}
        w, d = mm(self.plan.plot.width_m), mm(self.plan.plot.depth_m)
        road = self.road
        flat = road in "NS"
        sides = ("W", "E") if flat else ("S", "N")
        lengths = {s: sum(q[0] == s for q in self.stacks) for s in sides}
        end = max(sides, key=lambda s: (lengths[s], s))         # the last chamber stands on the busier side
        last = (ring[end], ring[road]) if flat else (ring[road], ring[end])
        runs, longest = [], 0
        for side, x, y, _ in dict.fromkeys(self.stacks):
            at = {"W": (ring["W"], y), "E": (ring["E"], y), "S": (x, ring["S"]), "N": (x, ring["N"])}[side]
            path = [(x, y), at]
            if side != road and side not in sides:              # behind the house: round the nearer usable side first
                turn = min((s for s in sides if self.gaps[s] >= NEED), key=lambda s: abs(at[0 if flat else 1] - ring[s]), default=None)
                if turn is None:
                    self.notes.append(("no_way_out", "outside"))
                    continue
                corner = (ring[turn], at[1]) if flat else (at[0], ring[turn])
                path += [corner]
                side = turn
            if side in sides:
                path.append((ring[side], ring[road]) if flat else (ring[road], ring[side]))
            path.append(last)
            path = [p for i, p in enumerate(path) if i == 0 or p != path[i - 1]]
            runs.append(path)
            if not any(m.kind == "chamber" and abs(m.x - at[0]) + abs(m.y - at[1]) < 900 for m in self.marks):
                self.marks.append(Mark("chamber", 0, *at))
            longest = max(longest, Pipe("drain", 0, SOIL, path).length)
        edge = {"N": (last[0], d), "S": (last[0], 0), "E": (w, last[1]), "W": (0, last[1])}[road]
        for path in _once([*runs, [last, edge]]):
            self.pipes.append(Pipe("drain", 0, SOIL, path))
        self.marks.append(Mark("last_chamber", 0, *last))
        longest += abs(edge[0] - last[0]) + abs(edge[1] - last[1])
        return round(longest / FALL), round(longest / 1000, 1)

    def tank(self) -> None:
        """The roof tank stands on the stair room, or over a bathroom, where walls carry it."""
        top = self.plan.floors - 1
        t = self.plan.terrace
        gate = None
        if t and t.outside:                                      # keep clear of where the steps arrive
            a, b = t.outside.arrive
            gate = {"W": (t.x, a, t.x, b), "E": (t.x + t.w, a, t.x + t.w, b), "S": (a, t.y, b, t.y), "N": (a, t.y + t.h, b, t.y + t.h)}[t.outside.wall]
        near = None
        rooms = [r for r in self.plan.rooms if r.floor >= top]
        rooms.sort(key=lambda r: -r.floor)
        for kind in ("stair", "bathroom", "kitchen", "hall"):
            for r in rooms:
                if r.type == kind:
                    x0, y0, x1, y1 = self.spaces[r.id].box
                    x, y = (x0 + x1) // 2, (y0 + y1) // 2
                    mark = Mark("tank", r.floor, x, y, r.id)
                    if gate and max(gate[0] * 1000 - x, x - gate[2] * 1000, gate[1] * 1000 - y, y - gate[3] * 1000) < 600 + 900:
                        near = near or mark
                        continue
                    self.marks.append(mark)
                    return
        if near:
            self.marks.append(near)


def _once(paths: list[list[tuple[int, int]]]) -> list[list[tuple[int, int]]]:
    """Straight pieces with nothing drawn twice where runs share a trench."""
    lines: dict[tuple[str, int], list[tuple[int, int]]] = {}
    for path in paths:
        for a, b in zip(path, path[1:]):
            key, lo, hi = (("h", a[1]), a[0], b[0]) if a[1] == b[1] else (("v", a[0]), a[1], b[1])
            lines.setdefault(key, []).append((min(lo, hi), max(lo, hi)))
    out = []
    for (way, at), spans in lines.items():
        spans.sort()
        lo, hi = spans[0]
        for a, b in [*spans[1:], (10**9, 10**9)]:
            if a > hi:
                out.append([(lo, at), (hi, at)] if way == "h" else [(at, lo), (at, hi)])
                lo, hi = a, b
            hi = max(hi, b)
    return out


def pipe(plan: Plan, spaces: dict[str, Space], spots: dict[str, list[Spot]]) -> Plumbing:
    p = Pipes(plan, spaces, spots)
    for r in plan.rooms:
        if r.type in ("bathroom", "kitchen", "dining"):
            p.room(r)
    fall, longest = p.outside()
    p.tank()
    people = max(2, PEOPLE * sum(r.type == "bedroom" for r in plan.rooms))
    return Plumbing(p.pipes, p.marks, fall, longest, people * LITRES, people, p.notes)
