"""Every house has a terrace, and stairs that really reach it."""
import pytest
from app.ai.parser import parse_message
from app.geometry import build, terrace
from app.geometry.plot import OPPOSITE, zone
from app.interior.design import design
from app.ops.engine import apply_batch
from app.rules import values
from app.schemas.plan import Plan

PLOTS = [(30, 40, "N"), (30, 40, "E"), (40, 60, "W"), (40, 40, "S"), (60, 40, "E"), (30, 50, "N"), (25, 50, "N")]
ASKS = ["1BHK with one bathroom", "2BHK with one bathroom and car parking", "3BHK with two bathrooms, ground plus one"]


def talk(plan, *messages):
    for m in messages:
        plan, _, failed = apply_batch(plan, [o for o in parse_message(m, plan, None, "en") if o.op != "ask_clarification"])
        assert not failed, failed
    return plan


def touch(a, b, e=0.002):
    return a[0] < b[0] + b[2] - e and b[0] < a[0] + a[2] - e and a[1] < b[1] + b[3] - e and b[1] < a[1] + a[3] - e


def check(plan):
    t = plan.terrace
    top = [w for w in plan.walls if w.floor == plan.floors - 1]
    assert abs(t.x - min(w.x for w in top)) < 1e-6 and abs(t.x + t.w - max(w.x + w.w for w in top)) < 1e-6
    assert 1.2 <= t.parapet_height <= 1.5
    if t.stairs == "inside":
        head, under = next(r for r in plan.rooms if r.id == terrace.HEAD), next(r for r in plan.rooms if r.type == "stair" and r.floor == plan.floors - 1)
        assert (head.x, head.y, head.w, head.h, head.floor) == (under.x, under.y, under.w, under.h, plan.floors)
        assert [d for d in plan.doors if d.room == head.id and d.to is None]
    if t.stairs == "outside":
        s = t.outside
        box = (s.x, s.y, s.w, s.h)
        p = plan.plot
        # behind the line where a house may stand, or 0.5 m clear of a side boundary and 1 m of the rear one
        z, road = zone(p, plan.floors), p.road_sides[0]
        gaps = {"W": (s.x, z["x"]), "S": (s.y, z["y"]), "E": (p.width_m - s.x - s.w, p.width_m - z["x"] - z["w"]),
                "N": (p.depth_m - s.y - s.h, p.depth_m - z["y"] - z["h"])}
        for side, (gap, setback) in gaps.items():
            assert gap >= min(setback, 1 if side in (road, OPPOSITE[road]) else 0.5) - 0.002, side
        assert not any(touch(box, (w.x, w.y, w.w, w.h)) for w in plan.walls)
        # one step is never taller than the rule, from the ground up to the terrace
        heights = sorted({z for *_, z in [*s.steps, *s.wedges]})
        ground = -values.PLINTH
        assert all(0 < b - a <= 0.19 for a, b in zip([ground, *heights], heights))
        assert abs(heights[-1] - plan.floors * values.FLOOR_HEIGHT) < 0.002
        assert s.width >= 0.75 and s.going >= 0.25 and s.most_risers <= 15
        # the parapet is open where the steps arrive, and only there
        flat = s.wall in "NS"
        a, b = s.arrive
        edge = {"W": t.x, "S": t.y, "E": t.x + t.w - 0.115, "N": t.y + t.h - 0.115}[s.wall]
        lo, hi = max(a, (t.x if flat else t.y) + 0.115), min(b, (t.x + t.w if flat else t.y + t.h) - 0.115)      # a corner of the parapet may stand in it
        assert hi - lo >= 0.68
        gate = (lo, edge, hi - lo, 0.115) if flat else (edge, lo, 0.115, hi - lo)
        assert not any(touch(gate, q) for q in t.parapet)
        assert t.x - 1e-6 <= gate[0] and gate[0] + gate[2] <= t.x + t.w + 1e-6 and t.y - 1e-6 <= gate[1] and gate[1] + gate[3] <= t.y + t.h + 1e-6
        # nobody walks through an opening on the way up
        for r in plan.rooms:
            for o in [*plan.doors, *plan.windows]:
                if o.room == r.id and o.wall == s.wall and build.is_outer(plan, r, o.wall):
                    x, y, w, h = build.opening_rect(plan, o)
                    lo, hi = (x, x + w) if flat else (y, y + h)
                    n, m = (s.x, s.x + s.w) if flat else (s.y, s.y + s.h)
                    assert hi <= n + 0.002 or lo >= m - 0.002, o.id


@pytest.mark.parametrize("w, d, side", PLOTS)
@pytest.mark.parametrize("ask", ASKS)
def test_every_house_has_a_terrace_and_a_way_up(make, w, d, side, ask):
    plan = talk(make(w, d, side), ask)
    assert plan.terrace and plan.terrace.stairs != "none"
    check(plan)
    assert design(plan)


@pytest.mark.parametrize("ask", ["put the stairs outside the house", "stairs inside", "outside", "inside please"])
def test_the_user_can_choose(make, ask):
    plan = talk(make(40, 60, "E"), "2BHK with one bathroom", ask)
    want = "outside" if "outside" in ask else "inside"
    assert plan.stairs == want and plan.terrace.stairs == want
    check(plan)


def test_a_choice_can_be_changed_back(make):
    plan = talk(make(40, 60, "E"), "2BHK with one bathroom", "stairs inside", "stairs outside")
    assert plan.terrace.stairs == "outside" and not any(r.type == "stair" for r in plan.rooms)
    check(plan)


def test_an_older_saved_plan_gets_a_terrace_and_nothing_moves(make):
    for ask in ASKS:
        plan = talk(make(40, 60, "N"), ask)
        old = Plan(**plan.model_dump())
        old.terrace = None
        old.rooms = [r for r in old.rooms if r.id != terrace.HEAD]
        old.doors = [x for x in old.doors if x.room != terrace.HEAD]
        old.walls = [x for x in old.walls if x.floor < old.floors]
        was = [r.model_dump() for r in old.rooms]
        terrace.add(old)
        assert old.terrace and [r.model_dump() for r in old.rooms if r.id != terrace.HEAD] == was
        check(old)


def test_the_tank_is_clear_of_the_way_up(make):
    plan = talk(make(40, 60, "E"), "2BHK with one bathroom")
    tank = next(m for m in design(plan).plumbing.marks if m.kind == "tank")
    t, s = plan.terrace, plan.terrace.outside
    a, b = s.arrive
    x, y = {"W": (t.x, None), "E": (t.x + t.w, None), "S": (None, t.y), "N": (None, t.y + t.h)}[s.wall]
    dx = abs(tank.x / 1000 - x) if x is not None else max(a - tank.x / 1000, tank.x / 1000 - b)
    dy = abs(tank.y / 1000 - y) if y is not None else max(a - tank.y / 1000, tank.y / 1000 - b)
    assert max(dx, dy) >= 1.4
