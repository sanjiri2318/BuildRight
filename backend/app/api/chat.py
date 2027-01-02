from typing import Literal
from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from ..ai import brief, explainer, interpreter
from ..auth.jwt import current_user
from ..interior import view as fittings
from ..models.db import Message, User, get_db
from ..ops import engine, features
from ..rules.tn_residential import run_all
from ..schemas.operations import Operation
from . import store

WISHES = {"change_room", "add_feature", "set_garden", "new_design"}

router = APIRouter(prefix="/projects", tags=["chat"])


class ChatIn(BaseModel):
    text: str = Field(min_length=1, max_length=4000)
    selected: str | None = Field(None, max_length=60)
    lang: Literal["en", "ta"] = "en"


@router.post("/{pid}/chat")
def chat(pid: str, body: ChatIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    p = store.get_project(db, user, pid)
    before = store.load(db, p)
    plan, changes, problems, question, told, lead = before, [], [], None, [], []
    moved = False
    for op in interpreter.interpret(body.text, before, body.selected, body.lang):
        if op.op == "ask_clarification":
            question = op.params["question"]
        elif op.op == "note":
            (lead if op.params.get("first") else told).append(op.params["text"])
        elif op.op in ("undo", "redo"):
            if not store.step(db, p, -1 if op.op == "undo" else 1):
                problems.append(explainer.say("nothing_" + op.op, body.lang))
            moved, plan = True, store.load(db, p)
        else:
            changes.append(op)
    if (not before.rooms or any(o.op == "start_over" for o in changes)) and any(o.op == "add_room" for o in changes) and not any(o.op == "set_finish" for o in changes):
        changes.append(Operation(op="set_finish", params={"look": brief.look_for(body.text), "auto": True}))        # so that two houses do not look the same
    plan, done, failed = engine.apply_batch(plan, changes)
    reasons: dict[str, list[str]] = {}
    for op, e in failed:
        reasons.setdefault(explainer.error(str(e), body.lang), []).append(explainer.describe(op, body.lang))
    problems += [f"{', '.join(what)}. {why}" for why, what in reasons.items()]
    if done:
        plan = store.save(db, p, plan, done, "ai")
    parts = [explainer.summary(before, plan, done, run_all(plan), body.lang)] if done or (moved and not problems) else []
    if done:
        parts += fittings.said(plan, done, body.lang)
        if not before.rooms and plan.rooms:
            parts.append(fittings.words(body.lang)["chat"]["furnished"])
    if done and any(o.op in WISHES or features.asks(o) for o in done):
        had = explainer.granted(before, body.lang) if before.rooms and not any(o.op in ("start_over", "new_design") for o in done) else []
        got = [x for x in explainer.granted(plan, body.lang) if x not in had or had.remove(x)]
        parts = [explainer.say("as_asked", body.lang, what=", ".join(got)), *parts] if got else parts
    if done:
        problems += explainer.wishes(plan, body.lang)
        parts += told
    elif told:
        parts = [*told, *parts]
    if plan.finish and (any(o.op in ("start_over", "new_design") for o in done) or done and not before.rooms):
        parts.append(explainer.say("look", body.lang, look=explainer.text(body.lang)["looks"][plan.finish.look].lower()))
    if problems:
        parts.append(explainer.say("not_done", body.lang) + " " + " ".join(problems))
    if question:
        parts.append(question)
    if done and plan.rooms and plan.terrace and (not before.rooms and not plan.stairs or plan.terrace.stairs == "none"):
        parts.append(explainer.say(f"stairs_{plan.terrace.stairs}", body.lang))
    reply = "\n".join([*lead, *parts]) or explainer.say("rephrase", body.lang)
    db.add_all([Message(project_id=p.id, role="user", text=body.text), Message(project_id=p.id, role="ai", text=reply)])
    db.commit()
    return store.view(db, p, body.lang) | {"reply": reply, "operations": [o.model_dump() for o in done],
                                           "needs_answer": bool(question) or not parts}
