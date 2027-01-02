"""Houses described in the user's own words, and things on the terrace."""
import json
import pytest
from app.ai import interpreter
from app.geometry import compose, metrics
from app.ops import features
from app.ops.engine import apply_batch
from app.schemas.plan import Plan
from test_geometry import check_sound

LONG = ("i need 3bhk two rooms should be a master be room and there should be a car parking and it should be wide and also i need garden around my house "
        "while entering into a house i need buddha statue that should be in the middle of the pond and back of that i need a swing on left side i want pooja room "
        "that structure should be like a temple then and right side of the house i want kitchen that should be a open kitchen while i enter the house in some certain "
        "distance i need stair that should be in wooden in between kitchen and stair there should be a saibaba statue in first floor i want another two master bed room "
        "with attached bathroom both room should be in L shape each room should have balcony that should like exact opposite to the door")
MESSAGES = [
    "i want a small house 2 bedroom one for me one for my kids, big kitchen near the hall, dining table for 6, and one common bathroom outside, small garden in front",
    "my father cant climb stairs so keep his bedroom down with attached western toilet, upstairs two bedrooms and one balcony facing the road",
    "i need house like palace with 6 bedroom and 6 bathroom, big hall, lion statue on both side of the gate, fountain in the middle",
    "simple 1bhk under low budget with kitchen and bathroom",
    "house with muslim prayer room, separate guest room, ladies hall and big dining",
    "4 bedrooms, every bedroom should have bathroom and wardrobe, kitchen should be L shape with utility, hall 20x15 feet, master bedroom 14 x 12",
    "kitchen south east la venum, pooja north east, master bedroom south west, vastu padi 3bhk veedu",
    "oru periya hall, rendu bedroom, attached bathroom, veetuku munnadi thottam, oonjal venum",
    "build something nice for my family of five",
]


def tell(plan, text, lang="en"):
    ops = interpreter.interpret(text, plan, None, lang)
    said = [o for o in ops if o.op in ("note", "ask_clarification")]
    plan, done, failed = apply_batch(plan, [o for o in ops if o not in said])
    check_sound(plan)
    return plan, done, failed, said


def of(plan, kind, roof=False):
    return [f for f in plan.features if f.kind == kind and f.roof == roof]


@pytest.fixture(scope="module")
def long_house():
    from app.schemas.plan import Plot
    return tell(Plan(plot=Plot(width_m=60 * 0.3048, depth_m=80 * 0.3048, road_sides=["S"], road_width_m=9)), LONG)


def test_a_long_message_gets_every_wish(long_house):
    plan, _, failed, _ = long_house
    assert not failed and not features.unmet(plan)
    beds = [r for r in plan.rooms if r.type == "bedroom"]
    assert [r.floor for r in beds] == [0, 1, 1] and plan.floors == 2 and plan.garden
    for bed in beds[1:]:
        own = {compose.use(r) or r.type for r in plan.rooms if r.attached_to == bed.id}
        assert own == {"bathroom", "dressing", "balcony"}
    by = {r.id: r for r in plan.rooms}
    assert by["pooja_1"].style["look"] == "temple" and by["pooja_1"].x < by["hall_1"].x < by["kitchen_1"].x and by["kitchen_1"].open
    pond, buddha, swing, baba = (next(f for f in plan.features if i in (f.kind, f.style)) for i in ("pond", "buddha", "swing", "saibaba"))
    assert pond.x < buddha.x and buddha.x + buddha.w < pond.x + pond.w
    assert swing.y >= pond.y + pond.h and baba.inside        # the road is in the south


@pytest.mark.parametrize("side", "NSEW")
def test_the_swing_is_behind_the_pond_from_every_road(make, side):
    plan, *_ = tell(make(70, 80, side, 30), LONG)
    pond, swing = (next(f for f in plan.features if f.kind == k) for k in ("pond", "swing"))
    near = {"S": swing.y - pond.y - pond.h, "N": pond.y - swing.y - swing.h, "W": swing.x - pond.x - pond.w, "E": pond.x - swing.x - swing.w}[side]
    assert near >= 0


@pytest.mark.parametrize("words", ["buddha statue in a pond", "a buddha statue in the pond", "buddha statue inside a small pond", "buddha in the middle of a pond", "buddha statue in a big lotus pond"])
def test_the_statue_stands_in_the_pond(make, words):
    plan, *_ = tell(make(50, 60, "S"), f"3bhk duplex with garden around the house, {words} and car parking")
    pond, statue = of(plan, "pond")[0], of(plan, "statue")[0]
    assert pond.x < statue.x and statue.x + statue.w < pond.x + pond.w and pond.y < statue.y and statue.y + statue.h < pond.y + pond.h


def test_the_plan_is_the_same_after_saving(long_house):
    plan = long_house[0]
    assert Plan.model_validate(json.loads(plan.model_dump_json())) == plan


def test_the_same_words_give_the_same_house_and_another_design_a_different_one(long_house):
    again, *_ = tell(Plan(plot=long_house[0].plot), LONG)
    where = lambda p: [(r.id, r.x, r.y) for r in p.rooms]                                    # noqa: E731
    assert where(again) == where(long_house[0])
    other, *_ = tell(again, "show me another design")
    assert where(other) != where(again) and not features.unmet(other)


@pytest.mark.parametrize("size", [(50, 70), (30, 50)])
@pytest.mark.parametrize("text", MESSAGES)
def test_many_ways_to_ask_give_a_house_that_can_be_built(make, text, size):
    plan, _, _, said = tell(make(*size, "S", 30), text)
    assert {"hall", "kitchen", "bedroom"} <= {r.type for r in plan.rooms} and not [o for o in said if o.op == "ask_clarification"]
    assert len({(r.x, r.y, r.w, r.h) for r in plan.rooms if r.type == "stair"}) <= 1


def test_sizes_are_kept_to_the_millimetre(make):
    plan, _, failed, _ = tell(make(50, 70, "S", 30), MESSAGES[5])
    by = {r.id: r for r in plan.rooms}
    assert not failed and sorted((by["hall_1"].w, by["hall_1"].h)) == [4.572, 6.096]
    assert any(sorted((r.w, r.h)) == [3.658, 4.267] for r in plan.rooms if r.type == "bedroom")
    assert not [r for r in metrics.poorly_reached(plan) if not r.attached_to]


@pytest.fixture
def simple(make):
    return tell(make(40, 60, "S", 30), "2bhk house with garden and a fountain")[0]


@pytest.mark.parametrize("text,kind,count", [
    ("add a fountain in the terrace", "fountain", 1), ("i want a swing and a gazebo on the roof top", "swing", 1), ("i want a swing and a gazebo on the roof top", "gazebo", 1),
    ("terrace garden please", "planter", 2), ("terrace garden with a bench", "bench", 1), ("add plants and lamps on the terrace", "lamp", 1),
    ("மொட்டை மாடியில் ஒரு ஊஞ்சல் வேண்டும்", "swing", 1), ("mottai maadila oonjal venum", "swing", 1), ("put a buddha statue on the terrace", "statue", 1)])
def test_things_stand_on_the_terrace(simple, text, kind, count):
    plan, _, failed, said = tell(simple, text)
    got = of(plan, kind, True)
    assert not failed and len(got) == count and len(of(plan, "fountain")) == 1 and not any(o.op == "ask_clarification" for o in said)
    t = plan.terrace
    head = [r for r in plan.rooms if r.id == "stair_roof"]
    for f in got:
        assert f.w and f.floor == plan.floors and t.x < f.x and f.x + f.w < t.x + t.w and t.y < f.y and f.y + f.h < t.y + t.h
        assert all(f.x + f.w <= r.x or r.x + r.w <= f.x or f.y + f.h <= r.y or r.y + r.h <= f.y for r in head)


def test_a_thing_can_go_up_and_away_again(simple):
    plan, *_ = tell(simple, "move the fountain to the terrace")
    assert not of(plan, "fountain") and len(of(plan, "fountain", True)) == 1
    plan, *_ = tell(plan, "add a fountain in the garden")
    assert len(of(plan, "fountain")) == 1 and len(of(plan, "fountain", True)) == 1
    plan, *_ = tell(plan, "remove the fountain on the terrace")
    assert len(of(plan, "fountain")) == 1 and not of(plan, "fountain", True)


@pytest.mark.parametrize("text,word", [
    ("add a swimming pool on the terrace", "Swimming pool"), ("add a helipad on the terrace", "helipad"), ("add a basement", "parking"),
    ("make a kitchen on the terrace", "one more floor"), ("add a lift", "lift")])
def test_what_cannot_be_done_is_said(simple, text, word):
    _, done, _, said = tell(simple, text)
    assert not done and [o.op for o in said] == ["note"] and word in said[0].params["text"]


def test_the_terrace_alone_still_asks_about_the_stairs(simple):
    *_, said = tell(simple, "add terrace")
    assert "terrace stairs" in said[0].params["question"]


def test_the_chat_and_the_downloads_know_the_terrace(user):
    pid = user.post("/api/v1/projects", json={"name": "T", "plot": {"width": 40, "depth": 60, "road_sides": ["S"], "road_width": 30}}).json()["project_id"]
    user.post(f"/api/v1/projects/{pid}/chat", json={"text": "2bhk house"})
    out = user.post(f"/api/v1/projects/{pid}/chat", json={"text": "add a fountain in the terrace"}).json()
    assert "Fountain (on the terrace)" in out["reply"] and "engineer" in out["reply"] and "stairs inside or outside" not in out["reply"]
    assert [(f["kind"], f["floor"]) for f in out["drawing"]["yard"]] == [("fountain", 1)]
    for f in ("pdf", "dxf", "png"):
        assert user.get(f"/api/v1/projects/{pid}/export?format={f}").status_code == 200
    pool = user.post(f"/api/v1/projects/{pid}/chat", json={"text": "add a swimming pool on the terrace"}).json()
    assert "too heavy" in pool["reply"] and not pool["operations"]

