"""Loading, saving and showing plans."""
from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session
from ..ai import explainer
from ..geometry import build, decks, metrics, terrace, yard
from ..geometry.plot import zone
from ..interior.view import view as interior_view
from ..models.db import OperationRow, PlanRow, Project, User
from ..rules import values
from ..rules.tn_residential import limits, run_all
from ..schemas.operations import Operation
from ..schemas.plan import CheckResult, Plan


def get_project(db: Session, user: User, pid: str) -> Project:
    p = db.get(Project, pid)
    if p is None or p.user_id != user.id:
        raise HTTPException(404, "Project not found.")
    return p


def row(db: Session, project: Project, version: int | None = None) -> PlanRow | None:
    return db.scalar(select(PlanRow).where(PlanRow.project_id == project.id,
                                           PlanRow.version == (project.version if version is None else version)))


def load(db: Session, project: Project) -> Plan:
    r = row(db, project)
    plan = Plan(plot=r.plot_json, rooms=r.rooms_json, floors=r.floors, version=r.version, **r.openings_json, **r.structure_json)
    if plan.rooms and not plan.terrace:      # saved before houses had a terrace
        terrace.add(plan)
    if plan.rooms and plan.decks is None:    # saved before open roofs had a door
        decks.add(plan)
    return plan


def save(db: Session, project: Project, plan: Plan, ops: list[Operation], source: str) -> Plan:
    """Store a new version. Anything that had been undone is dropped. The caller commits."""
    for old in db.scalars(select(PlanRow).where(PlanRow.project_id == project.id, PlanRow.version > project.version)):
        db.delete(old)
    db.flush()
    first = row(db, project) is None
    plan.version = 0 if first else project.version + 1
    d = plan.model_dump(mode="json")
    r = PlanRow(project_id=project.id, version=plan.version, floors=plan.floors, plot_json=d["plot"], rooms_json=d["rooms"],
                openings_json={"doors": d["doors"], "windows": d["windows"]},
                structure_json={"walls": d["walls"], "columns": d["columns"], "stairs": d["stairs"], "terrace": d["terrace"], "decks": d["decks"], "finish": d["finish"],
                                "drawn": d["drawn"], "links": d["links"], "exact": d["exact"],
                                "features": d["features"], "garden": d["garden"], "variant": d["variant"], "scheme": d["scheme"]},
                checks_json=[c.model_dump() for c in run_all(plan)])
    r.operations = [OperationRow(seq=i, op_type=o.op, params_json=o.params, source=source) for i, o in enumerate(ops)]
    db.add(r)
    project.version = plan.version
    db.flush()
    return plan


def step(db: Session, project: Project, by: int) -> bool:
    """Undo (-1) or redo (+1). False when there is nothing further that way."""
    target = row(db, project, project.version + by)
    if target is None:
        return False
    moved = row(db, project) if by < 0 else target
    for o in moved.operations:
        o.undone = by < 0
    project.version += by
    db.flush()
    return True


def history(db: Session, project: Project, lang: str) -> list[dict]:
    rows = db.scalars(select(PlanRow).where(PlanRow.project_id == project.id, PlanRow.version > 0).order_by(PlanRow.version))
    return [{"version": r.version, "undone": r.version > project.version, "source": r.operations[0].source if r.operations else "user",
             "text": "; ".join(explainer.describe(Operation(op=o.op_type, params=o.params_json), lang) for o in r.operations)}
            for r in rows]


def check_view(checks: list[CheckResult], plan: Plan, lang: str) -> list[dict]:
    return [c.model_dump() | {"title": explainer.title(c, lang), "message": explainer.explain(c, plan, lang)} for c in checks]


def _tank(fit: dict | None) -> tuple[int, int] | None:
    return tuple(round(v * 1000) for v in fit["tank"][:2]) if fit and fit["tank"] else None


def view(db: Session, project: Project, lang: str) -> dict:
    plan = load(db, project)
    box = {f: metrics.footprint(plan, f) for f in range(plan.floors + 1)}
    fit = interior_view(plan, lang)
    return {
        "project_id": project.id, "name": project.name, "plan": plan.model_dump(mode="json"), "zone": zone(plan.plot, plan.floors),
        "limits": limits(plan), "checks": check_view(run_all(plan), plan, lang),
        "drawing": {
            "swings": [build.swing(plan, d) for d in plan.doors if d.kind == "door"],
            "openings": [{"id": o.id, "kind": "window" if hasattr(o, "sill") else o.kind, "room": o.room,
                          "floor": next(r.floor for r in plan.rooms if r.id == o.room), "rect": build.opening_rect(plan, o),
                          "sill": getattr(o, "sill", 0), "height": o.height} for o in [*plan.doors, *plan.windows]],
            "footprints": {str(f): b for f, b in box.items() if b}, "floor_height": values.FLOOR_HEIGHT,
            "plinth": values.PLINTH, "terrace_label": terrace.label(plan, _tank(fit)) if plan.terrace else None,
            "yard": [{"id": f.id, "kind": f.kind, "style": f.style, "name": explainer.called(f, lang), "rect": [f.x, f.y, f.w, f.h], "tall": f.tall, "within": f.within,
                      "floor": f.floor if f.roof else 0, "art": yard.art(f)} for f in plan.features if (not f.inside or f.kind == "lift") and f.w],
            "lift": next(({"rect": [f.x, f.y, f.w, f.h], "wall": f.wall} for f in plan.features if f.kind == "lift" and f.w), None),
            "towers": yard.towers(plan), "plants": yard.plants(plan)},
        "areas": {"plot": round(metrics.plot_area(plan), 2), "built": round(metrics.built_area(plan), 2),
                  "by_floor": [round(metrics.built_area(plan, f), 2) for f in range(plan.floors)]},
        "interior": fit, "history": history(db, project, lang), "can_undo": project.version > 0,
        "can_redo": row(db, project, project.version + 1) is not None,
    }
