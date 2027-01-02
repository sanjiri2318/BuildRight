"""Plans a house around its middle: the hall, the stairs and the way to the rooms run back from the front door, and the other
rooms stand on the left and right of them. It is used when the user says where things should be, or wants bedrooms with their
own bathroom, dressing corner or balcony.

Many ways to put the rooms together are tried, starting from a seed, so that the same wishes give the same house and
another seed gives another one. How it was put together is kept with the plan, so that a small change stays small.
All sizes are whole millimetres.
"""
from __future__ import annotations
import random
import time
from ..schemas.plan import Plan, Room
from .layout import CLOSED, INNER, MIN_AREA, NEEDS_AIR, OUTER, SIZES, STAIR, THROUGH, USES, Node, NoFit, Sizer, connect, leaves, shared, stack, touching
from .plot import Frame

TRIES, AFTER = 6000, 900                      # arrangements looked at for a new house, and after a change
BAD = 100_000                                 # the cost of a house that cannot be built that way
STEP = 50
AISLE = 1100                                  # the least width of the way beside the stairs
LOOSE = {"pooja", "bathroom", "dining", "passage"}      # may also stand in the middle, behind the stairs
FRONT_YARD = {"pond": 2600, "swing": 2000, "fountain": 2400, "statue": 1500, "gazebo": 3000, "pool": 3600, "bench": 1100, "well": 1700, "tulsi": 1200, "tree": 1200}


def use(r: Room) -> str:
    return r.style.get("use", "")


def homeless(plan: Plan) -> bool:
    """A lift that has no place yet."""
    return plan.floors > 1 and not plan.drawn and any(f.kind == "lift" and not f.w for f in plan.features)


def wanted(plan: Plan, lifts: bool = True) -> bool:
    """Whether the wishes for this house need this way of planning."""
    return plan.scheme is not None or lifts and homeless(plan) or any(r.side or r.near or r.open or r.wide or use(r) and not plan.drawn for r in plan.rooms if not r.auto)


class Group:
    """A room with the rooms that belong to it."""

    def __init__(self, main: Room, rooms: list[Room]):
        self.main, self.id = main, main.id
        own = [r for r in rooms if r.attached_to == main.id]
        self.bath = next((r for r in own if r.type == "bathroom"), None)
        self.dress = next((r for r in own if use(r) == "dressing"), None)
        self.balcony = next((r for r in own if use(r) == "balcony"), None)
        self.all = [main, *(r for r in (self.bath, self.dress, self.balcony) if r)]

    def forms(self) -> list:
        """Ways to put the group together, as functions of (row from the outside inwards)."""
        n = lambda r: Node(room=r)                                                  # noqa: E731
        m, b, d, c = self.main, self.bath, self.dress, self.balcony
        if len(self.all) == 1:
            return [lambda row: n(m)]
        if b and d:
            top = (lambda row: row(n(c), n(m))) if c else (lambda row: n(m))
            low = lambda row: row(n(b), n(d))                                       # noqa: E731
            out = [lambda row: stack([top(row), low(row)]), lambda row: stack([low(row), top(row)])]
            if c and not c.opposite:
                out += [lambda row: stack([n(c), n(m), low(row)])]
            return out
        if b and c:
            return [lambda row: row(stack([n(c), n(b)]), n(m)), lambda row: row(stack([n(b), n(c)]), n(m))] + (
                [] if c.opposite else [lambda row: stack([n(c), row(n(b), n(m))])])
        if b:
            return [lambda row: row(n(b), n(m)), lambda row: stack([n(m), n(b)]), lambda row: stack([n(b), n(m)])]
        if d:
            return [lambda row: stack([n(m), n(d)]), lambda row: stack([n(d), n(m)])]
        return [lambda row: row(n(c), n(m))] + ([] if c.opposite else [lambda row: stack([n(c), n(m)])])


class Composer:
    def __init__(self, plan: Plan, pinned: str | None, keep: tuple[int, int]):
        self.plan, self.pinned = plan, pinned
        self.frame = Frame(plan.plot, plan.floors, keep)
        self.width, self.depth = self.frame.width - 2 * OUTER, self.frame.depth - 2 * OUTER
        self.rooms = [r for r in plan.rooms if not r.auto]
        self.sizer = Sizer(self.frame.road in "NS", pinned, any(r.type == "dining" for r in self.rooms))
        self.sizer.uses = True
        self.left_first = self.frame.left_first
        self.floors, self.stairs, self.halls = [], [], []
        self.dining = any(r.type == "dining" and not r.auto for r in plan.rooms)
        for f in range(plan.floors):
            here = [r for r in self.rooms if r.floor == f]
            self.stairs.append(next((r for r in here if r.type == "stair"), None))
            hall = next((r for r in here if r.type == "hall" and not use(r)), None)
            self.halls.append(hall)
            ids = {r.id for r in here}
            self.floors.append({r.id: Group(r, here) for r in here if r.attached_to not in ids and r not in (hall, self.stairs[f])})
        if self.halls[0] is None or plan.floors > 1 and not all(self.stairs):
            raise NoFit
        self.stair = self.stairs[0] is not None
        self.loose = bool((plan.scheme or {}).get("loose"))             # the plot is too narrow for every room on its own side
        # a narrow plot has space for one side beside the stairs, not two
        asked = {self.column(r) for r in self.rooms if self.column(r)}
        self.only = None
        if self.stair and self.width < 8800 and len(asked) < 2:
            self.only = next(iter(asked), "LR"[plan.variant % 2])
        for f in range(plan.floors):          # rooms that can never fit are found before the search
            if sum(self.sizer.least(r)[0] for r in self.rooms if r.floor == f) * 1.12e6 > self.width * self.depth:
                raise NoFit
        # ground in front of the house for what the user wants there
        yard = [FRONT_YARD.get(x.kind, 1200) for x in plan.features if not x.inside and not x.roof and not x.within and x.side in (None, "front")]
        self.yard = min(sum(sorted(yard, reverse=True)[:2]), 5200)
        self.lift = any(f.kind == "lift" for f in plan.features)
        self.green = plan.garden
        baths = [r.id for r in sorted(plan.rooms, key=lambda r: r.attached_to is None) if r.type == "bathroom"]
        self.tub = next((f.want_room if f.want_room in baths else baths[0] for f in plan.features if f.kind in ("bathtub", "sauna") and baths), None)
        self.suites = {g.id for f in self.floors for g in f.values() if g.bath}
        self.pairs = [x.between for x in plan.features if len(x.between) == 2]
        self.random = random.Random(1009 * plan.variant + 7)
        # another design leans towards other places for the rooms the user left open
        self.taste = {i: self._slot(g, self.random) for f in self.floors for i, g in f.items()} if plan.variant else {}
        self.shape = {i: self.random.randrange(3) for i in self.taste}
        self.first = self.random.random() < 0.5 if plan.variant else None

    # --- one way to put the house together ---

    def column(self, r: Room) -> str | None:
        """L is the side where u starts."""
        if self.loose:
            return None
        return {"left": "L" if self.left_first else "R", "right": "R" if self.left_first else "L"}.get(r.side or "")

    def start(self) -> dict:
        rnd = self.random
        s = {"first": rnd.random() < 0.5, "w": [3300 + 300 * rnd.randrange(8) for _ in range(3)],
             "d": min(self.depth, 8200 + 400 * rnd.randrange(7)), "back": 0, "floors": []}
        if self.only:                         # the stairs take what they need, the side the rest
            s["w"][1] = 3100 + 100 * rnd.randrange(8)
            s["w"][0] = s["w"][2] = self.width - INNER - s["w"][1]
            s["d"] = self.depth - 400 * rnd.randrange(4)
        for groups in self.floors:
            f = {"L": [], "R": [], "M": [], "F": [], "B": [], "form": {}}
            load = {"L": 0, "R": 0}
            for g in groups.values():
                k = self._slot(g, rnd)
                if k in "LR" and self.column(g.main) is None and rnd.random() < 0.7 and not self.only:
                    k = min("LR", key=lambda x: load[x])            # share the rooms between the sides
                if k in "LR":
                    load[k] += len(g.all)
                f[k].append(g.id)
                f["form"][g.id] = rnd.randrange(3)
            self._tidy(f, groups)
            s["floors"].append(f)
        for a, b in self.pairs:               # stairs on the far side of what has to face them
            other = next((x for x in (a, b) if not x.startswith("stair")), None)
            if other and other != a or other != b:
                s["first"] = other not in s["floors"][0]["L"]
                s["w"][1] = max(s["w"][1], 3900)
        return s

    def _slot(self, g: Group, rnd) -> str:
        side = self.column(g.main)
        if side:
            return side
        if use(g.main) in ("sitout", "balcony") and len(g.all) == 1:
            return "F"
        if use(g.main) == "courtyard":        # behind the stairs or the hall, where rooms stand on both sides of it
            return rnd.choice("BBBLR") if not self.only else rnd.choice(["B", "B", self.only])
        options = [self.only, self.only, "B"] if self.only else ["L", "R"]
        if g.main.type in LOOSE and len(g.all) == 1 or g.main.side in ("middle", "back"):
            options += ["M", "B"]
        return rnd.choice(options)

    def _tidy(self, f: dict, groups: dict[str, Group]) -> None:
        for k in "LR":                        # the car stands at the road
            f[k].sort(key=lambda i: (groups[i].main.type != "parking" and use(groups[i].main) != "shop", groups[i].main.side != "front", groups[i].main.side == "back"))

    def usable(self, s: dict) -> bool:
        """Whether a kept arrangement still has exactly the rooms of the plan."""
        return len(s["floors"]) == len(self.floors) and all(
            sorted(i for k in "LRMFB" for i in f[k]) == sorted(groups) and all(self.column(groups[i].main) in (None, k) for k in "LRMFB" for i in f[k])
            for f, groups in zip(s["floors"], self.floors))

    def fitted(self, s: dict) -> dict:
        """A kept arrangement with rooms that have gone taken out and new ones put in."""
        rnd, out = self.random, copy(s)
        while len(out["floors"]) < len(self.floors):
            out["floors"].append({"L": [], "R": [], "M": [], "F": [], "B": [], "form": {}})
        out["floors"] = out["floors"][:len(self.floors)]
        for f, groups in zip(out["floors"], self.floors):
            for k in "LRMFB":
                f[k] = [i for i in f[k] if i in groups and self.column(groups[i].main) in (None, k)]
            placed = {i for k in "LRMFB" for i in f[k]}
            for i, g in groups.items():
                if i not in placed:
                    f[self._slot(g, rnd)].append(i)
                f["form"].setdefault(i, 0)
            self._tidy(f, groups)
        return out

    def change(self, s: dict) -> dict:
        rnd, s = self.random, copy(s)
        kind = rnd.random()
        if kind < 0.3:
            i = rnd.randrange(3)
            s["w"][i] = max(2100, s["w"][i] + STEP * rnd.choice((-20, -12, -6, -4, -2, 2, 4, 6, 12, 20)))
        elif kind < 0.42:
            s["d"] = min(self.depth, max(6000, s["d"] + STEP * rnd.choice((-20, -10, -6, 6, 10, 20))))
        elif kind < 0.47:
            s["first"] = not s["first"]
        elif kind < 0.5:
            s["back"] = max(0, s["back"] + STEP * rnd.choice((-10, -4, 4, 10)))
        else:
            n = rnd.randrange(len(self.floors))
            f, groups = s["floors"][n], self.floors[n]
            if not groups:
                return s
            if kind > 0.96:                   # a store, a bigger room or both beside the rooms of a side, or none
                k = rnd.choice("LR" if self.stair else "LRMM") + "+"
                f["form"][k] = rnd.choice([x for x in range(4) if x != f["form"].get(k, 0)])
                return s
            i = rnd.choice(list(groups))
            at = next(k for k in "LRMFB" if i in f[k])
            if kind < 0.65:
                f["form"][i] = rnd.randrange(3)
            elif kind < 0.82 and len(f[at]) > 1:                    # a place earlier or later in the same column
                k = f[at].index(i)
                j = (k + rnd.choice((-1, 1))) % len(f[at])
                f[at][k], f[at][j] = f[at][j], f[at][k]
            else:
                to = self._slot(groups[i], rnd)
                f[at].remove(i)
                f[to].insert(rnd.randrange(len(f[to]) + 1), i)
            self._tidy(f, groups)
        return s

    def build(self, s: dict):
        """The floors as trees with the rooms in place, or NoFit."""
        self.got = 0
        used = [any(f[k] for f in s["floors"]) for k in "LR"]
        cols = [k for k, u in zip("LCR", (used[0], True, used[1])) if u]
        wide = [w for w, u in zip(s["w"], (used[0], True, used[1])) if u]
        fixed = [self._exact_width(s, k) for k in cols]
        wide = [x or w for x, w in zip(fixed, wide)]
        total = sum(wide) + INNER * (len(cols) - 1)
        if total > self.width:
            free = sum(w for x, w in zip(fixed, wide) if not x)
            k = (self.width - INNER * (len(cols) - 1) - sum(x or 0 for x in fixed)) / free if free else 0
            if k < 0.72:
                raise NoFit
            wide = [x or int(w * k) // 10 * 10 for x, w in zip(fixed, wide)]
            total = sum(wide) + INNER * (len(cols) - 1)
        w = dict(zip(cols, wide))
        depth, trees, head = s["d"], [], None
        for n, f in enumerate(s["floors"]):
            groups = self.floors[n]
            kids, d = [], depth
            back = f["B"]
            for k in cols:
                node = self._middle(n, f, groups, s["first"], w["C"]) if k == "C" else self._side(f, groups, k)
                if node is None:              # nothing on this side of this floor
                    if n == 0:
                        raise NoFit
                    node = Node(room=self._spare(n, 8 if k == "L" else 9))
                    if w[k] < 2400:           # a narrow strip over the rooms below is a balcony
                        node.room.style["use"] = "balcony"
                node.known["u"] = (w[k],) * 3
                kids.append(node)
            root = Node(axis="u", kids=kids) if len(kids) > 1 else kids[0]
            for k in kids:
                k.known["u"] = (w[cols[kids.index(k)]],) * 3
            self._check_u(root)
            self.got += 1
            self.sizer.place(root, "u", OUTER, total)
            if self.stair:
                mid = kids[cols.index("C")]
                if n == 0:
                    rows = mid.kids
                    at = next(i for i, x in enumerate(rows) if any(q.room.type == "stair" for q in leaves(x)))
                    rear = sum(max(self.sizer.limits(x, "v")[0], self.sizer.limits(x, "v")[1] if s["back"] else 0) + INNER for x in rows[at + 1:])
                    head = depth - STAIR[1] - (rear + INNER * 0 if back else 0) - INNER
                    if deep := self.sizer.want(self.halls[0], "v") if self.halls[0] else None:       # the hall has the depth the user gave
                        more = deep + sum(self.sizer.limits(x, "v")[1] + INNER for x in (rows[0].kids if rows[0].kids else [])[:-1]) - head
                        head, d, depth = head + more, d + more, depth + more
                        if not 6000 <= depth <= self.depth:
                            raise NoFit
                    if head < 2400:
                        raise NoFit
                    self._head(mid, head)
                else:
                    d = head + INNER + STAIR[1]
                    if back or depth - d < 1200:
                        d = depth
                    self._head(mid, head)
            low = self.sizer.limits(root, "v")[0]
            if low > d:
                if n and low <= depth and not self.stair:
                    d = depth
                elif n and low <= depth and d < depth:
                    mid = kids[cols.index("C")]
                    if not self._stretch(mid):                      # something behind the stairs, which keep their length
                        rest = low - head - 2 * INNER - STAIR[1]
                        if rest > 2600:
                            behind = Room(id=f"hall_8{n}", type="hall", floor=n, auto=True, style={"use": "lounge"})
                        else:
                            behind, low = self._spare(n, 3), max(low, low - rest + 1200)
                        if low > depth:
                            raise NoFit
                        mid.kids.append(Node(room=behind))
                        self.sizer.place(mid.kids[-1], "u", mid.box[0], mid.box[2])
                    d = low
                else:
                    raise NoFit
            self.sizer.place(root, "v", OUTER, d)
            self.got += 1
            trees.append(root)
        return trees

    def _exact_width(self, s: dict, k: str) -> int | None:
        """The width of a column with a room the user gave a size, when that room fills the column."""
        for n, f in enumerate(s["floors"]):
            rooms = [self.halls[n]] if k == "C" else [g.main for i in f[k] if len((g := self.floors[n][i]).all) == 1 or g.bath and len(g.all) == 2 and f["form"].get(i, 0) % 3]
            for r in rooms:
                if r and (w := self.sizer.want(r, "u")):
                    return w
        return None

    def _check_u(self, n: Node) -> None:
        if n.kids:
            for k in n.kids:
                self._check_u(k)
            if "u" in n.known:
                w = n.known.pop("u")
                if self.sizer.limits(n, "u")[0] > w[0]:
                    raise NoFit
                n.known["u"] = w
        elif "u" in n.known:
            w = n.known.pop("u")
            if self.sizer.limits(n, "u")[0] > w[0]:
                raise NoFit
            n.known["u"] = w

    def _head(self, mid: Node, head: int) -> None:
        """The rooms in front of the stairs take the same depth on every floor, so that the stairs line up."""
        first = mid.kids[0]
        if self.sizer.limits(first, "v")[0] > head:
            raise NoFit
        first.known["v"] = (head,) * 3

    def _stretch(self, mid: Node) -> bool:
        return len(mid.kids) > 2

    def _spare(self, floor: int, i: int, lounge: bool = False) -> Room:
        if lounge:
            return Room(id=f"hall_9{floor}", type="hall", floor=floor, auto=True, style={"use": "lounge"})
        return Room(id=f"passage_{floor}_{i}", type="passage", floor=floor, auto=True)

    def _side(self, f: dict, groups: dict[str, Group], k: str) -> Node | None:
        if not f[k]:
            return None

        def row(*nodes: Node) -> Node:
            return Node(axis="u", kids=list(nodes if k == "L" else nodes[::-1]))
        out = []
        for i in f[k]:
            forms = groups[i].forms()
            out.append(forms[f["form"].get(i, 0) % len(forms)](row))
        if more := f["form"].get(k + "+"):    # something small or a room to sit in, so that no other room gets too long
            floor, n = self.floors.index(groups), 6 if k == "L" else 7
            at = next((j for j, i in enumerate(f[k]) if groups[i].main.type == "kitchen"), None)
            extra = []
            if more & 2:
                extra.append(Room(id=f"dining_{n}", type="dining", floor=floor, auto=True) if at is not None and not self.dining else
                             Room(id=f"hall_{n}{floor}", type="hall", floor=floor, auto=True, style={"use": "lounge"}))
            if more & 1:
                extra.append(Room(id=f"passage_{floor}_{n}", type="passage", floor=floor, auto=True, style={"use": "store" if at is None else "utility"}))
            i = len(out) if at is None else at + 1
            out[i:i] = [Node(room=r) for r in extra]
        return stack(out)

    def _middle(self, n: int, f: dict, groups: dict[str, Group], first: bool, wide: int) -> Node:
        """From the road: a sit-out or balcony, the hall, the stairs with a way beside them, and what stands behind."""
        def whole(i: str) -> Node:
            forms = groups[i].forms()
            return forms[f["form"].get(i, 0) % len(forms)](lambda *x: Node(axis="u", kids=list(x)))
        front = [whole(i) for i in f["F"]]
        hall = self.halls[n] or self._spare(n, 1, lounge=wide >= 2700)
        head = stack([*front, Node(room=hall)])
        beside, back = [whole(i) for i in f["M"]], [whole(i) for i in f["B"]]
        if not self.stair:
            more, extra = f["form"].get("M+", 0), []             # a long middle becomes a hall, a passage and a place to dine
            if more & 2:
                extra.append(Node(room=self._spare(n, 5)))
            if more & 1:
                extra.append(Node(room=Room(id="hall_50", type="hall", floor=n, auto=True, style={"use": "lounge"}) if self.dining else Room(id="dining_5", type="dining", floor=n, auto=True)))
            return stack([head, *beside, *extra[:1 if back else 2], *back])
        dining = next((i for i, x in enumerate(beside) if x.room and x.room.type == "dining"), None)
        way = beside.pop(dining) if dining is not None else Node(room=self._spare(n, 2))
        parts = [Node(room=self.stairs[n]), stack([way, *beside])]
        return Node(axis="v", kids=[head, Node(axis="u", kids=parts if first else parts[::-1]), *back])

    # --- how good it is ---

    def cost(self, s: dict):
        try:
            trees = self.build(s)
        except NoFit:                         # the further it got, the nearer it is to a house
            return BAD * (10 - self.got / 2), None
        total, out = 0.0, []
        for n, tree in enumerate(trees):
            nodes = leaves(tree)
            by = {x.room.id: x for x in nodes}
            start = next(i for i, x in enumerate(nodes) if x.room.type == ("stair" if n else "hall") and (n or not use(x.room)))
            pairs = touching(nodes)
            parent, far = connect(nodes, start, pairs, False)
            total += self._floor(n, tree, nodes, by, parent, start, far)
            out.append((tree, parent, start, False))
        total += self._house(trees, s)
        return total, out

    def _floor(self, n, tree, nodes, by, parent, start, far) -> float:
        ru, rv, rw, rh = tree.box
        cost = min(far, 40_000) * 1.0
        ground = n == 0
        if ground and nodes[start].box[1] != OUTER:                 # the front door opens to a hall behind a sit-out
            sit = next((x for x in nodes if use(x.room) == "sitout" and x.box[1] == OUTER and shared(x.box, nodes[start].box)), None)
            if not sit:
                cost += BAD
        for i, x in enumerate(nodes):
            u, v, du, dv = x.box
            r, kind = x.room, x.room.type
            special = USES.get(use(r))
            (_, a), (_, b) = special or SIZES[kind]
            usual, area = a * b * r.spaces, du * dv
            for axis, got in (("u", du), ("v", dv)):
                w = self.sizer.want(r, axis)
                if w is not None and w != got:
                    cost += BAD if r.id == self.pinned else 400
            if kind == "stair":
                if (du, dv) != STAIR:
                    cost += BAD
                continue
            if r.auto and r.id[-1] in "89" and kind == "passage" and area > 5e6:
                cost += 700                                        # a side of the house with nothing in it
            if area < self.sizer.least(r)[0] * 1e6:
                cost += BAD
            if r.auto and use(r) in ("store", "utility"):
                cost += 260
            if r.auto and (kind == "dining" or r.id[5:6] in "567" and kind == "hall"):
                cost += 420
            if use(r) == "lounge":
                usual *= 1.3
            elif kind == "pooja":
                usual = 7e6 if r.style.get("look") == "temple" else 3.6e6
            if r.style.get("size") == "big":
                usual *= 1.35
            if self.lift and r.id == "hall_1":                         # the lift takes its part of the hall
                usual += 4e6
            if r.id == self.tub:              # a bathtub and the space to step into it
                cost += 1500 * max(0, 1 - area / 6.2e6) + 1.5 * max(0, 2050 - min(du, dv))
            most = 1.9 if kind in ("hall", "passage") else 2.3 if kind == "bathroom" and r.attached_to in self.suites else 1.45
            if area > most * usual:
                cost += (900 if kind == "bedroom" else 420 if kind == "dining" else 260) * (area / usual - most)
            if area < 0.9 * usual and kind != "passage":
                cost += (700 if kind in ("hall", "bedroom") else 250) * (0.9 - area / usual)
            narrow = {"bedroom": 3300 if r.id in self.suites else 3000, "hall": 3300, "kitchen": 2400, "pooja": 2100 if r.style.get("look") == "temple" else 1500, "dining": 2700}.get(kind, 0)
            if min(du, dv) < narrow:
                cost += (narrow - min(du, dv)) / (0.8 if r.id in self.suites else 1.6)
            long = max(du, dv) / min(du, dv)
            limit = 1.7 if kind in ("bedroom", "hall", "kitchen", "dining", "pooja") else 2.1 if kind != "passage" else 4.2 if use(r) == "balcony" else 3.4
            if long > limit:
                cost += (220 if kind == "pooja" else 1500 if kind == "bedroom" and long > 1.8 else 800 if kind in ("kitchen", "dining", "hall") and long > 2 else 120) * (long - limit)
            if kind in NEEDS_AIR:
                open_ = u == ru or v == rv or u + du == ru + rw or v + dv == rv + rh
                if not open_:
                    cost += 60 if kind == "hall" and use(r) == "lounge" else 1500
                else:                          # light through the walls that are outside: enough of them for windows an eighth of the floor
                    wall = max(0, (du if v == rv else 0) - (1400 if i == start and ground else 500)) + sum(max(0, n - 500) for n, on in (
                        (du, v + dv == rv + rh), (dv, u == ru), (dv, u + du == ru + rw)) if on)
                    lack = area / 8 - wall * 1200
                    if kind != "bathroom" and lack > 0:
                        cost += 300 + lack / 2000
                if open_ and u != ru and u + du != ru + rw and v != rv and v + dv != rv + rh:
                    cost += 400
            if use(r) == "shop" and v != rv:       # people come in from the road
                cost += BAD
            if kind == "parking":
                if v != rv:
                    cost += BAD
                if r.wide and du < 3000 * r.spaces + 600 * (r.spaces == 1):
                    cost += (3000 * r.spaces + 600 * (r.spaces == 1) - du) / 4
            if use(r) == "balcony":
                if u != ru and u + du != ru + rw and v != rv and v + dv != rv + rh:
                    cost += BAD / 10
                if r.opposite and not self._faces(nodes, by, parent, i):
                    cost += 900
            if self.loose and r.side in ("left", "right"):
                at = (u + du / 2 - ru) / rw
                cost += 900 * max(0, at - 0.45 if (r.side == "left") == self.left_first else 0.55 - at)
            if r.side in ("front", "back"):
                at = (v + dv / 2 - rv) / rh
                cost += 500 * max(0, at - 0.45 if r.side == "front" else 0.55 - at)
            elif r.side == "middle":
                cost += 500 * max(0, abs((u + du / 2 - ru) / rw - 0.5) - 0.2)
            if i in parent and nodes[parent[i]].room.type in ("parking", "bedroom", "pooja", "bathroom", "kitchen") and not r.attached_to and kind != "parking":
                cost += 200 if kind in ("dining", "passage") else 5000
            if i in parent and kind in ("bedroom", "bathroom") and not r.attached_to and nodes[parent[i]].room.type == "stair":
                cost += 220                                        # a door from the hall or a passage is nicer than one beside the steps
            if r.near in by:
                cost += _gap(x.box, by[r.near].box) / 12
            if r.open and i in parent:
                q = nodes[parent[i]]
                w = shared(x.box, q.box)
                if q.room.type not in ("hall", "dining", "passage") or use(q.room) in CLOSED or not w or w[2] - w[1] < 1700:
                    cost += 700
        for a, b in self.pairs:               # something has to stand between these two
            if a in by and b in by:
                cost += self._between(nodes, by[a], by[b])
        return cost

    def _faces(self, nodes, by, parent, i) -> bool:
        """Whether a balcony lies across the room from the door people come in by."""
        r = nodes[i].room
        bed = by.get(r.attached_to)
        k = next((j for j, x in enumerate(nodes) if x is bed), None)
        if bed is None or k not in parent:
            return False
        a, b = shared(bed.box, nodes[i].box), shared(bed.box, nodes[parent[k]].box)
        if not a or not b or a[0] != b[0] or (a[3] > bed.box[0 if a[0] == "v" else 1]) == (b[3] > bed.box[0 if a[0] == "v" else 1]):
            return False
        return min(a[2], b[2]) - max(a[1], b[1]) >= 1100

    @staticmethod
    def _between(nodes, a: Node, b: Node) -> float:
        best = 900.0
        for x in nodes:
            if x.room.type not in ("hall", "passage", "dining") or use(x.room) in CLOSED:
                continue
            p, q = shared(x.box, a.box), shared(x.box, b.box)
            if p and q and p[2] - p[1] > 600 and q[2] - q[1] > 600:
                across = p[0] == q[0] and p[3] != q[3]                # one on each side of the room
                best = min(best, (0 if across else 150) + max(0, 1700 - min(x.box[2:])) * 1.1)
        return best + _gap(a.box, b.box) / 100

    def _house(self, trees, s) -> float:
        """Ground left for the garden, and a size that suits the rooms."""
        ru, rv, rw, rh = trees[0].box
        over = self.yard - (self.depth - rh)
        cost = max(0, over) / 6
        if self.green:
            cost += max(0, 2000 - (self.width - rw)) / 14
        for x in leaves(trees[0]):            # a courtyard is open to the sky, so no room stands over it
            if use(x.room) == "courtyard":
                cost += 7000 * (len(trees) > 1 and any(_over(x.box, t.box) for t in trees[1:]))
        if self.lift and len(trees) > 1:
            cost += _shaft(trees)
        cost += sum(320 for f in s["floors"] for k in "LRMFB" for i in f[k] if self.taste.get(i, k) != k)
        cost += sum(90 for f in s["floors"] for i, k in f["form"].items() if self.shape.get(i, k) != k)
        cost += 150 * (self.first is not None and self.first != s["first"])
        return cost + sum(t.box[2] * t.box[3] for t in trees) / 1e6 * 0.8

    # --- the search ---

    def search(self, tries: int):
        kept = self.plan.scheme
        if kept and kept.get("floors"):
            state = kept if self.usable(kept) else self.fitted(kept)
            now, floors = self.cost(state)
            if state is kept and now < self.plan.scheme.get("cost", 0) + 200:
                return now, state, floors
            tries = AFTER
            runs = [state] if now < BAD * 5 else [state, None]
        else:
            runs = [None] * 5
        each, began = tries // len(runs), time.monotonic()
        best = None
        for n, first in enumerate([*runs, *[None] * ((12 if len(self.rooms) < 14 else 3) if len(runs) == 5 else 0)]):
            if n >= len(runs) and (best[0] < 4500 or time.monotonic() - began > 2.5):       # good enough; a crowded house gets a few more starts
                break
            if n == 4 and best[0] >= BAD:     # four starts without a house: it does not fit
                break
            state = first or self._first()
            now, floors = self.cost(state)
            here = now, state, floors
            heat = 400.0 if first is None else 60.0
            for _ in range(each):
                new = self.change(state)
                cost, floors = self.cost(new)
                if cost <= now or cost - now < heat * self.random.expovariate(1):
                    state, now = new, cost
                    if cost < here[0]:
                        here = cost, new, floors
                heat *= 0.985 if heat > 3 else 1
            if best is None or here[0] < best[0]:
                best = here
        return best

    def _first(self) -> dict:
        """The best of a few starts, so that the search does not begin with a house that cannot be built."""
        starts = [self.start() for _ in range(40)]
        return min(starts, key=lambda s: self.cost(s)[0])


def copy(s: dict) -> dict:
    return {**s, "w": list(s["w"]), "floors": [{**{k: list(f[k]) for k in "LRMFB"}, "form": dict(f["form"])} for f in s["floors"]]}


def _over(a, b) -> bool:
    return a[0] < b[0] + b[2] and b[0] < a[0] + a[2] and a[1] < b[1] + b[3] and b[1] < a[1] + a[3]


def _shaft(trees) -> float:
    """What is missing for a lift: a part of the hall or passage that lies at the same place on every floor, with space to stand in front and walk past."""
    parts = [(None, 0.0)]
    for tree in trees:
        open_ = [x.box for x in leaves(tree) if x.room.type in ("hall", "passage", "dining") and use(x.room) not in CLOSED and use(x.room) != "courtyard"]
        new = []
        for p, lack in parts:
            for b in open_:
                q = b if p is None else (max(p[0], b[0]), max(p[1], b[1]), min(p[0] + p[2], b[0] + b[2]) - max(p[0], b[0]), min(p[1] + p[3], b[1] + b[3]) - max(p[1], b[1]))
                if min(q[2:]) > 1300:
                    new.append((q, max(lack, 2900 - min(b[2:]))))
        parts = sorted(new, key=lambda x: max(0, x[1]) - min(x[0][2], x[0][3]))[:12]
    return min((1.5 * max(0, lack) + 1.5 * max(0, 2600 - max(q[2:])) + 1.5 * max(0, 1800 - min(q[2:])) for q, lack in parts), default=4000.0)


def _gap(a, b) -> float:
    return max(a[0] - b[0] - b[2], b[0] - a[0] - a[2], 0) + max(a[1] - b[1] - b[3], b[1] - a[1] - a[3], 0)


def solve(plan: Plan, pinned: str | None = None, keep: tuple[int, int] = (0, 0)):
    """The same answer as layout.solve, for a house with wishes."""
    c = Composer(plan, pinned, keep)
    if c.width < 5000 or c.depth < 6000:
        raise NoFit
    cost, state, floors = c.search(TRIES)
    if cost >= BAD:
        raise NoFit
    plan.scheme = {**copy(state), "cost": round(cost, 1), "loose": c.loose}
    # the ground that is left goes to the garden: in front for what stands there, the rest on every side
    tree = floors[0][0]
    side, deep = c.width - tree.box[2], c.depth - tree.box[3]
    if plan.garden or plan.features:
        c.frame.shift(side // 2, min(deep, max(c.yard, deep // 2 if plan.garden else 0)))
    return c.frame, floors, tree.box[2]


__all__ = ["solve", "wanted", "use", "THROUGH", "MIN_AREA"]
