import re
from typing import Literal
from urllib.parse import quote
from fastapi import APIRouter, Depends, Response
from sqlalchemy.orm import Session
from ..auth.jwt import current_user
from ..export import dxf, pdf, png
from ..interior import view
from ..models.db import User, get_db
from . import store

router = APIRouter(prefix="/projects", tags=["export"])
MIME = {"dxf": "application/dxf", "pdf": "application/pdf", "png": "image/png", "csv": "text/csv; charset=utf-8"}


@router.get("/{pid}/export")
def export(pid: str, format: Literal["dxf", "pdf", "png", "csv"], lang: Literal["en", "ta"] = "en", user: User = Depends(current_user),
           db: Session = Depends(get_db)):
    p = store.get_project(db, user, pid)
    plan = store.load(db, p)
    data = view.spreadsheet(plan, lang) if format == "csv" else {"dxf": dxf.render, "pdf": pdf.render, "png": png.render}[format](plan, p.name)
    safe = re.sub(r"[^A-Za-z0-9 _-]+", "", p.name).strip() or "plan"
    return Response(data, media_type=MIME[format], headers={
        "Content-Disposition": f"attachment; filename=\"{safe}.{format}\"; filename*=UTF-8''{quote(p.name)}.{format}"})
