"""Drawing symbols for wiring and pipes, as simple shapes in millimetres. The screen and the downloads both use them."""
from dataclasses import replace
from ..schemas.plan import Plan
from .design import BORDER, Design, ceiling, steps

INTO = {"N": (0, -1), "S": (0, 1), "E": (-1, 0), "W": (1, 0)}


def _box(x, y, w, h):
    return "rect", x - w // 2, y - h // 2, x + w // 2, y + h // 2


def point(p) -> list[tuple]:
    dx, dy = INTO.get(p.wall, (0, 0))
    if p.kind == "downlight":
        return [s for x, y in p.spots for s in (("ellipse", x, y, 55, 55), ("line", x - 39, y - 39, x + 39, y + 39), ("line", x - 39, y + 39, x + 39, y - 39))]
    x, y = p.x + dx * 110, p.y + dy * 110
    ring = ("ellipse", x, y, 90, 90)
    if p.kind == "light":
        if p.wall:                                              # a tube light along the wall
            return [_box(p.x + dx * 60, p.y + dy * 60, 600 if dy else 70, 70 if dy else 600)]
        return [ring, ("line", x - 64, y - 64, x + 64, y + 64), ("line", x - 64, y + 64, x + 64, y - 64)]
    if p.kind in ("wall_light", "porch"):
        return [ring, ("line", x - 90, y, x + 90, y), ("line", x, y - 90, x, y + 90)]
    if p.kind == "fan":
        return [("ellipse", x, y, 60, 60), ("line", x, y + 60, x, y + 420), ("line", x + 52, y - 30, x + 364, y - 210), ("line", x - 52, y - 30, x - 364, y - 210)]
    if p.kind == "exhaust":
        return [_box(x, y, 200, 200), ("line", x - 100, y - 100, x + 100, y + 100), ("line", x - 100, y + 100, x + 100, y - 100)]
    if p.kind in ("socket6", "socket16"):
        out = [("ellipse", x, y, 70, 70), ("line", p.x, p.y, x - dx * 70, y - dy * 70), ("line", x - 70 * abs(dy), y - 70 * abs(dx), x + 70 * abs(dy), y + 70 * abs(dx))]
        return out + ([_box(x, y, 190, 190)] if p.kind == "socket16" else [])
    letter = {"ac": "AC", "geyser": "G", "tv": "TV", "bell": "B"}[p.kind]
    size = (520, 180) if p.kind == "ac" else (220, 180)
    return [_box(x, y, *(size if dy or p.kind != "ac" else size[::-1])), ("text", x, y, 120, letter)]


def board(b) -> list[tuple]:
    dx, dy = INTO[b.wall]
    if b.kind == "bedside":
        return [("fill", *_box(b.x + dx * 30, b.y + dy * 30, 160 if dy else 60, 60 if dy else 160)[1:])]
    w = 400 if b.kind == "panel" else 220
    return [("fill", *_box(b.x + dx * 45, b.y + dy * 45, w if dy else 90, 90 if dy else w)[1:]), *([("text", b.x + dx * 200, b.y + dy * 200, 130, "DB")] if b.kind == "panel" else [])]


def mark(m) -> list[tuple]:
    x, y = m.x, m.y
    if m.kind in ("chamber", "last_chamber"):
        return [_box(x, y, 450, 450), ("text", x, y, 170, "IC")]
    if m.kind == "tank":
        return [("dash", *_box(x, y, 1200, 1200)[1:]), ("text", x, y - 380, 150, "TANK ABOVE")]
    if m.kind == "tank_here":
        return [_box(x, y, 1200, 1200), ("ellipse", x, y, 560, 560), ("text", x, y, 170, "TANK")]
    if m.kind == "trap":
        return [_box(x, y, 150, 150), ("line", x - 75, y, x + 75, y), ("line", x, y - 75, x, y + 75)]
    return [("ellipse", x, y, 75, 75), ("ellipse", x, y, 35, 35)] if m.kind == "stack" else [("ellipse", x, y, 45, 45)]


def layers(plan: Plan, d: Design, floor: int) -> dict[str, list[tuple]]:
    """Everything inside the house on one floor, as (layer, shapes)."""
    here = {r.id for r in plan.rooms if r.floor == floor}
    e, p = d.electrical, d.plumbing
    out: dict[str, list[tuple]] = {"FURNITURE": [], "CEILING": [], "ELECTRICAL": [], "WIRE_LIGHT": [], "WIRE_POWER": [], "SOIL": [], "WASTE": [], "DRAIN": [], "COLD": [], "HOT": [], "PLUMBING": []}
    for i in d.items:
        if i.room.id in here:
            out["FURNITURE"] += i.art
    for r in plan.rooms:
        if r.id in here and r.type == "stair":
            out["FURNITURE"] += [("line", *s) for s in steps(d.spaces[r.id])]
        c = ceiling(r)
        if r.id in here and c and c[0] != "plain":
            x0, y0, x1, y1 = d.spaces[r.id].box
            n = BORDER if c[0] == "border" else 60
            if min(x1 - x0, y1 - y0) > 2 * n + 100:
                out["CEILING"].append(("dash", x0 + n, y0 + n, x1 - n, y1 - n))
    for q in e.points:
        if q.kind == "cove" and q.room in here:                 # the strip runs along the inner edge of the border ceiling
            x0, y0, x1, y1 = d.spaces[q.room].box
            out["ELECTRICAL"].append(("dash", x0 + BORDER + 40, y0 + BORDER + 40, x1 - BORDER - 40, y1 - BORDER - 40))
            out["ELECTRICAL"].append(("text", (x0 + x1) // 2, y0 + BORDER + 130, 100, "LED STRIP"))
        elif q.room in here and q.use not in ("board",):
            out["ELECTRICAL"] += point(q)
    for b in [*e.boards, *e.panels]:
        if b.at in here:
            out["ELECTRICAL"] += board(b)
    for line in e.lines:
        if line["floor"] == floor:
            out["WIRE_POWER" if line["kind"] == "power" else "WIRE_LIGHT"] += _path(line["points"])
    for q in p.pipes:
        if q.floor == floor:
            out[q.kind.upper()] += _path(q.points)
    for m in p.marks:
        if m.floor == floor:
            out["PLUMBING"] += mark(m)
        elif m.kind == "tank" and floor == plan.floors:          # it stands on the open terrace
            out["PLUMBING"] += mark(replace(m, kind="tank_here"))
    return out


def _path(points):
    return [("line", *a, *b) for a, b in zip(points, points[1:])]
