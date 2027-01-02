"""Puts furniture, wiring, pipes, ceilings and quantities together for one plan."""
import math
from collections import Counter
from dataclasses import dataclass
from functools import lru_cache
from ..rules import values
from ..schemas.plan import Plan, Room
from ..geometry import metrics
from . import catalog as c, finishes
from .electrical import Electrical, wire
from .plumbing import Plumbing, pipe
from .rooms import furnish
from .space import Space, Spot, hits

SLAB = 120
CLEAR = round(values.FLOOR_HEIGHT * 1000) - SLAB               # floor to underside of the slab: 2880 mm
MIN_CLEAR, MIN_CLEAR_AC = 2750, 2500                            # TNCDBR 2019, Rule 52(5)(a)
DROP = 125                                                      # false ceiling. 150 mm is common, but would leave only 2730 mm here
BORDER = 600                                                    # width of a border ceiling along the walls
BATH_TILE, COUNTER_TILE = 2100, 600                             # tiled height in bathrooms, and above a kitchen counter


@dataclass
class Item:
    id: str
    room: Room
    spot: Spot
    art: list[tuple]
    parts: list[tuple]


@dataclass
class Design:
    spaces: dict[str, Space]
    items: list[Item]
    notes: list[tuple[str, str, str]]                           # what happened, fitting, room
    electrical: Electrical
    plumbing: Plumbing
    labels: dict[str, tuple[int, int]]                          # where the room's name is clear of furniture
    labels2: dict[str, tuple[int, int]]                         # and clear of wiring symbols

    def of(self, room: str, kind: str) -> Item | None:
        return next((i for i in self.items if i.room.id == room and i.spot.kind == kind), None)


def design(plan: Plan) -> Design | None:
    """The same plan always gives the same answer, so it is worked out once."""
    return _design(plan.model_dump_json(exclude={"version"})) if plan.rooms else None


@lru_cache(maxsize=64)
def _design(plan_json: str) -> Design:
    plan = Plan.model_validate_json(plan_json)
    spaces, spots, items, notes = {}, {}, [], []
    for r in plan.rooms:
        spaces[r.id], spots[r.id], said = furnish(plan, r)
        notes += [(what, kind, r.id) for what, kind in said]
        for s in spots[r.id]:
            items.append(Item(f"{s.kind}_{r.id}" + _tag(s, spots[r.id]), r, s, *_drawn(spaces[r.id], s)))
    plumbing = pipe(plan, spaces, spots)
    notes += [(what, "drain", rid) for what, rid in plumbing.notes]
    wiring = wire(plan, spaces, spots)
    clear = {r.id: _label(spaces[r.id], [*(b for s in spots[r.id] for b in s.bodies), *spaces[r.id].columns]) for r in plan.rooms}
    clear2 = {r.id: _label(spaces[r.id], [(p.x - 330, p.y - 330, p.x + 330, p.y + 330) if p.kind == "fan" else (p.x - 200, p.y - 200, p.x + 200, p.y + 200)
                                          for p in wiring.points if p.room == r.id], 150) for r in plan.rooms}
    return Design(spaces, items, notes, wiring, plumbing, clear, clear2)


def _tag(s: Spot, all_spots: list[Spot]) -> str:
    same = [q for q in all_spots if q.kind == s.kind]
    return f"_{same.index(s) + 1}" if len(same) > 1 else ""


def _drawn(sp: Space, s: Spot) -> tuple[list[tuple], list[tuple]]:
    """Symbol and 3D boxes in plan coordinates."""
    if s.kind == "counter":
        return _counter(sp, s)
    if s.kind == "table":
        return _table(sp, s)
    art = [_turn(sp, s.wall, s.at, s.gap, a) for a in c.art(s.kind, s.style, s.w, s.d, s.more)]
    parts = [(*sp.rect(s.wall, s.at + p[0], s.gap + p[1], p[2] - p[0], p[3] - p[1]), *p[4:]) for p in c.parts(s.kind, s.style, s.w, s.d, s.h, s.more)]
    return art, parts


def _turn(sp: Space, wall: str, at: int, gap: int, a: tuple) -> tuple:
    kind, *n = a
    if kind == "rect":
        return "rect", *sp.rect(wall, at + n[0], gap + n[1], n[2] - n[0], n[3] - n[1])
    if kind == "line":
        return "line", *sp.point(wall, at + n[0], gap + n[1]), *sp.point(wall, at + n[2], gap + n[3])
    if kind == "circle":
        return "ellipse", *sp.point(wall, at + n[0], gap + n[1]), n[2], n[2]
    ru, rv = (n[2], n[3]) if wall in "NS" else (n[3], n[2])
    return "ellipse", *sp.point(wall, at + n[0], gap + n[1]), ru, rv


def _counter(sp: Space, s: Spot):
    art, parts = [("rect", *b) for b in s.bodies], []
    low, high = c.WALL_UNIT[1:]
    open_shelves = s.more.get("cabinets") == "open"
    for wall, a, n in s.more["legs"]:
        parts += [(*sp.rect(wall, a, 0, n, 560), 100, 810, c.PALE if not open_shelves else c.WOOD), (*sp.rect(wall, a, 0, n, 500), 0, 100, c.DARK), (*sp.rect(wall, a, 0, n, 600), 810, 850, c.STONE)]
        doors = max(1, n // 550)
        if not open_shelves:
            parts += [(*sp.rect(wall, a + n * i // doors + 6, 560, n // doors - 12, 18), 120, 800, c.WHITE) for i in range(doors)]
    for wall, a, n in wall_units(sp, s):
        art.append(("dash", *sp.rect(wall, a, 0, n, 300)))
        parts += [(*sp.rect(wall, a, 0, n, 300), z, z + 25, c.WOOD) for z in (low, 1720, high - 25)] if open_shelves else [(*sp.rect(wall, a, 0, n, 300), low, high, c.PALE)]
    wall, at = s.more["sink"]
    art += [("rect", *sp.rect(wall, at + 75, 110, 450, 400)), ("ellipse", *sp.point(wall, at + 300, 310), 25, 25)]
    parts += [(*sp.rect(wall, at + 75, 110, 450, 400), 850, 856, c.STEEL), (*sp.rect(wall, at + 285, 60, 30, 30), 850, 1100, c.STEEL)]
    if s.more["hob"]:
        wall, at = s.more["hob"]
        art += [("rect", *sp.rect(wall, at, 50, 600, 500)), *[("ellipse", *sp.point(wall, at + u, 300), 95, 95) for u in (170, 430)]]
        parts += [(*sp.rect(wall, at, 50, 600, 500), 850, 870, c.SCREEN), *[(*sp.rect(wall, at + u - 80, 220, 160, 160), 870, 890, c.STEEL) for u in (170, 430)],
                  (*sp.rect(wall, at, 0, 600, 480), 1550, 1620, c.STEEL), (*sp.rect(wall, at + 180, 0, 240, 260), 1620, 2300, c.STEEL)]
    return art, parts


def wall_units(sp: Space, s: Spot) -> list[tuple[str, int, int]]:
    """Cupboards above the counter, wherever there is no window and no chimney."""
    low, high = c.WALL_UNIT[1:]
    out = []
    for i, (wall, a, n) in enumerate(s.more["legs"]):
        cuts = [(p - 20, q + 20) for w, p, q, sill, head in sp.windows if w == wall and sill < high and head > low]
        if s.more["hob"] and s.more["hob"][0] == wall:
            cuts.append((s.more["hob"][1], s.more["hob"][1] + 600))
        if i:                                                   # leave the corner to the first run
            cuts += [(p - 5, q + 5) for p, q in _overlap(sp, wall, s.more["legs"][0], 300)]
        at = a
        for p, q in [*sorted(cuts), (a + n, a + n)]:
            if min(p, a + n) - at >= 300:
                out.append((wall, at, min(p, a + n) - at))
            at = max(at, q)
    return out


def _overlap(sp: Space, wall: str, leg, depth: int):
    r = sp.rect(leg[0], leg[1], 0, leg[2], depth)
    strip = sp.rect(wall, 0, 0, sp.span(wall), depth)
    if hits(r, strip):
        k = 0 if wall in "NS" else 1
        yield max(r[k], strip[k]) - sp.box[k], min(r[k + 2], strip[k + 2]) - sp.box[k]


def _table(sp: Space, s: Spot):
    seats = c.TABLE[s.style][2]
    art, parts = [], []
    n = seats // 2
    for i in range(n):
        u = s.w * (2 * i + 1) // (2 * n) - 225
        for v, back in ((-280, -280), (s.d - 170, s.d + 240)):
            art.append(("rect", *sp.rect(s.wall, s.at + u, s.gap + v, 450, 450)))
            parts += [(*sp.rect(s.wall, s.at + u, s.gap + v, 450, 450), 400, 450, c.CLOTH), (*sp.rect(s.wall, s.at + u, s.gap + back, 450, 40), 450, 900, c.WOOD),
                      *[(*sp.rect(s.wall, s.at + u + p, s.gap + v + q, 40, 40), 0, 400, c.WOOD) for p in (0, 410) for q in (0, 410)]]
    art.append(("rect", *s.bodies[0]))
    parts += [(*sp.rect(s.wall, s.at + p[0], s.gap + p[1], p[2] - p[0], p[3] - p[1]), *p[4:]) for p in c.parts("table", s.style, s.w, s.d, s.h, s.more)]
    return art, parts


def steps(sp: Space) -> list[tuple[int, int, int, int]]:
    """The edges of the stair treads: two flights of eight 250 mm treads, with a 900 mm landing."""
    x0, y0, x1, y1 = sp.box
    long = y1 - y0 >= x1 - x0
    if sp.room.foot in ("N", "E"):            # the steps start at the far side
        marks = [(y0 if long else x0) + 900 + 250 * i for i in range(9)]
    else:
        marks = [(y1 if long else x1) - 900 - 8 * 250 + 250 * i for i in range(9)]
    mid = (x0 + x1) // 2 if long else (y0 + y1) // 2
    out = [(x0, m, x1, m) if long else (m, y0, m, y1) for m in marks]
    return [*out, (mid, marks[0], mid, marks[-1]) if long else (marks[0], mid, marks[-1], mid)]


def _label(sp: Space, busy: list[tuple], h: int = 240) -> tuple[int, int]:
    """A clear place for the room's name."""
    x0, y0, x1, y1 = sp.box
    w = min(1500, (x1 - x0) * 9 // 10) // 2
    busy = busy + sp.leaves
    best = None
    for y in range(y0 + h + 40, y1 - h - 39, 100):
        for x in range(x0 + w + 40, x1 - w - 39, 100):
            r = (x - w, y - h, x + w, y + h)
            over = sum(max(0, min(r[2], b[2]) - max(r[0], b[0])) * max(0, min(r[3], b[3]) - max(r[1], b[1])) for b in busy)
            cost = over / 1000 + (abs(x - (x0 + x1) / 2) + abs(y - (y0 + y1) / 2)) / 100
            if best is None or cost < best[0]:
                best = cost, x, y
    return best[1:] if best else ((x0 + x1) // 2, (y0 + y1) // 2)


def ceiling(room: Room) -> tuple[str, int] | None:
    """Style, and the lowest clear height under it in mm."""
    if room.type not in c.STYLES["ceiling"][0] or room.style.get("use") == "courtyard":
        return None
    style = c.chosen(room, "ceiling")
    return style, CLEAR - (DROP if style != "plain" else 0)


def quantities(plan: Plan, d: Design) -> list[tuple[str, str, float, str]]:
    """(group, thing, amount, unit) worked out from the drawing, with nothing added for waste."""
    out: list[tuple[str, str, float, str]] = []
    rooms = {r.id: r for r in plan.rooms}
    for size, n in sorted(Counter((round(x.width * 1000), round(x.height * 1000)) for x in plan.doors if x.kind == "door").items()):
        out.append(("openings", f"door|{size[0]} × {size[1]} mm", n, "nos"))
    for size, n in sorted(Counter((round(x.width * 1000), round(x.height * 1000)) for x in plan.windows).items()):
        out.append(("openings", f"window|{size[0]} × {size[1]} mm", n, "nos"))
    high = CLEAR / 1000
    for outer in (True, False):
        gross = sum(w.w * w.h for w in plan.walls if w.outer == outer and not w.rail) * high
        thick = 0.23 if outer else 0.115
        holes = sum(o.width * o.height for o in [*plan.doors, *plan.windows] if (o in plan.windows or o.to is None) == outer) * thick
        out.append(("walls", "wall230" if outer else "wall115", round(gross - holes, 2), "m3"))
    floors, covers, designs = Counter(), Counter(), Counter()
    paint = top = false = 0.0
    border = 0.0
    for r in plan.rooms:
        area, around = r.w * r.h, 2 * (r.w + r.h)
        holes = sum(o.width * o.height for o in [*plan.doors, *plan.windows] if o.room == r.id or getattr(o, "to", None) == r.id)
        if r.type != "stair":
            floors[c.chosen(r, "floor")] += area
        design_ = c.chosen(r, "feature") if r.type in c.STYLES["feature"][0] else "none"
        if design_ not in ("none", "paint"):
            sp = d.spaces[r.id]
            face = finishes.wall_area(sp, plan, finishes.feature_wall(r, sp, [i.spot for i in d.items if i.room.id == r.id]), 0, CLEAR)
            designs[design_] += face
            paint -= face
        if r.type == "bathroom":
            low = sum(o.width * max(0, min(o.height + getattr(o, "sill", 0), BATH_TILE / 1000) - getattr(o, "sill", 0)) for o in [*plan.doors, *plan.windows] if o.room == r.id or getattr(o, "to", None) == r.id)
            wall = around * BATH_TILE / 1000 - low
            covers["bath_tiles", c.chosen(r, "walltiles")] += wall
            paint -= wall
        if (k := d.of(r.id, "counter")):
            run = sum(n for _, _, n in k.spot.more["legs"]) / 1000
            win = 0.0
            for w, a, n in k.spot.more["legs"]:
                win += sum(max(0, min(q, a + n) - max(p, a)) * max(0, min(head, 850 + COUNTER_TILE) - max(sill, 850)) for ww, p, q, sill, head in d.spaces[r.id].windows if ww == w) / 1e6
            covers["counter_tiles", c.chosen(r, "walltiles")] += run * COUNTER_TILE / 1000 - win
            paint -= run * COUNTER_TILE / 1000 - win
        paint += around * high - holes
        top += area
        c_ = ceiling(r)
        if c_ and c_[0] == "full":
            false += area
        elif c_ and c_[0] == "border":
            border += area - max(0, r.w - 2 * BORDER / 1000) * max(0, r.h - 2 * BORDER / 1000)
    size = "{} × {} mm".format
    out += [("finishes", f"floor:{k}|{size(*finishes.TILE_SIZE[k])}", round(n, 2), "m2") for k, n in sorted(floors.items())]
    out += [("finishes", f"{what}:{k}|{size(*finishes.WALL_TILE_SIZE[k])}", round(n, 2), "m2") for (what, k), n in sorted(covers.items())]
    out += [("finishes", f"feature:{k}", round(n, 2), "m2") for k, n in sorted(designs.items())]
    if t := plan.terrace:
        head = sum(q.w * q.h for q in plan.rooms if q.floor == plan.floors) + sum(w.w * w.h for w in plan.walls if w.floor == plan.floors)
        out.append(("finishes", f"terrace:{finishes.finish(plan).terrace}", round(t.w * t.h - sum(q[2] * q[3] for q in t.parapet) - head, 2), "m2"))
    out += [("finishes", "wall_paint", round(paint, 2), "m2"), ("finishes", "outer_paint", _outside(plan), "m2"), ("finishes", "ceiling_paint", round(top, 2), "m2"),
            ("finishes", "false_ceiling", round(false, 2), "m2"), ("finishes", "border_ceiling", round(border, 2), "m2")]
    kinds = Counter()
    for i in d.items:
        s = i.spot
        if s.kind in ("car",):
            continue
        name = f"{s.kind}:{s.style}" if s.style and s.kind in c.STYLES else s.kind
        if s.kind == "wardrobe":
            kinds[f"{name}|{s.w} × {s.d} × {s.h} mm"] += 1
        elif s.kind == "counter":
            out.append(("fittings", f"counter:{s.style}|{rooms[i.room.id].id}", round(sum(n for _, _, n in s.more["legs"]) / 1000, 2), "m"))
            n = sum(q for _, _, q in wall_units(d.spaces[i.room.id], s)) / 1000
            if n:
                out.append(("fittings", "wall_units", round(n, 2), "m"))
            kinds["sink"] += 1
            kinds["hob"] += bool(s.more["hob"])
        else:
            kinds[f"{name}|{s.w} × {s.d} mm"] += 1
    out += [("fittings", k, n, "nos") for k, n in sorted(kinds.items()) if n]
    e = d.electrical
    has = Counter()
    for b in e.boards:
        has.update(b.has)
    on_board = {q.id for q in e.points if q.use in ("board", "bedside")}
    points = Counter()
    for p in e.points:
        if p.id not in on_board:
            points[p.kind] += len(p.spots) or 1
    for k in ("switch6", "two_way", "regulator", "switch20"):
        if has[k]:
            out.append(("electrical", k, has[k], "nos"))
    loose6 = points["socket6"]                                  # sockets away from a board carry their own switch
    out += [("electrical", "socket6", has["socket6"] + loose6, "nos"), ("electrical", "switch6_socket", loose6, "nos"), ("electrical", "socket16", points["socket16"], "nos")]
    out += [("electrical", k, points[k], "nos") for k in ("light", "downlight", "cove", "wall_light", "porch", "fan", "exhaust", "ac", "geyser", "tv", "bell") if points[k]]
    out += [("electrical", "boards", len(e.boards), "nos"), ("electrical", "panels", len(e.panels), "nos"), ("electrical", "circuits", len(e.circuits), "nos")]
    for size in (1.5, 4.0):                                     # phase, neutral and earth in every run
        m = sum(q.run_m for q in e.circuits if q.wire == size) * 3
        out.append(("electrical", f"wire|{size:g} sq mm", math.ceil(m), "m"))
    out.append(("electrical", "conduit", math.ceil(sum(q.run_m for q in e.circuits)), "m"))
    by = Counter()
    for p in d.plumbing.pipes:
        by[p.kind if p.kind in ("cold", "hot", "drain") else "indoor", p.size] += p.length
    risers = {m.room: m.floor for m in d.plumbing.marks if m.kind == "riser"}
    up = sum((plan.floors - f) * values.FLOOR_HEIGHT for f in risers.values())
    for (kind, size), n in sorted(by.items()):
        out.append(("plumbing", f"pipe_{kind}|{size} mm", round(n / 1000, 1), "m"))
    out.append(("plumbing", "pipe_riser|25 mm", round(up, 1), "m"))
    down = Counter()
    for m in d.plumbing.marks:
        if m.kind == "stack":
            down["stack"] += m.floor * values.FLOOR_HEIGHT
    if down["stack"]:
        out.append(("plumbing", "pipe_stack", round(down["stack"], 1), "m"))
    marks = Counter(m.kind for m in d.plumbing.marks)
    out += [("plumbing", k, n, "nos") for k, n in (("trap", marks["trap"]), ("chamber", marks["chamber"] + marks["last_chamber"])) if n]
    out.append(("plumbing", "tank", d.plumbing.tank_litres, "litres"))
    return [q for q in out if q[2]]


def _outside(plan: Plan) -> float:
    """The outer faces of the house, from floor to floor, without doors and windows. The strip by the front door is included."""
    around = 0.0
    for f in range(plan.floors + 1):
        if box := metrics.footprint(plan, f):
            around += 2 * (box[2] + box[3]) * values.FLOOR_HEIGHT
    return round(around - sum(o.width * o.height for o in [*plan.doors, *plan.windows] if getattr(o, "to", None) is None), 2)


def load_kw(d: Design) -> float:
    return round(sum(q.watts for q in d.electrical.circuits) / 1000, 2)
