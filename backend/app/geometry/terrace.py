"""The roof terrace and the way up to it. Every house gets one.

Inside: the stairs of the house carry on up into a small room on the roof. Outside: open steps climb beside a wall.
Lengths are whole millimetres here and metres in the plan. Heights are measured from the ground floor.
"""
import math
from collections.abc import Iterator
from ..rules import values
from ..schemas.plan import OutsideStair, Plan, Room, Terrace, Wall
from .plot import OPPOSITE, mm, zone_mm

GOING, RISER = 250, 185                       # tread, and the tallest riser used. Rule 52(17) allows 250 or more and 190 or less
WIDTHS, RAIL = (900, 800), 50                 # steps with their rail: the usual width, and the least when the plot is tight. The rule asks for 750 clear
GAP, LANDING = 100, 900                       # between two flights, and landings
FOOT = 900                                    # ground in front of the first step
MOST_RISERS = 12                              # in one flight. The rule allows 15
PARAPET, PARAPET_WALL = 1200, 115             # Rule 52(13): 1.2 m to 1.5 m high
SLAB = 230                                    # wall round the stair room on the roof
HEAD = "stair_roof"


def climb(floors: int) -> int:
    """From the ground outside to the terrace."""
    return round(values.height(floors) * 1000)


def risers(floors: int) -> int:
    return math.ceil(climb(floors) / RISER)


def _flights(floors: int, count: int) -> list[int]:
    n = risers(floors)
    return [n // count + (i < n % count) for i in range(count)]


def straight(floors: int, wide: int):
    """One line of steps with landings. Returns (width, length, steps, rails, where it arrives)."""
    n = risers(floors)
    rise, a, up, steps, edge = climb(floors) / n, 0, 0, [], []
    ground = -round(values.PLINTH * 1000)
    for flight in _flights(floors, math.ceil(n / MOST_RISERS)):
        edge.append((a, wide, ground + round(rise * up)))
        for _ in range(flight - 1):
            up += 1
            steps.append((a, 0, GOING, wide, ground + round(rise * up)))
            a += GOING
        up += 1
        steps.append((a, 0, LANDING, wide, ground + round(rise * up)))
        edge.append((a, wide, ground + round(rise * up)))
        a += LANDING
    top = ground + round(rise * up)
    rails = [(p, q) for p, q in zip(edge, [*edge[1:], (a, wide, top)])] + [((a, wide, top), (a, 0, top))]
    return wide, a, steps, rails, (a - LANDING, a)


def double(floors: int, wide: int):
    """Two flights side by side for each floor, turning at a landing."""
    count, width = 2 * floors, 2 * wide + GAP
    ground, rise, up, steps, rails = -round(values.PLINTH * 1000), climb(floors) / risers(floors), 0, [], []
    flights = _flights(floors, count)
    run = (max(flights) - 1) * GOING
    far = LANDING + run
    for i, flight in enumerate(flights):
        out, lane = i % 2 == 0, wide + GAP if i % 2 == 0 else 0
        low = ground + round(rise * up)
        a = LANDING if out else far
        for _ in range(flight - 1):
            up += 1
            steps.append((a if out else a - GOING, lane, GOING, wide, ground + round(rise * up)))
            a += GOING if out else -GOING
        up += 1
        z = ground + round(rise * up)
        steps.append((a, 0, far + LANDING - a, width, z) if out else (0, 0, a, width, z))
        for b in ((lane, width) if out else (wide,)):
            rails.append(((LANDING if out else far, b, low), (a, b, z)))
        end = far + LANDING if out else 0
        rails += [((end, 0, z), (end, width, z)), ((a, width, z), (end, width, z))]
    rails.append(((LANDING, wide + GAP, z), (LANDING, width, z)))
    return width, far + LANDING, steps, rails, (0, LANDING)


KINDS = {"straight": straight, "double": double}
CHOICES = [(kind, wide) for wide in WIDTHS for kind in KINDS]
TURN, FIRST = 18, 4                           # degrees in a tread, 251 mm at the outer end, and the risers below the landing


def spiral(floors: int, r: int):
    """Steps round a pole, for one floor on a tight plot. A quarter landing low down keeps each flight within 15 risers,
    and leaves more than 2.2 m of headroom under the platform at the top. The wedges follow the usual results."""
    n, rise, ground = risers(floors), climb(floors) / risers(floors), -round(values.PLINTH * 1000)
    angle, wedges, rails = 180 - (n - 2) * TURN - 90, [], []

    def rim(deg: float) -> tuple[int, int]:
        return round(r + r * math.cos(math.radians(deg))), round(r + r * math.sin(math.radians(deg)))

    for i in range(1, n):
        wide, z = 90 if i == FIRST else TURN, ground + round(rise * i)
        edge = [rim(angle + wide * k / (5 if wide == 90 else 1)) for k in range(6 if wide == 90 else 2)]
        wedges.append(([(r, r), *edge], z))
        low = z if wide == 90 else z - round(rise)
        parts = len(edge) - 1
        rails += [((*p, low + (z - low) * k // parts), (*q, low + (z - low) * (k + 1) // parts)) for k, (p, q) in enumerate(zip(edge, edge[1:]))]
        angle += wide
    top = ground + round(rise * n)
    rails += [((0, r, top), (0, 0, top)), ((r, r, top), (r, 0, top))]
    return 2 * r, 2 * r, [(0, 0, r, r, top)], rails, (0, r), wedges


def _box(plan: Plan, floor: int) -> tuple[int, int, int, int] | None:
    walls = [w for w in plan.walls if w.floor == floor]
    if not walls:
        return None
    return (min(mm(w.x) for w in walls), min(mm(w.y) for w in walls), max(mm(w.x) + mm(w.w) for w in walls), max(mm(w.y) + mm(w.h) for w in walls))


def _gaps(plan: Plan, box) -> dict[str, int]:
    """Open ground between a rectangle and each side of the plot."""
    w, d = math.floor(plan.plot.width_m * 1000 + 1e-6), math.floor(plan.plot.depth_m * 1000 + 1e-6)
    return {"W": box[0], "S": box[1], "E": w - box[2], "N": d - box[3]}


def _room_beside(plan: Plan, box) -> dict[str, int]:
    """How far open steps may stand out from each wall. Rule 28(a)(iii) lets them stand in the gap of a house up to 9 m high,
    0.5 m clear of the side boundary and 1 m clear of the rear one."""
    gap = _gaps(plan, box)
    road = plan.plot.road_sides[0]
    if climb(plan.floors) <= 9000:
        return {s: g - (1000 if s == OPPOSITE[road] else 500) for s, g in gap.items() if s != road}
    zx, zy, zw, zh = zone_mm(plan.plot, plan.floors)
    inside = {"W": box[0] - zx, "S": box[1] - zy, "E": zx + zw - box[2], "N": zy + zh - box[3]}
    return {s: g for s, g in inside.items() if s != road}


def reserves(plan: Plan) -> list[tuple[int, int]]:
    """Strips of the plot to keep free of rooms so that steps fit beside the house: none, then beside it, then behind it."""
    zx, zy, zw, zh = zone_mm(plan.plot, plan.floors)
    road = plan.plot.road_sides[0]
    room = _room_beside(plan, (zx, zy, zx + zw, zy + zh))
    side, back = room["E" if road in "NS" else "N"], room[OPPOSITE[road]]
    out, (along, deep) = [(0, 0)], (zw, zh) if road in "NS" else (zh, zw)
    for kind in KINDS:
        width, length, *_ = KINDS[kind](plan.floors, WIDTHS[-1])
        out += [(max(0, width - side), 0)] * (length <= deep + max(0, back)) + [(0, max(0, width - back))] * (length <= along + 2 * max(0, side))
    return list(dict.fromkeys(out))


def places(plan: Plan) -> Iterator[OutsideStair]:
    """Where open steps to the terrace can stand, the best places first. Steps that begin too near the edge of the plot come last."""
    ends = (math.floor(plan.plot.width_m * 1000 + 1e-6), math.floor(plan.plot.depth_m * 1000 + 1e-6))
    tight = []
    for s in _places(plan):
        if _by_a_hole(plan, s):
            continue
        if s.kind == "straight" and _foot_room(s, ends) < FOOT:
            tight.append(s)
        else:
            yield s
    yield from tight


def _by_a_hole(plan: Plan, s: OutsideStair) -> bool:
    """Whether the steps would arrive where a courtyard leaves the roof open, or so near it that nobody can stand there."""
    a, b = s.arrive
    reach, wall = 1.2, 0.35
    x0, y0, x1, y1 = {"W": (s.x + s.w, a, s.x + s.w + reach, b), "E": (s.x - reach, a, s.x, b), "S": (a, s.y + s.h, b, s.y + s.h + reach), "N": (a, s.y - reach, b, s.y)}[s.wall]
    return any(r.style.get("use") == "courtyard" and r.floor == plan.floors - 1 and x0 < r.x + r.w + wall and r.x - wall < x1 and y0 < r.y + r.h + wall and r.y - wall < y1 for r in plan.rooms)


def _foot_room(s: OutsideStair, ends: tuple[int, int]) -> int:
    """Ground left between the first step of a straight stair and the edge of the plot ahead of it."""
    x, y, *_ = s.steps[0]
    side = s.wall in "NS"                                   # the steps run along the wall
    first, start, size = (x, s.x, s.w) if side else (y, s.y, s.h)
    return mm(start) if mm(first) == mm(start) else ends[0 if side else 1] - mm(start) - mm(size)


def _places(plan: Plan) -> Iterator[OutsideStair]:
    top, ground = _box(plan, plan.floors - 1), _box(plan, 0)
    if not top:
        return
    road, room = plan.plot.road_sides[0], _room_beside(plan, ground)
    back = OPPOSITE[road]
    face = {"W": 0, "S": 1, "E": 2, "N": 3}
    for kind, wide in [*CHOICES, *[("spiral", WIDTHS[-1])] * (plan.floors == 1)]:
        width, length, _, _, arrive, *_ = _shape(kind, wide, plan.floors)
        if kind == "spiral":                             # these may also stand in front, 1 m clear of the road
            room[road] = _gaps(plan, ground)[road] - 1000
        for wall in sorted(room, key=lambda s: (s == road, s == back, -room[s])):
            if room[wall] < width or top[face[wall]] != ground[face[wall]]:
                continue
            lo, hi = (top[1], top[3]) if wall in "WE" else (top[0], top[2])
            # past the back corner is fine as long as the steps arrive beside the terrace
            before, after = ("S", "N") if wall in "WE" else ("W", "E")
            first, last = lo - max(0, room.get(before, 0)), hi + max(0, room.get(after, 0))
            # climbing away from the road, or from the side with more ground beside the house
            up = road in "SW" if wall != back else room.get(before, 0) >= room.get(after, 0)
            found = {}
            for shift in {0, *range(0, max(0, last - first - length), 600), last - first - length, last - hi, hi - first - length}:
                start = round(last - length - shift)
                a, b = (start + v if up else start + length - v for v in arrive)
                if first <= start and start + length <= last and lo <= min(a, b) and max(a, b) <= hi:
                    found[start] = max(0, lo - start) + max(0, start + length - hi)      # how much sticks out past the house
            for start in sorted(found, key=lambda s: (-found[s] if kind == "spiral" else found[s], -s if up else s)):
                yield _stand(kind, wide, wall, top[face[wall]], start, up, plan.floors)
                if kind == "spiral" and _reaches(start, length, arrive, not up, lo, hi):
                    yield _stand(kind, wide, wall, top[face[wall]], start, not up, plan.floors)


def _shape(kind: str, wide: int, floors: int):
    return spiral(floors, wide) if kind == "spiral" else KINDS[kind](floors, wide)


def _reaches(start: int, length: int, arrive: tuple[int, int], up: bool, lo: int, hi: int) -> bool:
    a, b = (start + v if up else start + length - v for v in arrive)
    return lo <= min(a, b) and max(a, b) <= hi


def _stand(kind: str, wide: int, wall: str, face: int, start: int, up: bool, floors: int) -> OutsideStair:
    width, length, steps, rails, arrive, *wedges = _shape(kind, wide, floors)

    def at(a: int, b: int) -> tuple[int, int]:
        s, t = (start + a if up else start + length - a), (face + b if wall in "NE" else face - b)
        return (s, t) if wall in "NS" else (t, s)

    def rect(a, b, da, db) -> tuple[float, ...]:
        (x0, y0), (x1, y1) = at(a, b), at(a + da, b + db)
        return min(x0, x1) / 1000, min(y0, y1) / 1000, abs(x1 - x0) / 1000, abs(y1 - y0) / 1000

    x, y, w, h = rect(0, 0, length, width)
    a, b = sorted((start + v if up else start + length - v) / 1000 for v in arrive)
    def spot(p) -> tuple[float, float]:
        s, t = at(*p)
        return s / 1000, t / 1000

    count = math.ceil(risers(floors) / MOST_RISERS) if kind == "straight" else 2 * floors
    return OutsideStair(kind=kind, wall=wall, x=x, y=y, w=w, h=h, risers=risers(floors), riser=round(climb(floors) / risers(floors) / 1000, 4), going=GOING / 1000,
                        width=(wide - RAIL) / 1000, most_risers=risers(floors) - FIRST if wedges else max(_flights(floors, count)),
                        arrive=(a, b), steps=[(*rect(*s[:4]), s[4] / 1000) for s in steps],
                        rails=[tuple(round(v / 1000, 3) for v in (*at(*p[:2]), p[2], *at(*q[:2]), q[2])) for p, q in rails],
                        wedges=[([spot(p) for p in ps], z / 1000) for ps, z in wedges[0]] if wedges else [], pole=spot((wide, wide)) if wedges else None)


def finish(plan: Plan, outside: OutsideStair | None, inside: bool, was: Room | None = None) -> None:
    """Add the terrace on top of the finished walls: the stair room or the steps, and the parapet round the edge."""
    from . import build
    box = _box(plan, plan.floors - 1)
    if not box:
        plan.terrace = None
        return
    x0, y0, x1, y1 = box
    f, head = plan.floors, None
    stair = next((r for r in plan.rooms if r.type == "stair" and r.floor == f - 1), None) if inside else None
    if stair:
        room = Room(id=HEAD, type="stair", floor=f, auto=True, x=stair.x, y=stair.y, w=stair.w, h=stair.h, foot=stair.foot)
        if was:
            room.style, room.extra, room.placed, room.without = was.style, was.extra, was.placed, was.without
        a, b, c, d = mm(stair.x), mm(stair.y), mm(stair.x) + mm(stair.w), mm(stair.y) + mm(stair.h)
        head = (a - SLAB, b - SLAB, c + SLAB, d + SLAB)
        long = c - a + 2 * SLAB
        for x, y, w, h, along in ((head[0], head[1], long, SLAB, "x"), (head[0], d, long, SLAB, "x"), (head[0], b, SLAB, d - b, "y"), (c, b, SLAB, d - b, "y")):
            plan.walls.append(Wall(x=x / 1000, y=y / 1000, w=w / 1000, h=h / 1000, floor=f, outer=True, along=along))
        plan.rooms.append(room)
        build.roof_door(plan, room, {s for s, k in (("W", head[0] - x0), ("S", head[1] - y0), ("E", x1 - head[2]), ("N", y1 - head[3])) if k >= 900})
    gap = None if not outside else (outside.wall, *(mm(v) for v in outside.arrive))
    plan.terrace = Terrace(stairs="inside" if stair else "outside" if outside else "none", outside=outside,
                           x=x0 / 1000, y=y0 / 1000, w=(x1 - x0) / 1000, h=(y1 - y0) / 1000, parapet=[tuple(v / 1000 for v in p) for p in _parapet(box, head, gap)],
                           parapet_height=PARAPET / 1000)


def _parapet(box, head, gap) -> Iterator[tuple[int, int, int, int]]:
    x0, y0, x1, y1 = box
    t = PARAPET_WALL
    for side, lo, hi, at in (("S", x0, x1, y0), ("N", x0, x1, y1 - t), ("W", y0 + t, y1 - t, x0), ("E", y0 + t, y1 - t, x1 - t)):
        flat, cuts = side in "NS", []
        if gap and gap[0] == side:
            cuts.append(gap[1:])
        if head and head[1 if flat else 0] < at + t and head[3 if flat else 2] > at:
            cuts.append((head[0], head[2]) if flat else (head[1], head[3]))
        for a, b in [*sorted(cuts), (hi, hi)]:
            if a - lo > 0:
                yield (lo, at, a - lo, t) if flat else (at, lo, t, a - lo)
            lo = max(lo, b)


def label(plan: Plan, tank: tuple[int, int] | None) -> tuple[float, float]:
    """The middle of the largest open part of the terrace, for its name on the drawings."""
    t = plan.terrace
    walls = [(w.x, w.y, w.x + w.w, w.y + w.h) for w in plan.walls if w.floor == plan.floors]
    taken = [(min(w[0] for w in walls), min(w[1] for w in walls), max(w[2] for w in walls), max(w[3] for w in walls))] if walls else []
    if tank:
        x, y = tank[0] / 1000, tank[1] / 1000
        taken.append((x - 0.6, y - 0.6, x + 0.6, y + 0.6))

    taken += [(f.x, f.y, f.x + f.w, f.y + f.h) for f in plan.features if f.roof and f.w]

    def free(x: float, y: float) -> float:
        gaps = [math.hypot(max(a - x, 0, x - c), 2 * max(b - y, 0, y - d)) for a, b, c, d in taken]      # words are wider than they are high
        return min(x - t.x, t.x + t.w - x, 2 * (y - t.y), 2 * (t.y + t.h - y), *gaps)

    spots = [(t.x + t.w * i / 20, t.y + t.h * j / 20) for i in range(1, 20) for j in range(1, 20)]
    x, y = max(spots, key=lambda s: round(free(*s), 3))
    return round(x, 3), round(y, 3)


def add(plan: Plan) -> None:
    """Give a finished plan its terrace without moving anything."""
    from . import build
    if plan.floors > 1:
        finish(plan, None, True)
        return
    plan.terrace = None
    taken = [(o.wall, *build.interval(r, o)) for o in [*plan.doors, *plan.windows] for r in plan.rooms if r.id == o.room and build.is_outer(plan, r, o.wall)]

    def clear(s: OutsideStair) -> bool:
        a, n = (s.x, s.w) if s.wall in "NS" else (s.y, s.h)
        return not any(wall == s.wall and lo < a + n and hi > a for wall, lo, hi in taken)

    finish(plan, next((s for s in places(plan) if clear(s)), None), False)
