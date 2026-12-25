"""Whole houses asked for in one message."""
import pytest
from app.ai.parser import parse_message
from app.ops.engine import apply_batch
from app.rules.tn_residential import run_all
from test_geometry import check_sound


def ask(plan, text):
    ops = [o for o in parse_message(text, plan, None, "en") if o.op != "ask_clarification"]
    plan, done, failed = apply_batch(plan, ops)
    check_sound(plan)
    return plan, done, failed, {c.rule_id for c in run_all(plan) if c.status in ("FAIL", "WARN")}


def kinds(plan, floor):
    return sorted(r.type for r in plan.rooms if r.floor == floor and not r.auto)


@pytest.mark.parametrize("w,d,side,road", [(30, 40, "N", 30), (30, 40, "S", 30), (40, 60, "W", 30), (25, 50, "N", 20), (24, 60, "N", 30)])
def test_a_house_over_two_floors_passes_every_check(make, w, d, side, road):
    plan, _, failed, faults = ask(make(w, d, side, road), "3BHK with two bathrooms, ground plus one")
    assert not failed and faults <= {"TN-PARKING"}         # no parking was asked for
    assert "bedroom" in kinds(plan, 1) and "hall" in kinds(plan, 0) and "kitchen" in kinds(plan, 0)


@pytest.mark.parametrize("side", "NS")
def test_two_floors_with_a_car_on_a_30_by_40_plot(make, side):
    plan, _, failed, faults = ask(make(30, 40, side, 30), "3BHK with two bathrooms, ground plus one, with car parking")
    assert not failed and not faults
    assert kinds(plan, 0).count("parking") == 1 and any(d.kind == "gate" for d in plan.doors)


def test_floor_named_by_the_user_is_kept(make):
    plan, _, failed, _ = ask(make(40, 60), "3BHK with two bathrooms on the ground floor")
    assert not failed and plan.floors == 1 and kinds(plan, 0).count("bedroom") == 3


def test_extras_are_left_out_first(make):
    plan, _, failed, _ = ask(make(25, 35, "N", 30), "2BHK, dining, pooja and one bathroom")
    assert failed and {"hall", "kitchen", "bedroom", "bathroom"} <= set(kinds(plan, 0))
    assert {"dining", "pooja"} <= {op.params["type"] for op, _ in failed} and "Not enough space" in str(failed[0][1])


def test_a_room_goes_upstairs_when_the_ground_is_full(make):
    plan, *_ = ask(make(30, 40, "N", 30), "3BHK with two bathrooms, ground plus one, with car parking")
    before = len(plan.rooms)
    for _ in range(6):
        plan, _, failed, _ = ask(plan, "add another bathroom")
        if failed:
            break
    assert len(plan.rooms) > before and kinds(plan, 1).count("bathroom") >= 2


def test_bigger_grows_one_way_when_space_is_tight(make):
    plan, *_ = ask(make(30, 40, "N", 30), "2BHK with one bathroom and car parking")
    old = next(r for r in plan.rooms if r.type == "kitchen")
    new, _, failed, _ = ask(plan, "make the kitchen bigger")
    now = next(r for r in new.rooms if r.type == "kitchen")
    assert failed or now.w * now.h > old.w * old.h


def poor(plan):
    return next(c for c in run_all(plan) if c.rule_id == "BR-ACCESS")


def talk(plan, *messages):
    for m in messages:
        plan, _, failed = apply_batch(plan, [o for o in parse_message(m, plan, None, "en") if o.op != "ask_clarification"])
        assert not failed
    return plan


@pytest.mark.parametrize("w, d, side, message", [
    (30, 40, "N", "2BHK with car parking, bathroom attached to bedroom 1"),
    (30, 50, "E", "2BHK with car parking and a pooja room, one bathroom"),
    (40, 60, "W", "3BHK with two bathrooms and car parking"),
    (40, 40, "S", "2BHK with two bathrooms and car parking"),
    (60, 40, "W", "3BHK with two bathrooms and car parking"),
])
def test_bedrooms_open_from_the_hall_or_a_passage(make, w, d, side, message):
    plan = talk(make(w, d, side), message)
    assert poor(plan).status == "PASS", poor(plan).targets
    kinds = {r.id: r.type for r in plan.rooms}
    for r in plan.rooms:
        if r.type == "bedroom":
            ways = {kinds.get(d.to if d.room == r.id else d.room) for d in plan.doors if r.id in (d.room, d.to)}
            assert ways & {"hall", "passage", "dining", "stair"}, (r.id, ways)


def test_a_bedroom_behind_the_kitchen_or_car_is_reported(make):
    """Too much for this plot on one floor, so the check has to say so."""
    plan = talk(make(30, 40, "N"), "2BHK with car parking and a pooja room", "add a bathroom attached to bedroom 1")
    assert poor(plan).status == "WARN" and poor(plan).hint == "through"
    assert any(t.startswith("bedroom") for t in poor(plan).targets)


def test_the_car_door_does_not_replace_another_door(make):
    plan = talk(make(40, 60, "W"), "2BHK two bathrooms and car parking")
    assert len({d.id for d in plan.doors}) == len(plan.doors)
    kinds = {r.id: r.type for r in plan.rooms}
    for p in (r for r in plan.rooms if r.type == "passage"):
        ways = [kinds.get(d.to if d.room == p.id else d.room) for d in plan.doors if p.id in (d.room, d.to)]
        assert set(ways) & {"hall", "passage", "dining", "stair"}, ways
