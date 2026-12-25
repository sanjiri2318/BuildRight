from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from ..auth.jwt import current_user
from ..config import settings
from ..geometry.plot import zone_mm
from ..models.db import Message, OperationRow, PlanRow, Project, User, get_db
from ..ops import engine
from ..rules.tn_residential import run_all
from ..schemas.operations import Operation, SetPlot
from ..schemas.plan import Plan, Plot
from . import store

router = APIRouter(prefix="/projects", tags=["projects"])
Lang = Literal["en", "ta"]


class NewProject(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    plot: SetPlot


class Rename(BaseModel):
    name: str = Field(min_length=1, max_length=80)


def _messages(p: Project) -> list[dict]:
    return [{"id": m.id, "role": m.role, "text": m.text} for m in p.messages[-100:]]


def _room_for_one_more(db: Session, user: User) -> None:
    most = settings().max_projects
    if db.scalar(select(func.count()).select_from(Project).where(Project.user_id == user.id)) >= most:
        raise HTTPException(409, f"An account can keep {most} houses. Delete one you no longer need first.")


@router.get("")
def list_projects(user: User = Depends(current_user), db: Session = Depends(get_db)):
    out = []
    for p in db.scalars(select(Project).where(Project.user_id == user.id).order_by(Project.updated_at.desc())):
        r = store.row(db, p)
        problems = sum(c.status in ("FAIL", "WARN") for c in run_all(store.load(db, p)))      # checked now, as inside the project
        out.append({"id": p.id, "name": p.name, "updated_at": p.updated_at.isoformat() + "Z", "plot": r.plot_json, "floors": r.floors,
                    "rooms": sum(not x["auto"] for x in r.rooms_json), "problems": problems})
    return out


@router.post("", status_code=201)
def create(body: NewProject, lang: Lang = "en", user: User = Depends(current_user), db: Session = Depends(get_db)):
    _room_for_one_more(db, user)
    plan = Plan(plot=Plot(width_m=10, depth_m=10, road_sides=["N"], road_width_m=9))
    engine.set_plot(plan, body.plot)
    zone_mm(plan.plot)                       # refuses a plot that leaves nothing to build on
    p = Project(user_id=user.id, name=body.name.strip() or "My house", version=0)
    db.add(p)
    db.flush()
    store.save(db, p, plan, [], "user")
    db.commit()
    return store.view(db, p, lang) | {"messages": []}


@router.get("/{pid}")
def read(pid: str, lang: Lang = "en", user: User = Depends(current_user), db: Session = Depends(get_db)):
    p = store.get_project(db, user, pid)
    return store.view(db, p, lang) | {"messages": _messages(p)}


@router.patch("/{pid}")
def rename(pid: str, body: Rename, user: User = Depends(current_user), db: Session = Depends(get_db)):
    p = store.get_project(db, user, pid)
    p.name = body.name.strip() or p.name
    db.commit()
    return {"id": p.id, "name": p.name}


@router.post("/{pid}/duplicate", status_code=201)
def duplicate(pid: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    p = store.get_project(db, user, pid)
    _room_for_one_more(db, user)
    q = Project(user_id=user.id, name=(p.name[:73] + " (copy)"), rule_set=p.rule_set, version=p.version)
    db.add(q)
    db.flush()
    skip = {"id", "project_id"}
    for r in p.plans:
        new = PlanRow(project_id=q.id, **{c.key: getattr(r, c.key) for c in PlanRow.__table__.columns if c.key not in skip})
        new.operations = [OperationRow(seq=o.seq, op_type=o.op_type, params_json=o.params_json, source=o.source, undone=o.undone)
                          for o in r.operations]
        db.add(new)
    db.add_all(Message(project_id=q.id, role=m.role, text=m.text) for m in p.messages)
    db.commit()
    return {"id": q.id, "name": q.name}


@router.delete("/{pid}", status_code=204)
def delete(pid: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    db.delete(store.get_project(db, user, pid))
    db.commit()


class Ops(BaseModel):
    operations: list[Operation] = Field(min_length=1, max_length=20)


@router.post("/{pid}/operations")
def operations(pid: str, body: Ops, lang: Lang = "en", user: User = Depends(current_user), db: Session = Depends(get_db)):
    p = store.get_project(db, user, pid)
    store.save(db, p, engine.apply_all(store.load(db, p), body.operations), body.operations, "user")
    db.commit()
    return store.view(db, p, lang)


@router.post("/{pid}/undo")
def undo(pid: str, lang: Lang = "en", user: User = Depends(current_user), db: Session = Depends(get_db)):
    p = store.get_project(db, user, pid)
    store.step(db, p, -1)
    db.commit()
    return store.view(db, p, lang)


@router.post("/{pid}/redo")
def redo(pid: str, lang: Lang = "en", user: User = Depends(current_user), db: Session = Depends(get_db)):
    p = store.get_project(db, user, pid)
    store.step(db, p, 1)
    db.commit()
    return store.view(db, p, lang)


@router.get("/{pid}/checks")
def checks(pid: str, lang: Lang = Query("en"), user: User = Depends(current_user), db: Session = Depends(get_db)):
    return store.view(db, store.get_project(db, user, pid), lang)["checks"]
