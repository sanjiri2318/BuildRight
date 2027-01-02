"""Lights, fans, sockets, switchboards, circuits and wiring lines.

Circuit limits, switch height and wire sizes follow the CPWD General Specifications for Electrical Works, Part 1 (2013).
How many points a room gets is BuildRight's own starting point. Sources: docs/interior_sources.md.
"""
import math
from dataclasses import dataclass, field
from ..schemas.plan import Plan
from ..geometry.plot import OPPOSITE
from .catalog import COUNTER_TOP, STYLES, chosen
from .finishes import feature_wall
from .space import Space, Spot, hits

LIGHT_POINTS, LIGHT_WATTS = 10, 800           # CPWD 3.10(i): most points and load on a light circuit
WIRE = {"light": 1.5, "power": 4.0}           # CPWD 3.12(ii), sq mm
BOARD_Z, SOCKET_Z, COUNTER_Z = 1250, 300, COUNTER_TOP + 230     # CPWD 3.15 and 3.11(vi)(b); 300 mm for sockets is usual practice
HIGH_Z, SLAB_Z = 2200, 2880
CLEAR_Z, DROP_Z, COVE, WALL = 2880, 125, 600, 230   # as in design.py
WATTS = {"light": 20, "downlight": 7, "cove": 10, "porch": 10, "wall_light": 10, "fan": 75, "exhaust": 40, "bell": 10, "socket6": 100, "socket16": 1000, "geyser": 2000, "ac": 1800}
M2 = 1_000_000
LAMPS = ("light", "downlight", "cove", "wall_light", "porch")


@dataclass
class Point:
    id: str
    kind: str                                 # light, downlight, cove, wall_light, porch, fan, exhaust, bell, socket6, socket16, geyser, ac, tv
    room: str
    use: str                                  # what it is for
    x: int
    y: int
    z: int
    wall: str | None = None
    board: str = ""
    circuit: str = ""
    spots: list[tuple[int, int]] = field(default_factory=list)     # lamps that share one switch
    long: int = 0                             # a strip of light, in mm


@dataclass
class Board:
    id: str
    room: str                                 # the room whose points it controls
    at: str                                   # the room it is in
    x: int
    y: int
    wall: str
    kind: str = "main"                        # main or bedside
    has: dict[str, int] = field(default_factory=dict)


@dataclass
class Circuit:
    id: str
    kind: str                                 # light or power
    floor: int
    points: list[str]
    watts: int
    wire: float
    run_m: float = 0


@dataclass
class Electrical:
    points: list[Point]
    boards: list[Board]
    circuits: list[Circuit]
    panels: list[Board]
    lines: list[dict]                         # kind, floor, circuit, points


BEHIND = {"tv": 1810, "bed": 1050}            # how high the screen and the head board cover the wall behind them


def _free(space: Space, spots: list[Spot], wall: str, u: int, z: int, half: int = 110) -> bool:
    """Whether a board or socket can sit at this place on the wall."""
    if u - half < 0 or u + half > space.span(wall):
        return False
    if any(w.wall == wall and w.a - 40 < u + half and w.b + 40 > u - half for w in space.ways):
        return False
    if any(w == wall and a < u + half and b > u - half and sill < z + 250 and head > z for w, a, b, sill, head in space.windows):
        return False
    face = space.rect(wall, u - half, 0, 2 * half, 30)
    if any(hits(face, c) for c in space.columns):
        return False
    return not any(s.solid and (s.wall == wall and s.gap < 100 or s.h > 1700) and max(s.h, BEHIND.get(s.kind, 0)) > z and any(hits(space.rect(wall, u - half, 0, 2 * half, 250), b) for b in s.bodies) for s in spots)


def beside_door(space: Space, spots: list[Spot], way, taken=()) -> tuple[str, int] | None:
    """The handle side of a door first, 150 mm from the opening, then the nearest free wall. Never on top of another board."""
    def clear(wall: str, u: int) -> bool:
        return _free(space, spots, wall, u, BOARD_Z) and not any(w == wall and math.dist(at, space.point(wall, u, 0)) < 230 for w, at in taken)

    latch, other = (way.b + 150, way.a - 150) if way.hinge_low else (way.a - 150, way.b + 150)
    for u in (latch, other):
        if clear(way.wall, u) and (u == latch or not way.leaf):
            return way.wall, u
    px, py = space.point(way.wall, latch, 0)
    best = None
    for wall in "NSEW":
        for u in range(150, space.span(wall) - 149, 50):
            if clear(wall, u) and not any(hits(space.rect(wall, u - 100, 0, 200, 100), v) for v in space.leaves):
                x, y = space.point(wall, u, 0)
                far = abs(x - px) + abs(y - py)
                if best is None or far < best[0]:
                    best = far, wall, u
    return best[1:] if best else None


def grid(space: Space, n: int) -> list[tuple[int, int]]:
    """n points spread along the longer side."""
    x0, y0, x1, y1 = space.box
    if x1 - x0 >= y1 - y0:
        return [(x0 + (x1 - x0) * (2 * i + 1) // (2 * n), (y0 + y1) // 2) for i in range(n)]
    return [((x0 + x1) // 2, y0 + (y1 - y0) * (2 * i + 1) // (2 * n)) for i in range(n)]


class Wiring:
    def __init__(self, plan: Plan, spaces: dict[str, Space], spots: dict[str, list[Spot]]):
        self.plan, self.spaces, self.spots = plan, spaces, spots
        self.points: list[Point] = []
        self.boards: list[Board] = []

    def add(self, room: str, kind: str, use: str, x: int, y: int, z: int, wall: str | None = None) -> Point:
        p = Point(f"{kind}_{room}_{sum(q.room == room and q.kind == kind for q in self.points) + 1}", kind, room, use, x, y, z, wall)
        self.points.append(p)
        return p

    def on_wall(self, room: str, kind: str, use: str, wall: str, u: int, z: int) -> Point | None:
        """At this place on the wall, or the nearest free one."""
        sp = self.spaces[room]
        for step in range(0, 1500, 50):
            for v in dict.fromkeys((u + step, u - step)):
                if _free(sp, self.spots[room], wall, v, z, 60) and not any(q.room == room and q.wall == wall and abs(q.z - z) < 200 and math.dist((q.x, q.y), sp.point(wall, v, 0)) < 140 for q in self.points):
                    return self.add(room, kind, use, *sp.point(wall, v, 0), z, wall)
        return None

    def anywhere(self, room: str, kind: str, use: str, z: int, near=None) -> Point | None:
        sp = self.spaces[room]
        order = sorted("NSEW", key=lambda w: (0 if any(o == w for o, *_ in sp.windows) else 1, -sp.span(w)))
        for wall in ([near] if near else []) + order:
            p = self.on_wall(room, kind, use, wall, sp.span(wall) // 2, z)
            if p:
                return p
        return None

    # --- points for each room ---

    def fill(self, r) -> None:
        sp, spots = self.spaces[r.id], {s.kind: s for s in self.spots[r.id]}
        if r.style.get("use") == "courtyard":                    # there is no ceiling to hang a lamp from
            for wall in sorted("NSEW", key=lambda w: -sp.span(w))[:2]:
                self.on_wall(r.id, "wall_light", "general", wall, sp.span(wall) // 2, 1900)
            return
        lights = max(1, math.ceil(sp.area / (12 * M2)))
        fans = 0
        if r.type in ("hall", "bedroom", "dining"):
            fans = max(1, math.ceil(sp.area / (16 * M2)))
        if fans:
            for x, y in grid(sp, fans):
                self.add(r.id, "fan", "ceiling", x, y, SLAB_Z)
            for wall in sorted("NSEW", key=lambda w: -sp.span(w))[:max(2, lights)]:      # tube lights high on the walls, clear of the fan
                self.on_wall(r.id, "light", "general", wall, sp.span(wall) // 2, HIGH_Z)
        else:
            for x, y in grid(sp, lights):
                self.add(r.id, "light", "general", x, y, SLAB_Z)
        getattr(self, "_" + r.type, lambda r, sp, spots: None)(r, sp, spots)
        if r.type in STYLES["lights"][0] and chosen(r, "lights") == "full":
            self._more_lights(r, sp, fans)
        for way in sp.ways:
            if way.to is None and not way.gate:
                self._porch(r, sp, way)
        for kind, use, socket in (("study", "study", "socket6"), ("dresser", "dresser", "socket6"), ("washer", "washer", "socket16")):
            if s := spots.get(kind):
                if r.type != "bathroom":
                    self.on_wall(r.id, socket, use, s.wall, s.at + s.w // 2, 1100)

    def _more_lights(self, r, sp, fans: int) -> None:
        """Small lamps in a false ceiling, a strip of light along its edge, and a lamp on the designed wall."""
        x0, y0, x1, y1 = sp.box
        style = chosen(r, "ceiling")
        if style != "plain":
            under = CLEAR_Z - DROP_Z
            inset = min(300, (x1 - x0) // 4, (y1 - y0) // 4)
            along = [x0 + inset, x1 - inset] if x1 - x0 < 3600 else [x0 + inset, (x0 + x1) // 2, x1 - inset]
            up = [y0 + inset, y1 - inset] if y1 - y0 < 3600 else [y0 + inset, (y0 + y1) // 2, y1 - inset]
            spots = [(x, y) for y in (up[0], up[-1]) for x in along] + [(x, y) for y in up[1:-1] for x in (along[0], along[-1])]
            p = self.add(r.id, "downlight", "ceiling", (x0 + x1) // 2, (y0 + y1) // 2, under)
            p.spots = spots
            if style == "border" and min(x1 - x0, y1 - y0) > 2 * COVE + 100:
                p = self.add(r.id, "cove", "ceiling", (x0 + x1) // 2, (y0 + y1) // 2, under)
                p.long = 2 * (x1 - x0 + y1 - y0 - 4 * COVE)
        if fans:
            wall = feature_wall(r, sp, self.spots[r.id])
            for u in (sp.span(wall) // 5, sp.span(wall) * 4 // 5):
                self.on_wall(r.id, "wall_light", "general", wall, u, 1900)

    def _porch(self, r, sp, way) -> None:
        """A lamp outside each outer door, on the handle side."""
        u = way.b + 250 if way.hinge_low else way.a - 250
        x, y = sp.point(way.wall, u, 0)
        dx, dy = {"N": (0, 1), "S": (0, -1), "E": (1, 0), "W": (-1, 0)}[way.wall]
        self.add(r.id, "porch", "porch", x + dx * WALL, y + dy * WALL, 1900, OPPOSITE[way.wall])

    def _bedroom(self, r, sp, spots) -> None:
        if bed := spots.get("bed"):
            for _i, u in enumerate((bed.at - 225, bed.at + bed.w + 225)):
                if 100 <= u <= sp.span(bed.wall) - 100:
                    self.on_wall(r.id, "socket6", "bedside", bed.wall, u, 700)
        self.on_wall(r.id, "ac", "ac", spots["bed"].wall, spots["bed"].at + spots["bed"].w // 2, HIGH_Z) if "bed" in spots else self.anywhere(r.id, "ac", "ac", HIGH_Z)

    def _hall(self, r, sp, spots) -> None:
        if tv := spots.get("tv"):
            for u in (tv.at + tv.w // 2 - 150, tv.at + tv.w // 2, tv.at + tv.w // 2 + 150):
                self.add(r.id, "socket6", "tv", *sp.point(tv.wall, u, 0), 700, tv.wall)
            self.add(r.id, "tv", "tv", *sp.point(tv.wall, tv.at + tv.w // 2 + 300, 0), 700, tv.wall)
        if sofa := spots.get("sofa"):
            self.on_wall(r.id, "socket6", "sofa", sofa.wall, sofa.at - 150 if sofa.at > 400 else sofa.at + sofa.w + 150, SOCKET_Z)
        out = next((v for v in sp.ways if v.to is None and not v.gate), None)
        if out:
            self.add(r.id, "bell", "bell", *sp.point(out.wall, max(100, out.a - 200) if not out.hinge_low else min(sp.span(out.wall) - 100, out.b + 200), 0), 1300, out.wall)

    def _kitchen(self, r, sp, spots) -> None:
        if k := spots.get("counter"):
            legs, sink, hob = k.more["legs"], k.more["sink"], k.more["hob"]
            wet = [sp.point(w, at + 300, 0) for w, at in (sink, hob) if w] if hob else [sp.point(sink[0], sink[1] + 300, 0)]
            places = sorted(((-min(abs(x - a) + abs(y - b) for a, b in wet), w, u) for w, a, n in legs for u in range(a + 150, a + n - 149, 100)
                             for x, y in [sp.point(w, u, 0)] if _free(sp, self.spots[r.id], w, u, COUNTER_Z, 80)))
            got: list[tuple[int, int]] = []
            for kind, use in (("socket16", "mixer"), ("socket16", "oven"), ("socket6", "counter")):
                for far, w, u in places:
                    p = sp.point(w, u, 0)
                    if -far >= 450 and all(abs(p[0] - q[0]) + abs(p[1] - q[1]) >= 300 for q in got):      # clear of the stove and the sink
                        got.append(p)
                        self.add(r.id, kind, use, *p, COUNTER_Z, w)
                        break
            self.on_wall(r.id, "socket6", "purifier", sink[0], sink[1] + 300, 1700)
            if hob:
                self.on_wall(r.id, "socket6", "chimney", hob[0], hob[1] + 300, 2150)
                self.add(r.id, "wall_light", "counter", *sp.point(hob[0], hob[1] + 300, 300), 1400)
        if f := spots.get("fridge"):
            self.on_wall(r.id, "socket16", "fridge", f.wall, f.at + f.w // 2, 1800)
        self.anywhere(r.id, "exhaust", "exhaust", 2300)

    def _dining(self, r, sp, spots) -> None:
        self.anywhere(r.id, "socket6", "general", SOCKET_Z)

    def _bathroom(self, r, sp, spots) -> None:
        if b := spots.get("basin"):
            self.on_wall(r.id, "wall_light", "mirror", b.wall, b.at + b.w // 2, 1900)
        if s := spots.get("shower"):
            self.on_wall(r.id, "geyser", "geyser", s.wall, s.at + s.w // 2, 2300)
        else:
            self.anywhere(r.id, "geyser", "geyser", 2300)
        self.anywhere(r.id, "exhaust", "exhaust", 2300)
        # no socket inside a bathroom (CPWD 3.11(vi)(c)); a washing machine there is fed from the wall outside

    def _pooja(self, r, sp, spots) -> None:
        if a := spots.get("altar"):
            self.on_wall(r.id, "wall_light", "altar", a.wall, a.at + a.w // 2, 1900)
            self.on_wall(r.id, "socket6", "altar", a.wall, a.at + a.w + 120 if a.at + a.w + 200 < sp.span(a.wall) else a.at - 120, SOCKET_Z)

    def _parking(self, r, sp, spots) -> None:
        self.anywhere(r.id, "socket16", "outdoor", 1200)

    # --- boards ---

    def board_for(self, r) -> None:
        sp = self.spaces[r.id]
        if not sp.ways:
            return
        kinds = {q.id: q.type for q in self.plan.rooms}
        rank = {None: 0, "hall": 1, "dining": 2, "passage": 2, "stair": 3}
        way = min((w for w in sp.ways if not w.gate), key=lambda w: (rank.get(kinds.get(w.to), 5), w.id), default=sp.ways[0])
        home = r.id
        if r.type == "bathroom" and way.to:                     # switches stay outside, away from water
            home = way.to
            sp = self.spaces[home]
            way = next(w for w in sp.ways if w.id == way.id)
        spots = [s for s in self.spots[home]]
        taken = [(b.wall, (b.x, b.y)) for b in self.boards if b.at == home] + [(p.wall, (p.x, p.y)) for p in self.points if p.room == home and p.use == "bedside"]
        place = beside_door(sp, spots, way, taken) or beside_door(sp, spots, way)
        if place is None:
            return
        wall, u = place
        self.boards.append(Board(f"board_{r.id}", r.id, home, *sp.point(wall, u, 0), wall))

    def count(self) -> None:
        """What each board holds. Every light, fan and socket has its own switch."""
        rooms = {r.id: r for r in self.plan.rooms}
        for b in self.boards:
            mine = [p for p in self.points if p.room == b.room]
            has = {"switch6": 0, "two_way": 0, "regulator": 0, "socket6": 0, "switch16": 0, "switch20": 0, "bell_push": 0}
            two = 1 if rooms[b.room].type in ("bedroom", "stair") else 0         # one light worked from two places
            for p in mine:
                if p.kind in LAMPS:
                    if two:
                        has["two_way"] += 1
                        two = 0
                    else:
                        has["switch6"] += 1
                    p.board = b.id
                elif p.kind in ("fan", "exhaust"):
                    has["switch6"] += 1
                    has["regulator"] += p.kind == "fan"
                    p.board = b.id
                elif p.kind in ("ac", "geyser"):
                    has["switch20"] += 1
                    p.board = b.id
                elif p.kind == "bell":
                    p.board = b.id
            if rooms[b.room].type not in ("bathroom", "passage", "stair", "parking"):
                has["switch6"] += 1
                has["socket6"] += 1
                s = Point(f"socket6_{b.id}", "socket6", b.room, "board", b.x, b.y, BOARD_Z, b.wall, b.id)
                self.points.append(s)
            b.has = {k: v for k, v in has.items() if v}
        for r in self.plan.rooms:                                                # the second switch: by the bed, or at the top of the stairs
            if r.type == "bedroom" and (side := [p for p in self.points if p.room == r.id and p.use == "bedside"]):
                p = side[0]
                self.boards.append(Board(f"bedside_{r.id}", r.id, r.id, p.x, p.y, p.wall, "bedside", {"two_way": 1, "switch6": 1, "socket6": 1}))
                for q in side[1:]:
                    self.boards.append(Board(f"bedside_{r.id}_2", r.id, r.id, q.x, q.y, q.wall, "bedside", {"switch6": 1, "socket6": 1}))
                for q in side:
                    q.board = "bedside"

    # --- circuits and lines ---

    def circuits(self) -> tuple[list[Circuit], list[Board], list[dict]]:
        floors = {r.id: r.floor for r in self.plan.rooms}
        order = {r.id: i for i, r in enumerate(self.plan.rooms)}
        out, panels, lines = [], [], []
        boards = {b.id: b for b in self.boards}
        for f in range(self.plan.floors):
            here = sorted((p for p in self.points if min(floors[p.room], self.plan.floors - 1) == f and p.kind != "tv"), key=lambda p: order[p.room])
            if not here:
                continue
            panel = self.panel(f)
            panels.append(panel)
            lit = [p for p in here if p.kind in (*LAMPS, "fan", "exhaust", "bell") or p.use == "board"]
            alone = [p for p in here if p.kind in ("ac", "geyser")]
            big = [p for p in here if p.kind == "socket16"]
            small = [p for p in here if p.kind == "socket6" and p.use != "board"]
            groups: list[tuple[str, list[Point]]] = []
            now: list[Point] = []
            for room in dict.fromkeys(p.room for p in lit):                      # keep a room on one circuit when it fits
                mine = [p for p in lit if p.room == room]
                if now and (_lamps(now) + _lamps(mine) > LIGHT_POINTS or _load(now + mine) > LIGHT_WATTS):
                    groups.append(("light", now))
                    now = []
                for p in mine:
                    if _lamps([*now, p]) > LIGHT_POINTS or _load([*now, p]) > LIGHT_WATTS:
                        groups.append(("light", now))
                        now = []
                    now = [*now, p]
            groups += [("light", now)] if now else []
            # CPWD 3.10(iii): two 16 A outlets, or three 6 A outlets, on one circuit
            groups += [("power", big[i:i + 2]) for i in range(0, len(big), 2)] + [("power", small[i:i + 3]) for i in range(0, len(small), 3)]
            groups += [("power", [p]) for p in alone]
            count = {"light": 0, "power": 0}
            for kind, pts in groups:
                count[kind] += 1
                cid = f"{'G' if f == 0 else f}{'L' if kind == 'light' else 'P'}{count[kind]}"
                run = 0
                for p in pts:
                    p.circuit = cid
                at = panel
                if kind == "light":
                    for bid in dict.fromkeys(p.board for p in pts if p.board):
                        b = boards[bid]
                        run += self.line(lines, "feed", f, cid, at, b, SLAB_Z - BOARD_Z)
                        at = b
                        for p in pts:
                            if p.board == bid and p.use != "board":
                                run += self.line(lines, "light", f, cid, b, p, abs(SLAB_Z - p.z) + SLAB_Z - BOARD_Z)
                else:
                    for p in pts:
                        run += self.line(lines, "power", f, cid, at, p, abs(SLAB_Z - p.z) + (SLAB_Z - (p.z if at is not panel else BOARD_Z)))
                        at = p
                out.append(Circuit(cid, kind, f, [p.id for p in pts], _load(pts), WIRE[kind], round(run / 1000, 1)))
        return out, panels, lines

    def line(self, lines, kind, floor, circuit, a, b, rise) -> int:
        """Conduits run in the slab, square to the walls."""
        path = [(a.x, a.y), (b.x, a.y), (b.x, b.y)] if abs(b.x - a.x) >= abs(b.y - a.y) else [(a.x, a.y), (a.x, b.y), (b.x, b.y)]
        lines.append({"kind": kind, "floor": floor, "circuit": circuit, "points": [q for i, q in enumerate(path) if i == 0 or q != path[i - 1]]})
        return abs(a.x - b.x) + abs(a.y - b.y) + rise

    def panel(self, floor: int) -> Board:
        """The distribution board: inside the main door, and by the stairs on other floors."""
        rooms = [r for r in self.plan.rooms if r.floor == floor and r.type not in ("bathroom", "kitchen", "pooja")]
        first = {"hall": 0, "stair": 1, "passage": 2, "dining": 3, "parking": 4} if floor == 0 else {"stair": 0, "passage": 1, "hall": 2, "dining": 3}
        rooms.sort(key=lambda r: first.get(r.type, 5))
        for r in rooms or [r for r in self.plan.rooms if r.floor == floor]:
            sp = self.spaces[r.id]
            ways = sorted(sp.ways, key=lambda w: (w.to is not None, w.gate, w.id))
            for way in ways:
                place = beside_door(sp, self.spots[r.id], way)
                if not place:
                    continue
                wall, start = place
                for step in range(350, 4000, 50):
                    for u in (start + step, start - step):
                        if _free(sp, self.spots[r.id], wall, u, BOARD_Z, 200) and all(math.dist(sp.point(wall, u, 0), (b.x, b.y)) > 320 for b in self.boards if b.at == r.id):
                            return Board(f"panel_{floor}", r.id, r.id, *sp.point(wall, u, 0), wall, "panel")
                for other in sorted("NSEW", key=lambda w: -sp.span(w)):                       # no space left on that wall
                    for u in range(200, sp.span(other) - 199, 50):
                        if _free(sp, self.spots[r.id], other, u, BOARD_Z, 200) and all(math.dist(sp.point(other, u, 0), (b.x, b.y)) > 320 for b in self.boards if b.at == r.id):
                            return Board(f"panel_{floor}", r.id, r.id, *sp.point(other, u, 0), other, "panel")
                return Board(f"panel_{floor}", r.id, r.id, *sp.point(wall, start, 0), wall, "panel")
        r = next(r for r in self.plan.rooms if r.floor == floor)
        return Board(f"panel_{floor}", r.id, r.id, *self.spaces[r.id].point("N", 300, 0), "N", "panel")


def _load(points: list[Point]) -> int:
    return sum(math.ceil(WATTS[p.kind] * p.long / 1000) if p.kind == "cove" else WATTS[p.kind] * (len(p.spots) or 1) for p in points)


def _lamps(points: list[Point]) -> int:
    return sum(len(p.spots) or 1 for p in points)


def wire(plan: Plan, spaces: dict[str, Space], spots: dict[str, list[Spot]]) -> Electrical:
    w = Wiring(plan, spaces, spots)
    for r in plan.rooms:
        w.fill(r)
    for r in plan.rooms:
        w.board_for(r)
    w.count()
    circuits, panels, lines = w.circuits()
    return Electrical(w.points, w.boards, circuits, panels, lines)
