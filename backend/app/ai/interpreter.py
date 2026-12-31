"""Message to operations. The words are matched by rules in this project, with no outside service and no key.
Everything is validated here before it can reach a plan."""
from ..ops.engine import parse
from ..schemas.operations import Operation
from ..schemas.plan import OpError, Plan
from . import brief, parser
from .explainer import say


def interpret(text: str, plan: Plan, selected: str | None, lang: str) -> list[Operation]:
    kind = brief.wants(text, plan)
    if gone := brief.taken_away(text, plan):
        ops = gone
    elif kind == "design":
        ops = [Operation(op="new_design")]
    elif kind:
        ops = brief.read(text, plan, selected, lang, kind == "house")
        if not any(op.op != "note" for op in ops):
            more = parser.parse_message(text, plan, selected, lang)
            ops += [op for op in more if not ops or op.op != "ask_clarification"]
    else:
        ops = parser.parse_message(text, plan, selected, lang)
    try:
        for op in ops:
            op.params = parse(op).model_dump(exclude_none=True, exclude_unset=True)
    except OpError:
        return [Operation(op="ask_clarification", params={"question": say("rephrase", lang)})]
    return ops
