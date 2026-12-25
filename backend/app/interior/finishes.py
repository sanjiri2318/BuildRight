"""Paint, tiles, wall designs and outside finishes. The colour sets are BuildRight's own suggestions."""
from ..schemas.plan import Finish, Plan, Room

# name -> outside walls, second colour, edges, inside walls, one wall in a room, and what covers the strip by the front door
PAINTS: dict[str, tuple[str, str, str, str, str, str]] = {
    "ivory": ("#f4f1ea", "#8a5a34", "#454b4e", "#fbf7ee", "#d9c3a5", "wood"),
    "sandal": ("#f1e0bf", "#a4552f", "#5b3a29", "#f8f0e0", "#d2a06d", "brick"),
    "chettinad": ("#fbf0d2", "#8c2f2a", "#2f5d50", "#fdf6e4", "#e0b36b", "wood"),
    "terracotta": ("#f3d9c1", "#b1543a", "#7a3b2a", "#faeee4", "#dd9f7f", "brick"),
    "mustard": ("#f6ead0", "#c98f1f", "#5a4632", "#fbf5e6", "#e6c271", "stone"),
    "leaf": ("#f2efdf", "#64774a", "#3d4832", "#f6f6ec", "#a9b78f", "stone"),
    "mint": ("#e4f0e7", "#3f7f74", "#fbfcf8", "#f3f9f5", "#a7cfc1", "tiles"),
    "sky": ("#e2edf3", "#4a7f9b", "#fbfdfe", "#f3f8fa", "#a6c8d8", "tiles"),
    "navy": ("#f5f4ef", "#2f4a63", "#b98f4f", "#f5f6f5", "#7f9cb2", "wood"),
    "graphite": ("#e4e5e3", "#474d51", "#d08a3c", "#f4f4f2", "#a3abae", "stone"),
    "rose": ("#f5e5df", "#a35c64", "#6a3c42", "#fbf3f0", "#dcaeab", "ribs"),
    "lavender": ("#ece7f1", "#6d5a8a", "#f9f7fb", "#f7f4fa", "#c2b3d7", "ribs"),
}
# Choices for the whole house, the usual one first
HOUSE: dict[str, tuple[str, ...]] = {
    "cladding": ("wood", "brick", "stone", "tiles", "ribs", "none"),
    "railing": ("glass", "steel", "jali", "wall"),
    "terrace": ("cool", "terracotta", "athangudi", "stone"),
    "drive": ("paver", "stone", "checks", "concrete"),
}
COLOURS = ("outer", "second", "trim", "inside", "accent")
TILE_SIZE = {"vitrified": (600, 600), "marble": (600, 1200), "granite": (600, 600), "wood": (200, 1200), "terracotta": (300, 300), "athangudi": (250, 250),
             "checks": (300, 300), "stone": (550, 550), "antiskid": (300, 300), "paver": (200, 200)}
WALL_TILE_SIZE = {"white": (300, 600), "marble": (300, 600), "subway": (200, 100), "mosaic": (300, 300), "athangudi": (200, 200), "slate": (300, 600)}


def painted(name: str) -> dict:
    outer, second, trim, inside, accent, cladding = PAINTS[name]
    return {"paint": name, "outer": outer, "second": second, "trim": trim, "inside": inside, "accent": accent, "cladding": cladding}


def finish(plan: Plan) -> Finish:
    return plan.finish or Finish(**painted("ivory"), **{k: v[0] for k, v in HOUSE.items() if k != "cladding"})


def feature_wall(room: Room, sp, spots) -> str:
    """The wall that carries the design: behind the TV, the bed or the pooja shelf, or else the longest clear one."""
    for kind in ("tv", "bed", "altar"):
        s = next((s for s in spots if s.kind == kind), None)
        if s:
            return s.wall
    return min("NSEW", key=lambda w: (sum(v.b - v.a for v in sp.ways if v.wall == w) + sum(b - a for q, a, b, *_ in sp.windows if q == w) - sp.span(w), w))


def wall_area(sp, plan: Plan, wall: str, low: int, high: int) -> float:
    """Square metres of one wall between two heights, without its doors and windows."""
    heights = {d.id: round(d.height * 1000) for d in plan.doors}
    holes = [(v.b - v.a, 0, heights.get(v.id, high)) for v in sp.ways if v.wall == wall] + [(b - a, sill, head) for w, a, b, sill, head in sp.windows if w == wall]
    return (sp.span(wall) * (high - low) - sum(n * max(0, min(b, high) - max(a, low)) for n, a, b in holes)) / 1e6
