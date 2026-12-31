"""Areas and reachability."""
from ..schemas.plan import Plan, Room


def footprint(plan: Plan, floor: int = 0) -> tuple[float, float, float, float] | None:
    """Outer face of the walls: x, y, w, h."""
    walls = [w for w in plan.walls if w.floor == floor]
    if not walls:
        return None
    x, y = min(w.x for w in walls), min(w.y for w in walls)
    return x, y, max(w.x + w.w for w in walls) - x, max(w.y + w.h for w in walls) - y


def built_area(plan: Plan, floor: int | None = None) -> float:
    total = 0.0
    for f in range(plan.floors) if floor is None else [floor]:
        box = footprint(plan, f)
        total += box[2] * box[3] if box else 0
    return total


def plot_area(plan: Plan) -> float:
    return plan.plot.width_m * plan.plot.depth_m


def coverage_pct(plan: Plan) -> float:
    return built_area(plan, 0) / plot_area(plan) * 100


def fsi(plan: Plan) -> float:
    return built_area(plan) / plot_area(plan)


def dwelling_area(plan: Plan) -> float:
    return built_area(plan) - sum(r.w * r.h for r in plan.rooms if r.type == "parking")


NO_WALK_THROUGH = {"bedroom", "bathroom", "parking", "pooja"}


def _reached(plan: Plan, closed: set[str]) -> set[str]:
    """Rooms you can get to from outside without walking through any kind of room in closed."""
    kinds = {r.id: r.type for r in plan.rooms}
    links: dict[str, set[str]] = {r: set() for r in kinds}
    seen: set[str] = set()
    ground = {r.id for r in plan.rooms if r.floor == 0}
    for d in plan.doors:
        if d.to is None:
            if d.room in ground:              # the door on the terrace is not a way in
                seen.add(d.room)
        else:
            links[d.room].add(d.to)
            links[d.to].add(d.room)
    stairs = {r for r, kind in kinds.items() if kind == "stair"}
    for a in stairs:
        links[a] |= stairs - {a}
    queue = list(seen)
    while queue:
        here = queue.pop()
        for n in (set() if kinds[here] in closed else links[here] - seen):
            seen.add(n)
            queue.append(n)
    return seen


def unreachable(plan: Plan) -> list[Room]:
    """Rooms with no way in from outside."""
    seen = _reached(plan, set())
    return [r for r in plan.rooms if r.id not in seen]


def poorly_reached(plan: Plan) -> list[Room]:
    """Rooms you can only get to through a room that is not a way through, such as a bedroom or the car space.
    Bedrooms and bathrooms should not open only from the kitchen either."""
    usual, quiet = _reached(plan, NO_WALK_THROUGH), _reached(plan, NO_WALK_THROUGH | {"kitchen"})
    return [r for r in plan.rooms if r.id not in (quiet if r.type in ("bedroom", "bathroom") else usual) and not (r.type == "passage" and r.attached_to)]


def opens_from(plan: Plan, r: Room, kind: str) -> bool:
    kinds = {q.id: "bedroom" if q.type == "passage" and q.attached_to else q.type for q in plan.rooms}      # a dressing corner is part of the bedroom
    return any(kind == kinds.get(d.to if d.room == r.id else d.room) for d in plan.doors if r.id in (d.room, d.to))
