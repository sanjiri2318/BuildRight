"""Commands for furniture and fittings. They save the user's choice on the room; interior/ works out the rest.

A choice that does not fit is refused, so the plan never shows something other than what the user asked for.
"""
import zlib

from ..interior.catalog import EXTRAS, ONLY_LOOKS, STYLES, USUAL, chosen
from ..interior.finishes import COLOURS, HOUSE, PAINTS, finish, painted
from ..interior.rooms import furnish
from ..schemas import operations as o
from ..schemas.plan import FT, Finish, OpError, Place, Plan, Room

NO_FIT = "That does not fit there. It needs clear floor in front of it, and clear of doors, windows and pillars."


def _room(plan: Plan, rid: str) -> Room:
    r = next((r for r in plan.rooms if r.id == rid), None)
    if r is None:
        raise OpError(f"There is no room called '{rid}' in the plan.")
    return r


def _item(plan: Plan, item: str) -> tuple[str, Room]:
    kind, _, rid = item.partition("_")
    if rid not in {r.id for r in plan.rooms}:
        rid = rid.rpartition("_")[0]                            # the second of two, such as bedside_bedroom_1_2
    r = _room(plan, rid)
    if kind not in {s.kind for s in furnish(plan, r)[1]}:
        raise OpError("That is not in the room.")
    return kind, r


def _said(plan: Plan, r: Room) -> set[tuple[str, str]]:
    return set(furnish(plan, r)[2])


def set_style(plan: Plan, p: o.SetStyle):
    where, choices = STYLES[p.part]
    if p.choice not in choices:
        raise OpError(f"'{p.choice}' is not a choice for {p.part}. Choose from: {', '.join(choices)}.")
    if p.room:
        r = _room(plan, p.room)
        rooms = [r] if r.type in where or p.part in r.extra else []
    else:
        rooms = [r for r in plan.rooms if r.type in where or p.part in r.extra]
    if p.part == "car2":
        rooms = [r for r in rooms if r.spaces > 1]
    if not rooms:
        raise OpError(f"No room here has a {p.part} to change.")
    done = 0
    for r in rooms:
        if p.part in ONLY_LOOKS:
            r.style = {**r.style, p.part: p.choice}
            done += 1
            continue
        old = dict(r.style)
        before = _said(plan, r)
        r.style = {**r.style, p.part: p.choice}
        now = _said(plan, r)
        if ("other_style", p.part) in now or any(n[0] == "left_out" and n not in before for n in now):
            r.style = old
        else:
            done += 1
    if not done:
        raise OpError(NO_FIT)


# A colour set, what covers the strip by the front door, the railing, the terrace floor and the drive for each look
LOOKS = {
    "modern": (("graphite", "ribs", "glass", "cool", "concrete"), ("ivory", "wood", "glass", "cool", "paver"), ("navy", "tiles", "steel", "stone", "stone")),
    "traditional": (("chettinad", "brick", "jali", "athangudi", "checks"), ("terracotta", "brick", "wall", "terracotta", "paver"), ("sandal", "wood", "jali", "terracotta", "stone")),
    "classic": (("rose", "stone", "wall", "stone", "stone"), ("ivory", "stone", "jali", "stone", "checks"), ("mustard", "stone", "wall", "cool", "paver")),
    "minimal": (("sky", "none", "steel", "cool", "concrete"), ("lavender", "ribs", "glass", "cool", "concrete"), ("mint", "tiles", "steel", "cool", "stone")),
    "tropical": (("leaf", "wood", "steel", "stone", "stone"), ("mint", "stone", "glass", "terracotta", "paver"), ("leaf", "stone", "jali", "terracotta", "stone")),
}


def dress(plan: Plan, look: str | None = None, asked: bool = False) -> None:
    """A look for the outside that goes with this design, so that two houses do not look the same. A look that the user named stays, in other colours."""
    names, seed = list(LOOKS), zlib.crc32(f"{plan.plot.width_m:.2f} {plan.plot.depth_m:.2f} {sorted(r.type for r in plan.rooms if not r.auto)}".encode())
    if not look and plan.finish and plan.finish.asked:
        look, asked = plan.finish.look, True
    elif not look:
        look = names[(names.index(plan.finish.look) + 1) % len(names) if plan.finish else plan.variant % len(names)]
    paint, cladding, railing, terrace, drive = LOOKS[look][(seed + (plan.variant if asked else plan.variant // len(names))) % 3]
    plan.finish = Finish(**(painted(paint) | {"cladding": cladding, "railing": railing, "terrace": terrace, "drive": drive, "look": look, "asked": asked}))


def set_finish(plan: Plan, p: o.SetFinish):
    now, ask = finish(plan).model_dump(), p.model_dump(exclude_none=True)
    if name := ask.pop("paint", None):
        if name not in PAINTS:
            raise OpError(f"'{name}' is not a choice for paint. Choose from: {', '.join(PAINTS)}.")
        now |= painted(name)
    auto = ask.pop("auto", False)
    if look := ask.pop("look", None):
        if look not in LOOKS:
            raise OpError(f"'{look}' is not a choice for look. Choose from: {', '.join(LOOKS)}.")
        dress(plan, look, not auto)
        now = plan.finish.model_dump() | ({k: v for k, v in painted(name).items() if k != "cladding"} if name else {})
    for k, v in ask.items():
        if k in HOUSE and v not in HOUSE[k]:
            raise OpError(f"'{v}' is not a choice for {k}. Choose from: {', '.join(HOUSE[k])}.")
        now[k] = v
    if any(k in COLOURS for k in ask):
        now["paint"] = "own"
    plan.finish = Finish(**now)


def set_colour(plan: Plan, p: o.SetColour):
    r, key = _room(plan, p.room), "colour" if p.wall == "all" else "feature_colour"
    r.style = {k: v for k, v in r.style.items() if k != key} | ({key: p.colour} if p.colour else {})
    if p.wall == "feature" and p.colour and chosen(r, "feature") == "none" and r.type in STYLES["feature"][0]:
        r.style["feature"] = "paint"


def place_item(plan: Plan, p: o.PlaceItem):
    kind, r = _item(plan, p.item)
    if kind in ("bedside", "coffee", "counter", "car"):
        raise OpError("That moves together with what it belongs to and cannot be moved by itself.")
    offset = None if p.offset is None else round(p.offset * (1 if p.unit == "m" else FT), 3)
    before = _said(plan, r)
    r.placed = {**r.placed, kind: Place(wall=p.wall, offset=offset)}
    now = _said(plan, r)
    if ("moved", kind) in now or any(n[0] == "left_out" and n not in before for n in now):
        raise OpError(NO_FIT)


def add_item(plan: Plan, p: o.AddItem):
    r = _room(plan, p.room)
    if p.kind in r.without:
        r.without = [k for k in r.without if k != p.kind]
    elif p.kind in r.extra or p.kind in USUAL.get(r.type, ()) or (p.kind, r.type) in (("bedside", "bedroom"), ("coffee", "hall")):
        raise OpError("That is already in the room.")
    elif r.type not in EXTRAS.get(p.kind, ()):
        raise OpError("That does not belong in that kind of room.")
    else:
        r.extra = [*r.extra, p.kind]
    if p.kind not in {s.kind for s in furnish(plan, r)[1]}:
        raise OpError(NO_FIT)


def remove_item(plan: Plan, p: o.RemoveItem):
    kind, r = _item(plan, p.item)
    if kind in r.extra:
        r.extra = [k for k in r.extra if k != kind]
    else:
        r.without = [*r.without, kind]
    r.placed = {k: v for k, v in r.placed.items() if k != kind}


HANDLERS = {f.__name__: f for f in (set_style, set_finish, set_colour, place_item, add_item, remove_item)}
