"""The ground round the house: what the user wants there, where it stands, and the green between it.

Everything stays inside the plot, clear of the house, the steps, the drive and the path to the front door.
Lengths are metres.
"""
import math
from ..interior.things import CUSTOM, CUSTOM_H, CUSTOM_SIZES, GROUND, LID, THINGS
from ..interior.things import ROOF as ON_ROOF
from ..schemas.plan import Feature, Plan
from . import metrics

# kind -> sizes to try (along the road, away from it), and the height
SIZES: dict[str, tuple[tuple[tuple[float, float], ...], float]] = {
    "pond": (((3.4, 2.6), (2.8, 2.2), (2.2, 1.8), (1.6, 1.4), (1.2, 0.9)), 0.35),
    "pool": (((7.0, 3.2), (6.0, 2.8), (5.0, 2.4), (4.0, 2.0)), 0.1),
    "fountain": (((2.2, 2.2), (1.7, 1.7), (1.2, 1.2)), 1.5),
    "swing": (((2.3, 1.4), (1.9, 1.2), (1.6, 1.0)), 2.1),
    "statue": (((1.1, 1.1), (0.8, 0.8)), 1.7),
    "gazebo": (((3.2, 3.2), (2.6, 2.6), (2.1, 2.1)), 2.7),
    "bench": (((1.6, 0.6), (1.2, 0.5)), 0.85),
    "well": (((1.7, 1.7), (1.3, 1.3)), 2.0),
    "tulsi": (((1.0, 1.0), (0.7, 0.7)), 1.3),
    "tree": (((1.6, 1.6), (1.0, 1.0)), 4.5),
    "slide": (((3.0, 1.4), (2.4, 1.1)), 1.8),
    "lamp": (((0.4, 0.4),), 2.4),
    "planter": (((3.0, 0.8), (2.2, 0.7), (1.5, 0.6)), 0.95),
}
ROOF = ("fountain", "pond", "swing", "statue", "gazebo", "bench", "tulsi", "slide", "lamp", "planter")      # what can stand on the terrace
SIZES |= {k: (tuple((w / 1000, d / 1000) for w, d in t.sizes), t.h / 1000) for k, t in THINGS.items() if k in GROUND | ON_ROOF}
SIZES[CUSTOM] = (tuple((w / 1000, d / 1000) for w, d in CUSTOM_SIZES), CUSTOM_H / 1000)
SIZES["skylight"] = (((2.0, 2.0), (1.5, 1.5), (1.1, 1.1), (0.8, 0.8)), 0.7)
ROOF = (*ROOF, *sorted(ON_ROOF), CUSTOM, "skylight")
CLEAR, EDGE, STEP = 0.3, 0.3, 0.15
BACK = {"solar", "watertank", "borewell", "sump", "septic", "shed", "cowshed", "coop", "doghouse", "generator", "clothesline", "compost", "dustbin", "greenhouse", "treehouse", "badminton", "cricket",
        "basketball", "tennis", "barbecue", "scarecrow", "windmill", "sauna", "grinder"}            # stand behind the house when the user does not say where
GATE = {"camera", "mailbox", "arch", "evcharger", "flagpole", "bikes", "cycles", "kolam"}            # near the road
Box = tuple[float, float, float, float]                       # x0, y0, x1, y1


def _apart(a: Box, b: Box) -> float:
    return math.hypot(max(a[0] - b[2], b[0] - a[2], 0), max(a[1] - b[3], b[1] - a[3], 0))


def ways(plan: Plan) -> list[Box]:
    """The path to the front door and the drive to the car, from the house to the road."""
    from . import build
    road, w, d = plan.plot.road_sides[0], plan.plot.width_m, plan.plot.depth_m
    out = []
    for o in plan.doors:
        r = next((r for r in plan.rooms if r.id == o.room), None)
        if r is None or r.floor or o.to or o.wall != road or o.kind not in ("door", "gate", "open"):
            continue
        a, b = build.interval(r, o)
        face, more = build.face(r, road), 0.15
        out.append({"S": (a - more, 0, b + more, face), "N": (a - more, face, b + more, d), "W": (0, a - more, face, b + more), "E": (face, a - more, w, b + more)}[road])
    return out


def _taken(plan: Plan) -> list[Box]:
    out = []
    if box := metrics.footprint(plan, 0):
        out.append((box[0], box[1], box[0] + box[2], box[1] + box[3]))
    if plan.terrace and (s := plan.terrace.outside):
        out.append((s.x, s.y, s.x + s.w, s.y + s.h))
        if s.steps:
            x, y, a, b, _ = s.steps[0]                        # floor to stand on before the first step
            out.append((x - 0.9, y, x + a + 0.9, y + b) if s.w > s.h else (x, y - 0.9, x + a, y + b + 0.9))
    return out + ways(plan)


def _seen(plan: Plan, b: Box) -> tuple[float, float]:
    """The middle of a box as a person at the road sees it: 0 left to 1 right, and metres in from the road."""
    w, d = plan.plot.width_m, plan.plot.depth_m
    x, y = (b[0] + b[2]) / 2, (b[1] + b[3]) / 2
    return {"S": (x / w, y), "N": (1 - x / w, d - y), "W": (1 - y / d, x), "E": (y / d, w - x)}[plan.plot.road_sides[0]]


def sizes_of(f: Feature) -> tuple[tuple[tuple[float, float], ...], float]:
    """Sizes to try and the height. A size the user gave is the only one."""
    sizes, tall = SIZES.get(f.kind, SIZES["statue"])
    if f.size:
        w, d, h = f.size
        w, d = w or d, d or w
        return ((w, d),) if w else sizes, h or tall
    return sizes, tall


def place(plan: Plan) -> None:
    """Find a place for everything in the garden. What does not fit gets no size."""
    outside = [f for f in plan.features if not f.inside]
    taken = _taken(plan) if plan.rooms and plan.walls else None
    done: dict[str, Box] = {}
    high = {f.id for f in outside if f.roof}
    holds = {f.id: f.within or f.id for f in outside}             # behind a statue in a pond is behind the pond
    # what others refer to comes first, and what stands in something else comes last
    for f in sorted(outside, key=lambda f: (bool(f.within), bool(f.behind), -sizes_of(f)[0][0][0])):
        f.w = f.h = 0
        if taken is None:
            continue
        sizes, f.tall = sizes_of(f)
        if f.within in done:
            x0, y0, x1, y1 = done[f.within]
            n = round(min(0.9, 0.42 * min(x1 - x0, y1 - y0)), 2)
            f.x, f.y, f.w, f.h = round((x0 + x1 - n) / 2, 3), round((y0 + y1 - n) / 2, 3), n, n
            continue
        if f.roof:
            box = next((b for w, d in sizes if (b := _on_roof(plan, f, w, d, done))), None)
            if box:
                done[f.id], f.floor = box, plan.floors
                f.x, f.y, f.w, f.h = (round(v, 3) for v in (box[0], box[1], box[2] - box[0], box[3] - box[1]))
            continue
        box = next((b for w, d in sizes if (b := _spot(plan, f, w, d, [*taken, *(b for i, b in done.items() if i not in high)], done, holds))), None)
        if box:
            done[f.id] = box
            f.x, f.y, f.w, f.h = (round(v, 3) for v in (box[0], box[1], box[2] - box[0], box[3] - box[1]))


def towers(plan: Plan) -> list[tuple[float, float, float, float, int]]:
    """A pooja room built like a temple has a small tower on its roof, where there is open roof above it: x, y, w, h and the floor it stands on."""
    from . import terrace
    out = []
    for r in plan.rooms:
        if r.type != "pooja" or r.style.get("look") != "temple" or not plan.terrace:
            continue
        n = r.floor + 1
        a = round(min(1.9, r.w + 0.1, r.h + 0.1), 2)
        x, y = round(r.x + (r.w - a) / 2, 3), round(r.y + (r.h - a) / 2, 3)
        busy = [(b[0] / 1000 - 0.3, b[1] / 1000 - 0.3, b[2] / 1000 + 0.3, b[3] / 1000 + 0.3) for b in [terrace._box(plan, n)] if b]
        busy += [(k.x, k.y, k.x + k.w, k.y + k.h) for k in plan.decks or [] if k.door and k.floor == n]
        if n == plan.floors and (s := plan.terrace.outside):
            t, (p, q) = plan.terrace, s.arrive
            busy.append({"W": (t.x, p, t.x + 1.4, q), "E": (t.x + t.w - 1.4, p, t.x + t.w, q), "S": (p, t.y, q, t.y + 1.4), "N": (p, t.y + t.h - 1.4, q, t.y + t.h)}[s.wall])
        if a >= 0.9 and all(_apart((x, y, x + a, y + a), b) > 0 for b in busy):
            out.append((x, y, a, a, n))
    return out


def _on_roof(plan: Plan, f: Feature, w: float, d: float, done: dict[str, Box]) -> Box | None:
    """A place on the open terrace: clear of the stair room and its door, of where the outside steps arrive, and of the water tank."""
    t = plan.terrace
    if t is None or t.stairs == "none":
        return None
    e = 0.45                                  # the wall round the edge, and a hand of space
    head = [r for r in plan.rooms if r.id == "stair_roof"]
    taken = [(r.x - 1.2, r.y - 1.2, r.x + r.w + 1.2, r.y + r.h + 1.2) for r in head] + [b for i, b in done.items() if any(q.id == i and q.roof for q in plan.features)]
    taken += [(r.x - 0.5, r.y - 0.5, r.x + r.w + 0.5, r.y + r.h + 0.5) for r in plan.rooms if r.style.get("use") == "courtyard"]      # open to the sky
    taken += [(x, y, x + a, y + b) for x, y, a, b, n in towers(plan) if n == plan.floors]
    if s := t.outside:
        a, b = s.arrive
        taken.append({"W": (t.x, a, t.x + 1.4, b), "E": (t.x + t.w - 1.4, a, t.x + t.w, b), "S": (a, t.y, b, t.y + 1.4), "N": (a, t.y + t.h - 1.4, b, t.y + t.h)}[s.wall])
    if not head:                              # the tank stands over a bathroom, or over another small room
        top = [r for r in plan.rooms if r.floor == plan.floors - 1]
        baths = [r for kind in ("bathroom", "kitchen") for r in top if r.type == kind]
        taken += [(r.x + r.w / 2 - 0.8, r.y + r.h / 2 - 0.8, r.x + r.w / 2 + 0.8, r.y + r.h / 2 + 0.8) for r in baths]
    side_on, best = plan.plot.road_sides[0] in "EW", None
    at = done.get(f.behind or f.near or "")
    under = next((r for r in plan.rooms if r.id == f.near and r.floor == plan.floors - 1), None) if f.kind == "skylight" else None
    if f.kind == "skylight" and under is None:            # over the room most people walk through
        if f.near and not any(r.id == f.near for r in plan.rooms):
            return None
        under = next((r for kind in ("hall", "passage", "dining", "bedroom") for r in sorted(plan.rooms, key=lambda r: -r.w * r.h)
                      if r.floor == plan.floors - 1 and r.type == kind and not r.style.get("use") and min(r.w, r.h) >= w), None)
    for a, b in ((w, d), (d, w)) if w != d else ((w, d),):
        nx, ny = int((t.w - a - 2 * e) / STEP), int((t.h - b - 2 * e) / STEP)
        for i in range(nx + 1 if t.w > a + 2 * e else 0):
            for j in range(ny + 1 if t.h > b + 2 * e else 0):
                x, y = t.x + e + i * STEP, t.y + e + j * STEP
                box = (x, y, x + a, y + b)
                if min((_apart(box, q) for q in taken), default=9) < CLEAR:
                    continue
                if under and not (under.x <= x and under.y <= y and x + a <= under.x + under.w and y + b <= under.y + under.h):
                    continue
                u, v = (x + a / 2 - t.x) / t.w, (y + b / 2 - t.y) / t.h
                u, v = {"S": (u, v), "N": (1 - u, 1 - v), "W": (1 - v, u), "E": (v, 1 - u)}[plan.plot.road_sides[0]]      # 0 left to 1 right, 0 front to 1 back
                cost = 0 if ((a, b) == (w, d)) != side_on or w == d else 0.2
                if under:
                    cost += math.hypot(x + a / 2 - under.x - under.w / 2, y + b / 2 - under.y - under.h / 2)
                elif at:
                    cost += _apart(box, at)
                elif f.kind in BACK:                                              # out of the way, at the back
                    cost += 4 * min(1 - v, 0.6 + u, 1.6 - u) + 0.5 * (1 - v)
                elif f.kind in ("planter", "bench", "lamp"):                      # along the edge
                    cost += 6 * min(u, 1 - u, v, 1 - v)
                else:
                    cost += {"left": u, "right": 1 - u, "back": 1 - v, "front": v}.get(f.side or "", abs(u - 0.5) + abs(v - 0.4)) * 4
                if best is None or cost < best[0] - 1e-9:
                    best = cost, box
    return best and best[1]


def _spot(plan: Plan, f: Feature, w: float, d: float, taken: list[Box], done: dict[str, Box], holds: dict[str, str]) -> Box | None:
    pw, pd = plan.plot.width_m, plan.plot.depth_m
    side_on = plan.plot.road_sides[0] in "EW"
    house = _taken(plan)[0]
    doors, near = ways(plan), None
    if f.near:
        r = next((r for r in plan.rooms if r.id == f.near), None)
        near = done.get(holds.get(f.near, "")) or (r and (r.x, r.y, r.x + r.w, r.y + r.h))
    ahead = done.get(holds.get(f.behind, ""))
    follows = any(q.behind and holds.get(q.behind) == f.id for q in plan.features if not q.inside and not q.roof)
    middle, front = _seen(plan, house)
    depth = (house[2] - house[0]) if side_on else (house[3] - house[1])
    best = None
    for a, b in ((w, d), (d, w)) if w != d else ((w, d),):
        turn = 0 if (a, b) == ((d, w) if side_on else (w, d)) else 0.6           # the long side faces the road
        for i in range(int((pw - a - 2 * EDGE) / STEP) + 1 if pw > a + 2 * EDGE else 0):
            for j in range(int((pd - b - 2 * EDGE) / STEP) + 1 if pd > b + 2 * EDGE else 0):
                x, y = EDGE + i * STEP, EDGE + j * STEP
                box = (x, y, x + a, y + b)
                gap = min(_apart(box, t) for t in taken)
                if gap < CLEAR:
                    continue
                u, v = _seen(plan, box)
                cost = turn + max(0, 0.9 - gap) * 0.5
                if ahead:
                    p, q = _seen(plan, ahead)
                    cost += abs(u - p) * 12 + (abs(v - q - 2.6) * 0.5 if v > q + 0.6 else 14 + (q - v))
                elif f.side == "left" or f.side == "right":
                    cost += 10 * max(0, u - 0.3 if f.side == "left" else 0.7 - u) + abs(v - front) * 0.05
                elif f.side == "back":
                    cost += max(0, front + depth / 2 - v) * 2
                elif near:
                    cost += _apart(box, near) * 1.5
                elif f.kind in BACK and f.side != "front":            # behind the house, or else beside it
                    cost += max(0, front + depth / 2 - v) * 0.8
                elif f.kind in GATE:
                    cost += v * 1.2
                else:                          # in front, where people come in
                    cost += max(0, v - front + depth / 2) * 1.5 + abs(u - middle) * 3
                    cost += 0.35 * min((_apart(box, t) for t in doors), default=0)
                if follows and not ahead and v < front - depth / 2:          # room for what stands behind it, before the house begins
                    cost += 4 * max(0, v + (a if side_on else b) / 2 + 2.6 - front + depth / 2)
                if best is None or cost < best[0] - 1e-9:
                    best = cost, box
    return best and best[1]


def art(f: Feature) -> list[tuple]:
    """How it looks from above, as simple shapes in metres: rect and line x0 y0 x1 y1, ellipse cx cy rx ry."""
    x0, y0, x1, y1 = f.x, f.y, f.x + f.w, f.y + f.h
    cx, cy, a, b = (x0 + x1) / 2, (y0 + y1) / 2, f.w / 2, f.h / 2
    if f.kind in ("pond", "fountain", "well"):
        rings = {"pond": (1, 0.86), "fountain": (1, 0.8, 0.4, 0.12), "well": (1, 0.72)}[f.kind]
        out = [("ellipse", cx, cy, a * k, b * k) for k in rings]
        return out + ([("line", cx - a * 0.5, cy - b * 0.55, cx - a * 0.2, cy - b * 0.55), ("line", cx + a * 0.3, cy + b * 0.5, cx + a * 0.6, cy + b * 0.5)] if f.kind == "pond" else [])
    if f.kind == "tree":
        return [("ellipse", cx, cy, a, b), ("ellipse", cx, cy, a * 0.55, b * 0.55), ("ellipse", cx, cy, 0.12, 0.12)]
    if f.kind == "statue":
        return [("rect", x0, y0, x1, y1), ("ellipse", cx, cy, a * 0.6, b * 0.6), ("ellipse", cx, cy, a * 0.25, b * 0.25)]
    out = [("rect", x0, y0, x1, y1)]
    if f.kind in THINGS or f.kind in (CUSTOM, "skylight"):
        return out + _marks(f, x0, y0, x1, y1, cx, cy, a, b)
    if f.kind == "planter":
        n = max(2, round(max(f.w, f.h) / 0.6))
        return out + [("ellipse", x0 + f.w * (k + 0.5) / n if f.w > f.h else cx, cy if f.w > f.h else y0 + f.h * (k + 0.5) / n, min(a, b) * 0.7, min(a, b) * 0.7) for k in range(n)]
    if f.kind == "swing":
        wide = f.w > f.h
        out += [("line", cx, y0, cx, y1)] if not wide else [("line", x0, cy, x1, cy)]
        out += [("rect", cx - (a * 0.62 if wide else a * 0.35), cy - (b * 0.35 if wide else b * 0.62), cx + (a * 0.62 if wide else a * 0.35), cy + (b * 0.35 if wide else b * 0.62))]
    elif f.kind == "pool":
        out += [("rect", x0 + 0.25, y0 + 0.25, x1 - 0.25, y1 - 0.25)]
    elif f.kind == "gazebo":
        out += [("line", x0, y0, x1, y1), ("line", x0, y1, x1, y0)]
    elif f.kind == "tulsi":
        out += [("rect", x0 + a * 0.4, y0 + b * 0.4, x1 - a * 0.4, y1 - b * 0.4), ("ellipse", cx, cy, a * 0.35, b * 0.35)]
    elif f.kind == "bench":
        out += [("line", x0, cy, x1, cy)] if f.w > f.h else [("line", cx, y0, cx, y1)]
    elif f.kind == "slide":
        out += [("line", x0 + f.w * k, y0, x0 + f.w * k, y1) for k in (0.15, 0.3)] if f.w > f.h else [("line", x0, y0 + f.h * k, x1, y0 + f.h * k) for k in (0.15, 0.3)]
    return out


ROUND = {"firepit", "trampoline", "umbrella", "watertank", "flagpole", "telescope", "birdbath", "windmill", "kolam", "christmastree", "camera", "oillamp", "dustbin", "helipad", "jacuzzi", "floorlamp"}
ROOFED = {"shed", "cowshed", "coop", "doghouse", "hut", "tent", "treehouse", "greenhouse", "party", "sauna", "skylight", "bikes", "cycles"}


def _marks(f: Feature, x0, y0, x1, y1, cx, cy, a, b) -> list[tuple]:
    """What is drawn inside the outline of a thing: rings, a roof with its ridge, the rows of panels or the lines of a court."""
    wide = f.w >= f.h
    if f.kind in ROUND:
        return [("ellipse", cx, cy, a * k, b * k) for k in (0.96, 0.6)]
    if f.kind in ROOFED:
        return [("line", x0, y0, x1, y1), ("line", x0, y1, x1, y0)]
    if f.kind == "solar":
        n = max(1, round(max(f.w, f.h) / 1.05))
        return [("line", x0 + f.w * k / n, y0, x0 + f.w * k / n, y1) if wide else ("line", x0, y0 + f.h * k / n, x1, y0 + f.h * k / n) for k in range(1, n)] + [
            ("line", x0, cy, x1, cy) if wide else ("line", cx, y0, cx, y1)]
    if f.kind in ("badminton", "tennis", "cricket"):
        net = [("line", cx, y0, cx, y1)] if wide else [("line", x0, cy, x1, cy)]
        return net + [("rect", x0 + f.w * 0.07, y0 + f.h * 0.07, x1 - f.w * 0.07, y1 - f.h * 0.07)]
    if f.kind == "basketball":
        return [("ellipse", cx, cy, min(a, b) * 0.45, min(a, b) * 0.45), ("rect", cx - min(a, 0.9), y1 - min(f.h, 2.4), cx + min(a, 0.9), y1)]
    if f.kind in LID:
        return [("rect", cx - 0.3, cy - 0.3, cx + 0.3, cy + 0.3)]
    return [("rect", x0 + f.w * 0.14, y0 + f.h * 0.14, x1 - f.w * 0.14, y1 - f.h * 0.14)]


def plants(plan: Plan) -> list[dict]:
    """Shrubs along the compound wall, trees in the corners and stepping stones, for a house with a garden. For looks only."""
    if not plan.garden or not plan.walls:
        return []
    w, d = plan.plot.width_m, plan.plot.depth_m
    taken = _taken(plan) + [(f.x, f.y, f.x + f.w, f.y + f.h) for f in plan.features if not f.inside and not f.roof and f.w]
    out: list[dict] = []

    def free(x: float, y: float, r: float) -> bool:
        box = (x - r, y - r, x + r, y + r)
        return box[0] >= 0.12 and box[1] >= 0.12 and box[2] <= w - 0.12 and box[3] <= d - 0.12 and all(_apart(box, t) > 0.12 for t in taken) and all(
            math.hypot(x - p["x"], y - p["y"]) > 0.75 * (r + p["r"]) for p in out)

    def add(kind: str, x: float, y: float, r: float) -> None:
        if free(x, y, r):
            out.append({"kind": kind, "x": round(x, 2), "y": round(y, 2), "r": round(r, 2)})
    for x, y in ((1.3, 1.3), (w - 1.3, d - 1.3), (1.3, d - 1.3), (w - 1.3, 1.3), (1.2, d / 2), (w - 1.2, d / 2), (w / 2, d - 1.2)):
        add("tree", x, y, 0.75)
    n = 0
    for along, across in ((w, "x"), (d, "y")):
        for k in range(1, int(along / 0.7)):
            n += 1
            at, r = 0.7 * k, 0.27 + 0.06 * math.sin(n * 2.3)
            for far in (0.42, (d if across == "x" else w) - 0.42):
                add("flower" if (n + (far > 1)) % 4 == 0 else "shrub", *((at, far) if across == "x" else (far, at)), r)
    box = metrics.footprint(plan, 0)
    for k in range(1, int(box[2] / 0.6)):                       # a bed at the foot of the house, front and back
        for y in (box[1] - 0.45, box[1] + box[3] + 0.45):
            add("flower" if k % 3 == 0 else "shrub", box[0] + 0.6 * k, y, 0.24)
    for k in range(1, int(box[3] / 0.6)):
        for x in (box[0] - 0.45, box[0] + box[2] + 0.45):
            add("flower" if k % 3 == 1 else "shrub", x, box[1] + 0.6 * k, 0.24)
    return out


__all__ = ["SIZES", "art", "place", "plants", "ways"]
