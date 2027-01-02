"""Room placement. Rooms fill nested rows and columns between walls, so they cannot overlap.

Several arrangements are tried in a fixed order and the best scoring one is kept, so the same
input always gives the same plan. All sizes are whole millimetres.
"""
from __future__ import annotations
import heapq
import itertools
from dataclasses import dataclass, field
from ..schemas.plan import OpError, Plan, Room
from .plot import Frame, mm

OUTER, INNER = 230, 115
MARGIN = 150                                  # wall kept solid beside every opening
MOST_TREES = 5000                             # per floor and width, which keeps every answer quick
ENOUGH = 500                                  # arrangements to look at after the last improvement
PASSAGE, ENTRY = 1000, 1500
RUN = 1200                                    # the width a passage needs to have a door at its end
GOOD = 150                                    # a plan this cheap has no real faults, so the search can stop
FLIGHT = 2900                                 # eight 250 mm treads and the 900 mm landing half way
STAIR = (2000, FLIGHT + 1050)                 # two flights of nine 167 mm risers, with room for a door before the first step
# (minimum, usual) clear size along the road, then away from it
SIZES = {
    "hall": ((2400, 4270), (2400, 3660)), "dining": ((2400, 3660), (2400, 3050)),
    "kitchen": ((1800, 3050), (1800, 3050)), "bedroom": ((2400, 3660), (2400, 3660)),
    "bathroom": ((1200, 1520), (2000, 2440)), "pooja": ((1200, 1520), (1200, 1520)),
    "parking": ((2500, 3050), (5000, 5000)), "stair": ((STAIR[0],) * 2, (STAIR[1], STAIR[1])),
    "passage": ((900, PASSAGE), (900, RUN)),
}
BAND = {"stair": 0, "hall": 0, "parking": 0, "kitchen": 1, "dining": 1, "pooja": 1, "bedroom": 2, "bathroom": 2}
ORDER = ["stair", "hall", "dining", "kitchen", "pooja", "bedroom", "bathroom", "parking"]
MIN_AREA = {"hall": 7.5, "bedroom": 7.5, "dining": 7.5, "kitchen": 5.0, "bathroom": 2.4}
NEEDS_AIR = {"hall", "bedroom", "dining", "kitchen", "bathroom"}
THROUGH = {"hall": 1, "passage": 1, "stair": 2, "dining": 3, "kitchen": 50, "parking": 400, "pooja": 400,
           "bedroom": 400, "bathroom": 900}      # cost of walking through a room, the higher the less it should happen

# rooms that are passages with a use of their own: (minimum, usual) sizes, along the road and away from it
USES = {"balcony": ((1200, 1500),) * 2, "dressing": ((1500, 2100),) * 2, "store": ((1200, 1800),) * 2, "utility": ((1200, 1800),) * 2,
        "sitout": ((1800, 3000), (1500, 2100)), "courtyard": ((2100, 3000),) * 2, "shop": ((2400, 3000), (2700, 3600))}
CLOSED = {"store", "utility", "balcony", "dressing"}      # drawn as rooms of their own, so nobody walks through them


class NoFit(Exception):
    pass


@dataclass
class Node:
    """axis None is a room; 'u' places children side by side along the road, 'v' one behind another."""
    room: Room | None = None
    axis: str | None = None
    kids: list[Node] = field(default_factory=list)
    box: tuple[int, int, int, int] = (0, 0, 0, 0)
    known: dict[str, tuple] = field(default_factory=dict)
    entry: bool = False                       # a passage with the front door in it, so it has to be wider
    slim: bool = False                        # as narrow as allowed
    run: bool = False                         # a passage running back, with a door at its end
    turned: bool = False                      # stairs that climb along the road
    drawn: tuple[int, int] = (0, 0)           # the size in the drawing the house came from


class Sizer:
    def __init__(self, along_x: bool, pinned: str | None, dining: bool = False, flip: bool = False, stair: tuple[int, bool] | None = None):
        self.along_x, self.pinned, self.dining = along_x, pinned, dining
        self.uses = False                     # whether a passage with a use has the size for it
        self.flip = flip                      # v is measured from the back of the house, so the stairs are at the back
        self.stair_depth, self.far = stair or (None, None)    # set for upper floors, so the stairs line up

    def band(self, r: Room) -> int:
        """Rows are filled in this order, starting from v = 0."""
        b = BAND[r.type] if r.band is None else r.band
        return 2 - b if self.flip else b

    def least(self, r: Room) -> tuple[float, int]:
        """Smallest legal area (sq m) and width (mm). A kitchen used for eating has to be larger."""
        if r.type == "kitchen" and not self.dining:
            return 7.5, 2100
        return MIN_AREA.get(r.type, 0), SIZES[r.type][0][0]

    def want(self, r: Room, axis: str) -> int | None:
        v = r.want_w if (axis == "u") == self.along_x else r.want_h
        return None if v is None else mm(v)

    def limits(self, n: Node, axis: str) -> tuple[int, int, int | None]:
        """Minimum, usual and fixed length of a node along an axis. Worked out once: 'v' is only asked for after
        the widths are placed."""
        if axis not in n.known:
            n.known[axis] = self._limits(n, axis)
        return n.known[axis]

    def _limits(self, n: Node, axis: str) -> tuple[int, int, int | None]:
        if n.room:
            lo, usual = USES.get(n.room.style.get("use"), SIZES[n.room.type])[0 if axis == "u" else 1] if self.uses else SIZES[n.room.type][0 if axis == "u" else 1]
            if n.room.type == "kitchen":
                lo = max(lo, self.least(n.room)[1])
            if axis == "v" and n.box[2]:      # widths are settled first, so the depth can make up the legal area
                lo = max(lo, -int(-self.least(n.room)[0] * 1e6 // n.box[2]))
                usual = max(usual, lo)
            if n.room.type == "stair" and axis == "u":
                return lo, lo, lo             # the same on every floor
            if n.room.type == "stair" and self.stair_depth:
                return (self.stair_depth,) * 3
            if n.room.type == "parking" and axis == "u":
                lo, usual = 2500 * n.room.spaces, max(usual, 2600 * n.room.spaces)
            if n.entry and axis == "u":
                lo = usual = ENTRY
            elif n.run and axis == "u":
                lo = usual = RUN
            w = self.want(n.room, axis)
            if n.slim and axis == "u" and w is None:
                w = lo                        # the car space keeps its legal width
            return (w, w, w) if w is not None else (lo, usual, None)
        parts = [self.limits(k, axis) for k in n.kids]
        if n.axis == axis:
            walls = INNER * (len(parts) - 1)
            fixed = sum(p[2] for p in parts) + walls if all(p[2] is not None for p in parts) else None
            return sum(p[0] for p in parts) + walls, sum(p[1] for p in parts) + walls, fixed
        fixed = [(self.holds_pinned(k), p[2]) for k, p in zip(n.kids, parts) if p[2] is not None]
        if fixed:
            pick = next((f for pin, f in fixed if pin), fixed[0][1])
            if pick < max((p[0] for p in parts if p[2] is None), default=0):
                raise NoFit
            return pick, pick, pick
        return max(p[0] for p in parts), max(p[1] for p in parts), None

    def holds_pinned(self, n: Node) -> bool:
        return n.room.id == self.pinned if n.room else any(self.holds_pinned(k) for k in n.kids)

    def place(self, n: Node, axis: str, start: int, length: int) -> None:
        """Set position and length along one axis. Call for 'u' first, then 'v'."""
        u, v, du, dv = n.box
        n.box = (start, v, length, dv) if axis == "u" else (u, start, du, length)
        if n.room:
            return
        if n.axis != axis:
            for k in n.kids:
                self.place(k, axis, start, length)
            return
        parts = [self.limits(k, axis) for k in n.kids]
        size = [p[0] for p in parts]
        spare = length - INNER * (len(n.kids) - 1) - sum(size)
        if spare < 0:
            raise NoFit
        flex = [i for i, p in enumerate(parts) if p[2] is None]
        if spare and not flex:
            # every size here was asked for: let the largest one that is not the latest request give way
            others = [i for i, k in enumerate(n.kids) if not self.holds_pinned(k) and not (k.room and k.room.type == "stair")]
            if not others:
                raise NoFit
            flex = [max(others, key=lambda i: (size[i], -i))]
        # grow towards the usual sizes first, then share what is left; passages stay narrow
        want = [max(0, parts[i][1] - size[i]) for i in flex]
        grow = min(spare, sum(want))
        for i, g in zip(flex, _share(grow, want)):
            size[i] += g
        wide = [i for i in flex if not (n.kids[i].room and n.kids[i].room.type == "passage")] or flex
        for i, g in zip(wide, _share(spare - grow, [size[i] for i in wide])):
            size[i] += g
        for k, s in zip(n.kids, size):
            self.place(k, axis, start, s)
            start += s + INNER


def _share(total: int, weights: list[int]) -> list[int]:
    """Split whole millimetres by weight; the parts always add up to the total."""
    if total <= 0 or not sum(weights):
        return [0] * len(weights)
    out = [total * w // sum(weights) for w in weights]
    for i in range(total - sum(out)):
        out[i % len(out)] += 1
    return out


def leaves(n: Node) -> list[Node]:
    return [n] if n.room else [x for k in n.kids for x in leaves(k)]


def shared(a, b) -> tuple[str, int, int, int] | None:
    """Common wall of two boxes: axis it runs along, start, end, and the near face of the wall."""
    for i, axis in ((1, "u"), (0, "v")):
        j = 1 - i
        for p, q in ((a, b), (b, a)):
            if q[i] - (p[i] + p[i + 2]) == INNER:
                lo, hi = max(a[j], b[j]), min(a[j] + a[j + 2], b[j] + b[j + 2])
                if hi > lo:
                    return axis, lo, hi, p[i] + p[i + 2]
    return None


def door_width(kind: str) -> int:
    return {"bathroom": 750, "pooja": 750}.get(kind, 900)


def before_steps(stair, other, wall: tuple[str, int, int, int], far: bool, turned: bool = False) -> tuple[int, int]:
    """The stretch of a wall of the stairs that a door can use. The steps start and arrive at one end, so a door
    anywhere else would open on to a flight."""
    axis, lo, hi, _ = wall
    if turned:                                # the same question with the two directions changed over
        axis, stair, other = "v" if axis == "u" else "u", (stair[1], stair[0], stair[3], stair[2]), (other[1], other[0], other[3], other[2])
    _, v, _, dv = stair
    if axis == "u":
        return (lo, hi) if (other[1] > v) == far else (lo, lo)
    room = dv - FLIGHT + MARGIN
    return (max(lo, v + dv - room), hi) if far else (lo, min(hi, v + room))


def touching(nodes: list[Node]) -> list[tuple[int, int, tuple[str, int, int, int]]]:
    """Pairs of rooms with enough wall between them for a door."""
    out = []
    for i, j in itertools.combinations(range(len(nodes)), 2):
        s = shared(nodes[i].box, nodes[j].box)
        if s and s[2] - s[1] >= _need(nodes[i], nodes[j]):
            out.append((i, j, s))
    return out


def _need(a: Node, b: Node) -> int:
    return min(door_width(a.room.type), door_width(b.room.type)) + 2 * MARGIN


def connect(nodes: list[Node], root: int, pairs: list, far: bool = False, drawn: set[frozenset] = frozenset()) -> tuple[dict[int, int], int]:
    """Cheapest way into every room from the entrance, by the doors of the drawing first if there is one.
    Returns each room's parent and the total cost."""
    has = {i for pair in drawn for i in pair}
    ids = {n.room.id: i for i, n in enumerate(nodes)}
    links: dict[int, list[int]] = {i: [] for i in range(len(nodes))}
    for i, j, s in pairs:
        if "stair" in (nodes[i].room.type, nodes[j].room.type):
            a, b = (i, j) if nodes[i].room.type == "stair" else (j, i)
            lo, hi = before_steps(nodes[a].box, nodes[b].box, s, far, nodes[a].turned)
            if hi - lo < _need(nodes[i], nodes[j]):
                continue
        links[i].append(j)
        links[j].append(i)
    dist, parent, queue = {root: 0}, {}, [(0, root)]
    while queue:
        d, i = heapq.heappop(queue)
        if d > dist[i]:
            continue
        a = nodes[i].room
        for j in links[i]:
            b = nodes[j].room
            step = 400 if a.style.get("use") in CLOSED else THROUGH[a.type]
            if a.type == "kitchen" and b.type in ("bedroom", "passage", "stair"):
                step += 300
            own = b.type == "passage" and b.attached_to or b.type == "bathroom" and a.style.get("use") == "dressing" and a.attached_to
            if own:                           # a dressing corner or balcony opens from its bedroom, and a bathroom may open from the dressing corner
                step = 1 if own == (a.id if b.type == "passage" else b.attached_to) else 5000
            elif a.type == b.type == "bathroom":
                pass
            elif b.type == "bathroom" and a.type == "bedroom" and not b.attached_to:
                step = 60
            elif b.type == "bathroom":
                if b.attached_to in ids and ids[b.attached_to] != i:
                    step += 400
                elif b.attached_to:
                    step = 1
                elif a.type == "kitchen":
                    step += 300
            if frozenset((a.id, b.id)) in drawn:
                step = 1
            elif b.id in has:
                step += 1500
            if d + step < dist.get(j, 10 ** 9):
                dist[j], parent[j] = d + step, i
                heapq.heappush(queue, (d + step, j))
    baths = [i for i, n in enumerate(nodes) if n.room.type == "bathroom" and not n.room.attached_to and i in parent]
    private = bool(baths) and all(nodes[parent[i]].room.type == "bedroom" for i in baths)     # visitors need one too
    return parent, sum(dist.values()) + 5000 * (len(nodes) - len(dist)) + 400 * private


def entrance(nodes: list[Node], floor: int, front: int | None = None) -> int:
    """The room people come in by. front is the v of the road side when v is measured from the back."""
    if floor:
        return next(i for i, n in enumerate(nodes) if n.room.type == "stair")
    front = [i for i, n in enumerate(nodes) if (n.box[1] == OUTER if front is None else n.box[1] + n.box[3] == front)]
    rank = ["hall", "passage", "dining", "stair", "kitchen", "pooja", "parking", "bedroom", "bathroom"]
    return min(front, key=lambda i: (rank.index(nodes[i].room.type), i))


def rows_of(rooms: list[Room], sizer: Sizer, width: int, centre: bool, mix: int | None = None) -> list[list[Room]]:
    """Rows from front to back. Without mix, living rooms, kitchen and bedrooms keep to their own rows. With it,
    rooms share rows to fill the width, using that many rows more than the fewest possible."""
    rows: list[list[Room]] = []
    if mix is not None and any(r.band is not None for r in rooms):
        raise NoFit
    for band in range(3) if mix is None else (None,):
        todo = [r for r in rooms if band is None or sizer.band(r) == band]
        if not any(r.band is not None for r in todo):
            todo.sort(key=lambda r: ORDER.index(r.type) if r.type != "bathroom" else ORDER.index("bedroom"), reverse=sizer.flip)
        here = {r.id for r in todo}
        ordered: list[Room] = []
        for r in todo:
            if r.attached_to not in here:
                ordered += [r] + [a for a in todo if a.attached_to == r.id]
        rows += _split(ordered, sizer, width, mix or 0)
    # a lone small room shares the row in front of or behind it when there is space
    for row in [r for r in rows if all(x.type in ("bathroom", "pooja") and x.band is None and not x.attached_to for x in r)]:
        i = next(k for k, r in enumerate(rows) if r is row)
        for j in (i - 1, i + 1):
            if 0 <= j < len(rows) and sum(sizer.limits(Node(room=x), "u")[0] + INNER for x in rows[j] + row) - INNER <= width:
                rows[j] += row
                rows.remove(row)
                break
    if centre:  # rooms that need no window go to the middle of a row
        for row in rows:
            quiet = [r for r in row if r.type not in NEEDS_AIR]
            rest = [r for r in row if r.type in NEEDS_AIR]
            row[:] = rest[:(len(rest) + 1) // 2] + quiet + rest[(len(rest) + 1) // 2:]
    return rows


def _split(rooms: list[Room], sizer: Sizer, width: int, more: int = 0) -> list[list[Room]]:
    """Break an ordered list into the fewest rows (plus more), then the most evenly filled ones."""
    if more and rooms:
        return _split_into(len(_split(rooms, sizer, width)) + more, rooms, sizer, width)
    sizes = [sizer.limits(Node(room=r), "u") for r in rooms]
    best: list = [(0, 0, [])]
    for end in range(1, len(rooms) + 1):
        found = None
        for start in range(end):
            if best[start] is None or sum(s[0] + INNER for s in sizes[start:end]) - INNER > width:
                continue
            count, uneven, cuts = best[start]
            gap = abs(width - sum(s[1] + INNER for s in sizes[start:end])) // 100
            uneven += gap * gap + (4000 if start and rooms[start].attached_to == rooms[start - 1].id else 0)
            if found is None or (count + 1, uneven) < found[:2]:
                found = (count + 1, uneven, [*cuts, start])
        best.append(found)
    if best[-1] is None:
        raise NoFit
    cuts = [*best[-1][2], len(rooms)]
    return [rooms[a:b] for a, b in zip(cuts, cuts[1:])]


def _split_into(count: int, rooms: list[Room], sizer: Sizer, width: int) -> list[list[Room]]:
    """The most evenly filled way to break an ordered list into exactly count rows."""
    sizes = [sizer.limits(Node(room=r), "u") for r in rooms]
    best = None
    for cut in itertools.combinations(range(1, len(rooms)), count - 1):
        edges = [0, *cut, len(rooms)]
        rows = [sizes[a:b] for a, b in itertools.pairwise(edges)]
        if any(sum(s[0] + INNER for s in r) - INNER > width for r in rows):
            continue
        uneven = sum((abs(width - sum(s[1] + INNER for s in r)) // 100) ** 2 for r in rows)
        uneven += sum(4000 for c in cut if rooms[c].attached_to == rooms[c - 1].id)
        if best is None or uneven < best[0]:
            best = uneven, edges
    if best is None:
        raise NoFit
    return [rooms[a:b] for a, b in itertools.pairwise(best[1])]


def row(rooms: list[Room]) -> Node:
    return Node(room=rooms[0]) if len(rooms) == 1 else Node(axis="u", kids=[Node(room=r) for r in rooms])


def stack(kids: list[Node]) -> Node:
    return kids[0] if len(kids) == 1 else Node(axis="v", kids=kids)


def _score(root: Node, floor: int, flip: bool, pairs: list, far: bool = False, drawn: set[frozenset] = frozenset(),
           front: str | None = None) -> tuple[int, dict[int, int], int]:
    nodes = leaves(root)
    ru, rv, rw, rh = root.box
    start = next((i for i, n in enumerate(nodes) if n.room.id == front), None) if front else entrance(nodes, floor, rv + rh if flip else None)
    parent, cost = connect(nodes, start, pairs, far, drawn)
    if not floor and nodes[start].room.type == "stair" and far != flip:
        cost += 5000                          # the front door would open on to a flight
    ids = {n.room.id: n for n in nodes}
    for n in nodes:
        u, v, du, dv = n.box
        kind = n.room.type
        usual = SIZES[kind][0][1] * SIZES[kind][1][1] * n.room.spaces
        if kind not in ("passage", "stair") and du * dv > 1.6 * usual:
            cost += int(60 * (du * dv / usual - 1.6))     # keep the house compact on a large plot
        if kind in NEEDS_AIR and not (u == ru or v == rv or u + du == ru + rw or v + dv == rv + rh):
            cost += 700
        if kind in MIN_AREA and max(du, dv) > 2.6 * min(du, dv):
            cost += 60
        if kind == "parking" and (v + dv != rv + rh if flip else v != rv):
            cost += 3000
        if n.room.attached_to in ids and not shared(n.box, ids[n.room.attached_to].box):
            cost += 1500
    return cost, parent, start


def _forget(n: Node) -> None:
    n.known.pop("v", None)
    for k in n.kids:
        _forget(k)


def _widen(tree: Node, sizer: Sizer, width: int, depth: int) -> bool:
    """Columns side by side share the width evenly. When one of them is a little too deep, give it more width from
    the others, so that its rooms keep their area in less depth. Returns whether the widths changed."""
    if tree.axis != "u":
        return False
    for _ in range(4):
        deep = [k for k in tree.kids if sizer.limits(k, "v")[0] > depth]
        if not deep:
            return True
        for k in deep:
            low, (_, usual, fixed) = sizer.limits(k, "v")[0], sizer.limits(k, "u")
            if fixed is not None or low > 1.2 * depth:
                return False
            need = k.box[2] + k.box[2] * 2 * (low - depth) // depth + 20
            k.known["u"] = need, max(need, usual), None
        tree.known.pop("u", None)
        if sizer.limits(tree, "u")[0] > width:
            return False
        _forget(tree)
        sizer.place(tree, "u", OUTER, width)
    return True


_hopeless: dict[tuple, None] = {}             # rooms that did not fit, so that the same question is not worked out again


def _question(rooms: list[Room], floor: int, sizer: Sizer, width: int, depth: int, most: int) -> tuple:
    """Everything that decides whether rooms fit. Names of rooms do not matter, only which is attached to which."""
    at = {r.id: i for i, r in enumerate(rooms)}
    return (floor, width, depth, most, sizer.along_x, sizer.dining, sizer.flip, sizer.stair_depth, sizer.far, at.get(sizer.pinned),
            *((r.type, r.want_w, r.want_h, r.spaces, r.band, at.get(r.attached_to), r.attached_to is None) for r in rooms))


def _fit(rooms: list[Room], floor: int, sizer: Sizer, width: int, depth: int, several: bool = False, most: int = MOST_TREES):
    """Arrangements for one floor as (cost, tree, parent, entrance, end of the stairs), best first. With several, one arrangement
    is kept for each shape the next floor could use."""
    question = _question(rooms, floor, sizer, width, depth, most)
    if question in _hopeless:
        return []
    best = None
    shapes: dict[tuple[int, int, bool], tuple] = {}
    since = 0
    for tree, extra in itertools.islice(arrangements(rooms, floor, sizer, width), most):
        since += 1
        if since > ENOUGH and best and best[0] < GOOD and (several or floor):
            break                             # good already, and houses with more floors take much longer
        if best and (extra >= best[0] and not several or best[0] < GOOD // 2 and len(shapes) >= (8 if several else 1)):
            continue
        try:
            if sizer.limits(tree, "u")[0] > width:
                continue
            sizer.place(tree, "u", OUTER, width)
            low, usual, fixed = sizer.limits(tree, "v")
            if low > depth and not fixed and _widen(tree, sizer, width, depth):
                low, usual, fixed = sizer.limits(tree, "v")
            if (fixed or low) > depth:
                continue
            tall = fixed or min(usual, depth)
            if floor and not fixed and depth - tall < 1200:
                tall = depth                  # finish flush with the floor below
            sizer.place(tree, "v", OUTER, tall)
        except NoFit:
            continue
        lost, stair = 0, 0
        for n in leaves(tree):
            stair = n.box[3] if n.room.type == "stair" else stair
            for axis, got in (("u", n.box[2]), ("v", n.box[3])):
                w = sizer.want(n.room, axis)
                if w is not None and w != got:
                    lost += 10 ** 6 if n.room.id == sizer.pinned else 30
        if lost >= 10 ** 6:
            continue
        pairs = touching(leaves(tree))
        for far in ((False, True) if sizer.far is None else (sizer.far,)) if stair else (False,):
            cost, parent, start = _score(tree, floor, sizer.flip, pairs, far)
            found = (cost + extra + lost, tree, parent, start, far)
            key = (stair, tree.box[3], far) if several else (0, 0, False)
            if key not in shapes or found[0] < shapes[key][0]:
                shapes[key] = found
                since = 0
            if best is None or found[0] < best[0]:
                best = found
    if not shapes:
        if len(_hopeless) >= 5000:
            _hopeless.pop(next(iter(_hopeless)))
        _hopeless[question] = None
    return sorted(shapes.values(), key=lambda f: f[0])[:8]


def _stair_depth(tree: Node) -> int | None:
    return next((n.box[3] for n in leaves(tree) if n.room.type == "stair"), None)


def _floors(plan: Plan, rooms: list[Room], frame: Frame, pinned: str | None, width: int, depth: int, dining: bool, flip: bool):
    """Cheapest set of floors for one building width, as (total cost, floors), or None."""
    best = None
    along_x = frame.road in "NS"
    for i, ground in enumerate(_fit([r for r in rooms if r.floor == 0], 0, Sizer(along_x, pinned, dining, flip), width, depth, plan.floors > 1)):
        if best and (ground[0] >= best[0] or i > 2 and best[0] < GOOD):
            break
        found, limit = [ground], ground[1].box[3]
        for floor in range(1, plan.floors):
            sizer = Sizer(along_x, pinned, dining, flip, (_stair_depth(ground[1]), ground[4]))
            got = _fit([r for r in rooms if r.floor == floor], floor, sizer, width, limit, most=MOST_TREES if i == 0 else MOST_TREES // 4)
            if not got:
                break
            found.append(got[0])
            limit = min(limit, got[0][1].box[3])
        if len(found) == plan.floors and (best is None or sum(f[0] for f in found) < best[0]):
            best = (sum(f[0] for f in found), [f[1:] for f in found])
    return best


def solve(plan: Plan, pinned: str | None = None, keep: tuple[int, int] = (0, 0)):
    """Place every floor. Returns (frame, [(tree, parent, entrance, end of the stairs) or None per floor], building width)."""
    frame = Frame(plan.plot, plan.floors, keep)
    rooms = [r for r in plan.rooms if not r.auto]
    if not any(r.floor == 0 for r in rooms):
        if rooms:
            raise NoFit
        return frame, [None] * plan.floors, 0
    width, depth = frame.width - 2 * OUTER, frame.depth - 2 * OUTER
    dining = any(r.type == "dining" for r in rooms)
    sizer = Sizer(frame.road in "NS", pinned, dining)
    if width < 2400:
        raise NoFit
    for floor in range(plan.floors):          # a quick answer when the rooms could never fit
        here = [r for r in rooms if r.floor == floor]
        if sum(SIZES[r.type][0][0] * SIZES[r.type][1][0] * r.spaces if r.type in ("parking", "stair")
               else sizer.least(r)[0] * 1e6 for r in here) > width * depth:
            raise NoFit
        if any(SIZES[r.type][0][0] * (r.spaces if r.type == "parking" else 1) > width or SIZES[r.type][1][0] > depth for r in here):
            raise NoFit                       # such as a car space on a plot that is not deep enough for a car
    roomy = 0
    options = set()
    for floor in range(plan.floors):
        for line in rows_of([r for r in rooms if r.floor == floor], sizer, width, False):
            _, usual, fixed = sizer.limits(row(line), "u")
            roomy = max(roomy, usual * 5 // 4)
            if fixed:
                options.add(fixed)
    widths = [min(roomy, width)] + [w for w in (12500, 10500, 8500) if w < min(roomy, width)]
    widths += [width] * (roomy < width) + sorted(o for o in options if 2400 <= o < width)
    best = None
    for i, w in enumerate(widths):
        for flip in (False, True) if plan.floors > 1 else (False,):
            got = _floors(plan, rooms, frame, pinned, w, depth, dining, flip)
            if got and (best is None or got[0] + 5 * i < best[0]):
                best = (got[0] + 5 * i, got[1], w, flip)
            if best and best[0] < GOOD:
                break
        if best and best[0] < GOOD:
            break
    if best is None:
        raise NoFit
    if best[3]:                               # measured from the back wall of the ground floor
        frame.back = best[1][0][0].box[3] + 2 * OUTER
    return frame, best[1], best[2]


def no_space(plan: Plan, look: bool = True) -> OpError:
    f = Frame(plan.plot, plan.floors)
    if plan.drawn and plan.floors > 1:
        return OpError("Not enough space. The floors do not fit over each other with the stairs in the same place. Try smaller or fewer rooms.")
    if look and not plan.drawn and any(r.floor for r in plan.rooms):
        ground = plan.model_copy(deep=True)
        ground.rooms = [r for r in ground.rooms if (not r.floor or r.type == "stair") and r.type in BAND]           # a store or a dressing corner takes little
        try:
            solve(ground)
            return OpError("The upper floor does not fit over the ground floor. Add more rooms on the ground floor first, "
                           "or make the upper rooms fewer or smaller.")
        except NoFit:
            pass
    return OpError(f"Not enough space. The rooms do not fit inside the {f.w / 304.8:.1f} x {f.h / 304.8:.1f} ft you may build on. "
                   "Try smaller or fewer rooms, or add a floor.")


from .arrange import arrangements  # noqa: E402  (arrange builds on the names above)
