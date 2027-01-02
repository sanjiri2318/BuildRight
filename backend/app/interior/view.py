"""The interior design in words and metres, for the screen, the chat and the downloads."""
import csv
import io
from functools import lru_cache
from pathlib import Path
import yaml
from ..ai import explainer
from ..geometry import metrics
from ..schemas.operations import Operation
from ..schemas.plan import Plan
from . import catalog as c, finishes, symbols
from .design import CLEAR, DROP, Design, ceiling, design, load_kw, quantities, steps
from .electrical import LAMPS
from . import things
from .things import THINGS


def _keys(b, points) -> list[list]:
    """The keys on a board in order: what kind each is and the light, fan or machine it works, or None for its own socket."""
    if b.kind == "panel":
        return []
    keys = {"switch6": "switch", "switch16": "big", "switch20": "big", "two_way": "switch", "regulator": "regulator", "socket6": "socket"}
    if b.kind == "bedside":
        first = next((p.id for p in points if p.room == b.room and p.kind in LAMPS), None)
        return [[keys[k], first if k == "two_way" else None] for k in b.has]
    out = []
    for p in points:
        if p.board != b.id or p.use == "board" or p.kind == "bell":
            continue
        out.append(["big" if p.kind in ("ac", "geyser") else "switch", p.id])
        if p.kind == "fan":
            out.append(["regulator", p.id])
    return out + ([["switch", None], ["socket", None]] if "socket6" in b.has else [])


@lru_cache
def words(lang: str) -> dict:
    t = yaml.safe_load((Path(__file__).parent.parent / "i18n" / f"fit_{lang}.yaml").read_text(encoding="utf-8"))
    t["kinds"] |= {k: v.ta if lang == "ta" else v.en for k, v in THINGS.items()}
    return t


def _m(v):
    return round(v / 1000, 3) if isinstance(v, int) else v


def _shape(s: tuple) -> list:
    return [s[0], *(_m(v) for v in s[1:])]


def detail(item, lang: str) -> str:
    t, s = words(lang), item.spot
    if s.kind == "tv":
        return f"{t['choices']['tv'][s.style]}. {t['details']['tv'].format(n=s.more['screen'])}"
    if s.kind == "wardrobe":
        return t["details"][f"wardrobe_{s.style}"].format(n=c.shutters(s.style, s.w))
    if s.kind == "counter":
        run = sum(n for _, _, n in s.more["legs"]) / 1000
        return f"{t['choices']['counter'][s.style]}. {t['details']['counter'].format(n=f'{run:.2f}')}"
    if s.kind == "bed":
        return f"{t['choices']['bed'][s.style]}. {t['details']['bed'].format(n=c.MATTRESS[s.style])}"
    if s.kind == "car":
        return f"{t['choices']['car'][s.style]}. {t['details']['car'].format(n=s.more['free'])}"
    return t["choices"][s.kind][s.style] if s.kind in c.STYLES else ""


def notes(plan: Plan, d: Design, lang: str) -> list[dict]:
    t, out = words(lang), []
    for what, kind, rid in d.notes:
        item = d.of(rid, kind)
        style = t["choices"]["bed"].get(item.spot.style, "").lower() if item and kind == "bed" else ""
        name = explainer.name(plan, rid, lang) if rid != "outside" else t["groups"]["plumbing"]
        out.append({"room": rid, "text": t["notes"][what].format(room=name, item=t["kinds"].get(kind, "").lower(), style=style)})
    return out


def amounts(plan: Plan, d: Design, lang: str) -> list[dict]:
    t = words(lang)
    out = []
    for group, key, n, unit in quantities(plan, d):
        what, _, size = key.partition("|")
        kind, _, style = what.partition(":")
        if group == "finishes" and style:
            named = {"bath_tiles": "walltiles", "counter_tiles": "walltiles"}.get(kind, kind)
            out.append({"group": group, "name": ", ".join(x for x in (t["quantities"][kind], t["choices"][named][style].lower(), size) if x), "amount": n, "unit": t["units"][unit]})
            continue
        name = t["quantities"].get(what) or (t["points"][what] if group == "electrical" else t["kinds"][kind] + (f", {t['choices'][kind][style].lower()}" if style else ""))
        if kind == "counter":
            size = explainer.name(plan, size, lang)
        out.append({"group": group, "name": name + (f", {size}" if size else ""), "amount": n, "unit": t["units"][unit]})
    return out


def ask(plan: Plan, d: Design, lang: str) -> list[dict]:
    """What a licensed person still has to decide or confirm, with the numbers from this plan."""
    t = words(lang)
    built = metrics.built_area(plan)
    tank = next((m.room for m in d.plumbing.marks if m.kind == "tank"), plan.rooms[0].id)
    n = {"pillars": len(plan.columns), "tank": d.plumbing.tank_litres, "tonnes": f"{d.plumbing.tank_litres / 1000:.1f}", "tank_room": explainer.name(plan, tank, lang),
         "fans": sum(p.kind == "fan" for p in d.electrical.points), "clear": CLEAR, "under": CLEAR - DROP, "load": f"{load_kw(d):.1f}",
         "circuits": len(d.electrical.circuits), "drain": f"{d.plumbing.longest_m:.1f}", "fall": d.plumbing.fall_mm, "built": f"{built:.0f}"}
    rows = [q for q in t["ask"] if not ("{fans}" in q[1] and not n["fans"]) and not ("{drain}" in q[1] and not d.plumbing.longest_m)]
    if built > 150:
        rows.append(t["ask_solar"])
    if any(r.style.get("switches") == "smart" for r in plan.rooms):
        rows.append(t["ask_smart"])
    return [{"who": t["who"][who], "text": text.format(**n)} for who, text in rows]


def view(plan: Plan, lang: str) -> dict | None:
    d = design(plan)
    if d is None:
        return None
    t, e = words(lang), d.electrical
    extras = {r.id: [k for k, types in c.EXTRAS.items() if r.type in types and k not in r.extra] + [k for k in r.without] for r in plan.rooms}
    items, named = [], {f.id: explainer.called(f, lang) for f in plan.features}
    blocks = {f.id for f in plan.features if things.named(f)}
    for i in d.items:
        s = i.spot
        x0, y0, x1, y1 = (min(b[0] for b in s.bodies), min(b[1] for b in s.bodies), max(b[2] for b in s.bodies), max(b[3] for b in s.bodies))
        items.append({"id": i.id, "kind": s.kind, "style": s.style, "room": i.room.id, "floor": i.room.floor, "name": named[s.more["feature"]] if "feature" in s.more else t["kinds"][s.kind], "detail": detail(i, lang),
                      "w": _m(s.w), "d": _m(s.d), "h": _m(s.h), "wall": s.wall, "offset": _m(s.at), "named": s.more.get("feature") in blocks, "rect": [_m(x0), _m(y0), _m(x1 - x0), _m(y1 - y0)],
                      "movable": s.kind not in ("bedside", "coffee", "counter", "car") and "feature" not in s.more,
                      "art": [_shape(a) for a in i.art], "parts": [_shape(("", *p[:6]))[1:] + [p[6]] for p in i.parts]})
    boards = [{"id": b.id, "kind": b.kind, "room": b.room, "at": b.at, "floor": d.spaces[b.at].room.floor, "x": _m(b.x), "y": _m(b.y), "wall": b.wall, "name": t["boards"][b.kind],
               "holds": [{"name": t["switches"][k], "n": n} for k, n in b.has.items()], "keys": _keys(b, e.points)} for b in [*e.panels, *e.boards]]
    rooms = {r.id: r for r in plan.rooms}
    points = [{"id": p.id, "kind": p.kind, "room": p.room, "floor": rooms[p.room].floor, "name": t["points"][p.kind], "use": t["uses"].get(p.use, ""), "x": _m(p.x), "y": _m(p.y), "z": _m(p.z),
               "wall": p.wall, "circuit": p.circuit, "spots": [[_m(x), _m(y)] for x, y in p.spots]} for p in e.points]
    ceilings = []
    for r in plan.rooms:
        if got := ceiling(r):
            ceilings.append({"room": r.id, "style": got[0], "name": t["choices"]["ceiling"][got[0]], "clear": _m(got[1])})
    tank = next((m for m in d.plumbing.marks if m.kind == "tank"), None)
    return {
        "tank": [_m(tank.x), _m(tank.y), tank.floor] if tank else None,
        "items": items, "ceilings": ceilings, "points": points, "boards": boards,
        "circuits": [{"id": q.id, "floor": q.floor, "name": t["circuits"][q.kind], "points": len(q.points), "watts": q.watts, "wire": q.wire, "run": q.run_m,
                      "rooms": list(dict.fromkeys(p.room for p in e.points if p.circuit == q.id))} for q in e.circuits],
        "load_kw": load_kw(d), "tank_litres": d.plumbing.tank_litres, "people": d.plumbing.people,
        "sheets": {str(f): {k: [_shape(s) for s in v] for k, v in symbols.layers(plan, d, f).items() if k != "FURNITURE"} for f in range(plan.floors + 1)},
        "steps": {r.id: [[_m(v) for v in s] for s in steps(d.spaces[r.id])] for r in plan.rooms if r.type == "stair"},
        "labels": {k: [_m(v) for v in xy] for k, xy in d.labels.items()}, "labels2": {k: [_m(v) for v in xy] for k, xy in d.labels2.items()},
        "features": {r.id: finishes.feature_wall(r, d.spaces[r.id], [i.spot for i in d.items if i.room.id == r.id]) for r in plan.rooms if r.type in c.STYLES["feature"][0]},
        "finish": finishes.finish(plan).model_dump(),
        "paints": [{"id": k, "name": t["paints"][k][0], "why": t["paints"][k][1], **{q: v for q, v in finishes.painted(k).items() if q != "paint"}} for k in finishes.PAINTS],
        "house": [{"part": k, "name": t["parts"][k], "options": [{"value": o, "name": t["choices"][k][o]} for o in v]} for k, v in finishes.HOUSE.items()],
        "notes": notes(plan, d, lang), "amounts": amounts(plan, d, lang), "groups": t["groups"], "ask": ask(plan, d, lang),
        "choices": {r.id: [{"part": part, "name": t["parts"][part], "value": _value(d, r, part), "options": [{"value": o, "name": t["choices"][part][o]} for o in options]}
                           for part, (types, options) in c.STYLES.items() if (r.type in types or part in r.extra) and (part != "car2" or r.spaces > 1)] for r in plan.rooms},
        "addable": {k: [{"kind": x, "name": t["kinds"][x]} for x in v] for k, v in extras.items()},
    }


def _value(d: Design, r, part: str) -> str:
    """What is drawn now, which can differ from the usual choice in a small room."""
    item = d.of(r.id, part)
    return item.spot.style if item else c.chosen(r, part)


def item_name(item: str, lang: str) -> str:
    kind, _, rid = item.partition("_")
    return f"{words(lang)['kinds'].get(kind, kind)} ({explainer.id_name(rid, lang)})"


def said(plan: Plan, ops: list[Operation], lang: str) -> list[str]:
    """One line for each fitting that changed."""
    t, d, out = words(lang), design(plan), []
    if d is None:
        return out
    for op in ops:
        p = op.params
        if op.op == "set_style":
            part, choice = p["part"], p["choice"]
            rooms = [r for r in plan.rooms if (r.type in c.STYLES[part][0] or part in r.extra) and p.get("room") in (None, r.id)]
            done = [explainer.name(plan, r.id, lang) for r in rooms if r.style.get(part) == choice]
            missed = [explainer.name(plan, r.id, lang) for r in rooms if r.style.get(part) != choice]
            out.append(t["chat"]["set"].format(part=t["parts"][part], rooms=", ".join(dict.fromkeys(done)), choice=t["choices"][part][choice]))
            out += [t["chat"]["some"].format(rooms=", ".join(missed))] if missed else []
        elif op.op in ("set_finish", "set_colour") and set(p) != {"look"}:
            out.append(explainer.describe(op, lang) + ".")
        elif op.op == "add_item" and (item := d.of(p["room"], p["kind"])):
            out.append(t["chat"]["added"].format(item=t["kinds"][p["kind"]], room=explainer.name(plan, p["room"], lang), size=f"{item.spot.w} × {item.spot.d}"))
        elif op.op in ("place_item", "remove_item"):
            kind, _, rid = p["item"].partition("_")
            out.append(t["chat"]["placed" if op.op == "place_item" else "removed"].format(item=t["kinds"][kind], room=explainer.name(plan, rid, lang), wall=t["walls"].get(p.get("wall"), "")))
    return out


def spreadsheet(plan: Plan, lang: str) -> bytes:
    """Quantities as CSV. Excel works out the cost once the rates are filled in."""
    t, d = words(lang), design(plan)
    out = io.StringIO()
    w = csv.writer(out)
    h = t["csv"]
    w.writerow([h["item"], h["amount"], h["unit"], h["rate"], h["total"]])
    n, group = 1, None
    for q in amounts(plan, d, lang) if d else []:
        if q["group"] != group:
            group = q["group"]
            w.writerow([t["groups"][group]])
            n += 1
        n += 1
        w.writerow([_safe(q["name"]), f"{q['amount']:g}", q["unit"], "", f"=B{n}*D{n}"])
    w.writerow([h["sum"], "", "", "", f"=SUM(E2:E{n})"])
    w.writerow([h["note"]])
    return b"\xef\xbb\xbf" + out.getvalue().encode("utf-8")


def _safe(text: str) -> str:
    """A room name typed by the user must not run as a formula."""
    return "'" + text if text[:1] in "=+-@\t\r" else text
