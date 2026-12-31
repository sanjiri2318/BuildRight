import io
import ezdxf
from ezdxf.enums import TextEntityAlignment
from ..schemas.plan import Plan
from .drawing import DISCLAIMER, floor_name, levels, shapes

LAYERS = {"PLOT": 7, "SETBACK": 3, "WALLS": 7, "PILLARS": 1, "DOORS": 30, "WINDOWS": 5, "STAIRS": 8, "ROOMS": 8, "TEXT": 7, "DIMENSIONS": 4,
          "FURNITURE": 9, "GARDEN": 3, "RAILS": 8, "CEILING": 40, "ELECTRICAL": 2, "WIRE_LIGHT": 40, "WIRE_POWER": 1, "SOIL": 32, "WASTE": 34, "DRAIN": 32, "COLD": 5, "HOT": 1, "PLUMBING": 6}


def render(plan: Plan, name: str) -> bytes:
    doc = ezdxf.new("R2010", setup=True)
    doc.units = ezdxf.units.M
    for layer, colour in LAYERS.items():
        doc.layers.add(layer, color=colour)
    doc.layers.get("SETBACK").dxf.linetype = "DASHED"
    style = doc.dimstyles.duplicate_entry("EZDXF", "BUILDRIGHT")
    style.dxf.dimtxt, style.dxf.dimasz, style.dxf.dimlfac, style.dxf.dimdec, style.dxf.dimscale = 0.2, 0.15, 1, 3, 1
    msp = doc.modelspace()
    for f in levels(plan):
        dx = f * (plan.plot.width_m + 6)     # floors are drawn side by side
        for s in shapes(plan, f, ("plan", "wiring", "pipes")):
            at = {"layer": s.layer}
            if s.kind == "rect":
                x, y, w, h = s.at
                pts = [(dx + x, y), (dx + x + w, y), (dx + x + w, y + h), (dx + x, y + h)]
                msp.add_lwpolyline(pts, close=True, dxfattribs=at | ({"linetype": "DASHED"} if s.data.get("dash") else {}))
                if s.layer == "PILLARS" or (s.fill and s.layer == "ELECTRICAL"):
                    msp.add_hatch(color=1 if s.layer == "PILLARS" else 256, dxfattribs=at).paths.add_polyline_path(pts, is_closed=True)
            elif s.kind == "line":
                msp.add_line((dx + s.at[0], s.at[1]), (dx + s.at[2], s.at[3]), dxfattribs=at)
            elif s.kind == "ellipse":
                cx, cy, rx, ry = s.at
                if rx == ry:
                    msp.add_circle((dx + cx, cy), rx, dxfattribs=at)
                else:
                    msp.add_ellipse((dx + cx, cy), (rx, 0) if rx > ry else (0, ry), min(rx, ry) / max(rx, ry), dxfattribs=at)
            elif s.kind == "arc":
                msp.add_arc((dx + s.at[0], s.at[1]), s.at[2], s.at[3], s.at[4], dxfattribs=at)
            elif s.kind == "text":
                msp.add_text(s.text, height=s.at[2], dxfattribs=at).set_placement((dx + s.at[0], s.at[1]),
                                                                                  align=TextEntityAlignment.MIDDLE_CENTER)
            else:
                x1, y1, x2, y2 = s.at
                msp.add_aligned_dim((dx + x1, y1), (dx + x2, y2), distance=s.data["off"], text=f"<> m ({s.text})", dimstyle="BUILDRIGHT",
                                    dxfattribs=at).render()
        msp.add_text(f"{name} - {floor_name(f, plan)}", height=0.35, dxfattribs={"layer": "TEXT"}).set_placement((dx, plan.plot.depth_m + 1.2))
    msp.add_text(DISCLAIMER, height=0.18, dxfattribs={"layer": "TEXT"}).set_placement((0, -3.2))
    out = io.StringIO()
    doc.write(out)
    return out.getvalue().encode("utf-8")
