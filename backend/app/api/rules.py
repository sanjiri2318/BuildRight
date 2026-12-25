from typing import Literal
from fastapi import APIRouter, HTTPException
from ..ai import explainer
from ..rules import values
from ..rules.tn_residential import RULES

router = APIRouter(prefix="/rules", tags=["rules"])


@router.get("/{rule_set}")
def rules(rule_set: str, lang: Literal["en", "ta"] = "en"):
    if rule_set != "tn_2019":
        raise HTTPException(404, "Unknown rule set.")
    v = values.load()
    return [{"rule_id": r.id, "title": explainer.titles(lang)[r.id], "source": v[r.key]["source"] if r.key else None,
             "basis": v[r.key]["basis"] if r.key else None,
             "values": {k: x for k, x in v[r.key].items() if k not in ("source", "basis")} if r.key else None} for r in RULES]
