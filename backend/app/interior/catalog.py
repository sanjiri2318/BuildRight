"""Sizes, choices and drawings of the things that go into a room. Sources are in docs/interior_sources.md."""
from .things import CUSTOM, CUSTOM_H, CUSTOM_SIZES, INSIDE, THINGS

# Choices the user can make: part -> (room types it belongs to, choices, usual choice first)
STYLES: dict[str, tuple[tuple[str, ...], tuple[str, ...]]] = {
    "bed": (("bedroom",), ("queen", "king", "double", "single")),
    "wardrobe": (("bedroom",), ("hinged", "sliding", "open")),
    "toilet": (("bathroom",), ("western", "indian")),
    "counter": (("kitchen",), ("l", "straight", "parallel", "u")),
    "cabinets": (("kitchen",), ("closed", "open")),
    "tv": (("hall",), ("slab", "cabinet", "full")),
    "sofa": (("hall",), ("three", "two", "l")),
    "table": (("dining",), ("four", "six", "eight")),
    "ceiling": (("hall", "bedroom", "kitchen", "dining", "bathroom", "pooja", "passage"), ("plain", "border", "full")),
    "lights": (("hall", "bedroom", "kitchen", "dining", "pooja", "passage"), ("full", "simple")),
    "floor": (("hall", "bedroom", "kitchen", "dining", "bathroom", "pooja", "passage", "parking"),
              ("vitrified", "marble", "granite", "wood", "terracotta", "athangudi", "checks", "stone", "antiskid", "paver")),
    "feature": (("hall", "bedroom", "dining", "pooja", "passage"), ("none", "paint", "panels", "brick", "stone", "leaves", "stripes", "geometry")),
    "walltiles": (("bathroom", "kitchen"), ("white", "marble", "subway", "mosaic", "athangudi", "slate")),
    "windows": (("hall", "bedroom", "kitchen", "dining"), ("usual", "large", "full")),
    "car": (("parking",), ("hatchback", "sedan", "suv", "muv", "4x4", "jeep")),
    "car2": (("parking",), ("hatchback", "sedan", "suv", "muv", "4x4", "jeep")),           # the second car, where there are two spaces
    "switches": (("hall", "bedroom", "kitchen", "dining", "bathroom", "pooja", "passage", "parking", "stair"), ("modular", "smart", "piano")),
}
# Where a kind of room usually differs from the first choice
USUAL_STYLE = {("floor", "bathroom"): "antiskid", ("floor", "parking"): "paver", ("floor", "pooja"): "marble", ("ceiling", "hall"): "border", ("ceiling", "bedroom"): "border",
               ("feature", "hall"): "panels", ("feature", "bedroom"): "paint", ("walltiles", "kitchen"): "subway"}
ONLY_LOOKS = ("ceiling", "lights", "floor", "feature", "walltiles", "switches")        # nothing else in the room has to move for these


def chosen(room, part: str) -> str:
    return room.style.get(part) or USUAL_STYLE.get((part, room.type)) or STYLES[part][1][0]


# Things a user can add: kind -> room types
EXTRAS: dict[str, tuple[str, ...]] = {
    "study": ("bedroom", "hall"), "dresser": ("bedroom",), "washer": ("bathroom", "kitchen"), "shoes": ("hall", "passage"),
    "table": ("hall",), "basin": ("dining",),
}
USUAL: dict[str, tuple[str, ...]] = {
    "bedroom": ("bed", "wardrobe"), "hall": ("tv", "sofa"), "kitchen": ("counter", "fridge"), "dining": ("table",),
    "bathroom": ("toilet", "shower", "basin"), "pooja": ("altar",), "parking": ("car",),
}

# Things that stand inside the house because the user asked for them: sizes to try (w, d), height, free floor in front, distance from the wall
STANDING: dict[str, tuple[tuple[tuple[int, int], ...], int, int, int]] = {
    "statue": (((750, 650), (550, 500), (420, 380)), 1500, 550, 0), "swing": (((1500, 650), (1200, 600)), 2300, 600, 450),
    "plant": (((450, 450), (350, 350)), 1200, 300, 0), "fountain": (((800, 550), (600, 450)), 1300, 450, 0),
}
STANDING |= {k: (t.sizes, t.h, t.front, 0) for k, t in THINGS.items() if k in INSIDE and k != "lift"}
STANDING[CUSTOM] = (CUSTOM_SIZES, CUSTOM_H, 400, 0)
STATUES = ("buddha", "saibaba", "ganesha", "krishna", "lakshmi", "murugan", "shiva", "saraswati", "perumal", "amman", "jesus", "mary", "angel", "elephant", "lion", "horse", "figure")

MATTRESS = {"single": 915, "double": 1220, "queen": 1525, "king": 1830}     # width; every one is 1980 long
FRAME = 35                                                                  # bed frame on each side
BED = {k: (w + 2 * FRAME, 1980 + 2 * FRAME) for k, w in MATTRESS.items()}
WARDROBE_DEPTH = {"hinged": 600, "sliding": 650, "open": 600}
WARDROBE_FRONT = {"hinged": 750, "sliding": 600, "open": 600}               # free floor needed in front
SOFA = {"two": (1450, 900), "three": (2000, 900), "l": (2300, 900)}
CHAISE = (800, 1500)
TV_UNIT = {"slab": (1500, 400, 600), "cabinet": (1500, 420, 450), "full": (2400, 420, 2100)}   # w, d, top
SCREENS = {32: 708, 43: 952, 50: 1107, 55: 1218, 65: 1439}                  # inches: width of a 16:9 screen
TABLE = {"four": (1220, 915, 4), "six": (1830, 915, 6), "eight": (2440, 1065, 8)}
COUNTER_DEPTH, COUNTER_TOP = 600, 850
WALL_UNIT = (300, 1400, 2100)                                               # depth, bottom, top
SINK, HOB, FRIDGE = (600, 450), (600, 520), (700, 700, 1750)
TOILET = {"western": (370, 700, 400), "indian": (440, 580, 0)}
PAN_GAP = 200                                                               # wall to the back of an Indian pan
CARS = {"hatchback": (1750, 4000, 1500), "sedan": (1800, 4500, 1470), "suv": (1850, 4400, 1700), "muv": (1850, 4700, 1800),
        "4x4": (1900, 4850, 1850), "jeep": (1820, 3950, 1850)}               # usual width, length and height of each type, without the mirrors

WOOD, DARK, CLOTH, PALE, WHITE, STONE, STEEL, SCREEN, BRASS, CAR_RED = (
    "wood", "dark", "cloth", "pale", "white", "stone", "steel", "screen", "brass", "car")


def shutters(style: str, w: int) -> int:
    """Hinged shutters are at most 600 mm wide, sliding ones 760 to 915 mm."""
    return max(2, -(-w // 600)) if style != "sliding" else (2 if w <= 1830 else 3)


def art(kind: str, style: str, w: int, d: int, more: dict) -> list[tuple]:
    """Plan symbol. u runs along the wall, v into the room."""
    out = [("rect", 0, 0, w, d)]
    if kind == "bed":
        n = 1 if style == "single" else 2
        pw = min(680, (w - 60 * (n + 1)) // n)
        out += [("rect", w * (2 * i + 1) // (2 * n) - pw // 2, 90, w * (2 * i + 1) // (2 * n) + pw // 2, 460) for i in range(n)]
        out += [("line", 0, 640, w, 640), ("line", 0, 760, w, 760)]
    elif kind == "wardrobe":
        n = shutters(style, w)
        if style == "sliding":
            step = w // n
            out += [("line", i * step, d - (90 if i % 2 else 40), (i + 1) * step, d - (90 if i % 2 else 40)) for i in range(n)]
        elif style == "hinged":
            out += [("line", w * i // n, d - 60, w * i // n, d) for i in range(1, n)] + [("line", 0, d - 60, w, d - 60)]
        out += [("line", 60, d // 2, w - 60, d // 2)] + [("line", u, d // 2 - 180, u + 40, d // 2 + 180) for u in range(140, w - 120, 160)]
    elif kind == "sofa":
        out = [("rect", 0, 0, w, 200), ("rect", 0, 200, 180, d), ("rect", w - 180, 200, w, d)]
        n = {"two": 2}.get(style, 3)
        out += [("rect", 180 + (w - 360) * i // n, 200, 180 + (w - 360) * (i + 1) // n, d) for i in range(n)]
        if style == "l":
            cu = 0 if more["side"] == "start" else w - CHAISE[0]
            out.append(("rect", cu, d, cu + CHAISE[0], CHAISE[1]))
    elif kind == "tv":
        s = SCREENS[more["screen"]]
        out += [("rect", (w - s) // 2, 60, (w + s) // 2, 120)]
    elif kind == "study":
        out += [("rect", w // 2 - 225, d - 120, w // 2 + 225, d + 330)]
    elif kind == "dresser":
        out += [("line", 60, 50, w - 60, 50), ("circle", w // 2, d - 70, 170)]
    elif kind == "toilet" and style == "western":
        out = [("rect", 0, 0, w, 190), ("ellipse", w // 2, 190 + (d - 190) // 2, w // 2, (d - 190) // 2),
               ("ellipse", w // 2, 190 + (d - 190) // 2, w // 2 - 55, (d - 190) // 2 - 60)]
    elif kind == "toilet":
        out += [("ellipse", w // 2, d // 2, 95, d // 2 - 70), ("rect", 25, 170, 105, d - 130), ("rect", w - 105, 170, w - 25, d - 130)]
    elif kind == "basin":
        out += [("ellipse", w // 2, d // 2 + 20, w // 2 - 60, d // 2 - 60), ("circle", w // 2, 50, 20)]
    elif kind == "shower":
        out += [("line", 0, 0, w, d), ("line", 0, d, w, 0), ("circle", w // 2, d // 2, 100)]
    elif kind == "fridge":
        out += [("line", 0, d - 70, w, d - 70), ("line", w - 90, d - 70, w - 90, d)]
    elif kind == "washer":
        out += [("circle", w // 2, d // 2, 210)]
    elif kind == "altar":
        out += [("line", 0, d - 60, w, d - 60), ("circle", w // 2, d // 2 - 20, 90)]
    elif kind == "shoes":
        out += [("line", 0, d // 2, w, d // 2)]
    elif kind == "car":
        # bonnet at the road end, the front glass, and the rear glass or the open back
        front, rear = {"hatchback": (1050, 550), "sedan": (1350, 1100), "suv": (1150, 420), "muv": (950, 380), "4x4": (1250, 480), "jeep": (1300, 350)}[style or "hatchback"]
        glass = 160 if style == "jeep" else 400
        out += [("rect", 180, front, w - 180, front + glass), ("rect", 220, d - rear - 330, w - 220, d - rear), ("line", 180, front + glass, 220, d - rear - 330), ("line", w - 180, front + glass, w - 220, d - rear - 330)]
        if style in ("4x4", "jeep"):
            out += [("circle", w // 2, d - 90, 80)]                        # the spare wheel
        if style == "jeep":
            out += [("rect", u, front + 700, u + 480, front + 1250) for u in (260, w - 740)]
    elif kind == "statue":
        out += [("ellipse", w // 2, d // 2, w * 3 // 10, d * 3 // 10), ("circle", w // 2, d * 2 // 5, min(w, d) // 9)]
    elif kind == "swing":
        out += [("line", 0, d // 3, w, d // 3), ("circle", 60, 60, 35), ("circle", w - 60, 60, 35), ("circle", 60, d - 60, 35), ("circle", w - 60, d - 60, 35)]
    elif kind in ("plant", "fountain"):
        out = [("ellipse", w // 2, d // 2, w // 2, d // 2), ("ellipse", w // 2, d // 2, w // 4, d // 4), ("circle", w // 2, d // 2, 40)]
    elif kind in THINGS and THINGS[kind].mount == "top":
        out = [("ellipse", w // 2, d // 2, w // 2, d // 2), ("circle", w // 2, d // 2, w // 5)]
    elif kind in THINGS or kind == CUSTOM:
        out += [("rect", w * 14 // 100, d * 14 // 100, w * 86 // 100, d * 86 // 100)] if min(w, d) > 200 and not THINGS.get(kind, THINGS["chair"]).mount else []
    elif kind in ("bedside", "coffee"):
        out += [("circle", w // 2, d // 2, 90)] if kind == "bedside" else []
    return out


def parts(kind: str, style: str, w: int, d: int, h: int, more: dict) -> list[tuple]:
    """Boxes for the 3D view: u0, v0, u1, v1, bottom, top, material."""
    if kind == "bed":
        n = 1 if style == "single" else 2
        pw = min(680, (w - 60 * (n + 1)) // n)
        mids = [w * (2 * i + 1) // (2 * n) for i in range(n)]
        return [(0, 0, w, 60, 0, 1050, DARK), (0, 60, w, d, 80, 330, WOOD), (FRAME, 60, w - FRAME, d - 20, 330, 550, PALE), (FRAME - 5, 760, w - FRAME + 5, d - 15, 340, 565, CLOTH),
                *[(m - pw // 2, 90, m + pw // 2, 460, 550, 650, WHITE) for m in mids]]
    if kind == "wardrobe":
        n = shutters(style, w)
        if style == "open":
            return [(0, 0, w, 20, 0, h, WOOD), *[(w * i // n - (20 if i else 0), 0, w * i // n + (0 if i else 20), d, 0, h, WOOD) for i in range(n + 1)],
                    *[(0, 0, w, d, z, z + 20, WOOD) for z in (60, 420, 1780, h - 20)], (60, 150, w - 60, 420, 850, 1650, CLOTH)]
        gap = [(w * i // n + 6, d - 22, w * (i + 1) // n - 6, d - (22 if style == "sliding" and i % 2 else 0), 80, h - 20, PALE) for i in range(n)]
        knobs = [] if style == "sliding" else [(w * i // n + (40 if i % 2 else w // n - 60), d, w * i // n + (60 if i % 2 else w // n - 40), d + 25, 950, 1150, STEEL) for i in range(n)]
        return [(0, 0, w, d - 24, 0, h, WOOD), *gap, *knobs]
    if kind == "sofa":
        out = [(0, 0, w, 200, 100, 850, CLOTH), (0, 200, 180, d, 100, 620, CLOTH), (w - 180, 200, w, d, 100, 620, CLOTH), (180, 200, w - 180, d, 100, 440, PALE)]
        if style == "l":
            cu = 0 if more["side"] == "start" else w - CHAISE[0]
            out.append((cu, d, cu + CHAISE[0], CHAISE[1], 100, 440, PALE))
        return out
    if kind == "tv":
        s = SCREENS[more["screen"]]
        tall = round(s * 9 / 16)
        screen = ((w - s) // 2, 30, (w + s) // 2, 70, 850, 850 + tall, SCREEN)
        if style == "slab":
            side = min(0, (w - s) // 2)                                            # the panel stays within the unit, so that it never runs into a side wall
            return [(0, 0, w, d, 450, 600, WOOD), (side, 0, w - side, 25, 700, 1000 + tall, DARK), screen]
        if style == "cabinet":
            return [(0, 0, w, d, 60, 450, WOOD), (w // 2 - 4, d, w // 2 + 4, d + 6, 80, 430, DARK), screen]
        side = (w - s - 200) // 2
        return [(0, 0, w, d, 0, 450, WOOD), (0, 0, side, d - 80, 450, h, WOOD), (w - side, 0, w, d - 80, 450, h, WOOD), (side, 0, w - side, 25, 450, h, DARK), screen]
    if kind == "coffee":
        return [(0, 0, w, d, 370, 420, WOOD), (60, 60, w - 60, d - 60, 0, 370, DARK)]
    if kind == "statue":
        return [(0, 0, w, d, 0, 550, STONE), (w // 5, d // 5, w - w // 5, d - d // 5, 550, h, WHITE)]
    if kind == "swing":
        return [(0, 0, w, d, 420, 470, WOOD), (0, 0, w, 40, 470, 900, WOOD)]
    if kind in ("plant", "fountain"):
        return [(w // 4, d // 4, w - w // 4, d - d // 4, 0, 400, STONE)]
    if kind in THINGS and THINGS[kind].mount:
        z = THINGS[kind].z
        return [(0, 0, w, d, z, z + h, WOOD)]
    if kind == "bedside":
        return [(0, 0, w, d, 60, 550, WOOD), (w // 2 - 60, 90, w // 2 + 60, 210, 550, 850, BRASS)]
    if kind in ("study", "dresser"):
        desk = [(0, 0, w, d, 700, 740, WOOD), (0, 0, 30, d, 0, 700, WOOD), (w - 30, 0, w, d, 0, 700, WOOD)]
        if kind == "dresser":
            return [*desk, (60, 0, w - 60, 25, 800, 1750, STEEL), (w // 2 - 170, d - 240, w // 2 + 170, d + 100, 0, 450, CLOTH)]
        return [*desk, (w // 2 - 225, d - 120, w // 2 + 225, d + 330, 400, 460, CLOTH), (w // 2 - 225, d + 290, w // 2 + 225, d + 330, 460, 900, CLOTH)]
    if kind == "toilet" and style == "western":
        return [(20, 0, w - 20, 190, 380, 780, WHITE), (60, 100, w - 60, d - 120, 0, 380, WHITE), (0, 190, w, d, 380, 415, WHITE)]
    if kind == "toilet":
        return [(0, 0, w, d, 0, 25, WHITE), (w // 2 - 95, 70, w // 2 + 95, d - 70, 25, 30, STEEL), (25, 170, 105, d - 130, 25, 50, STONE), (w - 105, 170, w - 25, d - 130, 25, 50, STONE)]
    if kind == "basin":
        return [(w // 2 - 70, 40, w // 2 + 70, 220, 0, 680, WHITE), (0, 0, w, d, 680, 820, WHITE), (60, 90, w - 60, d - 50, 820, 824, STEEL), (w // 2 - 220, 0, w // 2 + 220, 20, 1200, 1800, STEEL)]
    if kind == "shower":
        return [(0, 0, w, d, 0, 12, STONE), (w // 2 - 15, 0, w // 2 + 15, 30, 1000, 2100, STEEL), (w // 2 - 15, 0, w // 2 + 15, 300, 2090, 2110, STEEL), (w // 2 - 90, 210, w // 2 + 90, 390, 2060, 2090, STEEL)]
    if kind == "fridge":
        return [(0, 0, w, d - 40, 0, h, STEEL), (4, d - 38, w - 4, d, 40, 1150, WHITE), (4, d - 38, w - 4, d, 1165, h, WHITE)]
    if kind == "washer":
        return [(0, 0, w, d, 0, h, WHITE), (w // 2 - 170, d, w // 2 + 170, d + 12, 250, 590, SCREEN)]
    if kind == "altar":
        return [(0, 0, w, d, 0, 750, WOOD), (0, 0, 50, d, 750, h - 150, WOOD), (w - 50, 0, w, d, 750, h - 150, WOOD), (0, 0, w, 25, 750, h - 150, BRASS), (0, 0, w, d, h - 150, h, WOOD),
                (w // 2 - 90, 90, w // 2 + 90, 220, 750, 1080, BRASS)]
    if kind == "shoes":
        return [(0, 0, w, d, 0, h, WOOD), (w // 2 - 4, d, w // 2 + 4, d + 6, 60, h - 40, DARK)]
    if kind == "car":
        return [(0, 0, w, d, 250, 850, CAR_RED), (120, 1100, w - 120, d - 550, 850, h, SCREEN),
                *[(u, v, u + 200, v + 620, 0, 620, DARK) for u in (-10, w - 190) for v in (450, d - 1100)]]
    if kind == "table":
        return [(0, 0, w, d, 710, 750, WOOD), *[(u, v, u + 70, v + 70, 0, 710, WOOD) for u in (40, w - 110) for v in (40, d - 110)]]
    return [(0, 0, w, d, 0, h, WOOD)]
