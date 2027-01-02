"""Small talk, questions, and changes asked in everyday words, once there is a house: "the kitchen is too small", "make it look like a palace", "how big is the hall".

It answers what it can, turns what it understands into operations, and hands the rest of the message on to the other readers.
"""
import re
from ..geometry.build import front_door
from ..geometry.plot import OPPOSITE, seen_from
from ..ops.fittings import LOOKS
from ..schemas.operations import Operation
from ..schemas.plan import Plan, Room
from . import brief, fittings
from .explainer import called, name, say
from .parser import KIND_WORDS, NUM, NUMBERS, SPOKEN, UNIT

GREET = r"(?:hi+|hello+|hey+|hai+|good\s*(?:morning|afternoon|evening|night)|namaste|vanakkam|வணக்கம்|ஹாய்|ஹலோ)(?:\s*(?:there|bro|sir|madam|friend|dear|da|buddy|everyone|build\s*right))*"
THANKS = r"(?:ok(?:ay)?\s*)?(?:thanks?(?:\s*(?:you|a lot|so much|very much|bro|da))*|thank\s*u|tq|nandri|நன்றி\S*)"
PRAISE = (r"(?:(?:wow|super|nice|great|good|perfect|awesome|excellent|beautiful|lovely|cool|amazing|fantastic|ok(?:ay)?|fine|done|yes|correct|very|so|really|this|it|that|the|house|home|plan"
        r"|design|is|looks?|i|like|love|now|all|bro|da|and|work(?:ing|s)?|job|well|"
          r"அருமை\S*|சூப்பர்\S*|நல்லா\S*|நன்றாக\S*|இருக்கு\S*|உள்ளது)[\s,.!]*)+")
DISLIKE = (r"\b(?:i\s*)?(?:do\s*not|don'?t|did\s*not|didn'?t)\s*(?:really\s*)?like\s*(?:(?:this|it|that|the)\b\s*(?:house|home|design|plan|layout|one|model|look)?|(?:house|design|plan))\b"
        r"|\b(?:this|it|the\s*(?:house|design|plan))\s*(?:is|looks?)\s*(?:not\s*(?:good|nice|ok(?:ay)?)|bad|ugly|boring|worst|terrible|awful)\b|\bnot\s*(?:good|nice)\b|பிடிக்கவில்லை|பிடிக்கல")
ASKS = (r"^\s*(?:what|how|why|where|which|who|when|is|are|does|do|did|can\s*(?:i|we|this|it)|could\s*(?:i|we)|should\s*(?:i|we)|will|tell\s*me|explain|என்ன|எப்படி|எவ்வளவு|எத்தனை|ஏன்|எங்கே"
        r"|யார்)\b|\?\s*$|எவ்வளவு|எத்தனை")
ORDER = r"\b(?:can|could|will|would)\s*you\b|\b(?:can|could)\s*(?:i|we)\s*(?:have|get|add|put)\b|\bhow\s*about\s*(?:a|an|adding|putting)\b"
SMALL = (r"\b(?:too|very|so|really|bit|little|quite)\s*(?:small|narrow|tight|tiny|congested|cramped|short)\b|\b(?:is|are|looks?|feels?)\s*(?:small|narrow|tight|congested|cramped)\b"
        r"|\bnot\s*(?:big|large|spacious|wide)\s*enough\b|\bneeds?\s*(?:more|extra)\s*space\b|\bmore\s*spacious\b|சின்னதா|சிறியதாக")
LARGE = r"\b(?:too|very|so|really|bit|little|quite)\s*(?:big|large|wide|huge|long)\b|\b(?:is|are|looks?|feels?)\s*(?:huge)\b|\breduce\b|ரொம்ப\s*பெரு|மிகப்\s*பெரி"
GROW = r"\bbigger\b|\blarger\b|\bwider\b|\blonger\b|\bincrease\b|\benlarge\b|\bexpand\b|\bextend\b|\bbroader\b|பெரிதா|பெருசா"
SHRINK = r"\bsmaller\b|\breduce\b|\bshrink\b|\bdecrease\b|\bnarrower\b|\bshorter\b|சிறிதா|சின்னதா"
GO = r"\b(?:move|shift|put|place|keep|take|bring|change)\b|நகர்த்த|மாற்ற|வை(?:க்க)?"
ALL_ROOMS = {**brief.ROOMS, **{k: v for k, v in KIND_WORDS.items() if k != "stair"}}
LOOK_LIKE = [
    ("traditional", r"palace|palatial|royal|king'?s|aranmanai|mahal|haveli|chettinad|kerala|village|temple|heritage|antique|அரண்மனை\S*|பாரம்பரிய\S*"),
    ("classic", r"villa|european|roman|colonial|bungalow|castle|mansion|hotel|resort|rich|grand|luxur\w*|expensive|premium"),
    ("minimal", r"minimal\w*|simple|plain|clean|japan\w*|scandi\w*"), ("tropical", r"tropical|bali\w*|green|nature|natural|eco\w*|forest|farm\s*house"),
    ("modern", r"modern|contempor\w*|latest|stylish|trendy|glass|new\s*style|ultra|நவீன\S*"),
]


def _room_kind(r: Room) -> str:
    return r.style.get("use") or r.type


def master(plan: Plan) -> Room | None:
    """The bedroom people mean by the master bedroom: the largest with a bathroom of its own."""
    own = {r.attached_to for r in plan.rooms if r.type == "bathroom"}
    beds = [r for r in plan.rooms if r.type == "bedroom" and _room_kind(r) == "bedroom"]
    return max(beds, key=lambda r: (r.id in own, r.w * r.h), default=None)


def rooms_in(t: str, plan: Plan, selected: str | None = None) -> list[Room]:
    """The rooms of the plan that the words mean. "All bedrooms" and "bedrooms" are every one of them."""
    out: list[Room] = [r for r in plan.rooms if r.label and re.search(rf"(?<!\w){re.escape(r.label)}", t, re.I)]
    if out:
        return out
    found = [(m.start(), -m.end(), kind, m) for kind, words in ALL_ROOMS.items() for m in re.finditer(words, t, re.I)]
    for at, _, kind, m in sorted(found, key=lambda x: x[:2]):
        if not any(x[0] < at < -x[1] for x in found):                 # in the order they were said
            same = [r for r in plan.rooms if not r.auto and r.id != "stair_roof" and _room_kind(r) == kind]
            if kind == "sitout" and not same or not same:
                continue
            n = re.match(r"\s*(\d)(?![\d.]|\s*(?:x|by|ft|feet|m\b))", t[m.end():])
            before = t[max(0, m.start() - 16):m.start()]
            if n:
                got = [r for r in same if r.id.endswith(f"_{n[1]}")]
            elif re.search(r"\b(?:all|every|each|both)\b", before, re.I) or re.search(r"s$", m[0]) and len(same) > 1 and kind != "stair":
                got = same
            elif selected in [r.id for r in same]:
                got = [r for r in same if r.id == selected]
            elif kind == "bathroom" and re.search("attached|master", before, re.I) and (bed := master(plan)):
                got = [r for r in same if r.attached_to == bed.id] or same[:1]
            elif kind == "bedroom" and re.search("master|main|big", before, re.I):
                got = [master(plan) or same[0]]
            else:
                got = same[:1]
            out += [r for r in got if r not in out]
    return out


def things_in(t: str, plan: Plan, selected: str | None = None) -> list:
    """Things of the plan that the words mean."""
    out = [f for f in plan.features if f.label and re.search(rf"(?<!\w){re.escape(f.label)}", t, re.I)]
    for k in brief.tokens(t):
        if k.kind == "F" and k.value not in ("garden", "custom"):
            style = next((s for s, w in brief.STATUES.items() if re.search(w, k.m[0], re.I)), "") if k.value == "statue" else ""
            out += [f for f in plan.features if f.kind == k.value and style in ("", f.style) and f not in out]
    return out or [f for f in plan.features if f.id == selected and re.search(r"\b(?:it|this|that)\b|இதை|அதை", t, re.I)]


def _number(t: str, what: str) -> int | None:
    m = re.search(rf"(\d+|{'|'.join(w for w in NUMBERS if w.isascii() and w not in ('a', 'an', 'another'))})\s*{what}", t, re.I)
    return None if not m else int(m[1]) if m[1].isdigit() else NUMBERS.get(m[1].lower()) or SPOKEN.get(m[1].lower())


class Talk:
    def __init__(self, text: str, plan: Plan, selected: str | None, lang: str):
        self.t, self.plan, self.selected, self.lang = text, plan, selected, lang
        self.ops: list[Operation] = []

    def op(self, op: str, **p) -> None:
        self.ops.append(Operation(op=op, params={k: v for k, v in p.items() if v is not None}))

    def say(self, key: str, **kw) -> None:
        self.op("note", text=say(key, self.lang, **kw)[:900])

    def cut(self, words: str) -> bool:
        """Takes what was understood out of the message."""
        t = re.sub(words, " ", self.t, count=1, flags=re.I)
        if t == self.t:
            return False
        self.t = re.sub(r"^[\s,.;!?]+|^\s*(?:and|so|but|then)\b[\s,]*", "", t, flags=re.I).strip()
        return True

    def run(self) -> tuple[list[Operation], str]:
        """The operations, and what is left of the message for the other readers."""
        for f in (self.talk, self.question, self.opinion, self.total, self.levels, self.looks, self.start, self.colours, self.living, self.glass, self.stairs, self.door, self.size, self.thing,
                  self.room, self.table, self.bed, self.elsewhere, self.limits):
            if not self.t.strip(" ,.;!?") or f():
                return self.ops, ""
        return self.ops, self.names()

    # --- each returns True when the whole message is dealt with ---

    def talk(self) -> bool:
        if re.fullmatch(rf"{GREET}[\s.!,]*", self.t, re.I):
            self.say("hello")
            return True
        if re.fullmatch(rf"(?:{PRAISE})?{THANKS}[\s.!,]*(?:{PRAISE})?", self.t, re.I):
            self.say("welcome")
            return True
        if len(self.t) < 70 and re.fullmatch(PRAISE, self.t.strip(), re.I) and not re.fullmatch(r"(?:yes|ok(?:ay)?|now|this|it|that|all|the|house)[\s.!]*", self.t, re.I):
            self.say("glad")
            return True
        self.cut(rf"^\s*{GREET}[\s,.!]+(?=\S)")
        self.cut(rf"[\s,.!]*\b{THANKS}[\s.!]*$")
        return False

    def question(self) -> bool:
        t, plan = self.t, self.plan
        if not re.search(ASKS, t, re.I) or re.search(ORDER, t, re.I):
            return re.fullmatch(r"\s*(?:help|help\s*me|உதவி)[\s.!]*", t, re.I) is not None and not self.say("can_do")
        if re.search(r"\b(?:cost|price|budget|rate|amount|rupees|lakhs?|money|expens\w*)\b|செலவு|விலை|பட்ஜெட்", t, re.I):
            self.say("cost")
        elif re.search(r"\b(?:legal|problems?|mistakes?|errors?|allowed|approv\w*|rules?|permission|permit|law|correct|safe|strong|ok(?:ay)?|possible\s*to\s*build)\b|அனுமதி|சட்ட|விதி", t, re.I):
            from ..rules.tn_residential import run_all
            bad = [c for c in run_all(plan) if c.status == "FAIL"]
            from .explainer import title
            self.say("legal_bad" if bad else "legal_ok", what=", ".join(title(c, self.lang) for c in bad))
        elif re.search(r"\bhow\s*many\b|\bnumber\s*of\b|எத்தனை", t, re.I):
            if re.search(r"\bfloors?\b|\bstor(?:ey|ie)s\b|மாடி|தள", t, re.I):
                self.say("count_floors", n=plan.floors)
            else:
                kinds = [k for k, w in ALL_ROOMS.items() if re.search(w, t, re.I)]
                count = {k: [r for r in plan.rooms if not r.auto and _room_kind(r) == k] for k in kinds or ("bedroom", "bathroom")}
                from .explainer import kind_name
                self.say("count", what=", ".join(f"{kind_name(k, self.lang)}: {len(v)}" for k, v in count.items()))
        elif re.search(r"\b(?:how\s*(?:big|large|long|wide|small|much\s*(?:area|space))|size|area|dimensions?|measurements?|square\s*feet|sq\.?\s*ft)\b|அளவு|பரப்ப|எவ்வளவு\s*பெரி", t, re.I):
            got = rooms_in(t, plan, self.selected) or [r for r in plan.rooms if r.id == self.selected and re.search("this|it|இது", t, re.I)]
            if got:
                from ..export.drawing import feet
                self.op("note", text=" ".join(say("room_size", self.lang, name=name(plan, r.id, self.lang), w=feet(r.w), h=feet(r.h), area=round(r.w * r.h / 0.09290304)) for r in got)[:900])
            elif found := [f for f in things_in(t, plan, self.selected) if f.w]:
                from ..export.drawing import feet
                self.op("note", text=" ".join(say("thing_size", self.lang, name=called(f, self.lang), w=feet(f.w), h=feet(f.h)) for f in found)[:900])
            else:
                from ..geometry import metrics
                floors = [metrics.footprint(plan, k) for k in range(plan.floors)]
                self.say("house_size", plot=round(plan.plot.width_m * plan.plot.depth_m / 0.09290304), area=round(sum(b[2] * b[3] for b in floors) / 0.09290304), n=plan.floors)
        elif re.search(brief.VASTU, t, re.I):
            self.say("vastu_what")
        elif re.search(r"^\s*where\b|எங்கே", t, re.I) and (got := rooms_in(t, plan, self.selected)):
            self.op("note", text=" ".join(self._where(r) for r in got)[:900])
        elif re.search(r"\b(?:what|how)\s*(?:can|do|should|could|will|else)\b|\bwho\s*are\b|\bwhat\s*(?:is|are)\s*(?:this|you|your)\b|\bhelp\b|என்ன\s*செய்ய", t, re.I):
            self.say("can_do")
        elif brief.wants(t, plan) or re.search(rf"{fittings.ADD}|{GO}|{GROW}|{SHRINK}", t, re.I):
            return False                      # an order with a question mark
        else:
            self.op("ask_clarification", question=say("no_answer", self.lang))
        return True

    def _where(self, r: Room) -> str:
        from ..ops.features import side_of
        u, v = side_of(self.plan, r)
        side = "left" if u < 0.36 else "right" if u > 0.64 else ""
        deep = "front" if v < 0.36 else "back" if v > 0.64 else ""
        where = " ".join(say(f"at_{k}", self.lang) for k in (deep, side) if k) or say("at_middle", self.lang)
        return say("where_is", self.lang, name=name(self.plan, r.id, self.lang), floor=r.floor if r.floor else say("ground", self.lang), where=where)

    def opinion(self) -> bool:
        m = re.search(DISLIKE, self.t, re.I)
        if not m:
            return False
        if rooms_in(m[0], self.plan) or len(rooms_in(self.t, self.plan)) == 2 and re.search(brief.RELATIONS["near"], self.t, re.I):
            return False
        self.cut(DISLIKE + r"[^,.;!]*")
        if len(re.findall(r"\w{2,}", self.t)) < 2:
            self.op("new_design")
            return True
        return False

    def total(self) -> bool:
        """"Make it 4 bedrooms" is how many there are to be in all."""
        m = re.search(r"\b(?:make|change|convert|turn|set)\s*(?:it|this|(?:the|my)\s*(?:house|home|plan))?\s*(?:in)?(?:to)?\s*(?:a\s*)?(?P<n>[1-8]|one|two|three|four|five|six)\s*-?\s*(?:bhk"
                r"|" + KIND_WORDS["bedroom"] + ")", self.t, re.I)
        if not m or re.search(r"\b(?:more|extra|another|add)\b", self.t, re.I) or len(self.t) > 60:
            return False
        want = int(m["n"]) if m["n"].isdigit() else NUMBERS[m["n"].lower()] if m["n"].lower() in NUMBERS else 6
        beds = [r for r in self.plan.rooms if r.type == "bedroom" and _room_kind(r) == "bedroom"]
        if len(beds) == want:
            self.say("beds_already", n=want)
        elif len(beds) < want:
            self.op("add_room", type="bedroom", count=want - len(beds), floor=min(1, self.plan.floors - 1) or None)
        else:
            main = master(self.plan)
            for r in sorted((r for r in beds if r is not main), key=lambda r: r.w * r.h)[:len(beds) - want]:
                self.op("remove_room", target=r.id)
        return True

    def levels(self) -> bool:
        t, plan = self.t, self.plan
        if plan.floors > 1 and re.search(r"\b(?:only|just)\s*(?:one|1|a\s*single|ground)\s*(?:floor|stor\w+)|\b(?:one|1|single|ground)\s*(?:floor|stor\w+)\s*(?:only|house|is\s*enough)"
                r"|\b(?:remove|delete|no\s*need\s*(?:of|for)?|don'?t\s*(?:want|need)|without)\s*(?:the\s*|a\s*)?(?:first|1st|upper|top|second|2nd|up\s*stairs?)\s*(?:floor)?\b"
                                         r"|தரைத்தளம்\s*(?:மட்டும்|போதும்)|ஒரே\s*தளம்", t, re.I):
            if re.search(r"\b(?:first|1st|upper|top|second|2nd)\s*floor\b", t, re.I) and plan.floors > 2:
                self.op("set_floors", floors=plan.floors - 1)
                return True
            keep = [r for r in plan.rooms if r.floor == 0 and not r.auto and r.type != "stair"]
            if len([r for r in plan.rooms if not r.auto]) > len(keep):
                # the same rooms, all on the ground
                self.op("start_over")
                for r in plan.rooms:
                    use = _room_kind(r)
                    if r.auto or r.type == "stair" or r.attached_to or use in ("lounge", "balcony", "passage", "dressing"):
                        continue
                    own = any(q.type == "bathroom" and q.attached_to == r.id for q in plan.rooms)
                    self.op("add_room", type=use, label=r.label if use == "custom" else None, own_bath=own or None,
                            side=r.side, open=r.open or None, wide=r.wide or None, spaces=r.spaces if r.spaces > 1 else None)
                if plan.garden:
                    self.op("set_garden", on=True)
                self.say("one_floor")
            else:
                self.op("set_floors", floors=1)
            return True
        if re.search(r"\bup\s*stairs?\b|\bfirst\s*floor\b", t, re.I) and plan.floors == 1 and re.search(r"\b(?:the|my|our|this)\s*$", t[:t.lower().find("upstairs")], re.I):
            return False
        return False

    def looks(self) -> bool:
        m = (re.search(r"\b(?:look|feel|seem|appear)\w*\s*(?:like\s*)?(?:a\s*|an\s*|more\s*|very\s*)?(?P<w>[\w' ]+)", self.t, re.I)
             or re.search(r"\b(?:make|change|convert|turn|give)\s*(?:it|this|(?:the|my|our)\s*(?:house|home|outside|elevation|exterior|front|look|style|design))(?:\s*(?:of\s*the\s*house"
                     r"|look|style|design))?\s*(?:in)?(?:to\s*)?(?:be\s*)?(?:a\s*|an\s*|more\s*|very\s*|look\s*)*(?P<w>[\w' ]+)", self.t, re.I)
             or re.search(r"\b(?:i\s*(?:want|need|like|prefer)\s*(?:a\s*|an\s*|the\s*)?)(?P<w>[\w' ]+)\s*(?:look|style|elevation|exterior|finish)\b", self.t, re.I)
             or re.search(r"(?P<w>அரண்மனை|நவீன|பாரம்பரிய|எளிமை)\S*", self.t))
        if not m or rooms_in(self.t, self.plan) or re.search(r"\bwindows?\b|\bstair|\bdoors?\b|\bpool\b", self.t, re.I):
            return False
        look = next((k for k, w in LOOK_LIKE if re.search(rf"(?<!\w)(?:{w})", m["w"], re.I)), None)
        if look is None and re.search(r"\b(?:different|another|other|better|nicer|more\s*beautiful|beautiful|nice|good)\b", m["w"], re.I) and not fittings.hue(self.t):
            self.op("new_design")
            return True
        if look is None or look not in LOOKS:
            return False
        ask = {"look": look}
        if re.search("glass", self.t, re.I):
            ask["railing"] = "glass"
            self.op("set_finish", **ask)
            self.op("set_style", part="windows", choice="full")
        else:
            self.op("set_finish", **ask)
        if re.search(r"palace|royal|castle|king|அரண்மனை", m["w"], re.I):
            self.say("palace")
        return True

    def start(self) -> bool:
        t = self.t
        if re.fullmatch(rf"\s*(?:please\s*|i\s*want\s*to\s*)*(?:(?:{brief.AFRESH})|(?:remove|delete|clear|erase)\s*(?:everything|all|the\s*(?:whole\s*)?(?:house|plan)|all\s*(?:the\s*)?rooms?))"
                        r"[\s.!]*(?:please)?[\s.!]*", t, re.I) and not re.search("new", t, re.I):
            self.op("start_over")
            self.say("emptied")
            return True
        if re.fullmatch(r"\s*(?:please\s*|can\s*you\s*)*(?:show|give|make|try|do|i\s*(?:want|need))?\s*(?:me|us|it)?\s*(?:surprise\s*me|something\s*(?:special|different|new|else|unique|better|nice)|"
                        r"an?\s*(?:different|new|another|unique)\s*(?:one|style|house)|another\s*(?:one)?|one\s*more\s*(?:design|plan)?|differently)[\s.!?]*", t, re.I):
            self.op("new_design")
            return True
        if re.search(r"\b(?:face|facing|rotate|turn)\b", t, re.I) and re.search(r"\b(?:house|home|plan|building)\b", t, re.I) and not rooms_in(t, self.plan):
            self.say("facing", side=say("side_" + self.plan.plot.road_sides[0], self.lang))
            return True
        if re.search(brief.VASTU, t, re.I) and not brief.wants(t, self.plan):
            road = self.plan.plot.road_sides[0]
            for r, side in ((next((r for r in self.plan.rooms if r.type == "kitchen"), None), "E"), (next((r for r in self.plan.rooms if r.type == "pooja"), None), "N"), (master(self.plan), "W")):
                if r:
                    self.op("change_room", target=r.id, side=seen_from(road, side))
            self.say("vastu")
            return True
        return False

    def living(self) -> bool:
        """What people say about their life: cars, work, old parents. And what a room is to have."""
        t, plan = self.t, self.plan
        cars = re.search(r"(?<![\d.])(?P<n>[2-4]|two|three|four)\s*(?:big\s*)?cars?\b(?!\s*type)", t, re.I)
        if cars and not re.search(fittings.TAKE, t, re.I):
            n = int(cars["n"]) if cars["n"].isdigit() else NUMBERS[cars["n"].lower()]
            have = [r for r in plan.rooms if r.type == "parking"]
            if sum(r.spaces for r in have) >= n:
                self.say("cars_already", n=n)
                return True
            if have:
                self.op("change_room", target=have[0].id, spaces=n - sum(r.spaces for r in have[1:]))
            else:
                self.op("add_room", type="parking", spaces=n)
            return True
        if re.search(r"\bwork\w*\s*(?:from|at)\s*home\b|\bwfh\b", t, re.I) and not any(_room_kind(r) in ("office", "study") for r in plan.rooms):
            self.op("add_room", type="office")
            return True
        rooms = [r for r in rooms_in(t, plan, self.selected)]
        beds = [r for r in rooms if r.type == "bedroom"]
        if beds and re.search(rf"\b(?:attach\w*|own)\s*(?:{KIND_WORDS['bathroom']})|(?:{KIND_WORDS['bathroom']})\s*(?:attached\s*)?(?:to|for|in|inside)\b", t, re.I) \
                and not re.search(r"\b(?:new|another|more)\b[^,.]*\bbed\s*room", t, re.I) \
                and re.search(rf"(?:{KIND_WORDS['bedroom']})\s*\d|\b(?:all|every|each|both|the|my|master)\b[^,.]*(?:{KIND_WORDS['bedroom']})", t, re.I) and not re.search(fittings.TAKE, t, re.I):
            bare = [r for r in beds if not any(q.type == "bathroom" and q.attached_to == r.id for q in plan.rooms)]
            for r in bare:
                self.op("change_room", target=r.id, own_bath=True)
            if not bare:
                self.say("baths_already")
            return True
        if beds and re.search(brief.ROOMS["balcony"], t, re.I) and re.search(r"\b(?:to|for|in|with|have|needs?|of|from)\b|க்கு", t, re.I) \
                and re.search(rf"(?:{KIND_WORDS['bedroom']})\s*\d|\b(?:all|every|each|both|the|my|master)\b[^,.]*(?:{KIND_WORDS['bedroom']})", t, re.I) \
                and not re.search(fittings.TAKE, t, re.I) and not fittings.outside(t):
            up = [r for r in beds if r.floor]
            for r in up:
                self.op("change_room", target=r.id, balcony="any")
            if not up:
                self.say("balcony_low")
            return True
        kitchen = next((r for r in rooms if r.type == "kitchen"), None)
        if kitchen and len(rooms) < 3 and (m := re.search(r"\bopen\b|\bclosed?\b|\bremove\s*the\s*wall|திறந்த|மூடிய", t, re.I)) \
                and not re.search(r"\bshel|\bdoor|\bwindow|\bclose\s*to\b", t, re.I) and not fittings.choice(t):
            want = not re.match("close|மூடிய", m[0], re.I)
            if kitchen.open == want:
                self.say("open_already" if want else "closed_already")
            else:
                self.op("change_room", target=kitchen.id, open=want)
            return True
        if len(rooms) > 1 and re.search(r"\b(?:same|equal|similar)\s*(?:size|area)?\b|சம(?:மான|மாக)|ஒரே\s*அளவு", t, re.I):
            w, h = (round(sum(getattr(r, k) for r in rooms) / len(rooms), 2) for k in "wh")
            for r in rooms[:6]:
                self.op("resize_room", target=r.id, w=w, h=h, unit="m")
            return True
        if len(rooms) == 2 and re.search(brief.RELATIONS["near"], t, re.I) and re.search(DISLIKE + r"|\b(?:wrong|problem|smell|awkward|bad|not\s*(?:good|nice|ok))\b", t, re.I):
            self.op("change_room", target=rooms[0].id, side={"left": "right", "right": "left"}.get(self._lean(rooms[1]), "back"))
            return True
        return False

    def _lean(self, r: Room) -> str:
        from ..ops.features import side_of
        return "left" if side_of(self.plan, r)[0] < 0.5 else "right"

    def colours(self) -> bool:
        """"White and blue": the set of the colour that is not white."""
        t = self.t
        if not re.search(fittings.PAINT, t, re.I) or rooms_in(t, self.plan) or re.search(r"\bwalls?\b", t, re.I) and not re.search(r"\b(?:house|home|out\s*side|exterior)\b", t, re.I):
            return False
        names = [n for w, n, _ in fittings.HUES if re.search(w, t, re.I)]
        if len(names) > 1:
            self.op("set_finish", paint=next((n for n in names if n != "ivory"), names[0]))
            return True
        return False

    def glass(self) -> bool:
        """Larger or ordinary windows, in a room or in the whole house."""
        t = self.t
        if re.search(r"\bglass\s*(?:walls?|house|front|facade)\b|\bwalls?\s*(?:of|in|to)\s*glass\b|கண்ணாடிச்?\s*சுவர்", t, re.I):
            rooms = rooms_in(t, self.plan, self.selected)
            for r in rooms or [None]:
                self.op("set_style", part="windows", choice="full", room=r.id if r else None)
            self.say("glass_walls")
            return True
        if not re.search(r"\bwindows?\b|ஜன்னல்", t, re.I) or re.search(r"\b(?:remove|delete|no)\b|நீக்|வேண்டாம்", t, re.I):
            return False
        choice = ("full" if re.search(r"full|floor\s*to\s*(?:ceiling|floor)|french|glass\s*wall|whole|முழு", t, re.I) else "large" if re.search(rf"{GROW}|\b(?:big|large|wide|huge)\b|{SMALL}"
                rf"|பெரிய", t, re.I)
                  else "usual" if re.search(rf"{SHRINK}|\b(?:small|normal|usual|ordinary)\b|{LARGE}", t, re.I) else None)
        if fittings.item(t):
            return False
        if choice is None or re.search(r"\b(?:north|south|east|west)\b|வடக்|தெற்|கிழக்|மேற்", t, re.I) and re.search(r"\badd\b|சேர்", t, re.I):
            return False
        rooms = rooms_in(t, self.plan, self.selected)
        for r in rooms or [None]:
            self.op("set_style", part="windows", choice=choice, room=r.id if r else None)
        return True

    def stairs(self) -> bool:
        t = self.t
        look = next((q for q, w in (("glass", "glass|கண்ணாடி"), ("steel", "steel|metal|iron|ஸ்டீல்|இரும்பு"), ("wood", r"wood\w*|மர"), ("stone", "stone|granite|marble"
                "|கல்")) if re.search(w, t, re.I)), None)
        if not look or not re.search(rf"(?:{KIND_WORDS['stair']})|\bsteps\b", t, re.I) or re.search(r"\bterrace\b|மொட்டை", t, re.I) or not any(r.id == "stair_1" for r in self.plan.rooms):
            return False
        self.op("change_room", target="stair_1", look=look)
        return True

    def door(self) -> bool:
        t = self.t
        if not re.search(r"\b(?:front|main|entrance|entry)\s*(?:door|entrance|entry)\b|\bentrance\b|வாசல்|முன்\s*கதவ", t, re.I) or not re.search(rf"{GO}|\bshould\b"
                rf"|\bwant\b", t, re.I) or brief.wants(t, self.plan):
            return False
        d, road = front_door(self.plan), self.plan.plot.road_sides[0]
        if d is None:
            return False
        sides = {seen_from(road, s): s for s in "NSEW"}
        compass = next((s for s, w in (("N", "north|வடக்"), ("S", "south|தெற்"), ("E", "east|கிழக்"), ("W", "west|மேற்")) if re.search(w, t, re.I)), None)
        seen = next((k for k in ("left", "right", "back", "front") if re.search(rf"\b{k}\b(?!\s*(?:door|entrance|entry))", t, re.I)), None)
        wall = compass or sides.get(seen or "")
        if wall is None and re.search(r"\bside\b", t, re.I):
            u = next((r.x + r.w / 2 for r in self.plan.rooms if r.id == d.room), 0)
            wall = next((w for w in (sides["left"], sides["right"]) if self._outer(d.room, w)), None) or (sides["left"] if u else None)
        if wall is None:
            return False
        self.op("move_door", door=d.id, wall=wall)
        return True

    def _outer(self, rid: str, wall: str) -> bool:
        """Whether a room is at that side of the house."""
        r = next(r for r in self.plan.rooms if r.id == rid)
        edge = {"W": (r.x, min), "E": (-r.x - r.w, min), "S": (r.y, min), "N": (-r.y - r.h, min)}[wall][0]
        every = [{"W": q.x, "E": -q.x - q.w, "S": q.y, "N": -q.y - q.h}[wall] for q in self.plan.rooms if q.floor == r.floor]
        return edge < min(every) + 0.3

    def size(self) -> bool:
        """"The kitchen is too small", "bedroom 2 is very big, reduce it", "make both bedrooms bigger"."""
        t = self.t
        up = 1 if re.search(f"{SMALL}|{GROW}", t, re.I) else -1 if re.search(f"{LARGE}|{SHRINK}", t, re.I) else 0
        if re.search(SMALL, t, re.I) is None and re.search(f"{LARGE}|{SHRINK}", t, re.I):
            up = -1
        if not up or re.search(r"\b(?:add|swap|windows?|doors?|ceiling|sofa|bed|wardrobe|cupboard|table|wall|gate|tv)\b", t, re.I) or re.search(rf"{NUM}\s*{UNIT}?\s*(?:x|by|×)\s*{NUM}", t, re.I):
            return False
        if not rooms_in(t, self.plan) and things_in(t, self.plan, self.selected):
            return False
        rooms = rooms_in(t, self.plan, self.selected)
        if not rooms and re.search(r"\b(?:house|home|plan)\b|வீடு", t, re.I):
            if up > 0 and re.search(SMALL + r"|\bhouse\b", t, re.I):
                self.say("house_bigger")
                return True
            return False
        if len(rooms) < 2 and not re.search(f"{SMALL}|{LARGE}|master|attached", t, re.I) or not rooms:
            return False
        by = re.search(rf"{NUM}\s*{UNIT}", t, re.I)
        unit = "m" if by and re.search(r"m|மீ", by[0], re.I) and not re.search("ft|feet|foot|அடி", by[0], re.I) else "ft"
        for r in rooms[:6]:
            self.op("resize_room", target=r.id, delta=(float(by[1]) if by else 1.0) * up, unit=unit if by else None)
        return True

    def thing(self) -> bool:
        """Move, turn or resize something that is in the plan already."""
        t, plan = self.t, self.plan
        found = things_in(t, plan, self.selected)
        if not found or re.search(r"\b(?:add|another|one\s*more|remove|delete|new)\b|சேர்|நீக்|வேண்டாம்", t, re.I):
            return False
        f = found[0]
        m = re.search(rf"{NUM}\s*{UNIT}?\s*(?:x|by|×)\s*{NUM}\s*(?P<u>{UNIT})?", t, re.I)
        tall = re.search(rf"{NUM}\s*(?P<u>{UNIT})\s*(?:tall|high|height)", t, re.I)
        scale = 1.35 if re.search(f"{GROW}|{SMALL}", t, re.I) else 0.75 if re.search(f"{SHRINK}|{LARGE}", t, re.I) else None
        if m or tall or scale:
            u = (m or tall)["u"] if m or tall else None
            self.op("change_feature", target=f.id, w=float(m[1]) if m else None, d=float(m[2]) if m else None, h=float(tall[1]) if tall else None, scale=None if m or tall else scale,
                    unit="m" if u and re.match("m|மீ", u, re.I) else "ft" if m or tall else None)
            return True
        if not re.search(GO + r"|\bshould\s*be\b|\bwant\b", t, re.I):
            return False
        side = next((k for k, w in brief.PLACES.items() if re.search(w, t, re.I)), None)
        rooms = [r for r in rooms_in(t, plan)]
        on_roof = re.search(brief.ON_ROOF, t, re.I) is not None
        if rooms:
            inside = re.search(r"\b(?:in|into|inside)\s*(?:the\s*|my\s*)?(?:master\s*|main\s*)?(?:" + "|".join(ALL_ROOMS.values()) + ")|உள்ளே"
                    "|க்குள்", t, re.I) and _room_kind(rooms[0]) not in ("balcony", "sitout", "parking", "courtyard")
            self.op("change_feature", target=f.id, **({"room": rooms[0].id} if inside else {"near": rooms[0].id}))
        elif on_roof:
            self.op("change_feature", target=f.id, roof=True)
        elif len(found) > 1 and re.search(r"\b(?:near|beside|next\s*to|close\s*to)\b", t, re.I):
            self.op("change_feature", target=f.id, near=found[1].id)
        elif side or re.search(r"\b(?:garden|out\s*side)\b|வெளியே", t, re.I):
            self.op("change_feature", target=f.id, side=side if side in ("left", "right", "front", "back") else "front", roof=False if f.roof else None)
        elif re.search(r"\bother\s*side|\bopposite\s*side|\bsome\s*where\s*else|\bdifferent\s*place|வேறு\s*(?:இட|பக்க)", t, re.I):
            self.op("change_feature", target=f.id, side={"left": "right", "right": "left", "front": "back", "back": "front"}[self._seen(f)])
        else:
            return False
        return True

    def _seen(self, f) -> str:
        p, (x, y) = self.plan.plot, (f.x + f.w / 2, f.y + f.h / 2)
        u, v = x / p.width_m - 0.5, y / p.depth_m - 0.5
        u, v = {"S": (u, v), "N": (-u, -v), "W": (-v, u), "E": (v, -u)}[p.road_sides[0]]
        return ("left" if u < 0 else "right") if abs(u) > abs(v) else "front" if v < 0 else "back"

    def room(self) -> bool:
        """"I want the kitchen on the other side", "the pooja should be in the front"."""
        t, plan = self.t, self.plan
        if not re.search(rf"{GO}|\bshould\b|\bwant\b|\bneed\b|வேண்டும்", t, re.I) or re.search(r"\b(?:add|another|one\s*more|new|doors?|windows?|bed(?!\s*room)|sofa|tv|with)\b"
                r"|சேர்", t, re.I) or things_in(t, plan):
            return False
        if re.search(rf"(?:{KIND_WORDS['stair']})", t, re.I) and not re.search("terrace|மொட்டை", t, re.I) and any(r.id == "stair_1" for r in plan.rooms):
            to = next((k for k in ("left", "right", "front", "back") if re.search(brief.PLACES[k], t, re.I)), "middle" if re.search(r"\bmiddle\b|\bcent(?:er|re)\b|நடுவில்", t, re.I) else None)
            if to and not rooms_in(t, plan):
                self.op("change_room", target="stair_1", side=to)
                return True
        rooms = [r for r in rooms_in(t, plan, self.selected) if _room_kind(r) not in ("balcony",)]
        missing = [k for k, w in ALL_ROOMS.items() if re.search(w, t, re.I) and not any(_room_kind(r) == k for r in plan.rooms)]
        if len(rooms) == 1 and len(missing) == 1 and re.search(brief.RELATIONS["near"], t, re.I) and missing[0] not in ("sitout", "balcony", "stair"):
            self.op("add_room", type=missing[0], beside=rooms[0].id)          # "put the kitchen near the dining", and there is no dining room yet
            return True
        if not rooms or fittings.item(re.sub(KIND_WORDS["bedroom"], " ", t, flags=re.I)) or brief.re.search("zq", t):
            return False
        r, road = rooms[0], plan.plot.road_sides[0]
        floor = re.search(r"\b(?:(?:to|on|in)\s*)?(?:the\s*)?(?:(?P<up>up\s*stairs|first\s*floor|1st\s*floor)|(?P<down>down\s*stairs|ground\s*floor))", t, re.I)
        if floor and re.search(GO, t, re.I) and len(rooms) == 1 and r.type not in ("stair", "parking"):
            to = 1 if floor["up"] else 0
            if to == r.floor:
                self.say("there_already", name=name(plan, r.id, self.lang))
            else:
                if to and plan.floors == 1:
                    self.op("set_floors", floors=2)
                self.op("change_room", target=r.id, floor=to)
            return True
        if re.search(r"\b(?:other|opposite|another|different)\s*(?:side|corner|place)\b|மறுபக்க|எதிர்ப்?\s*பக்க", t, re.I):
            here = [q for q in plan.rooms if q.floor == r.floor]
            x0, y0, x1, y1 = min(q.x for q in here), min(q.y for q in here), max(q.x + q.w for q in here), max(q.y + q.h for q in here)
            u, v = (r.x + r.w / 2 - x0) / (x1 - x0) - 0.5, (r.y + r.h / 2 - y0) / (y1 - y0) - 0.5
            at = ("W" if u < 0 else "E") if (abs(u) > 0.12 if road in "NS" else abs(u) > abs(v)) else ("S" if v < 0 else "N")
            self.op("move_room", target=r.id, side=OPPOSITE[at])
            return True
        side = next((k for k, w in brief.PLACES.items() if k in ("left", "right", "front", "back") and re.search(w, t, re.I)), None)
        if len(rooms) == 1 and r.type in ("stair", "parking") and (side or re.search(r"\bmiddle\b|\bcent(?:er|re)\b|நடுவில்", t, re.I)):
            self.op("change_room", target=r.id, side=side or "middle")
            return True
        if side and len(rooms) == 1 and not re.search(brief.RELATIONS["behind"] + "|" + brief.RELATIONS["near"], t, re.I):
            self.op("move_room", target=r.id, side=next(s for s in "NSEW" if seen_from(road, s) == side))
            return True
        return False

    def table(self) -> bool:
        """"A dining table for 8 people", with or without a dining room."""
        t = self.t
        if not re.search(r"\bdining\s*table|\btable\s*for\s*(?:\d|four|six|eight)|உணவு\s*மேசை", t, re.I) or re.search(fittings.TAKE, t, re.I):
            return False
        n = _number(t, r"(?:-?\s*(?:seat\w*|people|persons?|members?|chairs?"
                r"|பேர்))") or next((NUMBERS.get(m[1].lower()) or SPOKEN.get(m[1].lower()) or int(m[1]) for m in [re.search(r"for\s*(\d|four|six|eight)", t, re.I)] if m), None)
        if n is None and any(r.type == "dining" for r in self.plan.rooms):
            return False
        if not any(r.type == "dining" for r in self.plan.rooms):
            self.op("add_room", type="dining")
        if n:
            self.op("set_style", part="table", choice="four" if n <= 4 else "six" if n <= 6 else "eight", room=next((r.id for r in self.plan.rooms if r.type == "dining"), "dining_1"))
            if n > 8:
                self.say("table_most")
        if re.search(r"\bround\b|\bcircular\b|வட்ட", t, re.I):
            self.say("table_round")
        return True

    def elsewhere(self) -> bool:
        """Furniture in a room that usually has none of it: a TV in a bedroom, a wash basin in the hall."""
        t = self.t
        got = fittings.item(t)
        if not got or not re.search(fittings.ADD + "|" + GO, t, re.I) or re.search(fittings.TAKE, t, re.I):
            return False
        rooms = rooms_in(re.sub(fittings.ITEMS_BY_KIND[got[0]], " ", t, flags=re.I), self.plan, self.selected)
        if got[0] == "washer" and not rooms:
            best = max((r for r in self.plan.rooms if r.type == "bathroom" and "washer" not in r.extra), key=lambda r: (not r.attached_to, r.w * r.h), default=None)
            if best:
                self.op("add_item", kind="washer", room=best.id)
            return best is not None
        if not rooms or any(r.type in fittings.homes(got[0]) for r in rooms):
            return False
        from ..interior.view import words
        kind = {"tv": "walltv", "basin": "handbasin"}.get(got[0])
        for r in rooms[:6]:
            self.op("add_feature", kind=kind or "custom", label=None if kind else words(self.lang)["kinds"][got[0]], inside=True, room=r.id)
        if kind == "handbasin":
            self.say("basin_pipes")
        return True

    def bed(self) -> bool:
        """Furniture on the opposite wall."""
        t = self.t
        got = fittings.item(t)
        window = got and re.search(r"\b(?:near|under|beside|below|by|next\s*to|facing)\s*(?:the\s*|a\s*)?window|ஜன்னல்\s*(?:அருகே|அருகில்|பக்க)", t, re.I)
        if not window and not got or not window and not re.search(r"\b(?:other|opposite|another|different)\s*(?:side|wall)\b|\brotate\b|\bturn\b|மறுபக்க|எதிர்ப்?\s*(?:பக்க|சுவர்)", t, re.I):
            return False
        from ..interior.design import design
        kind = got[0]
        rooms = {r.id for r in rooms_in(re.sub(r"\bbeds?\b(?!\s*rooms?)", " ", t, flags=re.I), self.plan, self.selected)} or ({self.selected} if self.selected else set())
        here = [s for s in design(self.plan).items if s.spot.kind == kind and s.spot.wall and (not rooms or s.room.id in rooms)]
        if not here:
            return False
        if window:
            for s in here[:1] if not rooms else here:
                side = next((w.wall for w in self.plan.windows if w.room == s.room.id), None)
                if side:
                    self.op("place_item", item=s.id, wall=side)
            return bool(self.ops)
        for s in here[:1] if not rooms else here:
            self.op("place_item", item=s.id, wall=OPPOSITE[s.spot.wall])
        return True

    def limits(self) -> bool:
        """What every house here has in one fixed way, said with what can be done instead."""
        t = self.t
        if re.search(r"\bceilings?\b|\broof\b|\bfloor\b", t, re.I) and re.search(r"\b(?:higher|taller|high|height|raise|lower)\b", t, re.I) and not re.search("false|pop|terrace", t, re.I):
            self.say("no_double_height")
        elif re.search(r"\b(?:compound|boundary)\s*walls?\b|சுற்றுச்சுவர்", t, re.I) and not re.search(fittings.PAINT, t, re.I):
            self.say("compound")
        elif re.search(r"\bname\s*-?\s*(?:board|plate)\b|பெயர்\s*பலகை", t, re.I):
            self.say("name_board")
        elif re.search(r"\b(?:fans?|lights?|bulbs?|sockets?|plug\s*points?|switch(?:es)?|switch\s*boards?)\b|மின்விசிறி|ஃபேன்", t, re.I) and not fittings.choice(t) and not fittings.item(t) \
                and not brief.wants(t, self.plan) \
                and not re.search(r"\b(?:sun|natural|sky)\s*light|\blight\s*(?:blue|green|colou?r|yellow|pink)|\bmore\s*light\b|\b(?:garden|outdoor|gate)\b", t, re.I):
            self.say("points_there")
        elif re.search(r"\b(?:make|increase|extend)\b[^,.]*\b(?:garden|lawn|yard)\b|\b(?:garden|lawn|yard)\b[^,.]*\b(?:small|bigger)\b", t, re.I) and re.search(f"{GROW}|{SMALL}|\\bsmall\\b", t, re.I):
            self.say("garden_size")
        elif re.search(r"\b(?:temple\s*(?:tower|top|roof)|go+puram|shikhara?|vimanam?)\b|கோபுர", t, re.I):
            shrine = next((r for r in self.plan.rooms if r.type == "pooja"), None)
            if shrine:
                self.op("change_room", target=shrine.id, look="temple")
            else:
                self.op("add_room", type="pooja", look="temple")
        elif re.search(r"\b(?:pillars?|columns?)\b|தூண்", t, re.I) and re.search(r"\bfront\b|\bentrance\b|\bporch\b|\bout\s*side\b|முன்", t, re.I):
            self.op("set_finish", look="classic")
            self.say("front_pillars")
        elif re.search(r"\bseparate\s*(?:entrance|entry|stairs?|way)\b|\b(?:entrance|entry)\b[^,.]*\b(?:first|upper)\s*floor|தனி\s*(?:வாசல்|படி)", t, re.I):
            self.say("separate_entrance")
        elif re.search(r"\bsofas?\b", t, re.I) and re.search(r"\btv\b|television", t, re.I) and re.search(r"\b(?:face|facing|opposite|front)\b", t, re.I):
            self.say("sofa_tv")
        elif re.search(rf"(?:{KIND_WORDS['stair']})", t, re.I) and re.search(f"{GROW}|{SHRINK}|{SMALL}|{LARGE}|\\b(?:wide|narrow|steep)\\b", t, re.I):
            self.say("stairs_size")
        elif re.search(r"\bchimney\b|சிம்னி", t, re.I) and re.search("kitchen|சமைய", t, re.I):
            self.say("chimney")
        elif re.search(r"\b(?:a\.?c\.?|air\s*-?\s*condition\w*|ஏசி|ஏ\.சி)\b", t, re.I) and not re.search(r"\b(?:make|acre)\b", t, re.I):
            self.say("air")
        elif re.search(r"\bgate\b|கேட்", t, re.I) and re.search(f"{GROW}|{SMALL}|\\b(?:big|wide|large)\\b", t, re.I):
            cars = [r for r in self.plan.rooms if r.type == "parking"]
            if not cars:
                return False
            self.op("change_room", target=cars[0].id, wide=True)
            self.say("gate")
        elif re.search(r"\bpartition\b|\bventilat\w*|\b(?:fresh\s*air|sun\s*light|natural\s*light|more\s*light|brighter)\b|காற்றோட்ட|வெளிச்ச", t, re.I) and not brief.wants(t, self.plan):
            self.op("set_style", part="windows", choice="large", room=next((r.id for r in rooms_in(t, self.plan, self.selected)), None))
        elif re.search(r"\b(?:cheap\w*|low\s*(?:cost|budget)|less\s*(?:cost|money)|reduce\s*(?:the\s*)?(?:cost|budget)|budget)\b|செலவு|பட்ஜெட்", t, re.I):
            self.say("cheaper")
        else:
            return False
        return True

    def names(self) -> str:
        """Writes "master bedroom" as the number it has in this plan, for the other readers."""
        t = self.t
        if re.search(r"\b(?:add|another|new|more|want\s*(?:a|two|one)|need\s*(?:a|two|one))\b[^,.]*\bmaster\b", t, re.I) or re.search(r"\d\s*-?\s*bhk", t, re.I):
            return t
        bed = master(self.plan)
        if bed is None:
            return t
        bath = next((r for r in self.plan.rooms if r.type == "bathroom" and r.attached_to == bed.id), None)
        if bath:
            t = re.sub(rf"\b(?:master|main)\s*(?:bed\s*rooms?'?s?\s*)?(?:attached\s*)?(?:{KIND_WORDS['bathroom']})(?!\s*\d)", "bathroom " + bath.id.split("_")[1], t, flags=re.I)
        return re.sub(rf"\b(?:master|main)\s*(?:{KIND_WORDS['bedroom']})(?!\s*\d)", "bedroom " + bed.id.split("_")[1], t, flags=re.I)


VERB = (r"(?:add|put|place|keep|make|move|shift|change|remove|delete|swap|rename|build|give|i\s*(?:want|need|also)|we\s*(?:want|need)|also|paint|increase|reduce|the\s+\w+\s+(?:is|should)"
        r"|turn|install|need|want)\b")


def clauses(t: str) -> list[str]:
    """The separate requests of one message."""
    out: list[str] = []
    for c in re.split(rf"[;\n]+|[.!](?=\s|$)|,\s*(?=(?:and\s*|then\s*)?{VERB})|\band\s*(?:then\s*|also\s*)?(?={VERB})|\bthen\b\s*(?={VERB})"
            rf"|\bbut\b", t, flags=re.I):
        c = c.strip(" ,.;")
        if out and re.search(r"\b(?:it|that|this|them|there|those|one)\b", c, re.I):      # "the hall is too big, reduce it"
            out[-1] += ", " + c
        elif c:
            out.append(c)
    return out


def lead(text: str) -> str:
    """Takes a greeting, thanks or "I don't like this" off the front of a longer message."""
    t = re.sub(rf"^\s*{GREET}[\s,.!]+(?=\S)", "", text, flags=re.I)
    m = re.match(rf"\s*(?:no\s*,?\s*|but\s*)?(?:{DISLIKE})[\s,.;!]*(?:so|please|and|can\s*you|but)?\s*(?=\S+\s+\S)", t, re.I)
    return t[m.end():] if m and not re.match(r"(?:for|of|in|on|at|with|near|because|design|plan|house)\b", t[m.end():], re.I) else t


def answer(text: str, plan: Plan, selected: str | None, lang: str) -> tuple[list[Operation], str]:
    return Talk(text, plan, selected, lang).run()


__all__ = ["answer", "clauses", "master", "rooms_in"]
