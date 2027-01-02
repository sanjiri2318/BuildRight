"""Whatever the user wishes for: new things, unknown names, lifts, courtyards, and changes in everyday words."""
import pytest
from app.ai import interpreter
from app.export import drawing
from app.geometry import decks, yard
from app.geometry.plot import mm
from app.interior.design import design
from app.interior.space import hits
from app.interior.things import THINGS
from app.ops import features
from app.schemas.plan import FT, Plan, Plot
from test_brief import of, tell


def empty(w, d, side, road):
    return Plan(plot=Plot(width_m=w * FT, depth_m=d * FT, road_sides=[side], road_width_m=road * FT), floors=1)


@pytest.fixture(scope="module")
def home():
    return tell(empty(50, 70, "S", 30), "3bhk duplex house with garden, pooja, car parking and balcony")[0]


def ops(plan, text, lang="en"):
    return [(o.op, o.params) for o in interpreter.interpret(text, plan, None, lang)]


@pytest.mark.parametrize("text,op,some", [
    ("i dont like this, make the hall bigger", "resize_room", {"target": "hall_1", "delta": 1.0}),
    ("the kitchen is too small", "resize_room", {"target": "kitchen_1", "delta": 1.0}),
    ("bedroom 2 is very big, reduce it", "resize_room", {"target": "bedroom_2", "delta": -1.0}),
    ("interchange kitchen and bedroom 1", "swap_rooms", {"a": "kitchen_1", "b": "bedroom_1"}),
    ("my parents are old, they need a bedroom downstairs", "add_room", {"type": "bedroom", "floor": 0}),
    ("move the pooja upstairs", "change_room", {"target": "pooja_1", "floor": 1}),
    ("we have 3 cars", "change_room", {"target": "parking_1"}),
    ("make the kitchen open", "change_room", {"target": "kitchen_1", "open": True}),
    ("i want 3 floors", "set_floors", {"floors": 3}),
    ("i dont need the pooja room", "remove_room", {"target": "pooja_1"}),
    ("remove the garden", "remove_feature", {"target": "garden"}),
    ("surprise me", "new_design", {}), ("start again", "start_over", {}),
    ("add a secret room", "add_room", {"type": "custom", "label": "Secret room"}),
    ("add a throne in the hall", "add_feature", {"kind": "custom", "label": "Throne", "room": "hall_1"}),
    ("add a shed 10 x 8 feet", "add_feature", {"kind": "shed", "w": 10.0, "d": 8.0}),
    ("ஹாலை பெரிதாக்கு", "resize_room", {"target": "hall_1", "delta": 1.0}), ("லிஃப்ட் சேர்", "add_feature", {"kind": "lift"}),
    ("samayal arai perusa venum", "resize_room", {"target": "kitchen_1"})])
def test_everyday_words_change_the_house(home, text, op, some):
    got = ops(home, text)
    assert any(name == op and all(p.get(k) == v for k, v in some.items()) for name, p in got), got


@pytest.mark.parametrize("text,word", [("how big is the hall", "sq ft"), ("where is the kitchen", "floor"), ("how many bathrooms are there", "2"), ("basement car parking", "under the ground"),
                                       ("add a tennis court on the terrace", "heavy"), ("hi", "Hello"), ("make the ceiling higher", "3.0 m"), ("what is the total cost", "price")])
def test_questions_get_an_answer_and_change_nothing(home, text, word):
    got = ops(home, text)
    assert all(name in ("note", "ask_clarification") for name, _ in got) and word in str(got)


def test_every_known_thing_has_a_sensible_size():
    for kind, t in THINGS.items():
        assert t.sizes and all(0 < w <= 30000 and 0 < d <= 30000 for w, d in t.sizes), kind


def test_an_unknown_thing_keeps_its_name_and_takes_a_size(home):
    plan, *_ = tell(home, "add a throne in the hall")
    f = of(plan, "custom")[0]
    assert f.label == "Throne" and f.w
    plan, *_ = tell(plan, "throne 4 x 2 feet")
    f = of(plan, "custom")[0]
    assert sorted((mm(f.w), mm(f.h))) == [610, 1219]


@pytest.fixture(scope="module", params=["S", "E"])
def big(request):
    return tell(empty(60, 80, request.param, 30), "3bhk two floors with lift, courtyard, skylight and temple like pooja")[0]


def test_a_lift_goes_straight_up_and_can_be_reached(big):
    f = of(big, "lift")[0]
    shaft = (f.x, f.y, f.x + f.w, f.y + f.h)
    assert f.w and f.room
    for n in range(big.floors):
        home = [r for r in big.rooms if r.floor == n and r.x - 1e-6 <= shaft[0] and r.y - 1e-6 <= shaft[1] and r.x + r.w + 1e-6 >= shaft[2] and r.y + r.h + 1e-6 >= shaft[3]]
        assert len(home) == 1, n
    for i in design(big).items:
        if i.room.floor < big.floors and i.spot.kind != "lift":
            assert not any(hits(b, tuple(mm(v) for v in shaft)) for b in i.spot.bodies), i.id


def test_a_courtyard_is_open_to_the_sky(big):
    court = next(r for r in big.rooms if r.style.get("use") == "courtyard")
    if ("covered", court.id) in features.unmet(big):
        pytest.skip("covered by the upper floor, and the answer says so")
    for k in decks.pieces(big):
        if k.floor == court.floor + 1:
            assert k.x >= court.x + court.w - 1e-6 or k.x + k.w <= court.x + 1e-6 or k.y >= court.y + court.h - 1e-6 or k.y + k.h <= court.y + 1e-6


def test_a_skylight_is_on_the_roof_and_clear_of_the_temple_tower(big):
    f = of(big, "skylight", roof=True)[0]
    assert f.w
    for x, y, w, h, n in yard.towers(big):
        assert n < big.floors or f.x >= x + w or f.x + f.w <= x or f.y >= y + h or f.y + f.h <= y


def test_no_two_switchboards_on_the_same_spot(big, home):
    for plan in (big, home):
        seen = []
        for b in design(plan).electrical.boards:
            assert all(b.at != at or abs(b.x - x) + abs(b.y - y) >= 200 for at, x, y in seen), b.id
            seen.append((b.at, b.x, b.y))


@pytest.mark.parametrize("text,size", [
    ("2 floor 3bhk house with a lift, a bathtub, a piano and a throne in the hall", (60, 80, "S", 30)), ("3 floor 5bhk house with a lift", (50, 70, "E", 30)),
    ("4bhk two floors with lift, pooja, car parking, garden", (40, 60, "N", 30))])
def test_the_house_is_planned_around_its_lift_and_the_rest_fits_too(text, size):
    plan, _, failed, _ = tell(empty(*size), text)
    assert of(plan, "lift")[0].w and not failed and not features.unmet(plan)


def test_a_lift_can_be_added_later(home):
    plan, done, failed, _ = tell(home, "add a lift")
    assert done and not failed and of(plan, "lift")[0].w and len([r for r in plan.rooms if r.type == "bedroom"]) == 3


def test_people_and_pets_are_not_furniture():
    assert not [o for o in ops(empty(40, 60, "S", 30), "3bhk home for my wife and a baby, with a dog and a cat") if o[0] == "add_feature"]


def test_the_terrace_stairs_do_not_end_at_an_open_courtyard():
    for size in ((60, 80, "S", 30), (50, 70, "E", 30)):
        plan, *_ = tell(empty(*size), "single floor 2bhk with courtyard and bathtub, terrace stairs outside")
        court, s = next(r for r in plan.rooms if r.style.get("use") == "courtyard"), plan.terrace.outside
        a, b = (court.y, court.y + court.h) if s.wall in "WE" else (court.x, court.x + court.w)
        beside = abs({"W": court.x - s.x - s.w, "E": s.x - court.x - court.w, "S": court.y - s.y - s.h, "N": s.y - court.y - court.h}[s.wall]) < 1.2
        assert not beside or s.arrive[1] <= a or s.arrive[0] >= b


def test_a_music_room_with_a_piano_has_one_piano():
    got = ops(empty(60, 80, "S", 30), "2 floor 3bhk house with a lift and a music room with a piano")
    piano, = [p for _, p in got if p.get("kind") == "piano"]
    room = next(p for _, p in got if p.get("label") == "Music room")
    assert room and piano["room"].startswith("bedroom")


def test_bedrooms_are_not_corridors_on_a_large_plot():
    plan, *_ = tell(empty(60, 80, "S", 30), "2 floor 3bhk with lift, pooja like a temple")
    assert all(max(r.w, r.h) < 2 * min(r.w, r.h) for r in plan.rooms if r.type == "bedroom")


def test_a_basement_is_explained_first_and_changes_nothing_that_is_there(home, user):
    got = ops(home, "basement car parking")
    assert [name for name, _ in got] == ["note"] and got[0][1]["first"]
    p = user.post("/api/v1/projects", json={"name": "Cellar", "plot": {"width": 50, "depth": 70, "road_width": 30, "road_sides": ["S"]}}).json()["project_id"]
    assert user.post(f"/api/v1/projects/{p}/chat", json={"text": "3bhk with basement car parking and garden"}).json()["reply"].startswith("Rooms under the ground are not planned")


def test_other_rooms_take_no_number_from_the_bedrooms():
    plan, *_ = tell(empty(60, 80, "S", 30), "2 floor 3bhk house with a lift and a music room")
    plan, *_ = tell(plan, "my parents are old, they need a bedroom downstairs")
    assert sorted(r.id for r in plan.rooms if r.type == "bedroom" and not r.style.get("use")) == ["bedroom_1", "bedroom_2", "bedroom_3", "bedroom_4"]


@pytest.mark.parametrize("side", "NSEW")
def test_the_lift_is_out_of_the_way_of_the_front_door(side):
    plan, *_ = tell(empty(60, 80, side, 30), "2 floor 3bhk house with a lift, a courtyard, a pooja room like a temple, a music room with a piano, and a throne in the hall")
    f, hall = of(plan, "lift")[0], next(r for r in plan.rooms if r.id == "hall_1")
    d = next(d for d in plan.doors if d.room == hall.id and d.to is None)
    lo = (hall.x if d.wall in "NS" else hall.y) + d.offset
    a, b = (f.x, f.x + f.w) if d.wall in "NS" else (f.y, f.y + f.h)
    assert f.w and (b <= lo + 1e-6 or a >= lo + d.width - 1e-6) and f.wall != d.wall
    throne = of(plan, "custom")[0]
    assert throne.w and any(s.text == throne.label for s in drawing.shapes(plan, 0))
    for n in range(plan.floors):              # the shaft and its name are drawn on every floor, and not on the terrace
        assert sum(s.text == "Lift" for s in drawing.shapes(plan, n)) == 1
        assert any(s.kind == "rect" and s.at == (f.x, f.y, f.w, f.h) for s in drawing.shapes(plan, n))
    assert not any(s.text == "Lift" for s in drawing.shapes(plan, plan.floors))
