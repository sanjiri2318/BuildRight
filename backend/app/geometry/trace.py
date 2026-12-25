"""Houses built from a drawing the user already has. The rooms keep their places and the shares of the house they were
drawn with; sizes the user typed are kept exactly.

The rectangles of the drawing are cut into nested rows and columns, the same tree the layout engine uses, so walls,
pillars, doors and everything after them are worked out in the same way. All sizes are whole millimetres.
"""
from __future__ import annotations
from dataclasses import dataclass
from statistics import median
from ..schemas.operations import DrawnFloor, UseDrawing
from ..schemas.plan import Drawn, Link, OpError, Plan, Room
from .layout import INNER, OUTER, SIZES, STAIR, Node, NoFit, Sizer, _score, leaves, touching
from .plot import OPPOSITE, Frame

LEAST = 900                                   # the narrowest any drawn room may get
SNAP = 0.03                                   # edges this close, as a share of the house, are one wall
LONG_STAIR, WIDE_STAIR = STAIR[1], 2600
NAMED = {"store": "Store", "utility": "Utility", "sitout": "Sit-out", "balcony": "Balcony", "study": "Study"}
TAMIL = {"store": "சேமிப்பு அறை", "utility": "வேலை இடம்", "sitout": "திண்ணை", "balcony": "பால்கனி", "study": "படிப்பறை"}


@dataclass
class Box:
    """A room of the drawing, seen from the road: u to the right, v into the plot. Shares of the house, 0 to 1."""
    i: int
    u0: float
    v0: float
    u1: float
    v1: float

    def span(self, axis: str) -> tuple[float, float]:
        return (self.u0, self.u1) if axis == "u" else (self.v0, self.v1)

    def clip(self, axis: str, lo: float, hi: float) -> Box:
        a, b = self.span(axis)
        a, b = min(max(a, lo), hi), max(min(b, hi), lo)
        return Box(self.i, a, self.v0, b, self.v1) if axis == "u" else Box(self.i, self.u0, a, self.u1, b)

    @property
    def area(self) -> float:
        return max(0, self.u1 - self.u0) * max(0, self.v1 - self.v0)


def _cut(boxes: list[Box], region: Box):
    """Nested cuts as (axis, kids) or (index, region), with the area that had to change hands. A room that crosses the best
    cut keeps its larger part, and the room on the other side takes the rest."""
    if len(boxes) == 1:
        return (boxes[0].i, region), 0.0
    best = None
    for axis in "uv":
        lo, hi = region.span(axis)
        for at in sorted({round(e, 6) for b in boxes for e in b.span(axis)}):
            if not lo + 1e-6 < at < hi - 1e-6:
                continue
            first = [b for b in boxes if sum(b.span(axis)) / 2 <= at]
            second = [b for b in boxes if b not in first]
            if not first or not second:
                continue
            lost = sum(b.clip(axis, at, hi).area for b in first) + sum(b.clip(axis, lo, at).area for b in second)
            even = abs(len(first) - len(second))
            if best is None or (round(lost, 4), even) < best[0]:
                best = (round(lost, 4), even), axis, at, first, second
    if best is None:                          # rooms drawn over each other
        raise OpError("Two rooms in the drawing are in the same place. Move or delete one of them.")
    (lost, _), axis, at, first, second = best
    lo, hi = region.span(axis)
    a, la = _cut([b.clip(axis, lo, at) for b in first], region.clip(axis, lo, at))
    b, lb = _cut([b.clip(axis, at, hi) for b in second], region.clip(axis, at, hi))
    kids = [k for t in (a, b) for k in (t[1] if t[0] == axis else [t])]
    return (axis, kids), lost + la + lb


def _snap(values: list[float]) -> dict[float, float]:
    """Edges that are nearly in line become one line."""
    out, group = {}, []
    for v in [*sorted(set(values)), 9.0]:
        if group and v - group[0] > SNAP:
            at = 0.0 if group[0] < SNAP else 1.0 if group[-1] > 1 - SNAP else sum(group) / len(group)
            out.update(dict.fromkeys(group, at))
            group = []
        group.append(v)
    return out


def _turn(road_at: str, compass: str, x: float, y: float) -> tuple[float, float]:
    """A point of the picture (shares, y down) as (u, v), without ever mirroring the house. u grows to the east or north."""
    right, back = {"bottom": (x, 1 - y), "top": (1 - x, y), "left": (y, x), "right": (1 - y, 1 - x)}[road_at]
    return (right if compass in "SE" else 1 - right), back


def _boxes(floor: DrawnFloor, frame, road_at: str, compass: str) -> list[Box]:
    x0, y0, w, h = frame
    out = []
    for i, r in enumerate(floor.rooms):
        a = _turn(road_at, compass, (r.x - x0) / w, (r.y - y0) / h)
        b = _turn(road_at, compass, (r.x + r.w - x0) / w, (r.y + r.h - y0) / h)
        out.append(Box(i, min(a[0], b[0]), min(a[1], b[1]), max(a[0], b[0]), max(a[1], b[1])))
    us, vs = _snap([e for b in out for e in b.span("u")]), _snap([e for b in out for e in b.span("v")])
    out = [Box(b.i, us[b.u0], vs[b.v0], us[b.u1], vs[b.v1]) for b in out]
    if any(b.area <= 0 for b in out):
        raise OpError("A room in the drawing is too thin. Make it wider or delete it.")
    return out


def _outline(floor: DrawnFloor) -> tuple[float, float, float, float]:
    x, y = min(r.x for r in floor.rooms), min(r.y for r in floor.rooms)
    return x, y, max(r.x + r.w for r in floor.rooms) - x, max(r.y + r.h for r in floor.rooms) - y


def _scale(p: UseDrawing) -> tuple[float, bool]:
    """Metres for one unit of the drawing, and whether that is known or only a sensible size for such rooms."""
    if p.scale:
        return p.scale, True
    known = [(want + INNER / 1000) / drawn for f in p.floors for r in f.rooms for want, drawn in ((r.want_w, r.w), (r.want_h, r.h)) if want]
    if known:
        return median(known), True
    usual = []
    for f in p.floors:
        for r in f.rooms:
            kind = kind_of(r.kind)
            if kind not in ("passage", "stair"):
                (_, a), (_, b) = SIZES[kind]
                usual.append((a * b * r.spaces / 1e6 / (r.w * r.h)) ** 0.5)
    return median(usual) if usual else 10 / max(_outline(p.floors[0])[2:]), False


def kind_of(kind: str) -> str:
    return {"study": "bedroom"}.get(kind, "passage" if kind in NAMED else kind)


def read(plan: Plan, p: UseDrawing, lang: str = "en") -> None:
    """Replace the rooms of the plan with the ones in the drawing."""
    compass = plan.plot.road_sides[0]
    along = p.road in ("bottom", "top")       # the picture's width runs along the road
    k, known = _scale(p)
    plan.floors, plan.rooms, plan.doors, plan.windows = len(p.floors), [], [], []
    plan.drawn, plan.links, plan.terrace, plan.stairs = [], [], None, None
    ground = _outline(p.floors[0])
    count: dict[str, int] = {}
    for f, floor in enumerate(p.floors):
        kinds = [kind_of(r.kind) for r in floor.rooms]
        if kinds.count("stair") > 1:
            raise OpError("Mark only one staircase on each floor.")
        if plan.floors > 1 and "stair" not in kinds:
            raise OpError("Mark the stairs on every floor of the drawing.")
        if f and "parking" in kinds:
            raise OpError("Car parking has to be on the ground floor.")
        frame = _outline(floor)
        boxes = _boxes(floor, frame, p.road, compass)
        cuts, _ = _cut(boxes, Box(-1, 0, 0, 1, 1))
        names = []
        for r, kind in zip(floor.rooms, kinds):
            count[kind] = count.get(kind, 0) + 1
            new = Room(id=f"{kind}_{count[kind]}", type=kind, floor=f, spaces=r.spaces if kind == "parking" else 1,
                       label=(r.label or "").strip() or (TAMIL if lang == "ta" else NAMED).get(r.kind))
            if r.kind in NAMED and kind == "passage":
                new.style = {"use": r.kind}
            if r.kind == "study":
                new.without, new.extra = ["bed", "bedside", "dresser"], ["study"]
            if kind != "stair":
                u, v = (r.want_w, r.want_h) if along else (r.want_h, r.want_w)
                new.want_w, new.want_h = (u, v) if compass in "NS" else (v, u)
            plan.rooms.append(new)
            names.append(new.id)
        size = (ground[2], ground[3]) if along else (ground[3], ground[2])
        plan.drawn.append(_tree(cuts, names, size[0] * k * 1000, size[1] * k * 1000))
        _links(plan, floor, frame, names, cuts, p.road, compass)
    plan.exact = known and not p.shrink
    if any(r.type == "stair" for r in plan.rooms):
        plan.stairs = "inside"
    for r in plan.rooms:                      # a bathroom whose only door is from a bedroom belongs to it
        doors = [x for x in plan.links if r.id in (x.a, x.b)]
        other = doors[0].b if len(doors) == 1 and doors[0].a == r.id else doors[0].a if len(doors) == 1 else None
        if r.type == "bathroom" and other and other.startswith("bedroom"):
            r.attached_to = other
    if known and not p.shrink:
        _must_fit(plan)


def _tree(cut, names: list[str], w: float, d: float) -> Drawn:
    if cut[0] in ("u", "v"):
        return Drawn(axis=cut[0], kids=[_tree(k, names, w, d) for k in cut[1]])
    i, b = cut
    return Drawn(room=names[i], u=max(LEAST, round((b.u1 - b.u0) * w) - INNER), v=max(LEAST, round((b.v1 - b.v0) * d) - INNER))


def _regions(cut) -> list[tuple[int, Box]]:
    return [cut] if cut[0] not in ("u", "v") else [x for k in cut[1] for x in _regions(k)]


def _links(plan: Plan, floor: DrawnFloor, frame, names: list[str], cuts, road_at: str, compass: str) -> None:
    """Every drawn door as the two rooms it joins, and how far along the wall of the first room it is."""
    x0, y0, w, h = frame
    regions = _regions(cuts)
    for d in floor.doors:
        u, v = _turn(road_at, compass, (d.x - x0) / w, (d.y - y0) / h)
        near = []
        for i, b in regions:
            for side, off, s, (lo, hi) in (("u0", u - b.u0, v, b.span("v")), ("u1", u - b.u1, v, b.span("v")),
                                          ("v0", v - b.v0, u, b.span("u")), ("v1", v - b.v1, u, b.span("u"))):
                if abs(off) < 0.06 and lo - 0.01 <= s <= hi + 0.01:
                    near.append((abs(off), i, side, min(1, max(0, (s - lo) / (hi - lo)))))
        near.sort()
        if not near:
            continue
        _, i, side, at = near[0]
        other = next((j for _, j, s, _ in near[1:] if j != i and s[0] == side[0] and s != side), None)
        if other is None and getattr(dict(regions)[i], side) not in (0, 1):
            continue
        link = Link(a=names[i], b=names[other] if other is not None else None, side=side, at=round(at, 3))
        if (link.b or plan.rooms[-1].floor == 0) and not any({x.a, x.b} == {link.a, link.b} for x in plan.links):
            plan.links.append(link)


def _must_fit(plan: Plan) -> None:
    frame = Frame(plan.plot, plan.floors)
    most = frame.width - 2 * OUTER, frame.depth - 2 * OUTER
    sizer = Tracer(plan, None, LEAST)
    need = [max(sizer.limits(sizer.node(t), a)[1] for t in plan.drawn) for a in "uv"]
    if need[0] > most[0] + 60 or need[1] > most[1] + 60:
        a, b, c, d = (x / 304.8 for x in (need[0] + 2 * OUTER, need[1] + 2 * OUTER, frame.width, frame.depth))
        raise OpError(f"The house in the drawing is {a:.1f} x {b:.1f} ft (along the road x into the plot), but only {c:.1f} x {d:.1f} ft may be built on this plot. "
                      "Check the sizes and the plot, or choose to shrink the house to fit.")


# --- placing ---

class Tracer(Sizer):
    """Sizes for drawn rooms: the drawn size is the usual one, and a typed size is fixed."""

    def __init__(self, plan: Plan, pinned: str | None, least: int | None = None):
        super().__init__(plan.plot.road_sides[0] in "NS", pinned, any(r.type == "dining" for r in plan.rooms))
        self.plan, self.floor_least, self.by_id = plan, least, {r.id: r for r in plan.rooms}

    def node(self, t: Drawn) -> Node:
        if t.room:
            r = self.by_id[t.room]
            return Node(room=r, drawn=(t.u, t.v), turned=r.type == "stair" and t.u > t.v)
        return Node(axis=t.axis, kids=[self.node(k) for k in t.kids])

    def _limits(self, n: Node, axis: str) -> tuple[int, int, int | None]:
        if n.room:
            r, i = n.room, 0 if axis == "u" else 1
            if r.type == "stair":
                lo = LONG_STAIR if (axis == "u") == n.turned else STAIR[0]
                return lo, max(lo, min(n.drawn[i], lo + WIDE_STAIR - STAIR[0])), None
            want = self.want(r, axis)
            if want is not None:
                return want, want, want
            lo = self.floor_least or SIZES[r.type][i][0]
            if r.type == "parking":
                sideways = n.drawn[0] > n.drawn[1] * 1.2 and r.spaces == 1
                short, long = (2100, 4000) if self.plan.exact else (2500, 5000)       # a measured drawing is kept, and the checks say what is wrong
                lo = (short if (axis == "u") != sideways else long) * (r.spaces if axis == "u" else 1)
            elif not self.floor_least:
                lo = max(lo, self.least(r)[1])
                if axis == "v" and n.box[2]:
                    lo = max(lo, -int(-self.least(r)[0] * 1e6 // n.box[2]))
            return lo, max(lo, n.drawn[i]), None
        parts = [self.limits(k, axis) for k in n.kids]
        if n.axis == axis:
            walls = INNER * (len(parts) - 1)
            return sum(p[0] for p in parts) + walls, sum(p[1] for p in parts) + walls, sum(p[2] for p in parts) + walls if all(p[2] for p in parts) else None
        pin = next((p[2] for k, p in zip(n.kids, parts) if p[2] and self.holds_pinned(k)), None)
        if pin:
            return pin, pin, pin
        lo, fixed = max(p[0] for p in parts), max((p[2] for p in parts if p[2]), default=None)
        return (lo, max(lo, fixed), max(lo, fixed)) if fixed else (lo, max(p[1] for p in parts), None)

    def place(self, n: Node, axis: str, start: int, length: int, stair: tuple[int, int] | None = None) -> None:
        """stair is where the stairs have to stand along this axis, for the floors above the ground floor."""
        u, v, du, dv = n.box
        n.box = (start, v, length, dv) if axis == "u" else (u, start, du, length)
        if n.room:
            return
        if n.axis != axis:
            for k in n.kids:
                self.place(k, axis, start, length, stair)
            return
        i = next((i for i, k in enumerate(n.kids) if any(x.room.type == "stair" for x in leaves(k))), None) if stair else None
        if i is None:
            sizes = self.share(n.kids, axis, length)
        else:
            a, s = stair
            begin, end = a, a + s
            before, after = self.around(n.kids[i], axis)
            sizes = self.share(n.kids, axis, length)
            usual = start + sum(sizes[:i]) + INNER * i
            if before:                        # the row with the stairs in it keeps its share, as long as they stay in it
                begin = min(usual, a - before)
            if after:
                end = max(usual + sizes[i], a + s + after)
            if i == 0:
                begin = start if before else begin
            if i == len(n.kids) - 1:
                end = start + length if after else end
            before, after = begin - start - INNER * (i > 0), start + length - end - INNER * (i < len(n.kids) - 1)
            if min(before, after) < 0 or i == 0 and before or i == len(n.kids) - 1 and after:
                raise NoFit
            sizes = [*self.share(n.kids[:i], axis, before), end - begin, *self.share(n.kids[i + 1:], axis, after)]
        for k, size in zip(n.kids, sizes):
            self.place(k, axis, start, size, stair)
            start += size + INNER

    def around(self, n: Node, axis: str) -> tuple[int, int]:
        """The least space rooms need on both sides of the stairs, inside one part of the house. 0 when the stairs reach its edge."""
        if n.room:
            return 0, 0
        i = next(i for i, k in enumerate(n.kids) if any(x.room.type == "stair" for x in leaves(k)))
        a, b = self.around(n.kids[i], axis)
        if n.axis == axis:
            a += sum(self.limits(k, axis)[0] + INNER for k in n.kids[:i])
            b += sum(self.limits(k, axis)[0] + INNER for k in n.kids[i + 1:])
        return a, b

    def share(self, kids: list[Node], axis: str, length: int) -> list[int]:
        """Lengths for rooms side by side. Free rooms share what typed sizes leave, in the proportions they were drawn with."""
        if not kids:
            return []
        parts = [self.limits(k, axis) for k in kids]
        room = length - INNER * (len(kids) - 1)
        free = {i for i, p in enumerate(parts) if p[2] is None}
        size = [p[1] for p in parts]
        if sum(size[i] for i in range(len(kids)) if i not in free) + sum(parts[i][0] for i in free) > room or not free:
            # typed sizes do not add up to the house: the largest that is not the latest request gives way
            if sum(size) != room:
                loose = [i for i, k in enumerate(kids) if i in free or not self.holds_pinned(k)]
                if not loose:
                    raise NoFit
                free |= {max(loose, key=lambda i: (i not in free, size[i], -i))}
        low = [min(p[0], LEAST) if p[2] and i in free else p[0] for i, p in enumerate(parts)]
        left, flex = room - sum(size[i] for i in range(len(kids)) if i not in free), sorted(free)
        while flex:
            total = sum(size[i] for i in flex)
            short = [i for i in flex if size[i] * left < low[i] * total]
            if not short:
                break
            for i in short:
                size[i] = low[i]
                left -= low[i]
                flex.remove(i)
        if left < 0 or left and not flex:
            raise NoFit
        total = sum(size[i] for i in flex)
        for i in flex:
            size[i] = size[i] * left // total
        for i in flex[:room - sum(size)]:
            size[i] += 1
        return size


def _ids(t: Drawn) -> list[str]:
    return [t.room] if t.room else [x for k in t.kids for x in _ids(k)]


def _without(t: Drawn, gone: set[str]) -> Drawn | None:
    if t.room:
        return None if t.room in gone else t
    kids = []
    for k in t.kids:
        if k := _without(k, gone):
            kids += k.kids if k.axis == t.axis else [k]
    return None if not kids else kids[0] if len(kids) == 1 else Drawn(axis=t.axis, kids=kids)


def _beside(t: Drawn, near: str, new: Drawn, axis: str, after: bool) -> Drawn:
    if t.room:
        return Drawn(axis=axis, kids=[t, new] if after else [new, t]) if t.room == near else t
    kids = []
    for k in t.kids:
        k = _beside(k, near, new, axis, after)
        kids += k.kids if k.axis == t.axis else [k]
    return Drawn(axis=t.axis, kids=kids)


def _leaf(r: Room) -> Drawn:
    (_, u), (_, v) = SIZES[r.type]
    return Drawn(room=r.id, u=u * r.spaces if r.type == "parking" else u, v=v)


def _best(plan: Plan, floor: int, r: Room, near: str | None) -> None:
    """Put a new room beside one that is there, where the whole floor works best."""
    tree, best = plan.drawn[floor], None
    beside = [near] if near else [r.attached_to] if r.attached_to in _ids(tree) else _ids(tree)
    for other in beside:
        for axis in "uv":
            for after in (True, False):
                t = _beside(tree, other, _leaf(r), axis, after)
                try:
                    trees, *_, cost = _placed(plan, [t] if not floor else [plan.drawn[0], t], r.id, (0, 0))
                except NoFit:
                    continue
                if best is None or cost < best[0]:
                    best = cost, t
    if best is None:
        raise NoFit
    plan.drawn[floor] = best[1]


def _sync(plan: Plan) -> None:
    """Follow rooms that were added or removed since the drawing was read."""
    while len(plan.drawn) < plan.floors:
        plan.drawn.append(_copy_up(plan))
    del plan.drawn[plan.floors:]
    here = {r.id for r in plan.rooms if not r.auto}
    for f in range(plan.floors):
        plan.drawn[f] = _without(plan.drawn[f], {i for i in _ids(plan.drawn[f]) if i not in here}) or Drawn()
        known = set(_ids(plan.drawn[f])) if plan.drawn[f].room or plan.drawn[f].kids else set()
        for r in [r for r in plan.rooms if r.floor == f and not r.auto and r.id not in known]:
            if known:
                _best(plan, f, r, None)
            else:
                plan.drawn[f] = _leaf(r)
            known.add(r.id)
    plan.links = [x for x in plan.links if x.a in here and (x.b is None or x.b in here)]


def _copy_up(plan: Plan) -> Drawn:
    """A new floor starts with the same walls as the one below."""
    f, names = len(plan.drawn), {}
    below = {r.id: r for r in plan.rooms if r.floor == f - 1}
    for i in _ids(plan.drawn[f - 1]):
        old = below.get(i)
        if old is None:
            continue
        kind = {"parking": "passage", "kitchen": "bedroom", "dining": "hall", "pooja": "passage"}.get(old.type, old.type)
        if kind == "bedroom" and old.w * old.h < 7.5:
            kind = "passage"
        there = next((r for r in plan.rooms if r.type == "stair" and r.floor == f), None) if kind == "stair" else None
        if there is None:
            n = 1
            while any(r.id == f"{kind}_{n}" for r in plan.rooms):
                n += 1
            use = {"parking": "balcony", "pooja": "store", "kitchen": "store"}.get(old.type) if kind == "passage" else None
            label = NAMED.get(use) if use else old.label if kind == "passage" else None
            there = Room(id=f"{kind}_{n}", type=kind, floor=f, label=label, style={"use": use} if use else {})
            plan.rooms.append(there)
        names[i] = there.id

    def go(t: Drawn) -> Drawn:
        return Drawn(room=names[t.room], u=t.u, v=t.v) if t.room else Drawn(axis=t.axis, kids=[go(k) for k in t.kids])
    return go(_without(plan.drawn[f - 1], {i for i in _ids(plan.drawn[f - 1]) if i not in names}))


def _placed(plan: Plan, drawn: list[Drawn], pinned: str | None, keep: tuple[int, int]):
    """Boxes for every floor as (trees, parents, entrances, end of the stairs, cost), within the legal zone."""
    frame = Frame(plan.plot, plan.floors, keep)
    width, depth = frame.width - 2 * OUTER, frame.depth - 2 * OUTER
    error = NoFit()
    for least in (LEAST,) if plan.exact else (None, LEAST):       # with the legal sizes when they fit, or else as it was drawn
        sizer = Tracer(plan, pinned, least)
        trees = [sizer.node(t) for t in drawn]
        try:
            stair = [None, None]
            for i, (axis, most) in enumerate((("u", width), ("v", depth))):
                need = [sizer.limits(t, axis) for t in trees]
                size = need[0][2] or max(n[1] for n in need)
                if any(keep) and plan.exact and size > most + 60:
                    raise NoFit
                size = min(most, max(size, *(n[0] for n in need), 0))
                for f, t in enumerate(trees):
                    if f and stair[i]:
                        turned = next(x.turned for x in leaves(trees[0]) if x.room.type == "stair")
                        for x in leaves(t):
                            x.turned = turned if x.room.type == "stair" else False
                    sizer.place(t, axis, OUTER, size, stair[i] if f else None)
                    if not f:
                        s = next((n.box for n in leaves(t) if n.room.type == "stair"), None)
                        stair[i] = (s[i], s[i + 2]) if s else None
            for t in trees:
                for n in leaves(t):
                    if n.room.type == "stair":
                        n.turned = n.box[2] > n.box[3]
                        if max(n.box[2:]) < LONG_STAIR:
                            raise NoFit
                    if n.room.id == pinned and any((w := sizer.want(n.room, a)) and w != n.box[j] for a, j in (("u", 2), ("v", 3))):
                        raise NoFit
                    if min(n.box[2:]) < 600:
                        raise NoFit
            break
        except NoFit as e:
            error, trees = e, None
    if trees is None:
        raise error
    links = {frozenset((x.a, x.b)) for x in plan.links if x.b}
    best = None
    for far in (False, True) if stair[0] else (False,):
        out, total = [], 0
        for f, t in enumerate(trees):
            front = _front(plan, t) if not f else None
            cost, parent, start = _score(t, f, False, touching(leaves(t)), far, links, front)
            out.append((t, parent, start, far))
            total += cost
        if best is None or total < best[1]:
            best = out, total
    return frame, best[0], best[1]


def _front(plan: Plan, tree: Node) -> str | None:
    """The room with the front door in the drawing, if it still has that outer wall."""
    u, v, du, dv = tree.box
    for n in leaves(tree):
        a, b, da, db = n.box
        at = {"u0": a == u, "v0": b == v, "u1": a + da == u + du, "v1": b + db == v + dv}
        if n.room.type != "parking" and any(x.a == n.room.id and x.b is None and at[x.side] for x in plan.links):
            return n.room.id
    return None


def _realign(plan: Plan) -> None:
    """After changes on one floor the stairs above may have to come up through another place."""
    for f in range(1, plan.floors):
        stair = next(r for r in plan.rooms if r.type == "stair" and r.floor == f)
        plan.drawn[f] = _without(plan.drawn[f], {stair.id}) or _leaf(stair)
        if stair.id not in _ids(plan.drawn[f]):
            _best(plan, f, stair, None)


def solve(plan: Plan, pinned: str | None = None, keep: tuple[int, int] = (0, 0)):
    """The same answer as layout.solve, for a house that came from a drawing."""
    if not any(r.floor == 0 and not r.auto for r in plan.rooms):
        raise NoFit
    _sync(plan)
    try:
        frame, floors, _ = _placed(plan, plan.drawn, pinned, keep)
    except NoFit:
        if plan.floors < 2:
            raise
        _realign(plan)
        frame, floors, _ = _placed(plan, plan.drawn, pinned, keep)
    return frame, floors, floors[0][0].box[2]


# --- later changes ---

def _floor(plan: Plan, r: Room) -> int:
    return next(f for f, t in enumerate(plan.drawn) if r.id in _ids(t))


def swap(plan: Plan, a: Room, b: Room) -> None:
    f, names = _floor(plan, a), {a.id: b.id, b.id: a.id}

    def go(t: Drawn) -> Drawn:
        return Drawn(room=names.get(t.room, t.room), u=t.u, v=t.v) if t.room else Drawn(axis=t.axis, kids=[go(k) for k in t.kids])
    plan.drawn[f] = go(plan.drawn[f])
    plan.links = [x for x in plan.links if x.a not in names and x.b not in names]
    a.want_w = a.want_h = b.want_w = b.want_h = None


def put(plan: Plan, r: Room, near: Room) -> None:
    """Move or add a room beside another."""
    f = near.floor
    if r.id in _ids(plan.drawn[f]):
        plan.drawn[f] = _without(plan.drawn[f], {r.id})
    plan.links = [x for x in plan.links if r.id not in (x.a, x.b)]
    try:
        _best(plan, f, r, near.id)
    except NoFit:
        raise OpError("Not enough space for that beside the room.") from None


def to_side(plan: Plan, r: Room, side: str) -> None:
    """Move a room to a side of the house, by changing places with the room there that is most like it in size."""
    at = {"N": lambda q: q.y + q.h, "S": lambda q: -q.y, "E": lambda q: q.x + q.w, "W": lambda q: -q.x}[side]
    here = [q for q in plan.rooms if q.floor == r.floor and not q.auto and q.type not in ("stair", "parking")]
    edge = max(at(q) for q in here)
    there = [q for q in here if at(q) > edge - 0.05 and q is not r]
    if at(r) > edge - 0.05:
        raise OpError("The room is already there.")
    swap(plan, r, min(there, key=lambda q: abs(q.w * q.h - r.w * r.h)))


def fraction(link: Link, compass: str) -> tuple[str, float]:
    """Compass side of a drawn door on its first room, and how far along it is from the west or south end."""
    back = OPPOSITE[compass]
    side = {"v0": compass, "v1": back, "u0": "W" if compass in "NS" else "S", "u1": "E" if compass in "NS" else "N"}[link.side]
    return side, 1 - link.at if link.side[0] == "u" and compass in "NE" else link.at

