"""Scores message-to-operation accuracy on the 50 saved prompts.

    python -m tests.ai_eval.run
"""
from pathlib import Path
import yaml
from app.ai import interpreter
from app.ops.engine import apply_all
from app.schemas.operations import Operation
from app.schemas.plan import FT, Plan, Plot

HOME = [{"type": "hall"}, {"type": "kitchen"}, {"type": "dining"}, {"type": "bedroom", "count": 2},
        {"type": "bathroom", "attached_to": "bedroom_1"}, {"type": "parking"}]


def plan(start: str) -> Plan:
    p = Plan(plot=Plot(width_m=40 * FT, depth_m=60 * FT, road_sides=["N"], road_width_m=30 * FT))
    return apply_all(p, [Operation(op="add_room", params=k) for k in HOME]) if start == "home" else p


def tidy(op: str, params: dict) -> tuple:
    params = {k: v for k, v in params.items() if v is not None and (k, v) not in (("count", 1), ("floor", 0), ("spaces", 1), ("unit", "ft"))}
    if op == "swap_rooms":
        params = dict(zip("ab", sorted(params.values()), strict=False))
    return op, tuple(sorted(params.items()))


def judge(case: dict, ops: list[Operation]) -> bool:
    got = [tidy(o.op, o.params) for o in ops if o.op != "ask_clarification"]
    want = [tidy(*w) for w in case["want"]]
    asked = any(o.op == "ask_clarification" for o in ops)
    if case["start"] == "home" and len(got) != len(want):
        return False
    return all(w in got for w in want) and asked == case.get("ask", False)


def main() -> float:
    cases = yaml.safe_load((Path(__file__).parent / "cases.yaml").read_text(encoding="utf-8"))
    plans, right = {s: plan(s) for s in ("empty", "home")}, 0
    for c in cases:
        p = plans[c["start"]]
        lang = "en" if c["text"].isascii() else "ta"
        ops = interpreter.interpret(c["text"], p, c.get("selected"), lang)
        ok = judge(c, ops)
        right += ok
        if not ok:
            print("MISS", c["text"], "->", [(o.op, o.params) for o in ops])
    print(f"{right}/{len(cases)} correct ({right / len(cases):.0%})")
    return right / len(cases)


if __name__ == "__main__":
    main()
