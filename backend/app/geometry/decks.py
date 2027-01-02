"""Open roof left over the floor below when an upper floor is smaller. It is never a blank area: the best room beside it gets a door
to it, and it is an open terrace with a parapet. Where no room can have that door it is plain roof, and is shown as that."""
from ..schemas.plan import Deck, Door, Plan, Room
from .terrace import _box

LEAST = 1000                                  # mm from the wall to the outer edge: less is only a ledge
WIDTHS = (0.9, 0.8, 0.75)
# the rooms people would rather walk through to get there
FIRST = {"passage": 0, "hall": 0, "dining": 1, "bedroom": 2, "kitchen": 3, "stair": 4}


def pieces(plan: Plan) -> list[Deck]:
    """The parts of each floor's roof with no floor above."""
    out = []
    for f in range(1, plan.floors):
        low, up = _box(plan, f - 1), _box(plan, f)
        if not low or not up:
            continue
        x0, y0, x1, y1 = low
        a, b, c, d = max(x0, up[0]), max(y0, up[1]), min(x1, up[2]), min(y1, up[3])
        for p in ((x0, y0, x1, b), (x0, d, x1, y1), (x0, b, a, d), (c, b, x1, d)):
            for q in _round(p, [_wells(r) for r in plan.rooms if r.floor == f - 1 and r.style.get("use") == "courtyard"]):
                if min(q[2] - q[0], q[3] - q[1]) >= 10:
                    out.append(Deck(floor=f, x=q[0] / 1000, y=q[1] / 1000, w=(q[2] - q[0]) / 1000, h=(q[3] - q[1]) / 1000))
    return out


def _wells(r: Room) -> tuple[int, int, int, int]:
    """A courtyard is open to the sky: the hole in the roof above it, with the wall round the hole."""
    e = 115
    return round(r.x * 1000) - e, round(r.y * 1000) - e, round((r.x + r.w) * 1000) + e, round((r.y + r.h) * 1000) + e


def _round(p, holes) -> list:
    """What is left of a part when holes are taken out of it."""
    left = [p]
    for a, b, c, d in holes:
        new = []
        for x0, y0, x1, y1 in left:
            if a >= x1 or c <= x0 or b >= y1 or d <= y0:
                new.append((x0, y0, x1, y1))
            else:
                new += [(x0, y0, x1, max(y0, b)), (x0, min(y1, d), x1, y1), (x0, max(y0, b), max(x0, a), min(y1, d)), (min(x1, c), max(y0, b), x1, min(y1, d))]
        left = [q for q in new if q[2] > q[0] and q[3] > q[1]]
    return left


def _ways(plan: Plan, k: Deck) -> list[tuple[Room, str, float, float]]:
    """Rooms with a wall towards this part, and the stretch of it, the best first."""
    from . import build, compose
    out = []
    for r in plan.rooms:
        if r.floor != k.floor or r.type not in FIRST or compose.use(r) in ("balcony", "store", "utility", "dressing"):
            continue
        for wall, edge in (("N", k.y), ("S", k.y + k.h), ("E", k.x), ("W", k.x + k.w)):
            if not build.is_outer(plan, r, wall) or abs(build.face(r, wall) + (1 if wall in "NE" else -1) * build.OUTER / 1000 - edge) > 2e-3:
                continue
            flat = wall in "NS"
            lo, hi = max(r.x if flat else r.y, k.x if flat else k.y), min(r.x + r.w if flat else r.y + r.h, k.x + k.w if flat else k.y + k.h)
            if r.type == "stair" and r.foot:
                lo, hi = build._before_steps(r, wall, lo, hi)
            if hi - lo > 0.8:
                out.append((r, wall, lo, hi))
    return sorted(out, key=lambda s: (FIRST[s[0].type], -(s[3] - s[2]), s[0].id))


def doors(plan: Plan, floor: int, old: dict[str, Door]) -> None:
    """A door to every part that is wide enough to use. Called before the windows, which take the walls that are left."""
    from . import build
    for k in pieces(plan):
        if k.floor != floor or min(k.w, k.h) < LEAST / 1000:
            continue
        for r, wall, lo, hi in _ways(plan, k):
            did = f"door_{r.id}_deck" + ("" if not any(d.id == f"door_{r.id}_deck" for d in plan.doors) else wall)
            got = next(((w, s) for w in WIDTHS if (s := build.fit_opening(plan, r, wall, w, lo, hi, centre=r.type in ("passage", "hall", "dining"))) is not None), None)
            if got is None:
                continue
            width, s = got
            offset = round(s - (r.x if wall in "NS" else r.y), 3)
            was = old.get(did)
            keep = was is not None and (was.turned or was.swing == "out")
            near_start = offset <= build.span(r, wall) - offset - width
            plan.doors.append(Door(id=did, room=r.id, wall=wall, width=width, offset=offset, turned=keep, swing=was.swing if keep else "in",
                                   hinge=was.hinge if keep else "left" if near_start == (wall in "NW") else "right"))
            break


def name(plan: Plan) -> None:
    """Note which room leads to each part. A part without a door stays plain roof."""
    from . import build
    rooms = {r.id: r for r in plan.rooms}
    plan.decks = pieces(plan)
    for k in plan.decks:
        k.door = next((d.id for d in plan.doors if d.to is None and "_deck" in d.id and rooms[d.room].floor == k.floor
                       and any(r.id == d.room and wall == d.wall for r, wall, *_ in _ways(plan, k)) and build.is_outer(plan, rooms[d.room], d.wall)), None)
        k.room = next((d.room for d in plan.doors if d.id == k.door), None)


def add(plan: Plan) -> None:
    """Give a house that was saved earlier these doors without moving its rooms. Windows in the way move along their wall."""
    from . import build
    parts = [k for k in pieces(plan) if min(k.w, k.h) >= LEAST / 1000]
    for floor in sorted({k.floor for k in parts}):
        had = list(plan.windows)
        walls = {(r.id, wall) for k in parts if k.floor == floor for r, wall, *_ in _ways(plan, k)[:1]}
        plan.windows = [w for w in plan.windows if not w.auto or (w.room, w.wall) not in walls]
        count = len(plan.doors)
        doors(plan, floor, {})
        if len(plan.doors) == count:
            plan.windows = had
        elif len(plan.windows) != len(had):
            build._windows(plan)
    name(plan)

