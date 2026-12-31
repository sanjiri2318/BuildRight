"""Built-in chat parser for common English and Tamil requests. The words are matched by the patterns below.

It never guesses: anything it cannot match becomes a question.
"""
import re
from ..schemas.operations import Operation
from ..schemas.plan import Plan
from . import fittings
from .explainer import kind_name, say
from ..geometry.plot import seen_from

KIND_WORDS = {
    "bathroom": r"bath\s*rooms?|toilets?|wash\s*rooms?|rest\s*rooms?|baths?|குளியல\S*|கழிப்ப\S*|கழிவறை\S*|பாத்ரூம\S*",
    "bedroom": r"bed\s*rooms?|படுக்கை\s*யறை\S*|படுக்கை\s*அறை\S*|பெட்ரூம\S*",
    "kitchen": r"kitchens?|சமையல\S*(?:\s*அறை\S*)?|கிச்சன\S*",
    "dining": r"dining(?:\s*(?:room|hall|area))?s?|உணவ\S*(?:\s*அறை\S*)?|சாப்பாட்டு\s*அறை\S*",
    "parking": r"(?:car\s*)?(?:parking|garage|porch)(?:\s*(?:space|area)s?)?|கார்\s*(?:நிறுத்த\S*(?:\s*இட\S*)?|பார்க்கிங\S*)|பார்க்கிங\S*",
    "pooja": r"(?:pooja|puja|prayer)(?:\s*room)?s?|பூஜை\s*அறை\S*|பூஜையறை\S*",
    "stair": r"\bstair\s*cases?|\bstairs?|மாடிப்படி\S*|படிக்கட்ட\S*",
    "hall": r"(?:living|drawing)\s*(?:room|hall)s?|halls?|ஹால\S*|வரவேற்பறை\S*",
}
ANY_ROOM = "|".join(KIND_WORDS.values())
MENTION = re.compile("|".join(f"(?P<{k}>{v})" for k, v in KIND_WORDS.items()), re.I)
NUMBERS = {"a": 1, "an": 1, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "another": 1, "single": 1, "double": 2,
           "ஒரு": 1, "இரண்டு": 2, "ரெண்டு": 2, "மூன்று": 3, "நான்கு": 4, "ஐந்து": 5, "இன்னொரு": 1}
SIDES = {"N": r"north|வடக்க\S*", "S": r"south|தெற்க\S*", "E": r"east|கிழக்க\S*", "W": r"west|மேற்க\S*"}
NUM = r"(\d+(?:\.\d+)?)"
UNIT = r"(?:ft|feet|foot|'|அடி\S*|metres?|meters?|m\b|மீட்டர\S*|மீ\b)"

SPOKEN = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10, "eleven": 11,
          "twelve": 12, "thirteen": 13, "fourteen": 14, "fifteen": 15, "sixteen": 16, "seventeen": 17, "eighteen": 18, "nineteen": 19,
          "ஒரு": 1, "ஒன்று": 1, "இரண்டு": 2, "ரெண்டு": 2, "மூன்று": 3, "மூணு": 3, "நான்கு": 4, "நாலு": 4, "ஐந்து": 5, "அஞ்சு": 5,
          "ஆறு": 6, "ஏழு": 7, "எட்டு": 8, "ஒன்பது": 9, "பத்து": 10, "பதினொன்று": 11, "பன்னிரண்டு": 12,
          "ஒன்": 1, "டூ": 2, "த்ரீ": 3, "திரி": 3, "ஃபோர்": 4}
TENS = {"twenty": 20, "thirty": 30, "forty": 40, "fifty": 50, "sixty": 60}
WORD = "|".join(sorted(SPOKEN, key=len, reverse=True))
SPOKEN_NUMBER = rf"(?<![\w\u0b80-\u0bff])(?:(?P<ten>{'|'.join(TENS)})(?:[\s-]+(?P<one>{WORD}))?|(?P<small>{WORD}))(?![\w\u0b80-\u0bff])"
SIZE_WORD = r"(?:bhk|by\b|x\b|×|feet\b|foot\b|ft\b|met(?:re|er)s?\b|அடி|மீட்டர்)"


class Ask(Exception):
    def __init__(self, question: str):
        self.question = question


def _has(t: str, words: str) -> bool:
    return re.search(words, t, re.I) is not None


def spoken(text: str) -> str:
    """Write numbers and BHK the way people type them, because speech-to-text often spells them out."""
    t = re.sub(r"\bb\s*\.?\s*h\s*\.?\s*k\b\.?|பி\s*(?:எச்|ஹெச்|ஹெச்ச்|எய்ச்)\s*கே", "bhk", text, flags=re.I)

    def digits(m: re.Match) -> str:
        if m["small"]:
            return str(SPOKEN[m["small"].lower()])
        return str(TENS[m["ten"].lower()] + (SPOKEN[m["one"].lower()] if m["one"] else 0))

    t = re.sub(SPOKEN_NUMBER + rf"(?=\s*-?\s*{SIZE_WORD})", digits, t, flags=re.I)                    # three bhk, twelve by, ten feet
    t = re.sub(r"(?P<by>\d\s*(?:feet|foot|ft|அடி)?\s*(?:by|x|×)\s*)" + SPOKEN_NUMBER, lambda m: m["by"] + digits(m), t, flags=re.I)  # 12 by ten
    return re.sub(rf"(?P<room>{KIND_WORDS['bedroom']}|{KIND_WORDS['bathroom']})(?P<gap>\s+)" + SPOKEN_NUMBER + rf"(?!\s*(?:{ANY_ROOM}|floor|store|car))",
                  lambda m: m["room"] + m["gap"] + digits(m), t, flags=re.I)                              # bedroom two


def _unit(t: str) -> str:
    return "m" if _has(t, r"\d\s*(?:m\b|metre|meter|மீ)") else "ft"


def _side(t: str) -> str | None:
    return next((k for k, v in SIDES.items() if _has(t, v)), None)


def _count(before: str) -> int:
    words = before.split()
    for w in reversed(words[-3:]):
        w = w.strip(",.").lower()
        if w in NUMBERS or w.isdigit():
            return NUMBERS.get(w) or int(w)
        if w not in ("more", "new", "extra", "car", "attached", "big", "small", "another"):
            break
    return 1


class Parser:
    def __init__(self, plan: Plan, selected: str | None, lang: str):
        self.lang, self.selected = lang, selected
        self.rooms = [(r.id, r.type, r.label, r.floor) for r in plan.rooms if not r.auto]
        self.floors, self.road = plan.floors, plan.plot.road_sides[0]
        self.empty = not self.rooms
        self.ops: list[Operation] = []
        self.later: str | None = None       # asked when nothing else came of the message

    def op(self, name: str, **params) -> None:
        self.ops.append(Operation(op=name, params={k: v for k, v in params.items() if v is not None}))

    def add(self, kind: str, count: int = 1, **extra) -> list[str]:
        ids = []
        for _ in range(count):
            n = 1
            while any(r[0] == f"{kind}_{n}" for r in self.rooms):
                n += 1
            ids.append(f"{kind}_{n}")
            self.rooms.append((ids[-1], kind, None, extra.get("floor", 0)))
        self.op("add_room", type=kind, count=count if count > 1 else None, **extra)
        return ids

    def mentions(self, t: str) -> list[tuple[str, int | None, int, int]]:
        """(kind, number after it, start, end) for each room named in the text."""
        out = []
        for m in MENTION.finditer(t):
            n = re.match(rf"\s*(\d)(?!\d|\.\d|\s*(?:x\b|by\b|×|{UNIT}|bhk|{ANY_ROOM}|floor|store|car))", t[m.end():], re.I)
            out.append((m.lastgroup, int(n[1]) if n else None, m.start(), m.end() + (n.end() if n else 0)))
        return out

    def resolve(self, kind: str, n: int | None) -> str:
        found = [r[0] for r in self.rooms if r[1] == kind]
        if n is not None:
            return f"{kind}_{n}"
        if len(found) == 1:
            return found[0]
        if self.selected in found:
            return self.selected
        if not found:
            return f"{kind}_1"
        raise Ask(say("which", self.lang, room=kind_name(kind, self.lang)))

    def target(self, t: str) -> str:
        for rid, _, label, _ in self.rooms:
            if label and label.lower() in t.lower():
                return rid
        found = self.mentions(t)
        if found:
            return self.resolve(*found[0][:2])
        if self.selected and any(r[0] == self.selected for r in self.rooms):
            return self.selected
        raise Ask(say("which_any", self.lang))

    # --- one clause at a time; each returns True when it understood the clause ---

    def clause(self, t: str) -> bool:
        return any(f(t) for f in (self.history, self.plot, self.terrace, self.fitting, self.floor_count, self.swap, self.rename, self.door, self.window,
                                  self.remove, self.move, self.resize, self.new_rooms))

    def history(self, t):
        if _has(t, r"\bundo\b|go back|ரத்து|திரும்பப் பெறு|பழையபடி"):
            self.op("undo")
        elif _has(t, r"\bredo\b|மீண்டும் செய்"):
            self.op("redo")
        else:
            return False
        return True

    def plot(self, t):
        m = re.search(rf"{NUM}\s*{UNIT}?\s*(?:x|by|\*|×)\s*{NUM}", t, re.I)
        if not (m and _has(t, r"\bplot\b|\bsite\b|\bland\b|மனை")):
            return False
        road = re.search(rf"{NUM}\s*{UNIT}?\s*(?:wide\s*)?(?:road|சாலை)|(?:road|சாலை)\D{{0,15}}{NUM}", t, re.I)
        side = _side(t)
        if not road or not side:
            raise Ask("Which side is the road on, and how wide is it?" if self.lang == "en" else "சாலை எந்தப் பக்கம், எவ்வளவு அகலம்?")
        self.op("set_plot", width=float(m[1]), depth=float(m[2]), road_width=float(road[1] or road[2]), road_sides=[side], unit=_unit(t))
        return True

    def terrace(self, t):
        """Where the stairs to the terrace go. "Outside" alone answers the question asked after a new house."""
        way = re.compile(rf"{KIND_WORDS['stair']}|\bsteps?\b|\bterrace\b|\broof\s*top\b|மொட்டை\s*மாடி\S*|படிகள\S*", re.I)
        inner = r"\b(?:inside|indoors?|internal|within|inner)\b|உள்ளே|உள்புற\S*|உட்புற\S*"
        outer = r"\b(?:outside|outdoors?|external|outer|open)\b|வெளியே|வெளிப்புற\S*|வெளியில்"
        if fittings.outside(t) and not _has(t, KIND_WORDS["stair"]):
            return False
        inside, outside = _has(t, inner), _has(t, outer)
        filler = "put|keep|make|them|it|please|the|of|house|home|i|want|at" \
                 "|வேண்டும்|வைக்கவும்|வை|வீட்டுக்கு|வீட்டின்"
        only = not self.empty and re.fullmatch(rf"(?:(?:{inner}|{outer}|{filler})[\s.!]*)+", t.strip(), re.I)
        if not way.search(t) and not (only and inside != outside):
            return False
        if inside == outside:
            if _has(t, KIND_WORDS["stair"]) or _has(t, r"\d\s*-?\s*bhk"):
                return False                     # stairs between floors
            if len(self.mentions(t)):
                return self.new_rooms(way.sub(" ", t))
            plain = r"\b(?:add|need|want|have|give|make|with|and|the|please|also|open|for|house|home|provide|include|big|small)\b|வேண்டும்|வேணும்|சேர்|வை\S*"
            if re.search(r"\w{3,}", re.sub(plain, " ", way.sub(" ", t), flags=re.I)):
                return False                     # something for the terrace, not the way up to it
            self.later = say("stairs_where", self.lang)
            return True
        self.op("set_terrace_stairs", place="inside" if inside else "outside")
        rest = re.sub(rf"{inner}|{outer}", " ", way.sub(" ", t), flags=re.I)
        return self.new_rooms(rest) or True

    def fitting(self, t):
        if look := fittings.outside(t):
            self.op("set_finish", **look)
            return True
        got = fittings.choice(t)
        if _has(t, fittings.PAINT) or got is None and fittings.hue(t) and _has(t, r"\bwalls?\b|சுவர்"):
            found = [r[0] for m in self.mentions(t) for r in self.rooms if (r[0] == f"{m[0]}_{m[1]}" if m[1] else r[1] == m[0])]
            shade = fittings.hue(t)
            if shade is None:
                raise Ask(say("which_colour", self.lang))
            for rid in dict.fromkeys(found):
                self.op("set_colour", room=rid, colour=shade[1])
            if not found:
                self.op("set_finish", paint=shade[0])
            return True
        if got:
            part, choice, rest = got
            if part == "car" and _has(t, r"\b(?:second|2nd|other)\b|இரண்டாவது|இன்னொரு"):
                part = "car2"
            types = fittings.style_homes(part)
            known = any(r[1] in types for r in self.rooms)
            fresh = []
            if part == "toilet" and (not known or _has(t, r"\badd\b|சேர்")):              # "2BHK with an Indian toilet", "add an Indian toilet"
                before = {r[0] for r in self.rooms}
                if not any(m[0] == "bathroom" for m in self.mentions(rest)):
                    rest += " bathroom"
                self.new_rooms(rest if self.empty else "add " + rest)
                fresh = [r[0] for r in self.rooms if r[0] not in before and r[1] == "bathroom"]
            elif part == "car" and not known:                     # "2BHK with an SUV": the car needs a place
                if not any(m[0] == "parking" for m in self.mentions(rest)):
                    rest += " parking"
                self.new_rooms(rest if self.empty else "add " + rest)
                known = True
            elif _has(rest, r"\dbhk|\d\s*-?\s*bhk") or (self.empty and not known):
                self.new_rooms(rest)
            where = fresh if known and fresh else [self.home(rest, types)]
            for rid in where:
                self.op("set_style", part=part, choice=choice, room=rid)
            return True
        found = fittings.item(t)
        if not found:
            return False
        kind, rest = found
        side = _side(rest)
        verb = "remove" if _has(t, fittings.TAKE) else "place" if side and _has(t, fittings.MOVE) else "add" if _has(t, fittings.ADD) else None
        if verb is None:
            return False
        types = fittings.homes(kind)
        rid = self.home(rest, types)
        if rid is None:
            options = [r for r in self.rooms if r[1] in types]
            if not options:
                raise Ask(say("which_any", self.lang))
            first = sorted(options, key=lambda r: r[1] not in fittings.first_home(kind))
            same = [r for r in options if r[1] == first[0][1]]
            if len(same) > 1:
                raise Ask(say("which", self.lang, room=kind_name(first[0][1], self.lang)))
            rid = first[0][0]
        if verb == "add":
            self.op("add_item", kind=kind, room=rid)
        elif verb == "remove":
            self.op("remove_item", item=f"{kind}_{rid}")
        else:
            off = re.search(rf"{NUM}\s*{UNIT}", rest, re.I)
            self.op("place_item", item=f"{kind}_{rid}", wall=side, offset=float(off[1]) if off else None, unit=_unit(t) if off else None)
        return True

    def home(self, t: str, types: set[str]) -> str | None:
        """The room a fitting request is about, or None when it does not say."""
        for rid, kind, label, _ in self.rooms:
            if label and kind in types and label.lower() in t.lower():
                return rid
        found = [m for m in self.mentions(t) if m[0] in types]
        numbered = next((m for m in found if m[1]), None)
        if numbered:
            return f"{numbered[0]}_{numbered[1]}"
        if self.selected and any(r[0] == self.selected and r[1] in types for r in self.rooms):
            return self.selected
        for m in found:
            same = [r[0] for r in self.rooms if r[1] == m[0]]
            if len(same) == 1:
                return same[0]
        return None

    def floor_count(self, t):
        words = {"one": 2, "1": 2, "two": 3, "2": 3, "three": 4, "3": 4}
        m = re.search(r"\b(?:g|ground)\s*(?:floor)?\s*(?:\+|plus|and)\s*(one|two|three|[123])\b|தரை\S*\s*\+\s*([123])", t, re.I)
        if m:
            n = words[(m[1] or m[2]).lower()]
        elif _has(t, r"ground floor only|only (?:the )?ground floor|single (?:floor|storey|story)|தரைத்தளம் மட்டும்"):
            if self.floors == 1:
                return True
            n = 1
        elif m := re.search(r"\b(one|two|three|four|[1-4])\s*(?:floors|storeys|stories)\b|(இரண்டு|மூன்று|[2-4])\s*(?:தள|மாடி)", t, re.I):
            w = (m[1] or m[2]).lower()
            n = NUMBERS.get(w) or int(w)
        elif not self.mentions(t) and _has(t, r"(?:add|need|want).*(?:floor|storey)|first floor|upstairs|மாடி.*(?:வேண்டும்|சேர்|கட்ட)"):
            n = self.floors + 1
        else:
            return False
        self.op("set_floors", floors=n)
        self.floors = n
        rest = self.mentions(t)
        return self.new_rooms(t) if rest else True

    def swap(self, t):
        if not _has(t, r"\bswap\b|\bexchange\b|\binterchange\b|இடம்\s*மாற்ற"):
            return False
        found = self.mentions(t)
        if len(found) < 2:
            raise Ask(say("which_any", self.lang))
        self.op("swap_rooms", a=self.resolve(*found[0][:2]), b=self.resolve(*found[1][:2]))
        return True

    def rename(self, t):
        m = re.search(r"\b(?:rename|call|name)\b\s*(.+?)\s*(?:\bto\b|\bas\b)\s*(.+)$", t, re.I) or re.search(r"(.+?)\s*பெயரை\s*(.+?)\s*(?:என்று|என)\s*மாற்ற", t)
        if not m:
            return False
        self.op("rename_room", target=self.target(m[1]), label=m[2].strip(" .\"'")[:40])
        return True

    def door(self, t):
        if not _has(t, r"\bdoors?\b|கதவ"):
            return False
        rid = self.target(t)
        if _has(t, r"\badd\b|\bnew\b|\banother\b|சேர்"):
            side = _side(t)
            if not side:
                raise Ask("Which wall: north, south, east or west?" if self.lang == "en" else "எந்தச் சுவர்: வடக்கு, தெற்கு, கிழக்கு, மேற்கு?")
            self.op("add_door", room=rid, wall=side)
            return True
        swing = "out" if _has(t, r"\bout\w*|வெளி") else "in" if _has(t, r"\bin(?:side|wards?|to)?\b|உள்") else None
        hinge = "left" if _has(t, r"\bleft\b|இடது") else "right" if _has(t, r"\bright\b|வலது") else None
        if swing or hinge:
            self.op("set_door_swing", door=f"door_{rid}", hinge=hinge, swing=swing)
            return True
        side = _side(t)
        off = re.search(rf"{NUM}\s*{UNIT}", t, re.I)
        if side or off:
            self.op("move_door", door=f"door_{rid}", wall=side, offset=float(off[1]) if off else None, unit=_unit(t) if off else None)
            return True
        raise Ask("Should the door open in or out, or move to another wall?" if self.lang == "en" else "கதவு உள்ளே திறக்கவா, வெளியே திறக்கவா, அல்லது வேறு சுவருக்கு மாற்றவா?")

    def window(self, t):
        if not _has(t, r"\bwindows?\b|ஜன்னல்|சன்னல்"):
            return False
        side = _side(t)
        rid = self.target(t)
        if not side:
            raise Ask("Which wall: north, south, east or west?" if self.lang == "en" else "எந்தச் சுவர்: வடக்கு, தெற்கு, கிழக்கு, மேற்கு?")
        width = re.search(rf"{NUM}\s*{UNIT}", t, re.I)
        self.op("add_window", room=rid, wall=side, width=float(width[1]) if width else None, unit=_unit(t) if width else None)
        return True

    def remove(self, t):
        if not _has(t, r"\bremove\b|\bdelete\b|\bdrop\b|don'?t (?:want|need)|get rid|நீக்க|எடுத்துவிடு|வேண்டாம்"):
            return False
        for kind, n, *_ in self.mentions(t) or [(None, None)]:
            rid = self.resolve(kind, n) if kind else self.target(t)
            self.op("remove_room", target=rid)
            self.rooms = [r for r in self.rooms if r[0] != rid]
        return True

    def move(self, t):
        if not _has(t, r"\bmove\b|\bshift\b|\bput\b|\bplace\b|நகர்த்த|கொண்டு\s*(?:போ|வா)"):
            return False
        found = self.mentions(t)
        side = _side(t) or self._seen(t)
        rid = self.target(t)
        if len(found) > 1:
            self.op("move_room", target=rid, near=self.resolve(*found[1][:2]))
        elif side:
            self.op("move_room", target=rid, side=side)
        else:
            raise Ask("Where should it go: north, south, east, west, or beside another room?" if self.lang == "en"
                      else "எங்கே நகர்த்த வேண்டும்: வடக்கு, தெற்கு, கிழக்கு, மேற்கு, அல்லது வேறொரு அறை அருகில்?")
        return True

    def _seen(self, t: str) -> str | None:
        """Left, right, front and back as people see them when they come in, as a compass side."""
        words = {"left": r"\bleft\b|இடது", "right": r"\bright\b|வலது", "front": r"\bfront\b|முன்", "back": r"\bback\b|\brear\b|பின்"}
        at = next((k for k, w in words.items() if _has(t, w)), None)
        return at and next(s for s in "NSEW" if seen_from(self.road, s) == at)

    def resize(self, t):
        size = re.search(rf"{NUM}\s*{UNIT}?\s*(?:x|by|\*|×)\s*{NUM}", t, re.I)
        grow = _has(t, r"\bbigger\b|\blarger\b|\bincrease\b|\benlarge\b|\bexpand\b|\bwider\b|பெரிதா|பெரிய|பெருசா")
        shrink = _has(t, r"\bsmaller\b|\breduce\b|\bshrink\b|\bdecrease\b|\bnarrower\b|சிறிதா|சின்ன|குறை")
        found = self.mentions(t)
        known = bool(found) and any(r[1] == found[0][0] for r in self.rooms)
        making = _has(t, r"\badd\b|\bwant\b|\bneed\b|சேர்|வேண்டும்")
        if size and (not found or (known and not making)):
            self.op("resize_room", target=self.target(t), w=float(size[1]), h=float(size[2]), unit=_unit(t))
        elif (grow or shrink) and (known or not found):
            by = re.search(rf"{NUM}\s*{UNIT}", t, re.I)
            d = float(by[1]) if by else 1.0
            self.op("resize_room", target=self.target(t), delta=d if grow else -d, unit=_unit(t) if by else None)
        else:
            return False
        return True

    def new_rooms(self, t):
        bhk = re.search(r"([1-6])\s*-?\s*(?:bhk|பிஎச்கே)", t, re.I)
        found = self.mentions(t)
        if not bhk and not found:
            return False
        verb = _has(t, r"\badd\b|\banother\b|\bmore\b|\bextra\b|\bneed\b|\bwant\b|\bgive\b|\binclude\b|சேர்|வேண்டும்|இன்னொரு")
        upstairs = _has(t, r"first floor|upstairs|upper floor|முதல் தள|மேல் தள|மாடியில்")
        floor = 1 if upstairs else 0 if _has(t, r"\b(?:on|in|at)\s+(?:the\s+)?ground\s*floor|downstairs|தரைத்\s*தளத்தில்") else None
        if upstairs and self.floors < 2:
            self.op("set_floors", floors=2)
            self.floors = 2
        if bhk:
            for kind, n in (("hall", 1), ("kitchen", 1), ("bedroom", int(bhk[1]))):
                missing = n - sum(r[1] == kind for r in self.rooms)
                if missing > 0:
                    self.add(kind, missing, floor=floor)
        near = re.search(r"\b(?:near|beside|next to|adjacent to|close to)\b", t, re.I)
        ta_near = re.search(r"அருகில்|பக்கத்தில்", t)
        attached = re.search(r"\battached\b|இணைந்த|இணைத்து|அட்டாச்", t, re.I)
        size = re.search(rf"{NUM}\s*{UNIT}?\s*(?:x|by|\*|×)\s*{NUM}", t, re.I)
        anchor = None
        if near:
            anchor = next((m for m in found if m[2] >= near.end()), None)
        elif ta_near and len(found) > 1 and found[0][3] <= ta_near.start():
            anchor = found[0]
        owner = next((m for m in found if m[0] == "bedroom" and attached), None) if any(m[0] == "bathroom" for m in found) else None
        last = 0
        for m in found:
            kind, n, start, end = m
            if m is anchor or m is owner:
                continue
            number = _count(t[last:start])
            last = end
            have = [r[0] for r in self.rooms if r[1] == kind]
            extra = {"floor": floor}
            if size and len(found) == 1:
                extra |= {"w": float(size[1]), "h": float(size[2]), "unit": _unit(t)}
            if kind == "bathroom" and attached:
                extra["attached_to"] = self.resolve("bedroom", owner[1]) if owner else self._free_bedroom()
            if kind == "parking" and (cars := re.search(r"\b(two|three|four|[2-4])\s*cars?\b|(இரண்டு|மூன்று|[2-4])\s*கார்", t, re.I)):
                w = (cars[1] or cars[2]).lower()
                number = NUMBERS.get(w) or int(w)
            if kind == "parking" and number > 1:
                extra["spaces"], number = number, 1
            if have and not (verb or number > 1 or attached) and not self.empty:
                raise Ask(say("rephrase", self.lang))
            if kind in ("hall", "kitchen", "dining", "stair") and have and not anchor and (self.empty or kind == "stair"):
                continue
            if anchor:
                if not any(r[1] == anchor[0] for r in self.rooms):
                    self.add(anchor[0], floor=floor)
                beside = self.resolve(*anchor[:2])
                if have and (self.empty or not verb):
                    self.op("move_room", target=have[0], near=beside)
                    continue
                extra["near"] = beside
            self.add(kind, number, **extra)
        return True

    def _free_bedroom(self) -> str:
        taken = {o.params.get("attached_to") for o in self.ops}
        return next((r[0] for r in self.rooms if r[1] == "bedroom" and r[0] not in taken), "bedroom_1")


def parse_message(text: str, plan: Plan, selected: str | None, lang: str) -> list[Operation]:
    text = spoken(text)
    p = Parser(plan, selected, lang)
    joined = _has(text, r"\bswap\b|\bexchange\b|\binterchange\b|இடம்\s*மாற்ற|\bplot\b|\bsite\b|மனை")
    parts = [text] if joined else re.split(r"[,;\n]|\.(?!\d)|\band\b(?!\s*(?:one|two|[12])\b\s*(?:floor|$))|\bthen\b|மற்றும்", text, flags=re.I)
    missed = False
    try:
        for part in (s.strip() for s in parts):
            if part and not p.clause(part) and sum(ch.isalpha() for ch in part) > 2:
                missed = True
    except Ask as a:
        return [*p.ops, Operation(op="ask_clarification", params={"question": a.question})]
    if not p.ops and p.later:
        return [Operation(op="ask_clarification", params={"question": p.later})]
    if not p.ops and missed:
        return [Operation(op="ask_clarification", params={"question": say("rephrase", lang)})]
    kinds = {r[1] for r in p.rooms}
    if p.empty and "bedroom" in kinds and "bathroom" not in kinds:
        p.op("ask_clarification", question=say("baths", lang))
    return p.ops
