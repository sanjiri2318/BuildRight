"""Turns a solved layout into walls, pillars, doors and windows. Everything drawn or exported comes from here."""
import itertools
import math
from collections.abc import Callable
from functools import lru_cache
from ..rules import values
from ..schemas.plan import Column, Door, OpError, Plan, Room, Terrace, Wall, Window
from . import compose, decks, layout, metrics, terrace, trace
from .layout import INNER, MARGIN, NEEDS_AIR, OUTER, Node, NoFit, leaves
from .plot import OPPOSITE, Frame, mm

COL_LONG, COL_SHORT = 300, 230                # drawn pillar size: 300 x 230 mm (12 x 9 in)
COL_MIN_GAP, COL_MAX_SPAN = 1500, 4500
DOOR_H, SILL, WINDOW_H = 2.1, 0.9, 1.2
OPEN_H = 2.88                                 # an opening without a door goes up to the ceiling


def m(v: int) -> float:
    return v / 1000


def _cuts(n: Node):
    """Every inner wall as (axis it runs along, u, v, du, dv)."""
    for a in n.kids[:-1]:
        u, v, du, dv = a.box
        yield ("v", u + du, v, INNER, n.box[3]) if n.axis == "u" else ("u", u, v + dv, n.box[2], INNER)
    for k in n.kids:
        yield from _cuts(k)


def _shell(tree: Node) -> tuple[int, int]:
    return tree.box[2] + 2 * OUTER, tree.box[3] + 2 * OUTER


def _on_wall(p, tree: Node) -> bool:
    u, v = p
    w, d = _shell(tree)
    if u in (OUTER // 2, w - OUTER // 2) or v in (OUTER // 2, d - OUTER // 2):
        return True
    return any(cu <= u <= cu + cw and cv <= v <= cv + ch for _, cu, cv, cw, ch in _cuts(tree))


def _columns(trees: list[Node], shift: int = 0, more: int = 0, skip: int | None = None) -> list[tuple[int, int, int, int, int]]:
    """Pillars stand at wall junctions that have a wall on every floor, so they line up from top to bottom.

    Pillars in the middle of a long wall can slide by shift (mm) or be closer together (more), and one junction can
    be skipped, to keep doors and windows clear. No outer wall goes more than COL_MAX_SPAN without one.
    """
    half = OUTER // 2
    corners, edge, inside = [], [], []
    for t in trees:
        w, d = _shell(t)
        corners += [(half, half), (w - half, half), (half, d - half), (w - half, d - half)]
        for axis, u, v, du, dv in _cuts(t):
            ends = [(u + du // 2, v - 1), (u + du // 2, v + dv + 1)] if axis == "v" else [(u - 1, v + dv // 2), (u + du + 1, v + dv // 2)]
            for a, b in ends:
                if a < OUTER:
                    edge.append((half, b))
                elif a > w - OUTER:
                    edge.append((w - half, b))
                elif b < OUTER:
                    edge.append((a, half))
                elif b > d - OUTER:
                    edge.append((a, d - half))
                else:
                    # the end of a wall meets another wall: use that wall's centre line
                    inside.append((a, b + (INNER // 2 if b > v else -(INNER // 2))) if axis == "v"
                                  else (a + (INNER // 2 if a > u else -(INNER // 2)), b))

    def top(p) -> int:
        level = -1
        for f, t in enumerate(trees):
            w, d = _shell(t)
            if p[0] <= w and p[1] <= d:
                if not _on_wall(p, t):
                    return -1
                level = f
        return level

    kept: list[tuple[int, int, int]] = []

    def add(p, gap):
        level = top(p)
        if level >= 0 and all(math.dist(p, k[:2]) >= gap for k in kept):
            kept.append((*p, level))

    for p in corners:
        add(p, 400)
    for i, p in enumerate(edge + inside):
        if i != skip:
            add(p, COL_MIN_GAP)
    # break up long outer walls
    for t in trees:
        w, d = _shell(t)
        for fixed, value in ((1, half), (1, d - half), (0, half), (0, w - half)):
            line = sorted(k[1 - fixed] for k in kept if k[fixed] == value and k[1 - fixed] <= (w, d)[1 - fixed])
            for a, b in zip(line, line[1:]):
                n = math.ceil((b - a) / COL_MAX_SPAN)
                n += more if n > 1 else 0
                slack = COL_MAX_SPAN - (b - a) // n
                for i in range(1, n):
                    c = a + (b - a) * i // n + max(-slack, min(slack, shift))
                    add((c, value) if fixed else (value, c), 1000)

    out = []
    w0, d0 = _shell(trees[0])
    for u, v, level in kept:
        if u in (half, w0 - half) and v not in (half, d0 - half):
            du, dv = COL_SHORT, COL_LONG
        else:
            du, dv = COL_LONG, COL_SHORT
        # corners sit flush with the outer faces
        cu = 0 if u == half else w0 - du if u == w0 - half else u - du // 2
        ends = [d for d in (_shell(t)[1] for t in trees[:level + 1]) if v <= d]
        cv = min(max(0, v - dv // 2), min(ends) - dv)
        out.append((cu, cv, du, dv, level))
    return out


def rebuild(plan: Plan, pinned: str | None = None) -> None:
    """Recompute the whole plan in place, with the way up to the terrace that the user chose. Until then it is open steps outside
    for one floor, which take no space from the rooms, and the stairs of the house for more. Raises OpError when the rooms do not fit."""
    ways = [plan.stairs] if plan.stairs else ["inside"] if plan.floors > 1 else ["outside", None] if plan.drawn else ["outside", "inside", None]
    start, error, best = plan.model_copy(deep=True), None, None
    if plan.floors == 1 and not plan.drawn and not plan.scheme and compose.wanted(plan):
        first = start.model_copy(deep=True)       # the rooms first, so that every way to the terrace starts from the same house
        first.rooms = [r for r in first.rooms if not r.auto and (r.type != "stair" or plan.stairs == "inside")]
        try:
            compose.solve(first, pinned)
            start.scheme = first.scheme
        except NoFit:                             # no way to the terrace makes more space
            raise layout.no_space(plan, False) from None

    @lru_cache
    def usual() -> tuple[int, int]:
        """Missing windows and doors, and rooms with a poor way in, when nothing leads to the terrace. Some plans have them with or without steps."""
        new = start.model_copy(deep=True)
        if start.floors == 1:
            new.rooms = [r for r in new.rooms if r.type != "stair"]
        return _rebuild(new, pinned, False), len(metrics.poorly_reached(new))

    for way in ways:
        if way is None and best:
            break
        new = start.model_copy(deep=True)
        if plan.floors == 1:
            stairs = [r for r in new.rooms if r.type == "stair" and not r.auto]
            others = any(r.type != "stair" for r in new.rooms)
            if way == "inside" and not stairs and others:
                new.rooms.append(Room(id="stair_1", type="stair"))
            elif way != "inside" or not others:
                new.rooms = [r for r in new.rooms if r not in stairs]
        try:
            faults = _with_steps(new, pinned, usual) if way == "outside" else (_rebuild(new, pinned, way == "inside"), len(metrics.poorly_reached(new)))
        except OpError as e:
            error = error or e
            continue
        if best is None or faults < best[0]:
            best = faults, new
        if best[0] <= (0, 0) or way == "outside" and best[0] <= usual():
            break
    if best is None:
        raise error
    _take(plan, best[1])


def _take(plan: Plan, new: Plan) -> None:
    for k in ("rooms", "doors", "windows", "walls", "columns", "terrace", "decks", "drawn", "links", "scheme"):
        setattr(plan, k, getattr(new, k))


def _with_steps(plan: Plan, pinned: str | None, usual: Callable[[], tuple[int, int]]) -> tuple[int, int]:
    """Open steps beside the house. When there is no space for them, the rooms move up a little."""
    best = None
    for keep in terrace.reserves(plan):
        new = plan.model_copy(deep=True)
        try:
            faults = _rebuild(new, pinned, False, keep, True), len(metrics.poorly_reached(new))
        except OpError:
            continue
        if best is None or faults < best[0]:
            best = faults, new
        if faults == (0, 0) or faults <= usual():
            break
    if best is None or best[0][0] and best[0][0] > usual()[0]:
        raise OpError("Not enough space for the terrace stairs outside the house. Try stairs inside the house, or smaller rooms.")
    _take(plan, best[1])
    return best[0]


def _rebuild(plan: Plan, pinned: str | None, inside: bool, keep: tuple[int, int] = (0, 0), steps: bool = False) -> int:
    """Returns how many doors and windows are missing."""
    try:
        frame, floors, _ = (trace if plan.drawn else compose if compose.wanted(plan) else layout).solve(plan, pinned, keep)
    except NoFit:
        if any(keep):
            raise OpError("Not enough space.") from None
        raise layout.no_space(plan, plan.drawn or not compose.wanted(plan)) from None
    plan.terrace = None
    old_doors = {d.id: d for d in plan.doors}
    manual = [d for d in plan.doors if not d.auto]
    manual_windows = [w for w in plan.windows if not w.auto]
    passages = {r.id: r for r in plan.rooms if r.auto}
    plan.rooms = [r for r in plan.rooms if not r.auto]
    plan.doors, plan.windows, plan.walls, plan.columns = [], [], [], []
    if floors[0] is None:
        return 0
    trees = [f[0] for f in floors]
    for floor, tree in enumerate(trees):
        w, d = _shell(tree)
        walls = [("u", 0, 0, w, OUTER, True), ("u", 0, d - OUTER, w, OUTER, True),
                 ("v", 0, OUTER, OUTER, d - 2 * OUTER, True), ("v", w - OUTER, OUTER, OUTER, d - 2 * OUTER, True)]
        walls += [(*c, False) for c in _cuts(tree)]
        for axis, u, v, du, dv, outer in walls:
            x, y, ww, hh = frame.rect(u, v, du, dv)
            plan.walls.append(Wall(x=m(x), y=m(y), w=m(ww), h=m(hh), floor=floor, outer=outer, along=frame.along(axis)))
        for n in leaves(tree):
            r = n.room
            if r.auto:
                r = Room(**r.model_dump())
                if was := passages.get(r.id):
                    r.style, r.extra, r.placed, r.without = was.style, was.extra, was.placed, was.without
                n.room = r
                plan.rooms.append(r)
            x, y, ww, hh = frame.rect(*n.box)
            r.x, r.y, r.w, r.h = m(x), m(y), m(ww), m(hh)
            if r.type == "stair":             # the side the steps start and arrive at
                u, v, du, dv = n.box
                far = floors[floor][3]
                a, b, c, d = frame.rect(u + du - 1 if far else u, v, 1, dv) if n.turned else frame.rect(u, v + dv - 1 if far else v, du, 1)
                r.foot = ("S" if b == y else "N") if d == 1 else ("W" if a == x else "E")
            r.want_w = r.w if r.want_w is not None else None
            r.want_h = r.h if r.want_h is not None else None
    _rails(plan)
    best = None
    ways = _steps_to_try(list(terrace.places(plan)), 40 if plan.drawn else 12) if steps else [None]
    if not ways:
        raise OpError("Not enough space for the terrace stairs outside the house. Try stairs inside the house, or smaller rooms.")
    options = list(_pillar_options(trees))
    # a few pillar positions for every place of the steps, then all of them for the best place
    for way, option in itertools.chain(itertools.product(ways, options[:3]), ((None, o) for o in options[3:])):
        if way is None and steps:
            way = best[4]
        plan.terrace = way and Terrace(stairs="outside", x=0, y=0, w=0, h=0, parapet=[], parapet_height=0, outside=way)
        plan.columns = []
        for i, (u, v, du, dv, top) in enumerate(_columns(trees, *option), 1):
            x, y, w, h = frame.rect(u, v, du, dv)
            plan.columns.append(Column(id=f"P{i}", x=m(x), y=m(y), w=m(w), h=m(h), top_floor=top))
        plan.doors, plan.windows = [], []
        for d in manual:
            _restore(plan, d.model_copy(), plan.doors)
        for floor, (tree, parent, start, _) in enumerate(floors):
            _doors(plan, frame, leaves(tree), parent, start, floor, old_doors)
            decks.doors(plan, floor, old_doors)
        for w in manual_windows:
            _restore(plan, w.model_copy(), plan.windows)
        dark = _windows(plan)
        kept = sum(not o.auto for o in [*plan.doors, *plan.windows])
        problems = 10 * _missing_doors(plan, floors) + dark + 10 * (len(manual) + len(manual_windows) - kept)
        if best is None or problems < best[0]:
            best = problems, plan.columns, plan.doors, plan.windows, way
        if not problems:
            break
    problems, plan.columns, plan.doors, plan.windows, way = best
    decks.name(plan)
    terrace.finish(plan, way, inside, passages.get(terrace.HEAD))
    return problems


def _steps_to_try(places: list, most: int) -> list:
    """The best places, and then a few of every kind along every wall, for a house whose windows are in the way."""
    by = {}
    for s in places[most:]:
        by.setdefault((s.kind, s.wall), []).append(s)
    return places[:most] + [x for some in by.values() for x in some[::max(1, len(some) // 4)]][:24]


def balcony_of(plan: Plan, r: Room, wall: str) -> tuple[Room, float, float] | None:
    """The balcony on the other side of a wall, with the stretch they share."""
    return next(((q, lo, hi) for q, lo, hi in neighbours(plan, r, wall) if compose.use(q) in ("balcony", "courtyard")), None) if plan.scheme else None


def _rails(plan: Plan) -> None:
    """The outer walls of a balcony are handrails, from corner to corner."""
    if not plan.scheme:
        return
    out: list[Wall] = []
    for w in plan.walls:
        along = w.along == "x"
        a, b = (w.x, w.x + w.w) if along else (w.y, w.y + w.h)
        cuts = []
        for r in plan.rooms if w.outer else ():
            if r.floor != w.floor or compose.use(r) not in ("balcony", "sitout"):
                continue
            side = next((s for s in (("N", "S") if along else ("E", "W")) if abs({"N": w.y, "S": w.y + w.h, "E": w.x, "W": w.x + w.w}[s] - face(r, s)) < 5e-4), None)
            if side:
                lo = r.x if along else r.y
                hi = lo + span(r, side)
                lo, hi = (a if lo - a < 0.3 else lo), (b if b - hi < 0.3 else hi)
                cuts.append((lo, hi))
        at = a
        for lo, hi in [*sorted(cuts), (b, b)]:
            for p, q, rail in ((at, lo, False), (lo, hi, True)):
                if q - p > 1e-6:
                    size = {"x": p, "w": round(q - p, 3)} if along else {"y": p, "h": round(q - p, 3)}
                    out.append(w.model_copy(update={**size, "rail": rail}) if cuts else w)
            at = hi
    plan.walls = out


def _pillar_options(trees: list[Node]):
    """Pillar positions to try, usual ones first."""
    for more in (0, 1):
        for shift in (0, 300, -300, 600, -600, 900, -900, 1200, -1200):
            yield shift, more, None
    for skip in range(2 * sum(1 for t in trees for _ in _cuts(t))):
        for shift in (0, 600, -600):
            yield shift, 0, skip


def _missing_doors(plan: Plan, floors) -> int:
    """How many rooms the layout meant to connect are left without a door between them."""
    links = {frozenset((d.room, d.to)) for d in plan.doors if d.to}
    missing = 0
    for tree, parent, *_ in floors:
        ids = [n.room.id for n in leaves(tree)]
        missing += sum(frozenset((ids[i], ids[p])) not in links for i, p in parent.items())
    missing += sum(r.type == "parking" and not any(d.room == r.id and d.kind == "gate" for d in plan.doors) for r in plan.rooms)
    return missing + (front_door(plan) is None)


def front_door(plan: Plan) -> Door | None:
    ground = {r.id for r in plan.rooms if r.floor == 0}
    porch = {r.id for r in plan.rooms if compose.use(r) == "sitout"}
    return next((d for d in plan.doors if d.to is None and d.kind == "door" and d.room in ground), None) or (
        next((d for d in plan.doors if porch & {d.room, d.to} and d.kind == "door"), None) if any(d.to is None and d.room in porch for d in plan.doors) else None)


def roof_door(plan: Plan, r: Room, sides: set[str]) -> None:
    """From the stair room to the terrace: at the end where the steps arrive, opening away from them."""
    for wall in sorted(sides, key=lambda w: w != r.foot):
        lo = r.x if wall in "NS" else r.y
        lo, hi = _before_steps(r, wall, lo, lo + span(r, wall))
        s = fit_opening(plan, r, wall, 0.9, lo, hi, centre=True)
        if s is not None:
            plan.doors.append(Door(id=f"door_{r.id}", room=r.id, wall=wall, width=0.9, offset=round(s - (r.x if wall in "NS" else r.y), 3), swing="out"))
            return


# --- openings, in plot coordinates ---

def span(r: Room, wall: str) -> float:
    return r.w if wall in "NS" else r.h


def interval(r: Room, o: Door | Window) -> tuple[float, float]:
    start = (r.x if o.wall in "NS" else r.y) + o.offset
    return start, start + o.width


def neighbours(plan: Plan, r: Room, wall: str) -> list[tuple[Room, float, float]]:
    """Rooms behind a wall, with the stretch of wall they share."""
    out = []
    for q in plan.rooms:
        if q.floor != r.floor or q is r:
            continue
        gap = {"N": q.y - r.y - r.h, "S": r.y - q.y - q.h, "E": q.x - r.x - r.w, "W": r.x - q.x - q.w}[wall]
        if mm(gap) != INNER:
            continue
        a, b = ((r.x, r.x + r.w), (q.x, q.x + q.w)) if wall in "NS" else ((r.y, r.y + r.h), (q.y, q.y + q.h))
        lo, hi = max(a[0], b[0]), min(a[1], b[1])
        for s in (r, q):
            if s.type == "stair" and s.foot:
                lo, hi = _before_steps(s, wall if s is r else OPPOSITE[wall], lo, hi)
        if hi - lo > 0.01:
            out.append((q, lo, hi))
    return out


def _before_steps(s: Room, wall: str, lo: float, hi: float) -> tuple[float, float]:
    """The part of a stretch of the stairs' wall where a door does not open on to a flight."""
    if wall == s.foot:
        return lo, hi
    if wall == OPPOSITE[s.foot]:
        return lo, lo
    long, start = (s.h, s.y) if s.foot in "NS" else (s.w, s.x)
    room = long - m(layout.FLIGHT - MARGIN)
    return (max(lo, start + long - room), hi) if s.foot in "NE" else (lo, min(hi, start + room))


def face(r: Room, wall: str) -> float:
    return {"N": r.y + r.h, "S": r.y, "E": r.x + r.w, "W": r.x}[wall]


def is_outer(plan: Plan, r: Room, wall: str) -> bool:
    at = face(r, wall)
    for w in plan.walls:
        if w.outer and w.floor == r.floor and w.along == ("x" if wall in "NS" else "y"):
            edge = {"N": w.y, "S": w.y + w.h, "E": w.x, "W": w.x + w.w}[wall]
            if abs(edge - at) < 5e-4:
                return True
    return False


def blocked(plan: Plan, r: Room, wall: str, skip: str | None = None) -> list[tuple[float, float]]:
    """Stretches of a wall taken by pillars and other openings."""
    at, out = face(r, wall), []
    thick = OUTER / 1000 if is_outer(plan, r, wall) else INNER / 1000
    lo, hi = (at, at + thick) if wall in "NE" else (at - thick, at)
    horizontal = wall in "NS"
    for c in plan.columns:
        if c.top_floor < r.floor:
            continue
        a, b = (c.y, c.y + c.h) if horizontal else (c.x, c.x + c.w)
        if a < hi - 1e-6 and b > lo + 1e-6:
            s = c.x if horizontal else c.y
            out.append((s, s + (c.w if horizontal else c.h)))
    s = plan.terrace and plan.terrace.outside
    if s and s.wall == wall and r.floor < plan.floors and is_outer(plan, r, wall):     # open steps climb past this part of the wall
        a = s.x if horizontal else s.y
        out.append((a, a + (s.w if horizontal else s.h)))
    rooms = {q.id: q for q in plan.rooms}
    for o in [*plan.doors, *plan.windows]:
        q = rooms[o.room]
        if o.id == skip or q.floor != r.floor or (o.wall in "NS") != horizontal:
            continue
        other = face(q, o.wall)
        if abs(other - at) < 0.35 and lo - 0.01 <= other <= hi + 0.01:
            out.append(interval(q, o))
    return out


def fit_opening(plan: Plan, r: Room, wall: str, width: float, lo: float, hi: float, at: float | None = None,
                centre: bool = False, skip: str | None = None, near: float | None = None) -> float | None:
    """Start of a free stretch for an opening, or None. Whole millimetres, clear of pillars and corners."""
    pad = MARGIN / 1000
    taken = [(a - 0.05, b + 0.05) for a, b in blocked(plan, r, wall, skip)]

    def free(s):
        return s >= lo + pad - 1e-6 and s + width <= hi - pad + 1e-6 and all(s + width <= a + 1e-6 or s >= b - 1e-6 for a, b in taken)

    if at is not None:
        return at if free(at) else None
    options = [lo + pad, hi - pad - width] + [b for _, b in taken] + [a - width for a, _ in taken]
    if centre:
        options.append((lo + hi - width) / 2)
    if near is not None:                      # as close as possible to where the drawing has it
        options.append(near - width / 2)
    good = [s for s in (round(math.ceil(o * 1000 - 1e-6) / 1000, 3) for o in options) if free(s)]
    if not good:
        return None
    if near is not None:
        return min(good, key=lambda s: abs(s + width / 2 - near))
    return min(good, key=lambda s: abs(s + width / 2 - (lo + hi) / 2)) if centre else min(good)


def _restore(plan: Plan, o: Door | Window, into: list) -> None:
    """Keep an opening the user placed if it still fits; otherwise the automatic one takes over."""
    r = next((r for r in plan.rooms if r.id == o.room), None)
    if r is None:
        return
    start, _ = interval(r, o)
    sides = [(None, start - o.offset, start - o.offset + span(r, o.wall))] if is_outer(plan, r, o.wall) else (
        [] if isinstance(o, Window) else neighbours(plan, r, o.wall))
    for q, lo, hi in sides:
        if fit_opening(plan, r, o.wall, o.width, lo, hi, at=start) is not None:
            if isinstance(o, Door):
                o.to = q.id if q else None
            into.append(o)
            return


def _doors(plan: Plan, frame: Frame, nodes: list[Node], parent, start, floor, old) -> None:
    def add(r: Room, wall: str, width: float, lo: float, hi: float, to: str | None, kind="door", tag="") -> None:
        did = f"door_{r.id}{tag}"
        if any(d.id == did for d in plan.doors):
            return
        s = fit_opening(plan, r, wall, width, lo, hi, centre=kind in ("gate", "open"), near=_drawn_at(plan, r, wall, to) if kind == "door" else None)
        if s is None:
            return
        was = old.get(did)
        offset = round(s - (r.x if wall in "NS" else r.y), 3)
        keep = was is not None and (was.turned or was.swing == "out")
        # unless the user chose, the door opens in against the nearest side wall, which leaves the most free floor
        near_start = offset <= span(r, wall) - offset - width
        plan.doors.append(Door(id=did, room=r.id, wall=wall, width=width, to=to, kind=kind, offset=offset, turned=keep,
                               hinge=was.hinge if keep else "left" if near_start == (wall in "NW") else "right",
                               swing=was.swing if keep else "in"))

    front = next((trace.fraction(x, frame.road)[0] for x in plan.links if x.b is None and x.a == nodes[start].room.id), None) if floor == 0 else None
    if front and front != frame.road and is_outer(plan, nodes[start].room, front):       # the drawing has the front door on another side
        r = nodes[start].room
        lo = r.x if front in "NS" else r.y
        add(r, front, 1.0, lo, lo + span(r, front), None)
    if floor == 0:
        for i, n in enumerate(nodes):
            r = n.room
            sitout = compose.use(r) == "sitout" and not plan.drawn and n.room is not nodes[start].room
            shop = compose.use(r) == "shop"
            if not frame.on_road(n.box, OUTER) or not (r.type == "parking" or i == start or sitout or shop):
                continue
            lo = r.x if frame.road in "NS" else r.y
            hi = lo + span(r, frame.road)
            if sitout:                        # people walk in between the handrails, and the front door is behind it
                add(r, frame.road, 1.4, lo, hi, None, "open")
            elif shop:                        # a wide opening with a roller shutter
                for w in (hi - lo - 0.3, 3.0, 2.4, 1.8, 1.5, 1.2):
                    if w <= 3.6 and fit_opening(plan, r, frame.road, round(w, 3), lo, hi, centre=True) is not None:
                        add(r, frame.road, round(w, 3), lo, hi, None, "gate", tag="_shop")
                        break
            elif r.type == "parking":
                more = [hi - lo - 0.1 * k for k in range(4, int((hi - lo - 2.3) * 10))] if plan.scheme else []
                for w in (hi - lo - 0.3, *more, 2.3, 2.1):     # pillars at the corners can narrow the gate
                    if fit_opening(plan, r, frame.road, round(w, 3), lo, hi, centre=True) is not None:
                        add(r, frame.road, round(w, 3), lo, hi, None, "gate")
                        break
            else:
                width = next((w for w in (1.0, 0.9) if fit_opening(plan, r, frame.road, w, lo, hi) is not None), 1.0)
                add(r, frame.road, width, lo, hi, None)
    for i, p in sorted(parent.items()):
        r, q = nodes[i].room, nodes[p].room
        if plan.scheme and (kind := _opening(r, q)) and _wide_opening(plan, r, q, kind):
            continue
        tag = "_car" if r.type == "parking" else ""     # the other room keeps its own door as well
        if r.type == "parking" or (r.type == "stair" and floor == 0 and q.type == "parking"):
            r, q = (q, r) if r.type == "parking" else (r, q)
        wall = next(w for w in "NSEW" if any(b is q for b, _, _ in neighbours(plan, r, w)))
        lo, hi = next((lo, hi) for b, lo, hi in neighbours(plan, r, wall) if b is q)
        width = min(layout.door_width(r.type), layout.door_width(q.type)) / 1000
        did = f"door_{r.id}{tag}"
        if any(d.id == did and d.to is None for d in plan.doors):   # this room already has the outside door
            r, q, wall = q, r, OPPOSITE[wall]
        add(r, wall, width, lo, hi, q.id, tag=tag)
    _more_doors(plan, nodes, floor, add)


def _opening(r: Room, q: Room) -> str | None:
    """How two rooms of a planned house join when it is not with a door."""
    uses, lobby = {compose.use(r), compose.use(q)}, ("hall", "passage", "dining", "stair")
    own = q.id == r.attached_to or r.id == q.attached_to
    if "balcony" in uses or "courtyard" in uses and r.type in lobby and q.type in lobby:
        return "glass"
    if uses & {"courtyard", "shop"}:
        return None
    if "dressing" in uses:
        return "open" if own else None
    if uses & {"store", "utility", "sitout"}:
        return None
    if r.type in lobby and q.type in lobby:
        return "open"
    return "open" if (r.open and q.type in lobby) or (q.open and r.type in lobby) else None


def _wide_opening(plan: Plan, r: Room, q: Room, kind: str) -> bool:
    """The widest stretch between two rooms that is free of pillars, from wall to wall. A sliding door stands in the middle of it."""
    if q.type == "bedroom" and compose.use(r) == "dressing":
        r, q = r, q
    for wall in "NSEW":
        hit = next(((lo, hi) for b, lo, hi in neighbours(plan, r, wall) if b is q), None)
        if not hit:
            continue
        lo, hi = hit
        free, at = [], lo
        for a, b in sorted((a, b) for a, b in blocked(plan, r, wall) if b > lo and a < hi):
            free.append((at, a))
            at = max(at, b)
        a, b = max([*free, (at, hi)], key=lambda s: s[1] - s[0])
        if kind == "glass":
            a, b = a + 0.1, b - 0.1
            wide = min(2.4, b - a)
            a = (a + b - wide) / 2
            b = a + wide
        a, b = math.ceil(a * 1000 - 1e-6) / 1000, math.floor(b * 1000 + 1e-6) / 1000
        if b - a < (1.2 if kind == "glass" else 0.9):
            return False
        height = DOOR_H if kind == "glass" else OPEN_H
        plan.doors.append(Door(id=f"door_{r.id}", room=r.id, wall=wall, width=round(b - a, 3), to=q.id, kind=kind, height=height,
                               offset=round(a - (r.x if wall in "NS" else r.y), 3)))
        return True
    return False


def _drawn_at(plan: Plan, r: Room, wall: str, to: str | None) -> float | None:
    """The middle of a door in the drawing, along the wall between two rooms."""
    for x in plan.links:
        if (x.a, x.b) == (r.id, to) or (x.b, x.a) == (r.id, to):
            q = next(q for q in plan.rooms if q.id == x.a)
            side, at = trace.fraction(x, plan.plot.road_sides[0])
            if side == (wall if q is r else OPPOSITE[wall]):
                return (q.x if side in "NS" else q.y) + at * span(q, side)
    return None


def _more_doors(plan: Plan, nodes: list[Node], floor: int, add: Callable) -> None:
    """Doors of the drawing that are not on the usual way into a room."""
    rooms = {n.room.id: n.room for n in nodes}
    have = {frozenset((d.room, d.to)) for d in plan.doors}
    for i, x in enumerate(plan.links):
        if x.a not in rooms or frozenset((x.a, x.b)) in have or "parking" in (rooms[x.a].type, x.b and rooms[x.b].type) and x.b is None:
            continue
        r, side = rooms[x.a], trace.fraction(x, plan.plot.road_sides[0])[0]
        if x.b is None:
            if floor == 0 and is_outer(plan, r, side):
                lo = r.x if side in "NS" else r.y
                add(r, side, layout.door_width(r.type) / 1000, lo, lo + span(r, side), None, tag=f"_d{i + 1}")
            continue
        q = rooms[x.b]
        hit = next(((lo, hi) for b, lo, hi in neighbours(plan, r, side) if b is q), None)
        if hit:
            add(r, side, min(layout.door_width(r.type), layout.door_width(q.type)) / 1000, *hit, q.id, tag=f"_d{i + 1}")


def window_need(r: Room) -> float:
    v = values.load()["ventilation"]
    if r.type == "bathroom":
        return v["bathroom_sqm"]
    return r.w * r.h * v["min_ratio"] * (v["kitchen_factor"] if r.type == "kitchen" else 1)


def _windows(plan: Plan) -> int:
    """Add windows until every room has the light and air it needs. Returns how many rooms fall short."""
    short = 0
    for r in plan.rooms:
        if r.type not in NEEDS_AIR:
            continue
        more = {"large": 1.7, "full": 2.4}.get(r.style.get("windows", ""), 1)          # the user wants more than the rules ask for
        need = window_need(r) - sum(w.width * w.height for w in plan.windows if w.room == r.id)
        least, need = need * (more - 1), need * more
        height, sill = (0.6, 1.5) if r.type == "bathroom" else (WINDOW_H, SILL) if r.style.get("windows") != "full" else (WINDOW_H + SILL - 0.3, 0.3)
        walls = sorted((w for w in "NSEW" if is_outer(plan, r, w)), key=lambda w: -span(r, w))
        walls += [w for w in "NSEW" if balcony_of(plan, r, w)]         # Rule 52(16): a window may also open into an open verandah
        n = sum(w.room == r.id for w in plan.windows)
        for wall in walls * 2:
            if need <= 1e-9:
                break
            lo = r.x if wall in "NS" else r.y
            hi = lo + span(r, wall)
            low = lo
            if not is_outer(plan, r, wall):
                _, lo, hi = balcony_of(plan, r, wall)
            width = max(0.6, math.ceil(need / height * 20) / 20)
            while width >= 0.6 - 1e-9:
                s = fit_opening(plan, r, wall, round(width, 3), lo, hi, centre=True)
                if s is not None:
                    n += 1
                    plan.windows.append(Window(id=f"window_{r.id}" + (f"_{n}" if n > 1 else ""), room=r.id, wall=wall,
                                               offset=round(s - low, 3), width=round(width, 3), height=height, sill=sill))
                    need -= width * height
                    break
                width -= 0.05
        short += need - least > 1e-9
    return short


def swing(plan: Plan, d: Door) -> dict:
    """Hinge, closed tip and open tip of a door leaf, in plot metres."""
    r = next(r for r in plan.rooms if r.id == d.room)
    a, b = interval(r, d)
    inward = {"N": (0, -1), "S": (0, 1), "E": (-1, 0), "W": (1, 0)}[d.wall]
    # facing the wall from inside, "left" is west for N, east for S, north for E, south for W
    at_start = (d.hinge == "left") == (d.wall in "NW")
    h, t = (a, b) if at_start else (b, a)
    thick = (OUTER if d.to is None else INNER) / 1000
    line = face(r, d.wall)
    if d.swing == "out":
        line += thick if d.wall in "NE" else -thick
        inward = (-inward[0], -inward[1])
    point = (lambda s: (s, line)) if d.wall in "NS" else (lambda s: (line, s))
    hx, hy = point(h)
    tx, ty = point(t)
    return {"id": d.id, "floor": r.floor, "hinge": [round(hx, 3), round(hy, 3)], "closed": [round(tx, 3), round(ty, 3)],
            "open": [round(hx + inward[0] * d.width, 3), round(hy + inward[1] * d.width, 3)]}


def opening_rect(plan: Plan, o: Door | Window) -> tuple[float, float, float, float]:
    r = next(r for r in plan.rooms if r.id == o.room)
    a, b = interval(r, o)
    thick = (OUTER if (isinstance(o, Window) or o.to is None) and is_outer(plan, r, o.wall) else INNER) / 1000
    at = face(r, o.wall)
    lo = at if o.wall in "NE" else at - thick
    box = (a, lo, b - a, thick) if o.wall in "NS" else (lo, a, thick, b - a)
    return tuple(round(v, 3) for v in box)


def require_kept(plan: Plan, oid: str) -> None:
    if not any(o.id == oid and not o.auto for o in [*plan.doors, *plan.windows]):
        raise OpError("That opening does not fit there. It needs a clear stretch of wall away from corners, pillars and other openings.")
