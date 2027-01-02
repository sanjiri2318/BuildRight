"""Plans a new house as a whole: which rooms go on which floor, and what to leave out when not everything fits."""
import math
import time
from collections import Counter
from ..geometry import build, compose
from ..geometry.plot import Frame
from ..rules import values
from ..rules.tn_residential import run_all
from ..schemas.operations import Operation
from ..schemas.plan import OpError, Plan
from . import engine, features

LAST = ("hall", "kitchen", "bedroom", "bathroom", "parking")   # kept longest when space is short

MOST_TRIED = 6                                                # ways to share rooms between floors
PARKING = 2                                                   # weight of a missing car space, against 5 or more for real faults


def _singles(ops: list[Operation]) -> list[Operation]:
    """One operation per room, so each room can go on its own floor."""
    out = []
    for op in ops:
        rest = {k: v for k, v in op.params.items() if k != "count"}
        for i in range(op.params.get("count", 1)):
            out.append(Operation(op="add_room", params=rest if i == 0 else {k: v for k, v in rest.items() if k != "attached_to"}))
    return out


def _joined(ops: list[Operation]) -> list[Operation]:
    """The reverse of _singles, for a short history."""
    out: list[Operation] = []
    for op in ops:
        last = out[-1] if out else None
        if last and {k: v for k, v in last.params.items() if k != "count"} == op.params and not {"attached_to", "near"} & op.params.keys():
            last.params["count"] = last.params.get("count", 1) + 1
        else:
            out.append(Operation(op="add_room", params=dict(op.params)))
    return out


def _free(op: Operation, kind: str) -> bool:
    return op.params.get("type") == kind and not {"floor", "near", "attached_to"} & op.params.keys()


def _shares(rooms: list[Operation], floors: int):
    """Ways to share bedrooms and bathrooms between floors, the most usual first. Yields a floor per room."""
    beds = [i for i, op in enumerate(rooms) if _free(op, "bedroom")]
    baths = [i for i, op in enumerate(rooms) if _free(op, "bathroom")]
    small = [i for i, op in enumerate(rooms) if _free(op, "pooja") or _free(op, "dining")]
    if floors == 1:
        yield {}
        return
    options = []
    for up_beds in range(len(beds) + 1):
        for up_baths in range(len(baths) + 1):
            for up_small in {0, len(small)}:
                usual_beds = max(1, len(beds) - 1)               # one bedroom stays downstairs when there are several
                usual_baths = min(len(baths), max(up_beds > 0 and len(baths) > 1, len(baths) // 2))
                if len(beds) == up_beds and len(baths) == 1:
                    usual_baths = 1
                order = (3 * abs(up_beds - usual_beds) + 2 * abs(up_baths - usual_baths) + 4 * (up_small > 0)
                         + 20 * (up_beds + up_baths + up_small == 0))
                options.append((order, up_beds, up_baths, up_small))
    for _, up_beds, up_baths, up_small in sorted(options)[:MOST_TRIED]:
        where = {}
        for group, up in ((beds, up_beds), (baths, up_baths), (small, up_small)):
            upstairs = group[len(group) - up:]
            for k, i in enumerate(upstairs):
                where[i] = 1 + k * (floors - 1) // len(upstairs)
        yield where


def _build(plan: Plan, ops: list[Operation]) -> Plan:
    new = plan.model_copy(deep=True)
    for op in ops:
        engine.add_room(new, engine.parse(op))
    engine._stairs(new)
    build.rebuild(new)
    return new


def _chosen(plan: Plan, ops: list[Operation], place: str) -> Plan:
    """The same rooms with the terrace stairs where the user wants them."""
    return _build(plan.model_copy(update={"stairs": place}), ops)


def _faults(plan: Plan) -> int:
    """How far the plan is from passing the checks that depend on where the rooms are."""
    weight = {"BR-ACCESS": 5, "TN-ROOM-SIZE": 10, "TN-VENTILATION": 8, "TN-PARKING": PARKING}
    return sum(weight.get(c.rule_id, 0) + len(c.targets) for c in run_all(plan) if c.status in ("FAIL", "WARN"))


def _best(plan: Plan, rooms: list[Operation]) -> tuple[Plan, list[Operation]] | None:
    best = None
    for tried, where in enumerate(_shares(rooms, plan.floors), 1):
        ops = [Operation(op=r.op, params={**r.params, "floor": where[i]}) if i in where else r for i, r in enumerate(rooms)]
        try:
            new = _build(plan, ops)
        except OpError:
            continue
        faults = _faults(new)
        if best is None or faults < best[0]:
            best = faults, new, ops
        if not faults or faults < 10 and tried >= (MOST_TRIED if faults == PARKING else 3):
            break
    return best and best[1:]


WISHES = {"side", "beside", "own_bath", "l_shape", "balcony", "open", "wide", "look", "big", "label"}
OLD = {"hall", "bedroom", "kitchen", "dining", "bathroom", "parking", "pooja", "stair"}
EXTRA = ("theatre", "gym", "library", "office", "study", "utility", "store", "dressing", "balcony", "sitout")      # what a tight plot goes without first


GOOD, LONG = 1500, 5                          # a cost that needs no second try, and the seconds spent on the wishes of a tight house


def _plain(ops: list[Operation]) -> list[Operation]:
    return [Operation(op="add_room", params={k: v for k, v in r.params.items() if k not in WISHES}) for r in ops if r.params["type"] in OLD]


def plan_wishes(plan: Plan, rooms: list[Operation], more: list[Operation], one_floor: bool = False) -> tuple[Plan, list[Operation], list[tuple[Operation, OpError]]] | None:
    """A house with rooms where the user wants them. When not everything fits, the smallest wishes are given up first, and each is reported."""
    left_out: list[tuple[Operation, OpError]] = []
    plan = plan.model_copy(update={"rooms": []})                  # the stairs come back with the rooms
    space = build.layout.no_space(plan)
    names, placed = _names(rooms), []
    own = {"own_bath": 6, "l_shape": 12, "balcony": 6}
    size = sum(math.prod(x[1] for x in compose.USES.get(r.params["type"]) or compose.SIZES.get(r.params["type"], ((0, 3600), (0, 4200)))) / 1e6
               + sum(n for k, n in own.items() if r.params.get(k)) for r in rooms if r.params["type"] != "parking")
    for r in rooms:                           # a wide car space takes the second car that a house this big needs
        if r.params["type"] == "parking" and r.params.get("wide") and "spaces" not in r.params and values.parking_needed(size * 1.6) > 1:
            r.params["spaces"] = 2

    began = time.monotonic()

    def attempt(now: Plan) -> Plan | None:
        if time.monotonic() - began > LONG:   # a plot too small for all this: the plain way of planning does the rest
            return None
        try:
            new, pinned = now.model_copy(deep=True), None
            for op in rooms:
                pinned = engine.add_room(new, engine.parse(op)) or pinned
            if not compose.wanted(new):
                new.scheme = {}
            engine._stairs(new)
            for op in more:                   # what stands in front of the house needs its ground
                try:
                    features.add_feature(new, engine.parse(op))
                    placed.append(op)
                except OpError:
                    pass
            build.rebuild(new, pinned)
            features.settle(new)
        except OpError:
            placed.clear()
            return None
        return new if new.scheme.get("floors") else None

    def give_up(key: str) -> bool:
        hit = [(i, r) for i, r in enumerate(rooms) if r.params.get(key)]
        for i, r in hit:
            left_out.append((Operation(op="change_room", params={"target": names[i], key: r.params[key]}), space))
            rooms[i] = Operation(op="add_room", params={k: v for k, v in r.params.items() if k != key} | ({"own_bath": True} if key == "l_shape" else {}))
        return bool(hit)

    lead: list[Operation] = []

    def upstairs() -> None:
        """The same rooms on two floors: one bedroom stays downstairs."""
        plan.floors = 2
        lead.append(Operation(op="set_floors", params={"floors": 2}))
        beds = [r for r in rooms if r.params["type"] == "bedroom"]
        for r in beds[1:] or beds:
            r.params["floor"] = 1
        if not any(r.params.get("own_bath") for r in beds[1:]) and len(beds) > 1:
            baths = [r for r in rooms if r.params["type"] == "bathroom"]
            if len(baths) > 1:
                baths[-1].params["floor"] = 1
            else:
                rooms.append(Operation(op="add_room", params={"type": "bathroom", "floor": 1}))
                names.append("bathroom_9")
        for r in rooms:
            if r.params["type"] in EXTRA and r.params["type"] != "sitout":
                r.params["floor"] = 1

    ground = Frame(plan.plot, 1, (0, 0))
    given = {i: r.params for i, r in enumerate(rooms) if r.params.get("w") and r.params.get("h")}
    for r in given.values():                  # real sizes in place of the usual ones
        kind = compose.USES.get(r["type"]) or compose.SIZES.get(r["type"], ((0, 3600), (0, 4200)))
        size += engine.to_m(r["w"], r.get("unit", "ft")) * engine.to_m(r["h"], r.get("unit", "ft")) - kind[0][1] * kind[1][1] / 1e6
    if plan.floors == 1 and not one_floor and size * 1.3e6 > ground.width * ground.depth:
        upstairs()                            # too much for one floor
    now = plan
    sizes = {i: (r.params.pop("w", None), r.params.pop("h", None), r.params.pop("unit", "ft")) for i, r in enumerate(rooms) if r.params.get("w") or r.params.get("h")}
    if sizes:                                 # exact sizes: all of them, or the largest, one way round or the other
        order = sorted(sizes, key=lambda i: -(sizes[i][0] or 1) * (sizes[i][1] or 1))
        for keep in dict.fromkeys((tuple(order), (), tuple(order[:2]), tuple(order[:1]))):
            best = None
            if not keep:                      # every size on two floors is better than one floor without them
                if plan.floors > 1 or one_floor:
                    continue
                upstairs()
                now, keep = plan, tuple(order)
            both = [(a, b) for b in (False, True) for a in (False, True)] if len(keep) > 1 else [(False, False), (True, False)]
            for first, rest in both:
                for i in keep:
                    w, h, unit = sizes[i]
                    rooms[i].params |= {"w": h, "h": w, "unit": unit} if (first if i == keep[0] else rest) else {"w": w, "h": h, "unit": unit}
                if (new := attempt(now)) and _exact(new, rooms):
                    cost = new.scheme.get("cost", 0)
                    if best is None or cost < best[0] - 100:
                        best = cost, new, [*lead, *(r.model_copy(deep=True) for r in rooms), *placed]
                placed.clear()
                for i in keep:
                    for k in ("w", "h", "unit"):
                        del rooms[i].params[k]
                if best and (best[0] < GOOD or time.monotonic() - began > LONG / 2) or time.monotonic() - began > LONG:
                    break
            if best:
                return best[1], best[2], left_out + [_too_large(names[i], sizes[i]) for i in sizes if i not in keep]
        left_out += [_too_large(names[i], x) for i, x in sizes.items()]
    if new := attempt(now):
        first = new, [*lead, *(r.model_copy(deep=True) for r in rooms), *placed], left_out
        if plan.floors == 1 and not one_floor and _squeezed(new):
            placed.clear()
            upstairs()
            now = plan
            if (new := attempt(now)) and not _squeezed(new):
                return new, [*lead, *rooms, *placed], left_out
        return first
    for r in rooms:
        if r.params.get("spaces") == 2 and r.params.get("wide"):
            del r.params["spaces"]
            if new := attempt(now):
                return new, [*lead, *rooms, *placed], left_out
    if give_up("l_shape") and (new := attempt(now)):
        return new, [*lead, *rooms, *placed], left_out
    now = now.model_copy(update={"scheme": {"loose": True}})
    if new := attempt(now):
        return new, [*lead, *rooms, *placed], left_out
    if plan.floors == 1 and not one_floor:    # one more floor is better than a house without the rooms
        upstairs()
        for loose in (False, True):
            now = plan.model_copy(update={"scheme": {"loose": loose}})
            if new := attempt(now):
                return new, [*lead, *rooms, *placed], left_out
    if give_up("balcony") and (new := attempt(now)):
        return new, [*lead, *rooms, *placed], left_out
    for _ in range(3):
        kinds = [r.params["type"] for r in rooms]
        gone = next((i for k in (*EXTRA, "dining", "pooja") for i, x in enumerate(kinds) if x == k), None)
        if gone is None:
            break
        left_out.append((rooms.pop(gone), space))
        names.pop(gone)
        if new := attempt(now):
            return new, [*lead, *rooms, *placed], left_out
    return None


def _squeezed(plan: Plan) -> bool:
    """Whether a room to live in came out narrow and long, so that a second floor makes a better house."""
    return any(min(r.w, r.h) < 2.7 or max(r.w, r.h) > 2.4 * min(r.w, r.h) for r in plan.rooms if r.type in ("hall", "bedroom") and not r.style.get("use"))


def _names(rooms: list[Operation]) -> list[str]:
    """The id each room will have."""
    seen: Counter = Counter()
    out = []
    for r in rooms:
        kind = r.params["type"]
        apart = kind in engine.OTHER
        kind = "passage" if kind in engine.PLAIN else engine.OTHER[kind][0] if apart else kind
        seen[kind, apart] += 1
        out.append(f"{kind}_{seen[kind, apart] + (engine.APART - 1 if apart else 0)}")
        for own, on in (("bathroom", r.params.get("own_bath") or r.params.get("l_shape")), ("passage", r.params.get("l_shape")), ("passage", r.params.get("balcony"))):
            seen[own, False] += bool(on)
    return out


def has_wishes(rooms: list[Operation], more: list[Operation]) -> bool:
    """Whether the house is planned around what the user said about its rooms, or around a lift. A house with many rooms is always planned that way: it is faster."""
    if any(op.op == "add_feature" and op.params.get("kind") == "lift" for op in more):
        return True
    return sum(op.params.get("count", 1) for op in rooms) > 11 or any(WISHES & op.params.keys() or op.params["type"] not in OLD for op in rooms)


def _exact(plan: Plan, rooms: list[Operation]) -> bool:
    """Whether every room has the size the user gave."""
    by = {r.id: r for r in plan.rooms}
    return all(not v or abs(got - engine.to_m(v, op.params.get("unit", "ft"))) < 0.02
               for rid, op in zip(_names(rooms), rooms) if (r := by.get(rid)) for v, got in ((op.params.get("w"), r.w), (op.params.get("h"), r.h)))


def _too_large(rid: str, size: tuple) -> tuple[Operation, OpError]:
    w, h, unit = size
    return (Operation(op="resize_room", params={"target": rid} | {k: v for k, v in (("w", w), ("h", h), ("unit", unit)) if v}),
            OpError(f"Not enough space for {' x '.join(f'{v:g}' for v in (w, h) if v)} {unit} with the other rooms."))


def plan_house(plan: Plan, ops: list[Operation], more: list[Operation] | None = None,
               one_floor: bool = False) -> tuple[Plan, list[Operation], list[tuple[Operation, OpError]]]:
    rooms, failed = [], []
    for op in _singles(ops):
        try:
            engine.parse(op)
            rooms.append(op)
        except OpError as e:
            failed.append((op, e))
    if has_wishes(rooms, more or []):
        asked = [op.model_copy(deep=True) for op in rooms]
        if out := plan_wishes(plan, [op.model_copy(deep=True) for op in rooms], more or [], one_floor):
            new, used, left = out
            new.version = plan.version + 1
            return new, used, failed + left
        space = build.layout.no_space(plan)
        failed += [(op, space) for op in asked if op.params["type"] not in OLD]
        rooms = [op for op in _plain(asked) if op.params["type"] != "stair" or plan.floors == 1]
    dropped: list[Operation] = []
    wish, plan = plan.stairs, plan.model_copy(update={"stairs": None})
    while rooms:
        found = _best(plan, rooms)
        if found:
            new, used = found
            if wish and new.terrace.stairs != wish:
                try:
                    new = _chosen(plan, used, wish)
                except OpError as e:          # the rooms matter more than where the stairs to the terrace are
                    failed = [*failed, (Operation(op="set_terrace_stairs", params={"place": wish}), e)]
            elif wish:
                new.stairs = wish
            new.version = plan.version + 1
            space = build.layout.no_space(plan)
            return new, _joined(used), failed + [(op, space) for op in _joined(dropped)]
        last = _least_needed(rooms)
        rooms = [r for r in rooms if r is not last]
        dropped.insert(0, last)
    return plan, [], failed + [(op, build.layout.no_space(plan)) for op in _joined(dropped)]


def _least_needed(rooms: list[Operation]) -> Operation:
    """The room to leave out next: extras first, then second bathrooms and bedrooms, and the hall last of all."""
    kinds = [r.params["type"] for r in rooms]
    for kind in ("pooja", "dining"):
        if kind in kinds:
            return rooms[kinds.index(kind)]
    for kind in ("bathroom", "bedroom"):
        if kinds.count(kind) > 1:
            return rooms[len(kinds) - 1 - kinds[::-1].index(kind)]
    return max(rooms, key=lambda r: LAST.index(r.params["type"]) if r.params["type"] in LAST else 0)
