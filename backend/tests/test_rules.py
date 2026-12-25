"""Every rule has at least one passing and one failing plan."""
import pytest
from app.ops.engine import apply_all
from app.rules import values
from app.rules.tn_residential import RULES, run_all
from test_ops import BASE


@pytest.fixture
def home(make, op):
    return apply_all(make(), [op(n, **p) for n, p in BASE])


def get(plan, rid):
    return next(c for c in run_all(plan) if c.rule_id == rid)


def shift(plan, dx, dy):
    for w in plan.walls:
        w.x, w.y = w.x + dx, w.y + dy


BREAK = {
    "TN-SETBACK-FRONT": lambda p: shift(p, 0, 0.1),
    "TN-SETBACK-SIDE": lambda p: shift(p, -0.1, 0),
    "TN-SETBACK-REAR": lambda p: shift(p, 0, -9),
    "TN-FSI": lambda p: (setattr(p.plot, "depth_m", 5.0), setattr(p.plot, "width_m", 5.0)),
    "TN-FLOORS": lambda p: setattr(p, "floors", 4),
    "TN-HEIGHT": lambda p: setattr(p, "floors", 5),
    "TN-PARKING": lambda p: setattr(next(r for r in p.rooms if r.type == "parking"), "type", "pooja"),
    "TN-ROOM-SIZE": lambda p: setattr(p.rooms[0], "w", 1.0),
    "TN-VENTILATION": lambda p: p.windows.clear(),
    "TN-STAIRS": lambda p: setattr(p.terrace.outside, "riser", 0.2) if p.terrace.outside else [setattr(r, "w", 1.2) for r in p.rooms if r.type == "stair"],
    "TN-PARAPET": lambda p: setattr(p.terrace, "parapet_height", 0.9),
    "BR-ACCESS": lambda p: p.doors.clear(),
}


@pytest.mark.parametrize("rid", [r.id for r in RULES if r.id != "TN-COVERAGE"])
def test_pass_then_fail(home, rid):
    assert get(home, rid).status == "PASS"
    BREAK[rid](home)
    c = get(home, rid)
    assert c.status == ("WARN" if rid == "BR-ACCESS" else "FAIL")
    assert c.source


def test_missing_value_is_unknown_never_pass(home, monkeypatch):
    assert get(home, "TN-COVERAGE").status == "UNKNOWN"
    v = values.load()
    monkeypatch.setitem(v, "max_coverage_pct", {**v["max_coverage_pct"], "value": 90})
    assert get(home, "TN-COVERAGE").status == "PASS"
    monkeypatch.setitem(v, "max_coverage_pct", {**v["max_coverage_pct"], "value": 10})
    assert get(home, "TN-COVERAGE").status == "FAIL"


@pytest.mark.parametrize("road,gap", [(9.0, 1.5), (9.01, 3.0), (18.0, 3.0), (18.1, 4.5), (30.5, 4.5), (31, 6.0)])
def test_front_gap_steps(make, road, gap):
    p = make()
    p.plot.road_width_m = road
    assert values.front_setback(p.plot) == gap


@pytest.mark.parametrize("width,floors,want", [(9, 1, (1.0, True)), (9.1, 1, (1.0, False)), (6, 3, (1.0, True)), (8, 3, (1.5, True)), (10, 3, (1.5, False))])
def test_side_gap_steps(make, width, floors, want):
    p = make()
    p.plot.width_m = width
    assert values.side_setback(p.plot, floors) == want


@pytest.mark.parametrize("area,cars", [(50, 0), (60, 1), (75, 1), (100, 1), (150, 2), (230, 3)])
def test_parking_steps(area, cars):
    assert values.parking_needed(area) == cars


def test_geometry_and_rules_are_fast(make, op):
    import time
    start = time.perf_counter()
    p = apply_all(make(), [op(n, **k) for n, k in BASE])
    run_all(p)
    assert (time.perf_counter() - start) / len(BASE) < 0.3
