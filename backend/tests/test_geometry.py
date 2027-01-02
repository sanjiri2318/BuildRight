"""The promise behind every number on screen: parts add up to the millimetre and nothing clashes."""
import itertools
import pytest
from hypothesis import given, settings, strategies as st
from app.geometry import build, metrics
from app.geometry.plot import zone, zone_mm
from app.rules import values
from app.schemas.plan import FT, OpError, Plan, Plot, Room

KINDS = ["hall", "bedroom", "kitchen", "dining", "bathroom", "parking", "pooja"]


def mm(v):
    n = round(v * 1000)
    assert abs(v * 1000 - n) < 1e-6, f"{v} is not a whole millimetre"
    return n


def box(o):
    return mm(o.x), mm(o.y), mm(o.w), mm(o.h)


def clash(a, b):
    return a[0] < b[0] + b[2] and b[0] < a[0] + a[2] and a[1] < b[1] + b[3] and b[1] < a[1] + a[3]


def check_sound(p: Plan):
    zx, zy, zw, zh = zone_mm(p.plot, p.floors)
    for f in range(p.floors):
        rooms = [box(r) for r in p.rooms if r.floor == f]
        walls = [box(w) for w in p.walls if w.floor == f]
        solid = rooms + walls
        for a, b in itertools.combinations(solid, 2):
            assert not clash(a, b)
        x, y, w, h = (mm(v) for v in metrics.footprint(p, f))
        assert zx <= x and zy <= y and x + w <= zx + zw and y + h <= zy + zh
        assert sum(r[2] * r[3] for r in solid) == w * h       # rooms and walls fill the house exactly
        openings = []
        for o in [*p.doors, *p.windows]:
            room = next(r for r in p.rooms if r.id == o.room)
            if room.floor == f:
                rect = tuple(mm(v) for v in build.opening_rect(p, o))
                assert any(rect[0] >= b[0] and rect[1] >= b[1] and rect[0] + rect[2] <= b[0] + b[2]
                           and rect[1] + rect[3] <= b[1] + b[3] for b in walls), f"{o.id} is not inside one wall"
                openings.append(rect)
        pillars = [box(c) for c in p.columns if c.top_floor >= f]
        for a, b in itertools.combinations(openings, 2):
            assert not clash(a, b)
        for o, c in itertools.product(openings, pillars):
            assert not clash(o, c)
        for c in pillars:
            assert any(clash(c, w) for w in walls)            # every pillar stands in a wall on every floor
            assert x <= c[0] and y <= c[1] and c[0] + c[2] <= x + w and c[1] + c[3] <= y + h
    v = values.load()["min_rooms"]
    for r in p.rooms:
        if r.type in ("hall", "bedroom", "dining"):
            assert r.w * r.h >= v["habitable"]["area_sqm"] - 1e-6 and min(r.w, r.h) >= v["habitable"]["width_m"]


@settings(max_examples=125, deadline=None, derandomize=True)
@given(st.sampled_from("NSEW"), st.integers(20, 90), st.integers(25, 90), st.sampled_from([20, 30, 60]),
       st.lists(st.tuples(st.sampled_from(KINDS), st.integers(0, 1)), min_size=1, max_size=9), st.integers(1, 2))
@pytest.mark.parametrize("seed", range(8))
def test_random_plans_are_exact(seed, side, w, d, road, kinds, floors):
    p = Plan(plot=Plot(width_m=(w + seed / 7) * FT, depth_m=d * FT, road_sides=[side], road_width_m=road * FT), floors=floors)
    for i, (k, f) in enumerate(kinds):
        p.rooms.append(Room(id=f"{k}_{i}", type=k, floor=0 if k == "parking" else min(f, floors - 1)))
    if floors == 2:
        p.rooms += [Room(id=f"stair_{f}", type="stair", floor=f) for f in range(2)]
    try:
        build.rebuild(p)
    except OpError:
        return
    check_sound(p)


def test_hand_calculations(make):
    p = make(30, 40)
    assert metrics.plot_area(p) == pytest.approx(111.48, abs=0.01)
    # 30 ft road is 9.144 m, above 9 m, so the front gap is 3 m; the plot is wider than 9 m, so 1 m each side; no rear gap
    assert zone(p.plot) == {"x": 1.0, "y": 0.0, "w": 7.144, "h": 9.192}


def test_stairs_line_up(make, op):
    from app.ops.engine import apply_all
    p = apply_all(make(30, 50, "S", 25), [op("set_floors", floors=2), op("add_room", type="hall"), op("add_room", type="kitchen"),
                                          op("add_room", type="bedroom", count=2, floor=1)])
    steps = [r for r in p.rooms if r.type == "stair"]
    assert [r.floor for r in steps] == ([0, 1, 2] if p.terrace.stairs == "inside" else [0, 1])      # the last one opens on the terrace
    assert len({box(r) for r in steps}) == 1
    check_sound(p)


@pytest.mark.parametrize("road", "NSEW")
def test_no_door_opens_on_to_the_steps(make, op, road):
    from app.ops.engine import apply_all
    p = apply_all(make(40, 60, road), [op("set_floors", floors=2), op("add_room", type="hall"), op("add_room", type="kitchen"),
                                       op("add_room", type="bedroom", count=2, floor=1), op("add_room", type="bathroom", floor=1)])
    stairs = {r.id: r for r in p.rooms if r.type == "stair"}
    assert len({r.foot for r in stairs.values()}) == 1 and all(r.foot for r in stairs.values())
    ways = [d for d in p.doors if d.kind == "door" and {d.room, d.to} & set(stairs)]
    assert ways
    for d in ways:
        s = stairs.get(d.room) or stairs[d.to]
        x, y, w, h = build.opening_rect(p, d)
        gap = {"S": y + h - s.y, "N": s.y + s.h - y, "W": x + w - s.x, "E": s.x + s.w - x}[s.foot]
        assert gap <= (s.h if s.foot in "NS" else s.w) - 2.9 + 1e-6, (d.id, s.foot)      # 2.9 m: a flight and the landing half way


@pytest.mark.parametrize("size,side,text", [((50, 70), "S", "3bhk two floors with car parking and garden"), ((30, 40), "N", "5bhk 3 floors with balconies"),
                                            ((30, 50), "S", "5bhk 3 floors with balconies")])
def test_no_open_roof_without_a_way_to_it(make, size, side, text):
    """What an upper floor leaves free of the floor below is an open terrace with a door, in new houses and in those saved before."""
    from app.ai import interpreter
    from app.geometry import decks
    from app.ops.engine import apply_batch
    plan = make(*size, side)
    plan, *_ = apply_batch(plan, [o for o in interpreter.interpret(text, plan, None, "en") if o.op not in ("note", "ask_clarification")])
    check_sound(plan)
    assert plan.decks and all(k.door and k.room for k in plan.decks)
    saved = plan.model_copy(deep=True)
    saved.doors, saved.decks = [d for d in saved.doors if "_deck" not in d.id], None
    decks.add(saved)
    assert saved.decks == plan.decks and {d.id for d in saved.doors} == {d.id for d in plan.doors}
    check_sound(saved)
