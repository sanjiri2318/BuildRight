"""The drawing as simple shapes in metres. DXF, PDF and PNG all draw this same list."""
from dataclasses import dataclass, field
from ..geometry import build, terrace, yard
from ..geometry.plot import zone
from ..interior import symbols, things
from ..interior.design import design
from ..interior.things import THINGS
from ..schemas.plan import FT, Plan

DISCLAIMER = ("Early planning help only. Not an approval drawing and not a structural design. "
              "Pillar sizes and positions are drawn, not calculated. Have a licensed engineer check before building.")
NAMES = {"hall": "Hall", "bedroom": "Bedroom", "kitchen": "Kitchen", "dining": "Dining", "bathroom": "Bathroom",
         "parking": "Parking", "pooja": "Pooja", "stair": "Stairs", "passage": "Passage", "stair_roof": "Stair room",
         "balcony": "Balcony", "dressing": "Dressing", "store": "Store", "utility": "Utility", "sitout": "Sit-out", "study": "Study", "library": "Library", "office": "Office", "gym": "Gym",
         "theatre": "Home theatre", "lounge": "Lounge", "servant": "Helper's room", "prayer": "Prayer room",
         "courtyard": "Courtyard", "shop": "Shop", "custom": "Room"}
# What each drawing shows on top of the walls
SHEETS = {"plan": ("FURNITURE", "CEILING"), "wiring": ("ELECTRICAL", "WIRE_LIGHT", "WIRE_POWER"), "pipes": ("SOIL", "WASTE", "DRAIN", "COLD", "HOT", "PLUMBING")}


def feet(v: float, half_sign: str = "½") -> str:
    """Feet and inches to the nearest half inch."""
    half = round(v / FT * 24)
    ft, rest = divmod(half, 24)
    return f"{ft}'{rest // 2}{half_sign if rest % 2 else ''}\""


def _feet(v: float) -> str:
    """For drawings: many CAD and picture fonts have no half sign."""
    return feet(v, " 1/2")


def room_name(plan: Plan, r) -> str:
    if r.label and r.label.isascii():         # the fonts in the downloads cannot draw Tamil
        return r.label
    if r.id in NAMES:
        return NAMES[r.id]
    if use := r.style.get("use"):
        same = [q for q in plan.rooms if q.style.get("use") == use]
        return NAMES[use] + (f" {same.index(r) + 1}" if len(same) > 1 else "")
    same = [q for q in plan.rooms if q.type == r.type and q.id not in NAMES and not q.style.get("use")]
    return NAMES[r.type] + (f" {same.index(r) + 1}" if len(same) > 1 else "")


def _called(f) -> str:
    if f.label.isascii() and f.label:
        return f.label
    return "Plant bed" if f.kind == "planter" else THINGS[f.kind].en if f.kind in THINGS else "Item" if f.kind == "custom" else f.kind.capitalize()


def floor_name(f: int, plan: Plan | None = None) -> str:
    return "Terrace" if plan and f == plan.floors else "Ground floor" if f == 0 else f"Floor {f}"


def levels(plan: Plan) -> range:
    """Every floor and the terrace."""
    return range(plan.floors + bool(plan.terrace))


@dataclass
class Shape:
    layer: str
    kind: str                      # rect, line, arc, ellipse, text, dim
    at: tuple                      # rect: x y w h; line/dim: x1 y1 x2 y2; arc: cx cy r start end; ellipse: cx cy rx ry; text: x y height
    text: str = ""
    fill: bool = False
    data: dict = field(default_factory=dict)


def _inside(plan: Plan, floor: int, sheets: tuple[str, ...]) -> list[Shape]:
    """Furniture, wiring or pipes from the interior design, in metres."""
    d = design(plan)
    out = []
    if d is None:
        return out
    parts = symbols.layers(plan, d, floor)
    for layer in (n for s in sheets for n in SHEETS[s]):
        for kind, *n in parts[layer]:
            if kind == "text":
                out.append(Shape(layer, "text", (n[0] / 1000, n[1] / 1000, n[2] / 1000), n[3]))
                continue
            v = [x / 1000 for x in n]
            if kind in ("rect", "dash", "fill"):
                out.append(Shape(layer, "rect", (v[0], v[1], v[2] - v[0], v[3] - v[1]), fill=kind == "fill", data={"dash": kind == "dash"}))
            else:
                out.append(Shape(layer, kind, tuple(v)))
    return out


def _terrace(plan: Plan, floor: int, d) -> list[Shape]:
    """The parapet on the terrace page, and the open steps on every page."""
    t, out = plan.terrace, []
    if not t:
        return out
    if t.outside:
        top = max(s[4] for s in t.outside.steps)
        out += [Shape("STAIRS", "rect", s[:4]) for s in t.outside.steps]
        out += [Shape("STAIRS", "line", (*r[:2], *r[3:5])) for r in t.outside.rails]
        out += [Shape("STAIRS", "line", (*a, *b)) for ps, _ in t.outside.wedges for a, b in zip(ps, [*ps[1:], ps[0]])]
        x, y, w, h, _ = max(t.outside.steps, key=lambda s: s[2] * s[3]) if floor == 0 else next(s for s in t.outside.steps if s[4] == top)
        out.append(Shape("TEXT", "text", (x + w / 2, y + h / 2, 0.14), "UP" if floor == 0 else "DOWN"))
    if floor == plan.floors:
        out += [Shape("WALLS", "rect", p, fill=True) for p in t.parapet]
        tank = next((m for m in d.plumbing.marks if m.kind == "tank"), None) if d else None
        x, y = terrace.label(plan, (tank.x, tank.y) if tank else None)
        size = min(0.26, t.w / 16)
        out += [Shape("TEXT", "text", (x, y + size * 0.7, size), "Terrace"), Shape("TEXT", "text", (x, y - size * 0.8, size * 0.85), f"{_feet(t.w)} x {_feet(t.h)}")]
    return out


def shapes(plan: Plan, floor: int, sheets: tuple[str, ...] = ("plan",)) -> list[Shape]:
    """Walls, openings and pillars, with the chosen sheets drawn on top."""
    import math
    p = plan.plot
    z = zone(p, plan.floors)
    out = [Shape("PLOT", "rect", (0, 0, p.width_m, p.depth_m)), Shape("SETBACK", "rect", (z["x"], z["y"], z["w"], z["h"]))]
    side = p.road_sides[0]
    spot = {"N": (p.width_m / 2, p.depth_m + 0.35), "S": (p.width_m / 2, -0.6), "E": (p.width_m + 0.9, p.depth_m / 2),
            "W": (-0.9, p.depth_m / 2)}[side]
    out.append(Shape("TEXT", "text", (*spot, 0.28), f"ROAD {p.road_width_m:.2f} m"))
    if plan.terrace and floor == plan.floors:       # under everything that stands on it
        t = plan.terrace
        out.append(Shape("STAIRS", "rect", (t.x, t.y, t.w, t.h)))
    for k in plan.decks or []:
        if k.floor == floor:
            out.append(Shape("STAIRS", "rect", (k.x, k.y, k.w, k.h)))
            out += [Shape("TEXT", "text", (k.x + k.w / 2, k.y + k.h / 2 + dy, size), words, data={"up": k.h > 1.6 * k.w}) for dy, size, words in
                    ((0.12, 0.2, "Open terrace" if k.door else "Roof"), (-0.2, 0.17, f"{_feet(k.w)} x {_feet(k.h)}")) if min(k.w, k.h) >= 1]
    rooms = {r.id: r for r in plan.rooms}
    openings = [o for o in [*plan.doors, *plan.windows] if rooms[o.room].floor == floor]
    holes = [build.opening_rect(plan, o) for o in openings]
    for w in plan.walls:
        if w.floor == floor:
            out += [Shape("RAILS" if w.rail else "WALLS", "rect", piece, fill=not w.rail) for piece in _cut(w, holes)]
    for c in plan.columns:
        if c.top_floor >= floor:
            out.append(Shape("PILLARS", "rect", (c.x, c.y, c.w, c.h), fill=True, data={"id": c.id}))
    for o, (x, y, w, h) in zip(openings, holes, strict=True):
        if o in plan.windows:
            along_x = w > h
            for t in (0, 1 / 3, 2 / 3, 1):
                out.append(Shape("WINDOWS", "line", (x, y + h * t, x + w, y + h * t) if along_x else (x + w * t, y, x + w * t, y + h)))
        elif o.kind == "glass":                 # two sliding panels
            for t, a, b in ((0.35, 0, 0.55), (0.65, 0.45, 1)):
                out.append(Shape("WINDOWS", "line", (x + w * a, y + h * t, x + w * b, y + h * t) if w > h else (x + w * t, y + h * a, x + w * t, y + h * b)))
        elif o.kind == "door":
            s = build.swing(plan, o)
            hx, hy = s["hinge"]
            out.append(Shape("DOORS", "line", (hx, hy, *s["open"])))
            a = math.degrees(math.atan2(s["closed"][1] - hy, s["closed"][0] - hx))
            b = math.degrees(math.atan2(s["open"][1] - hy, s["open"][0] - hx))
            if (b - a) % 360 > 180:
                a, b = b, a
            out.append(Shape("DOORS", "arc", (hx, hy, o.width, a % 360, b % 360)))
    if floor == 0:
        out += [Shape("GARDEN", "ellipse", (q["x"], q["y"], q["r"], q["r"])) for q in yard.plants(plan)]
    for f in plan.features:
        if not f.inside and f.w and floor == (f.floor if f.roof else 0):
            out += [Shape("GARDEN", k, (n[0], n[1], n[2] - n[0], n[3] - n[1]) if k == "rect" else tuple(n)) for k, *n in yard.art(f)]
            if not f.within:
                out.append(Shape("TEXT", "text", (f.x + f.w / 2, f.y - 0.16, 0.17), _called(f)))
    out += _inside(plan, floor, sheets)
    d = design(plan)
    if "plan" in sheets:                      # a block says nothing without its name
        out += [Shape("TEXT", "text", (f.x + f.w / 2, f.y + f.h / 2 - 0.05, max(0.09, min(0.14, f.w * 1.5 / len(_called(f))))), _called(f))
                for f in plan.features if things.named(f) and f.floor == floor]
    for f in plan.features:
        if f.kind == "lift" and f.w and floor < plan.floors:                      # the shaft goes through every floor
            a, b = f.x + f.w, f.y + f.h
            out += [Shape("FURNITURE", "rect", (f.x, f.y, f.w, f.h)), Shape("FURNITURE", "line", (f.x, f.y, a, b)), Shape("FURNITURE", "line", (f.x, b, a, f.y)),
                    Shape("TEXT", "text", (f.x + f.w / 2, f.y + 0.1, 0.17), _called(f))]
    out += _terrace(plan, floor, d)
    for r in plan.rooms:
        if r.floor != floor:
            continue
        out.append(Shape("ROOMS", "rect", (r.x, r.y, r.w, r.h), data={"id": r.id}))
        name = room_name(plan, r)
        size_text = f"{_feet(r.w)} x {_feet(r.h)}"
        size = min(0.2, r.w * 0.9 / max(len(name) * 0.62, len(size_text) * 0.5))
        if "plan" not in sheets:                # the wiring and pipe sheets need the space for their symbols
            out.append(Shape("TEXT", "text", (*(v / 1000 for v in d.labels2[r.id]), size * 0.8), name))
            continue
        cx, cy = (v / 1000 for v in d.labels[r.id])
        out.append(Shape("TEXT", "text", (cx, cy + size * 0.7, size), name))
        out.append(Shape("TEXT", "text", (cx, cy - size * 0.8, size * 0.85), size_text))
    walls = [w for w in plan.walls if w.floor == min(floor, plan.floors - 1)]
    if walls:
        x0, y0 = min(w.x for w in walls), min(w.y for w in walls)
        x1, y1 = max(w.x + w.w for w in walls), max(w.y + w.h for w in walls)
        out += [Shape("DIMENSIONS", "dim", (x0, y0, x1, y0), _feet(x1 - x0), data={"off": -(y0 + 1.1)}),
                Shape("DIMENSIONS", "dim", (x0, y0, x0, y1), _feet(y1 - y0), data={"off": x0 + 1.1})]
    out += [Shape("DIMENSIONS", "dim", (0, 0, p.width_m, 0), _feet(p.width_m), data={"off": -1.9}),
            Shape("DIMENSIONS", "dim", (0, 0, 0, p.depth_m), _feet(p.depth_m), data={"off": 1.9})]
    return out


def _cut(w, holes) -> list[tuple[float, float, float, float]]:
    """A wall with its openings taken out."""
    along = w.along == "x"
    a, b = (w.x, w.x + w.w) if along else (w.y, w.y + w.h)
    cuts = sorted((h[0], h[0] + h[2]) if along else (h[1], h[1] + h[3]) for h in holes
                  if h[0] < w.x + w.w - 1e-6 and h[0] + h[2] > w.x + 1e-6 and h[1] < w.y + w.h - 1e-6 and h[1] + h[3] > w.y + 1e-6)
    out = []
    for lo, hi in [*cuts, (b, b)]:
        if lo - a > 1e-6:
            out.append((a, w.y, lo - a, w.h) if along else (w.x, a, w.w, lo - a))
        a = hi
    return out
