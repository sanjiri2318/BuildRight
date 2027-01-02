"""Finds the place of a lift: one shaft that goes straight up through every floor, beside a wall, with its door to a room people walk through.

The shaft is a usual size for a small home lift. The maker of the lift gives the exact size, the pit and the space above.
"""
from ..geometry.plot import mm
from ..schemas.plan import Feature, Plan, Room
from .space import Space, hits, inside
from .things import THINGS

WALK = 300
LANDING = 900
OPEN = ("hall", "passage", "dining")
CLOSED = ("store", "utility", "balcony", "dressing", "courtyard", "theatre", "shop", "sitout")


def _front(box, wall: str):
    """The floor people stand on before they step in. wall is the one at the back of the lift."""
    x0, y0, x1, y1 = box
    return {"N": (x0, y0 - LANDING, x1, y0), "S": (x0, y1, x1, y1 + LANDING), "E": (x0 - LANDING, y0, x0, y1), "W": (x1, y0, x1 + LANDING, y1)}[wall]


def place(plan: Plan) -> None:
    for f in plan.features:
        if f.kind == "lift":
            f.w = f.h = 0
            f.room = f.wall = None
            if plan.floors > 1 and plan.walls and (got := _shaft(plan, f)):
                (x0, y0, x1, y1), f.wall, room = got
                f.x, f.y, f.w, f.h, f.tall, f.floor, f.room = x0 / 1000, y0 / 1000, (x1 - x0) / 1000, (y1 - y0) / 1000, 2.4, 0, room.id


def _shaft(plan: Plan, f: Feature):
    rooms = [[r for r in plan.rooms if r.floor == n and r.type in OPEN and r.style.get("use") not in CLOSED and r.w > 1.2 and r.h > 1.2] for n in range(plan.floors)]
    spaces = {r.id: Space(plan, r) for level in rooms for r in level}
    near = next((r for r in plan.rooms if r.id == (f.near or f.want_room)), None) or next((r for r in plan.rooms if r.type == "stair"), None)
    sizes = [tuple(mm(v) for v in f.size[:2])] if f.size and f.size[0] and f.size[1] else THINGS["lift"].sizes
    for w, d in sizes:
        best = None
        for base in rooms[0]:
            sp = spaces[base.id]
            x0, y0, x1, y1 = sp.box
            for wall in "NSEW":
                a, b = (w, d) if wall in "NS" else (d, w)
                if x1 - x0 < a or y1 - y0 < b:
                    continue
                spots = range(0, (x1 - x0 - a if wall in "NS" else y1 - y0 - b) + 1, 50)
                ends = {0, spots[-1], x1 - x0 - a if wall in "NS" else y1 - y0 - b}
                for at in sorted({*spots, *ends}):
                    x, y = (x0 + at, y1 - b if wall == "N" else y0) if wall in "NS" else (x1 - a if wall == "E" else x0, y0 + at)
                    box = (x, y, x + a, y + b)
                    on = [_level(spaces, level, box, wall) for level in rooms]
                    if not all(on):
                        continue
                    cost = (0 if at in ends else 1.5) + sum(o[1] for o in on)
                    if near:
                        cost += (abs(x + a / 2 - 1000 * (near.x + near.w / 2)) + abs(y + b / 2 - 1000 * (near.y + near.h / 2))) / 3000
                    cost += _in_view(plan, base, box, wall)
                    if best is None or cost < best[0] - 1e-9:
                        best = cost, box, wall, base
        if best:
            return best[1:]
    return None


def _in_view(plan: Plan, room: Room, box, wall: str) -> float:
    """What it costs to have the lift in the way of the eye, or its back to the people, when they come in at the front door."""
    worst = 0.0
    for d in plan.doors:
        if d.to or d.room != room.id or d.kind == "gate":
            continue
        x0, y0, x1, y1 = (mm(v) for v in (room.x, room.y, room.x + room.w, room.y + room.h))
        a = mm(d.offset) + (x0 if d.wall in "NS" else y0)
        b = a + mm(d.width)
        ahead = (a, y0, b, y1) if d.wall in "NS" else (x0, a, x1, b)
        from_x, from_y = {"N": ((a + b) / 2, y1), "S": ((a + b) / 2, y0), "E": (x1, (a + b) / 2), "W": (x0, (a + b) / 2)}[d.wall]
        front = _front(box, wall)
        to_x, to_y = (front[0] + front[2] - box[0] - box[2]) / 2, (front[1] + front[3] - box[1] - box[3]) / 2
        cx, cy = (box[0] + box[2]) / 2, (box[1] + box[3]) / 2
        worst = max(worst, 6.0 * hits(box, ahead) + 3.0 * (to_x * (from_x - cx) + to_y * (from_y - cy) <= 0))
    return worst


def _level(spaces: dict[str, Space], level: list[Room], box, wall: str):
    """The room the lift opens to on one floor, when it stands clear of doors, pillars and the way through."""
    front = _front(box, wall)
    for r in level:
        sp = spaces[r.id]
        if not inside(box, sp.box) or not inside(front, sp.box):
            continue
        if any(hits(box, x) for x in [*sp.columns, *sp.leaves, *sp.entries]):
            continue
        x0, y0, x1, y1 = sp.box
        gap = {"N": y1 - box[3], "S": box[1] - y0, "E": x1 - box[2], "W": box[0] - x0}[wall]
        sp.columns.append(box)
        ok = sp.reachable([], WALK)
        sp.columns.pop()
        if ok:
            dark = sum(1 for w, a, b, *_ in sp.windows if hits(sp.rect(w, a, 0, b - a, 100), box))
            return r, min(gap, 1500) / 500 + 2 * dark
    return None
