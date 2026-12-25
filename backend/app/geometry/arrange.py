"""The arrangements the layout engine tries: ways to nest rows and columns of rooms, with passages where needed."""
from __future__ import annotations
import itertools
from ..schemas.plan import Room
from .layout import INNER, RUN, STAIR, Node, NoFit, Sizer, row, rows_of, stack


def arrangements(rooms: list[Room], floor: int, sizer: Sizer, width: int):
    """Candidate trees with a small cost for complexity. The same rooms always give the same list."""
    make = _Maker(rooms, floor, sizer, width)
    if not sizer.flip:
        yield from make.spine()
    if not (sizer.flip and make.cars):        # with the stairs behind, the car has to stay at the front
        yield from make.in_rows()
        yield from make.corridor()
    if make.cars:
        yield from make.car_column()
        if sizer.flip:
            yield from make.car_row()


def _copy(n: Node) -> Node:
    return Node(room=n.room, axis=n.axis, kids=[_copy(k) for k in n.kids], entry=n.entry, run=n.run, slim=n.slim)


class _Maker:
    def __init__(self, rooms: list[Room], floor: int, sizer: Sizer, width: int):
        self.rooms, self.floor, self.sizer, self.width = rooms, floor, sizer, width
        self.stair = next((r for r in rooms if r.type == "stair"), None)
        self.cars = [r for r in rooms if r.type == "parking" and (r.band or 0) == 0]
        self.side = ([self.stair] if self.stair else []) + self.cars
        self.rest = [r for r in rooms if r not in self.side]
        self.spare = [Room(id=f"passage_{floor}_{i}", type="passage", floor=floor, auto=True) for i in range(1, 8)]

    def least(self, r: Room) -> int:
        return self.sizer.limits(Node(room=r), "u")[0]

    def passages(self):
        return (Node(room=r) for r in self.spare)

    def _entry(self, used) -> Node:
        node = next(used)
        node.entry = not self.floor
        return node

    def _run(self, used) -> Node:
        node = next(used)
        node.run = True
        return node

    def _with_gaps(self, rows: list[list[Room]], used, cut, link) -> list[Node]:
        """Rows as nodes, with a passage before each row in cut. Link is (row, place in it) of a passage running back."""
        kids = []
        for i, r in enumerate(rows):
            if i in cut:
                kids.append(next(used))
            if link and link[0] == i:
                parts = [Node(room=x) for x in r]
                parts.insert(link[1] if link[1] >= 0 else len(parts), self._run(used))
                kids.append(Node(axis="u", kids=parts))
            else:
                kids.append(row(r))
        if len(rows) in cut:
            kids.append(next(used))
        return kids

    def _gap_choices(self, rows: list[list[Room]], first: int, most: int = 2):
        """(rows with a passage in front, passage running back as (row, place), cost)."""
        spots = range(first, len(rows) + 1)
        links = [None] + [(i, at) for i, r in enumerate(rows) for at in ([-1, 0] + ([1] if len(r) == 2 else []))]
        for n in range(most + 1):
            for cut in itertools.combinations(spots, n):
                for link in links:
                    yield cut, link, 6 * n + 5 * (link is not None)

    def in_rows(self):
        """Rows across the whole house. Stairs and car can also stand beside several rows."""
        for mix, beside, centre in itertools.product((None, 0, 1), (False, True), (False, True)):
            if beside and not self.side:
                continue
            try:
                options = self._beside(mix, centre) if beside else self._straight(mix, centre)
            except NoFit:
                continue
            for front, back in options:
                for cut, link, cost in self._gap_choices(back, 0):
                    # a passage behind or in front of the rows beside the stairs or car, or running back through the last of them
                    for inner in ((0, 1, 2, 3, 4) if beside and front and len(front) > 1 else (0, 1, 2) if beside and front else (0,)):
                        used = self.passages()
                        kids = []
                        if beside:
                            column = [row(r) for r in front] or [self._entry(used)]
                            if inner > 2:
                                parts = [Node(room=r) for r in front[-1]]
                                parts.insert(1 if inner == 3 else len(parts), self._run(used))
                                column[-1] = Node(axis="u", kids=parts)
                            elif inner:
                                column.insert(len(column) if inner == 1 else 0, next(used))
                            kids.append(Node(axis="u", kids=([Node(room=self.stair)] if self.stair else []) + [stack(column)]
                                             + [Node(room=c) for c in self.cars]))
                        elif front is not None:
                            kids.append(row(front[0] if len(front[0]) > 1 else front[0] + [next(used).room]))
                        kids += self._with_gaps(back, used, cut, link)
                        if kids:
                            yield stack(kids), cost + 4 * (inner > 0) + 2 * beside + centre

    def _straight(self, mix, centre):
        s, width = self.sizer, self.width
        if not self.stair:
            return [(None, rows_of(self.rooms, s, width, centre, mix))]
        if self.cars and STAIR[0] + sum(self.least(c) + INNER for c in self.cars) + 2400 > width:
            return [([[self.stair, *self.cars]], rows_of(self.rest, s, width, centre, mix))]     # a narrow plot
        first = rows_of([r for r in self.rest if s.band(r) == 0], s, width - STAIR[0] - INNER, centre)
        back = rows_of([r for r in self.rest if s.band(r) > 0], s, width, centre, mix)
        if not first and back:
            first = rows_of(back[0], s, width - STAIR[0] - INNER, False)
            back = back[1:]
        return [([[self.stair] + (first[0] if first else []) + self.cars], first[1:] + back)]

    def _beside(self, mix, centre):
        s = self.sizer
        narrow = self.width - sum(self.least(r) + INNER for r in self.side)
        options = []
        if self.cars and mix is not None:                  # only a way in beside the car, for a narrow plot
            options.append(([], rows_of(self.rest, s, self.width, centre, mix)))
        if narrow < 2400:
            return options
        if mix is not None and len(self.rest) > 1:         # split by width instead of by kind of room
            rows = rows_of(self.rest, s, narrow, centre, mix)
            options += [(rows[:i], rows[i:]) for i in range(1, len(rows) + 1)]
        front = rows_of([r for r in self.rest if s.band(r) < 2], s, narrow, centre, mix)
        back = rows_of([r for r in self.rest if s.band(r) == 2], s, self.width, centre)
        if self.floor and not front:
            front, back = back[:1], back[1:]
        options.append((front, back))
        if len(front) > 2:
            options.append((front[:2], front[2:] + back))
        return options

    def spine(self):
        """The hall, or a passage behind it, runs back through the house and the rooms open from both sides of it."""
        hall = next((r for r in self.rest if r.type == "hall"), None)
        if self.floor or not hall or any(r.band is not None for r in self.rest):
            return
        for left, right in self._sides([r for r in self.rest if r is not hall]):
            yield from self._hall_then_passage(hall, left, right)
            if not self.stair:
                yield from self._hall_between(hall, left, right)
        if self.cars and not self.stair:
            yield from self._hall_behind(hall)

    def _sides(self, rooms: list[Room]):
        """Ways to put the rooms on two sides, each combination of kinds once. A room is a list with its attached bathroom."""
        ids = {r.id for r in rooms}
        order = ["hall", "dining", "kitchen", "pooja", "bathroom", "bedroom", "passage"]
        own = [r for r in rooms if r.attached_to not in ids]
        own.sort(key=lambda r: order.index(r.type))
        groups = [[r] + [a for a in rooms if a.attached_to == r.id] for r in own]
        yield from self._shared_out(groups)
        baths = [g for g in groups if g[0].type == "bathroom"]
        beds = [g for g in groups if g[0].type == "bedroom" and len(g) == 1]
        if len(baths) > 1 and beds:           # one bathroom for everyone, the next one opening from a bedroom
            yield from self._shared_out([g + baths[-1] if g is beds[-1] else g for g in groups if g is not baths[-1]])

    @staticmethod
    def _shared_out(groups: list[list[Room]]):
        seen = set()
        for pick in itertools.product((0, 1), repeat=len(groups)):
            key = tuple(sorted((side, tuple(r.type for r in g)) for side, g in zip(pick, groups)))
            if key not in seen:
                seen.add(key)
                yield [g for side, g in zip(pick, groups) if not side], [g for side, g in zip(pick, groups) if side]

    @staticmethod
    def _stacks(groups: list[list[Room]], mirror: bool) -> list[list[Node]]:
        """Rooms one behind another, with attached bathrooms behind their bedroom or beside it, away from the middle."""
        flat = [Node(room=r) for g in groups for r in g]
        if all(len(g) == 1 for g in groups):
            return [flat]
        return [flat, [row(g if mirror else g[::-1]) for g in groups]]

    def _hall_then_passage(self, hall: Room, left, right):
        if not left:
            return
        pooja = next((g for g in left if g[0].type == "pooja" and len(left) > 1), None)
        for at_front in (None, pooja) if pooja else (None,):
            rest = [g for g in left if g is not at_front]
            head = ([self.stair] if self.stair else []) + [hall] + (at_front or [])
            for near, far in itertools.product(self._stacks(rest, False), self._stacks(right, True)):
                for last in (0, 1) if len(near) > 1 else (0,):         # the last room can close the end of the passage
                    used = self.passages()
                    near = [_copy(n) for n in near]
                    beside = Node(axis="u", kids=[stack(near[:len(near) - last]), self._run(used)])
                    column = stack([row(head), beside, *near[len(near) - last:]])
                    far = [_copy(n) for n in far]
                    other = ([row(self.cars)] if self.cars else []) + far
                    yield (Node(axis="u", kids=[column, stack(other)]) if other else column), 8 + last

    def _hall_between(self, hall: Room, left, right):
        for near, far in itertools.product(self._stacks(left, False), self._stacks(right, True)):
            for apart in (True, False) if self.cars else (True,):      # the car in its own column, or in front of the rooms
                kids = ([stack(near)] if near else []) + [Node(room=hall)]
                kids += [stack(far)] if far and apart else []
                if self.cars:
                    kids += [Node(room=c) for c in self.cars] if apart else [stack([row(self.cars), *far])]
                if len(kids) > 1:
                    yield Node(axis="u", kids=[_copy(k) for k in kids]), 8

    def _hall_behind(self, hall: Room):
        """A way in beside the kitchen, then the hall, with the bedrooms across the back. The car stands beside both."""
        for first in ("kitchen", "dining", "pooja"):
            front = next((r for r in self.rest if r.type == first), None)
            back = [r for r in self.rest if r not in (front, hall)]
            if not front or not 1 <= len(back) <= 5:
                continue
            seen = set()
            owners = {r.attached_to for r in back}
            for line in itertools.permutations(back):
                key = tuple((r.type, r.attached_to, r.id in owners) for r in line)
                if key in seen:
                    continue
                seen.add(key)
                for narrow, slim in ((False, False), (True, False), (True, True)):
                    used = self.passages()
                    across = row(list(line))
                    if slim and across.kids:              # so that two bedrooms can both open from the hall
                        across.kids[0].slim = True
                    way_in = self._run(used) if narrow else self._entry(used)
                    block = stack([Node(axis="u", kids=[Node(room=front), way_in]), Node(room=hall)])
                    yield stack([Node(axis="u", kids=[block, *(Node(room=c, slim=slim) for c in self.cars)]), across]), 12 + 10 * narrow

    def corridor(self):
        """Front rooms first, then a passage running back with rooms on one or both sides."""
        s = self.sizer
        beds = [r for r in self.rest if s.band(r) == 2]
        for back in (beds, [r for r in self.rest if s.band(r) > 0]):
            front = [r for r in self.rest if r not in back]
            if len(back) < 2 or not (front or self.side):
                continue
            narrow = self.width - sum(self.least(r) + INNER for r in self.side)
            try:
                ahead = rows_of(front, s, narrow, False) if front else []
            except NoFit:
                continue
            for k in range(len(back) + 1):
                if max(k, len(back) - k) > 4:
                    continue
                need = RUN + sum(max(self.least(r) for r in part) + INNER for part in (back[:k], back[k:]) if part)
                if need > self.width:
                    continue
                for inner, across in itertools.product((False, True), repeat=2):
                    used = self.passages()
                    hall = self._run(used)
                    sides = [stack([Node(room=r) for r in part]) if part else None for part in (back[:k], back[k:])]
                    block = Node(axis="u", kids=[n for n in (sides[0], hall, sides[1]) if n])
                    column = [row(r) for r in ahead] or [next(used)]
                    if inner:
                        column.append(next(used))
                    head = stack(column)
                    if self.side:
                        head = Node(axis="u", kids=([Node(room=self.stair)] if self.stair else []) + [head] + [Node(room=c) for c in self.cars])
                    yield stack([head, next(used), block] if across else [head, block]), 9 + 4 * inner + 4 * across

    def _behind_car(self):
        """Which rooms share the car's side of the house: none, one or two, each combination of kinds once."""
        free = [r for r in self.rest if r.band is None and r.type != "hall" and not r.attached_to
                and not any(q.attached_to == r.id for q in self.rest)]
        seen = set()
        for n in range(3):
            for pick in itertools.permutations(free, n):
                kinds = tuple(r.type for r in pick)
                if kinds not in seen:
                    seen.add(kinds)
                    yield list(pick)

    def car_column(self):
        """The car at the front of one side of the house with rooms behind it; everything else beside them."""
        s = self.sizer
        narrow = self.width - s.limits(row(self.cars), "u")[0] - INNER
        if narrow < 2400:
            return
        for behind in self._behind_car():
            left = [r for r in self.rest if r not in behind]
            right = [self.cars] + [[r] for r in behind]
            if s.flip:
                right.reverse()
            for head, others, extra in self._heads(left, narrow):
                for mix in (None, 0, 1) if len(others) > 1 else (None,):
                    try:
                        rows = rows_of(others, s, narrow, False, mix)
                    except NoFit:
                        continue
                    if not rows and not head:
                        continue
                    for cut, link, cost in self._gap_choices(rows, 0 if head else 1, 1):
                        used = self.passages()
                        kids = ([head(used)] if head else []) + self._with_gaps(rows, used, cut, link)
                        if not kids:
                            continue
                        yield Node(axis="u", kids=[stack(kids), stack([row(r) for r in right])]), cost + extra + 3

    def car_row(self):
        """Stairs at the back and the car across the front, with a way in beside it. For narrow plots."""
        for head, others, extra in self._heads(self.rest, self.width):
            for mix in (None, 0) if len(others) > 1 else (None,):
                try:
                    rows = rows_of(others, self.sizer, self.width, False, mix)
                except NoFit:
                    continue
                for cut, link, cost in self._gap_choices(rows, 0, 1):
                    used = self.passages()
                    kids = [head(used)] + self._with_gaps(rows, used, cut, link)
                    front = Node(axis="u", kids=[self._entry(used), *(Node(room=c) for c in self.cars)])
                    yield stack([*kids, front]), cost + extra + 6

    def _heads(self, left: list[Room], narrow: int):
        """What stands beside the stairs: (function that builds the row, rooms still to place, cost)."""
        if not self.stair:
            yield None, left, 0
            return
        space = narrow - STAIR[0] - INNER

        def beside_stair(make):
            return lambda used: Node(axis="u", kids=[Node(room=self.stair), make(used)])

        if space >= 900:
            yield beside_stair(next), left, 4
        seen = set()
        for r in left:
            if r.type in seen or r.attached_to or r.band is not None or self.least(r) > space:
                continue
            seen.add(r.type)
            others = [q for q in left if q is not r]
            yield beside_stair(lambda used, r=r: Node(room=r)), others, 1
            if r.type != "hall":              # with a passage between it and the rooms in front
                yield beside_stair(lambda used, r=r: stack([Node(room=r), next(used)])), others, 5
