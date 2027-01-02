"""Turns results into Tamil or English from fixed templates. Only code fills in the numbers."""
import re
from functools import lru_cache
from pathlib import Path
import yaml
from ..export.drawing import feet
from ..interior.things import THINGS
from ..schemas.operations import Operation
from ..schemas.plan import CheckResult, Plan


@lru_cache
def text(lang: str) -> dict:
    return yaml.safe_load((Path(__file__).parent.parent / "i18n" / f"{lang}.yaml").read_text(encoding="utf-8"))


def say(key: str, lang: str, **kw) -> str:
    return text(lang)["say"][key].format(**kw)


def titles(lang: str) -> dict[str, str]:
    return text(lang)["titles"]


def title(c: CheckResult, lang: str) -> str:
    return titles(lang)[c.rule_id]


def kind_name(kind: str, lang: str) -> str:
    return text(lang)["rooms"].get(kind, kind)


def id_name(rid: str, lang: str) -> str:
    """'bedroom_2' or 'door_bedroom_2' as words."""
    m = re.fullmatch(r"(?:door_|window_)?([a-z]+)_(\d+)(?:_.*)?", rid)
    return f"{kind_name(m[1], lang)} {m[2]}" if m and m[1] in text(lang)["rooms"] else rid


def name(plan: Plan, rid: str, lang: str) -> str:
    r = next((r for r in plan.rooms if r.id == rid), None)
    if r is None:
        return id_name(rid, lang)
    if r.label:
        return r.label
    if rid == "stair_roof":
        return text(lang)["rooms"][rid]
    if use := r.style.get("use"):
        same = [q.id for q in plan.rooms if q.style.get("use") == use]
        return kind_name(use, lang) + (f" {same.index(rid) + 1}" if len(same) > 1 else "")
    same = [q for q in plan.rooms if q.type == r.type and not q.style.get("use")]
    return kind_name(r.type, lang) + (f" {rid.split('_')[1]}" if len(same) > 1 and not r.auto else "")


def _number(v: float | None, unit: str) -> str:
    if v is None:
        return "?"
    if unit == "m":
        return f"{v:.2f} m ({feet(v)})"
    if unit == "mm":
        return f"{v * 1000:.0f} mm"
    if unit in ("floors", "spaces"):
        return f"{v:.0f}"
    return {"%": f"{v:.1f}%", "m2": f"{v:.2f} sq m"}.get(unit, f"{v:.2f}")


def explain(c: CheckResult, plan: Plan, lang: str) -> str:
    if c.hint == "empty":
        return text(lang)["empty"]
    t = text(lang)["rules"][c.rule_id]
    line = t["THROUGH"] if c.hint == "through" else t.get(c.status) or t["PASS"]
    diff = abs(c.actual - c.required) if c.actual is not None and c.required is not None else None
    return line.format(actual=_number(c.actual, c.unit), required=_number(c.required, c.unit), diff=_number(diff, c.unit),
                       rooms=", ".join(name(plan, t, lang) for t in c.targets))


def describe(op: Operation, lang: str) -> str:
    """One operation in plain words, for the history list."""
    p = dict(op.params)
    if op.op in ("set_style", "place_item", "add_item", "remove_item"):
        return _fitting(op.op, p, lang)
    if op.op in ("set_finish", "set_colour"):
        return _painted(op.op, p, lang)
    if op.op == "set_terrace_stairs":
        return text(lang)["ops"][op.op][p.get("place", "outside")]
    if op.op == "change_room":
        return _changed(p, lang)
    if op.op == "add_feature":
        p = {"what": thing(p.get("kind", ""), p.get("style", ""), lang, p.get("label", ""))}
    elif op.op in ("remove_feature", "change_feature"):
        p = {"target": thing(re.sub(r"_\d+$", "", p.get("target", "")), "", lang)}
    elif op.op == "add_room":
        p = {"count": f"{p['count']} x " if p.get("count", 1) > 1 else "", "room": p.get("label") if p.get("type") == "custom" and p.get("label") else kind_name(p.get("type", ""), lang)}
    else:
        p = {k: id_name(v, lang) if isinstance(v, str) and k != "label" else v for k, v in p.items()} | {"unit": p.get("unit", "ft")}
    try:
        return text(lang)["ops"][op.op].format(**p)
    except (KeyError, IndexError, ValueError):
        return op.op.replace("_", " ")


def called(f, lang: str) -> str:
    return thing(f.kind, f.style, lang, f.label)


def thing(kind: str, style: str, lang: str, label: str = "") -> str:
    """Something in the garden, or a statue, by its name."""
    if label:
        return label
    if t := THINGS.get(kind):
        return t.ta if lang == "ta" else t.en
    t = text(lang)["things"]
    return t.get(style if kind == "statue" else kind) or t.get(kind, kind)


def _changed(p: dict, lang: str) -> str:
    t = text(lang)
    what = [t["wish"][k if v is True or k == "balcony" else f"{k}_{v}"] for k, v in p.items() if k != "target" and v not in (False, None) and (k if v is True or k == "balcony" else f"{k}_{v}") in t["wish"]]
    return f"{id_name(p.get('target', ''), lang)}: {', '.join(what)}" if what else t["ops"]["change_room"].format(target=id_name(p.get("target", ""), lang))


def wishes(plan: Plan, lang: str) -> list[str]:
    """What the user asked for that the finished house does not have, in words."""
    from ..ops.features import unmet
    t = text(lang)
    out = []
    for what, i in unmet(plan):
        if what == "feature":
            f = next(f for f in plan.features if f.id == i)
            out.append(t["unmet"]["feature"].format(what=called(f, lang)))
        else:
            out.append(t["unmet"][what.split("_")[0]].format(room=name(plan, i, lang), side=t["wish"].get(what, "")))
    return list(dict.fromkeys(out))


def granted(plan: Plan, lang: str) -> list[str]:
    """What the user asked for and got, one phrase for each room or thing."""
    from ..ops.features import unmet
    t, missed = text(lang)["wish"], set(unmet(plan))
    out = []
    for r in plan.rooms:
        if r.auto or r.attached_to:
            continue
        own = {q.style.get("use") or q.type: q for q in plan.rooms if q.attached_to == r.id}
        got = [t[f"side_{r.side}"]] if r.side and (f"side_{r.side}", r.id) not in missed else []
        if r.style.get("look"):
            got.append(t[f"look_{r.style['look']}"])
        got += [t[k] for k in ("open", "wide") if getattr(r, k) and (k, r.id) not in missed]
        if "dressing" in own:
            got.append(t["l_shape"])
        if b := own.get("balcony"):
            got.append(t["opposite" if b.opposite and ("opposite", b.id) not in missed else "balcony"])
        if got and not (r.type == "stair" and r.floor):
            out.append(f"{kind_name('stair', lang) if r.type == 'stair' else name(plan, r.id, lang)} ({', '.join(got)})")
    out += [text(lang)["things"]["garden"]] if plan.garden else []
    return out + [say("on_terrace", lang, what=called(f, lang)) if f.roof else called(f, lang) for f in plan.features if f.w]


def _fitting(name: str, p: dict, lang: str) -> str:
    from ..interior.view import item_name, words
    t = words(lang)
    if name == "set_style":
        room = f" ({id_name(p['room'], lang)})" if p.get("room") else ""
        return f"{t['parts'].get(p.get('part'), '')}{room}: {t['choices'].get(p.get('part'), {}).get(p.get('choice'), p.get('choice', ''))}"
    what = f"{t['kinds'].get(p.get('kind'), '')} ({id_name(p.get('room', ''), lang)})" if name == "add_item" else item_name(p.get("item", ""), lang)
    return text(lang)["ops"][name].format(item=what)


def _painted(name: str, p: dict, lang: str) -> str:
    from ..interior.view import words
    from .fittings import HUES
    t = words(lang)
    if name == "set_colour":
        what = t["chat"]["one_wall" if p.get("wall") == "feature" else "walls_of"].format(room=id_name(p.get("room", ""), lang))
        known = next((t["paints"][name][0] for _, name, shade in HUES if shade == p.get("colour")), p.get("colour"))
        return f"{what}: {known or t['chat']['back']}"
    out = [t["chat"]["house_paint"].format(name=t["paints"][p["paint"]][0])] if p.get("paint") in t["paints"] else []
    if p.get("look"):
        out.append(text(lang)["say"]["look_set"].format(look=text(lang)["looks"].get(p["look"], p["look"])))
    return "; ".join(out + [f"{t['parts'][k]}: {t['choices'].get(k, {}).get(v, v)}" for k, v in p.items() if k != "paint" and k in t["parts"]])


def error(message: str, lang: str) -> str:
    for pattern, line in text(lang)["errors"]:
        if m := re.fullmatch(pattern, message):
            return line.format(*m.groups())
    return message


def summary(before: Plan, after: Plan, ops: list[Operation], checks: list[CheckResult], lang: str) -> str:
    """What changed, with exact sizes, then anything that needs attention."""
    old = {r.id: r for r in before.rooms}
    named = {v for o in ops for v in o.params.values() if isinstance(v, str)}
    show = [r for r in after.rooms if not r.auto and (r.id in named or r.id not in old)]
    parts = [say("done", lang)] + [say("sizes", lang, name=name(after, r.id, lang), w=feet(r.w), h=feet(r.h)) for r in show[:8]]
    if any(r.id in old and r not in show and (r.w, r.h) != (old[r.id].w, old[r.id].h) for r in after.rooms):
        parts.append(say("others", lang))
    if not after.rooms:
        return say("done", lang)
    bad = [c for c in checks if c.status in ("FAIL", "WARN")]
    parts.append(say("problems", lang) + " " + " ".join(explain(c, after, lang) for c in bad) if bad else say("all_pass", lang))
    return " ".join(parts)
