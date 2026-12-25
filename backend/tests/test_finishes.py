"""Colours, tiles, wall designs and the lights that go with them."""
import re
import pytest
from app.ai.parser import parse_message
from app.interior import catalog, finishes
from app.interior.design import design
from app.interior.view import view
from app.ops.engine import apply_all, apply_batch
from app.rules.tn_residential import run_all
from app.schemas.operations import Operation


@pytest.fixture
def plan(make):
    p = make(40, 60, "E")
    out, _, failed = apply_batch(p, [o for o in parse_message("3BHK with two bathrooms, dining, pooja and parking", p, None, "en") if o.op != "ask_clarification"])
    assert not failed
    return out


def run(plan, op, **params):
    return apply_all(plan, [Operation(op=op, params=params)])


def shape(plan):
    return [(r.id, r.x, r.y, r.w, r.h) for r in plan.rooms], [w.model_dump() for w in plan.walls], [d.model_dump() for d in plan.doors]


def test_every_colour_set_is_offered_and_works(plan):
    offered = view(plan, "en")["paints"]
    assert [p["id"] for p in offered] == list(finishes.PAINTS) and len(offered) == 12
    for p in offered:
        done = run(plan, "set_finish", paint=p["id"])
        assert done.finish.paint == p["id"] and done.finish.outer == p["outer"]
        assert all(re.fullmatch(r"#[0-9a-f]{6}", p[k]) for k in finishes.COLOURS)
        assert shape(done) == shape(plan)                              # colours move nothing


def test_one_colour_can_be_changed_after_a_set(plan):
    done = run(run(plan, "set_finish", paint="mint"), "set_finish", outer="#112233")
    assert done.finish.outer == "#112233" and done.finish.trim == finishes.PAINTS["mint"][2]


@pytest.mark.parametrize("part", finishes.HOUSE)
def test_choices_for_the_outside(plan, part):
    for value in finishes.HOUSE[part]:
        assert getattr(run(plan, "set_finish", **{part: value}).finish, part) == value


@pytest.mark.parametrize("part", ["floor", "feature", "walltiles", "lights"])
def test_every_tile_and_design_can_be_chosen_in_every_room(plan, part):
    types, choices = catalog.STYLES[part]
    for room in [r for r in plan.rooms if r.type in types]:
        for value in choices:
            done = run(plan, "set_style", part=part, choice=value, room=room.id)
            assert next(c["value"] for c in view(done, "ta")["choices"][room.id] if c["part"] == part) == value
            assert shape(done) == shape(plan)


def test_simple_lights_take_the_extra_ones_away(plan):
    kinds = {p.kind for p in design(plan).electrical.points}
    assert {"downlight", "cove", "wall_light", "porch"} <= kinds
    plain = design(run(plan, "set_style", part="lights", choice="simple")).electrical.points
    assert not any(p.kind in ("downlight", "cove") or p.kind == "wall_light" and p.use == "general" for p in plain)      # those over a mirror or a stove stay
    assert any(p.kind == "light" for p in plain)


@pytest.mark.parametrize("w, d, side", [(40, 60, "N"), (30, 40, "E"), (30, 50, "S"), (40, 60, "S")])
def test_no_switchboard_is_behind_the_tv_or_a_bed(make, w, d, side):
    p = make(w, d, side)
    p, _, _ = apply_batch(p, [o for o in parse_message("1BHK with one bathroom", p, None, "en") if o.op != "ask_clarification"])
    fit = design(p)
    for i in fit.items:
        if i.spot.kind not in ("tv", "bed"):
            continue
        for b in fit.electrical.boards:
            if b.room == i.room.id and b.wall == i.spot.wall and (i.spot.kind == "tv" or b.kind == "bedside"):      # the board by the door is above the head board
                assert not any(x0 < b.x < x1 if b.wall in "NS" else y0 < b.y < y1 for x0, y0, x1, y1 in i.spot.bodies), (b.id, i.id)


def test_the_plan_says_so_when_no_stairs_fit(make):
    p = make(25, 50, "S")
    p, _, _ = apply_batch(p, [o for o in parse_message("2BHK with two bathrooms and car parking", p, None, "en") if o.op != "ask_clarification"])
    assert p.terrace
    if p.terrace.stairs == "none":
        assert next(c for c in run_all(p) if c.rule_id == "TN-STAIRS").status == "WARN"
