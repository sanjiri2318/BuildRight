"""Message to operations. The words are matched by rules in this project, with no outside service and no key.
Everything is validated here before it can reach a plan."""
from ..ops.engine import parse
from ..schemas.operations import Operation
from ..schemas.plan import OpError, Plan
from . import parser
from .explainer import say


def interpret(text: str, plan: Plan, selected: str | None, lang: str) -> list[Operation]:
    ops = parser.parse_message(text, plan, selected, lang)
    try:
        for op in ops:
            op.params = parse(op).model_dump(exclude_none=True, exclude_unset=True)
    except OpError:
        return [Operation(op="ask_clarification", params={"question": say("rephrase", lang)})]
    return ops
