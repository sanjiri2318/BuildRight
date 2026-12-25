"""Houses built from an uploaded plan drawing."""
import itertools
import random
import pytest
from app.geometry import metrics, trace
from app.interior.view import view
from app.ops import engine
from app.schemas.plan import OpError, Plan


def R(kind, x, y, w, h, **more):
    return {"kind": kind, "x": x, "y": y, "w": w, "h": h, **more}


HOUSE = [{"rooms": [R("parking", 0, 360, 180, 240), R("hall", 180, 300, 240, 300), R("kitchen", 0, 180, 180, 180), R("dining", 180, 180, 240, 120),
                    R("bedroom", 0, 0, 180, 180), R("bathroom", 180, 0, 80, 180), R("bedroom", 260, 0, 160, 180)],
          "doors": [{"x": 300, "y": 600}, {"x": 300, "y": 300}, {"x": 180, "y": 250}, {"x": 180, "y": 100}, {"x": 340, "y": 180}]}]
TWO = [{"rooms": [R("hall", 0, 300, 250, 250), R("parking", 250, 250, 200, 300), R("stair", 0, 200, 250, 100), R("kitchen", 0, 0, 200, 200),
                  R("bathroom", 200, 0, 80, 200), R("bedroom", 280, 0, 170, 250)]},
       {"rooms": [R("hall", 0, 310, 260, 240), R("balcony", 260, 400, 190, 150), R("stair", 0, 205, 240, 105), R("bedroom", 0, 0, 200, 205),
                  R("bathroom", 200, 0, 90, 205), R("bedroom", 290, 0, 160, 250)]}]


def sound(plan: Plan) -> None:
    for floor in range(plan.floors):
        for a, b in itertools.combinations([r for r in plan.rooms if r.floor == floor], 2):
            assert a.x + a.w <= b.x + 1e-6 or b.x + b.w <= a.x + 1e-6 or a.y + a.h <= b.y + 1e-6 or b.y + b.h <= a.y + 1e-6, (a.id, b.id)
    assert sorted(i for t in plan.drawn for i in trace._ids(t)) == sorted(r.id for r in plan.rooms if not r.auto)
    view(plan, "en")
    assert Plan.model_validate_json(plan.model_dump_json()) == plan


def by(plan: Plan):
    return {r.id: r for r in plan.rooms}


@pytest.mark.parametrize(("side", "right", "back"), [("S", "E", "N"), ("N", "W", "S"), ("E", "N", "W"), ("W", "S", "E")])
def test_rooms_keep_their_places_and_are_never_mirrored(make, op, side, right, back):
    """Seen from the road, the parking is on the left at the front and bedroom 2 on the right at the back."""
    plan = engine.apply(make(60, 60, side), op("use_drawing", floors=HOUSE, road="bottom"))
    sound(plan)
    r = by(plan)
    at = {"N": lambda q: q.y + q.h / 2, "S": lambda q: -q.y - q.h / 2, "E": lambda q: q.x + q.w / 2, "W": lambda q: -q.x - q.w / 2}
    assert at[right](r["hall_1"]) > at[right](r["parking_1"])
    assert at[back](r["bedroom_1"]) > at[back](r["kitchen_1"]) > at[back](r["parking_1"])
    assert at[right](r["bedroom_2"]) > at[right](r["bathroom_1"]) > at[right](r["bedroom_1"])


def test_turned_picture_gives_the_same_house(make, op):
    flat = engine.apply(make(60, 60, "S"), op("use_drawing", floors=HOUSE, road="bottom"))
    turned = [{"rooms": [{**r, "x": 600 - r["y"] - r["h"], "y": r["x"], "w": r["h"], "h": r["w"]} for r in HOUSE[0]["rooms"]],
               "doors": [{"x": 600 - d["y"], "y": d["x"]} for d in HOUSE[0]["doors"]]}]       # a quarter turn clockwise
    other = engine.apply(make(60, 60, "S"), op("use_drawing", floors=turned, road="left"))
    assert [(r.id, r.x, r.y, r.w, r.h) for r in flat.rooms] == [(r.id, r.x, r.y, r.w, r.h) for r in other.rooms]


def test_doors_come_from_the_drawing(make, op):
    plan = engine.apply(make(40, 60, "S"), op("use_drawing", floors=HOUSE, road="bottom"))
    pairs = {frozenset((d.room, d.to)) for d in plan.doors}
    assert {frozenset(p) for p in (("hall_1", None), ("hall_1", "dining_1"), ("dining_1", "kitchen_1"), ("bathroom_1", "bedroom_1"), ("bedroom_2", "dining_1"))} <= pairs
    assert by(plan)["bathroom_1"].attached_to == "bedroom_1"


def test_typed_sizes_are_exact(make, op):
    floors = [{"rooms": [R("hall", 0, 300, 240, 300, want_w=4.2, want_h=5), R("bedroom", 240, 300, 200, 300, want_w=3.6),
                         R("kitchen", 0, 0, 200, 300, want_w=3, want_h=3.4), R("bathroom", 200, 0, 80, 300), R("store", 280, 0, 160, 300)]}]
    plan = engine.apply(make(40, 60, "S"), op("use_drawing", floors=floors, road="bottom"))
    r = by(plan)
    assert (r["hall_1"].w, r["hall_1"].h, r["bedroom_1"].w, r["kitchen_1"].w, r["kitchen_1"].h) == (4.2, 5, 3.6, 3, 3.4)
    assert r["passage_1"].label == "Store"
    sideways = by(engine.apply(make(60, 60, "E"), op("use_drawing", floors=floors, road="bottom")))
    assert (sideways["hall_1"].h, sideways["hall_1"].w) == (4.2, 5)
    with pytest.raises(OpError, match="only .* may be built"):
        engine.apply(make(30, 40, "S"), op("use_drawing", floors=floors, road="bottom"))
    small = engine.apply(make(30, 40, "S"), op("use_drawing", floors=floors, road="bottom", shrink=True))
    sound(small)


def test_one_known_length_sets_every_size(make, op):
    plan = engine.apply(make(60, 60, "S"), op("use_drawing", floors=HOUSE, road="bottom", scale=0.02))
    r = by(plan)["hall_1"]
    assert (r.w, r.h) == (pytest.approx(240 * 0.02 - 0.115, abs=0.002), pytest.approx(300 * 0.02 - 0.115, abs=0.002))


def test_two_floors_keep_the_stairs_in_line(make, op):
    plan = engine.apply(make(40, 60, "S"), op("use_drawing", floors=TWO, road="bottom"))
    sound(plan)
    a, b = by(plan)["stair_1"], by(plan)["stair_2"]
    assert (a.x, a.y, a.w, a.h, a.foot) == (b.x, b.y, b.w, b.h, b.foot)
    assert a.w > a.h and a.foot in "EW" and plan.terrace.stairs == "inside" and not metrics.unreachable(plan)


def test_later_changes_keep_the_drawing(make, op):
    plan = engine.apply(make(40, 60, "S"), op("use_drawing", floors=HOUSE, road="bottom"))
    for name, params in (("add_room", {"type": "bathroom", "attached_to": "bedroom_2"}), ("add_room", {"type": "pooja"}),
                         ("resize_room", {"target": "bedroom_1", "w": 11, "h": 11}), ("swap_rooms", {"a": "bathroom_1", "b": "pooja_1"}),
                         ("move_room", {"target": "kitchen_1", "near": "hall_1"}), ("remove_room", {"target": "dining_1"}),
                         ("set_floors", {"floors": 2}), ("set_floors", {"floors": 3}), ("set_plot", {"width": 60, "depth": 60, "road_width": 30, "road_sides": ["E"]})):
        plan = engine.apply(plan, op(name, **params))
        sound(plan)
        if name == "resize_room":
            assert (by(plan)["bedroom_1"].w, by(plan)["bedroom_1"].h) == (3.353, 3.353)
    assert any(r.label == "Balcony" for r in plan.rooms if r.floor == 1)       # over the car


def test_mistakes_in_a_drawing_are_explained(make, op):
    with pytest.raises(OpError, match="same place"):
        engine.apply(make(), op("use_drawing", floors=[{"rooms": [R("hall", 0, 0, 100, 100), R("kitchen", 0, 0, 100, 100)]}], road="top"))
    with pytest.raises(OpError, match="stairs on every floor"):
        engine.apply(make(), op("use_drawing", floors=[HOUSE[0], HOUSE[0]], road="top"))


def test_rough_drawings_always_give_a_house(make, op):
    rng = random.Random(4)
    kinds = ["hall", "bedroom", "kitchen", "dining", "bathroom", "pooja", "store", "study", "passage", "utility"]
    for _ in range(25):
        todo, count = [(0, 0, rng.randint(300, 600), rng.randint(300, 700))], rng.randint(1, 9)
        while len(todo) < count:
            todo.sort(key=lambda r: r[2] * r[3])
            x, y, w, h = todo.pop()
            c = rng.uniform(.35, .65)
            todo += [(x, y, w * c, h), (x + w * c, y, w * (1 - c), h)] if w > h else [(x, y, w, h * c), (x, y + h * c, w, h * (1 - c))]
        rooms = [R(kinds[i], x + rng.uniform(-4, 4), y + rng.uniform(-4, 4), w, h) for i, (x, y, w, h) in enumerate(todo)]
        plan = make(rng.randint(28, 60), rng.randint(38, 70), rng.choice("NSEW"))
        sound(engine.apply(plan, op("use_drawing", floors=[{"rooms": rooms}], road=rng.choice(["top", "left", "right", "bottom"]))))


def test_drawing_is_saved_and_can_be_undone(user):
    plot = {"width": 40, "depth": 60, "road_width": 30, "road_sides": ["S"]}
    pid = user.post("/api/v1/projects", json={"name": "Mine", "plot": plot}).json()["project_id"]
    ops = [{"op": "use_drawing", "params": {"floors": HOUSE, "road": "bottom"}}]
    v = user.post(f"/api/v1/projects/{pid}/operations", json={"operations": ops}).json()
    assert v["plan"]["drawn"] and "drawing" in v["history"][0]["text"].lower()
    v = user.post(f"/api/v1/projects/{pid}/chat", json={"text": "add a pooja room"}).json()
    assert len([r for r in v["plan"]["rooms"] if not r["auto"]]) == 8 and v["plan"]["drawn"]
    assert not user.post(f"/api/v1/projects/{pid}/undo").json()["plan"]["rooms"][-1]["type"] == "pooja"
