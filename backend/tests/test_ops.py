import json
from pathlib import Path
import pytest
from app.ops.engine import apply, apply_all
from app.schemas.plan import FT, OpError
from test_geometry import check_sound

BASE = [("add_room", {"type": "hall"}), ("add_room", {"type": "kitchen"}), ("add_room", {"type": "dining"}),
        ("add_room", {"type": "bedroom", "count": 2}), ("add_room", {"type": "bathroom", "attached_to": "bedroom_1"}),
        ("add_room", {"type": "parking"})]


@pytest.fixture
def home(make, op):
    return apply_all(make(), [op(n, **p) for n, p in BASE])


def get(p, rid):
    return next(r for r in p.rooms if r.id == rid)


@pytest.mark.parametrize("w,h", [(11, None), (None, 9.5), (12, 11), (10.25, 10)])
def test_resize_is_exact(home, op, w, h):
    p = apply(home, op("resize_room", target="kitchen_1", **{k: v for k, v in (("w", w), ("h", h)) if v}))
    k = get(p, "kitchen_1")
    for asked, got in ((w, k.w), (h, k.h)):
        if asked:
            assert got == round(asked * FT, 3)
    check_sound(p)


def test_attached_bathroom_opens_from_its_bedroom(home):
    assert next(d for d in home.doors if d.room == "bathroom_1").to == "bedroom_1"


def test_swap_move_near(home, op):
    a, b = get(home, "kitchen_1"), get(home, "dining_1")
    p = apply(home, op("swap_rooms", a="kitchen_1", b="dining_1"))
    assert (get(p, "kitchen_1").x < get(p, "dining_1").x) != (a.x < b.x)
    q = apply(p, op("move_room", target="kitchen_1", side="N"))
    assert get(q, "kitchen_1").y > get(p, "dining_1").y
    r = apply(home, op("add_room", type="pooja", near="kitchen_1"))
    for plan in (p, q, r):
        check_sound(plan)


def test_doors_and_windows(home, op):
    p = apply(home, op("set_door_swing", door="door_bedroom_1", hinge="right", swing="out"))
    d = next(d for d in p.doors if d.id == "door_bedroom_1")
    assert (d.hinge, d.swing) == ("right", "out")
    p = apply(p, op("move_door", door="door_bedroom_1", offset=4))
    d = next(d for d in p.doors if d.id == "door_bedroom_1")
    assert d.offset == round(4 * FT, 3) and not d.auto and d.swing == "out"
    p = apply(p, op("add_window", room="hall_1", wall="N", width=3))
    p = apply(p, op("add_door", room="kitchen_1", wall="N"))
    check_sound(p)
    with pytest.raises(OpError):
        apply(p, op("add_window", room="hall_1", wall="S"))
    with pytest.raises(OpError):
        apply(p, op("move_door", door="door_bedroom_1", offset=0))


@pytest.mark.parametrize("name,params", [
    ("remove_room", {"target": "nope"}), ("add_room", {"type": "helipad"}), ("resize_room", {"target": "kitchen_1"}),
    ("resize_room", {"target": "kitchen_1", "w": 200}), ("set_floors", {"floors": 9}), ("fly", {}),
    ("add_room", {"type": "bedroom", "floor": 1}), ("move_room", {"target": "kitchen_1"}), ("rename_room", {"target": "hall_1", "label": ""}),
    ("add_room", {"type": "bedroom", "surprise": 1}), ("set_plot", {"width": 500, "depth": 40, "road_width": 30, "road_sides": ["N"]})])
def test_bad_operations_change_nothing(home, op, name, params):
    before = home.model_dump_json()
    with pytest.raises(OpError):
        apply(home, op(name, **params))
    assert home.model_dump_json() == before


def test_too_big_says_what_fits(home, op):
    with pytest.raises(OpError, match="largest that fits is about"):
        apply(home, op("resize_room", target="bedroom_1", w=34))


def sessions():
    """Twenty saved sessions: five edits on four plots."""
    edits = [[], [("resize_room", {"target": "hall_1", "delta": 1})], [("remove_room", {"target": "dining_1"})],
             [("swap_rooms", {"a": "bedroom_1", "b": "bedroom_2"})],
             [("set_floors", {"floors": 2}), ("add_room", {"type": "bedroom", "floor": 1})]]
    for (w, d, side, road), edit in ((a, e) for a in [(40, 60, "N", 30), (60, 40, "E", 25), (50, 50, "S", 20), (45, 70, "W", 25)] for e in edits):
        yield f"{w}x{d}{side}-{edit[-1][0] if edit else 'base'}", (w, d, side, road), BASE + edit


def test_replay_matches_snapshots(make, op):
    path = Path(__file__).parent / "snapshots.json"
    got = {}
    for name, plot, ops in sessions():
        p = apply_all(make(*plot), [op(n, **k) for n, k in ops])
        check_sound(p)
        assert p == apply_all(make(*plot), [op(n, **k) for n, k in ops])
        got[name] = {r.id: [r.x, r.y, r.w, r.h] for r in p.rooms} | {d.id: [d.wall, d.offset] for d in p.doors} | {
            c.id: [c.x, c.y] for c in p.columns}
    if not path.exists():
        path.write_text(json.dumps(got, indent=0))
    assert len(got) == 20 and got == json.loads(path.read_text())
