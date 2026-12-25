"""Plans a new house as a whole: which rooms go on which floor, and what to leave out when not everything fits."""
from ..geometry import build
from ..rules.tn_residential import run_all
from ..schemas.operations import Operation
from ..schemas.plan import OpError, Plan
from . import engine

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


def plan_house(plan: Plan, ops: list[Operation]) -> tuple[Plan, list[Operation], list[tuple[Operation, OpError]]]:
    rooms, failed = [], []
    for op in _singles(ops):
        try:
            engine.parse(op)
            rooms.append(op)
        except OpError as e:
            failed.append((op, e))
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
