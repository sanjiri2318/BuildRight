"""Chooses and places what goes into each kind of room."""
from ..geometry.plot import OPPOSITE, mm
from ..schemas.plan import Plan, Room
from . import catalog as c
from .things import THINGS
from .space import Space, Spot, choose, hits, inside, together

WALK, SQUEEZE = 300, 250                      # half the width of the path that must stay free: 600 mm, or 500 mm when tight


class Furnish:
    def __init__(self, plan: Plan, room: Room):
        self.plan, self.room = plan, room
        self.space = Space(plan, room)
        self.notes: list[tuple[str, str]] = []             # (what happened, fitting)
        self.kinds = [k for k in [*c.USUAL.get(room.type, ()), *room.extra] if k not in room.without]
        dressed = {r.attached_to for r in plan.rooms if r.style.get("use") == "dressing"}
        if room.style.get("use") == "dressing":                 # the cupboards of the bedroom stand here
            self.kinds = ["wardrobe", "dresser"]
        elif room.id in dressed and "wardrobe" in self.kinds:
            self.kinds.remove("wardrobe")

    def style(self, part: str) -> str:
        return self.room.style.get(part) or c.STYLES[part][1][0]

    def chosen(self, part: str) -> str | None:
        return self.room.style.get(part)

    def want(self, kind: str) -> tuple[str, int] | None:
        p = self.room.placed.get(kind)
        if p is None:
            return None
        return p.wall, mm(p.offset) if p.offset is not None else self.space.span(p.wall) // 2

    def spots(self, kind, style, w, d, h, front, left=0, right=0, **kw) -> list[Spot]:
        want = self.want(kind)
        if want and self.room.placed[kind].offset is None:
            want = (want[0], max(0, (self.space.span(want[0]) - w) // 2))
        return self.space.spots(kind, style, w, d, h, front, left, right, want=want, **kw)

    def run(self) -> tuple[list[Spot], list[tuple[str, str]]]:
        got = getattr(self, "_" + self.room.type, lambda: [])()
        self.standing(got)
        for kind in self.kinds:
            if not any(s.kind == kind for s in got):
                self.notes.append(("left_out", kind))
        for s in got:
            want = self.want(s.kind)
            if want and (s.wall != want[0] or (self.room.placed[s.kind].offset is not None and abs(s.at - want[1]) > 5)):
                self.notes.append(("moved", s.kind))
            part = "car2" if s.kind == "car" and s.more["n"] else s.kind
            if part in c.STYLES and self.chosen(part) and self.chosen(part) != s.style:
                self.notes.append(("other_style", s.kind))
        return got, self.notes

    def standing(self, got: list[Spot]) -> None:
        """Statues, swings and plants the user asked for. Less needed furniture makes way for them."""
        sp, later = self.space, []
        for f in self.plan.features:
            if not f.inside or f.room != self.room.id or f.kind not in c.STANDING:
                continue
            sizes, high, front, gap = c.STANDING[f.kind]
            thing = THINGS.get(f.kind)
            if f.size:                        # the size the user gave, and no other
                w, d, h = (mm(v) for v in f.size)
                sizes, high = ((w or d, d or w),) if w or d else sizes, h or high
            if thing and thing.mount:
                later.append((f, thing, sizes, high))
                continue
            aim = _middle_of(self.plan, f, self.room)
            options = [s for i, (w, d) in enumerate(sizes) for g in dict.fromkeys((gap, 0)) for s in sp.spots(
                f.kind, f.style, w, d, high, front, gap=g, walls=f.wall or "NSEW", more={"feature": f.id},
                cost=lambda s, i=i, aim=aim, high=high: i * 0.8 + _away(s.bodies[0], aim) / 700 + (1.5 if sp.has_window(s.wall, s.at, s.at + s.w, high) else 0))][:400]
            kept = list(got)
            for gone in (None, "shower") if f.kind == "bathtub" else (None, "bed") if f.kind == "bunkbed" else (None, "coffee", "shoes", "tv", "sofa", "table"):
                got[:] = [s for s in got if s.kind != gone]
                if self.add(got, options):
                    break
            else:
                got[:] = kept
        for x in later:
            self.hang(got, *x)

    def hang(self, got: list[Spot], f, thing, sizes, high: int) -> None:
        """Pictures and clocks on a wall, carpets on the floor and lamps from the ceiling. Nobody bumps into them, so furniture can stand there too."""
        sp, hung = self.space, [s for s in got if s.more.get("mount")]
        for w, d in sizes:
            out = []
            if thing.mount == "wall":
                for wall in f.wall or "NSEW":
                    for at in range(0, sp.span(wall) - w + 1, 100):
                        r = sp.rect(wall, at, 0, w, d)
                        if any(v.wall == wall and v.a < at + w and v.b > at for v in sp.ways) or any(hits(r, x) for x in sp.columns) or sp.has_window(wall, at, at + w, thing.z + high):
                            continue
                        if any(hits(r, s.bodies[0]) for s in hung):
                            continue
                        front = sum(any(hits(sp.rect(wall, at, 0, w, 300), b) for b in s.bodies) * (9 if s.h > thing.z else 0) for s in got if not s.more.get("mount"))
                        out.append(Spot(f.kind, f.style, wall, at, 0, w, d, high, (r,), (), front + abs(at + w / 2 - sp.span(wall) / 2) / 1000, False))
            else:                             # in the middle of the room, the long side along the long side of the room
                wall = "S" if (sp.span("S") >= sp.deep("S")) == (w >= d) else "W"
                at, gap = (sp.span(wall) - w) // 2, (sp.deep(wall) - d) // 2
                if at >= 0 and gap >= 0:
                    r = sp.rect(wall, at, gap, w, d)
                    near = next((s for s in got if s.kind == "coffee"), None)
                    if thing.mount == "flat" and near:                       # a carpet lies under the coffee table
                        x, y = ((near.bodies[0][k] + near.bodies[0][k + 2]) // 2 for k in (0, 1))
                        a, b = r[2] - r[0], r[3] - r[1]
                        q = (x - a // 2, y - b // 2, x - a // 2 + a, y - b // 2 + b)
                        r = q if inside(q, sp.box) else r
                    if not any(hits(r, s.bodies[0]) for s in hung if s.more["mount"] == thing.mount):
                        out.append(Spot(f.kind, f.style, wall, at, gap, w, d, high, (r,), (), 0, False))
            if out and (best := min(out, key=lambda s: (round(s.cost, 3), s.wall, s.at))).cost < 9:
                best.more = {"feature": f.id, "mount": thing.mount}
                got.append(best)
                return

    def _passage(self) -> list[Spot]:
        if "wardrobe" not in self.kinds:
            return []
        out = []
        for k in [self.chosen("wardrobe")] if self.chosen("wardrobe") else ["hinged", "sliding"]:
            for w in (2400, 2100, 1800, 1500, 1200, 900):
                out += self.spots("wardrobe", k, w, c.WARDROBE_DEPTH[k], 2100, c.WARDROBE_FRONT[k], cost=lambda s, w=w, k=k: (2400 - w) / 200 + 3 * (k == "sliding"))
        got = self.best([("wardrobe", _thin(out))])
        self.add(got, [s for w, d in ((900, 450), (750, 400)) for s in self.spots("dresser", "", w, d, 1750, 600)])
        self.kinds = [k for k in self.kinds if k != "dresser" or any(s.kind == k for s in got)]
        return got

    def best(self, groups: list[tuple[str, list[Spot]]], pair=lambda a, b: 0.0) -> list[Spot]:
        """All of them if possible; otherwise leave out the last ones first."""
        groups = [(k, g) for k, g in groups if k in self.kinds and g]
        n = len(groups)
        subsets = sorted(range(1, 1 << n), key=lambda m: (-bin(m).count("1"), sum(i for i in range(n) if m >> i & 1), m))
        for m in subsets:
            wanted = [g for i, (_, g) in enumerate(groups) if m >> i & 1]
            for radius in (WALK, SQUEEZE):
                got = choose(self.space, wanted, radius, pair)
                if got:
                    if radius == SQUEEZE:
                        self.notes.append(("narrow", self.room.type))
                    return got
        return []

    def add(self, got: list[Spot], options: list[Spot]) -> bool:
        """One more fitting around what is already there."""
        for s in options:
            if all(together(s, g) for g in got) and (self.space.reachable([*got, s], WALK) or (
                    not self.space.reachable(got, WALK) and self.space.reachable([*got, s], SQUEEZE))):
                got.append(s)
                return True
        return False

    def extras(self, got: list[Spot]) -> None:
        sizes = {"study": [(1200, 600, 740, 750), (1000, 500, 740, 750)], "dresser": [(900, 450, 1750, 600), (750, 400, 1750, 600)],
                 "washer": [(600, 600, 850, 600)], "shoes": [(900, 350, 1000, 600), (600, 350, 1000, 600)]}
        for kind in self.room.extra:
            if kind in self.kinds and kind in sizes:
                self.add(got, [s for w, d, h, front in sizes[kind] for s in self.spots(kind, "", w, d, h, front, cost=self._window_cost(h))])

    def _window_cost(self, top: int, much: float = 50):
        return lambda s: much if self.space.has_window(s.wall, s.at, s.at + s.w, top) else 0

    # --- rooms ---

    def _bedroom(self) -> list[Spot]:
        sp = self.space
        order = ["queen", "king", "double", "single"] if not self.chosen("bed") else [self.chosen("bed"), *(
            b for b in ("king", "queen", "double", "single") if c.MATTRESS[b] < c.MATTRESS[self.chosen("bed")])]
        if not self.chosen("bed"):
            order.remove("king")
        beds = []
        for i, b in enumerate(order):
            w, d = c.BED[b]
            sides = [(600, 450), (450, 600)] if b != "single" else [(600, 0), (0, 600)]

            def cost(s, i=i):
                off = abs(s.at + s.w / 2 - sp.span(s.wall) / 2) / sp.span(s.wall)
                return i * 12 + 2 * off + (2.5 if sp.has_window(s.wall, s.at, s.at + s.w, 1050) else 0) + (0.4 if s.wall == "N" else 0)
            for left, right in sides:
                beds += self.spots("bed", b, w, d, 550, 600, left, right, cost=cost)
        styles = [self.chosen("wardrobe")] if self.chosen("wardrobe") else ["hinged", "sliding"]
        cupboards = []
        for i, k in enumerate(styles):
            for w in ((1800, 1500, 2100, 2400) if k == "sliding" else (1800, 1500, 1200, 900)):
                base = i * 3 + abs(1800 - w) / 200
                cupboards += [s for s in self.spots("wardrobe", k, w, c.WARDROBE_DEPTH[k], 2100, c.WARDROBE_FRONT[k],
                                                    cost=lambda s, base=base: base + (0 if s.at in (0, sp.span(s.wall) - s.w) else 0.8))
                              if not sp.has_window(s.wall, s.at, s.at + s.w)]
        got = self.best([("bed", _thin(beds)), ("wardrobe", _thin(cupboards))])
        bed = next((s for s in got if s.kind == "bed"), None)
        if bed and not self.chosen("bed") and bed.style != "queen":
            self.notes.append(("smaller", "bed"))
        self.extras(got)
        if bed and "bedside" not in self.room.without:
            for at in (bed.at - 450, bed.at + bed.w):
                r = sp.rect(bed.wall, at, bed.gap, 450, 400)
                if inside(r, sp.box) and not any(hits(r, x) for x in [*sp.columns, *sp.leaves, *sp.entries, *(b for s in got if s is not bed for b in (*s.bodies, *s.zones[:1]))]):
                    t = Spot("bedside", "", bed.wall, at, bed.gap, 450, 400, 550, (r,), (), 0)
                    if sp.reachable([*got, t], SQUEEZE):
                        got.append(t)
        return got

    def _hall(self) -> list[Spot]:
        sp = self.space
        tvs, sofas = [], []
        for w in {"slab": (1500, 1200), "cabinet": (1500, 1200), "full": (2400, 2100, 1800)}[self.style("tv")]:
            _, d, top = c.TV_UNIT[self.style("tv")]
            tvs += self.spots("tv", self.style("tv"), w, d, top, 600, more={"screen": 43},
                              cost=lambda s, w=w: (1500 - w) / 200 + (3 if sp.has_window(s.wall, s.at, s.at + s.w) else 0) + abs(s.at + s.w / 2 - sp.span(s.wall) / 2) / 1500)
        if self.style("tv") == "full":
            tvs = [t for t in tvs if not sp.has_window(t.wall, t.at, t.at + t.w)] or tvs
        order = [self.chosen("sofa")] if self.chosen("sofa") else ["three", "two"]
        if self.chosen("sofa"):
            order += [s for s in ("three", "two") if s != order[0] and c.SOFA[s][0] < c.SOFA[order[0]][0]]
        for i, k in enumerate(order):
            w, d = c.SOFA[k]
            arms = [("start", [(0, d, c.CHAISE[0], c.CHAISE[1] - d)]), ("end", [(w - c.CHAISE[0], d, c.CHAISE[0], c.CHAISE[1] - d)])] if k == "l" else [("", None)]
            for side, extra in arms:
                for wall in "NSEW":
                    far = sp.deep(wall) - 4300              # a long room: bring the sofa forward so the TV is not too far
                    for gap in ([0, far] if far >= 900 else [0]):
                        sofas += self.spots("sofa", k, w, d, 850, 400, walls=wall, gap=gap, extra=extra, more={"side": side}, cost=lambda s, i=i, gap=gap: i * 4 + (0.5 if gap else 0))

        def pair(a: Spot, b: Spot) -> float | None:
            tv, sofa = (a, b) if a.kind == "tv" else (b, a)
            if {tv.kind, sofa.kind} != {"tv", "sofa"}:
                return 0.0
            if sofa.wall != OPPOSITE[tv.wall]:
                return None
            away = sp.deep(tv.wall) - sofa.gap - 450
            off = abs(tv.at + tv.w / 2 - sofa.at - sofa.w / 2)
            if away < 1500 or off > 700:
                return None
            return off / 300 + max(0, away - 3600) / 500 + max(0, 2200 - away) / 400
        got = self.best([("sofa", _thin(sofas, 10)), ("tv", _thin(tvs, 10))], pair)
        tv, sofa = (next((s for s in got if s.kind == k), None) for k in ("tv", "sofa"))
        if tv:
            away = sp.deep(tv.wall) - (sofa.gap if sofa else 0) - 450
            tv.more["screen"] = max((i for i, w in c.SCREENS.items() if w * 1.8 <= away and w <= tv.w), default=32)
        if sofa and "coffee" not in self.room.without and sofa.style != "l":
            r = sp.rect(sofa.wall, sofa.at + (sofa.w - 1000) // 2, sofa.gap + sofa.d + 400, 1000, 500)
            t = Spot("coffee", "", sofa.wall, sofa.at + (sofa.w - 1000) // 2, sofa.gap + sofa.d + 400, 1000, 500, 420, (r,), (), 0)
            clear = inside(r, sp.box) and not any(hits(r, x) for x in [*sp.columns, *sp.leaves, *sp.entries, *(b for s in got if s is not sofa for b in (*s.bodies, *s.zones))])
            if clear and sp.reachable([*got, t], WALK):
                got.append(t)
        self.extras(got)
        if "table" in self.kinds:
            self.add(got, self._tables())
        return got

    def _tables(self) -> list[Spot]:
        sp, out = self.space, []
        asked = self.chosen("table")
        order = [asked, *(t for t in ("six", "four") if c.TABLE[t][2] < c.TABLE[asked][2])] if asked else (["six", "four"] if sp.area > 13_000_000 else ["four"])
        x0, y0, x1, y1 = sp.box
        for i, k in enumerate(order):
            w, d, _ = c.TABLE[k]
            for front, tight in ((750, 0), (600, 5)):
                for wall in "SW":                          # long side east-west, or north-south
                    for at in range(0, sp.span(wall) - w + 1, 100):
                        for gap in range(front, sp.deep(wall) - d - front + 1, 100):
                            r = sp.rect(wall, at, gap, w, d)
                            z = (sp.rect(wall, at, gap - front, w, front), sp.rect(wall, at, gap + d, w, front))
                            if any(hits(r, v) for v in [*sp.columns, *sp.leaves, *sp.entries]):
                                continue
                            off = abs((r[0] + r[2] - x0 - x1) / 2) + abs((r[1] + r[3] - y0 - y1) / 2)
                            out.append(Spot("table", k, wall, at, gap, w, d, 750, (r,), z, i * 10 + tight + off / 1000))
        out.sort(key=lambda s: (round(s.cost, 4), s.wall, s.at, s.gap))
        return out

    def _dining(self) -> list[Spot]:
        got = self.best([("table", self._tables()[:200])])
        if "basin" in self.kinds:
            self.add(got, self._basins())
        return got

    def _basins(self) -> list[Spot]:
        sp, out = self.space, []
        # IS 2064 asks for 500 mm from the middle of a basin to the next wall, and 600 mm in front
        for w, d, side, front, base in ((550, 400, 225, 600, 0), (450, 300, 275, 600, 1), (450, 300, 75, 500, 5)):
            for left, right in ((side, side),):
                out += self.spots("basin", "tight" if base == 5 else "", w, d, 820, front, left, right,
                                  cost=lambda s, base=base: base + (0.6 if sp.has_window(s.wall, s.at, s.at + s.w, 1800) else 0) + self._from_door(s) / 4000)
        return out

    def _from_door(self, s: Spot) -> float:
        if not self.space.ways:
            return 0
        v = self.space.ways[0]
        x, y = self.space.point(v.wall, (v.a + v.b) // 2, 0)
        b = s.bodies[0]
        return abs((b[0] + b[2]) / 2 - x) + abs((b[1] + b[3]) / 2 - y)

    def _bathroom(self) -> list[Spot]:
        sp, k = self.space, self.style("toilet")
        wcs, showers = [], []
        w, d, h = c.TOILET[k]
        gap = c.PAN_GAP if k == "indian" else 0
        # IS 2064 asks for 410 mm from the middle of a toilet to the next wall
        for side, front, base in ((410 - w // 2, 600, 0), (410 - w // 2, 450, 3), (350 - w // 2, 450, 7)):
            wcs += self.spots("toilet", k, w, d, h, front, side, side, gap=gap, more={"tight": base > 0}, cost=lambda s, base=base: base - self._from_door(s) / 5000 + abs(s.at + s.w / 2 - sp.span(s.wall) / 2) / 9000)
        for w, d, base in ((900, 900, 0), (900, 800, .7), (800, 900, .7), (800, 800, 1.5), (750, 750, 4)):
            showers += self.spots("shower", "", w, d, 2100, 0, solid=False, leaf_cost=3, cost=lambda s, base=base: base - self._from_door(s) / 1800 + (0 if s.at in (0, sp.span(s.wall) - s.w) else 1.5))

        def pair(a: Spot, b: Spot) -> float:
            """Nobody should have to cross the wet floor of the shower to reach the toilet or the basin."""
            shower, other = (a, b) if a.kind == "shower" else (b, a)
            if shower.kind != "shower":
                return 0.0
            return (4 if self._from_door(shower) < self._from_door(other) else 0) + (1.5 if any(hits(shower.bodies[0], z) for z in other.zones) else 0)
        got = self.best([("toilet", _thin(wcs, 6)), ("shower", _thin(showers, 12)), ("basin", _thin(self._basins(), 5))], pair)
        for s in got:
            if s.kind == "toilet" and s.more.get("tight") or s.style == "tight":
                self.notes.append(("tight", s.kind))
                s.style = "" if s.style == "tight" else s.style
        self.extras(got)
        return got

    def _pooja(self) -> list[Spot]:
        side = {"E": 0, "W": .6, "N": 1, "S": 1.6}         # facing east while praying is the usual wish
        out = []
        for i, (w, d) in enumerate(((900, 450), (750, 400), (600, 350))):
            out += self.spots("altar", "", w, d, 1800, 600, cost=lambda s, i=i: i + side[s.wall] + abs(s.at + s.w / 2 - self.space.span(s.wall) / 2) / 1000 + self._window_cost(1800, 2)(s))
        return self.best([("altar", _thin(out))])

    def _parking(self) -> list[Spot]:
        sp = self.space
        gate = next((v.wall for v in sp.ways if v.gate), "S")
        out = []
        cars = [c.chosen(self.room, "car"), *[c.chosen(self.room, "car2")] * 3]
        for wall in (gate, OPPOSITE[gate], *(x for x in "NSEW" if x not in (gate, OPPOSITE[gate]))):
            wide, deep = sp.span(wall), sp.deep(wall)
            n = min(max(1, wide // 2500), self.room.spaces)
            if deep < c.CARS["hatchback"][1] or wide < c.CARS["hatchback"][0]:
                continue
            lane = wide // n
            for i in range(n):
                for style in dict.fromkeys((cars[i], "hatchback")):
                    w, d, h = c.CARS[style]
                    if w > lane or d > deep:
                        continue
                    middle, usual, spare = lane * i + (lane - w) // 2, min((deep - d) // 2, 500), deep - d
                    # in the middle of its space, or a little aside where a pillar or a door needs it
                    gaps = dict.fromkeys(g for g in (usual, spare - 650, spare - 550, 0, spare) if 0 <= g <= spare)
                    places = ((middle + a, g) for g in gaps for a in range(0, (lane - w) // 2 + 1, 25) for a in ((a, -a) if a else (0,)))
                    cars_here = [Spot("car", style, wall, at, g, w, d, h, (sp.rect(wall, at, g, w, d),), (), 0, more={"n": i, "free": min(at - lane * i, lane * (i + 1) - at - w)})
                                 for at, g in places if not any(hits(sp.rect(wall, at, g, w, d), x) for x in sp.columns)]
                    # people must still get past it to every door
                    found = next((s for r in (WALK, SQUEEZE) for s in cars_here if sp.reachable([*out, s], r)), None)
                    if found or cars_here:
                        if not found and ("car_tight", "parking") not in self.notes:
                            self.notes.append(("car_tight", "parking"))
                        out.append(found or cars_here[0])
                        break
            break
        return out if "car" in self.kinds else []

    # --- kitchen ---

    def _runs(self, wall: str) -> list[tuple[int, int]]:
        """Free stretches of wall for a counter. A counter can be built around a pillar, but not across a door."""
        sp = self.space
        k = 0 if wall in "NS" else 1
        strip = sp.rect(wall, 0, 0, sp.span(wall), c.COUNTER_DEPTH)
        cuts = sorted((r[k] - sp.box[k], r[k + 2] - sp.box[k]) for r in [*sp.leaves, *sp.entries] if hits(r, strip))
        out, at = [], 0
        for a, b in [*cuts, (sp.span(wall), sp.span(wall))]:
            if a - at >= 900:
                out.append((at, a))
            at = max(at, b)
        return out

    def _counters(self) -> list[Spot]:
        """A counter as one fitting made of one to three straight parts."""
        sp, deep = self.space, c.COUNTER_DEPTH
        found: dict[str, list[tuple[float, list[tuple[str, int, int]]]]] = {"straight": [], "l": [], "parallel": [], "u": []}
        runs = {w: self._runs(w) for w in "NSEW"}
        for w in "NSEW":
            for a, b in runs[w]:
                n = min(b - a, 3300)
                for at in {a, b - n}:
                    found["straight"].append((abs(3000 - n) / 400, [(w, at, n)]))
        ends = {"N": ("W", "E"), "S": ("W", "E"), "E": ("S", "N"), "W": ("S", "N")}
        for w in "NSEW":
            for a, b in runs[w]:
                for low, side in ((True, ends[w][0]), (False, ends[w][1])):
                    if (a if low else sp.span(w) - b) != 0:
                        continue
                    # the side run meets this one in the corner
                    near = {"N": lambda s: (sp.span(s), -1), "S": lambda s: (0, 1), "E": lambda s: (sp.span(s), -1), "W": lambda s: (0, 1)}[w](side)
                    for p, q in runs[side]:
                        reach = p if near[1] == 1 else sp.span(side) - q
                        if reach != 0 or q - p < deep + 600:
                            continue
                        n = min(b - a, 2700)
                        m = min(q - p, 2400) - deep
                        first = (w, 0 if low else sp.span(w) - n, n)
                        second = (side, deep if near[1] == 1 else sp.span(side) - deep - m, m)
                        found["l"].append((abs(4000 - n - m) / 500, [first, second]))
        for x, y in (("N", "S"), ("E", "W")):
            if sp.deep(x) >= 2 * deep + 900:
                for a, b in runs[x]:
                    for p, q in runs[y]:
                        n, m = min(b - a, 3000), min(q - p, 3000)
                        found["parallel"].append((abs(5000 - n - m) / 600, [(x, a, n), (y, p, m)]))
        for cost, (one, two) in found["l"]:
            for cost2, (other, three) in found["l"]:
                if one[0] == other[0] and two[0] == OPPOSITE[three[0]] and sp.span(one[0]) >= 2 * deep + 900 and one[1] == 0 and sp.span(one[0]) <= 3600:
                    found["u"].append((cost + cost2, [(one[0], 0, sp.span(one[0])), two, three]))
        asked = self.chosen("counter")
        order = [asked, *(k for k in ("l", "straight") if k != asked)] if asked else ["l", "straight", "parallel"]
        out = []
        for i, k in enumerate(order):
            for cost, legs in found[k]:
                bodies = tuple(sp.rect(w, a, 0, n, deep) for w, a, n in legs)
                if k == "u" and any(hits(b, v) for b in bodies for v in [*sp.leaves, *sp.entries]):
                    continue
                for front, tight in ((900, 0), (750, 4)):
                    zones = tuple(sp.rect(w, a, deep, n, front) for w, a, n in legs)
                    zones = tuple(z for z in (_clip(z, sp.box) for z in zones))
                    bad = any(min(z[2] - z[0], z[3] - z[1]) < front for z in zones)
                    if bad:
                        continue
                    lit = 0 if any(sp.has_window(w, a, a + n) for w, a, n in legs) else 1.5
                    w, a, n = legs[0]
                    out.append(Spot("counter", k, w, a, 0, n, deep, c.COUNTER_TOP, bodies, zones if k not in ("l", "u") else (), cost + i * (30 if asked else 3) + tight + lit,
                                    more={"legs": legs, "cabinets": self.style("cabinets")}))
                    break
        out.sort(key=lambda s: (round(s.cost, 4), s.wall, s.at))
        return out

    def _kitchen(self) -> list[Spot]:
        sp = self.space
        counters = self._counters()[:14]
        w, d, h = c.FRIDGE
        fridges = [s for front, base in ((700, 0), (600, 2)) for s in self.spots("fridge", "", w, d, h, front, cost=lambda s, base=base: base) if not sp.has_window(s.wall, s.at, s.at + s.w)]

        def pair(a: Spot, b: Spot) -> float:
            f, k = (a, b) if a.kind == "fridge" else (b, a)
            return min(max(q[0] - r[2], r[0] - q[2], 0) + max(q[1] - r[3], r[1] - q[3], 0) for r in f.bodies for q in k.bodies) / 700
        got = self.best([("counter", counters), ("fridge", _thin(fridges, 9))], pair)
        counter = next((s for s in got if s.kind == "counter"), None)
        if counter:
            self._sink_and_hob(counter)
        self.extras(got)
        return got

    def _sink_and_hob(self, counter: Spot) -> None:
        """The sink goes under a window when it can, the hob away from both. At least 600 mm of worktop between them."""
        sp = self.space
        spots = [(i, w, at) for i, (w, a, n) in enumerate(counter.more["legs"]) for at in range(a + 100, a + n - 700 + 1, 50)] or [
            (i, w, a) for i, (w, a, n) in enumerate(counter.more["legs"])]

        def middle(w, at):
            return sp.point(w, at + 300, 300)
        best = None
        for _i, w, at in spots:
            for _j, v, bt in spots:
                (ax, ay), (bx, by) = middle(w, at), middle(v, bt)
                apart = abs(ax - bx) + abs(ay - by)
                if apart < 600:
                    continue
                cost = (0 if sp.has_window(w, at + 100, at + 500) else 2) + (4 if sp.has_window(v, bt, bt + 600) else 0) + max(0, 1200 - apart) / 150 + apart / 4000
                cost += sum(0.8 for u, t in ((w, at), (v, bt)) if any(hits(sp.rect(u, t, 0, 600, 600), col) for col in sp.columns)) * 2
                if best is None or cost < best[0] - 1e-9:
                    best = cost, (w, at), (v, bt)
        if best is None:
            w, a, n = counter.more["legs"][0]
            counter.more |= {"sink": (w, a), "hob": None}
            self.notes.append(("left_out", "hob"))
            return
        counter.more |= {"sink": best[1], "hob": best[2]}


def _middle_of(plan: Plan, f, room: Room) -> tuple[int, int]:
    """The place a statue or swing should be near, in millimetres."""
    by = {r.id: r for r in plan.rooms}
    near = [by[i] for i in (f.between or [f.near]) if i in by]
    x, y = room.x + room.w / 2, room.y + room.h / 2
    if near:
        x, y = (sum(min(max(p, r.x if k else r.y), r.x + r.w if k else r.y + r.h) for r in near) / len(near) for k, p in ((1, x), (0, y)))
    return mm(x), mm(y)


def _away(r, p: tuple[int, int]) -> float:
    return abs((r[0] + r[2]) / 2 - p[0]) + abs((r[1] + r[3]) / 2 - p[1])


def _clip(a, b):
    return max(a[0], b[0]), max(a[1], b[1]), min(a[2], b[2]), min(a[3], b[3])


def _thin(spots: list[Spot], per: int = 7) -> list[Spot]:
    """Keep a few good places on each wall for each size, so that the search stays short."""
    count, out = {}, []
    for s in spots:
        key = s.wall, s.style, s.w, s.gap > 0
        lot = count.setdefault(key, [])
        if len(lot) < per and all(abs(s.at - a) > 60 or s.zones != z for a, z in lot):
            lot.append((s.at, s.zones))
            out.append(s)
    return out


def furnish(plan: Plan, room: Room) -> tuple[Space, list[Spot], list[tuple[str, str]]]:
    f = Furnish(plan, room)
    got, notes = f.run()
    return f.space, got, notes
