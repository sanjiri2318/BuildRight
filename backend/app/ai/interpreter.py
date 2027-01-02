"""Message to operations. The words are matched by rules in this project, with no outside service and no key.
Everything is validated here before it can reach a plan."""
import re
from ..ops.engine import parse
from ..schemas.operations import Operation
from ..schemas.plan import OpError, Plan
from . import brief, everyday, fittings, parser
from .explainer import say


PLACE, STEPS = r"(?:from\s+|on\s+the\s+)?(?P<%s>outside|inside|external|exterior|internal|indoors?|outdoors?)", r"(?:stairs?|steps|staircases?|stair\s*case)"
ROOF_STAIRS = re.compile(
    r"[,;]?\s*(?:\b(?:and|with)\s+)?(?:\b(?:the|an?)\s+)?(?:"
    rf"\b(?:terrace|roof|mottai\s*maadi)\s+{STEPS}\s*(?:should\s+be|must\s+be|to\s+be|is|at\s+the|at)?\s*{PLACE % 'a'}(?:\s+(?:of\s+)?(?:the\s+)?house)?"
    rf"|\b{STEPS}\s*(?:{PLACE % 'b'}\s*)(?:the\s+house\s+)?(?:to|for)\s+(?:the\s+)?(?:terrace|roof)"
    rf"|\b{PLACE % 'c'}\s+{STEPS}\s*(?:to|for)\s+(?:the\s+)?(?:terrace|roof))\b", re.I)


# a car space under the house: the answer says why not, and adds no other one to a house that is there
UNDER = re.compile(r"\b(?:basement|cellar|under\s*ground)\s*(?:for\s+(?:the\s+|my\s+)?)?(?:(?:cars?|bikes?|vehicles?|two\s*wheelers?)\s*)?(?:parking|garage|car\s*(?:space|porch|shed))(?:\s*(?:area|space|lot))?"
                   r"|\b(?:car\s*)?(?:parking|garage)\s*(?:space|area)?\s*(?:in|under|at)\s*(?:the\s*|an?\s*)?(?:basement|cellar|under\s*ground)", re.I)


def _read(plain: str, plan: Plan, selected: str | None, lang: str) -> list[Operation]:
    text, names = brief.unnamed(brief.tidy(plain), True)
    kind = brief.wants(text, plan, bool(names))
    if gone := brief.taken_away(plain, plan):
        return gone
    if kind == "design":
        return [Operation(op="new_design")]
    if not kind:
        return parser.parse_message(plain, plan, selected, lang)
    ops = brief.read(text, plan, selected, lang, kind == "house", names)
    if not any(op.op != "note" for op in ops):
        more = parser.parse_message(plain, plan, selected, lang)
        ops += [op for op in more if not ops or op.op != "ask_clarification"]
    return ops


def _changes(text: str, plan: Plan, selected: str | None, lang: str) -> list[Operation]:
    """A message about the house that is there. Each request in it goes to the reader that knows its words."""
    t = everyday.lead(UNDER.sub("basement", brief.tidy(text)))
    parts = everyday.clauses(t)
    if len(parts) < 2 or len(parts) > 12 or brief.wants(t, plan) in ("house", "design"):
        ops, rest = everyday.answer(t, plan, selected, lang)
        return ops + _read(rest, plan, selected, lang) if rest else ops
    ops: list[Operation] = []
    wishes, others, late = [], [], []
    for part in parts:
        done, left = everyday.answer(part, plan, selected, lang)
        ops += done
        if not left:
            continue
        named = brief.unnamed(left, True)
        kind = None if brief.taken_away(left, plan) else brief.wants(named[0], plan, bool(named[1]))
        if kind == "more":
            wishes.append(left)
        elif re.search(fittings.TAKE, left, re.I):
            late.append(left)
        else:
            others.append(left)
    asks = []
    for group in ([". ".join(wishes)] if wishes else [], others, late):
        for part in group:
            got = _read(part, plan, selected, lang)
            ops += [op for op in got if op.op != "ask_clarification"]
            asks += [op for op in got if op.op == "ask_clarification"]
    return ops + asks[:1]


def interpret(text: str, plan: Plan, selected: str | None, lang: str) -> list[Operation]:
    ops = _changes(text, plan, selected, lang) if plan.rooms else _first(text, plan, selected, lang)
    try:
        for op in ops:
            op.params = parse(op).model_dump(exclude_none=True, exclude_unset=True)
    except OpError:
        return [Operation(op="ask_clarification", params={"question": say("rephrase", lang)})]
    return ops


def _first(text: str, plan: Plan, selected: str | None, lang: str) -> list[Operation]:
    if re.fullmatch(rf"\s*(?:{everyday.GREET}|{everyday.THANKS}|help(?:\s*me)?|what\s*can\s*(?:you|i)\s*do)[\s.!?,]*", text, re.I):
        return [Operation(op="note", params={"text": say("hello_first", lang)})]
    stairs, place = [], None
    if m := ROOF_STAIRS.search(text):         # where the steps to the terrace go is a wish of its own, not a room
        place = m["a"] or m["b"] or m["c"]
        text = text[:m.start()] + " " + text[m.end():]
        stairs = [Operation(op="set_terrace_stairs", params={"place": "inside" if re.match("in", place, re.I) else "outside"})]
    return stairs + _read(text, plan, selected, lang)
