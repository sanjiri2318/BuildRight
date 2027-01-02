"""Applies operations. Every function works on a copy, so a failed operation changes nothing."""
from pydantic import ValidationError
from ..geometry import build, compose, trace
from ..geometry.layout import BAND
from ..geometry.plot import OPPOSITE, seen_from
from ..schemas import operations as o
from ..schemas.plan import FT, Door, OpError, Plan, Plot, Room, Window
from . import features, fittings, house


def to_m(v: float | None, unit: str) -> float | None:
    return None if v is None else round(v * (1 if unit == "m" else FT), 3)


def room(plan: Plan, rid: str) -> Room:
    r = next((r for r in plan.rooms if r.id == rid), None)
    if r is None:
        raise OpError(f"There is no room called '{rid}' in the plan.")
    if r.auto:
        raise OpError("Passages are added automatically and cannot be changed directly.")
    return r


APART = 21          # a music room is planned as a bedroom, but it does not take a number from the bedrooms


def new_id(plan: Plan, kind: str, n: int = 1) -> str:
    while any(r.id == f"{kind}_{n}" for r in plan.rooms):
        n += 1
    return f"{kind}_{n}"


# What people call a room -> how it is planned: its type, what it is not furnished with, and what it gets
OTHER = {"study": ("bedroom", ["bed", "bedside", "dresser"], ["study"]), "office": ("bedroom", ["bed", "bedside", "dresser"], ["study"]),
         "library": ("bedroom", ["bed", "bedside", "dresser"], ["study"]), "gym": ("bedroom", ["bed", "bedside", "wardrobe"], []), "theatre": ("hall", [], []),
         "shop": ("hall", ["tv", "sofa", "coffee"], []), "custom": ("bedroom", ["bed", "bedside", "wardrobe", "dresser"], []),
         "servant": ("bedroom", ["bedside", "dresser"], []), "prayer": ("pooja", ["altar"], [])}
PLAIN = ("balcony", "dressing", "store", "utility", "sitout", "courtyard")


def new_room(plan: Plan, kind: str, floor: int, **more) -> Room:
    """A room of any kind the chat knows, added to the plan."""
    if kind in PLAIN:
        r = Room(id=new_id(plan, "passage"), type="passage", floor=floor, style={"use": kind}, **more)
    elif kind in OTHER:
        base, without, extra = OTHER[kind]
        r = Room(id=new_id(plan, base, APART), type=base, floor=floor, style={"use": kind}, without=without, extra=extra, **more)
    else:
        r = Room(id=new_id(plan, kind), type=kind, floor=floor, **more)
    plan.rooms.append(r)
    return r


def _belongs(plan: Plan, r: Room, p: o.AddRoom | o.ChangeRoom) -> None:
    """The bathroom, dressing corner and balcony of a bedroom, and the look of a room."""
    own = {q.style.get("use") or q.type: q for q in plan.rooms if q.attached_to == r.id}
    if (p.own_bath or p.l_shape or p.balcony) and (r.type != "bedroom" or plan.drawn):
        raise OpError("Only a bedroom can have its own bathroom, an L shape or a balcony." if not plan.drawn else "Change the drawing to add that.")
    if (p.own_bath or p.l_shape) and "bathroom" not in own:
        new_room(plan, "bathroom", r.floor, attached_to=r.id)
    if p.l_shape and "dressing" not in own:
        new_room(plan, "dressing", r.floor, attached_to=r.id)
    if p.l_shape is False and "dressing" in own and isinstance(p, o.ChangeRoom):
        plan.rooms.remove(own["dressing"])
    if p.balcony and p.balcony != "none":
        if r.floor == 0:
            raise OpError("A balcony needs an upper floor. On the ground floor, ask for a sit-out.")
        q = own.get("balcony") or new_room(plan, "balcony", r.floor, attached_to=r.id)
        q.opposite = p.balcony == "opposite"
    elif p.balcony == "none" and "balcony" in own:
        plan.rooms.remove(own["balcony"])
    if p.look:
        if (r.type, p.look) not in (("pooja", "temple"), *(("stair", x) for x in ("wood", "stone", "steel", "glass"))):
            raise OpError("I cannot draw that yet.")
        for q in (s for s in plan.rooms if s.type == "stair") if r.type == "stair" else [r]:
            q.style = {**q.style, "look": p.look}


def change_room(plan: Plan, p: o.ChangeRoom):
    r = room(plan, p.target)
    if p.side:
        if plan.drawn:
            raise OpError("Change the drawing to add that.")
        r.side = p.side
    if p.open is not None:
        if r.type not in ("kitchen", "stair"):
            raise OpError("Only the kitchen or the stairs can be open to the hall.")
        for q in (s for s in plan.rooms if s.type == "stair") if r.type == "stair" else [r]:
            q.open = p.open
    if p.wide is not None:
        r.wide = p.wide
    if p.spaces:
        if r.type != "parking":
            raise OpError("Only the car parking has car spaces.")
        r.spaces = p.spaces
    if p.floor is not None:
        if plan.drawn:
            raise OpError("Change the drawing to add that.")
        if r.type in ("stair", "parking") or p.floor >= plan.floors:
            raise OpError("That room cannot go to that floor.")
        for q in plan.rooms:
            if q is r or q.attached_to == r.id:
                q.floor, q.side, q.near = p.floor, None, None
    _belongs(plan, r, p)


def new_design(plan: Plan, p: o.NewDesign):
    if plan.drawn:
        raise OpError("This house follows your drawing, so its rooms stay where they are. Change its colours on the Colours tab.")
    if not plan.rooms:
        raise OpError("Add rooms first, then I can show another design.")
    plan.variant += 1
    plan.scheme = {}
    for r in plan.rooms:
        r.band = None
    fittings.dress(plan)


def start_over(plan: Plan, p: o.StartOver):
    fresh = Plan(plot=plan.plot, version=plan.version, variant=plan.variant)
    for k in type(plan).model_fields:
        setattr(plan, k, getattr(fresh, k))


def _stairs(plan: Plan) -> None:
    """Every floor needs the stair when there is more than one."""
    if plan.floors > 1:
        for f in range(plan.floors):
            if not any(r.type == "stair" and r.floor == f and not r.auto for r in plan.rooms):
                like = next((r for r in plan.rooms if r.type == "stair"), None)
                plan.rooms.append(Room(id=new_id(plan, "stair"), type="stair", floor=f, open=bool(like and like.open), style=dict(like.style) if like else {}))


def set_plot(plan: Plan, p: o.SetPlot):
    try:
        plan.plot = Plot(width_m=p.width * (1 if p.unit == "m" else FT), depth_m=p.depth * (1 if p.unit == "m" else FT),
                         road_width_m=p.road_width * (1 if p.unit == "m" else FT), road_sides=p.road_sides)
    except ValidationError:
        raise OpError("Plot sides must be between 3 m and 60 m (about 10 to 196 ft), and the road up to 100 m wide.") from None


def set_terrace_stairs(plan: Plan, p: o.SetTerraceStairs):
    plan.stairs = p.place


def add_room(plan: Plan, p: o.AddRoom):
    if p.type == "stair" and plan.floors == 1 and p.floor == 0 and not any(r.type == "stair" for r in plan.rooms) and not (p.look or p.open or p.side):
        plan.stairs = "inside"               # the only place they can lead is the terrace
        return
    if p.floor >= plan.floors:
        raise OpError("That floor does not exist yet. Add the floor first.")
    if p.attached_to and (p.type != "bathroom" or room(plan, p.attached_to).type != "bedroom"):
        raise OpError("Only a bathroom can be attached, and only to a bedroom.")
    if p.type == "parking" and p.floor:
        raise OpError("Car parking has to be on the ground floor.")
    if p.type == "stair" and (p.count > 1 or any(r.type == "stair" and r.floor == p.floor for r in plan.rooms)):
        raise OpError("There is one staircase, and it is already in the plan." if p.count == 1 else "Only one staircase is supported.")
    if p.type == "stair" and plan.floors == 1:
        plan.stairs = "inside"
    if p.type in ("shop", "courtyard") and p.floor:
        raise OpError("A shop or a courtyard has to be on the ground floor.")
    if p.type == "balcony" and not p.floor:
        raise OpError("A balcony needs an upper floor. On the ground floor, ask for a sit-out.")
    near = room(plan, p.near) if p.near else None
    floor = room(plan, p.attached_to).floor if p.attached_to else p.floor
    if near and "floor" not in p.model_fields_set and p.type not in ("parking", "stair"):
        floor = near.floor
    pinned = None
    for i in range(p.count):
        r = new_room(plan, p.type, floor, want_w=to_m(p.w, p.unit), want_h=to_m(p.h, p.unit), label=p.label, side=p.side, near=p.beside, wide=p.wide,
                     open=p.open, attached_to=p.attached_to if i == 0 else None, spaces=p.spaces if p.type == "parking" else 1)
        if p.big:
            r.style = {**r.style, "size": "big"}
        _belongs(plan, r, p)
        if near and near.floor == floor and p.type not in ("parking", "stair"):
            _beside(plan, r, near)
        if p.w or p.h:
            pinned = r.id
    return pinned


def remove_room(plan: Plan, p: o.RemoveRoom):
    r = room(plan, p.target)
    if r.type == "stair" and plan.floors > 1:
        raise OpError("The stairs are needed while the house has more than one floor.")
    if r.type == "stair":
        plan.stairs = "outside"
    plan.rooms.remove(r)
    plan.rooms = [q for q in plan.rooms if not (q.attached_to == r.id and q.type == "passage")]
    for q in plan.rooms:
        if q.attached_to == r.id:
            q.attached_to = None
        if q.near == r.id:
            q.near = None


def resize_room(plan: Plan, p: o.ResizeRoom):
    r = room(plan, p.target)
    if r.type == "stair":
        raise OpError("The staircase size is fixed so that the steps stay within the rules.")
    w, h = to_m(p.w, p.unit), to_m(p.h, p.unit)
    if p.delta:
        d = to_m(p.delta, p.unit)
        w, h = round(r.w + d, 3), round(r.h + d, 3)
    if any(v is not None and v < 0.9 for v in (w, h)):
        raise OpError("That is too small for a room.")
    r.want_w, r.want_h = w or r.want_w, h or r.want_h
    return r.id


def _fix_bands(plan: Plan, floor: int) -> None:
    """Freeze the current order so that one room can be moved without the rest being re-sorted."""
    here = [r for r in plan.rooms if r.floor == floor and not r.auto]
    road = plan.plot.road_sides[0]
    depth = {"S": lambda r: r.y, "N": lambda r: -r.y - r.h, "W": lambda r: r.x, "E": lambda r: -r.x - r.w}[road]
    along = (lambda r: r.x) if road in "NS" else (lambda r: r.y)
    here.sort(key=lambda r: (BAND[r.type] if r.band is None else r.band, round(depth(r), 1), along(r)))
    for r in here:
        r.band = BAND[r.type] if r.band is None else r.band
    rest = [r for r in plan.rooms if r not in here]
    plan.rooms[:] = here + rest


def _beside(plan: Plan, r: Room, near: Room) -> None:
    if near.type in ("parking", "stair"):
        raise OpError("Choose a room other than the parking or stairs to place it beside.")
    if plan.drawn:
        return trace.put(plan, r, near)
    _fix_bands(plan, near.floor)
    r.band = near.band
    plan.rooms.remove(r)
    plan.rooms.insert(plan.rooms.index(near) + 1, r)


def move_room(plan: Plan, p: o.MoveRoom):
    r = room(plan, p.target)
    if r.type in ("stair", "parking"):
        raise OpError("The stairs and car parking cannot be moved.")
    if p.near:
        near = room(plan, p.near)
        if near is r or near.floor != r.floor:
            raise OpError("Choose another room on the same floor.")
        if plan.scheme is not None:
            r.near, r.side = near.id, None
            return None
        return _beside(plan, r, near)
    if not plan.drawn:
        _fix_bands(plan, r.floor)
    if p.side is None:
        x, y = to_m(p.x, p.unit), to_m(p.y, p.unit)
        hit = next((q for q in plan.rooms if q.floor == r.floor and not q.auto and q.x <= x <= q.x + q.w and q.y <= y <= q.y + q.h), None)
        if hit is None or hit.type in ("stair", "parking"):
            raise OpError("That point is not inside a room of the house.")
        if hit is r:
            raise OpError("The room is already there.")
        return _swap(plan, r, hit)
    if plan.drawn:
        return trace.to_side(plan, r, p.side)
    if plan.scheme is not None:
        r.side, r.near = seen_from(plan.plot.road_sides[0], p.side), None
        return None
    road = plan.plot.road_sides[0]
    if p.side in (road, OPPOSITE[road]):
        r.band = 0 if p.side == road else 2
    else:
        plan.rooms.remove(r)
        row = [i for i, q in enumerate(plan.rooms) if q.floor == r.floor and q.band == r.band and q.type not in ("stair", "parking")]
        first = p.side in "WS"
        plan.rooms.insert((row[0] if first else row[-1] + 1) if row else len(plan.rooms), r)


def _swap(plan: Plan, a: Room, b: Room):
    if a is b or a.floor != b.floor:
        raise OpError("Choose two different rooms on the same floor.")
    if {a.type, b.type} & {"stair", "parking"}:
        raise OpError("The stairs and car parking cannot be moved.")
    if plan.drawn:
        return trace.swap(plan, a, b)
    if plan.scheme:
        a.side, b.side, a.near, b.near = b.side, a.side, None, None
        names, floor = {a.id: b.id, b.id: a.id}, plan.scheme["floors"][a.floor]
        if a.id not in floor["form"] or b.id not in floor["form"]:
            raise OpError("Those two rooms cannot change places in this house. Try another design instead.")
        for k in "LRMFB":
            floor[k] = [names.get(i, i) for i in floor[k]]
        plan.scheme["cost"] = 1e9            # keep exactly this order if it can be built
        return None
    _fix_bands(plan, a.floor)
    i, j = plan.rooms.index(a), plan.rooms.index(b)
    plan.rooms[i], plan.rooms[j] = b, a
    a.band, b.band = b.band, a.band


def swap_rooms(plan: Plan, p: o.SwapRooms):
    _swap(plan, room(plan, p.a), room(plan, p.b))


def rename_room(plan: Plan, p: o.RenameRoom):
    room(plan, p.target).label = p.label.strip()


def _any_room(plan: Plan, rid: str) -> Room:
    r = next((r for r in plan.rooms if r.id == rid), None)
    if r is None:
        raise OpError(f"There is no room called '{rid}' in the plan.")
    return r


def _door(plan: Plan, did: str) -> Door:
    d = next((d for d in plan.doors if d.id == did), None)
    if d is None:
        raise OpError(f"There is no door called '{did}' in the plan.")
    if d.kind == "gate":
        raise OpError("The parking opening has no door to change.")
    return d


def _place(plan: Plan, r: Room, wall: str, width: float, offset: float | None, window: bool, skip=None) -> float:
    lo = r.x if wall in "NS" else r.y
    outer = build.is_outer(plan, r, wall)
    if window and not outer:
        raise OpError("A window has to be on an outer wall.")
    if r.floor and outer and not window:
        raise OpError("A door on that wall would open into the air.")
    spans = [(lo, lo + build.span(r, wall))] if outer else [(a, b) for _, a, b in build.neighbours(plan, r, wall)]
    for a, b in spans:
        s = build.fit_opening(plan, r, wall, width, a, b, None if offset is None else round(lo + offset, 3), window, skip)
        if s is not None:
            return round(s - lo, 3)
    raise OpError("That opening does not fit there. It needs a clear stretch of wall away from corners, pillars and other openings.")


def add_door(plan: Plan, p: o.AddDoor):
    r = _any_room(plan, p.room)
    width = to_m(p.width, p.unit) or 0.9
    offset = _place(plan, r, p.wall, width, to_m(p.offset, p.unit), False)
    n = 2
    while any(d.id == f"door_{r.id}_{n}" for d in plan.doors):
        n += 1
    plan.doors.append(Door(id=f"door_{r.id}_{n}", room=r.id, wall=p.wall, offset=offset, width=width, auto=False))
    return None, f"door_{r.id}_{n}"


def move_door(plan: Plan, p: o.MoveDoor):
    d = _door(plan, p.door)
    if p.wall is None and p.offset is None:
        raise OpError("Say which wall, or how far along the wall.")
    wall = p.wall or d.wall
    d.offset = _place(plan, _any_room(plan, d.room), wall, d.width, to_m(p.offset, p.unit), False, d.id)
    d.wall, d.auto = wall, False
    return None, d.id


def set_door_swing(plan: Plan, p: o.SetDoorSwing):
    d = _door(plan, p.door)
    d.hinge, d.swing, d.turned = p.hinge or d.hinge, p.swing or d.swing, True


def add_window(plan: Plan, p: o.AddWindow):
    r = _any_room(plan, p.room)
    width = to_m(p.width, p.unit) or 1.2
    offset = _place(plan, r, p.wall, width, None, True)
    n = 1
    while any(w.id == f"window_{r.id}_u{n}" for w in plan.windows):
        n += 1
    plan.windows.append(Window(id=f"window_{r.id}_u{n}", room=r.id, wall=p.wall, offset=offset, width=width, auto=False))
    return None, f"window_{r.id}_u{n}"


def set_floors(plan: Plan, p: o.SetFloors):
    if any(r.floor >= p.floors and r.type != "stair" and not r.auto for r in plan.rooms):
        raise OpError("Remove the rooms on the upper floor first.")
    plan.rooms = [r for r in plan.rooms if r.floor < p.floors]
    if p.floors == 1 < plan.floors:
        plan.rooms = [r for r in plan.rooms if r.type != "stair"]
    plan.floors = p.floors


def use_drawing(plan: Plan, p: o.UseDrawing):
    trace.read(plan, p, p.lang)


HANDLERS = {f.__name__: f for f in (use_drawing, set_plot, add_room, remove_room, resize_room, move_room, swap_rooms, rename_room, add_door,
                                    move_door, set_door_swing, add_window, set_floors, set_terrace_stairs, change_room, new_design, start_over)} | fittings.HANDLERS | features.HANDLERS


def parse(op: o.Operation) -> o.Params:
    if op.op not in o.OPS:
        raise OpError(f"'{op.op}' is not an operation BuildRight knows.")
    try:
        return o.OPS[op.op].model_validate(op.params)
    except ValidationError as e:
        first = e.errors()[0]
        where = ".".join(str(x) for x in first["loc"])
        raise OpError(f"{op.op}: {where + ': ' if where else ''}{first['msg']}") from None


def _bands_from_rows(plan: Plan) -> None:
    """Record the rows as they were drawn, for plans whose rows mix different kinds of rooms."""
    road = plan.plot.road_sides[0]
    depth = {"S": lambda r: r.y, "N": lambda r: -r.y - r.h, "W": lambda r: r.x, "E": lambda r: -r.x - r.w}[road]
    for floor in range(plan.floors):
        here = [r for r in plan.rooms if r.floor == floor and not r.auto and r.type not in ("stair", "parking")]
        rows = sorted({round(depth(r), 1) for r in here})
        for r in here:
            i = rows.index(round(depth(r), 1))
            r.band = 0 if i == 0 else 2 if i == len(rows) - 1 else 1


def _apply(plan: Plan, op: o.Operation) -> Plan:
    try:
        return _change(plan, op)
    except OpError:
        if op.op not in ("move_room", "swap_rooms") and not op.params.get("near"):
            raise
        rows = plan.model_copy(deep=True)
        _bands_from_rows(rows)
        try:
            return _change(rows, op)
        except OpError:
            pass
        raise


def _change(plan: Plan, op: o.Operation) -> Plan:
    new = plan.model_copy(deep=True)
    out = HANDLERS[op.op](new, parse(op))
    if op.op in fittings.HANDLERS and op.params.get("part") != "windows":               # walls and doors stay as they are
        features.settle(new)
        return new
    if op.op == "start_over":
        return new
    if op.op in features.HANDLERS and not (new.scheme or compose.wanted(new, False)):
        features.settle(new)
        if not compose.homeless(new):
            return new
    pinned, opening = out if isinstance(out, tuple) else (out, None)
    _stairs(new)
    build.rebuild(new, pinned)
    features.settle(new)
    if new.scheme is None and compose.homeless(new):          # the house is arranged again, round the lift
        try:
            round_it = new.model_copy(deep=True)
            build.rebuild(round_it, pinned)
            features.settle(round_it)
            new = round_it
        except OpError:
            pass
    if opening:
        build.require_kept(new, opening)
    return new


def apply(plan: Plan, op: o.Operation) -> Plan:
    if op.op not in HANDLERS:
        parse(op)
        raise OpError(f"{op.op} does not change a plan by itself.")
    try:
        new = _apply(plan, op)
    except OpError as e:
        if not ("Not enough space" in str(e) or plan.scheme and "does not fit" in str(e)) or op.op not in ("resize_room", "add_room"):
            raise
        new = _grow_one_way(plan, op)
        if new is None:
            raise _largest(plan, op, e) from None
    new.version = plan.version + 1
    return new


def _grow_one_way(plan: Plan, op: o.Operation) -> Plan | None:
    """"Bigger" without a size: when there is no space to grow both ways, grow one way."""
    p = parse(op)
    if op.op != "resize_room" or not p.delta or p.delta < 0:
        return None
    r = room(plan, p.target)
    for side, now in sorted((("w", r.w), ("h", r.h)), key=lambda s: s[1]):
        try:
            new = _apply(plan, o.Operation(op="resize_room", params={"target": r.id, side: round(now + to_m(p.delta, p.unit), 3), "unit": "m"}))
        except OpError:
            continue
        if room(new, r.id).w * room(new, r.id).h > r.w * r.h:
            return new
    return None


def apply_all(plan: Plan, ops: list[o.Operation]) -> Plan:
    """All of the operations or none of them."""
    for op in ops:
        plan = apply(plan, op)
    return plan


def apply_batch(plan: Plan, ops: list[o.Operation]) -> tuple[Plan, list[o.Operation], list[tuple[o.Operation, OpError]]]:
    """Apply what can be applied, for a chat message that asks for several things.

    Returns the plan, the operations that worked, and the ones that did not with the reason. A new house is
    planned as a whole, so that rooms are shared out between the floors.
    """
    done, failed = [], []
    if (not plan.rooms or any(op.op == "start_over" for op in ops)) and sum(op.op == "add_room" for op in ops):
        start, rooms, ops = _new_house(ops)
        for op in start:
            try:
                plan = apply(plan, op)
                done.append(op)
            except OpError as e:
                failed.append((op, e))
        if rooms:
            plan, built, left = house.plan_house(plan, rooms, [op for op in ops if op.op == "add_feature"],
                                                  any(op.op == "set_floors" and op.params["floors"] == 1 for op in start))
            ops = [op for op in ops if op not in built]
            done += built
            failed += left
    for op in ops:
        try:
            plan, used = _apply_somewhere(plan, op)
            done.append(used)
        except OpError as e:
            failed.append((op, e))
    return plan, done, failed


def _new_house(ops: list[o.Operation]):
    """Split the operations into plot and floor count, rooms without fixed sizes, and everything after that."""
    start = [op for op in ops if op.op in ("start_over", "set_plot", "set_floors", "set_terrace_stairs", "set_garden")]
    rooms = [op for op in ops if op.op == "add_room"]
    if not house.has_wishes(rooms, ops):         # a plain house gets the rooms with exact sizes after the rest
        rooms = [op for op in rooms if not (op.params.get("w") or op.params.get("h"))]
    return start, rooms, [op for op in ops if op not in start and op not in rooms]


def _apply_somewhere(plan: Plan, op: o.Operation) -> tuple[Plan, o.Operation]:
    """A room asked for without a floor goes upstairs when the ground floor is full."""
    try:
        return apply(plan, op), op
    except OpError as e:
        if op.op == "add_room" and "Not enough space" in str(e) and not {"floor", "near", "attached_to"} & op.params.keys() and op.params.get("type") != "parking":
            for floor in range(1, plan.floors):
                up = o.Operation(op="add_room", params={**op.params, "floor": floor})
                try:
                    return apply(plan, up), up
                except OpError:
                    continue
        raise


def _largest(plan: Plan, op: o.Operation, error: OpError) -> OpError:
    """Tell the user the largest size that would have worked."""
    p = parse(op)
    if op.op == "resize_room" and p.delta:
        r = room(plan, p.target)
        w, h = r.w / FT + to_m(p.delta, p.unit) / FT, r.h / FT + to_m(p.delta, p.unit) / FT
        if p.delta > 0:
            return OpError("Not enough space to make that room bigger. Make another room smaller first.")
    else:
        k = 1 if p.unit == "ft" else 1 / FT
        w, h = (p.w or 0) * k, (p.h or 0) * k
    if not w and not h:
        return error
    base = {k: v for k, v in op.params.items() if k not in ("w", "h", "delta", "unit")}
    for i in range(1, 13):
        size = {k: round(v - i / 2, 2) for k, v in (("w", w), ("h", h)) if v}
        if min(size.values()) < 3:
            break
        try:
            _apply(plan, o.Operation(op=op.op, params={**base, **size, "unit": "ft"}))
        except OpError:
            continue
        found = " x ".join(f"{v:g}" for v in size.values())
        asked = " x ".join(f"{v:g}" for v in (round(x, 1) for x in (w, h) if x))
        return OpError(f"Not enough space for {asked} ft. The largest that fits is about {found} ft.")
    return error
