"""Furniture, wiring, pipes, quantities and the chat commands for them."""
import csv
import io
import itertools
import pytest
from app.ai.parser import parse_message
from app.interior import catalog
from app.interior.design import design, quantities
from app.interior.space import hits, inside
from app.interior.view import said, spreadsheet, view, words
from app.ops.engine import apply_batch
from app.schemas.operations import AddItem, Operation, SetStyle

HOUSES = [
    (30, 40, "N", "3BHK with two bathrooms, ground plus one, with car parking"),
    (30, 50, "E", "2BHK, dining, pooja, two bathrooms and car parking"),
    (40, 60, "S", "3BHK with three bathrooms, dining, pooja and car parking"),
    (25, 50, "W", "3BHK, dining, two bathrooms, ground plus one"),
    (20, 40, "N", "1BHK with one bathroom"),
]


def ask(plan, text, lang="en"):
    ops = [o for o in parse_message(text, plan, None, lang) if o.op != "ask_clarification"]
    return apply_batch(plan, ops)


@pytest.fixture(params=HOUSES, ids=lambda h: f"{h[0]}x{h[1]}{h[2]}")
def house(request, make):
    w, d, side, text = request.param
    return ask(make(w, d, side, 30), text)[0]


@pytest.fixture
def plan(make):
    return ask(make(40, 60, "S", 30), "3BHK with three bathrooms, dining, pooja and car parking")[0]


def test_every_room_is_furnished_and_nothing_overlaps(house):
    d = design(house)
    for r in house.rooms:
        here, sp = [i.spot for i in d.items if i.room.id == r.id], d.spaces[r.id]
        must = {"bedroom": {"bed", "wardrobe"}, "bathroom": {"toilet", "shower", "basin"}, "kitchen": {"counter"}, "dining": {"table"}, "parking": {"car"}}
        assert must.get(r.type, set()) <= {s.kind for s in here}, r.id
        boxes = [b for s in here for b in s.bodies]
        assert all(inside(b, sp.box) for b in boxes)
        assert not any(hits(a, b) for a, b in itertools.combinations(boxes, 2))
        for b in boxes:
            assert not any(hits(b, c) for c in sp.columns), r.id
            assert not any(v.leaf and hits(b, v.leaf) for v in sp.ways if not v.gate), r.id


def test_door_leaves_open_against_a_wall_or_as_the_user_said(house):
    door = next(d for d in house.doors if d.kind == "door" and d.to)
    new, done, failed = apply_batch(house, [Operation(op="set_door_swing", params={"door": door.id, "swing": "out"})])
    assert not failed and next(d for d in new.doors if d.id == door.id).swing == "out"
    grown, *_ = ask(new, "add a window to bedroom 1")
    assert next(d for d in grown.doors if d.id == door.id).swing == "out"


def test_circuits_keep_to_the_cpwd_limits(house):
    e = design(house).electrical
    points = {p.id: p for p in e.points}
    assert len({p.id for p in e.points}) == len(e.points)
    wired = sorted(i for i, p in points.items() if p.kind != "tv")                    # the TV and internet cable carries no mains power
    assert sorted(i for q in e.circuits for i in q.points) == wired                  # everything else is on exactly one circuit
    for q in e.circuits:
        kinds = [points[i].kind for i in q.points]
        if q.kind == "light":
            assert len(kinds) <= 10 and q.watts <= 800 and q.wire == 1.5
        else:
            big, small = kinds.count("socket16"), kinds.count("socket6") + kinds.count("bell")
            assert q.wire == 4.0 and (big, small) <= (2, 0) or big == 1 and small <= 2 or not big and small <= 3
    assert {b.room for b in e.boards if b.kind == "main"} == {r.id for r in house.rooms}
    assert not any(p.kind.startswith("socket") for p in e.points if p.room.startswith("bathroom"))
    assert len(e.panels) == house.floors


def test_wet_rooms_have_drains_and_the_fall_is_right(house):
    p = design(house).plumbing
    wet = {r.id for r in house.rooms if r.type in ("bathroom", "kitchen")}
    drained = {q.room for q in p.pipes if q.kind in ("soil", "waste")}
    assert wet <= drained
    assert p.fall_mm == pytest.approx(p.longest_m * 1000 / 57, abs=1)
    assert p.tank_litres == p.people * 150


def test_quantities_match_a_count_by_hand(house):
    got = {}
    for _, key, n, _ in quantities(house, design(house)):
        got[key] = got.get(key, 0) + n
    assert sum(n for k, n in got.items() if k.startswith("window|")) == len(house.windows)
    assert sum(n for k, n in got.items() if k.startswith("door|")) == sum(d.kind == "door" for d in house.doors)
    assert sum(n for k, n in got.items() if k.startswith("floor:")) == pytest.approx(sum(r.w * r.h for r in house.rooms if r.type != "stair"), abs=0.01)
    boards = design(house).electrical.boards
    assert got["switch6"] == sum(b.has.get("switch6", 0) for b in boards)
    outer = sum(w.w * w.h for w in house.walls if w.outer) * 2.88
    holes = sum(o.width * o.height for o in [*house.windows, *(d for d in house.doors if not d.to)]) * 0.23
    assert got["wall230"] == pytest.approx(outer - holes, abs=0.01)


def test_styles_are_drawn_and_kept(plan):
    new, _, failed = ask(plan, "indian toilet in bathroom 1, sliding cupboards, false ceiling in the hall, double bed in bedroom 1")
    assert not failed
    d = design(new)
    assert d.of("bathroom_1", "toilet").spot.style == "indian" and d.of("bathroom_2", "toilet").spot.style == "western"
    assert {i.spot.style for i in d.items if i.spot.kind == "wardrobe"} == {"sliding"}
    assert next(c for c in view(new, "en")["ceilings"] if c["room"] == "hall_1") == {"room": "hall_1", "style": "full", "name": "Full false ceiling", "clear": 2.755}
    later, _, failed = ask(new, "add a window to the hall")
    assert design(later).of("bathroom_1", "toilet").spot.style == "indian"


def test_place_add_and_remove(plan):
    kind = {i.spot.kind for i in design(plan).items if i.room.id == "bedroom_1"}
    assert "study" not in kind
    new, _, failed = ask(plan, "remove the wardrobe from bedroom 1")
    assert not failed and design(new).of("bedroom_1", "wardrobe") is None
    new, _, failed = ask(new, "add a cupboard to bedroom 1")
    assert not failed and design(new).of("bedroom_1", "wardrobe")
    placed = 0
    for wall, name in zip("NSEW", ("north", "south", "east", "west")):
        moved, _, failed = ask(plan, f"put the bed on the {name} wall in bedroom 1")
        if not failed:
            placed += 1
            assert design(moved).of("bedroom_1", "bed").spot.wall == wall
        else:
            assert moved == plan or design(moved).of("bedroom_1", "bed").spot.wall != wall
    assert placed >= 2


@pytest.mark.parametrize("text,op,params", [
    ("make the toilet indian", "set_style", {"part": "toilet", "choice": "indian"}),
    ("western toilet in bathroom 2", "set_style", {"part": "toilet", "choice": "western", "room": "bathroom_2"}),
    ("floating slab for tv", "set_style", {"part": "tv", "choice": "slab"}),
    ("open shelves in the kitchen", "set_style", {"part": "cabinets", "choice": "open", "room": "kitchen_1"}),
    ("no false ceiling", "set_style", {"part": "ceiling", "choice": "plain"}),
    ("smart switches", "set_style", {"part": "switches", "choice": "smart"}),
    ("add a study table to bedroom 1", "add_item", {"kind": "study", "room": "bedroom_1"}),
    ("move the tv to the east wall", "place_item", {"item": "tv_hall_1", "wall": "E"}),
    ("படுக்கையறை 1 கட்டிலை வடக்கு சுவரில் வை", "place_item", {"item": "bed_bedroom_1", "wall": "N"}),
    ("இந்தியன் டாய்லெட் வேண்டும்", "set_style", {"part": "toilet", "choice": "indian"}),
    ("ஹாலில் ஃபால்ஸ் சீலிங் வேண்டும்", "set_style", {"part": "ceiling", "choice": "full", "room": "hall_1"}),
    ("add a bedroom", "add_room", {"type": "bedroom"}),
    ("move the kitchen to the western side", "move_room", {"target": "kitchen_1", "side": "W"}),
    ("bathroom 1 door should open outside", "set_door_swing", {"door": "door_bathroom_1", "swing": "out"}),
])
def test_chat_understands_fittings(plan, text, op, params):
    got = parse_message(text, plan, None, "ta" if not text.isascii() else "en")
    assert [(o.op, o.params) for o in got] == [(op, params)]


def test_a_new_house_can_be_asked_for_with_its_fittings(make):
    new, _, failed = ask(make(40, 60, "S", 30), "2BHK with indian toilet and false ceiling")
    assert not failed and sum(r.type == "bathroom" for r in new.rooms) == 1
    assert design(new).of("bathroom_1", "toilet").spot.style == "indian"


def test_what_cannot_fit_is_refused(make):
    small = ask(make(20, 40, "N", 30), "1BHK with one bathroom")[0]
    for op in (Operation(op="set_style", params={"part": "bed", "choice": "waterbed"}), Operation(op="add_item", params={"kind": "car", "room": "hall_1"}),
               Operation(op="remove_item", params={"item": "piano_hall_1"}), Operation(op="set_style", params={"part": "table", "choice": "eight"})):
        new, done, failed = apply_batch(small, [op])
        assert failed and not done


def test_both_languages_have_every_word(plan):
    def keys(x, path=()):
        return {k for a, b in x.items() for k in keys(b, (*path, a))} if isinstance(x, dict) else {path}
    assert keys(words("en")) == keys(words("ta"))
    for part, (_, choices) in catalog.STYLES.items():
        assert set(choices) == set(words("en")["choices"][part])
    assert set(SetStyle.model_json_schema()["properties"]["part"]["enum"]) == set(catalog.STYLES)
    assert set(AddItem.model_json_schema()["properties"]["kind"]["enum"]) <= set(words("en")["kinds"])
    ops = [Operation(op="set_style", params={"part": "toilet", "choice": "indian"})]
    new = apply_batch(plan, ops)[0]
    assert said(new, ops, "en")[0] == "Toilet type in Bathroom 1, Bathroom 2, Bathroom 3: Indian."
    assert said(new, ops, "ta")[0] != said(new, ops, "en")[0]


def test_spreadsheet_adds_up_and_is_safe(plan):
    next(r for r in plan.rooms if r.type == "kitchen").label = "=HYPERLINK(1)"
    raw = spreadsheet(plan, "en")
    assert raw.startswith(b"\xef\xbb\xbf")
    rows = list(csv.reader(io.StringIO(raw.decode("utf-8-sig"))))
    for n, row in enumerate(rows, 1):
        assert row[0][:1] not in ("=", "+", "-", "@")
        if len(row) == 5 and row[4].startswith("=B"):
            assert row[4] == f"=B{n}*D{n}" and float(row[1]) >= 0
    assert any(r[-1] == f"=SUM(E2:E{i})" for i, r in enumerate(rows))


def test_the_engineers_list_uses_this_plan(plan):
    text = " ".join(a["text"] for a in view(plan, "en")["ask"])
    assert f"{len(plan.columns)} pillars" in text and "{" not in text


def test_fittings_through_the_api(user):
    plot = {"width": 40, "depth": 60, "road_width": 30, "road_sides": ["S"], "unit": "ft"}
    pid = user.post("/api/v1/projects", json={"name": "Home", "plot": plot}).json()["project_id"]
    assert user.get(f"/api/v1/projects/{pid}").json()["interior"] is None
    assert user.get(f"/api/v1/projects/{pid}/export?format=csv").status_code == 200              # an empty plan still downloads
    r = user.post(f"/api/v1/projects/{pid}/chat", json={"text": "2BHK with indian toilet", "lang": "en"}).json()
    assert "Toilet type in Bathroom: Indian." in r["reply"]
    assert any(i["id"] == "bed_bedroom_1" for i in r["interior"]["items"])
    got = user.get(f"/api/v1/projects/{pid}/export?format=csv&lang=ta")
    assert got.headers["content-type"].startswith("text/csv") and "கதவு" in got.content.decode("utf-8-sig")


def test_every_light_and_fan_has_a_switch(house):
    v = view(house, "en")
    points = {p["id"]: p["kind"] for p in v["points"]}
    worked = [k[1] for b in v["boards"] for k in b["keys"] if k[0] in ("switch", "big") and k[1]]
    assert set(worked) <= set(points)
    assert {p for p, kind in points.items() if kind in ("light", "wall_light", "fan", "exhaust", "ac", "geyser")} <= set(worked)
    for b in v["boards"]:
        fans = [k[1] for k in b["keys"] if k[0] == "regulator"]
        assert set(fans) <= {k[1] for k in b["keys"] if k[0] == "switch"}


def test_a_big_car_leaves_a_way_to_every_door(make):
    plan = ask(make(25, 50, "N", 30), "3BHK with two bathrooms, dining, pooja, car parking, ground plus one")[0]
    parking = next(r for r in plan.rooms if r.type == "parking")
    moved = 0
    for style in catalog.CARS:
        parking.style["car"] = style
        d = design(plan)
        car = d.of(parking.id, "car").spot
        assert d.spaces[parking.id].reachable([car], 250) != (("car_tight", "parking", parking.id) in d.notes)
        moved += car.style == style and ("car_tight", "parking", parking.id) not in d.notes
    assert moved >= 3
