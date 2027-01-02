"""Commands for the garden, statues, swings and other wishes, and the check of what became of them."""
from ..geometry import yard
from ..geometry.compose import use
from ..geometry.plot import OPPOSITE
from ..interior import lift, things
from ..interior.catalog import STANDING
from ..interior.rooms import furnish
from ..interior.space import hits
from ..schemas import operations as o
from ..schemas.plan import FT, Feature, OpError, Plan, Room

ALIKE = {"behind", "within", "near"}
MOST = 40


def _find(plan: Plan, fid: str) -> Feature:
    f = next((f for f in plan.features if f.id == fid), None)
    if f is None:
        raise OpError("That is not in the plan.")
    return f


def asks(op: o.Operation) -> bool:
    """Whether a new room comes with a wish about its place or its look."""
    return op.op == "add_room" and bool({"side", "own_bath", "l_shape", "balcony", "open", "wide", "look"} & op.params.keys())


def set_garden(plan: Plan, p: o.SetGarden):
    plan.garden = p.on


def add_feature(plan: Plan, p: o.AddFeature):
    if p.kind == "garden":
        plan.garden = True
        return
    if p.kind not in (STANDING if p.inside else yard.SIZES) and p.kind not in (things.CUSTOM, "lift"):
        raise OpError("I cannot draw that yet.")
    if p.kind == "lift" and plan.floors < 2:
        raise OpError("A lift needs an upper floor to go to. Add a floor first.")
    if p.kind == "lift" and any(f.kind == "lift" for f in plan.features):
        raise OpError("There is a lift already.")
    if p.roof and (p.inside or p.kind not in yard.ROOF):
        raise OpError("That cannot stand on the terrace.")
    ids = {f.id for f in plan.features} | {r.id for r in plan.rooms}
    if any(x and x not in ids for x in (p.behind, p.within, p.near, p.room, *p.between)):
        raise OpError("I could not find what it should stand beside.")
    if len(plan.features) >= MOST:
        raise OpError(f"There are already {MOST} things in the garden and the house.")
    k = 1 if p.unit == "m" else FT
    size = tuple(round((v or 0) * k, 3) for v in (p.w, p.d, p.h)) if p.w or p.d or p.h else None
    if size and any(v and v < 0.1 for v in size[:2]):
        raise OpError("That is too small to draw.")
    n = 1
    while any(f.id == f"{p.kind}_{n}" for f in plan.features):
        n += 1
    plan.features.append(Feature(id=f"{p.kind}_{n}", kind=p.kind, style=p.style, label=p.label.strip(), size=size, inside=p.inside, roof=p.roof or p.kind == "skylight",
                                 side=p.side, behind=p.behind, within=p.within, between=p.between, near=p.near, want_room=p.room))


def change_feature(plan: Plan, p: o.ChangeFeature):
    f = _find(plan, p.target)
    if p.w or p.d or p.h or p.scale:
        if f.kind == "lift":
            raise OpError("A lift keeps its usual size.")
        k, old = 1 if p.unit == "m" else FT, f.size or (0, 0, 0)
        if p.scale and f.w:
            old = (round(max(f.w, f.h) * p.scale, 2), round(min(f.w, f.h) * p.scale, 2), old[2])
        new = tuple(round(v * k, 3) if v else q for v, q in zip((p.w, p.d, p.h), old, strict=True))
        if any(v and v < 0.1 for v in new[:2]):
            raise OpError("That is too small to draw.")
        f.size = new
    ids = {q.id for q in plan.features} | {r.id for r in plan.rooms}
    if any(i and (i not in ids or i == f.id) for i in (p.near, p.room)):
        raise OpError("I could not find what it should stand beside.")
    if p.roof is not None or p.side or p.near or p.room:
        if p.roof and f.kind not in yard.ROOF or p.room and f.kind not in STANDING and f.kind != things.CUSTOM or not p.room and f.inside and f.kind not in yard.SIZES and f.kind != things.CUSTOM:
            raise OpError("That cannot stand there.")
        f.behind = f.within = None
        f.between = []
        f.side, f.near, f.want_room = p.side, p.near, p.room
        f.inside = bool(p.room) or f.inside and not p.side and not p.roof
        f.roof = f.kind == "skylight" or (p.roof if p.roof is not None else f.roof and not p.room)
    if p.label:
        f.label = p.label.strip()


def remove_feature(plan: Plan, p: o.RemoveFeature):
    if p.target == "garden":
        plan.garden = False
        return
    f = _find(plan, p.target)
    plan.features.remove(f)
    for q in plan.features:
        for k in ALIKE:
            if getattr(q, k) == f.id:
                setattr(q, k, None)


HANDLERS = {f.__name__: f for f in (set_garden, add_feature, change_feature, remove_feature)}


def settle(plan: Plan) -> None:
    """Give everything its place in the finished house. Rooms that are gone are forgotten."""
    ids = {r.id for r in plan.rooms}
    known = ids | {f.id for f in plan.features}
    for f in plan.features:
        f.between = [r for r in f.between if r in ids]
        f.near = f.near if f.near in known else None
        f.want_room = f.want_room if f.want_room in ids else None
        f.room = None
    yard.place(plan)
    lift.place(plan)                          # the furniture makes way for it
    for f in plan.features:
        if not f.inside or f.kind == "lift":
            continue
        f.w = f.h = 0
        for r in _homes(plan, f):
            f.room = r.id
            spot = next((s for s in furnish(plan, r)[1] if s.more.get("feature") == f.id), None)
            if spot:
                x0, y0, x1, y1 = spot.bodies[0]
                f.x, f.y, f.w, f.h, f.tall, f.floor = x0 / 1000, y0 / 1000, (x1 - x0) / 1000, (y1 - y0) / 1000, spot.h / 1000, r.floor
                break
            f.room = None


def _homes(plan: Plan, f: Feature) -> list[Room]:
    """Rooms it could stand in, the best first."""
    by = {r.id: r for r in plan.rooms}
    if f.want_room:
        return [by[f.want_room]]
    if f.kind not in ("statue", "swing", "plant", "fountain") and not f.near and not f.between:
        t = things.THINGS.get(f.kind)
        kinds = t.rooms if t else ("hall", "bedroom")
        if f.kind in ("bathtub", "sauna"):    # the largest bathroom first, and the one of the main bedroom before the others
            return sorted((r for r in plan.rooms if r.type in kinds), key=lambda r: (kinds.index(r.type), -r.w * r.h))[:6]
        fit = [r for r in plan.rooms if r.type in kinds and use(r) not in ("servant", "shop", "custom") and r.w * r.h > 3]
        return sorted(fit, key=lambda r: (kinds.index(r.type), bool(use(r)) and use(r) != "lounge", r.floor, -r.w * r.h))[:6]
    walk = [r for r in plan.rooms if r.type in ("hall", "passage", "dining") and use(r) in ("", "lounge") and r.w * r.h > 3]
    near = [by[i] for i in (f.between or ([f.near] if f.near in by else [])) if i in by]
    if near:
        floor = near[0].floor
        walk = [r for r in walk if r.floor == floor]
        if len(near) == 1 and near[0].type not in ("stair", "bathroom", "parking"):
            walk.append(near[0])

        def far(r: Room) -> float:
            return sum(_gap(r, q) for q in near) + (0 if all(_gap(r, q) < 0.2 for q in near) else 2)
        return sorted(walk, key=far)[:4]
    return sorted(walk, key=lambda r: (r.floor, r.type != "hall", -r.w * r.h))[:4]


def _gap(a: Room, b: Room) -> float:
    return max(a.x - b.x - b.w, b.x - a.x - a.w, 0) + max(a.y - b.y - b.h, b.y - a.y - a.h, 0)


# --- what came of the wishes ---

def side_of(plan: Plan, r: Room) -> tuple[float, float]:
    """0 left to 1 right, and 0 front to 1 back, as people see it when they come in."""
    here = [q for q in plan.rooms if q.floor == r.floor]
    x0, y0 = min(q.x for q in here), min(q.y for q in here)
    x1, y1 = max(q.x + q.w for q in here), max(q.y + q.h for q in here)
    u, v = (r.x + r.w / 2 - x0) / (x1 - x0), (r.y + r.h / 2 - y0) / (y1 - y0)
    return {"S": (u, v), "N": (1 - u, 1 - v), "W": (1 - v, u), "E": (v, 1 - u)}[plan.plot.road_sides[0]]


def facing(plan: Plan, balcony: Room) -> bool:
    """Whether a balcony lies across its room from the door people come in by."""
    bed = next((r for r in plan.rooms if r.id == balcony.attached_to), None)
    kinds = {r.id: r for r in plan.rooms}
    way = next((d for d in plan.doors if bed and bed.id in (d.room, d.to) and d.kind == "door"
                and (q := kinds.get(d.to if d.room == bed.id else d.room)) and q.type in ("hall", "passage", "stair", "dining") and not q.attached_to), None)
    out = next((d for d in plan.doors if bed and {d.room, d.to} == {balcony.id, bed.id}), None)
    if not way or not out:
        return False
    a = way.wall if way.room == bed.id else OPPOSITE[way.wall]
    b = out.wall if out.room == bed.id else OPPOSITE[out.wall]
    return a == OPPOSITE[b]


def unmet(plan: Plan) -> list[tuple[str, str]]:
    """Wishes the finished house does not meet, as (what, room or feature)."""
    out = []
    doors = {r.id: {d.kind for d in plan.doors if r.id in (d.room, d.to)} for r in plan.rooms}
    for r in plan.rooms:
        if r.auto:
            continue
        if r.side:
            u, v = side_of(plan, r)
            ok = {"left": u < 0.5, "right": u > 0.5, "front": v < 0.55, "back": v > 0.45, "middle": 0.2 < u < 0.8}[r.side]
            if not ok:
                out.append((f"side_{r.side}", r.id))
        if r.open and "open" not in doors[r.id] and (r.type != "stair" or r.floor == 0):
            out.append(("open", r.id))
        if use(r) == "balcony" and r.opposite and not facing(plan, r):
            out.append(("opposite", r.id))
        if r.wide and r.type == "parking" and min(r.w, r.h) < (3.3 if r.spaces == 1 else 2.5 * r.spaces):
            out.append(("wide", r.id))
        if use(r) == "courtyard" and plan.floors > 1 and any(hits((q.x, q.y, q.x + q.w, q.y + q.h), (r.x, r.y, r.x + r.w, r.y + r.h)) for q in plan.rooms if q.floor == r.floor + 1):
            out.append(("covered", r.id))
    for f in plan.features:
        if not f.w:
            out.append(("feature", f.id))
        elif f.kind == "skylight" and any(r.id == f.near and r.floor < plan.floors - 1 for r in plan.rooms):
            out.append(("lower", f.near))
    return out
