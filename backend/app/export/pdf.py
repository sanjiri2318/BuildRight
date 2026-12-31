import io
from xml.sax.saxutils import escape
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import CondPageBreak, Image, PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from ..ai import explainer
from ..geometry import metrics
from ..interior.view import view
from ..rules.tn_residential import run_all
from ..schemas.plan import Plan
from .drawing import DISCLAIMER, feet, floor_name, levels, room_name
from .png import paint

INK = colors.HexColor("#24323a")
STATUS = {"PASS": colors.HexColor("#1f7a4d"), "FAIL": colors.HexColor("#b3261e"), "WARN": colors.HexColor("#8a5a00"), "UNKNOWN": colors.HexColor("#5b6b73")}
SIDE = {"N": "North", "S": "South", "E": "East", "W": "West"}


def render(plan: Plan, name: str) -> bytes:
    css = getSampleStyleSheet()
    small = css["BodyText"].clone("small", fontSize=8, leading=10.5, textColor=INK)
    title = name if name.isascii() else "House plan"
    flow = []
    fit = view(plan, "en")
    sheets = [(("plan",), "")] + ([(("wiring",), ", switches and wiring"), (("pipes",), ", water and drain pipes")] if fit else [])
    for f in levels(plan):
        for layers, what in sheets:
            img = paint(plan, f, 70, layers)
            raw = io.BytesIO()
            img.save(raw, "PNG")
            raw.seek(0)
            k = min(180 * mm / img.width, 225 * mm / img.height)
            flow += [Paragraph(f"{escape(title)}: {floor_name(f, plan)}{what}", css["Heading2"]), Image(raw, img.width * k, img.height * k), PageBreak()]

    def head3(text):
        return [CondPageBreak(45 * mm), Paragraph(text, css["Heading3"])]

    def table(head, rows, widths, extra=()):
        t = Table([[Paragraph(f"<b>{h}</b>", small) for h in head]] + [[Paragraph(escape(str(c)), small) for c in r] for r in rows],
                  colWidths=[w * mm for w in widths], repeatRows=1)
        t.setStyle(TableStyle([("LINEBELOW", (0, 0), (-1, -1), 0.4, colors.HexColor("#c9d1d4")), ("VALIGN", (0, 0), (-1, -1), "TOP"),
                               ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#eef2f3")), *extra]))
        return t

    rooms = {r.id: r for r in plan.rooms}
    p = plan.plot
    flow += [Paragraph("Rooms (clear size between walls)", css["Heading3"]),
             table(["Room", "Floor", "Size", "Metres", "Area (sq m)", "Area (sq ft)"],
                   [[room_name(plan, r), floor_name(r.floor, plan), f"{feet(r.w)} x {feet(r.h)}", f"{r.w:.3f} x {r.h:.3f}", f"{r.w * r.h:.2f}",
                     f"{r.w * r.h * 10.7639:.0f}"] for r in plan.rooms], [40, 28, 36, 34, 22, 20]),
             Paragraph(f"Plot {feet(p.width_m)} x {feet(p.depth_m)} ({metrics.plot_area(plan):.2f} sq m). Road on the {SIDE[p.road_sides[0]]}. "
                       f"Built area, outside of walls: {metrics.built_area(plan):.2f} sq m.", small),
             *head3("Doors and windows"),
             table(["Opening", "Room", "Wall", "Opens", "Width x height (mm)", "Sill (mm)", "From west or south corner (mm)"],
                   [[("Window" if hasattr(o, "sill") else {"gate": "Car opening", "open": "Open way", "glass": "Glass door"}.get(o.kind, "Door")), room_name(plan, rooms[o.room]), SIDE[o.wall], _opens(o),
                     f"{o.width * 1000:.0f} x {o.height * 1000:.0f}", f"{getattr(o, 'sill', 0) * 1000:.0f}", f"{o.offset * 1000:.0f}"]
                    for o in [*plan.doors, *plan.windows]], [24, 34, 16, 24, 32, 18, 32]),
             *head3("Walls and pillars"),
             Paragraph("Outer walls 230 mm, inner walls 115 mm, 3000 mm floor to floor. Pillar positions are measured from the plot's "
                       "south-west corner to the pillar's centre.", small),
             table(["Pillar", "Size (mm)", "East (mm)", "North (mm)", "Runs up to"],
                   [[c.id, f"{c.w * 1000:.0f} x {c.h * 1000:.0f}", f"{(c.x + c.w / 2) * 1000:.0f}", f"{(c.y + c.h / 2) * 1000:.0f}", floor_name(c.top_floor)]
                    for c in plan.columns], [24, 40, 38, 38, 40]),
             *head3("Rule checks")]
    checks = run_all(plan)
    paint_status = [("TEXTCOLOR", (0, i + 1), (0, i + 1), STATUS[c.status]) for i, c in enumerate(checks)]
    flow += [table(["Result", "Check", "Explanation", "Source"],
                   [[c.status, explainer.title(c, "en"), explainer.explain(c, plan, "en"), c.source] for c in checks], [20, 34, 74, 52], paint_status)]
    if fit:
        flow += _fittings(plan, fit, table, head3, css, small)
    flow += [Spacer(1, 4 * mm), Paragraph(DISCLAIMER, small)]

    def footer(canvas, doc):
        canvas.setFont("Helvetica", 7)
        canvas.setFillColor(INK)
        canvas.drawString(15 * mm, 8 * mm, "Early planning help only. Not an approval drawing or a structural design.")
        canvas.drawRightString(195 * mm, 8 * mm, f"BuildRight, page {doc.page}")

    out = io.BytesIO()
    SimpleDocTemplate(out, pagesize=A4, leftMargin=15 * mm, rightMargin=15 * mm, topMargin=14 * mm, bottomMargin=15 * mm,
                      title=title, author="BuildRight").build(flow, onFirstPage=footer, onLaterPages=footer)
    return out.getvalue()


def _opens(o) -> str:
    if hasattr(o, "sill") or o.kind in ("gate", "opening", "open", "glass"):
        return "-"
    return "Outside" if o.swing == "out" else "Inside"


def _fittings(plan: Plan, fit: dict, table, head3, css, small) -> list:
    """Furniture, switchboards, circuits, ceilings, quantities and the list for the licensed person."""
    rooms = {r.id: room_name(plan, r) for r in plan.rooms}

    def mm_(v):
        return f"{v * 1000:.0f}"

    out = [PageBreak(), Paragraph("Furniture and fittings", css["Heading2"]),
           table(["Item", "Room", "Kind", "Width x depth x height (mm)", "Wall"],
                 [[i["name"], rooms[i["room"]], i["detail"] or "-",
                   f"{mm_(i['w'])} x {mm_(i['d'])} x {mm_(i['h'])}", SIDE.get(i["wall"], "-")] for i in fit["items"]],
                 [32, 34, 62, 38, 14])]
    out += [Paragraph(escape(n["text"]), small) for n in fit["notes"]]
    if fit["ceilings"]:
        out += [*head3("Ceilings"),
                table(["Room", "Kind", "Clear height below (mm)"],
                      [[rooms[c["room"]], c["name"], mm_(c["clear"])] for c in fit["ceilings"]], [50, 80, 50])]
    circuits = {f: sum(c["floor"] == f for c in fit["circuits"]) for f in range(plan.floors)}
    out += [*head3("Switchboards"),
            table(["Board", "Room", "Wall", "What is on it"],
                  [[b["name"], rooms[b["room"]] + (f" (fixed in {rooms[b['at']]})" if b["at"] != b["room"] else ""),
                    SIDE.get(b["wall"], "-"), ", ".join(f"{h['n']} {h['name']}" for h in b["holds"])
                    or f"Breakers for {circuits[b['floor']]} circuits"] for b in fit["boards"]], [36, 36, 16, 92]),
            *head3("Wiring circuits"),
            table(["No.", "Floor", "For", "Rooms", "Points", "Load (W)", "Wire (sq mm)"],
                  [[c["id"], floor_name(c["floor"]), c["name"], ", ".join(rooms[r] for r in c["rooms"]), c["points"], c["watts"], c["wire"]] for c in fit["circuits"]],
                  [14, 26, 34, 52, 16, 18, 20]),
            Paragraph(f"Connected load with everything switched on: {fit['load_kw']:.1f} kW. Water tank: {fit['tank_litres']} litres for {fit['people']} people.", small),
            *head3("Quantities"),
            table(["Group", "Item", "Amount", "Unit"],
                  [[fit["groups"][q["group"]], q["name"], f"{q['amount']:g}", q["unit"]] for q in fit["amounts"]], [36, 90, 24, 30]),
            PageBreak(), Paragraph("For the licensed engineer or architect", css["Heading2"]),
            Paragraph("BuildRight placed everything in this plan with standard sizes and planning allowances. "
                      "Before building, please confirm or correct each line.", small),
            Spacer(1, 2 * mm),
            table(["Who", "Please confirm", "Yes or no", "Correction"], [[q["who"], q["text"], "", ""] for q in fit["ask"]], [30, 86, 20, 44]),
            Spacer(1, 8 * mm),
            table(["Name", "Licence number", "Signature", "Date"], [["\u00a0\n\u00a0", "", "", ""]], [50, 45, 50, 35])]
    return out
